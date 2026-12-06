"""Independent scoring, forecast alignment, and leakage checks."""

from copy import deepcopy
import unittest

from tempo_scout.evaluation import evaluate, game_variation, score


FIT = {
    "initial": [0.5, 0.5],
    "transition": [[0.8, 0.2], [0.2, 0.8]],
    "emission": [[0.6, 0.3, 0.1], [0.1, 0.3, 0.6]],
}


def row(order, symbol, *, team="UC Davis", game="test-game", period=1,
        segment="a", split="test"):
    return {"team": team, "game_id": game, "game_date": "2025-11-04",
            "period": period, "order": order,
            "duration": {"QUICK": 8, "NORMAL": 17, "LONG": 28}[symbol],
            "observation": symbol, "segment_id": segment, "split": split}


def training(team="UC Davis"):
    return [row(i, symbol, team=team, game="train-game", split="train")
            for i, symbol in enumerate(("QUICK", "LONG", "NORMAL", "LONG"), 1)]


class ScoreTests(unittest.TestCase):
    def test_hand_calculated_brier_and_accuracy(self):
        actual = score([0, 1], [0.2, 0.6])
        self.assertAlmostEqual(actual["brier"], 0.10)
        self.assertEqual(actual["accuracy"], 1.0)
        self.assertEqual(actual["confusion"], {"tn": 1, "fp": 0, "fn": 0, "tp": 1})
        self.assertEqual(actual["quick_prevalence"], 0.5)

    def test_half_probability_is_positive_for_both_labels(self):
        actual = score([0, 1], [0.5, 0.5])
        self.assertEqual(actual["confusion"], {"tn": 0, "fp": 1, "fn": 0, "tp": 1})
        self.assertEqual(actual["accuracy"], 0.5)

    def test_invalid_probability_or_outcome_fails(self):
        for y, p in (([1], []), ([2], [0.5]), ([0], [float("nan")]),
                     ([0], [-0.1]), ([0], [1.1])):
            with self.subTest(y=y, p=p), self.assertRaises(ValueError):
                score(y, p)

    def test_empty_scores_are_missing_not_perfect(self):
        actual = score([], [])
        self.assertEqual(actual["n"], 0)
        self.assertIsNone(actual["accuracy"])
        self.assertIsNone(actual["brier"])
        self.assertEqual(sum(actual["confusion"].values()), 0)


