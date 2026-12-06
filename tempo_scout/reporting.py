"""Generate coach-facing cards and figures from the saved experiment results."""

from __future__ import annotations

from collections import defaultdict
import csv
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata


def team_slug(team: str) -> str:
    """Stable portable card filenames, including Hawaiʻi and San José State."""
    plain = unicodedata.normalize("NFKD", team).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", plain.lower()).strip("_")


def _json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n")


def save_evaluation(result: dict, output_dir="outputs") -> dict:
    """Write all numerical evidence, without requiring the plotting dependency."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    ledger = result["ledger"]
    ledger_fields = list(ledger[0]) if ledger else [
        "team", "game_id", "game_date", "period", "segment_id", "context_order",
        "context_observation", "context_count", "context_observations", "target_order",
        "target_id", "hmm_probability", "baseline_probability", "hidden_fast", "actual", "duration",
    ]
    with (output_dir / "ledger.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=ledger_fields, lineterminator="\n")
        writer.writeheader()
        for row in ledger:
            writer.writerow({**row, "context_observations": json.dumps(row["context_observations"], separators=(",", ":"))})
    for name in ("metrics", "game_variation", "failure_case"):
        _json(output_dir / f"{name}.json", result[name])
    fields = ["team", "game_id", "game_date", "n", "quick_prevalence"]
    fields += [f"{model}_{metric}" for model in ("hmm", "baseline") for metric in ("accuracy", "brier", "tn", "fp", "fn", "tp")]
    fields += ["accuracy_difference_hmm_minus_baseline", "brier_difference_hmm_minus_baseline"]
    with (output_dir / "game_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for game in result["game_metrics"]:
            flat = {key: game[key] for key in ("team", "game_id", "game_date")}
            flat.update(n=game["hmm"]["n"], quick_prevalence=game["hmm"]["quick_prevalence"])
            for model in ("hmm", "baseline"):
                for metric in ("accuracy", "brier"):
                    flat[f"{model}_{metric}"] = game[model][metric]
                for cell, value in game[model]["confusion"].items():
                    flat[f"{model}_{cell}"] = value
            for metric in ("accuracy", "brier"):
                flat[f"{metric}_difference_hmm_minus_baseline"] = game["difference_hmm_minus_baseline"][metric]
            writer.writerow(flat)
    return {name: str(output_dir / name) for name in (
        "ledger.csv", "metrics.json", "game_metrics.csv", "game_variation.json", "failure_case.json")}


def _percent(value) -> str:
    return "unavailable" if value is None else f"{100 * value:.2f}%"


def _number(value, places=4) -> str:
    return "unavailable" if value is None else f"{value:.{places}f}"


def _example(rows: list[dict]) -> dict | None:
    ordered = sorted(rows, key=lambda r: (r["game_date"], r["game_id"], r["period"], r["target_order"]))
    return next((row for row in ordered if row["context_count"] == 3), ordered[0] if ordered else None)


def scouting_card(team: str, result: dict, manifest: dict, fit: dict) -> str:
    """One concise generated application output, based only on actual evidence."""
    metrics = result["metrics"]["per_team"][team]
    variation = result["game_variation"]["per_team"][team]
    train = manifest["coverage"]["train"][team]
    test = manifest["coverage"]["test"][team]
    rows = [row for row in result["ledger"] if row["team"] == team]
    example = _example(rows)
    role = "Air Force self-scout" if team == "Air Force" else "Air Force opponent scout"
    diagnostics = fit["diagnostics"]
    fit_note = "converged" if diagnostics["converged"] else "hit the iteration limit; fit remains approximate"
    state_note = "Weak QUICK-emission separation: interpret the hidden labels cautiously." if diagnostics["weakly_separated"] else "Hidden labels describe duration patterns, not observed coaching intent."
    difference = metrics["difference_hmm_minus_baseline"]["brier"]
    if difference is None:
        takeaway = "No held-out targets were scoreable; do not rely on an untested forecast."
    elif difference > 1e-12:
        takeaway = "The usual team QUICK rate was more dependable by held-out Brier score. Start scouting from that rate; use HMM changes only as a prompt for film review."
    elif difference < -1e-12:
        takeaway = "The HMM had lower held-out Brier error. Use its forecast as a modest adjustment to the usual team rate, with the game-to-game uncertainty below in mind."
    else:
        takeaway = "The HMM tied the usual team rate in held-out Brier error. Prefer the simpler rate until additional evidence supports a useful adjustment."
    interval = variation["paired_brier_difference_95pct_game_bootstrap"]
    if interval is None:
        uncertainty = "Too few scored games for a game-bootstrap interval."
    else:
        uncertainty = (f"95% game-bootstrap interval for HMM minus baseline Brier: [{interval[0]:+.4f}, {interval[1]:+.4f}]. "
                       + ("It crosses zero: the measured difference is uncertain across games." if interval[0] <= 0 <= interval[1]
                          else "This interval excludes zero in these held-out games."))
    if example:
        predicted = "QUICK" if example["hmm_probability"] >= 0.5 else "not QUICK"
        outcome = "QUICK" if example["actual"] else "not QUICK"
        example_text = (
            f"Game {example['game_id']} ({example['game_date']}), period {example['period']}, target possession {example['target_order']}: "
            f"after {', '.join(example['context_observations'])}, hidden P(FAST) was {_percent(example['hidden_fast'])}; "
            f"observable P(next QUICK) was {_percent(example['hmm_probability'])} (usual-rate baseline {_percent(example['baseline_probability'])}). "
            f"The prediction was {predicted}; the target lasted {example['duration']} seconds ({outcome})."
        )
    else:
        example_text = "No held-out forecast example is available."
    excluded_train = sum(train["exclusions"].values())
    excluded_test = sum(test["exclusions"].values())
    accuracy_difference = metrics["difference_hmm_minus_baseline"]["accuracy"]
    accuracy_change = "unavailable" if accuracy_difference is None else f"{accuracy_difference * 100:+.2f} percentage points"
    brier_change = "unavailable" if difference is None else f"{difference:+.4f}"
    return (
        f"# {team} | {role}\n\n"
        f"Training: {train['date_min']} to {train['date_max']}; {len(train['usable_games'])} usable games, {train['usable_possessions']:,} possessions. "
        f"Held out: {test['date_min']} to {test['date_max']}; {len(test['usable_games'])} usable games, {test['usable_possessions']:,} possessions, "
        f"{metrics['hmm']['n']:,} scored next-possession targets. Excluded source rows: {excluded_train:,} train / {excluded_test:,} test.\n\n"
        f"**Usual QUICK rate:** {_percent(metrics['training_quick_rate'])} in training; {_percent(metrics['hmm']['quick_prevalence'])} among held-out targets. "
        "QUICK means 1–12 seconds; NORMAL 13–22; LONG 23–60.\n\n"
        f"**Fitted tempo pattern:** QUICK emission {_percent(fit['emission'][0][0])} in hidden FAST and {_percent(fit['emission'][1][0])} in hidden CONTROLLED. "
        f"State persistence to the next offensive possession: FAST {_percent(fit['transition'][0][0])}, CONTROLLED {_percent(fit['transition'][1][1])}. "
        f"Chosen fit {fit_note} after {diagnostics['iterations']} iterations. {state_note}\n\n"
        f"**Real forecast:** {example_text}\n\n"
        "| Held-out measure | HMM | Training-rate baseline |\n"
        "|---|---:|---:|\n"
        f"| Accuracy (higher is better) | {_percent(metrics['hmm']['accuracy'])} | {_percent(metrics['baseline']['accuracy'])} |\n"
        f"| Brier error (lower is better) | {_number(metrics['hmm']['brier'])} | {_number(metrics['baseline']['brier'])} |\n\n"
        f"HMM minus baseline: accuracy {accuracy_change}; Brier {brier_change}. Both classify QUICK at p ≥ 0.5.\n\n"
        f"**Confidence:** {uncertainty} HMM Brier across games ranged {_number(variation['hmm_brier']['min'])}–{_number(variation['hmm_brier']['max'])}; "
        f"sample SD {_number(variation['hmm_brier']['sample_std'])}. The interval holds fitted models fixed and excludes training uncertainty; "
        "it is not a confidence interval for an individual possession.\n\n"
        f"**Practical takeaway:** {takeaway} Pressure effectiveness is a question for film review: these duration-only inputs do not identify when a press occurred.\n"
    )


def _plotting():
    # Avoid depending on write access to the user's home-directory font cache.
    # Honor an explicitly supplied Matplotlib configuration directory.
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "tempo-scout-matplotlib"))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as error:
        raise ValueError("Figures require matplotlib==3.10.0. Install with: python -m pip install -r requirements.txt") from error
    return plt


def _comparison_figure(result: dict, output_dir: Path, plt) -> None:
    teams = sorted(result["metrics"]["per_team"])
    labels = teams + ["POOLED"]
    summaries = [result["metrics"]["per_team"][team] for team in teams] + [result["metrics"]["pooled"]]
    height = max(5.0, len(labels) * 0.48 + 2.0)
    fig, axes = plt.subplots(1, 2, figsize=(13, height), sharey=True)
    y = list(range(len(labels)))
    for ax, measure, title in zip(axes, ("brier", "accuracy"), ("Brier error · lower is better", "Accuracy · higher is better")):
        for model, shift, color, label in (("hmm", -0.17, "#1976a3", "Fitted two-state HMM"),
                                         ("baseline", 0.17, "#b56935", "Training QUICK-rate baseline")):
            values = [summary[model][measure] if summary[model][measure] is not None else float("nan") for summary in summaries]
            ax.barh([value + shift for value in y], values, height=0.31, color=color, label=label)
        ax.set_title(title, fontsize=12, pad=12)
        ax.grid(axis="x", color="#dce3e8", linewidth=0.7)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.set_xlabel("Mean squared probability error" if measure == "brier" else "Fraction correct at p ≥ 0.5")
        if measure == "accuracy":
            ax.set_xlim(0, 1)
    axes[0].set_yticks(y, labels)
    axes[0].invert_yaxis()
    handles, legend_labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, legend_labels, loc="upper center", bbox_to_anchor=(0.5, 0.925), frameon=False, ncol=2)
    pooled = result["metrics"]["pooled"]
    fig.suptitle("Air Force tempo intelligence | held-out 2025–26", fontsize=16, fontweight="bold", y=0.98)
    fig.text(0.5, 0.01, f"{pooled['hmm']['n']:,} identical next-possession targets · trained on 2024–25 · first possession in each segment supplies context only",
             ha="center", fontsize=9, color="#46545f")
    fig.tight_layout(rect=(0, 0.035, 1, 0.855))
    fig.savefig(output_dir / "baseline_comparison.png", dpi=170, metadata={"Software": "tempo_scout"})
    plt.close(fig)


def _trace_figure(result: dict, output_dir: Path, plt) -> dict | None:
    preferred = [row for row in result["ledger"] if row["team"] == "UC Davis"]
    candidates = preferred or result["ledger"]
    example = _example(candidates)
    if example is None:
        return None
    rows = [row for row in candidates if row["team"] == example["team"] and row["game_id"] == example["game_id"]]
    periods = sorted({row["period"] for row in rows})
    fig, axes = plt.subplots(len(periods), 1, figsize=(13, 3.2 * len(periods)), sharey=True, squeeze=False)
    for ax, period in zip(axes[:, 0], periods):
        groups = defaultdict(list)
        period_rows = sorted((row for row in rows if row["period"] == period), key=lambda row: row["target_order"])
        for row in period_rows:
            groups[row["segment_id"]].append(row)
        for index, (_, segment) in enumerate(groups.items()):
            orders = [row["target_order"] for row in segment]
            ax.plot(orders, [row["hmm_probability"] for row in segment], color="#1976a3", marker="o", markersize=3,
                    linewidth=1.6, label="P(next QUICK), HMM" if index == 0 else None)
            ax.plot(orders, [row["baseline_probability"] for row in segment], color="#b56935", linestyle="--", linewidth=1.6,
                    label="Training-rate baseline" if index == 0 else None)
            if index > 0:
                ax.axvline(orders[0] - 0.5, color="#9baab5", linestyle=":", linewidth=1,
                           label="New segment after excluded/gap context" if index == 1 else None)
        ax.scatter([row["target_order"] for row in period_rows], [row["actual"] for row in period_rows], color="#253642",
                   marker="x", s=25, zorder=5, label="Observed target (1 = QUICK, 0 = not QUICK)")
        ax.axhline(0.5, color="#a7b1b9", linewidth=0.7, alpha=0.8)
        ax.set_ylim(-0.08, 1.08)
        ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
        ax.set_ylabel("Probability / outcome")
        ax.set_title(f"Period {period} · {len(period_rows)} scored target possessions", loc="left", fontsize=11)
        ax.set_xlabel("Target possession number in source game (both offenses share numbering)")
        ax.grid(axis="y", color="#e0e6eb", linewidth=0.7)
        ax.spines[["top", "right"]].set_visible(False)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.015), ncol=2, frameon=False, fontsize=9)
    fig.suptitle(f"{example['team']} | held-out game {example['game_id']} | {example['game_date']}", fontsize=15, fontweight="bold", y=0.99)
    fig.text(0.5, 0.945, "Each forecast uses only earlier possessions in its segment. Lines stop at resets; each period starts fresh.", ha="center", fontsize=10)
    fig.tight_layout(rect=(0, 0.115, 1, 0.92))
    fig.savefig(output_dir / "heldout_trace.png", dpi=170, metadata={"Software": "tempo_scout"})
    plt.close(fig)
    identity = {key: example[key] for key in ("team", "game_id", "game_date")}
    identity.update(scored_targets=len(rows), periods=periods, x_axis="target_order", series="hmm_probability, baseline_probability, actual")
    _json(output_dir / "heldout_trace.json", identity)
    return identity


def generate_reports(result: dict, manifest: dict, fits: dict, output_dir="outputs") -> dict:
    """Write deterministic cards and scientific PNG figures from one ledger."""
    output_dir = Path(output_dir)
    cards_dir = output_dir / "cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    cards = {}
    for team in sorted(result["metrics"]["per_team"]):
        path = cards_dir / f"{team_slug(team)}.md"
        path.write_text(scouting_card(team, result, manifest, fits[team]), encoding="utf-8", newline="\n")
        cards[team] = str(path)
    plt = _plotting()
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10, "axes.titleweight": "bold", "figure.facecolor": "white"}):
        _comparison_figure(result, output_dir, plt)
        trace = _trace_figure(result, output_dir, plt)
    return {"cards": cards, "baseline_comparison": str(output_dir / "baseline_comparison.png"),
            "heldout_trace": str(output_dir / "heldout_trace.png") if trace else None, "trace_game": trace}
