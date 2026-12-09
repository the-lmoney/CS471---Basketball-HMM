"""Fit every configured school using the frozen training season only."""
from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path

from tempo_scout.historical import (
    CONFIG_PATH, duration_category, episodes, load_config, sha256, write_json,
)
from tempo_scout.training import fit_hmm


def load_possessions(path):
    """Read the normalized application ledger, preserving numeric sort order."""
    with Path(path).open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"team", "season", "split", "game_id", "game_date", "period",
                    "order", "offense", "opponent", "duration", "observation", "segment_id"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{path} is not a validated possession ledger; run preparation first.")
        rows = []
        seen = set()
        for line, raw in enumerate(reader, start=2):
            row = dict(raw)
            try:
                for key in ("season", "period", "order", "duration"):
                    row[key] = int(row[key])
                date.fromisoformat(row["game_date"])
                if row["period"] < 1 or row["order"] < 1:
                    raise ValueError("period/order must be positive")
                duration, symbol, reason = duration_category(row["duration"])
                if reason or symbol != row["observation"]:
                    raise ValueError("duration and observation disagree")
                if row["split"] not in ("train", "test"):
                    raise ValueError("unknown split")
                if not all(row[k] for k in ("team", "game_id", "segment_id", "opponent")):
                    raise ValueError("missing identity")
                if row["offense"] != row["team"]:
                    raise ValueError("offense does not match team")
                identity = (row["team"], row["game_id"], row["period"], row["order"])
                if identity in seen:
                    raise ValueError("duplicate target identity")
                seen.add(identity)
            except (TypeError, ValueError) as error:
                raise ValueError(f"Invalid possession at {path}:{line}: {error}") from error
            rows.append(row)
    if not rows:
        raise ValueError(f"No usable possessions in {path}.")
    return rows


def fit_models(rows, config):
    """Return team fits; held-out values are never passed to Baum-Welch."""
    teams = [team["name"] for team in config["teams"]]
    games = {"train": set(), "test": set()}
    for row in rows:
        if row["team"] not in teams:
            raise ValueError(f"Unconfigured team {row['team']!r} in possession ledger.")
        if row["split"] not in games:
            raise ValueError(f"Unknown split {row['split']!r}.")
        expected_season = config[f"{row['split']}_season"]
        if row["season"] != expected_season:
            raise ValueError(f"Wrong season for {row['split']} row in game {row['game_id']}.")
        games[row["split"]].add(row["game_id"])
    if games["train"] & games["test"]:
        raise ValueError("A whole game occurs in both train and test splits.")
    fitted = {}
    for team in teams:
        training = [row for row in rows if row["team"] == team and row["split"] == "train"]
        if not training:
            raise ValueError(f"No usable training possessions for {team}.")
        if not any(row["team"] == team and row["split"] == "test" for row in rows):
            raise ValueError(f"No usable held-out possessions for {team}.")
        sequences = episodes(training)
        fit = fit_hmm([[row["observation"] for row in episode] for episode in sequences],
                      **config["fit"])
        quick = sum(row["observation"] == "QUICK" for row in training)
        game_ids = sorted({row["game_id"] for row in training})
        fit["training"] = {"season": config["train_season"], "games": len(game_ids),
                           "game_ids": game_ids, "observations": len(training),
                           "episodes": len(sequences), "quick_count": quick,
                           "quick_fraction": quick / len(training),
                           "date_min": min(row["game_date"] for row in training),
                           "date_max": max(row["game_date"] for row in training)}
        fitted[team] = fit
    return fitted


def fit_historical(output_dir="outputs", config_path=CONFIG_PATH):
    output_dir = Path(output_dir)
    config = load_config(config_path)
    ledger = output_dir / "possessions.csv"
    if not ledger.exists():
        raise ValueError(f"Missing {ledger}; run python -m tempo_scout.historical first.")
    fitted = fit_models(load_possessions(ledger), config)
    artifact = {"config_sha256": sha256(config_path), "possessions_sha256": sha256(ledger),
                "train_season": config["train_season"], "teams": fitted}
    write_json(output_dir / "models.json", artifact)
    return artifact


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Fit all ten team HMMs on asset 2025 only, using frozen config settings.",
        epilog="Run from the repository: python -m scripts.fit_historical --output-dir outputs. "
               "Input: outputs/possessions.csv. Output: outputs/models.json. No extra packages.")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--config", default=str(CONFIG_PATH))
    args = parser.parse_args(argv)
    try:
        result = fit_historical(args.output_dir, args.config)
    except (OSError, ValueError, ArithmeticError) as error:
        parser.error(str(error))
    for team, fit in result["teams"].items():
        diagnostics = fit["diagnostics"]
        print(f"{team}: {fit['training']['games']} train games, "
              f"{diagnostics['observations']} observations, {diagnostics['episodes']} episodes; "
              f"iterations={diagnostics['iterations']}, converged={diagnostics['converged']}, "
              f"QUICK emission gap={diagnostics['quick_emission_separation']:.4f}")
    print(f"Saved {Path(args.output_dir) / 'models.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
