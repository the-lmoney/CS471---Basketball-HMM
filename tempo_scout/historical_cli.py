"""Historical orchestration and coach-facing terminal commands."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .historical import CONFIG_PATH, cached_asset, load_config, prepare_data, sha256, write_json

SETUP_HELP = """Setup (Python 3.10+), from the repository root:
  python -m venv .venv
  .venv\\Scripts\\python -m pip install -r requirements.txt  (Windows)
  .venv/bin/python -m pip install -r requirements.txt       (macOS/Linux)
Use that environment's python for the following commands:
  python -m tempo_scout reproduce
  python -m tempo_scout reproduce --offline --output-dir outputs/replay
  python -m tempo_scout scout --team "UC Davis"
  python -m unittest discover -s tests -v
Inputs: data/cache/*.csv.gz (about 239 MB compressed; first run downloads).
Outputs: outputs/manifest.json, coverage.json, duration_audit.json, possessions.csv,
  models.json, ledger.csv, metrics.json, game_metrics.csv, game_variation.json,
  failure_case.json, baseline_comparison.png, heldout_trace.png, cards/*.md.
The fixed synthetic demo needs no installed dependencies or downloads.
"""


def add_commands(subparsers):
    reproduce = subparsers.add_parser("reproduce", help="download/cache, audit, fit and evaluate historical seasons",
                                     description="Train 2024-25; hold out 2025-26. Every run refits from frozen settings.",
                                     epilog=SETUP_HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    reproduce.add_argument("--cache-dir", default="data/cache")
    reproduce.add_argument("--output-dir", default="outputs")
    reproduce.add_argument("--config", default=str(CONFIG_PATH), help="JSON team IDs/aliases, frozen source checksums, fit settings")
    reproduce.add_argument("--offline", action="store_true", help="require cached files; never access the network")
    scout = subparsers.add_parser("scout", help="select an opponent or Air Force self-scout",
                                 description="Read measured held-out reliability and a real historical forecast.")
    scout.add_argument("--team", help="school name or configured alias, e.g. UC Davis, Hawaii, SJSU")
    scout.add_argument("--list-teams", action="store_true")
    scout.add_argument("--output-dir", default="outputs")
    scout.add_argument("--sequence", help="optional new QUICK,NORMAL,LONG observations; explicitly unscored scenario")


def reproduce(args):
    from .duration_audit import fetch_pbp, run_duration_audit
    from scripts.fit_historical import fit_historical
    from .evaluation import evaluate
    from .reporting import generate_reports, save_evaluation
    # Fail before spending minutes auditing if optional plotting dependency is missing.
    try:
        import matplotlib  # noqa: F401
    except ImportError as error:
        raise ValueError("Historical figures require: python -m pip install -r requirements.txt") from error
    config = load_config(args.config)
    if (config["train_season"], config["test_season"]) != (2025, 2026):
        raise ValueError("This frozen experiment requires asset 2025 train and asset 2026 test.")
    destination = Path(args.output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    print("1/5 Verify frozen possession and play-by-play downloads", flush=True)
    for season in (config["train_season"], config["test_season"]):
        cached_asset(args.cache_dir, season, config["assets"][str(season)], offline=args.offline)
    fetch_pbp(args.cache_dir, offline=args.offline)
    print("2/5 Reconstruct durations from original PBP clocks (all cohort possessions)", flush=True)
    source_names = {alias for team in config["teams"] for alias in team["aliases"]}
    run_duration_audit(args.cache_dir, destination / "duration_audit.json", team_names=source_names)
    rows, manifest = prepare_data(args.cache_dir, destination, config_path=args.config, offline=args.offline)
    print(f"3/5 Fit ten independent training-only HMMs from {len(rows)} validated rows", flush=True)
    models = fit_historical(destination, args.config)
    print("4/5 Forecast held-out targets causally and score identical baseline targets", flush=True)
    result = evaluate([r for r in rows if r["split"] == "train"],
                      [r for r in rows if r["split"] == "test"], models["teams"])
    save_evaluation(result, destination)
    print("5/5 Generate ten scouting cards and presentation figures", flush=True)
    generate_reports(result, manifest, models["teams"], destination)
    artifact_names = ["possessions.csv", "models.json", "ledger.csv", "metrics.json",
                      "game_metrics.csv", "game_variation.json", "failure_case.json", "duration_audit.json"]
    write_json(destination / "numerical_checksums.json", {name: sha256(destination / name) for name in artifact_names})
    pooled = result["metrics"]["pooled"]
    print(f"Held-out targets: {pooled['hmm']['n']}; HMM/Baseline Brier: "
          f"{pooled['hmm']['brier']:.6f}/{pooled['baseline']['brier']:.6f}; "
          f"accuracy: {pooled['hmm']['accuracy']:.4%}/{pooled['baseline']['accuracy']:.4%}")
    print(f"Complete: {destination.resolve()}")
    return 0


def scout(args):
    from .reporting import team_slug
    destination = Path(args.output_dir)
    manifest_path = destination / "manifest.json"
    if not manifest_path.exists():
        raise ValueError(f"Missing {manifest_path}. Run python -m tempo_scout reproduce first.")
    config = json.loads(manifest_path.read_text(encoding="utf-8"))["config"]
    if args.list_teams:
        print("\n".join(team["name"] + (" (self-scout)" if team["name"] == "Air Force" else "") for team in config["teams"]))
        return 0
    if not args.team:
        raise ValueError('Select --team "UC Davis" or use --list-teams.')
    selected = next((t["name"] for t in config["teams"] if args.team.strip().casefold() in
                     {a.casefold() for a in [t["name"], *t["aliases"]]}), None)
    if selected is None:
        raise ValueError(f"Unknown team {args.team!r}. Use scout --list-teams for the ten schools.")
    card = destination / "cards" / f"{team_slug(selected)}.md"
    if not card.exists():
        raise ValueError(f"Missing {card}. Run python -m tempo_scout reproduce first.")
    print(card.read_text(encoding="utf-8").rstrip())
    if args.sequence:
        from .__main__ import parse_sequence
        from .training import model_from_fit
        observations = parse_sequence(args.sequence)
        fits = json.loads((destination / "models.json").read_text(encoding="utf-8"))["teams"]
        model = model_from_fit(fits[selected])
        posterior = model.filter_sequence(observations)[-1]
        print("\nUNSCORED SCENARIO using the fitted historical model; observations supplied by you.")
        print(f"Hidden P(FAST now): {posterior[0]:.6f}")
        print(f"Observable P(next QUICK, 1-12 seconds): {model.predict_next_quick(posterior):.6f}")
        print("Reset this sequence at each game, period or data gap. These are different probabilities.")
    return 0