class CausalEvaluationTests(unittest.TestCase):
    def run_evaluation(self, test, train=None, fits=None):
        return evaluate(training() if train is None else train, test,
                        {"UC Davis": FIT} if fits is None else fits,
                        bootstrap_replicates=100)

    def test_forecast_aligns_to_second_possession(self):
        result = self.run_evaluation([row(2, "QUICK"), row(4, "NORMAL"), row(6, "LONG")])
        ledger = result["ledger"]
        self.assertEqual([r["target_order"] for r in ledger], [4, 6])
        self.assertEqual([r["context_order"] for r in ledger], [2, 4])
        self.assertAlmostEqual(ledger[0]["hidden_fast"], 6 / 7)
        self.assertAlmostEqual(ledger[0]["hmm_probability"], 16 / 35)
        self.assertAlmostEqual(ledger[1]["hidden_fast"], 5 / 7)
        self.assertAlmostEqual(ledger[1]["hmm_probability"], 29 / 70)
        self.assertEqual([r["actual"] for r in ledger], [0, 0])
        self.assertTrue(all(r["baseline_probability"] == 0.25 for r in ledger))
        self.assertEqual(ledger[1]["context_observations"], ["QUICK", "NORMAL"])

    def test_target_and_future_changes_cannot_change_prior_forecasts(self):
        original = [row(2, "QUICK"), row(4, "NORMAL"), row(6, "LONG")]
        altered = [row(2, "QUICK"), row(4, "LONG"), row(6, "QUICK"), row(8, "QUICK")]
        first = self.run_evaluation(original)["ledger"][0]
        other = self.run_evaluation(altered)["ledger"][0]
        for key in ("hmm_probability", "hidden_fast", "baseline_probability", "context_observations"):
            self.assertEqual(first[key], other[key])
        self.assertEqual(first["context_observations"], ["QUICK"])

    def test_segment_period_and_game_reset(self):
        test = [row(2, "LONG"), row(4, "LONG"),
                row(8, "QUICK", segment="after-gap"), row(10, "NORMAL", segment="after-gap"),
                row(12, "QUICK", period=2), row(14, "NORMAL", period=2),
                row(2, "QUICK", game="another-game"), row(4, "NORMAL", game="another-game")]
        ledger = self.run_evaluation(test)["ledger"]
        self.assertEqual(len(ledger), 4)
        self.assertTrue(all(r["context_count"] == 1 for r in ledger))
        for forecast in ledger:
            expected = 17 / 70 if forecast["context_observation"] == "LONG" else 16 / 35
            self.assertAlmostEqual(forecast["hmm_probability"], expected)

    def test_singleton_segment_is_not_scored(self):
        result = self.run_evaluation([row(1, "QUICK")])
        self.assertEqual(result["ledger"], [])
        self.assertEqual(result["metrics"]["pooled"]["hmm"]["n"], 0)
        self.assertIsNone(result["failure_case"])

    def test_split_isolation_includes_other_offense(self):
        train = training()
        test = [row(2, "QUICK", team="Nevada", game="train-game")]
        with self.assertRaisesRegex(ValueError, "Whole-game split leakage"):
            self.run_evaluation(test, train, {"UC Davis": FIT, "Nevada": FIT})

    def test_duplicate_targets_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate possession"):
            self.run_evaluation([row(1, "QUICK"), row(1, "LONG")])

    def test_wrong_split_and_missing_training_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Expected test"):
            self.run_evaluation([row(1, "QUICK", split="train")])
        with self.assertRaisesRegex(ValueError, "No training possessions for Nevada"):
            self.run_evaluation([row(1, "QUICK", team="Nevada")])

    def test_training_majority_class_and_confusion_reconcile(self):
        result = self.run_evaluation([row(1, "QUICK"), row(2, "QUICK"),
                                      row(3, "NORMAL"), row(4, "LONG")])
        metrics = result["metrics"]
        self.assertEqual(metrics["per_team"]["UC Davis"]["training_majority_class"], 0)
        for model in ("hmm", "baseline"):
            self.assertEqual(sum(metrics["pooled"][model]["confusion"].values()), len(result["ledger"]))
            self.assertEqual(metrics["pooled"][model]["n"], 3)
            self.assertEqual(metrics["pooled"][model]["confusion"], {"tn": 2, "fp": 0, "fn": 1, "tp": 0})
        failure = result["failure_case"]
        self.assertEqual(failure["target_id"], "UC Davis:test-game:1:2")
        self.assertEqual(failure["context_observations"], ["QUICK"])
        self.assertIn("8 seconds", failure["explanation"])

    def test_baseline_learns_only_training_outcomes(self):
        first = self.run_evaluation([row(1, "QUICK"), row(2, "QUICK")])
        second = self.run_evaluation([row(1, "LONG"), row(2, "LONG")])
        self.assertEqual(first["ledger"][0]["baseline_probability"], 0.25)
        self.assertEqual(second["ledger"][0]["baseline_probability"], 0.25)

    def test_both_offenses_share_one_game_cluster(self):
        test = [row(1, "QUICK"), row(3, "LONG"),
                row(2, "QUICK", team="Nevada"), row(4, "NORMAL", team="Nevada")]
        result = self.run_evaluation(test, training() + training("Nevada"), {"UC Davis": FIT, "Nevada": FIT})
        variation = result["game_variation"]["pooled"]
        self.assertEqual(variation["hmm_accuracy"]["games"], 1)
        self.assertIsNone(variation["paired_brier_difference_95pct_game_bootstrap"])
        self.assertEqual(len(result["game_metrics"]), 2)
        self.assertEqual(result["metrics"]["pooled"]["hmm"]["n"], 2)

    def test_game_bootstrap_is_deterministic_and_counts_all_games(self):
        test = [row(1, "QUICK"), row(2, "QUICK"), row(3, "LONG"),
                row(1, "LONG", game="other"), row(2, "LONG", game="other")]
        ledger = self.run_evaluation(test)["ledger"]
        first = game_variation(ledger, bootstrap_replicates=100, seed=19)
        second = game_variation(deepcopy(ledger), bootstrap_replicates=100, seed=19)
        self.assertEqual(first, second)
        self.assertEqual(first["hmm_brier_game_wins"] + first["hmm_brier_game_ties"] + first["hmm_brier_game_losses"], 2)
        interval = first["paired_brier_difference_95pct_game_bootstrap"]
        self.assertIsNotNone(interval)
        self.assertLessEqual(interval[0], interval[1])


if __name__ == "__main__":
    unittest.main()
