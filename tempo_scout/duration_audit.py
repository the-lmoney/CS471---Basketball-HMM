"""Reconcile released possession durations with actual play-by-play clocks.

This is an evidence generator, not a second possession parser. The checked
examples preserve source event order, including free throws and rebounds.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import urllib.request


COHORT = (
    "Air Force", "Grand Canyon", "Hawaii", "Nevada", "New Mexico",
    "San Jose St.", "UC Davis", "UNLV", "UTEP", "Wyoming",
)
SOURCE_BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
PBP_CHECKSUMS = {
    2025: "0f5e3533102681f89fe37c211d949023fb089f904bd5b3ff958d7cdad4537c1a",
    2026: "2c2b0573b7fc1d67aac720044416f9073ad6f55aee2679f44ec29b3aed742c50",
}
PBP_PUBLISHED_AT = {2025: "2026-08-12T03:23:09Z", 2026: "2026-08-12T03:01:44Z"}
EVENT_FIELDS = (
    "clock", "game_seconds", "event_team", "event_type", "event_description",
    "event_length", "poss_length", "poss_num", "poss_team",
)


def clock_seconds(clock: str) -> int:
    """Read an NCAA MM:SS clock without rounding or inventing missing time."""
    try:
        minute, second = clock.split(":")
        minute, second = int(minute), int(second)
    except (AttributeError, TypeError, ValueError) as error:
        raise ValueError(f"Invalid source clock: {clock!r}") from error
    if minute < 0 or not 0 <= second < 60:
        raise ValueError(f"Invalid source clock: {clock!r}")
    return minute * 60 + second


def period_seconds(period: int) -> int:
    """Men's NCAA regulation halves are 20 minutes; overtime is five minutes."""
    if period < 1:
        raise ValueError("Period must be positive")
    return 1200 if period <= 2 else 300


