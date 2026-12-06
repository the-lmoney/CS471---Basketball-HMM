"""Coach-facing claims must agree with computed evidence, including losses."""

import unittest

from tempo_scout.evaluation import evaluate
from tempo_scout.reporting import scouting_card


def possession(order, *, split="test", game="heldout", symbol="LONG"):
    return {"team": "UC Davis", "game_id": game, "game_date": "2025-11-04",
            "period": 1, "order": order, "duration": 28 if symbol == "LONG" else 8,
            "observation": symbol, "segment_id": game + ":1", "split": split}


class EvidenceBasedCardTests(unittest.TestCase):
    def setUp(self):
        # Identical emissions make the observable forecast exactly .4 while
        # the 90% FAST prior persists. These are intentionally distinct.
        self.fit = {"initial": [0.9, 0.1], "transition": [[1, 0], [0, 1]],
                    "emission": [[0.4, 0.3, 0.3], [0.4, 0.3, 0.3]],
                    "diagnostics": {"converged": False, "weakly_separated": True, "iterations": 1000}}
        train = [possession(1, split="train", game="train"), possession(2, split="train", game="train")]
        test = [possession(1), possession(2)]
        self.result = evaluate(train, test, {"UC Davis": self.fit}, bootstrap_replicates=0)
        self.manifest = {"coverage": {split: {"UC Davis": {
            "date_min": "2024-11-04" if split == "train" else "2025-11-04",
            "date_max": "2025-03-01" if split == "train" else "2026-03-01",
            "usable_games": ["train" if split == "train" else "heldout"],
            "usable_possessions": 2, "exclusions": {"missing": 0, "zero": 1},
        }} for split in ("train", "test")}}

    def test_baseline_brier_win_is_reported_even_when_accuracy_ties(self):
        metrics = self.result["metrics"]["per_team"]["UC Davis"]
        self.assertAlmostEqual(metrics["hmm"]["brier"], 0.16)
        self.assertEqual(metrics["baseline"]["brier"], 0)
        self.assertEqual(metrics["hmm"]["accuracy"], metrics["baseline"]["accuracy"])
        card = scouting_card("UC Davis", self.result, self.manifest, self.fit)
        self.assertIn("usual team QUICK rate was more dependable", card)
        self.assertNotIn("HMM had lower held-out Brier", card)
        self.assertIn("| Brier error (lower is better) | 0.1600 | 0.0000 |", card)
        self.assertIn("accuracy +0.00 percentage points; Brier +0.1600", card)

    def test_hidden_state_and_forecast_are_labeled_with_distinct_values(self):
        card = scouting_card("UC Davis", self.result, self.manifest, self.fit)
        self.assertIn("hidden P(FAST) was 90.00%", card)
        self.assertIn("observable P(next QUICK) was 40.00%", card)
        self.assertIn("Game heldout (2025-11-04), period 1, target possession 2", card)
        self.assertIn("target lasted 28 seconds (not QUICK)", card)
        self.assertIn("1 scored next-possession targets", card)

    def test_fit_and_uncertainty_warnings_survive_card_generation(self):
        card = scouting_card("UC Davis", self.result, self.manifest, self.fit)
        self.assertIn("hit the iteration limit; fit remains approximate", card)
        self.assertIn("Weak QUICK-emission separation", card)
        self.assertIn("excludes training uncertainty", card)
        self.assertIn("not a confidence interval for an individual possession", card)
        self.assertIn("do not identify when a press occurred", card)

    def test_no_scored_targets_cannot_be_presented_as_success(self):
        result = evaluate([possession(1, split="train", game="train")],
                          [possession(1)], {"UC Davis": self.fit}, bootstrap_replicates=0)
        card = scouting_card("UC Davis", result, self.manifest, self.fit)
        self.assertIn("No held-out targets were scoreable", card)
        self.assertIn("| Accuracy (higher is better) | unavailable | unavailable |", card)
        self.assertIn("No held-out forecast example is available", card)


if __name__ == "__main__":
    unittest.main()
