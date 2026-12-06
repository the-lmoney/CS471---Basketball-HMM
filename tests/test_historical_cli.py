"""Coach-facing command contracts, including useful offline failures."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tempo_scout.historical import load_config
from tempo_scout.reporting import team_slug


class HistoricalCliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable,"-m","tempo_scout",*args],capture_output=True,encoding="utf-8")

    def test_help_has_exact_setup_and_artifacts(self):
        result=self.run_cli("--help")
        self.assertEqual(result.returncode,0)
        for phrase in ("pip install -r requirements.txt","reproduce --offline","scout --team", "ledger.csv"):
            self.assertIn(phrase,result.stdout)

    def test_alias_and_self_scout_listing(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder);(path/"cards").mkdir()
            (path/"manifest.json").write_text(json.dumps({"config":load_config()}),encoding="utf-8")
            (path/"cards"/f"{team_slug('Hawaiʻi')}.md").write_text("Hawaiʻi historical scout",encoding="utf-8")
            result=self.run_cli("scout","--team","Hawaii","--output-dir",folder)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn("Hawaiʻi historical scout",result.stdout)
            listing=self.run_cli("scout","--list-teams","--output-dir",folder)
            self.assertEqual(len(listing.stdout.splitlines()),10)
            self.assertIn("Air Force (self-scout)",listing.stdout)

    def test_unknown_team_is_clear(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,"manifest.json").write_text(json.dumps({"config":load_config()}))
            result=self.run_cli("scout","--team","Duke","--output-dir",folder)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("Unknown team",result.stderr)
            self.assertNotIn("Traceback",result.stderr)

    def test_missing_outputs_is_clear(self):
        with tempfile.TemporaryDirectory() as folder:
            result=self.run_cli("scout","--team","UC Davis","--output-dir",folder)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("reproduce first",result.stderr)
            self.assertNotIn("Traceback",result.stderr)


if __name__ == "__main__":
    unittest.main()
