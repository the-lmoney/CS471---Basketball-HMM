"""Causal held-out forecasts and paired, game-aware evaluation (standard library)."""

from __future__ import annotations

from collections import defaultdict
import math
import random
import statistics
from typing import Iterable, Mapping, Sequence

from .hmm import DiscreteHMM, OBSERVATIONS


def score(outcomes: Iterable[int], probabilities: Iterable[float]) -> dict:
    """Score observable next-QUICK outcomes; equality at 0.5 predicts QUICK."""
    outcomes, probabilities = list(outcomes), list(probabilities)
    if len(outcomes) != len(probabilities):
        raise ValueError("Outcomes and probabilities must have equal lengths.")
    if any(y not in (0, 1) for y in outcomes):
        raise ValueError("Outcomes must be binary 0/1 labels.")
    if any(not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities):
        raise ValueError("Probabilities must be finite numbers in [0, 1].")
    confusion = {"tn": 0, "fp": 0, "fn": 0, "tp": 0}
    for actual, probability in zip(outcomes, probabilities):
        predicted = int(probability >= 0.5)
        confusion[("tn", "fp", "fn", "tp")[2 * actual + predicted]] += 1
    n = len(outcomes)
    return {
        "n": n,
        "accuracy": (confusion["tn"] + confusion["tp"]) / n if n else None,
        "brier": math.fsum((p - y) ** 2 for y, p in zip(outcomes, probabilities)) / n if n else None,
        "quick_prevalence": sum(outcomes) / n if n else None,
        "confusion": confusion,
    }


def _comparison(rows: Sequence[dict]) -> dict:
    actual = [r["actual"] for r in rows]
    hmm = score(actual, (r["hmm_probability"] for r in rows))
    baseline = score(actual, (r["baseline_probability"] for r in rows))
    return {
        "hmm": hmm,
        "baseline": baseline,
        "difference_hmm_minus_baseline": {
            key: hmm[key] - baseline[key] if rows else None
            for key in ("accuracy", "brier")
        },
    }


def _distribution(values: Sequence[float]) -> dict:
    return {
        "games": len(values),
        "mean": statistics.fmean(values) if values else None,
        "sample_std": statistics.stdev(values) if len(values) > 1 else None,
        "min": min(values) if values else None,
        "max": max(values) if values else None,
    }


def _percentile(values: Sequence[float], fraction: float) -> float:
    ordered = sorted(values)
    index = (len(ordered) - 1) * fraction
    lower = math.floor(index)
    upper = math.ceil(index)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)


