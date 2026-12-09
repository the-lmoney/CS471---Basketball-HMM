import copy
from pathlib import Path
import tempfile
import unittest

from tempo_scout.historical import clean_rows, duration_category, episodes, load_config, cached_asset, prepare_data


def raw(order, duration="10", team="Air Force", period="1", game="game1"):
    return {"game_date": "11/15/2024", "contest_id": game, "period": period,
            "poss_num": str(order), "poss_team": team, "home": "Air Force", "away": "Nevada",
            "home_ncaa_team_id": "590762", "away_ncaa_team_id": "590585",
            "poss_team_ncaa_team_id": "590762" if team == "Air Force" else "590585",
            "last_event_time": duration, "season": "2025"}


class HistoricalTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config()

    def clean(self, rows):
        return clean_rows(rows, 2025, "train", self.config)

    def test_duration_boundaries(self):
        for value, symbol in [(1,"QUICK"),(12,"QUICK"),(13,"NORMAL"),(22,"NORMAL"),(23,"LONG"),(60,"LONG")]:
            self.assertEqual(duration_category(str(value)), (value,symbol,None))

    def test_exclusion_reasons(self):
        for value, reason in [(None,"missing"),("","missing"),("NaN","missing"),("0","zero"),("61","over_60"),("-1","negative"),("12.5","ambiguous"),("x","ambiguous"),("inf","ambiguous")]:
            self.assertEqual(duration_category(value)[2], reason)

    def test_missing_offense_or_opponent_breaks_episode(self):
        for bad_team in ["Air Force", "Nevada"]:
            source=[raw(1),raw(2,"0",bad_team),raw(3)]
            rows,counts=self.clean(source)
            self.assertEqual(len(episodes([r for r in rows if r["team"]=="Air Force"])),2)
            self.assertEqual(counts[bad_team]["exclusions"]["zero"],1)

    def test_source_gap_and_period_and_game_reset(self):
        source=[raw(1),raw(2,team="Nevada"),raw(3),raw(5),raw(6,period="2"),raw(7,period="3"),raw(1,game="game2")]
        rows,_=self.clean(source)
        af=[r for r in rows if r["team"]=="Air Force"]
        self.assertEqual([len(e) for e in episodes(af)],[2,1,1,1,1])

    def test_exact_duplicate_collapsed_conflict_excluded(self):
        a=raw(1)
        rows,counts=self.clean([a,dict(a),raw(2,team="Nevada"),raw(3),raw(3,"11"),raw(4,team="Nevada"),raw(5)])
        self.assertEqual([r["order"] for r in rows if r["team"]=="Air Force"],[1,5])
        self.assertEqual(counts["Air Force"]["exclusions"]["duplicate"],1)
        self.assertEqual(counts["Air Force"]["exclusions"]["ambiguous"],2)
        self.assertNotEqual(rows[0]["segment_id"],rows[-1]["segment_id"])

    def test_free_throws_and_rebounds_not_split(self):
        a=raw(1,"30"); a.update(first_shot_time="12",last_event_type="Free Throw")
        rows,_=self.clean([a])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["duration"],30)
        self.assertEqual(rows[0]["observation"],"LONG")

    def test_season_date_invalid_order_rejected(self):
        for key,value in [("season","2026"),("game_date","11/15/2025"),("poss_num",""),("period","0")]:
            a=raw(1);a[key]=value
            rows,counts=self.clean([a])
            self.assertEqual(rows,[])
            self.assertEqual(counts["Air Force"]["exclusions"]["ambiguous"],1)

    def test_checksum_and_offline_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError,"Missing cached"):
                cached_asset(temp,2025,{"sha256":"bad"},offline=True)
            Path(temp,"ncaa_mbb_possessions_2025.csv.gz").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError,"Checksum mismatch"):
                cached_asset(temp,2025,{"sha256":"bad"},offline=True)

    def test_preparation_cannot_bypass_clock_audit(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError,"Missing full PBP duration audit"):
                prepare_data(temp, temp, offline=True)

    def test_conflicting_offense_id_is_excluded(self):
        a=raw(1);a["poss_team_ncaa_team_id"]="590585"
        rows,counts=self.clean([a])
        self.assertEqual(rows,[])
        self.assertEqual(counts["Air Force"]["exclusions"]["ambiguous"],1)

    def test_conflicting_matchup_rejects_game(self):
        a,b=raw(1),raw(2,team="Nevada");b["away"]="Wyoming"
        rows,_=self.clean([a,b])
        self.assertEqual(rows,[])

    def test_pbp_clock_discrepancy_excludes_and_resets(self):
        source=[raw(1),raw(2,team="Nevada"),raw(3),raw(4,team="Nevada"),raw(5)]
        rows,counts=clean_rows(source,2025,"train",self.config,
            [{"game_id":"game1","season":2025,"period":1,"order":3}])
        self.assertEqual(counts["Air Force"]["exclusions"]["ambiguous"],1)
        af=[r for r in rows if r["team"]=="Air Force"]
        self.assertEqual([r["order"] for r in af],[1,5])
        self.assertNotEqual(af[0]["segment_id"],af[1]["segment_id"])


if __name__ == "__main__":
    unittest.main()
