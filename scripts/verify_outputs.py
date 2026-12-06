"""Independently reconcile saved targets, metrics and optional cached replay.

python -m scripts.verify_outputs --output-dir outputs --compare outputs/replay
"""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path

from scripts.fit_historical import load_possessions
from tempo_scout.historical import episodes, sha256, write_json
from tempo_scout.hmm import DiscreteHMM


def verify(directory, compare=None):
    directory = Path(directory)
    rows = load_possessions(directory / "possessions.csv")
    metrics = json.loads((directory / "metrics.json").read_text(encoding="utf-8"))
    models = json.loads((directory / "models.json").read_text(encoding="utf-8"))
    coverage = json.loads((directory / "coverage.json").read_text(encoding="utf-8"))
    assert models["possessions_sha256"] == sha256(directory / "possessions.csv"), "Model input digest mismatch"
    training = [r for r in rows if r["split"] == "train"]
    testing = [r for r in rows if r["split"] == "test"]
    assert not {r["game_id"] for r in training} & {r["game_id"] for r in testing}
    with (directory / "ledger.csv").open(encoding="utf-8", newline="") as handle:
        ledger = list(csv.DictReader(handle))
    targets = {f"{r['team']}:{r['game_id']}:{r['period']}:{r['order']}": (ep, i)
               for ep in episodes(testing) for i, r in enumerate(ep) if i}
    assert len(ledger) == len(targets) == len({r["target_id"] for r in ledger})
    assert set(targets) == {r["target_id"] for r in ledger}
    for row in ledger:
        ep, i = targets[row["target_id"]]
        target, context = ep[i], ep[:i]
        assert int(row["actual"]) == (target["duration"] <= 12)
        assert int(row["duration"]) == target["duration"]
        assert json.loads(row["context_observations"]) == [r["observation"] for r in context]
        assert int(row["context_order"]) == context[-1]["order"]
        fit = models["teams"][row["team"]]
        model = DiscreteHMM(fit["initial"], fit["transition"], fit["emission"])
        posterior = model.filter_sequence([r["observation"] for r in context])[-1]
        assert math.isclose(float(row["hmm_probability"]), model.predict_next_quick(posterior), abs_tol=1e-12)
        assert math.isclose(float(row["hidden_fast"]), posterior[0], abs_tol=1e-12)
    for team in models["teams"]:
        train = [r for r in training if r["team"] == team]
        rate = sum(r["duration"] <= 12 for r in train) / len(train)
        assert all(float(r["baseline_probability"]) == rate for r in ledger if r["team"] == team)
        for split in ("train", "test"):
            c = coverage[split][team]
            assert c["source_rows"] == c["usable_possessions"] + sum(c["exclusions"].values())
        assert coverage["test"][team]["scoreable_targets"] == metrics["per_team"][team]["hmm"]["n"]
    for team in [*models["teams"], None]:
        subset = [r for r in ledger if team is None or r["team"] == team]
        saved = metrics["pooled"] if team is None else metrics["per_team"][team]
        for method in ("hmm", "baseline"):
            errors = [(float(r[method + "_probability"]) - int(r["actual"])) ** 2 for r in subset]
            cells = Counter((int(r["actual"]), int(float(r[method + "_probability"]) >= .5)) for r in subset)
            expected = {"tn": cells[0,0], "fp": cells[0,1], "fn": cells[1,0], "tp": cells[1,1]}
            assert saved[method]["confusion"] == expected
            assert saved[method]["n"] == len(subset) == sum(expected.values())
            assert math.isclose(saved[method]["brier"], math.fsum(errors)/len(errors), abs_tol=1e-12)
            assert math.isclose(saved[method]["accuracy"], (cells[0,0]+cells[1,1])/len(subset), abs_tol=1e-12)
    replay = {}
    if compare:
        for name in ("possessions.csv", "models.json", "ledger.csv", "metrics.json", "coverage.json",
                     "duration_audit.json", "game_metrics.csv", "game_variation.json", "failure_case.json"):
            replay[name] = sha256(directory/name) == sha256(Path(compare)/name)
            assert replay[name], f"Replay differs: {name}"
    result = {"validated_possessions": len(rows), "verified_forecasts": len(ledger),
              "teams": len(models["teams"]), "target_identity_and_alignment": "pass",
              "whole_game_split_isolation": "pass", "training_baselines": "pass",
              "confusion_totals_and_scores": "pass", "source_exclusion_reconciliation": "pass",
              "replay_byte_equality": replay,
              "hand_calculation": {"outcomes": [0,1], "probabilities": [.2,.6], "brier": .1, "accuracy": 1.0}}
    write_json(directory / "verification.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--compare")
    args = parser.parse_args()
    print(json.dumps(verify(args.output_dir, args.compare), indent=2))