def game_variation(rows: Sequence[dict], *, bootstrap_replicates: int = 1000,
                   seed: int = 471) -> dict:
    """Cluster by whole game, keeping both cohort offenses in the same draw.

    CIs concern held-out game sampling variation, not a specific possession's
    probability. The model is fixed, so training/parameter uncertainty is absent.
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["game_id"]].append(row)
    comparisons = [_comparison(group) for _, group in sorted(groups.items())]
    differences = [c["difference_hmm_minus_baseline"]["brier"] for c in comparisons]
    totals = [(len(group), math.fsum(
        (r["hmm_probability"] - r["actual"]) ** 2
        - (r["baseline_probability"] - r["actual"]) ** 2 for r in group
    )) for _, group in sorted(groups.items())]
    interval = None
    if len(totals) >= 2 and bootstrap_replicates:
        rng = random.Random(seed)
        draws = []
        for _ in range(bootstrap_replicates):
            sampled = [totals[rng.randrange(len(totals))] for _ in totals]
            draws.append(math.fsum(total for _, total in sampled) / sum(n for n, _ in sampled))
        interval = [_percentile(draws, 0.025), _percentile(draws, 0.975)]
    return {
        "hmm_accuracy": _distribution([c["hmm"]["accuracy"] for c in comparisons]),
        "baseline_accuracy": _distribution([c["baseline"]["accuracy"] for c in comparisons]),
        "hmm_brier": _distribution([c["hmm"]["brier"] for c in comparisons]),
        "baseline_brier": _distribution([c["baseline"]["brier"] for c in comparisons]),
        "paired_brier_difference": _distribution(differences),
        "hmm_brier_game_wins": sum(d < -1e-12 for d in differences),
        "hmm_brier_game_ties": sum(abs(d) <= 1e-12 for d in differences),
        "hmm_brier_game_losses": sum(d > 1e-12 for d in differences),
        "paired_brier_difference_95pct_game_bootstrap": interval,
        "bootstrap_replicates": bootstrap_replicates,
        "bootstrap_seed": seed,
        "uncertainty_scope": "Whole-game resampling with fitted models held fixed; excludes training uncertainty. Both offenses from a game stay together.",
    }


def _validate_rows(rows: Sequence[dict], split: str) -> None:
    seen = set()
    for row in rows:
        if row.get("split", split) != split:
            raise ValueError(f"Expected {split} rows, found {row.get('split')!r}.")
        key = (row["team"], str(row["game_id"]), int(row["period"]), int(row["order"]))
        if key in seen:
            raise ValueError(f"Duplicate possession identity: {key!r}.")
        seen.add(key)
        if row["observation"] not in OBSERVATIONS:
            raise ValueError(f"Invalid observation: {row['observation']!r}.")
        if not row.get("segment_id"):
            raise ValueError("Every possession must have an explicit segment_id.")


def _condition(model: DiscreteHMM, prior: Sequence[float], observation: str) -> tuple:
    # Reuse the checkpoint's direct-first-observation update without applying
    # a second transition. predict_next_state() supplies subsequent priors.
    update = DiscreteHMM(initial=prior, transition=model.transition, emission=model.emission)
    return update.filter_sequence((observation,))[0]


def evaluate(train_rows: Iterable[dict], test_rows: Iterable[dict],
             fits: Mapping[str, dict], *, bootstrap_replicates: int = 1000,
             seed: int = 471) -> dict:
    """Create one ledger, then score both models on those identical target IDs.

    Each team/game/period/segment's first possession supplies context only.
    Parameters and the constant baseline come exclusively from training rows.
    """
    if not isinstance(bootstrap_replicates, int) or bootstrap_replicates < 0:
        raise ValueError("bootstrap_replicates must be a nonnegative integer.")
    train_rows, test_rows = list(train_rows), list(test_rows)
    _validate_rows(train_rows, "train")
    _validate_rows(test_rows, "test")
    overlap = {str(r["game_id"]) for r in train_rows} & {str(r["game_id"]) for r in test_rows}
    if overlap:
        raise ValueError(f"Whole-game split leakage: {sorted(overlap)!r} occurs in both splits.")
    train_by_team: dict[str, list[dict]] = defaultdict(list)
    for row in train_rows:
        train_by_team[row["team"]].append(row)
    teams = sorted(set(train_by_team) | {row["team"] for row in test_rows})
    baselines, models = {}, {}
    for team in teams:
        if not train_by_team[team]:
            raise ValueError(f"No training possessions for {team}; a baseline cannot be estimated.")
        if team not in fits:
            raise ValueError(f"No fitted HMM for {team}.")
        baselines[team] = sum(r["observation"] == "QUICK" for r in train_by_team[team]) / len(train_by_team[team])
        fit = fits[team]
        models[team] = DiscreteHMM(initial=fit["initial"], transition=fit["transition"], emission=fit["emission"])
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in test_rows:
        groups[(row["team"], str(row["game_id"]), int(row["period"]), str(row["segment_id"]))].append(row)
    ledger = []
    for (team, game, period, segment), rows in sorted(groups.items()):
        rows.sort(key=lambda r: int(r["order"]))
        model = models[team]
        context = rows[0]
        observations = [context["observation"]]
        posterior = model.filter_sequence(observations)[0]
        for target in rows[1:]:
            # Fix the prediction from the observed context BEFORE reading the
            # target's duration or category. No smoothing is used at inference.
            probability = model.predict_next_quick(posterior)
            next_prior = model.predict_next_state(posterior)
            forecast = {
                "team": team, "game_id": game, "game_date": target["game_date"],
                "period": period, "segment_id": segment,
                "context_order": int(context["order"]),
                "context_observation": context["observation"],
                "context_count": len(observations),
                "context_observations": observations.copy(),
                "target_order": int(target["order"]),
                "target_id": f"{team}:{game}:{period}:{int(target['order'])}",
                "hmm_probability": probability,
                "baseline_probability": baselines[team],
                "hidden_fast": posterior[0],
            }
            forecast["actual"] = int(target["observation"] == "QUICK")
            forecast["duration"] = int(target["duration"])
            ledger.append(forecast)
            posterior = _condition(model, next_prior, target["observation"])
            observations.append(target["observation"])
            context = target
    ledger.sort(key=lambda r: (r["team"], r["game_id"], r["period"], r["target_order"]))
    if len({row["target_id"] for row in ledger}) != len(ledger):
        raise ValueError("Prediction ledger contains duplicate target IDs.")
    by_team: dict[str, list[dict]] = defaultdict(list)
    by_game: dict[tuple, list[dict]] = defaultdict(list)
    for row in ledger:
        by_team[row["team"]].append(row)
        by_game[(row["team"], row["game_id"])].append(row)
    team_metrics = {}
    for team in teams:
        team_metrics[team] = {
            **_comparison(by_team[team]),
            "training_quick_rate": baselines[team],
            "training_majority_class": int(baselines[team] >= 0.5),
            "training_possessions": len(train_by_team[team]),
            "training_games": len({r["game_id"] for r in train_by_team[team]}),
            "held_out_usable_games": len({r["game_id"] for r in test_rows if r["team"] == team}),
            "held_out_scored_games": len({r["game_id"] for r in by_team[team]}),
        }
    misses = [r for r in ledger if int(r["hmm_probability"] >= 0.5) != r["actual"]]
    # A fixed chronological/team ordering selects an identifiable miss without
    # selecting the most dramatic one or hiding the total failure rate.
    failure_case = min(misses, key=lambda r: (r["game_date"], r["game_id"], r["team"], r["period"], r["target_order"])).copy() if misses else None
    if failure_case:
        failure_case["explanation"] = (
            f"After {failure_case['context_count']} observed possessions in this segment "
            f"({', '.join(failure_case['context_observations'])}), the HMM assigned "
            f"{failure_case['hmm_probability']:.6f} to next QUICK and predicted "
            f"{'QUICK' if failure_case['hmm_probability'] >= 0.5 else 'not QUICK'}. "
            f"Target possession {failure_case['target_order']} lasted {failure_case['duration']} seconds "
            f"and was {'QUICK' if failure_case['actual'] else 'not QUICK'}. "
            "The model saw only prior duration categories in this segment; it had no press, lineup, or intended-tempo label."
        )
    return {
        "metrics": {
            "per_team": team_metrics,
            "pooled": _comparison(ledger),
            "comparison_convention": "Differences are HMM minus baseline. Positive accuracy is better; negative Brier is better. Both classify QUICK at p >= 0.5. Pooled scores weight possessions equally.",
            "target": "Whether the next offensive possession lasted 1-12 seconds; no observed intended-tempo state labels exist.",
        },
        "ledger": ledger,
        "game_metrics": [{"team": team, "game_id": game, "game_date": rows[0]["game_date"], **_comparison(rows)}
                         for (team, game), rows in sorted(by_game.items())],
        "game_variation": {
            "per_team": {team: game_variation(by_team[team], bootstrap_replicates=bootstrap_replicates, seed=seed) for team in teams},
            "pooled": game_variation(ledger, bootstrap_replicates=bootstrap_replicates, seed=seed),
        },
        "failure_case": failure_case,
    }
