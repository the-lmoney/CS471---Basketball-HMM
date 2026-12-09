"""Checksum-pinned historical possession ingestion and conservative episodes."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
import urllib.error
import urllib.request

CONFIG_PATH = Path(__file__).with_name("historical_config.json")
BASE_URL = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/ncaa_mbb_possessions"
REASONS = ("missing", "zero", "ambiguous", "over_60", "negative", "duplicate")


def load_config(path=CONFIG_PATH):
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if config["train_season"] == config["test_season"]:
        raise ValueError("Training and held-out seasons must differ.")
    names = [t["name"] for t in config["teams"]]
    if len(set(names)) != len(names):
        raise ValueError("Team names must be unique.")
    for season in (config["train_season"], config["test_season"]):
        ids = [t["ncaa_ids"][str(season)] for t in config["teams"]]
        if len(set(ids)) != len(ids):
            raise ValueError("Season team IDs must be unique.")
    return config


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cached_asset(cache_dir, season, asset, *, offline=False):
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / f"ncaa_mbb_possessions_{season}.csv.gz"
    url = f"{BASE_URL}/{path.name}"
    if not path.exists():
        if offline:
            raise ValueError(f"Missing cached input {path}. Run reproduce once without --offline.")
        partial = path.with_suffix(".part")
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "tempo-scout/1.0"})
            with urllib.request.urlopen(request, timeout=120) as source, partial.open("wb") as target:
                shutil.copyfileobj(source, target)
            if sha256(partial) != asset["sha256"]:
                raise ValueError(f"Source checksum changed for {url}; review source version before changing the config.")
            partial.replace(path)
        except (OSError, urllib.error.URLError) as error:
            raise ValueError(f"Could not download {url}: {error}. Use a populated --cache-dir with --offline.") from error
        finally:
            if partial.exists():
                partial.unlink()
    checksum = sha256(path)
    if checksum != asset["sha256"]:
        raise ValueError(f"Checksum mismatch for {path}; refusing changed or corrupt data.")
    metadata_path = path.with_suffix(path.suffix + ".metadata.json")
    if not metadata_path.exists():
        write_json(metadata_path, {"url": url, "sha256": checksum,
                   "cache_file_timestamp_utc": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
                   "source_updated_at": asset["updated_at"]})
    return path, json.loads(metadata_path.read_text(encoding="utf-8"))


def duration_category(value):
    """Return (integer seconds, observation, exclusion reason). No rounding."""
    if value is None or str(value).strip().lower() in ("", "na", "nan", "null", "none"):
        return None, None, "missing"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None, None, "ambiguous"
    if not math.isfinite(number) or not number.is_integer():
        return None, None, "ambiguous"
    seconds = int(number)
    if seconds == 0:
        return None, None, "zero"
    if seconds < 0:
        return None, None, "negative"
    if seconds > 60:
        return None, None, "over_60"
    return seconds, "QUICK" if seconds <= 12 else "NORMAL" if seconds <= 22 else "LONG", None


def _int(value):
    number = float(value)
    if not math.isfinite(number) or not number.is_integer() or number < 1:
        raise ValueError("Expected a positive integer")
    return int(number)


def clean_rows(raw_rows, season, split, config, audit_exclusions=()):
    """Inspect both offenses; gaps/invalid rows reset all participating teams.

    poss_num is the source's global game order, NOT an offense-only index.
    An offensive rebound remains inside its source possession. Free throws are
    not split into possessions here. Exact duplicate rows are collapsed; any
    conflicting rows sharing a possession ID are excluded. Invalid ordering
    excludes the game because its location cannot safely define a boundary.
    """
    id_to_team = {t["ncaa_ids"][str(season)]: t["name"] for t in config["teams"]}
    aliases = {a.casefold(): t["name"] for t in config["teams"] for a in t["aliases"]}
    invalid_audit_keys = {(str(x["game_id"]), int(x["period"]), int(x["order"]))
                          for x in audit_exclusions if int(x["season"]) == season}
    counts = {t["name"]: {"exclusions": dict.fromkeys(REASONS, 0), "boundary_reasons": Counter(),
                           "source_rows": 0, "source_games": set()} for t in config["teams"]}
    games = defaultdict(list)
    for raw in raw_rows:
        participants = {id_to_team[x] for x in (raw.get("home_ncaa_team_id"), raw.get("away_ncaa_team_id")) if x in id_to_team}
        if not participants:
            continue
        team = aliases.get(raw.get("poss_team", "").casefold()) or id_to_team.get(raw.get("poss_team_ncaa_team_id"))
        if team:
            counts[team]["source_rows"] += 1
            counts[team]["source_games"].add(raw.get("contest_id", ""))
        games[raw.get("contest_id", "")].append((raw, team, participants))

    output = []
    for game_id, game in sorted(games.items()):
        try:
            if not game_id:
                raise ValueError("missing game ID")
            ordered = sorted(game, key=lambda item: (_int(item[0]["period"]), _int(item[0]["poss_num"])))
            dates = {datetime.strptime(item[0]["game_date"], "%m/%d/%Y").date().isoformat() for item in game}
            matchups = {tuple(item[0].get(k) for k in ("home", "away", "home_ncaa_team_id", "away_ncaa_team_id")) for item in game}
            if len(dates) != 1 or len(matchups) != 1 or any(int(item[0]["season"]) != season for item in game):
                raise ValueError("ambiguous season/date")
            game_date = dates.pop()
            expected_start, expected_end = f"{season-1}-07-01", f"{season}-07-01"
            if not expected_start <= game_date < expected_end:
                raise ValueError("date outside assigned season")
        except (ValueError, KeyError, TypeError):
            for _, team, _ in game:
                if team:
                    counts[team]["exclusions"]["ambiguous"] += 1
            continue
        grouped = defaultdict(list)
        for item in ordered:
            grouped[(_int(item[0]["period"]), _int(item[0]["poss_num"]))].append(item)
        boundary = 0
        previous = None
        previous_offense = None
        for (period, order), copies in sorted(grouped.items()):
            raw, team, participants = copies[0]
            reason = None
            if len(copies) > 1:
                if all(item[0] == raw for item in copies):
                    if team:
                        counts[team]["exclusions"]["duplicate"] += len(copies) - 1
                else:
                    for _, copy_team, _ in copies:
                        if copy_team:
                            counts[copy_team]["exclusions"]["ambiguous"] += 1
                    reason = "conflicting_duplicate"
            offense = raw.get("poss_team", "")
            if offense not in (raw.get("home"), raw.get("away")):
                reason = reason or "ambiguous_offense"
            side = "home" if offense == raw.get("home") else "away"
            expected_id = raw.get(f"{side}_ncaa_team_id", "")
            supplied_id = raw.get("poss_team_ncaa_team_id", "")
            if supplied_id and supplied_id != expected_id:
                reason = reason or "ambiguous_id"
            if team and id_to_team.get(expected_id) != team:
                reason = reason or "ambiguous_id"
            duration, observation, excluded = duration_category(raw.get("last_event_time"))
            if (game_id, period, order) in invalid_audit_keys:
                reason = reason or "ambiguous_pbp_clock"
            if reason or excluded:
                if team and reason != "conflicting_duplicate":
                    counts[team]["exclusions"]["ambiguous" if reason else excluded] += 1
                boundary += 1
                for participant in participants:
                    counts[participant]["boundary_reasons"][reason or excluded] += 1
                previous, previous_offense = (period, order), None
                continue
            reset = None
            if previous is None or period != previous[0]:
                reset = "period_start"
            elif order != previous[1] + 1:
                reset = "missing_possession_number"
            elif offense == previous_offense:
                reset = "consecutive_same_offense"
            if reset:
                boundary += 1
                for participant in participants:
                    counts[participant]["boundary_reasons"][reset] += 1
            if team:
                opponent = raw["away"] if offense == raw["home"] else raw["home"]
                output.append({"team": team, "season": season, "split": split, "game_id": game_id,
                               "game_date": game_date, "period": period, "order": order,
                               "offense": team, "opponent": opponent, "duration": duration,
                               "observation": observation, "segment_id": f"{team}:{game_id}:{period}:{boundary}"})
            previous, previous_offense = (period, order), offense
    for team, stats in counts.items():
        team_rows = [row for row in output if row["team"] == team]
        segments = Counter(row["segment_id"] for row in team_rows)
        stats.update({"source_games": sorted(stats["source_games"]),
                      "usable_games": sorted({row["game_id"] for row in team_rows}),
                      "usable_possessions": len(team_rows), "segments": len(segments),
                      "scoreable_targets": sum(n-1 for n in segments.values()),
                      "quick_possessions": sum(row["observation"] == "QUICK" for row in team_rows),
                      "date_min": min((row["game_date"] for row in team_rows), default=None),
                      "date_max": max((row["game_date"] for row in team_rows), default=None),
                      "overtime_possessions": sum(row["period"] >= 3 for row in team_rows)})
        stats["boundary_reasons"] = dict(stats["boundary_reasons"])
    return output, counts


def prepare_data(cache_dir="data/cache", output_dir="outputs", *, config_path=CONFIG_PATH, offline=False):
    config = load_config(config_path)
    output_dir = Path(output_dir)
    audit_path = output_dir / "duration_audit.json"
    if not audit_path.exists():
        raise ValueError("Missing full PBP duration audit. Run python -m tempo_scout reproduce first, or python -m tempo_scout.duration_audit before this preparation helper.")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    all_rows, coverage, sources = [], {}, {}
    split_games = {}
    for split, season in (("train", config["train_season"]), ("test", config["test_season"])):
        path, source = cached_asset(cache_dir, season, config["assets"][str(season)], offline=offline)
        with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
            rows, counts = clean_rows(csv.DictReader(handle), season, split, config, audit.get("exclusions", []))
        audited = audit.get("seasons", {}).get(str(season), {}).get("counts", {})
        audited_rows = sum(audited.get(key, 0) for key in ("checked_possessions", "missing_pbp_possessions", "invalid_clock_or_duration"))
        source_rows = sum(team["source_rows"] for team in counts.values())
        if audited_rows != source_rows:
            raise ValueError(f"Audit coverage differs for season {season}: {audited_rows} audited vs {source_rows} source rows. Check configured source aliases and rerun reproduce.")
        all_rows.extend(rows)
        coverage[split] = counts
        sources[split] = source
        split_games[split] = sorted({game for c in counts.values() for game in c["source_games"]})
    if set(split_games["train"]) & set(split_games["test"]):
        raise ValueError("A whole game appears in both splits; refusing leakage.")
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "possessions.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(all_rows[0]) if all_rows else ["team"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_rows)
    manifest = {"config": config, "config_sha256": sha256(config_path), "sources": sources,
                "pbp_sources": audit.get("sources", []),
                "team_id_sources": {
                    "2025": {"url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/ncaa_mbb_team_ids/ncaa_mbb_team_ids_2025.csv.gz", "sha256": "43f11f7960e1c9c92e353a7857e776f8ff05a0570b849097e0e45503c2ceba05"},
                    "2026": {"url": "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/ncaa_mbb_team_ids/ncaa_mbb_team_ids_2026.csv.gz", "sha256": "09a39d9ba4b167f64e771f6b8d86e6944b683859ba28c0e78250f21e86983e5a"}},
                "duration_audit_sha256": sha256(audit_path) if audit_path.exists() else None,
                "game_ids_by_split": split_games, "coverage": coverage,
                "duration_field": "last_event_time (final cumulative PBP event_length within possession)",
                "exclusion_accounting": "Counts are source rows for identified cohort offenses; opponent invalid rows also break episodes. Exact duplicates count extra rows only.",
                "episode_rule": "team/game/period; break across excluded rows of either offense, source order gaps, conflicting duplicates, or consecutive same offense"}
    write_json(output_dir / "manifest.json", manifest)
    write_json(output_dir / "coverage.json", coverage)
    return all_rows, manifest


def episodes(rows):
    grouped = defaultdict(list)
    for row in sorted(rows, key=lambda r: (r["team"], r["game_id"], r["period"], r["order"])):
        grouped[row["segment_id"]].append(row)
    return list(grouped.values())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Prepare checksum-pinned 2024-25 train / 2025-26 test possessions.")
    parser.add_argument("--cache-dir", default="data/cache")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--config", default=str(CONFIG_PATH))
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    try:
        rows, _ = prepare_data(args.cache_dir, args.output_dir, config_path=args.config, offline=args.offline)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(f"Validated {len(rows)} possessions; manifest and coverage: {args.output_dir}")
