"""Evaluate existing prepared data/models; no retraining or downloads."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tempo_scout.evaluation import evaluate
from tempo_scout.reporting import generate_reports, save_evaluation


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="outputs", help="Directory containing possessions.csv, manifest.json and models.json")
    parser.add_argument("--reports", action="store_true", help="Also generate scouting cards and PNG figures (pip install -r requirements.txt)")
    args = parser.parse_args()
    directory = Path(args.output_dir)
    try:
        with (directory / "possessions.csv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        for row in rows:
            for field in ("period", "order", "duration"):
                row[field] = int(row[field])
        fits = json.loads((directory / "models.json").read_text(encoding="utf-8"))
        if "teams" in fits:
            fits = fits["teams"]
        result = evaluate([row for row in rows if row["split"] == "train"],
                          [row for row in rows if row["split"] == "test"], fits)
        save_evaluation(result, directory)
        if args.reports:
            manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
            generate_reports(result, manifest, fits, directory)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    print(json.dumps(result["metrics"]["pooled"], indent=2))
    print(f"Numerical evidence saved to {directory.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
