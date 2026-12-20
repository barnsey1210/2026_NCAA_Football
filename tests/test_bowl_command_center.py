import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BowlCommandCenterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.board = json.loads((ROOT / "data/canonical/bowl_schedule_2026.json").read_text())
        cls.matrix = json.loads((ROOT / "data/site/war_room_market_matrix.json").read_text())
        cls.portal = json.loads((ROOT / "data/canonical/cfbdepth_bowl_transfer_portal_2026.json").read_text())
        cls.page = (ROOT / "war-room.html").read_text()

    def test_bowl_board_is_loaded_as_one_scope(self):
        self.assertEqual(self.board["week_label"], "Bowls")
        self.assertEqual(len(self.board["games"]), 44)
        rows = [row for row in self.matrix["games"] if str(row.get("week")) == "99"]
        self.assertEqual(len(rows), len(self.board["games"]))
        self.assertTrue(all(row.get("bowl_name") for row in rows))

    def test_completed_cfp_scores_and_quarterfinals_reach_matrix(self):
        cfp = {row["game_id"]: row for row in self.matrix["games"] if row["game_id"].startswith("cfp-2026-")}
        finals = {"indiana-byu": (21, 31), "iowa-tennessee": (25, 24),
                  "boise-state-texas": (18, 44), "texas-tech-miami": (33, 35)}
        for matchup, score in finals.items():
            row = cfp[f"cfp-2026-first-round-{matchup}"]
            self.assertEqual(row["live_status"], "final")
            self.assertEqual((row["live_away_score"], row["live_home_score"]), score)
        for bowl in ("fiesta", "cotton", "peach", "rose"):
            row = cfp[f"cfp-2026-quarterfinal-{bowl}"]
            self.assertTrue(row["neutral_site"])
            self.assertEqual(row["assignment_status"], "OFFICIAL")

    def test_only_fully_confirmed_assignments_are_published(self):
        self.assertEqual(self.board["board_status"], "OFFICIAL")
        self.assertTrue(all(row["assignment_status"] == "OFFICIAL" for row in self.board["games"]))
        self.assertTrue(all(row.get("away_team") and row.get("home_team") for row in self.board["games"]))
        self.assertFalse(any("TBD" in (row["away_team"], row["home_team"]) for row in self.board["games"]))

    def test_confirmed_puerto_rico_bowl_replaces_projections(self):
        rows = [row for row in self.board["games"] if "Puerto Rico Bowl" in row["bowl_name"]]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["away_team"], "Delaware")
        self.assertEqual(rows[0]["home_team"], "Miami-OH")
        self.assertEqual(rows[0]["kickoff_time"], "2026-12-22T18:30:00Z")
        self.assertEqual(rows[0]["assignment_status"], "OFFICIAL")
        teams = [team for row in self.board["games"] for team in (row["away_team"], row["home_team"])]
        self.assertEqual(teams.count("Miami-OH"), 1)
        self.assertEqual(teams.count("Delaware"), 1)

    def test_portal_counts_cover_every_bowl_team(self):
        requested = self.portal["coverage"]["requested"]
        self.assertEqual(self.portal["coverage"]["available"], requested)
        self.assertEqual(self.portal["coverage"]["unresolved"], [])

    def test_member_portal_players_are_attached_and_rating_sorted(self):
        memphis = self.portal["teams"]["Memphis"]
        self.assertEqual(memphis["players"][0]["player"], "Marcus Stokes")
        self.assertEqual(memphis["players"][0]["rating"], 15.82)
        ratings = [row["rating"] for row in memphis["players"]]
        self.assertEqual(ratings, sorted(ratings, reverse=True))

    def test_command_center_has_bowl_availability_controls(self):
        self.assertIn("String(w)==='99'?'BOWLS'", self.page)
        self.assertIn('data-filter="AVAILABILITY">OPT-OUTS', self.page)
        self.assertIn('data-filter="PORTAL">PORTAL', self.page)
        self.assertIn("renderAvailabilityPanel", self.page)
        self.assertIn("renderPortalPanel", self.page)
        self.assertIn("gameCalendarDate(game)", self.page)
        self.assertIn("PORTAL ${portalCount}", self.page)

    def test_confirmed_bowl_dates_are_available_for_display_and_sorting(self):
        self.assertTrue(all(row.get("date") for row in self.board["games"]))
        self.assertIn("new Date(gameCalendarDate(a) || 0).getTime()", self.page)

    def test_bowls_are_default_and_date_only_values_do_not_shift_timezone(self):
        self.assertIn("let ACTIVE_WEEK = '99';", self.page)
        self.assertIn("const dateOnly=raw.match", self.page)

    def test_availability_is_freshness_labeled_and_rating_sorted(self):
        availability = json.loads((ROOT / "data/site/bowl_player_availability_2026.json").read_text())
        self.assertTrue(availability.get("checked_at"))
        self.assertIn("sort((a,b)=>Number(b.rating||0)-Number(a.rating||0))", self.page)
        self.assertIn("Source checked", self.page)


if __name__ == "__main__":
    unittest.main()
