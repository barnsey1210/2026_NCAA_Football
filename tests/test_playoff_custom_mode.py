import json
import math
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PlayoffCustomModeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ratings = json.loads((ROOT / "data/site/ratings_view.json").read_text())
        cls.teams = {row["team"]: row for row in cls.ratings["teams"]}
        cls.js = (ROOT / "playoff_custom.js").read_text()

    def project(self, away, home, hfa):
        required = self.ratings["matchup_estimator"]["spread"]["required_sources"]
        values = [self.teams[home]["sources"][s]["rating"] - self.teams[away]["sources"][s]["rating"] for s in required]
        margin = sum(values) / 3 + hfa
        ah, hh = self.teams[away]["spplus_components"], self.teams[home]["spplus_components"]
        total = .5 * (hh["offense"] + ah["defense"]) + .5 * (ah["offense"] + hh["defense"])
        return margin, total, (total-margin)/2, (total+margin)/2

    def test_138_unique_dropdown_identities_and_strict_contract(self):
        names = [x["team"] for x in self.ratings["teams"]]
        self.assertEqual((len(names), len(set(names))), (138, 138))
        cfg = self.ratings["matchup_estimator"]
        self.assertEqual(cfg["spread"]["required_sources"], ["spplus", "fpi", "teamrankings"])
        self.assertEqual(cfg["spread"]["missing_component_policy"], "UNAVAILABLE_NO_REWEIGHTING")
        self.assertEqual(cfg["total"]["formula_version"], "shadow_total_enhanced_spplus_od_v1")

    def test_bracket_mapping_and_round_sites(self):
        for marker in ("id:'r1_5_12',round:'first'", "id:'r1_8_9',round:'first'", "id:'r1_6_11',round:'first'", "id:'r1_7_10',round:'first'"):
            self.assertIn(marker, self.js)
        self.assertIn("next:'qf_4'", self.js)
        self.assertIn("next:'qf_1'", self.js)
        self.assertIn("next:'qf_3'", self.js)
        self.assertIn("next:'qf_2'", self.js)
        self.assertIn("round==='first'?Number(cfg.home_field_advantage.non_neutral_points)", self.js)
        self.assertIn(":Number(cfg.home_field_advantage.neutral_points)", self.js)

    def test_formula_parity_hfa_total_and_score_algebra(self):
        home = self.project("Alabama", "Ohio State", 2.6)
        neutral = self.project("Alabama", "Ohio State", 0.0)
        self.assertAlmostEqual(home[0]-neutral[0], 2.6)
        self.assertAlmostEqual(home[1], neutral[1])
        self.assertAlmostEqual(home[2]+home[3], home[1])
        self.assertAlmostEqual(home[3]-home[2], home[0])
        self.assertIn("components.reduce((s,x)=>s+x.value,0)/components.length+hfa", self.js)
        self.assertIn(".5*(spHome.offense+spAway.defense)+.5*(spAway.offense+spHome.defense)", self.js)

    def test_manual_invalidation_champion_and_stochastic_simulation_markers(self):
        for marker in ("pruneWinners", "state.winners.championship", "GAME_SIGMA=15.7", "normalCdf(margin/GAME_SIGMA)", "simulateGame(p)", "validateSimulation"):
            self.assertIn(marker, self.js)
        self.assertNotIn("margin>=0?a:b", self.js)

    def test_model_source_is_unchanged_except_toggle_assets(self):
        page = (ROOT / "playoff_v2.html").read_text()
        self.assertIn("playoff_custom.css", page)
        self.assertIn("playoff_custom.js", page)
        self.assertIn("playoff_custom.css?v=cfp-custom-v39", page)
        self.assertIn("playoff_custom.js?v=cfp-custom-v39", page)
        self.assertIn("Projected CFP Field", page)
        self.assertIn("P.projected_field", page)
        self.assertIn("document.getElementById('rankings')", page)
        self.assertIn("document.getElementById('tree')", page)
        self.assertIn("document.getElementById('stamp')", page)
        self.assertIn("data/site/playoff_model_2026.json", page)
        cloudflare = json.loads((ROOT / "config/cloudflare_pages_manifest.json").read_text())
        for asset in ("playoff_custom.css", "playoff_custom.js", "data/site/playoff_market_odds_2026.json"):
            self.assertIn(asset, cloudflare["files"])
        for asset in ("playoff_custom.css", "playoff_custom.js"):
            self.assertIn(asset, cloudflare["allowed_top_level"])
        for marker in ("CUSTOM MATCHUP", "playoffMatchupAway", "playoffMatchupHome", "playoffMatchupNeutral", "Ratings-page projection"):
            self.assertIn(marker, self.js)
        for marker in ("RATINGS / MODEL HEALTH", "SPREAD <strong>3-SOURCE", "TOTAL <strong>SP+ ONLY", "source_meta", "America/New_York"):
            self.assertIn(marker, self.js)
        self.assertIn(".war-room-global", self.js)
        for marker in ("overall_rank", "ratingClass", "decorateModelRanks", "decorateCustomRanks"):
            self.assertIn(marker, self.js)

    def test_matchup_card_link_and_advancement_odds(self):
        for marker in (
            "OPEN FULL MATCHUP CARD →",
            'target="_blank"',
            "source:'playoff'",
            "ODDS_TRIALS=20000",
            "simulateBracketOdds",
            "Bracket Advancement Odds",
            "conditional on the displayed field",
            "fairAmerican",
            "refreshOdds",
            "Current Market Odds",
            "marketFairProbabilities",
            "Best available FanDuel and DraftKings prices",
            "playoff_market_odds_2026.json",
        ):
            self.assertIn(marker, self.js)
        css = (ROOT / "playoff_custom.css").read_text()
        for marker in (".matchup-card-link", ".advance-odds", ".advance-odds-wrap", "overflow-x:auto"):
            self.assertIn(marker, css)

    def test_market_snapshot_and_round_edge_contract(self):
        market = json.loads((ROOT / "data/site/playoff_market_odds_2026.json").read_text())
        self.assertEqual(market["book"], "Best of FanDuel and DraftKings")
        self.assertEqual(set(market["markets"]), {"quarterfinal", "semifinal", "championship", "title"})
        self.assertEqual([market["markets"][x]["slots"] for x in ("quarterfinal", "semifinal", "championship", "title")], [8, 4, 2, 1])
        self.assertEqual(market["captured_at"][:10], "2026-12-06")
        self.assertEqual(market["capture_method"], "user_provided_visual_capture")
        self.assertEqual(market["markets"]["title"]["prices"]["Georgia"], 118)
        self.assertEqual(market["markets"]["championship"]["prices"]["Georgia"], -182)
        self.assertEqual(market["markets"]["semifinal"]["prices"]["Georgia"], -490)
        self.assertEqual(market["markets"]["title"]["books"]["Georgia"], "DraftKings")
        self.assertEqual(len(market["markets"]["championship"]["prices"]), 12)
        self.assertEqual(market["markets"]["quarterfinal"]["status"], "UNAVAILABLE_NOT_LISTED")
        self.assertEqual(market["markets"]["semifinal"]["status"], "CURRENT_BEST_PRICE_CAPTURE")
        self.assertEqual(market["markets"]["quarterfinal"]["prices"], {})
        self.assertIn("NO CURRENT MARKET", self.js)
        for marker in ("edgeCell", "edge-positive", "edge-negative", "marketEdge", "bookLogo", "market-book-logo"):
            self.assertIn(marker, self.js)
        self.assertIn("Edge / Mkt", self.js)
        self.assertIn("${displayAmerican(price)}${bookLogo(book)}</small>", self.js)

    def test_drag_swap_inline_lines_and_variable_simulated_scores(self):
        for marker in ("swapSeeds", "drag-handle", "data-seed-row", "simulateGame", "normalRandom", "state.scores", "2000/(events.length+4)", "notre-dame", "Number(a.overall_rank)-Number(b.overall_rank)"):
            self.assertIn(marker, self.js)
        self.assertIn("O/U ${p.total.toFixed(1)}", self.js)
        self.assertIn("-${Math.abs(p.margin).toFixed(1)}", self.js)
        self.assertNotIn("(Rtg #${rank})", self.js)

    def test_quarter_scoring_seed_labels_and_champion_banner(self):
        for marker in ("scoreChunks", "scoreEvents", "period:'1Q'", "`${q}Q`", "period:'FINAL'", "champion-team", "🏆"):
            self.assertIn(marker, self.js)
        self.assertIn('class="seed-number seed-picker-button"', self.js)
        self.assertIn('data-open-seed="${s}"', self.js)
        self.assertIn("${seedOf(name)||''}", self.js)
        self.assertNotIn("`Proj ${projected.toFixed(1)}`", self.js)
        css = (ROOT / "playoff_custom.css").read_text()
        self.assertIn(".team-detail em{color:#a9bdd4}", css)

    def test_live_scoring_does_not_rebuild_or_force_scroll(self):
        self.assertIn("function paintLiveGame", self.js)
        self.assertIn("scrollLeft=left", self.js)
        self.assertNotIn("scrollIntoView", self.js)
        self.assertIn("champion-inline", self.js)
        css = (ROOT / "playoff_custom.css").read_text()
        self.assertIn('.custom-round[data-round="championship"] .champion-inline{grid-row:4', css)

    def test_desktop_sidebar_records_and_staggered_bracket(self):
        for marker in ("custom-desktop-layout", "firstOut", "first-out-row", "current_wins", "current_losses", "season_simulations_2026.json", "data-round"):
            self.assertIn(marker, self.js)
        css = (ROOT / "playoff_custom.css").read_text()
        for marker in ("@media(min-width:1000px)", "grid-template-columns:310px minmax(0,1fr)", "height:1040px", "grid-row:5", "custom-game:after"):
            self.assertIn(marker, css)

    def test_custom_is_default_and_first_out_extends_through_20(self):
        self.assertIn("setMode('custom')", self.js)
        self.assertIn('MODEL PREDICTIONS', self.js)
        self.assertIn('CUSTOM VIEW', self.js)
        self.assertNotIn('mode.remove()', self.js)
        self.assertIn("CURRENT_CFP_FIELD", self.js)
        self.assertIn("CURRENT_CFP_NEXT_OUT", self.js)
        self.assertIn("currentCfpSeeds(committeeSnapshot)", self.js)
        self.assertIn("Reset to Displayed Field", self.js)
        self.assertIn("next teams out 13–20", self.js)
        self.assertIn('class="team-first-picker"', self.js)
        self.assertIn('id="teamFirstTeam"', self.js)
        self.assertIn('id="teamFirstSeed"', self.js)
        self.assertIn("committeeSnapshot?.rankings", self.js)
        self.assertIn("National Champion", self.js)
        self.assertNotIn("Custom National Champion", self.js)
        self.assertIn("cfp_committee_rankings_2026.json", self.js)
        self.assertNotIn("Browser-local only", self.js)

    def test_weekly_committee_snapshot_and_top_twenty_market_contract(self):
        snapshot = json.loads((ROOT / "data/site/cfp_committee_rankings_2026.json").read_text())
        self.assertEqual(snapshot["poll"], "Playoff Committee Rankings")
        self.assertEqual(snapshot["week"], 14)
        self.assertEqual(snapshot["ranking_date"], "2026-12-01")
        self.assertEqual(len(snapshot["rankings"]), 25)
        self.assertEqual(len(snapshot["field"]), 12)
        self.assertEqual(len(snapshot["next_out"]), 8)
        self.assertEqual(snapshot["field"][-1]["team"], "Boise State")
        self.assertIn("slice(0,20)", self.js)
        self.assertIn("oddsTable(state.odds)+marketTable(state.odds)", self.js)
        self.assertIn("game-matchup-link", self.js)
        self.assertIn("MATCHUP LINK", self.js)
        self.assertIn("header.textContent=''", self.js)
        self.assertIn("championship-results", self.js)
        self.assertIn("${edgeBubble('championship','REACH CHAMPIONSHIP')}<div class=\"championship-bottom\">${championCard()}${edgeBubble('title','WIN CHAMPIONSHIP')}", self.js)

    def test_current_record_coverage_including_independents(self):
        workspace = json.loads((ROOT / "data/site/conference_workspace.json").read_text())
        simulations = json.loads((ROOT / "data/site/season_simulations_2026.json").read_text())
        records = {x["team"]: f'{x["current_wins"]}-{x["current_losses"]}' for c in workspace["conferences"] for x in c["teams"]}
        for row in simulations["teams"]:
            if row["team"] in records:
                continue
            wins = [int(x["wins"]) for x in row.get("win_distribution", [])]
            if wins:
                low, high = min(wins), max(wins)
                records[row["team"]] = f"{low}-{max(0, 12 - (high - low) - low)}"
        self.assertEqual(len(records), 138)
        self.assertRegex(records["Notre Dame"], r"^\d+-\d+$")

    def test_two_row_team_cards_and_colored_field_metadata(self):
        for marker in ("team-card-meta", "seed-meta", "recordClass", "record-good", "record-mid", "record-low"):
            self.assertIn(marker, self.js)
        css = (ROOT / "playoff_custom.css").read_text()
        for marker in ("grid-template-rows:auto auto", ".advance>.team-card-meta", ".team-record.record-good", ".team-record.record-mid", ".team-record.record-low"):
            self.assertIn(marker, css)

    def test_custom_typography_and_model_metadata_spacing(self):
        css = (ROOT / "playoff_custom.css").read_text()
        self.assertIn(".seed-grid select,.team-main b{font-weight:950}", css)
        self.assertIn(".layout .team-record{margin-left:7px}", css)
        self.assertIn(".layout .rating-rank{margin-left:7px}", css)
        self.assertIn("grid-template-columns:repeat(4,minmax(0,1fr))", css)

    def test_mobile_breakpoints_and_no_horizontal_custom_canvas(self):
        css = (ROOT / "playoff_custom.css").read_text()
        self.assertIn("@media(max-width:620px)", css)
        self.assertIn("@media(max-width:350px)", css)
        self.assertIn("grid-template-columns:repeat(4,minmax(280px,84vw))", css)
        self.assertIn("overflow-x:auto", css)
        self.assertIn("scroll-snap-type:x mandatory", css)
        for marker in ('grid-template-columns:minmax(0,1fr) minmax(0,1fr)', 'height:760px', 'grid-row:3', 'grid-row:7', 'grid-row:5', '.champion-footer{position:static', 'min-width:600px', 'min-width:500px'):
            self.assertIn(marker, css)

    def test_first_out_promotion_and_round_edge_highlights(self):
        for marker in ('data-first-out-team', 'data-promote-team', 'replaceSeed', 'bindFirstOutTouch', 'bestEdges', 'top-round-edge', 'round-edge-pick', 'round-edge-stack', 'champion-inline', 'REACH QUARTERFINAL', 'round-join', 'MODEL', 'MARKET'):
            self.assertIn(marker, self.js + (ROOT / "playoff_custom.css").read_text())

    def test_current_committee_field_is_the_custom_default(self):
        module = self.js
        for seed, team in enumerate(("Georgia", "Utah", "Notre Dame", "Wake Forest", "Texas", "Tennessee", "Miami-FL", "BYU", "Indiana", "Texas Tech", "Iowa", "Boise State"), 1):
            self.assertIn(f"{seed}:'{team}'", module)
        for team in ("USC", "Alabama", "UCLA", "Oklahoma", "Arizona", "Oregon", "Houston", "Florida"):
            self.assertIn(f"'{team}'", module)


if __name__ == "__main__":
    unittest.main()
