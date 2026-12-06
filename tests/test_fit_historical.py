import copy
import csv
from pathlib import Path
import tempfile
import unittest

from scripts.fit_historical import fit_models, load_possessions


def fixture_row(split, order=1, observation="QUICK"):
    season = 2025 if split == "train" else 2026
    return {"team": "Air Force", "season": season, "split": split,
            "game_id": f"game-{season}", "game_date": f"{season - 1}-11-15",
            "period": 1, "order": order, "offense": "Air Force", "opponent": "Nevada",
            "duration": 10 if observation == "QUICK" else 20,
            "observation": observation, "segment_id": f"Air Force:game-{season}:1:1"}


class HistoricalFitTests(unittest.TestCase):
    def setUp(self):
        self.config = {"teams": [{"name": "Air Force"}], "train_season": 2025,
                       "test_season": 2026,
                       "fit": {"restarts": 1, "max_iterations": 3}}
        self.rows = [fixture_row("train", 1), fixture_row("train", 3, "NORMAL"),
                     fixture_row("test", 1), fixture_row("test", 3)]

    def test_held_out_outcomes_cannot_change_fitted_parameters_or_baseline(self):
        first = fit_models(self.rows, self.config)
        changed = copy.deepcopy(self.rows)
        changed[-1].update(observation="NORMAL", duration=20)
        self.assertEqual(first, fit_models(changed, self.config))
        self.assertEqual(first["Air Force"]["training"]["quick_fraction"], .5)
        self.assertEqual(first["Air Force"]["training"]["observations"], 2)

    def test_whole_game_split_isolation_includes_both_offenses(self):
        changed = copy.deepcopy(self.rows)
        changed[-1]["game_id"] = changed[0]["game_id"]
        with self.assertRaisesRegex(ValueError, "whole game"):
            fit_models(changed, self.config)

    def test_missing_school_fails_instead_of_synthetic_fallback(self):
        config = copy.deepcopy(self.config)
        config["teams"].append({"name": "UC Davis"})
        with self.assertRaisesRegex(ValueError, "No usable training.*UC Davis"):
            fit_models(self.rows, config)
        with self.assertRaisesRegex(ValueError, "held-out"):
            fit_models(self.rows[:2], self.config)

    def test_season_mismatch_rejected(self):
        changed = copy.deepcopy(self.rows)
        changed[0]["season"] = 2026
        with self.assertRaisesRegex(ValueError, "Wrong season"):
            fit_models(changed, self.config)

    def test_ledger_reader_preserves_integer_sort_and_rejects_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "possessions.csv"
            def save(rows):
                with path.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
            save([fixture_row("train", 2), fixture_row("train", 10)])
            loaded = load_possessions(path)
            self.assertEqual([row["order"] for row in loaded], [2, 10])
            self.assertTrue(all(isinstance(row["period"], int) for row in loaded))
            save([fixture_row("train"), fixture_row("train")])
            with self.assertRaisesRegex(ValueError, "duplicate target"):
                load_possessions(path)


if __name__ == "__main__":
    unittest.main()