def audit_events(events: list[dict], previous_clock: str | None, period: int) -> dict:
    """Sum source events and independently reconstruct elapsed game-clock time.

    previous_clock is the preceding event in this period, even if the preceding
    possession was by the other team. None explicitly means period start.
    """
    previous = period_seconds(period) if previous_clock is None else clock_seconds(previous_clock)
    start = previous
    deltas = []
    event_total = 0
    zero_deltas = 0
    reverse_clocks = 0
    for event in events:
        current = clock_seconds(event["clock"])
        delta = previous - current
        deltas.append(delta)
        zero_deltas += delta == 0
        reverse_clocks += delta < 0
        event_total += int(event["event_length"])
        previous = current
    return {
        "start_clock_seconds": start,
        "end_clock_seconds": previous,
        "clock_elapsed_seconds": sum(deltas),
        "source_event_length_sum": event_total,
        "clock_deltas": deltas,
        "same_clock_event_count": zero_deltas,
        "reverse_clock_count": reverse_clocks,
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_pbp(cache_dir: str | Path, offline: bool = False) -> list[Path]:
    """Cache immutable, checksum-verified public PBP assets atomically."""
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    paths = []
    for season, expected in PBP_CHECKSUMS.items():
        path = cache / f"ncaa_mbb_pbp_{season}.csv.gz"
        if not path.exists():
            if offline:
                raise FileNotFoundError(f"Offline duration audit needs {path}")
            temporary = path.with_suffix(path.suffix + ".part")
            url = f"{SOURCE_BASE}/ncaa_mbb_pbp/{path.name}"
            request = urllib.request.Request(url, headers={"User-Agent": "CS471-TempoScout/1.0"})
            try:
                with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as destination:
                    while chunk := response.read(1024 * 1024):
                        destination.write(chunk)
                if _sha256(temporary) != expected:
                    raise ValueError(f"Downloaded PBP checksum mismatch for {url}")
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        if _sha256(path) != expected:
            raise ValueError(f"PBP checksum mismatch for {path}; expected {expected}")
        paths.append(path)
    return paths


def run_duration_audit(cache_dir: str | Path, output_path: str | Path,
                       team_names=None) -> dict:
    """Audit every released cohort possession against original event clocks.

    Selection uses team identity only, never fitted results. Full original
    PBP CSV.gz files must already be cached; the command never replaces them.
    """
    cache = Path(cache_dir)
    teams = {name.casefold() for name in (COHORT if team_names is None else team_names)}
    result = {
        "duration_field": "last_event_time",
        "selection_rule": "All possessions belonging to configured cohort team names in both frozen seasons",
        "method": "Compare last_event_time to sum(event_length) and independently to successive source MM:SS clock differences, resetting to 20:00 at each half and 05:00 at overtime",
        "scope": "Independent elapsed-clock reconstruction from published event-level records; live NCAA pages were inaccessible; matching clocks do not prove offense attribution or every possession boundary is correct",
        "sources": [], "seasons": {}, "examples": [], "exclusions": [],
    }
    for season in (2025, 2026):
        possession_path = cache / f"ncaa_mbb_possessions_{season}.csv.gz"
        pbp_path = cache / f"ncaa_mbb_pbp_{season}.csv.gz"
        if not possession_path.exists() or not pbp_path.exists():
            raise FileNotFoundError(f"Duration audit needs cached {possession_path.name} and {pbp_path.name} in {cache}")
        checksum = _sha256(pbp_path)
        if checksum != PBP_CHECKSUMS[season]:
            raise ValueError(f"PBP checksum mismatch for {pbp_path}; expected frozen source")
        result["sources"].append({
            "season": season, "url": f"{SOURCE_BASE}/ncaa_mbb_pbp/{pbp_path.name}",
            "sha256": checksum, "bytes": pbp_path.stat().st_size,
            "published_at": PBP_PUBLISHED_AT[season],
        })
        all_possessions = []
        with gzip.open(possession_path, "rt", encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["poss_team"].casefold() not in teams:
                    continue
                all_possessions.append(row)
        selected_games = {row["contest_id"] for row in all_possessions}
        possessions = {
            (p["contest_id"], p["period"], p["poss_num"]): p
            for p in all_possessions if p["contest_id"] in selected_games
        }
        groups = defaultdict(list)
        previous_by_period = {}
        preceding_clock = {}
        duplicate_events = 0
        seen_events = set()
        with gzip.open(pbp_path, "rt", encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["contest_id"] not in selected_games:
                    continue
                period_key = (row["contest_id"], row["period"])
                key = (*period_key, row["poss_num"])
                if key in possessions:
                    event = {field: row[field] for field in EVENT_FIELDS}
                    signature = (key, tuple(event.values()))
                    duplicate_events += signature in seen_events
                    seen_events.add(signature)
                    if not groups[key]:
                        preceding_clock[key] = previous_by_period.get(period_key)
                    groups[key].append(event)
                previous_by_period[period_key] = row["clock"]
        counts = Counter()
        mismatches = []
        examples = {}
        for key, possession in possessions.items():
            events = groups[key]
            exclusion = {"season": season, "game_id": key[0], "period": int(key[1]), "order": int(key[2])}
            if not events:
                counts["missing_pbp_possessions"] += 1
                result["exclusions"].append({**exclusion, "reason": "missing_pbp"})
                continue
            try:
                audit = audit_events(events, preceding_clock[key], int(key[1]))
                duration = int(possession["last_event_time"])
            except ValueError:
                counts["invalid_clock_or_duration"] += 1
                result["exclusions"].append({**exclusion, "reason": "invalid_pbp_clock_or_duration"})
                continue
            counts["checked_possessions"] += 1
            counts["same_clock_events"] += audit["same_clock_event_count"]
            matches = duration == audit["clock_elapsed_seconds"] == audit["source_event_length_sum"]
            if audit["reverse_clock_count"]:
                matches = False
                counts["possessions_with_reverse_clock"] += 1
            counts["matching_possessions" if matches else "mismatching_possessions"] += 1
            names = " ".join(e["event_type"].lower() for e in events)
            tags = []
            if "offensive rebound" in names:
                tags.append("offensive_rebound")
                counts["possessions_with_offensive_rebound"] += 1
            if "free throw" in names:
                tags.append("free_throws")
                counts["possessions_with_free_throws"] += 1
            if audit["same_clock_event_count"]:
                tags.append("same_clock")
            if int(key[1]) > 2:
                tags.append("overtime")
            if int(key[1]) == 2 and preceding_clock[key] is None:
                tags.append("second_half_start")
            if int(key[1]) == 1 and preceding_clock[key] is None:
                tags.append("first_half_start")
            if not tags:
                tags.append("ordinary")
            evidence = {
                "season": season, "game_id": key[0], "game_date": possession["game_date"],
                "home": possession["home"], "away": possession["away"],
                "team": possession["poss_team"], "period": int(key[1]), "possession": int(key[2]),
                "source_url": f"https://stats.ncaa.org/contests/{key[0]}/play_by_play",
                "first_shot_time": possession["first_shot_time"],
                "last_event_time": duration, "preceding_clock": preceding_clock[key],
                "matches": matches, **audit, "events": events,
            }
            if not matches:
                mismatches.append(evidence)
                result["exclusions"].append({**exclusion, "reason": "reverse_pbp_clock" if audit["reverse_clock_count"] else "pbp_duration_mismatch"})
            for tag in tags:
                if tag not in examples and matches:
                    examples[tag] = {"category": tag, **evidence}
        result["seasons"][str(season)] = {
            "selected_game_ids": sorted(selected_games), "counts": dict(sorted(counts.items())),
            "cohort_possession_rows": len(all_possessions),
            "unique_possession_keys": len(possessions),
            "duplicate_possession_keys": len(all_possessions) - len(possessions),
            "duplicate_event_records": duplicate_events,
            "mismatches": mismatches,
        }
        result["examples"].extend(examples.values())
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", default="data/cache")
    parser.add_argument("--output", default="outputs/duration_audit.json")
    parser.add_argument("--offline", action="store_true", help="Require cached checksum-verified PBP files; never download")
    args = parser.parse_args()
    fetch_pbp(args.cache_dir, offline=args.offline)
    result = run_duration_audit(args.cache_dir, args.output)
    for season, details in result["seasons"].items():
        print(season, details["counts"])
    print(f"Auditable source events: {args.output}")


if __name__ == "__main__":
    main()
