#!/usr/bin/env python3

import csv
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "war-room.html"
CONTROL_CONFIG = ROOT / "config/war_room_control_plane.json"
control_config = json.loads(CONTROL_CONFIG.read_text()) if CONTROL_CONFIG.exists() else {}
CONTROL_BASE_URL = control_config.get("control_base_url")
POLL_SECONDS = max(1, int(control_config.get("browser_version_poll_seconds", 2)))


def normalized_team_name(value):
    ascii_value = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", ascii_value.lower())


def load_team_abbreviations():
    """Load presentation abbreviations from the canonical ESPN team lookup."""
    lookup_path = ROOT / "logos/espn_team_lookup.csv"
    matrix_path = ROOT / "data/site/war_room_market_matrix.json"
    if not lookup_path.exists() or not matrix_path.exists():
        return {}

    matrix = json.loads(matrix_path.read_text())
    teams = {
        game.get(side)
        for game in matrix.get("games", [])
        for side in ("away_team", "home_team")
        if game.get(side)
    }
    with lookup_path.open(newline="", encoding="utf-8") as handle:
        lookup = list(csv.DictReader(handle))

    abbreviations = {}
    for team in sorted(teams):
        canonical = normalized_team_name(team)
        exact = [
            row for row in lookup
            if normalized_team_name(row.get("shortDisplayName")) == canonical
        ]
        candidates = exact or [
            row for row in lookup
            if normalized_team_name(row.get("displayName", "")).startswith(canonical)
        ]
        if len(candidates) == 1 and candidates[0].get("abbreviation"):
            abbreviations[team] = candidates[0]["abbreviation"]
    return abbreviations


TEAM_ABBREVIATIONS = load_team_abbreviations()

HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2026 NCAAF War Room</title>

<style>
:root{
  --bg:#071019;
  --panel:#0c1722;
  --panel2:#101d29;
  --line:#263849;
  --line2:#33495c;
  --text:#e7edf4;
  --muted:#8294a6;
  --green:#39e89a;
  --yellow:#f4cd4b;
  --red:#ff5d70;
  --cyan:#45d9ed;
  --blue:#4fa3ff;
  --purple:#b67cff;
}

*{box-sizing:border-box}

body{
  margin:0;
  background:var(--bg);
  color:var(--text);
  font-family:
    ui-monospace,
    SFMono-Regular,
    Menlo,
    Monaco,
    Consolas,
    monospace;
  font-size:13px;
}

button,select{
  font:inherit;
}

.wr-shell{
  min-height:100vh;
}

.wr-top{
  position:relative;
  display:flex;
  align-items:center;
  justify-content:space-between;
  gap:8px;
  min-height:40px;
  padding:4px 8px 12px;
  border-bottom:1px solid var(--line);
  background:#060c12;
}

.wr-title{
  font-size:16px;
  font-weight:900;
  letter-spacing:1.5px;
}

.wr-title span{
  color:var(--green);
}

.wr-top-left,
.wr-top-right{
  display:flex;
  align-items:center;
  gap:6px;
  flex-wrap:nowrap;
}
.wr-top-left{min-width:0}
.wr-top-right{margin-left:auto;white-space:nowrap}

.wr-inline-health{
  display:flex;
  gap:10px;
  color:var(--muted);
  font-weight:800;
}

.dot{
  display:inline-block;
  width:8px;
  height:8px;
  border-radius:50%;
  margin-right:5px;
  background:var(--muted);
  box-shadow:0 0 8px currentColor;
}

.dot.GREEN{background:var(--green);color:var(--green)}
.dot.YELLOW{background:var(--yellow);color:var(--yellow)}
.dot.RED{background:var(--red);color:var(--red)}
.dot.GRAY{background:var(--muted);color:var(--muted)}

.wr-btn{
  border:1px solid var(--line2);
  background:#0c1722;
  color:var(--text);
  border-radius:4px;
  padding:5px 7px;
  font-size:10px;
  cursor:pointer;
}

.wr-btn:hover{
  border-color:var(--green);
}

.wr-btn.refresh{
  color:var(--green);
  border-color:#147a59;
}

.wr-btn.acquire{
  color:var(--yellow);
  border-color:#9b741d;
}
.wr-btn:disabled{
  cursor:not-allowed;
  opacity:.65;
}

.ratings-health-strip{
  position:relative;
}

.ratings-health-content{
  display:flex;
  align-items:center;
  flex:1 1 auto;
  min-width:0;
}

.ratings-model-mode{
  display:flex;
  align-items:center;
  gap:12px;
  margin-left:auto;
  flex:0 0 auto;
}


.ratings-model-notes{
  display:flex;
  flex-direction:column;
  justify-content:center;
  gap:2px;
  max-width:590px;
  min-width:0;
  margin-right:2px;
}
.ratings-model-note{
  display:flex;
  align-items:center;
  gap:6px;
  min-width:0;
  color:#8ea2b4;
  font-size:8px;
  font-weight:750;
  line-height:1.15;
  white-space:nowrap;
}
.auto-model-copy{
  display:flex;
  flex-direction:column;
  gap:1px;
  min-width:0;
  line-height:1.1;
}

.auto-model-copy > span{
  white-space:nowrap;
}

.ratings-model-note-label{
  flex:0 0 auto;
  color:#59dfff;
  font-size:8px;
  font-weight:950;
  letter-spacing:.06em;
}
.ratings-model-mode .hfa-note{
  white-space:nowrap;
}

.model-mode-control{
  display:flex;
  align-items:center;
  gap:6px;
  padding:4px 6px;
  border:1px solid var(--line2);
  background:#08121b;
}

.model-mode-label{
  color:var(--muted);
  font-size:10px;
  font-weight:950;
  letter-spacing:.5px;
  white-space:nowrap;
}

.model-mode-btn{
  min-width:66px;
  min-height:30px;
  border:1px solid var(--line2);
  background:#07111a;
  color:var(--muted);
  padding:5px 11px;
  cursor:pointer;
  font-size:12px;
  font-weight:950;
  letter-spacing:.4px;
}

.model-mode-btn.active{
  color:#06120d;
  background:var(--green);
  border-color:var(--green);
  box-shadow:
    0 0 0 1px rgba(57,232,154,.35),
    0 0 10px rgba(57,232,154,.22);
}

.model-mode-btn.manual.active{
  color:#06120d;
  background:var(--green);
  border-color:var(--green);
}

.manual-source-panel{
  position:absolute;
  right:8px;
  top:100%;
  z-index:40;
  min-width:330px;
  padding:8px;
  border:1px solid var(--line2);
  background:#08121b;
  box-shadow:0 8px 24px rgba(0,0,0,.45);
}

.manual-source-panel[hidden]{
  display:none;
}

.manual-source-row{
  display:flex;
  align-items:center;
  gap:8px;
  margin:5px 0;
  flex-wrap:wrap;
}

.manual-source-title{
  width:52px;
  color:var(--muted);
  font-size:9px;
  font-weight:900;
}

.manual-source-option{
  display:inline-flex;
  align-items:center;
  gap:3px;
  color:var(--text);
  font-size:9px;
  white-space:nowrap;
}

.manual-source-actions{
  display:flex;
  justify-content:flex-end;
  gap:5px;
  margin-top:7px;
  padding-top:6px;
  border-top:1px solid var(--line);
}

.manual-source-status{
  margin-right:auto;
  align-self:center;
  color:var(--muted);
  font-size:8px;
}

.operator-status{
  position:absolute;
  right:9px;
  bottom:1px;
  color:var(--muted);
  font-size:8px;
  text-align:right;
  min-height:9px;
}

.summary-grid{
  display:grid;
  grid-template-columns:1.1fr 1.25fr 1.25fr .65fr 1fr 1fr;
  gap:3px;
  padding:3px 4px 2px;
}

.summary-box{
  min-height:38px;
  border:1px solid var(--line);
  background:var(--panel);
  padding:4px 7px;
}

.summary-label{
  color:var(--muted);
  font-size:9px;
  text-transform:uppercase;
}

.summary-value{
  margin-top:2px;
  font-weight:900;
  font-size:13px;
}

.green{color:var(--green)}
.yellow{color:var(--yellow)}
.red{color:var(--red)}
.cyan{color:var(--cyan)}
.muted{color:var(--muted)}

.health-strip{
  display:flex;
  align-items:center;
  gap:8px;
  flex-wrap:wrap;
  padding:4px 8px;
  margin:0 4px 2px;
  border:1px solid var(--line);
  background:var(--panel);
}

.health-title{
  color:var(--muted);
  font-size:10px;
  font-weight:900;
  letter-spacing:.7px;
  margin-right:3px;
}

.health-book{
  white-space:nowrap;
  font-weight:800;
}

.health-detail{
  color:var(--muted);
  font-weight:500;
  font-size:10px;
}

.ratings-health-strip{
  margin-top:0;
  display:flex;
  align-items:flex-start;
  gap:6px 10px;
  min-width:0;
  width:100%;
}

.ratings-health-strip > .health-title{
  flex:0 0 auto;
}

.ratings-health-content{
  flex:1 1 auto;
  min-width:0;
  overflow:hidden;
}

.ratings-health-content .model-health-row{
  flex-wrap:wrap;
}

.ratings-model-mode{
  flex:0 0 auto;
  margin-left:auto;
  white-space:nowrap;
}

.hfa-note{
  align-self:center;
  justify-self:end;
  white-space:nowrap;
  color:var(--muted);
  font-size:10px;
  font-weight:900;
  letter-spacing:.5px;
  padding-right:4px;
}

.hfa-note strong{
  color:var(--text);
  font-size:12px;
}

.model-health-rows{
  display:grid;
  gap:3px;
  min-width:0;
}

.model-health-row{
  display:flex;
  align-items:center;
  gap:8px;
  flex-wrap:wrap;
  min-width:0;
}

.model-health-label{
  min-width:132px;
  font-size:9px;
  font-weight:900;
  letter-spacing:.3px;
}

.health-status{
  font-size:9px;
  font-weight:900;
  margin-left:3px;
}

.health-status.GREEN{color:var(--green)}
.health-status.YELLOW{color:var(--yellow)}
.health-status.RED{color:var(--red)}
.health-status.GRAY{color:var(--muted)}

.spread-label{
  font-size:9px;
  letter-spacing:-.2px;
}

.command-grid{
  display:grid;
  grid-template-columns:minmax(0, 1fr) 330px;
  gap:4px;
  margin:2px 4px;
  min-height:320px;
}

.main-panel{
  margin:0;
  border:1px solid var(--line);
  background:var(--panel);
  min-width:0;
  min-height:0;
  display:flex;
  flex-direction:column;
  overflow:hidden;
}

.right-rail{
  border:1px solid var(--line);
  background:var(--panel);
  min-width:0;
  min-height:0;
  display:flex;
  flex-direction:column;
  overflow:hidden;
}

.rail-section{
  border-bottom:1px solid var(--line);
}

.rail-title{
  padding:8px 10px;
  font-weight:900;
  letter-spacing:1px;
  border-bottom:1px solid var(--line);
  display:flex;
  align-items:center;
  justify-content:space-between;
  gap:8px;
}
.activity-updated{color:var(--muted);font-size:9px;font-weight:800;letter-spacing:0;white-space:nowrap}

.rail-row{
  display:grid;
  grid-template-columns:72px 1fr;
  gap:8px;
  padding:8px 10px;
  border-bottom:1px solid #1c2d3c;
  line-height:1.25;
}

.rail-key{
  color:var(--muted);
  font-size:11px;
}

.rail-value{
  font-weight:800;
}

.activity-summary{padding:8px 10px;border-bottom:1px solid var(--line);font-size:11px;font-weight:900;line-height:1.45}
.activity-summary-label{display:block;color:var(--muted);font-size:9px;letter-spacing:.7px}
.activity-summary{
  border-left:3px solid #385269;
  background:linear-gradient(180deg,rgba(255,255,255,.035),rgba(255,255,255,.012));
}
.activity-summary.has-activity{
  border-left-color:#ff9c55;
  background:linear-gradient(90deg,rgba(255,116,85,.16),rgba(255,156,85,.055));
}
.activity-summary.has-edge{
  border-left-color:var(--green);
  background:linear-gradient(90deg,rgba(57,232,154,.20),rgba(57,232,154,.055));
  box-shadow:inset 0 0 0 1px rgba(57,232,154,.22);
}
.activity-summary-values{
  display:flex;
  flex-wrap:wrap;
  gap:4px 7px;
  margin-top:4px;
}
.activity-summary-chip{
  display:inline-flex;
  align-items:center;
  gap:3px;
  padding:2px 5px;
  border:1px solid rgba(255,255,255,.12);
  border-radius:4px;
  background:rgba(0,0,0,.15);
  font-size:9px;
  font-weight:950;
}
.activity-summary-chip strong{
  font-size:11px;
  color:#eef7ff;
}
.activity-summary-chip.edge{
  color:var(--green);
  border-color:rgba(57,232,154,.38);
}
.activity-summary-chip.edge strong{color:var(--green)}
.activity-summary-chip.lost{
  color:#ff7b7b;
  border-color:rgba(255,105,105,.35);
}
.activity-summary-chip.lost strong{color:#ff7b7b}
.activity-no-change{
  display:block;
  margin-top:2px;
  color:#8396a7;
  font-size:9px;
  font-weight:900;
}
.activity-focus{display:none;padding:7px 9px;border-bottom:1px solid var(--line);background:rgba(66,217,255,.055)}
.activity-focus.active{display:block}
.activity-focus-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
.activity-focus-game{min-width:0;color:var(--cyan);font-size:11px;font-weight:900;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.activity-clear{border:0;background:transparent;color:var(--muted);font-size:9px;font-weight:900;cursor:pointer;white-space:nowrap}
.activity-clear:hover{color:var(--cyan)}
.activity-filters{display:flex;gap:4px;padding:6px;border-bottom:1px solid var(--line);flex-wrap:wrap}
.activity-filter{border:1px solid var(--line2);background:#09131d;color:var(--muted);border-radius:10px;padding:3px 7px;font-size:9px;font-weight:900;cursor:pointer}
.activity-filter.active{border-color:var(--green);color:var(--green)}
.team-search{
  width:150px;
  min-width:105px;
  height:27px;
  border:1px solid var(--line2);
  border-radius:6px;
  background:#09131d;
  color:var(--text);
  padding:0 8px;
  font-size:9px;
  font-weight:850;
  outline:none;
}
.team-search::placeholder{color:#738596}
.team-search:focus{border-color:var(--cyan);box-shadow:0 0 0 1px rgba(66,217,255,.18)}
.context-panel{padding:7px 8px 12px;font-size:9px;line-height:1.25}
.context-section{margin-bottom:10px}
.context-section:last-child{margin-bottom:0}
.context-title{
  margin-bottom:5px;
  color:var(--cyan);
  font-size:9px;
  font-weight:950;
  letter-spacing:.6px;
}
.coach-card{
  margin-bottom:7px;
  padding:6px;
  border:1px solid #203445;
  border-radius:7px;
  background:#09141e;
}
.coach-head{display:flex;align-items:flex-start;justify-content:space-between;gap:5px;margin-bottom:4px}
.coach-name{color:#eef7ff;font-size:10px;font-weight:950}
.coach-team-stack{
  display:flex;
  flex-direction:column;
  align-items:flex-end;
  gap:3px;
}
.coach-team{color:#eef7ff;font-size:8px;font-weight:850}
.coach-team-logo{
  width:24px;
  height:24px;
  object-fit:contain;
  display:block;
}
.coach-period{margin-top:2px;color:#afbeca}
.coach-period strong{color:#eef7ff}
.coach-role{
  margin-top:5px;
  padding-top:4px;
  border-top:1px solid #1d3040;
}
.coach-role-title{color:#eef7ff;font-size:8px;font-weight:950;letter-spacing:.45px}
.signal-card{
  margin-bottom:5px;
  padding:5px 6px;
  border-left:2px solid var(--green);
  background:#09141e;
}
.signal-head{display:flex;align-items:center;justify-content:space-between;gap:5px}
.signal-title{color:#eef7ff;font-weight:950}
.signal-meta{color:var(--muted);font-size:8px;white-space:nowrap}
.signal-detail{margin-top:2px;color:#aebdca;font-size:8px;line-height:1.28}
.team-context-head{
  display:flex;
  align-items:baseline;
  justify-content:space-between;
  gap:5px;
  margin-bottom:4px;
}
.team-context-name{color:#eef7ff;font-size:10px;font-weight:950}
.team-context-record{color:var(--yellow);font-size:8px;font-weight:900}
.team-table-wrap{overflow-x:auto}
.team-context-table{
  width:100%;
  table-layout:fixed;
  border-collapse:collapse;
  font-size:8px;
  white-space:nowrap;
}
.team-context-table th{
  padding:3px 2px;
  border-bottom:1px solid #294052;
  color:#7f95a8;
  text-align:right;
  font-size:7px;
  font-weight:950;
}
.team-context-table th:nth-child(1),
.team-context-table th:nth-child(2){text-align:left}

/* DATE */
.team-context-table th:nth-child(1),
.team-context-table td:nth-child(1){width:34px}

/* OPP gets all available space */
.team-context-table th:nth-child(2),
.team-context-table td:nth-child(2){
  width:auto;
  overflow:visible;
  text-overflow:clip;
}

/* OVR / OFF / DEF */
.team-context-table th:nth-child(3),
.team-context-table td:nth-child(3),
.team-context-table th:nth-child(4),
.team-context-table td:nth-child(4),
.team-context-table th:nth-child(5),
.team-context-table td:nth-child(5){width:27px}

/* SCORE */
.team-context-table th:nth-child(6),
.team-context-table td:nth-child(6){width:44px}

/* ATS / O-U */
.team-context-table th:nth-child(7),
.team-context-table td:nth-child(7),
.team-context-table th:nth-child(8),
.team-context-table td:nth-child(8){width:24px}

.team-context-table td{
  padding:3px 2px;
  border-bottom:1px solid #172937;
  color:#c5d2dc;
  text-align:right;
}
.team-context-table td:nth-child(1),
.team-context-table td:nth-child(2){text-align:left}
.team-context-table .completed{color:#eef7ff}
.team-context-table .bye{
  background:linear-gradient(90deg,rgba(66,217,255,.055),rgba(66,217,255,.015));
}
.team-context-table .bye td{
  color:#75899a;
  font-style:italic;
}
.team-context-table .bye td:nth-child(2){
  color:#9fb4c5;
  font-weight:950;
  letter-spacing:.45px;
}
.rank-tier-1{color:#39e89a!important;font-weight:950}
.rank-tier-2{color:#a9df6a!important;font-weight:950}
.rank-tier-3{color:#f4cd4b!important;font-weight:950}
.rank-tier-4{color:#f28c45!important;font-weight:950}
.rank-tier-5{color:#ff626f!important;font-weight:950}

.bet-good{color:#39e89a!important;font-weight:950}
.bet-mid{color:#f4cd4b!important;font-weight:950}
.bet-bad{color:#ff626f!important;font-weight:950}
.bet-neutral{color:#91a5b5!important}

.context-empty{padding:14px 8px;color:var(--muted);font-size:9px}
.activity-summary.hidden{display:none}
.activity-kind.edge{color:var(--green)}

td.cell-hot-market{
  background:rgba(255,93,72,.21)!important;
  box-shadow:inset 0 0 0 2px rgba(255,105,89,.72)!important;
}
td.cell-hot-edge-new{
  background:rgba(57,232,154,.25)!important;
  box-shadow:inset 0 0 0 2px rgba(57,232,154,.90)!important;
}
td.cell-hot-edge{
  background:rgba(57,232,154,.15)!important;
  box-shadow:inset 0 0 0 1px rgba(57,232,154,.68)!important;
}
td.cell-hot-edge-lost{
  background:rgba(255,105,105,.19)!important;
  box-shadow:inset 0 0 0 2px rgba(255,105,105,.68)!important;
}
.cell-change-badge{
  display:block;
  margin:0 auto 2px;
  width:max-content;
  padding:1px 4px;
  border-radius:3px;
  font-size:7px;
  font-weight:950;
  letter-spacing:.3px;
  line-height:1.15;
}
.cell-change-badge.market{background:#ff6b59;color:#071017}
.cell-change-badge.edge{background:var(--green);color:#04130d}
.cell-change-badge.lost{background:#ff6969;color:#150606}
.activity-snapshot{display:none;padding:5px 8px;border-bottom:1px solid var(--line);background:rgba(66,217,255,.035);font-size:9px;line-height:1.28}
.activity-snapshot.active{display:block}


.snapshot-opener-box{
  margin:4px 0 7px;
  padding:7px 8px;
  border:1px solid rgba(66,217,255,.30);
  background:rgba(35,91,122,.22);
  border-radius:4px;
}
.snapshot-market-section{
  padding:6px 0 8px;
  border-bottom:1px solid rgba(104,132,157,.22);
}
.snapshot-market-section-title{
  color:#59dfff;
  font-size:9px;
  font-weight:950;
  letter-spacing:.08em;
  margin-bottom:5px;
}
.snapshot-open-row{
  padding:3px 0 5px;
}
.snapshot-open-row+.snapshot-open-row{
  border-top:1px solid rgba(115,174,204,.16);
  padding-top:6px;
}
.snapshot-open-kind,
.snapshot-current-kind{
  color:#87a7bd;
  font-size:8px;
  font-weight:900;
  letter-spacing:.06em;
}
.snapshot-open-value,
.snapshot-current-value,
.snapshot-book-value{
  color:#edf5fb;
  font-size:10px;
  font-weight:900;
  line-height:1.25;
}
.snapshot-open-meta,
.snapshot-current-meta,
.snapshot-book-time{
  color:#91a6b7;
  font-size:8px;
  font-weight:750;
  line-height:1.3;
  margin-top:1px;
}
.snapshot-book-row{
  padding:5px 0 6px;
  border-bottom:1px solid rgba(104,132,157,.13);
}
.snapshot-book-row:last-child{
  border-bottom:0;
}
.snapshot-book-top{
  display:flex;
  align-items:center;
  gap:6px;
}
.snapshot-book-name{
  color:#67e0ff;
  font-size:9px;
  font-weight:950;
}
.snapshot-book-market{
  color:#7f94a6;
  font-size:8px;
  font-weight:850;
}


.snapshot-postgame-grid{
  display:grid;
  grid-template-columns:1fr 1fr;
  gap:6px;
  padding-top:4px;
}
.snapshot-postgame-card{
  padding:7px;
  border-radius:4px;
  border:1px solid rgba(120,145,165,.25);
  min-width:0;
}
.snapshot-postgame-card.win{
  background:rgba(23,126,85,.18);
  border-color:rgba(57,220,153,.35);
}
.snapshot-postgame-card.loss{
  background:rgba(145,55,61,.18);
  border-color:rgba(255,95,105,.32);
}
.snapshot-postgame-card.unknown{
  background:rgba(85,101,116,.14);
}
.snapshot-postgame-team{
  color:#eef6fb;
  font-size:9px;
  font-weight:950;
  margin-bottom:4px;
}
.snapshot-postgame-result{
  color:#aebdca;
  font-size:8px;
  font-weight:750;
  line-height:1.35;
}
.snapshot-postgame-card.win .snapshot-postgame-result{color:#72e6b0}
.snapshot-postgame-card.loss .snapshot-postgame-result{color:#ff9199}

.snapshot-latest-move-card{
  margin:0 0 7px;
  padding:7px 8px;
  border:1px solid rgba(255,190,75,.38);
  background:rgba(128,86,24,.18);
  border-radius:4px;
}
.snapshot-latest-move-head{
  display:flex;
  justify-content:space-between;
  align-items:center;
  gap:8px;
  margin-bottom:3px;
}
.snapshot-latest-move-head span{
  color:#ffd166;
  font-size:9px;
  font-weight:950;
  letter-spacing:.07em;
}
.snapshot-latest-move-head time{
  color:#aab7c3;
  font-size:8px;
  font-weight:700;
}
.snapshot-latest-move-meta{
  color:#66dcff;
  font-size:8px;
  font-weight:900;
  margin-bottom:2px;
}
.snapshot-latest-move-value{
  color:#ffffff;
  font-size:10px;
  font-weight:950;
  line-height:1.25;
}
.snapshot-book-grid{
  display:grid;
  grid-template-columns:1fr;
  gap:4px;
}
.snapshot-book-card{
  padding:6px 7px;
  border:1px solid rgba(130,150,168,.22);
  border-radius:4px;
}
.snapshot-book-card.dk{background:rgba(42,92,58,.20)}
.snapshot-book-card.fd{background:rgba(36,85,137,.20)}
.snapshot-book-card.mgm{background:rgba(115,91,38,.20)}
.snapshot-book-card.czr{background:rgba(67,85,105,.24)}
.snapshot-book-card.pinn{background:rgba(108,55,92,.20)}
.snapshot-book-card-head{
  display:flex;
  justify-content:space-between;
  align-items:center;
  gap:6px;
  margin-bottom:4px;
  color:#eaf4fb;
  font-size:9px;
  font-weight:950;
}
.snapshot-book-card-head time{
  color:#8298aa;
  font-size:8px;
  font-weight:700;
}
.snapshot-book-card-market{
  display:grid;
  grid-template-columns:48px 1fr;
  gap:5px;
  align-items:center;
  line-height:1.25;
}
.snapshot-book-card-market span{
  color:#7890a4;
  font-size:8px;
  font-weight:900;
}
.snapshot-book-card-market strong{
  color:#edf5fb;
  font-size:9px;
  font-weight:900;
}
.snapshot-current-box{
  border-bottom:0;
}
.snapshot-current-row{
  padding:3px 0 5px;
}
.snapshot-market-block{
  padding:6px 0 7px;
  border-bottom:1px solid rgba(104,132,157,.22);
}
.snapshot-market-block:last-child{
  border-bottom:0;
}
.snapshot-market-label{
  color:#59dfff;
  font-size:9px;
  font-weight:900;
  letter-spacing:.06em;
  margin-bottom:2px;
}
.snapshot-market-line{
  color:#e8f0f8;
  font-size:10px;
  font-weight:850;
  line-height:1.25;
  white-space:normal;
  overflow-wrap:anywhere;
}
.snapshot-market-meta{
  color:#92a7b9;
  font-size:9px;
  font-weight:700;
  line-height:1.25;
  margin:1px 0 3px;
  white-space:normal;
}
.snapshot-title{color:var(--muted);font-size:8px;font-weight:900;letter-spacing:.7px;margin-bottom:3px}
.snapshot-row{display:grid;grid-template-columns:48px minmax(0,1fr);gap:5px;align-items:baseline;margin-top:2px}
.snapshot-key{color:var(--cyan);font-size:8px;font-weight:900;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.snapshot-value{min-width:0;color:var(--text);font-weight:800;white-space:normal}
.snapshot-components{display:block;color:#9eafbf;font-size:8px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.snapshot-book{display:inline-flex;align-items:center;gap:2px;white-space:nowrap}
.snapshot-book img{width:13px;height:13px;object-fit:contain;border-radius:3px;padding:1px;background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.14)}
.activity-list{flex:1;min-height:0;overflow-y:auto;overflow-x:hidden}
.activity-row{display:block;width:100%;border:0;border-bottom:1px solid #1c2d3c;background:transparent;color:var(--text);padding:7px 9px;text-align:left;cursor:default}
.activity-row.game-event{cursor:pointer}
.activity-row.game-event:hover{background:#101d29}
.activity-line{display:flex;align-items:center;gap:6px;min-width:0}
.activity-time{color:var(--muted);font-size:9px;white-space:nowrap}
.activity-kind{font-size:9px;font-weight:900;color:var(--cyan)}
.activity-kind.open{color:#42d9ff}.activity-kind.market{color:#ff9c55}.activity-kind.model{color:#79b9ff}.activity-kind.postgame{color:#c6a0ff}.activity-kind.data{color:#ffd166}
.activity-game{margin-top:2px;font-size:10px;font-weight:900;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.activity-prior-owner{display:block;margin-top:2px;color:var(--cyan);font-size:8px;font-weight:900;letter-spacing:.45px}
.activity-detail{margin-top:2px;color:#aebdca;font-size:10px;line-height:1.25;white-space:normal;display:flex;align-items:center;gap:5px;min-width:0}
.activity-detail-text{min-width:0}
.activity-book-logos{display:inline-flex;align-items:center;gap:3px;flex:0 0 auto}
.activity-book-logo{width:18px;height:18px;object-fit:contain;border:1px solid rgba(255,255,255,.16);border-radius:4px;padding:2px;background:rgba(255,255,255,.09)}
.activity-book-fallback{display:none;color:var(--muted);font-size:8px;font-weight:900}
.activity-empty{padding:16px 10px;color:var(--muted);font-size:10px}
.activity-unread{color:var(--yellow);margin-left:5px}
.activity-flash td{animation:activityFlash 1.8s ease-out}
@keyframes activityFlash{0%{box-shadow:inset 0 0 0 999px rgba(57,232,154,.25)}100%{box-shadow:none}}
.game-start.game-selected td{
  background:rgba(66,153,255,.16);
  box-shadow:
    inset 0 2px rgba(66,217,255,.82),
    inset 0 -2px rgba(66,217,255,.82);
}
.game-start.game-selected td:first-child{
  box-shadow:
    inset 5px 0 var(--cyan),
    inset 0 2px rgba(66,217,255,.82),
    inset 0 -2px rgba(66,217,255,.82);
}
.game-start.game-selected td:last-child{
  box-shadow:
    inset -2px 0 rgba(66,217,255,.58),
    inset 0 2px rgba(66,217,255,.82),
    inset 0 -2px rgba(66,217,255,.82);
}
.game-start.game-selected{}

.matrix-scroll{
  flex:1;
  min-height:0;
  max-height:none;
  overflow-y:auto;
  overflow-x:hidden;
}

.mobile-matrix{
  display:none;
}

.mobile-matrix-shell{
  display:none;
}

.mobile-sticky-bar{
  display:none;
}

.panel-head{
  display:flex;
  align-items:center;
  justify-content:space-between;
  gap:10px;
  height:31px;
  padding:0 8px;
  border-bottom:1px solid var(--line);
}

.panel-title{
  font-weight:900;
  letter-spacing:1px;
}

.panel-tools{
  display:flex;
  gap:8px;
  align-items:center;
}


.week-select{
  border:1px solid var(--line);
  background:#09131d;
  color:var(--text);
  padding:5px 8px;
  border-radius:3px;
}

.table-wrap{
  overflow:visible;
}

.table-wrap.matrix-scroll{
  overflow-y:auto;
  overflow-x:hidden;
}

table{
  width:100%;
  border-collapse:collapse;
  table-layout:fixed;
  min-width:0;
}

th.sortable{
  cursor:pointer;
  user-select:none;
}

th.sortable:hover{
  color:var(--green);
}

.sort-arrow{
  color:var(--green);
  margin-left:3px;
}

th{
  position:sticky;
  top:0;
  z-index:4;
  text-align:left;
  background:#0b1620;
  color:var(--muted);
  border-bottom:2px solid var(--line2);
  font-size:10px;
  text-transform:uppercase;
  font-weight:800;
  padding:6px 1px;
  white-space:nowrap;
}

td{
  border-bottom:1px solid #223444;
  padding:5px 1px;
  vertical-align:middle;
  white-space:nowrap;
}

#matrixHead th:not(.matchup-col),
#matrixBody td:not(.matchup-col){
  text-align:center;
}



tr.game-start td{
  border-top:2px solid #31485b;
}

.market-kind{
  color:var(--muted);
  font-size:10px;
  font-weight:900;
  letter-spacing:.6px;
}

.game-subrow{
  padding-left:18px;
  color:var(--muted);
}

tr:hover td{
  background:#101d29;
}

th.spread-group{background:#102334}
td.spread-group{background:rgba(28,68,99,.18)}
th.total-group{background:#241a35}
td.total-group{background:rgba(75,45,96,.18)}
th.context-group{background:#17212b}
td.context-group{background:rgba(34,48,61,.2)}
th.edge-focus{
  border-left:1px solid rgba(235,242,248,.72);
  border-right:1px solid rgba(235,242,248,.72);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.4);
}
td.edge-focus{
  border-left:1px solid rgba(220,230,238,.42);
  border-right:1px solid rgba(220,230,238,.42);
}
tr:hover td.spread-group{background:#153047}
tr:hover td.total-group{background:#302142}
tr:hover td.context-group{background:#202d39}

.game-cell{
  min-width:185px;
}

.game-name{
  font-weight:900;
}

.game-meta{
  color:var(--muted);
  font-size:10px;
  margin-top:2px;
}

.quote{
  font-weight:800;
}

.quote.best{color:var(--text)}

.quote.none{
  color:#526476;
  font-weight:500;
}

.model-col{
  font-size:15px;
  font-weight:900;
}

.matchup-col{width:15.5%}
.model-col{width:5.4%}

.shadow-col{
  width:7.8%;
  font-size:10px;
  text-align:center;
  padding-left:0;
  padding-right:0;
}

.shadow-ready{
  color:var(--purple);
  font-weight:900;
}

.shadow-wait{
  color:var(--yellow);
  font-size:11px;
  font-weight:900;
}
.shadow-team-state{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;white-space:nowrap}
.shadow-team-icons{display:flex;flex-direction:row;align-items:center;justify-content:center;gap:6px}
.shadow-team-chip{position:relative;display:inline-flex;align-items:center;justify-content:center}
.shadow-team-chip .team-logo-holder{--team-logo-size:26px}
.shadow-team-mark{position:absolute;right:-3px;bottom:-4px;font-size:15px;font-weight:950;line-height:1;text-shadow:0 1px 2px #071019,0 0 2px #071019}
.shadow-team-mark.ready{color:var(--green)}
.shadow-team-mark.waiting{color:var(--red)}
.shadow-state-label{font-size:11px;font-weight:900;line-height:1.05;letter-spacing:.03em}
.shadow-value-line{display:inline-flex;align-items:center;justify-content:center;gap:3px}
.shadow-value-line .team-logo-holder,.projection-value .team-logo-holder{--team-logo-size:28px}
.projection-value{display:inline-flex;align-items:center;justify-content:center;gap:3px}
.shadow-tooltip-panel{min-width:220px;white-space:nowrap}
.best-col{width:9.4%}
.open-col{width:5.7%} /* retained for future/mobile opener presentation */
.edge-col{
  width:7.2%;
  text-align:center;
  padding-left:5px;
  padding-right:5px;
  box-sizing:border-box;
}
.l2-trend-col{
  width:102px;
  min-width:102px;
  max-width:102px;
  text-align:center;
  box-sizing:border-box;
}
.model-fit-col{width:112px;min-width:112px;max-width:112px;text-align:center;box-sizing:border-box}
th.model-fit-col,th.state-col{border-left:1px solid rgba(235,242,248,.72)}
td.model-fit-col,td.state-col{border-left:1px solid rgba(220,230,238,.42)}
.model-fit-stack{display:flex;flex-direction:column;gap:3px;align-items:stretch}
.model-fit-team{display:grid;grid-template-columns:28px 38px 32px;grid-template-rows:26px;align-items:center;justify-content:center;column-gap:3px;min-height:26px;white-space:nowrap;font-weight:950;line-height:1}
.model-fit-team .team-logo-holder{--team-logo-size:24px;grid-column:1;grid-row:1;justify-self:center;align-self:center}
.model-fit-value{grid-column:2;grid-row:1;min-width:38px;text-align:left;font-size:10px;font-weight:950;font-variant-numeric:tabular-nums;justify-self:start;align-self:center}.model-fit-value.positive{color:var(--green)}.model-fit-value.neutral{color:var(--yellow)}.model-fit-value.negative{color:var(--red)}
.model-fit-rank{grid-column:3;grid-row:1;min-width:22px;padding:3px 3px;justify-self:end;align-self:center;border-radius:4px;background:#071019;box-shadow:0 0 0 1px rgba(255,255,255,.22);text-align:center;font-size:11px;font-weight:950;font-variant-numeric:tabular-nums}
.model-fit-rank.rank-tier-1{color:#39e89a}.model-fit-rank.rank-tier-2{color:#78e6ad}.model-fit-rank.rank-tier-3{color:#f4cd4b}.model-fit-rank.rank-tier-4{color:#ff8a5b}.model-fit-rank.rank-tier-5{color:#ff4d63}
.model-fit-team.disagree .model-fit-value:after{content:'!';color:var(--yellow);margin-left:1px}

.state-col{
  width:94px;
  min-width:94px;
  max-width:94px;
  text-align:center;
  box-sizing:border-box;
}
.matchup-card-link{display:block;margin-top:4px;color:var(--cyan);font-size:8px;font-weight:950;letter-spacing:.04em;text-decoration:none}
.matchup-card-link:hover{text-decoration:underline}

/* Canonical Priority Market Matrix header typography. Column classes also
   style body cells, so this late header-only rule prevents those body font
   sizes from leaking into MODEL, SHADOW, OPEN, or other header labels. */
.matrix-header-cell,
.matrix-header-cell .spread-label,
.matrix-header-cell .header-tooltip,
.matrix-header-cell .matchup-sort-button{
  font-family:inherit;
  font-size:9px;
  font-weight:900;
  letter-spacing:.035em;
  text-transform:uppercase;
  line-height:1.12;
}

.matrix-header-cell{
  vertical-align:middle;
  padding-top:6px;
  padding-bottom:6px;
}

.matrix-header-cell.edge-focus{
  font-weight:950;
}

.game-name{
  font-weight:900;
  white-space:normal;
}

.game-date{
  font-size:10px;
  color:var(--muted);
  font-weight:800;
}

.game-time{
  font-size:10px;
  color:#b8c7d5;
  margin-left:5px;
}

.matchup-kickoff{display:flex;align-items:center;gap:5px;margin-bottom:2px}
.matchup-team{display:flex;align-items:center;gap:4px;min-width:0;font-size:11px;font-weight:900;line-height:1.2}
.matchup-team + .matchup-team{margin-top:2px}
.matchup-team .team-logo-holder{--team-logo-size:26px;box-sizing:border-box;padding:1px;border-radius:5px}
.matchup-team span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.team-composite-rank{flex:0 0 22px;min-width:22px;text-align:right;font-size:9.5px;font-weight:950;font-variant-numeric:tabular-nums;line-height:1;color:var(--muted);overflow:visible!important}
.team-composite-rank.rank-tier-1{color:#39e89a}
.team-composite-rank.rank-tier-2{color:#78e6ad}
.team-composite-rank.rank-tier-3{color:#f4cd4b}
.team-composite-rank.rank-tier-4{color:#ff8a5b}
.team-composite-rank.rank-tier-5{color:#ff4d63}
.matchup-team-name{flex:1 1 auto;min-width:0}
.availability-count{flex:0 0 auto;border:1px solid #ff6b77;color:#ff8e98;background:#2a1118;border-radius:999px;padding:1px 4px;font-size:8px;font-weight:950;letter-spacing:.03em}
.portal-count{flex:0 0 auto;border:1px solid #45d7ff;color:#6fe2ff;background:#071d28;border-radius:999px;padding:1px 4px;font-size:8px;font-weight:950;letter-spacing:.03em}
.availability-team-card{border:1px solid var(--line);border-radius:10px;padding:8px;margin-bottom:7px;background:#081522}
.availability-team-head{display:flex;justify-content:space-between;gap:8px;font-size:11px;font-weight:950}
.availability-impact{color:#ffb35c;font-size:9px}
.availability-player{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:3px 8px;padding-top:6px;margin-top:6px;border-top:1px solid var(--line);font-size:10px}
.availability-player small{grid-column:1/-1;color:var(--muted);font-size:8px}
.matchup-live-score{flex:0 0 28px;width:28px;margin-left:auto;padding-left:4px;text-align:right;overflow:visible!important;font-size:12px;font-weight:950;color:#eef3f7;font-variant-numeric:tabular-nums}
.game-live-state{font-size:9px;font-weight:950;color:var(--green);letter-spacing:.03em}
.neutral-marker{color:var(--yellow);font-size:8px;font-weight:900;letter-spacing:.04em}
.matchup-sort-head{display:flex;align-items:center;justify-content:space-between;gap:3px}
.matchup-sort-button{appearance:none;border:0;background:transparent;color:var(--muted);font:inherit;font-size:9px;font-weight:900;padding:0;cursor:pointer;text-transform:uppercase;white-space:nowrap}
.matchup-sort-button:hover,.matchup-sort-button.active{color:var(--green)}

.game-meta{
  color:var(--muted);
  font-size:9px;
  margin-top:2px;
}

.compact-market{
  line-height:1.3;
}

.compact-market .spr{
  font-weight:900;
}

.compact-market .tot{
  font-size:10px;
  color:var(--muted);
  margin-top:3px;
}

.market-best{
  color:#dce5ed;
  font-weight:900;
  display:grid;
  grid-template-columns:24px minmax(34px,1fr);
  grid-template-rows:auto auto;
  column-gap:3px;
  align-items:center;
  line-height:1.05;
  width:max-content;
  max-width:100%;
  margin-inline:auto;
}

.market-book-logo{
  grid-column:1;
  grid-row:1 / span 2;
  width:22px;
  height:22px;
  object-fit:contain;
}

.market-line{
  grid-column:2;
  grid-row:1;
  color:#eef3f7;
  font-size:14px;
  white-space:nowrap;
}

.market-juice{
  grid-column:2;
  grid-row:2;
  color:#9fb0bf;
  font-size:11px;
  white-space:nowrap;
}

.open-cell{display:flex;align-items:center;justify-content:center;min-width:0;cursor:help}
.open-quote{display:grid;grid-template-columns:18px minmax(26px,1fr);grid-template-rows:auto auto auto;column-gap:1px;align-items:center;width:100%;min-width:0;line-height:1.02}
.open-cell .market-book-logo{grid-column:1;grid-row:1 / span 2;display:block;width:18px;height:18px;padding:1px}
.open-line{grid-column:2;grid-row:1;font-size:12px;font-weight:900;color:#eef3f7;white-space:nowrap}
.open-price{grid-column:2;grid-row:2;font-size:10px;font-weight:800;color:#9fb0bf;white-space:nowrap}
.open-meta{grid-column:1 / span 2;grid-row:3;display:flex;align-items:center;justify-content:center;gap:1px;min-width:0;font-size:8px;font-weight:750;color:#8296a8;white-space:nowrap}
.open-time{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.open-missing{font-size:8px;font-weight:900;color:#718499;letter-spacing:.02em}
.recency-marker{display:none;font-size:7.5px;font-weight:900;letter-spacing:.01em;line-height:1.05}
.recency-marker.open-new{display:inline;color:#e99362}
.recency-marker.open-recent{display:inline;color:#c7ad58}
.move-marker{display:none;grid-column:3;grid-row:1 / span 2;align-self:center;justify-self:center;font-size:14px;font-weight:950;line-height:1;cursor:help}
.move-marker.move-very-recent{display:inline-block;color:#ff6969}
.move-marker.move-recent{display:inline-block;color:var(--yellow)}
.move-marker.move-older-recent{display:inline-block;color:#8796a4}
.market-best.has-move{grid-template-columns:22px minmax(30px,1fr) 14px}
.market-best.market-first-new{border-radius:5px;background:rgba(66,217,255,.14);box-shadow:0 0 0 1px rgba(66,217,255,.46),0 0 10px rgba(66,217,255,.16)}

.decision-edge{
  display:inline-flex;
  width:100%;
  flex-direction:column;
  align-items:center;
  justify-content:center;
  gap:1px;
  white-space:nowrap;
}
.decision-edge-main{display:inline-flex;align-items:center;justify-content:center;gap:3px;white-space:nowrap}
.decision-team-name{display:block;width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:center;color:#aebdca;font-size:7.5px;font-weight:800;line-height:1.05}
.market-book-logo{
  background:rgba(255,255,255,.09);
  border:1px solid rgba(255,255,255,.16);
  border-radius:4px;
  padding:2px;
  filter:drop-shadow(0 0 3px rgba(235,242,248,.2));
}
.decision-edge .team-logo-holder{--team-logo-size:28px}
.decision-side{font-size:12px;font-weight:900}

.team-logo-holder{
  width:var(--team-logo-size,16px);
  height:var(--team-logo-size,16px);
  flex:0 0 var(--team-logo-size,16px);
  display:inline-flex;
  align-items:center;
  justify-content:center;
  padding:2px;
  overflow:hidden;
  background:rgba(238,241,244,.82);
  border:1px solid rgba(255,255,255,.30);
  border-radius:6px;
}

.team-logo-holder img{
  display:block;
  width:100%;
  height:100%;
  object-fit:contain;
  image-rendering:auto;
}

.model-tooltip{position:relative;display:inline-flex;justify-content:center;cursor:help}


.viewport-tooltip-panel{
  display:block!important;
  position:fixed!important;
  visibility:visible;
  opacity:1!important;
  pointer-events:none!important;
  z-index:10000!important;
}
.best-col:hover,
.best-col:focus-within{
  position:relative;
  z-index:250!important;
}
.best-col:hover .model-tooltip,
.best-col:focus-within .model-tooltip{
  position:relative;
  z-index:260!important;
}
.best-col .model-tooltip-panel{
  z-index:300!important;
}
.best-latest-move{
  display:flex;
  flex-direction:column;
  gap:2px;
  margin-top:6px;
  padding-top:6px;
  border-top:1px solid rgba(105,145,173,.28);
}
.best-latest-move-label{
  color:#59dfff;
  font-size:8px;
  font-weight:950;
  letter-spacing:.08em;
}
.best-latest-move-book{
  color:#dce8f0;
  font-size:8px;
  font-weight:850;
}
.best-latest-move-value{
  color:#ffffff;
  font-size:9px;
  font-weight:950;
  white-space:nowrap;
}
.best-latest-move-time{
  color:#8da3b4;
  font-size:8px;
  font-weight:700;
}
.best-tooltip-value{
  color:var(--green)!important;
  font-weight:950;
}

.model-tooltip-panel{
  display:none;
  position:fixed;
  z-index:80;
  left:0;
  top:0;
  transform:none;
  min-width:190px;
  padding:7px 8px;
  border:1px solid #425a70;
  border-radius:4px;
  background:#050c13;
  box-shadow:0 8px 22px rgba(0,0,0,.45);
  color:#dfe8f0;
  font-size:10px;
  font-weight:700;
  text-align:left;
}
.model-tooltip.open .model-tooltip-panel{display:none}
.model-component{display:grid;grid-template-columns:minmax(78px,1fr) auto;gap:10px;padding:1px 0}
.model-component.updated{color:var(--green)}
.model-component.stale{color:var(--yellow)}
.model-component.unavailable{color:var(--red)}
.model-component.available{color:#a8b6c3}
.model-component.missing{color:#718393}
.model-component.excluded{color:#8b98a4}
.model-tooltip-authority{
  display:block;
  margin-bottom:5px;
  padding-bottom:5px;
  border-bottom:1px solid rgba(105,145,173,.28);
  color:#8da3b4;
  font-size:8px;
  line-height:1.3;
  overflow-wrap:anywhere;
}
.model-tooltip-authority strong{color:#59dfff}

.header-tooltip{position:relative;display:inline-flex;align-items:center;cursor:help}
.header-tooltip-panel{
  display:none;
  position:absolute;
  z-index:30;
  right:0;
  top:calc(100% + 7px);
  width:240px;
  padding:7px 8px;
  border:1px solid #425a70;
  border-radius:4px;
  background:#050c13;
  box-shadow:0 8px 22px rgba(0,0,0,.45);
  color:#dfe8f0;
  font-size:9px;
  font-weight:700;
  line-height:1.35;
  text-align:left;
  text-transform:none;
  white-space:normal;
}
.header-tooltip:hover .header-tooltip-panel,
.header-tooltip:focus-within .header-tooltip-panel{display:block}
.state-definition{display:block;margin:2px 0}
.state-definition strong{color:#fff}

.pinn-quote{
  display:block;
  font-size:11px;
  line-height:1.15;
  white-space:normal;
}

.market-secondary{
  color:#c8d3dd;
  font-size:10px;
  margin-top:3px;
}

.signal-placeholder,
.l2-placeholder{
  color:var(--muted);
}

.l2-trend-stack{
  display:flex;
  flex-direction:column;
  align-items:stretch;
  justify-content:center;
  gap:3px;
  width:100%;
}
.l2-trend-team{
  display:grid;
  grid-template-columns:28px 26px 38px;
  grid-template-rows:26px;
  align-items:center;
  justify-content:center;
  column-gap:3px;
  width:100%;
  min-height:26px;
  white-space:nowrap;
  font-weight:950;
  line-height:1;
}
.l2-trend-team .team-logo-holder{
  --team-logo-size:24px;
  grid-column:1;
  grid-row:1;
  justify-self:center;
  align-self:center;
}
.l2-trend-rank{
  grid-column:3;
  grid-row:1;
  min-width:22px;
  padding:3px 3px;
  justify-self:end;
  align-self:center;
  border-radius:4px;
  background:#071019;
  box-shadow:0 0 0 1px rgba(255,255,255,.22);
  text-align:center;
  font-size:11px;
  font-weight:950;
  font-variant-numeric:tabular-nums;
}
.l2-trend-rank.l2-tier-1{color:#39e89a}
.l2-trend-rank.l2-tier-2{color:#a9df6a}
.l2-trend-rank.l2-tier-3{color:#f4cd4b}
.l2-trend-rank.l2-tier-4{color:#f28c45}
.l2-trend-rank.l2-tier-5{color:#ff626f}
.l2-trend-value{
  grid-column:2;
  grid-row:1;
  min-width:38px;
  text-align:left;
  font-size:10px;
  font-weight:950;
  font-variant-numeric:tabular-nums;
  justify-self:start;
  align-self:center;
}
.l2-trend-value{color:#dce5ed}
.l2-trend-value.unavailable{color:var(--muted)}


.signal-stack{
  display:flex;
  gap:5px;
  flex-wrap:wrap;
  align-items:center;
  justify-content:center;
  width:100%;
}

.signal-chip{
  display:inline-flex;
  align-items:center;
  gap:4px;
  border:1px solid #68438b;
  border-radius:12px;
  padding:2px 6px;
  background:#151526;
  font-size:10px;
  font-weight:900;
}

.signal-chip .team-logo-holder{--team-logo-size:26px}

.signal-count{
  color:var(--green);
}

.edge{
  font-size:15px;
  font-weight:900;
}

.edge.action{color:var(--green)}
.edge.lean{color:var(--yellow)}
.edge.watch{color:#c6d1db}

.badge{
  display:inline-block;
  border:1px solid var(--line2);
  padding:3px 4px;
  border-radius:3px;
  font-weight:900;
  font-size:9px;
  letter-spacing:.6px;
}

.badge.HYBRID{
  color:var(--cyan);
  border-color:#247a86;
}

.badge.STALE{
  color:var(--red);
  border-color:#7d2e3a;
}

.badge.UPDATED{
  color:var(--green);
  border-color:#217a59;
}

.badge.SHADOW{
  color:var(--purple);
  border-color:#65458f;
}

.edge-badge{
  display:inline-block;
  min-width:58px;
}

.bottom-grid{
  display:grid;
  grid-template-columns:1fr 1fr;
  gap:4px;
  margin:4px;
}

.bottom-panel{
  border:1px solid var(--line);
  background:var(--panel);
}

.health-table{
  width:100%;
  min-width:0;
}

.health-table td{
  padding:8px 10px;
}

.footer{
  padding:4px 8px;
  color:var(--muted);
  border-top:1px solid var(--line);
  background:#060c12;
  font-size:9px;
}

/* Narrow-desktop spread projection: stack favorite logo above value
   so the projection cannot bleed into SPREAD SHADOW. */
@media(min-width:901px) and (max-width:1500px){
  .projection-value{
    flex-direction:column;
    gap:1px;
    line-height:1.05;
  }
}

@media(min-width:901px){body{overflow:hidden}}

@media(max-width:900px){
  body{overflow-x:hidden;overflow-y:auto}
  .wr-shell{width:100%;max-width:100vw;overflow:visible}
  .summary-grid{
    grid-template-columns:repeat(2,1fr);
  }

  .command-grid{
    grid-template-columns:1fr;
  }

  .command-grid{height:auto!important}
  .matrix-scroll{display:none}
  .mobile-matrix-shell{display:block;width:100%;min-width:0;max-width:100%;padding:7px;box-sizing:border-box;overflow:visible;background:#071019}
  .mobile-matrix{display:grid;gap:7px;width:100%;min-width:0;max-width:100%;box-sizing:border-box}
  .mobile-command-table{display:grid;width:100%;min-width:0;box-sizing:border-box}
  .mobile-command-body{display:grid;min-width:0;border:1px solid var(--line2);border-top:0;border-radius:0 0 6px 6px;overflow:visible;background:var(--panel)}
  .mobile-command-row{display:grid;grid-template-columns:minmax(0,55fr) minmax(0,22.5fr) minmax(0,22.5fr);min-width:0;border-top:1px solid var(--line)}
  .mobile-command-header{position:relative;z-index:2;display:grid;grid-template-columns:minmax(0,55fr) minmax(0,22.5fr) minmax(0,22.5fr);width:100%;min-width:0;box-sizing:border-box;border:1px solid var(--line2);border-radius:6px 6px 0 0;background:#102332;box-shadow:0 3px 8px rgba(0,0,0,.32)}
  .mobile-command-header>span,.mobile-command-sort{min-width:0;border:0;border-left:1px solid var(--line);background:transparent;color:var(--muted);padding:8px 5px;font:inherit;font-size:8px;font-weight:950;letter-spacing:.35px;text-align:center;text-transform:uppercase}
  .mobile-command-header>span:first-child{border-left:0;text-align:left;padding-left:8px}
  .mobile-command-sort{cursor:pointer}.mobile-command-sort.active{color:var(--green)}
  .mobile-command-game{min-width:0;border:0;background:transparent;color:inherit;padding:7px 6px;text-align:left;cursor:pointer}
  .mobile-command-game:focus-visible{outline:2px solid var(--cyan);outline-offset:-2px}
  .mobile-command-game-top{display:flex;align-items:center;gap:5px;color:var(--muted);font-size:7px;font-weight:900;white-space:nowrap}
  .mobile-command-game-top .badge{margin-left:auto;padding:1px 3px;font-size:6px}
  .mobile-command-matchup{display:grid;gap:2px;margin-top:3px;min-width:0}
  .mobile-command-team-line{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px;align-items:center;min-width:0}
  .mobile-command-matchup .matchup-team{font-size:10px;line-height:1.1}
  .mobile-command-market-line{display:inline-flex;align-items:center;justify-content:flex-end;gap:2px;color:#dfe9f3;font-size:8px;font-weight:950;white-space:nowrap}
  .mobile-command-book-logo{width:14px;height:14px;object-fit:contain;border:1px solid rgba(255,255,255,.16);border-radius:3px;padding:1px;background:rgba(255,255,255,.09)}
  .mobile-command-total{margin-top:3px;color:var(--muted);font-size:7px;font-weight:900;letter-spacing:.2px;white-space:nowrap}
  .mobile-command-total strong{color:#dfe9f3;font-size:8px}
  .mobile-command-edge{display:flex;align-items:center;justify-content:center;min-width:0;padding:5px 2px;border-left:1px solid var(--line);text-align:center}
  .mobile-command-best{display:grid;gap:1px;place-content:center;min-width:0;border-left:1px solid var(--line);text-align:center}
  .mobile-command-best-value{color:var(--green);font-size:14px;font-weight:950;line-height:1}
  .mobile-command-best-market{color:var(--muted);font-size:6px;font-weight:950;letter-spacing:.35px}
  .mobile-command-edge .edge{width:100%;font-size:inherit;font-weight:950}
  .mobile-edge-stack{display:grid;place-items:center;gap:4px;min-width:0;width:100%}
  .mobile-edge-display{display:flex;align-items:center;justify-content:center;gap:5px;min-width:0}
  .mobile-edge-value{font-size:17px;font-weight:950;line-height:1}
  .mobile-edge-value.mobile-edge-green{color:var(--green)}
  .mobile-edge-value.mobile-edge-yellow{color:var(--yellow)}
  .mobile-edge-value.mobile-edge-red{color:var(--red)}
  .mobile-edge-value.mobile-edge-unavailable{color:var(--muted)}
  .mobile-edge-display .team-logo-holder{--team-logo-size:21px}
  .mobile-edge-direction{color:#dce7ef;font-size:8px;font-weight:950;white-space:nowrap}
  .mobile-edge-reference{display:block;max-width:100%;overflow:hidden;color:var(--muted);font-size:7px;font-weight:800;line-height:1.15;text-overflow:ellipsis;white-space:nowrap}
  .mobile-command-row.game-selected{background:rgba(69,217,237,.07);box-shadow:inset 3px 0 0 var(--cyan)}
  .mobile-command-detail{position:fixed;left:7px;right:7px;bottom:max(7px,env(safe-area-inset-bottom,0px));z-index:60;min-width:0;max-height:72vh;overflow:hidden;border:1px solid var(--line2);border-radius:12px;box-shadow:0 0 0 9999px rgba(0,0,0,.62),0 12px 34px rgba(0,0,0,.62)}.mobile-command-detail:empty{display:none}

  .right-rail{display:none}
  .mobile-activity-slot .right-rail{
    display:flex;
    width:100%;
    min-height:280px;
    max-height:72vh;
    margin-top:0;
    border-left:0;
    border-top:1px solid var(--line2);
    background:#08121c;
  }
  .mobile-activity-slot{border-top:1px solid rgba(69,217,237,.28);background:#08121c}

  .mobile-sticky-bar{
    position:sticky;
    top:0;
    z-index:30;
    display:block;
    min-height:54px;
    padding:calc(4px + env(safe-area-inset-top,0px)) 7px 5px;
    border-bottom:1px solid var(--line2);
    background:rgba(6,12,18,.97);
    box-shadow:0 4px 12px rgba(0,0,0,.35);
  }
  .mobile-sticky-main{display:flex;align-items:center;justify-content:space-between;gap:8px;min-width:0}
  .mobile-sticky-title{color:var(--text);font-size:11px;font-weight:950;letter-spacing:.55px;white-space:nowrap}
  .mobile-sticky-title span{color:var(--green)}
  .mobile-sticky-health{min-width:0;color:var(--muted);font-size:8px;font-weight:900;text-align:right;white-space:nowrap}
  .mobile-team-search{
    width:100%;
    height:28px;
    margin-top:4px;
    border:1px solid var(--line2);
    border-radius:4px;
    background:#0c1722;
    color:var(--text);
    padding:3px 8px;
    font-size:10px;
    font-weight:900;
    outline:none;
  }
  .mobile-team-search::placeholder{color:#70859a}
  .mobile-team-search:focus{
    border-color:var(--cyan);
    box-shadow:0 0 0 1px rgba(69,217,237,.22);
  }
  .mobile-sticky-controls{display:grid;grid-template-columns:62px minmax(74px,.8fr) minmax(126px,1.35fr) 72px;gap:4px;margin-top:4px}
  .mobile-control-select,.mobile-controls-toggle{
    min-width:0;
    height:25px;
    border:1px solid var(--line2);
    border-radius:4px;
    background:#0c1722;
    color:var(--text);
    padding:2px 4px;
    font-size:9px;
    font-weight:900;
  }
  .mobile-controls-toggle{color:var(--yellow);cursor:pointer}

  @media(max-width:360px){
    .mobile-sticky-controls{grid-template-columns:50px 60px minmax(0,1fr) 64px}
    .mobile-control-select,.mobile-controls-toggle{font-size:8px;padding-left:2px;padding-right:2px}
    .ratings-health-strip,.ratings-health-content{overflow:hidden !important}
  }

  .wr-top{padding-bottom:5px}
  .wr-top-right{display:none;width:100%;margin-left:0;flex-wrap:wrap;padding-top:3px}
  .wr-top-right.mobile-open{display:flex}
  .wr-top-right::-webkit-scrollbar{display:none}
  .operator-status{position:static;width:100%;text-align:left}
  .wr-inline-health{font-size:10px;gap:5px;flex-wrap:wrap}

  .panel-head{display:none}

  .mobile-game-card{
    border:1px solid var(--line2);
    border-radius:6px;
    background:var(--panel);
    overflow:hidden;
  }
  .mobile-game-card.game-selected{
    border-color:var(--cyan);
    box-shadow:
      0 0 0 2px rgba(69,217,237,.70),
      0 0 16px rgba(69,217,237,.18);
    background:rgba(69,217,237,.035);
  }
  .mobile-activity-slot:empty{display:none}
  .mobile-game-card.activity-flash{animation:mobileActivityFlash 1.8s ease-out}
  @keyframes mobileActivityFlash{0%{box-shadow:inset 0 0 0 999px rgba(57,232,154,.22)}100%{box-shadow:none}}
  .mobile-game-head{
    display:grid;
    grid-template-columns:auto minmax(0,1fr) auto;
    gap:7px;
    align-items:center;
    padding:7px 8px;
    border-bottom:1px solid var(--line);
    background:#0a141e;
  }
  .mobile-kickoff{display:flex;flex-direction:column;color:var(--muted);font-size:9px;font-weight:900;line-height:1.2}
  .mobile-matchup{min-width:0}
  .mobile-matchup .matchup-team{font-size:11px}
  .mobile-card-state{
    justify-self:end;
    display:flex;
    flex-direction:column;
    align-items:flex-end;
    gap:3px;
  }
  .mobile-change-count{
    display:inline-flex;
    align-items:center;
    padding:2px 5px;
    border:1px solid rgba(57,232,154,.38);
    border-radius:4px;
    background:rgba(57,232,154,.12);
    color:var(--green);
    font-size:7px;
    font-weight:950;
    letter-spacing:.35px;
    white-space:nowrap;
  }
  .mobile-metric.cell-hot-market{
    background:rgba(255,93,72,.21)!important;
    border-color:rgba(255,105,89,.72)!important;
    box-shadow:inset 0 0 0 1px rgba(255,105,89,.48);
  }
  .mobile-metric.cell-hot-edge-new{
    background:rgba(57,232,154,.25)!important;
    border-color:rgba(57,232,154,.90)!important;
    box-shadow:inset 0 0 0 1px rgba(57,232,154,.65);
  }
  .mobile-metric.cell-hot-edge{
    background:rgba(57,232,154,.15)!important;
    border-color:rgba(57,232,154,.68)!important;
  }
  .mobile-metric.cell-hot-edge-lost{
    background:rgba(255,105,105,.19)!important;
    border-color:rgba(255,105,105,.68)!important;
  }
  .mobile-metric .cell-change-badge{
    margin-bottom:0;
    font-size:6px;
    padding:1px 3px;
  }
  .mobile-market-band{padding:6px 7px 7px}
  .mobile-market-band + .mobile-market-band{border-top:1px solid var(--line)}
  .mobile-band-title{margin-bottom:5px;color:var(--muted);font-size:9px;font-weight:900;letter-spacing:.8px}
  .mobile-band-grid{
    display:grid;
    grid-template-columns:repeat(4,minmax(0,1fr));
    gap:4px;
    align-items:stretch;
  }
  .mobile-metric{
    min-width:0;
    min-height:54px;
    display:flex;
    flex-direction:column;
    align-items:center;
    justify-content:center;
    gap:3px;
    padding:3px 1px;
    border:1px solid rgba(51,73,92,.7);
    border-radius:4px;
    background:rgba(7,16,25,.5);
    text-align:center;
  }
  .mobile-metric.edge-focus{background:rgba(57,232,154,.045);border-color:rgba(57,232,154,.25)}
  .mobile-metric-label{color:#8294a6;font-size:7px;font-weight:900;letter-spacing:.35px}
  .mobile-metric .model-number{font-size:12px}
  .mobile-metric .market-book-logo{width:20px;height:20px}
  .mobile-metric .market-line{font-size:12px}
  .mobile-metric .market-juice{font-size:10px}
  .mobile-metric .shadow-state-label{font-size:10px}
  .mobile-metric .shadow-team-mark{font-size:13px}
  .mobile-metric.edge-focus{overflow:hidden}
  .mobile-metric .decision-edge{min-width:0;max-width:100%}
  .mobile-metric .decision-edge-main{max-width:100%;gap:2px}
  .mobile-metric .decision-edge .team-logo-holder{--team-logo-size:26px}
  .mobile-metric .decision-team-name{width:100%;max-width:100%;padding:0 2px;box-sizing:border-box}
  .mobile-game-foot{
    display:flex;
    align-items:center;
    justify-content:space-between;
    gap:8px;
    min-height:30px;
    padding:4px 8px;
    border-top:1px solid var(--line);
    background:#09131d;
  }
  .mobile-foot-label{color:var(--muted);font-size:8px;font-weight:900}
  .mobile-foot-injury{display:flex;align-items:center;gap:8px;min-width:0;width:100%}
  .mobile-foot-injury .l2-trend-stack{flex-direction:row;gap:12px;justify-content:flex-start}
  .mobile-foot-injury .l2-trend-team{width:auto}

  .wr-top{
    align-items:flex-start;
    flex-direction:column;
  }

  .ratings-health-strip{
    grid-template-columns:1fr;
  }

  .ratings-health-content{
    width:100%;
    min-width:0;
  }

  .ratings-model-mode{
    width:100%;
    margin-left:0;
    justify-content:flex-start;
  }

  .model-mode-control{
    width:max-content;
  }

  .manual-source-panel{
    left:4px;
    right:4px;
    top:100%;
    min-width:0;
    width:auto;
    box-sizing:border-box;
  }

  .manual-source-row{
    gap:6px;
  }

  .manual-source-title{
    width:100%;
    margin-bottom:1px;
  }

  .manual-source-actions{
    flex-wrap:wrap;
  }

  .manual-source-status{
    width:100%;
    margin-right:0;
  }

  .hfa-note{
    display:none;
  }

  .model-health-label{
    min-width:145px;
  }
}

@media (max-width:900px){
  .ratings-health-strip{
    width:100%;
    max-width:100%;
    box-sizing:border-box;
    flex-wrap:wrap;
    overflow:hidden;
  }

  .ratings-health-content{
    width:100%;
    max-width:100%;
    min-width:0;
    overflow:hidden;
  }

  .ratings-model-mode{
    width:100%;
    max-width:100%;
    margin-left:0!important;
    box-sizing:border-box;
    display:flex;
    flex-wrap:wrap;
    align-items:center;
    gap:7px;
  }

  .ratings-model-notes{
    order:1;
    flex:1 1 100%;
    width:100%;
    max-width:100%;
    min-width:0;
    margin:4px 0 2px;
  }

  .ratings-model-note{
    white-space:normal!important;
    overflow-wrap:anywhere;
    font-size:9px;
    line-height:1.25;
  }

  .ratings-model-note-label{
    font-size:9px;
  }

  .model-mode-control{
    order:2;
    flex:0 1 auto;
    max-width:100%;
  }

  .ratings-model-mode .hfa-note{
    order:3;
    margin-left:auto;
  }
}

/* 2026-09-18 Command Center compact health + desktop focus scroll */
.ratings-health-strip{
  align-items:center !important;
  gap:3px 7px !important;
  padding-top:2px !important;
  padding-bottom:2px !important;
  flex-wrap:nowrap !important;
}

.ratings-health-content{
  display:flex !important;
  align-items:center !important;
  gap:7px !important;
  min-width:0 !important;
  overflow:visible !important;
}

.ratings-health-content .model-health-row{
  flex-wrap:nowrap !important;
}

.model-health-rows{
  gap:1px !important;
}

.model-health-row{
  gap:5px !important;
  flex-wrap:nowrap !important;
}

.ratings-model-notes{
  gap:0 !important;
  margin-right:0 !important;
  max-width:560px !important;
}

.ratings-model-note{
  line-height:1.05 !important;
}

.auto-model-copy{
  gap:0 !important;
  line-height:1.05 !important;
}

.ratings-model-mode{
  align-items:center !important;
  align-self:center !important;
  gap:5px !important;
  margin-left:auto !important;
}

.model-mode-control{
  gap:3px !important;
  padding:1px 3px !important;
}

.model-mode-label{
  font-size:9px !important;
}

.model-mode-btn{
  min-width:54px !important;
  min-height:22px !important;
  padding:2px 7px !important;
  font-size:9px !important;
}

.ratings-model-mode .hfa-note{
  font-size:9px !important;
  padding-right:1px !important;
}

.ratings-model-mode .hfa-note strong{
  font-size:10px !important;
}

@media(max-width:900px){
  .ratings-health-strip{
    align-items:stretch !important;
    flex-wrap:wrap !important;
    overflow:visible !important;
    position:relative !important;
    z-index:45 !important;
    width:calc(100% - 8px) !important;
  }

  .ratings-health-content{
    flex:1 1 100% !important;
    width:100% !important;
    overflow:hidden !important;
  }

  .ratings-model-mode{
    display:grid !important;
    grid-template-columns:minmax(0,1fr) auto !important;
    align-items:start !important;
    width:100% !important;
    margin-left:0 !important;
    white-space:normal !important;
  }

  .ratings-model-notes{
    grid-column:1 / -1;
    display:grid !important;
    gap:5px !important;
    width:100% !important;
    max-width:none !important;
    margin:4px 0 !important;
  }

  .ratings-model-note{
    display:grid !important;
    grid-template-columns:94px minmax(0,1fr);
    align-items:start !important;
    gap:7px !important;
    white-space:normal !important;
    line-height:1.25 !important;
  }

  .auto-model-copy > span{white-space:normal !important}
  .model-mode-control{justify-self:start}
  .ratings-model-mode .hfa-note{justify-self:end;margin-left:0 !important}

  .mobile-game-foot{
    display:grid;
    grid-template-columns:minmax(0,1fr);
    align-items:stretch;
    gap:0;
    padding:3px 8px;
  }

  .mobile-foot-injury{
    display:grid;
    grid-template-columns:84px minmax(0,1fr);
    align-items:center;
    gap:8px;
    width:100%;
    padding:5px 0;
  }

  .mobile-foot-injury + .mobile-foot-injury{
    border-top:1px solid rgba(51,73,92,.55);
  }

  .mobile-foot-injury .l2-trend-stack{
    min-width:0;
    flex-wrap:wrap;
    row-gap:4px;
  }
}

@media(min-width:901px){
  html,
  body{
    height:auto !important;
    min-height:100% !important;
  }

  body{
    overflow-x:hidden !important;
    overflow-y:auto !important;
  }

  .command-grid{
    align-items:start !important;
    min-height:100vh !important;
  }

  .main-panel{
    display:flex !important;
    flex-direction:column !important;
    height:100vh !important;
    min-height:0 !important;
  }

  .main-panel > .panel-head{
    position:sticky !important;
    top:0 !important;
    z-index:35 !important;
    flex:0 0 auto !important;
    background:#08121b !important;
    box-shadow:0 4px 10px rgba(0,0,0,.28);
  }

  .matrix-scroll{
    flex:1 1 auto !important;
    min-height:0 !important;
    height:auto !important;
    max-height:none !important;
    overflow:auto !important;
  }

  .right-rail{
    position:sticky !important;
    top:0 !important;
    display:flex !important;
    flex-direction:column !important;
    height:100vh !important;
    max-height:100vh !important;
    min-height:0 !important;
  }

  .right-rail .activity-list{
    flex:1 1 auto !important;
    min-height:0 !important;
    overflow-y:auto !important;
  }
}

</style>
</head>

<body>
<div class="wr-shell">

  <div class="wr-top">
    <div class="wr-top-left">
      <div class="wr-title">
        WAR ROOM / <span>MARKET MATRIX</span>
      </div>

      <div class="wr-inline-health" id="topHealth">
        Loading market state…
      </div>
    </div>

    <div class="wr-top-right">
      <button class="wr-btn" onclick="location.href='index.html'">
        ← MAIN SITE
      </button>

      <button class="wr-btn refresh" id="refreshBtn">
        ↻ RELOAD MARKET
      </button>

      <button class="wr-btn" id="connectOperatorBtn" hidden>
        🔐 CONNECT OPERATOR
      </button>

      <button class="wr-btn acquire operator-control" id="acquireBtn" disabled title="Guarded spreads + totals pull; expected cost 2 Odds API credits">
        ⚡ REFRESH MARKET · 2 CREDITS
      </button>

      <button class="wr-btn operator-control" id="ratingsBtn" disabled>
        ↻ REFRESH RATINGS
      </button>

      <button class="wr-btn operator-control" id="postgameBtn" disabled>
        ↻ REFRESH POSTGAME
      </button>

      <div class="operator-status" id="operatorStatus">Checking operator authentication…</div>
    </div>
  </div>

  <section class="mobile-sticky-bar" id="mobileStickyBar" aria-label="Mobile War Room controls">
    <div class="mobile-sticky-main">
      <span class="mobile-sticky-title">WAR ROOM · <span>MARKET MATRIX</span></span>
      <span class="mobile-sticky-health" id="mobileStickyHealth">API — · UPDATED —</span>
    </div>
    <input
      class="mobile-team-search"
      id="mobileTeamSearch"
      type="search"
      placeholder="SEARCH TEAM…"
      autocomplete="off"
      aria-label="Search teams"
    >
    <div class="mobile-sticky-controls">
      <select class="mobile-control-select" id="mobileScopeSelect" aria-label="Game scope"><option value="FBS">FBS</option><option value="ALL">ALL</option></select>
      <select class="mobile-control-select" id="mobileWeekSelect" aria-label="Week"></select>
      <select class="mobile-control-select" id="mobileSortSelect" aria-label="Sort games">
        <option value="date">DATE</option><option value="home_team">HOME TEAM A-Z</option>
        <option value="spread_edge">SPREAD EDGE</option><option value="total_edge">TOTAL EDGE</option>
      </select>
      <button class="mobile-controls-toggle" id="mobileControlsToggle" type="button" aria-expanded="false">CONTROLS</button>
    </div>
  </section>

  <section class="summary-grid">
    <div class="summary-box">
      <div class="summary-label">Markets</div>
      <div class="summary-value" id="summaryMarkets">—</div>
    </div>

    <div class="summary-box">
      <div class="summary-label">Spread</div>
      <div class="summary-value" id="summarySpread">—</div>
    </div>

    <div class="summary-box">
      <div class="summary-label">Total</div>
      <div class="summary-value" id="summaryTotal">—</div>
    </div>

    <div class="summary-box">
      <div class="summary-label">Hybrid / Stale</div>
      <div class="summary-value" id="summaryState">—</div>
    </div>

    <div class="summary-box">
      <div class="summary-label">Book Health</div>
      <div class="summary-value" id="summaryBooks">—</div>
    </div>

    <div class="summary-box">
      <div class="summary-label">Poll / Quota</div>
      <div class="summary-value" id="summaryQuota">—</div>
    </div>
  </section>

  <section class="health-strip" id="healthStrip">
    <span class="health-title">MARKET HEALTH</span>
  </section>

  <section class="health-strip ratings-health-strip" id="ratingsHealthStrip">
    <div class="ratings-health-content" id="ratingsHealthContent">
      <span class="health-title">RATINGS / MODEL HEALTH</span>
    </div>

    <div class="ratings-model-mode">
      <div class="ratings-model-notes">
        <div class="ratings-model-note">
          <span class="ratings-model-note-label">BEST MOVE ALERT</span>
          <span>Red Spread/Total Best = change detected within last 30 min</span>
        </div>
        <div class="ratings-model-note">
          <span class="ratings-model-note-label">AUTO MODEL</span>
          <span><span class="auto-model-copy">
          <span>Spread: SP+ 25% · FPI 25% · TR 25% · DRatings 25%</span>
          <span>Total: SP+ 40% · Massey 40% · DRatings 20%</span>
        </span></span>
        </div>
      </div>

      <div class="model-mode-control">
        <span class="model-mode-label">MODEL</span>
        <button class="model-mode-btn operator-control active" id="modelAutoBtn" type="button" disabled>AUTO</button>
        <button class="model-mode-btn manual operator-control" id="modelManualBtn" type="button" disabled>MANUAL</button>
      </div>

      <span class="hfa-note" title="War Room home-field advantage used in game projection construction">
        HFA <strong>2.6</strong>
      </span>
    </div>

    <div class="manual-source-panel" id="manualSourcePanel" hidden>
      <div class="manual-source-row">
        <span class="manual-source-title">SPREAD</span>
        <label class="manual-source-option"><input type="checkbox" class="manual-spread-source" value="SP+" checked>SP+</label>
        <label class="manual-source-option"><input type="checkbox" class="manual-spread-source" value="FPI" checked>FPI</label>
        <label class="manual-source-option"><input type="checkbox" class="manual-spread-source" value="TeamRankings" checked>TR</label>
        <label class="manual-source-option"><input type="checkbox" class="manual-spread-source" value="DRatings" checked>DR</label>
      </div>

      <div class="manual-source-row">
        <span class="manual-source-title">TOTAL</span>
        <label class="manual-source-option"><input type="checkbox" class="manual-total-source" value="SP+" checked>SP+</label>
        <label class="manual-source-option"><input type="checkbox" class="manual-total-source" value="Massey Dual" checked>Massey</label>
        <label class="manual-source-option"><input type="checkbox" class="manual-total-source" value="DRatings Total" checked>DR</label>
      </div>

      <div class="manual-source-actions">
        <span class="manual-source-status" id="manualSourceStatus">Equal-weight selected sources</span>
        <button class="wr-btn operator-control" id="manualCancelBtn" type="button" disabled>CANCEL</button>
        <button class="wr-btn acquire operator-control" id="manualApplyBtn" type="button" disabled>APPLY MANUAL</button>
      </div>
    </div>
  </section>

  <section class="command-grid">

    <section class="main-panel">
      <div class="panel-head">
        <div class="panel-title">PRIORITY MARKET MATRIX</div>

        <div class="panel-tools">
          <input
            class="team-search"
            id="teamSearch"
            type="search"
            placeholder="SEARCH TEAM…"
            autocomplete="off"
            aria-label="Search teams"
          >

          <select class="week-select" id="scopeSelect">
            <option value="FBS">FBS ONLY</option>
            <option value="ALL">ALL GAMES</option>
          </select>

          <select class="week-select" id="weekSelect"></select>
        </div>
      </div>

      <div class="table-wrap matrix-scroll">
        <table>
          <thead id="matrixHead"></thead>
          <tbody id="matrixBody"></tbody>
        </table>
      </div>

      <div class="mobile-matrix-shell" id="mobileMatrixShell">
        <div class="mobile-command-header" id="mobileMatrixHeader" role="row" aria-label="Sortable mobile matrix columns">
          <button type="button" class="mobile-command-sort" data-mobile-sort="home_team">GAME</button>
          <button type="button" class="mobile-command-sort" data-mobile-sort="spread_edge">SPREAD EDGE</button>
          <button type="button" class="mobile-command-sort" data-mobile-sort="total_edge">TOTAL EDGE</button>
        </div>
        <div class="mobile-matrix" id="mobileMatrix" aria-label="Priority Market Matrix mobile view"></div>
      </div>
    </section>

    <aside class="right-rail" aria-label="War Room Activity">
      <div class="rail-title"><span>WAR ROOM ACTIVITY</span><span class="activity-updated" id="activityUpdated">UPDATED —</span></div>
      <div class="activity-summary" id="activitySummary">Loading activity…</div>
      <div class="activity-focus" id="activityFocus"></div>
      <div class="activity-filters" id="activityFilters">
        <button class="activity-filter" data-filter="AVAILABILITY">OPT-OUTS</button>
        <button class="activity-filter" data-filter="PORTAL">PORTAL</button>
        <button class="activity-filter" data-filter="TEAMS">TEAMS</button>
        <button class="activity-filter" data-filter="SIGNALS">COACHES</button>
        <button class="activity-filter active" data-filter="MARKET">MARKET</button>
        <button class="activity-filter" data-filter="POSTGAME">POSTGAME</button>
      </div>
      <div class="activity-snapshot" id="activitySnapshot"></div>
      <div class="activity-list" id="activityList"></div>
    </aside>

  </section>

  <footer class="footer">
    FAST WAR ROOM · BEST BOOK = DK / FD / MGM / CZR ·
    BEST EXCHANGE = NOVIG / PROPHETX / KALSHI AT -120 OR BETTER ·
    PINNACLE = SHARP REFERENCE · RELOAD MARKET = 0 CREDITS ·
    ACQUIRE MARKET = GUARDED SPREADS + TOTALS PULL, EXPECTED 2 CREDITS
  </footer>

</div>

<script>
const MATRIX_URL = 'data/site/war_room_market_matrix.json';
const HEALTH_URL = 'data/site/war_room_health.json';
const ACTIVITY_URL = 'data/site/war_room_activity.json';
const MATCHUPS_CONTEXT_URL = 'data/site/matchups_view.json';
const LIVE_VERSION_URL = 'https://control.barnseywr.com/war-room/live/version';
const LIVE_MATRIX_URL = 'https://control.barnseywr.com/war-room/live/market-matrix';
const LIVE_HEALTH_URL = 'https://control.barnseywr.com/war-room/live/health';
const LIVE_ACTIVITY_URL = 'https://control.barnseywr.com/war-room/live/activity';

let MATRIX = null;
let HEALTH = null;
let ACTIVITY = null;
let MATCHUPS_CONTEXT = null;
let MATCHUPS_CONTEXT_PROMISE = null;
let ACTIVITY_FILTER = 'MARKET';
let SEARCH_QUERY = '';
let SELECTED_GAME_ID = null;
let SELECTED_GAME_ACTIVITY = null;
let ACTIVITY_VERSION = null;
const GAME_ACTIVITY_CACHE = new Map();
let ACTIVE_MARKET = 'spread';
// Bowl season opens directly to the provisional/official postseason board.
// A later user selection remains active for the life of the page session.
let ACTIVE_WEEK = '99';
let ACTIVE_SCOPE = 'FBS';
const INITIAL_MOBILE_VIEW = window.matchMedia('(max-width:900px)').matches;
let SORT_KEY = INITIAL_MOBILE_VIEW ? 'spread_edge' : 'best_edge';
let SORT_DIR = 'desc';

const TEAM_ABBREVIATIONS = __TEAM_ABBREVIATIONS__;

const BOOK_ABBR = {
  DraftKings:'DK',
  FanDuel:'FD',
  BetMGM:'MGM',
  Caesars:'CZR',
  Pinnacle:'PINN',
  Novig:'NOVIG',
  ProphetX:'PROPHET',
  Kalshi:'KALSHI'
};

function esc(v){
  return String(v ?? '')
    .replace(/&/g,'&amp;')
    .replace(/</g,'&lt;')
    .replace(/>/g,'&gt;')
    .replace(/"/g,'&quot;');
}

function fmtPrice(v){
  if(v === null || v === undefined || v === '') return '';
  const n = Number(v);
  if(!Number.isFinite(n)) return '';
  return n > 0 ? `+${n}` : `${n}`;
}

function fmtLine(v){
  if(v === null || v === undefined || v === '') return '—';
  const n = Number(v);
  if(!Number.isFinite(n)) return '—';
  if(n === 0) return 'PK';
  return n > 0 ? `+${n}` : `${n}`;
}

function quoteText(q){
  if(!q) return '—';
  return `${fmtLine(q.line)} ${fmtPrice(q.price)}`;
}

function totalQuoteText(q){
  if(!q) return '—';

  const prefix =
    q.side === 'under'
      ? 'U'
      : 'O';

  const n = Number(q.line);

  return `${prefix}${
    Number.isFinite(n) ? n : '—'
  } ${fmtPrice(q.price)}`;
}


function fmtKickoffDateET(value){
  if(!value) return '—';

  // A canonical date without a time is a calendar date, not midnight UTC.
  // Parsing YYYY-MM-DD with Date() shifts it to the prior day in US time zones.
  const dateOnly=String(value).match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if(dateOnly) return `${Number(dateOnly[2])}/${Number(dateOnly[3])}`;

  const d = new Date(value);
  if(Number.isNaN(d.getTime())) return '—';

  return new Intl.DateTimeFormat(
    'en-US',
    {
      timeZone:'America/New_York',
      month:'numeric',
      day:'numeric'
    }
  ).format(d);
}

function gameCalendarDate(game){
  return game?.kickoff_time || game?.date || null;
}

function fmtKickoffTimeET(value){
  if(!value) return '—';

  const d = new Date(value);
  if(Number.isNaN(d.getTime())) return '—';

  return new Intl.DateTimeFormat(
    'en-US',
    {
      timeZone:'America/New_York',
      hour:'numeric',
      minute:'2-digit',
      hour12:true
    }
  ).format(d) + ' ET';
}


function fmtStatusDate(value){
  if(!value) return '';

  const d = new Date(
    String(value).length === 10
      ? `${value}T12:00:00Z`
      : value
  );

  if(Number.isNaN(d.getTime())){
    return String(value);
  }

  return new Intl.DateTimeFormat(
    'en-US',
    {
      timeZone:'America/New_York',
      month:'numeric',
      day:'numeric'
    }
  ).format(d);
}


function fmtDateTimeET(value){
  if(!value) return '—';

  const d = new Date(value);

  if(Number.isNaN(d.getTime())){
    return String(value);
  }

  return new Intl.DateTimeFormat(
    'en-US',
    {
      timeZone:'America/New_York',
      month:'numeric',
      day:'numeric',
      hour:'numeric',
      minute:'2-digit',
      hour12:true
    }
  ).format(d) + ' ET';
}

function fmtStatusTimeET(value){
  if(!value) return '';

  const d = new Date(value);

  if(Number.isNaN(d.getTime())){
    return '';
  }

  return new Intl.DateTimeFormat(
    'en-US',
    {
      timeZone:'America/New_York',
      hour:'numeric',
      minute:'2-digit',
      hour12:true
    }
  ).format(d);
}

function healthDot(color){
  return `<span class="dot ${esc(color || 'RED')}"></span>`;
}

function quoteBundle(game,book){
  const market = game?.market || {};

  if(book === 'Pinnacle'){
    return market.pinnacle || null;
  }

  return market.primary_sportsbooks?.[book] ||
    market.exchanges?.[book] ||
    null;
}

function hasSpreadQuote(bundle){
  return Boolean(
    bundle?.spread?.away &&
    bundle?.spread?.home
  );
}

function hasTotalQuote(bundle){
  return Boolean(
    bundle?.total?.over &&
    bundle?.total?.under
  );
}

function selectedBookCoverage(book,rows){
  const coverage = {
    required:rows.length,
    games:0,
    spread:0,
    total:0,
    latestQuoteAt:null
  };

  rows.forEach(game=>{
    const bundle = quoteBundle(game,book);
    const spread = hasSpreadQuote(bundle);
    const total = hasTotalQuote(bundle);

    if(spread || total) coverage.games += 1;
    if(spread) coverage.spread += 1;
    if(total) coverage.total += 1;

    const acceptedQuotes = [
      ...(spread ? [bundle.spread.away, bundle.spread.home] : []),
      ...(total ? [bundle.total.over, bundle.total.under] : [])
    ];

    acceptedQuotes.forEach(quote=>{
      const timestamp = quote.last_update || quote.pulled_at;
      const parsed = timestamp ? new Date(timestamp).getTime() : NaN;
      const current = coverage.latestQuoteAt
        ? new Date(coverage.latestQuoteAt).getTime()
        : NaN;
      if(Number.isFinite(parsed) && (!Number.isFinite(current) || parsed > current)){
        coverage.latestQuoteAt = timestamp;
      }
    });
  });

  return coverage;
}

function selectedBookStatus(coverage){
  if(!coverage.required){
    return {status:'UNAVAILABLE',color:'GRAY'};
  }
  if(
    coverage.games === coverage.required &&
    coverage.spread === coverage.required &&
    coverage.total === coverage.required
  ){
    return {status:'CURRENT_HEALTHY',color:'GREEN'};
  }
  if(coverage.games > 0 && (coverage.spread > 0 || coverage.total > 0)){
    return {status:'CURRENT_PARTIAL',color:'YELLOW'};
  }
  return {status:'UNAVAILABLE',color:'RED'};
}

function fmtQuoteAge(value){
  if(!value) return '—';
  const ageSeconds = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 1000));
  if(!Number.isFinite(ageSeconds)) return '—';
  if(ageSeconds < 60) return `${ageSeconds}s`;
  if(ageSeconds < 3600) return `${Math.floor(ageSeconds / 60)}m`;
  return `${Math.floor(ageSeconds / 3600)}h`;
}

function coveragePct(value,required){
  if(!required) return 0;
  return Math.round((Number(value || 0) / required) * 100);
}

function sourceCoverage(domain,source,rows){
  const entries = rows.map(
    game => game?.standard_freshness?.[domain]?.sources?.[source] || null
  );

  const available = entries.filter(
    item => item?.participating === true
  );

  const fresh = available.filter(
    item =>
      item?.health_state === 'CURRENT' ||
      item?.health_state === 'UPDATED' ||
      item?.health_state === 'PRE_GAME'
  );

  const stale = available.filter(
    item => item?.health_state === 'STALE'
  );

  const updated = available.filter(
    item => item?.accepted_update === true
  );

  const acceptedUpdates = available
    .map(item => item.latest_accepted_update_at)
    .filter(Boolean)
    .sort();

  const lastChangedAt = acceptedUpdates.length
    ? acceptedUpdates[acceptedUpdates.length - 1]
    : null;

  const healthPulls = available
    .map(item => item.health_pulled_at)
    .filter(Boolean)
    .sort();

  const latestHealthPullAt = healthPulls.length
    ? healthPulls[healthPulls.length - 1]
    : null;

  const authorityStates = [...new Set(
    entries
      .map(item => item?.state)
      .filter(Boolean)
  )];

  const healthStates = [...new Set(
    entries
      .map(item => item?.health_state)
      .filter(Boolean)
  )];

  return {
    required:rows.length,
    available:available.length,
    fresh:fresh.length,
    stale:stale.length,
    updated:updated.length,
    missing:rows.length - available.length,
    lastChangedAt,
    latestHealthPullAt,
    states:authorityStates,
    healthStates
  };
}
function coverageStatus(coverage){
  if(!coverage.required){
    return {status:'UNAVAILABLE',color:'GRAY'};
  }

  if(
    coverage.available === coverage.required &&
    coverage.fresh === coverage.required
  ){
    return {status:'CURRENT',color:'GREEN'};
  }

  if(coverage.available > 0){
    return {status:'DEGRADED',color:'YELLOW'};
  }

  return {status:'UNAVAILABLE',color:'RED'};
}
function sourceHealthTooltip(label,status,coverage,fallback){
  const authorityUpdated =
    coverage.lastChangedAt ||
    fallback?.latest_accepted_update_at ||
    fallback?.last_changed_at ||
    null;

  const sourcePulled =
    coverage.latestHealthPullAt ||
    fallback?.latest_pulled_at ||
    fallback?.latest_pull_at ||
    fallback?.pulled_at ||
    null;

  const lines = [
    label,
    `Status: ${status.status}`,
    `Availability: ${coverage.available}/${coverage.required}`
  ];

  if(sourcePulled){
    lines.push(`Latest source pull: ${fmtDateTimeET(sourcePulled)}`);
  } else {
    lines.push('Latest source pull: UNVERIFIED');
  }

  if(authorityUpdated){
    lines.push(`Last accepted authority update: ${fmtDateTimeET(authorityUpdated)}`);
  } else {
    lines.push('Last accepted authority update: UNVERIFIED');
  }

  return lines.join('\n');
}
function edgeClass(edge){
  const n = numericSortValue(edge);
  if(n === null) return 'watch';
  if(n >= 3) return 'action';
  if(n >= 2) return 'lean';
  return 'watch';
}

function numericSortValue(v){
  if(
    v === null ||
    v === undefined ||
    v === ''
  ){
    return null;
  }

  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function normalizedModelState(value){
  return String(value || 'UNAVAILABLE').trim().toUpperCase().replace(/[\s-]+/g,'_');
}

function currentRows(){
  if(!MATRIX) return [];

  let rows = MATRIX.games || [];

  if(ACTIVE_SCOPE === 'FBS'){
    rows = rows.filter(
      g => g.scope?.fbs_vs_fbs === true
    );
  }

  if(ACTIVE_WEEK !== 'ALL'){
    rows = rows.filter(
      g => String(g.week) === String(ACTIVE_WEEK)
    );
  }

  if(SEARCH_QUERY){
    const needle=SEARCH_QUERY.trim().toLowerCase();
    if(needle){
      rows=rows.filter(g=>
        String(g.away_team || '').toLowerCase().includes(needle) ||
        String(g.home_team || '').toLowerCase().includes(needle)
      );
    }
  }

  return [...rows].sort((a,b)=>{

    let av;
    let bv;

    if(SORT_KEY === 'date'){
      av = new Date(gameCalendarDate(a) || 0).getTime();
      bv = new Date(gameCalendarDate(b) || 0).getTime();
    }

    else if(SORT_KEY === 'home_team'){
      av = String(a.home_team || '');
      bv = String(b.home_team || '');
    }

    else if(SORT_KEY === 'spread_edge'){
      av = numericSortValue(
        displayedEdge(a,'spread')?.best_edge
      );

      bv = numericSortValue(
        displayedEdge(b,'spread')?.best_edge
      );
    }

    else if(SORT_KEY === 'total_edge'){
      av = numericSortValue(
        displayedEdge(a,'total')?.best_edge
      );

      bv = numericSortValue(
        displayedEdge(b,'total')?.best_edge
      );
    }

    else if(SORT_KEY === 'model_state'){
      av = normalizedModelState(a.state);
      bv = normalizedModelState(b.state);
    }

    else{
      const aSpread = numericSortValue(
        displayedEdge(a,'spread')?.best_edge
      );

      const aTotal = numericSortValue(
        displayedEdge(a,'total')?.best_edge
      );

      const bSpread = numericSortValue(
        displayedEdge(b,'spread')?.best_edge
      );

      const bTotal = numericSortValue(
        displayedEdge(b,'total')?.best_edge
      );

      av = Math.max(
        aSpread ?? -999,
        aTotal ?? -999
      );

      bv = Math.max(
        bSpread ?? -999,
        bTotal ?? -999
      );
    }

    if(av === null) av = -999999;
    if(bv === null) bv = -999999;

    if(SORT_KEY === 'home_team' || SORT_KEY === 'model_state'){
      const comparison = av.localeCompare(bv, undefined, {sensitivity:'base'});
      if(comparison){
        return SORT_DIR === 'asc' ? comparison : -comparison;
      }
    }

    else if(av !== bv){
      return SORT_DIR === 'asc'
        ? av - bv
        : bv - av;
    }

    return String(gameCalendarDate(a) || '').localeCompare(
      String(gameCalendarDate(b) || '')
    );
  });
}

function sortArrow(key){
  if(SORT_KEY !== key) return '';

  return `
    <span class="sort-arrow">
      ${SORT_DIR === 'asc' ? '▲' : '▼'}
    </span>
  `;
}

function setSort(key){
  if(SORT_KEY === key){
    SORT_DIR =
      SORT_DIR === 'asc'
        ? 'desc'
        : 'asc';
  }else{
    SORT_KEY = key;

    SORT_DIR = (key === 'date' || key === 'home_team' || key === 'model_state') ? 'asc' : 'desc';
  }

  renderMatrix();
  syncMobileControls();
}

function renderHealth(){
  const books = HEALTH?.books || {};
  const strip = document.getElementById('healthStrip');
  const rows = currentRows();
  const projectionRows = ACTIVE_WEEK === 'ALL'
    ? []
    : rows.filter(game => game.scope?.fbs_vs_fbs === true);

  const ordered = [
    'DraftKings',
    'FanDuel',
    'BetMGM',
    'Caesars',
    'Pinnacle',
    'Novig',
    'ProphetX',
    'Kalshi'
  ];

  strip.innerHTML =
    `<span class="health-title">MARKET HEALTH</span>` +
    ordered.map(book=>{
      const h = books[book] || {};
      const coverage = selectedBookCoverage(book,rows);
      const selected = selectedBookStatus(coverage);
      const title = [
        `${book} selected-week status: ${selected.status}`,
        `Selected-week games: ${coverage.games}/${coverage.required}`,
        `Spread: ${coverage.spread}/${coverage.required}`,
        `Total: ${coverage.total}/${coverage.required}`,
        coverage.latestQuoteAt ? `Latest selected-week quote: ${fmtDateTimeET(coverage.latestQuoteAt)}` : 'Latest selected-week quote: —',
        coverage.latestQuoteAt ? `Quote age: ${fmtQuoteAge(coverage.latestQuoteAt)}` : null,
        `Global diagnostic status: ${h.status || 'UNKNOWN'}`,
        `Global acquisition coverage: ${h.games_with_any_quote ?? 0} games`,
        h.participated_in_last_fast_pull === false
          ? 'Provider participation: not seen in latest global pull'
          : 'Provider participation: seen in latest global pull'
      ].filter(Boolean).join('\n');

      return `
        <span class="health-book" title="${esc(title)}">
          ${healthDot(selected.color)}
          ${esc(BOOK_ABBR[book] || book)}
          <span class="health-detail">
            ${coverage.games}/${coverage.required}
            ${coverage.latestQuoteAt ? ` · ${esc(fmtStatusTimeET(coverage.latestQuoteAt))}` : ''}
          </span>
        </span>
      `;
    }).join('');

  const ratings =
    HEALTH?.ratings_health?.sources || {};

  const ratingsStrip =
    document.getElementById('ratingsHealthContent');

  if(ratingsStrip){
    const weekProjectionHealth =
      ACTIVE_WEEK === 'ALL'
        ? null
        : HEALTH?.projection_health?.by_week?.[String(ACTIVE_WEEK)] || null;

    const sourceItem = (domain,key,label,healthKey) => {
      const coverage = sourceCoverage(domain,key,projectionRows);
      const status = coverageStatus(coverage);
      const fallback = ratings[healthKey] || {};
      const updated = coverage.latestHealthPullAt ||
        coverage.lastChangedAt ||
        fallback.latest_pulled_at ||
        fallback.last_changed_at ||
        null;
      let title = sourceHealthTooltip(
        label,status,coverage,fallback
      );

      if(healthKey === 'MAS'){
        const m=HEALTH?.massey_refresh || {};
        const details=[
          title,
          '',
          `Massey refresh: ${m.status || 'NEVER_RUN'}`,
          `Last checked: ${m.last_checked_at ? fmtDateTimeET(m.last_checked_at) : '—'}`,
          `Last changed: ${m.last_changed_at ? fmtDateTimeET(m.last_changed_at) : '—'}`,
          `Model applied: ${m.last_model_applied_at ? fmtDateTimeET(m.last_model_applied_at) : '—'}`
        ];
        title=details.join('\n');
      }

      return `
        <span class="health-book" title="${esc(title)}">
          ${healthDot(status.color)}
          ${esc(label)}
          ${updated ? `<span class="health-detail">${esc(fmtStatusTimeET(updated))}</span>` : ''}
        </span>
      `;
    };

    const overall = (label,state) => {
      const resolved = state || {
        color:'GRAY',
        status: ACTIVE_WEEK === 'ALL' ? 'SELECT WEEK' : 'UNAVAILABLE'
      };

      return `
        <span class="model-health-label">
          ${healthDot(resolved.color)}
          ${esc(label)}
          <span class="health-status ${esc(resolved.color || '')}">
            ${esc(resolved.status || 'UNAVAILABLE')}
          </span>
        </span>
      `;
    };

    const spreadSources = [
      sourceItem('spread','SP+','SP+','SP+'),
      sourceItem('spread','FPI','FPI','FPI'),
      sourceItem('spread','TeamRankings','TeamRankings','TR'),
      sourceItem('spread','DRatings','DRatings','DR')
    ].join('');

    const totalSources = [
      sourceItem('total','SP+','SP+ Total','SP+'),
      sourceItem('total','Massey Dual','Massey Dual','MAS'),
      sourceItem('total','DRatings Total','DRatings Total','DR')
    ].join('');

    ratingsStrip.innerHTML = `
      <span class="health-title">RATINGS / MODEL HEALTH</span>
      <div class="model-health-rows">
        <div class="model-health-row">
          ${overall('SPREAD',weekProjectionHealth?.spread)}
          ${spreadSources}
        </div>
        <div class="model-health-row">
          ${overall('TOTAL',weekProjectionHealth?.total)}
          ${totalSources}
        </div>

      </div>
    `;
  }

  const q = HEALTH?.api_quota || {};

  document.getElementById('topHealth').innerHTML = `
    <span title="${esc(HEALTH?.fast_market_refresh?.refresh_id || '')}">
      ${healthDot(q.color)}
      API ${esc(q.status || 'UNKNOWN')}
      · MARKET ${esc(fmtDateTimeET(HEALTH?.fast_market_refresh?.last_fast_pull_at))}
    </span>
  `;

  const mobileHealth=document.getElementById('mobileStickyHealth');
  if(mobileHealth){
    mobileHealth.innerHTML=`${healthDot(q.color)}API ${esc(q.status || 'UNKNOWN')} · UPDATED ${esc(fmtStatusTimeET(HEALTH?.fast_market_refresh?.last_fast_pull_at))}`;
  }

  document.getElementById('summaryQuota').innerHTML =
    `<span class="${String(q.color || '').toLowerCase()}">` +
    `${esc(q.credits_remaining ?? '—')} left</span>`;

  const covered = ordered.filter(
    b => selectedBookStatus(selectedBookCoverage(b,rows)).color !== 'RED'
  ).length;

  document.getElementById('summaryBooks').innerHTML =
    `<span class="green">${covered}</span> / ${ordered.length} COVERING`;


}

function operationalWeek(weeks,rows){
  if(!weeks.length) return 'ALL';

  const now=Date.now();
  const postGameGraceMs=12*60*60*1000;

  const candidates=weeks.map(week=>{
    const kickoffs=rows
      .filter(game=>String(game.week)===String(week))
      .map(game=>new Date(game.kickoff_time || game.date || 0).getTime())
      .filter(Number.isFinite);

    return {
      week,
      firstKickoff:kickoffs.length ? Math.min(...kickoffs) : null,
      lastKickoff:kickoffs.length ? Math.max(...kickoffs) : null
    };
  }).filter(row=>row.lastKickoff!==null);

  const current=candidates
    .filter(row=>row.lastKickoff+postGameGraceMs>=now)
    .sort((a,b)=>a.firstKickoff-b.firstKickoff);

  return current.length
    ? String(current[0].week)
    : String(weeks[weeks.length-1]);
}

function matrixAvailableWeeks(){
  if(Array.isArray(MATRIX?.available_weeks) && MATRIX.available_weeks.length){
    return [...MATRIX.available_weeks]
      .sort((a,b)=>Number(a)-Number(b));
  }

  return [...new Set(
    (MATRIX?.games || [])
      .map(game=>game.week)
      .filter(value=>value !== null && value !== undefined)
  )].sort((a,b)=>Number(a)-Number(b));
}

function fillWeeks(){
  const select = document.getElementById('weekSelect');

  const scopeRows = (MATRIX?.games || []).filter(
    g => ACTIVE_SCOPE !== 'FBS' ||
         g.scope?.fbs_vs_fbs === true
  );

  const weeks = matrixAvailableWeeks();

  select.innerHTML =
    `<option value="ALL">ALL WEEKS</option>` +
    weeks
      .map(
        w => `<option value="${esc(w)}">${String(w)==='99'?'BOWLS':`WEEK ${esc(w)}`}</option>`
      )
      .join('');

  if(MATRIX?.selected_week && ACTIVE_WEEK === 'AUTO'){
    ACTIVE_WEEK = String(MATRIX.selected_week);
  }else if(
    ACTIVE_WEEK === 'AUTO' ||
    (
      ACTIVE_WEEK !== 'ALL' &&
      !weeks.some(
        w => String(w) === String(ACTIVE_WEEK)
      )
    )
  ){
    ACTIVE_WEEK = operationalWeek(weeks,scopeRows);
  }

  select.value = ACTIVE_WEEK;
  syncMobileControls();
}

function syncMobileControls(){
  const desktopScope=document.getElementById('scopeSelect');
  const desktopWeek=document.getElementById('weekSelect');
  const mobileScope=document.getElementById('mobileScopeSelect');
  const mobileWeek=document.getElementById('mobileWeekSelect');
  const mobileSort=document.getElementById('mobileSortSelect');
  if(mobileScope) mobileScope.value=String(ACTIVE_SCOPE);
  if(mobileWeek && desktopWeek){
    mobileWeek.innerHTML=desktopWeek.innerHTML;
    mobileWeek.value=String(ACTIVE_WEEK);
  }
  if(mobileSort) mobileSort.value=String(SORT_KEY);
  if(desktopScope) desktopScope.value=String(ACTIVE_SCOPE);
}

function getQuote(game, book, market, side){
  return game?.market
    ?.primary_sportsbooks
    ?.[book]
    ?.[market]
    ?.[side] || null;
}

function renderSummary(){
  const rows = currentRows();

  const spreadEdges = rows
    .map(g => numericSortValue(displayedEdge(g,'spread')?.best_edge))
    .filter(v => v !== null);

  const totalEdges = rows
    .map(g => numericSortValue(displayedEdge(g,'total')?.best_edge))
    .filter(v => v !== null);

  const spreadAction = spreadEdges.filter(x=>x>=3).length;
  const spreadLean = spreadEdges.filter(x=>x>=2 && x<3).length;

  const totalAction = totalEdges.filter(x=>x>=3).length;
  const totalLean = totalEdges.filter(x=>x>=2 && x<3).length;

  document.getElementById('summaryMarkets').innerHTML =
    `<span class="green">${rows.length}</span> games`;

  document.getElementById('summarySpread').innerHTML =
    `<span class="green">BET ${spreadAction}</span> ` +
    `<span class="yellow">LEAN ${spreadLean}</span>`;

  document.getElementById('summaryTotal').innerHTML =
    `<span class="green">BET ${totalAction}</span> ` +
    `<span class="yellow">LEAN ${totalLean}</span>`;

  const counts = rows.reduce((acc,g)=>{
    acc[g.state] = (acc[g.state] || 0) + 1;
    return acc;
  },{});

  document.getElementById('summaryState').innerHTML =
    `<span class="cyan">HYB ${counts.HYBRID || 0}</span> · ` +
    `<span class="red">ST ${counts.STALE || 0}</span>`;
}

function renderHead(){
  document.getElementById('matrixHead').innerHTML = `
    <tr>
      <th class="matrix-header-cell matchup-col">
        <span class="matchup-sort-head">
          <button class="matchup-sort-button ${SORT_KEY === 'date' ? 'active' : ''}" type="button" onclick="setSort('date')">
            DATE ${sortArrow('date') || '↕'}
          </button>
          <button class="matchup-sort-button ${SORT_KEY === 'home_team' ? 'active' : ''}" type="button" onclick="setSort('home_team')">
            HOME ${SORT_KEY === 'home_team' ? sortArrow('home_team') : 'A–Z'}
          </button>
        </span>
      </th>

      <th class="matrix-header-cell model-col spread-group"><span class="spread-label">SPREAD</span><br>MODEL</th>
      <th class="matrix-header-cell shadow-col spread-group"><span class="spread-label">SPREAD</span><br>SHADOW</th>
      <th class="matrix-header-cell best-col spread-group"><span class="spread-label">SPREAD</span><br>BEST</th>

      <th
        class="matrix-header-cell edge-col spread-group edge-focus sortable"
        onclick="setSort('spread_edge')"
      >
        <span class="spread-label">SPREAD</span><br>EDGE ${sortArrow('spread_edge')}
      </th>

      <th class="matrix-header-cell model-col total-group">TOTAL<br>MODEL</th>
      <th class="matrix-header-cell shadow-col total-group">TOTAL<br>SHADOW</th>
      <th class="matrix-header-cell best-col total-group">TOTAL<br>BEST</th>

      <th
        class="matrix-header-cell edge-col total-group edge-focus sortable"
        onclick="setSort('total_edge')"
      >
        TOTAL<br>EDGE ${sortArrow('total_edge')}
      </th>

      <th class="matrix-header-cell l2-trend-col context-group">L2 TREND</th>
      <th class="matrix-header-cell model-fit-col context-group">PERF<br>VS MODEL</th>
      <th class="matrix-header-cell state-col context-group sortable" onclick="setSort('model_state')">
        <span class="header-tooltip" tabindex="0">
          MODEL<br>STATE
          <span class="header-tooltip-panel" role="tooltip">
            <span class="state-definition"><strong>STALE</strong> · Market exists; Standard inputs are from the prior update cycle.</span>
            <span class="state-definition"><strong>SHADOW</strong> · New market exists and Shadow projections are available.</span>
            <span class="state-definition"><strong>HYBRID</strong> · Some weekly Standard inputs updated; the full set is incomplete.</span>
            <span class="state-definition"><strong>UPDATED</strong> · All scheduled Standard inputs for the week are current.</span>
          </span>
        </span>
        ${sortArrow('model_state')}
      </th>
    </tr>
  `;
}

function manualDisplayActive(game){
  return (
    String(game?.operator_model?.mode || 'AUTO').toUpperCase() === 'MANUAL' &&
    game?.edge_state === 'ACTIVE'
  );
}

function displayedModelValue(game,market){
  if(manualDisplayActive(game)){
    const manual=game?.operator_model?.manual?.[market];
    const value=Number(manual?.value);

    if(Number.isFinite(value)){
      return value;
    }
  }

  const authority=game?.authority?.[market]?.value;
  const authorityNumber=Number(authority);

  if(Number.isFinite(authorityNumber)){
    return authorityNumber;
  }

  const fallback=market==='spread'
    ? game?.models?.standard_spread?.value_home_line
    : game?.models?.standard_total?.value_total;

  const fallbackNumber=Number(fallback);

  return Number.isFinite(fallbackNumber)
    ? fallbackNumber
    : null;
}

function displayedEdge(game,market){
  if(manualDisplayActive(game)){
    const manual=game?.operator_model?.manual?.[market];
    const value=Number(manual?.value);
    const edge=game?.operator_model?.manual_edges?.[market];

    if(Number.isFinite(value) && edge){
      return edge;
    }
  }

  return game?.edges?.[market] || null;
}

function manualModelLabel(game,market){
  if(!manualDisplayActive(game)) return '';

  const manual=game?.operator_model?.manual?.[market];

  if(!manual || !Number.isFinite(Number(manual.value))){
    return '';
  }

  const sources=manual.participating_sources || [];

  if(!sources.length) return '';

  return `MANUAL · ${sources.map(source=>{
    if(source==='TeamRankings') return 'TR';
    if(source==='DRatings Total') return 'DR';
    if(source==='Massey Dual') return 'MAS';
    return source;
  }).join(' + ')}`;
}


function modelDisplay(value, market){
  if(
    value === null ||
    value === undefined ||
    value === ''
  ){
    return '—';
  }

  const n = Number(value);

  if(!Number.isFinite(n)){
    return '—';
  }

  return n.toFixed(1);
}

function edgeDisplay(value){
  const n = numericSortValue(value);

  if(n === null || n < 0){
    return '—';
  }

  return Math.abs(n) < .05 ? '0' : n.toFixed(1);
}

function spreadDecision(game, side, edge, useShortName=false){
  const n = numericSortValue(edge);
  if(!side || n === null || n <= 0){
    return edgeDisplay(edge);
  }
  const team = side === 'away' ? game.away_team : game.home_team;
  const displayTeam = useShortName ? (TEAM_ABBREVIATIONS[team] || team) : team;
  const slug = teamLogoSlug(team);
  return `<span class="decision-edge" title="Bet ${esc(team)}"><span class="decision-edge-main"><span class="team-logo-holder"><img src="logos/${esc(slug)}.png" alt="${esc(team)}" onerror="this.parentElement.style.display='none'"></span><span>${edgeDisplay(edge)}</span></span><span class="decision-team-name" title="${esc(team)}">${esc(displayTeam)}</span></span>`;
}

function totalDecision(side, edge){
  const n = numericSortValue(edge);
  if(!side || n === null){
    return edgeDisplay(edge);
  }
  const label = side === 'under' ? 'U' : 'O';
  const value = edgeDisplay(edge);
  return `<span class="decision-edge total-decision" title="${side === 'under' ? 'Under' : 'Over'}"><span class="decision-edge-main"><span class="decision-side">${label}</span><span>${value}</span></span></span>`;
}

const SPREAD_COMPONENTS = ['SP+','FPI','TeamRankings','DRatings'];
const TOTAL_COMPONENTS = ['SP+','Massey Dual','DRatings Total'];

function spreadComponentDisplay(value, game){
  const n = Number(value);
  if(!Number.isFinite(n)) return '—';
  if(Math.abs(n) < .05) return 'PK';
  const team = n > 0 ? game.home_team : game.away_team;
  return `${esc(team)} -${Math.abs(n).toFixed(1)}`;
}

function spreadFavoriteLogo(game,value){
  const n=Number(value);
  if(!Number.isFinite(n) || Math.abs(n)<.05) return '';
  const team=n<0?game.home_team:game.away_team;
  const slug=teamLogoSlug(team);
  return `<span class="team-logo-holder" title="${esc(team)} projected favorite"><img src="logos/${esc(slug)}.png" alt="${esc(team)}" onerror="this.parentElement.style.display='none'"></span>`;
}

function modelTooltip(game, market, shownOverride=null){
  const model = market === 'spread'
    ? game?.models?.standard_spread
    : game?.models?.standard_total;
  const authority = game?.authority?.[market] || {};
  const components = market === 'spread' ? SPREAD_COMPONENTS : TOTAL_COMPONENTS;
  const values = model?.component_values || {};
  const freshness = game?.standard_freshness?.[market]?.sources || {};
  const projectionAuthority = String(authority.projection_authority || model?.authority || 'UNAVAILABLE');
  const hybridActive = projectionAuthority === 'HYBRID_REFRESHED_SOURCES';
  const hybridComponents = new Set(authority.hybrid_components || []);
  const authorityWeights = hybridActive
    ? (authority.hybrid_weights_used || {})
    : (model?.weights_used || {});
  const rows = components.map(name=>{
    const value = values[name];
    const missing = value === null || value === undefined || value === '' || !Number.isFinite(Number(value));
    const freshnessRow = freshness[name] || {};
    const freshnessState = String(
      freshnessRow.health_state ||
      freshnessRow.state ||
      ''
    ).toUpperCase();
    const manual=manualDisplayActive(game)
      ? game?.operator_model?.manual?.[market]
      : null;
    const manualWeight=Number(manual?.weights_used?.[name]);

    const authorityWeight = Number(authorityWeights[name]);
    const authorityParticipating = hybridActive
      ? hybridComponents.has(name) && Number.isFinite(authorityWeight)
      : Number.isFinite(authorityWeight);
    const displayParticipating = manual
      ? Number.isFinite(manualWeight)
      : authorityParticipating;
    const freshnessClass = missing
      ? 'unavailable'
      : !displayParticipating
        ? 'excluded'
      : freshnessRow.participating !== true
        ? 'missing'
        : ['CURRENT','UPDATED','PRE_GAME'].includes(freshnessState)
          ? 'updated'
          : ['STALE','CARRY_FORWARD','DEGRADED'].includes(freshnessState)
            ? 'stale'
            : 'available';
    const shown = missing ? '—' : market === 'spread' ? spreadComponentDisplay(value,game) : Number(value).toFixed(1);
    const label = market === 'total' && name === 'SP+' ? 'SP+ Total' : name;
    const timestamp = freshnessRow.snapshot_date || freshnessRow.pulled_at || model?.freshness_timestamp || '';

    const requested=new Set(
      manual?.requested_sources || []
    );

    let weightText;

    if(manual){
      if(Number.isFinite(manualWeight)){
        weightText=`${(manualWeight*100).toFixed(1)}%`;
      }else if(requested.has(name)){
        weightText='SELECTED · MISSING';
      }else{
        weightText='OFF';
      }
    }else if(authorityParticipating){
      weightText=`${(authorityWeight*100).toFixed(1)}% · ACTIVE`;
    }else if(missing){
      weightText='MISSING';
    }else{
      const stale = ['STALE','CARRY_FORWARD','DEGRADED'].includes(freshnessState);
      weightText=`EXCLUDED · NOT ACTIVE${stale?' · STALE':''}`;
    }

    return `<span class="model-component ${freshnessClass}" title="${timestamp ? `Source timestamp ${esc(timestamp)}` : 'Source timestamp unavailable'}"><span>${esc(label)} · ${weightText}</span><span>${shown}</span></span>`;
  }).join('');
  // The MODEL cell must display the same projection that drives EDGE.
  // Keep the Standard model/component payload for tooltip diagnostics,
  // but use the resolved game authority value for the visible number.
  const value = displayedModelValue(game,market);
  const projectedShown=market==='spread'
    ? `<span class="projection-value">${spreadFavoriteLogo(game,value)}<span>${modelDisplay(value,market)}</span></span>`
    : `<span>${modelDisplay(value,market)}</span>`;
  const modeLabel=manualModelLabel(game,market);
  const visible=shownOverride===null?projectedShown:shownOverride;
  return `<span class="model-tooltip" data-no-game-select tabindex="0" aria-label="${esc(modeLabel || 'Model components')}" onmouseenter="positionModelTooltip(this)" onmouseleave="closeModelTooltip(this)" onfocus="positionModelTooltip(this)" onblur="closeModelTooltip(this)" onpointerdown="handleModelTooltipPointer(event,this)">${visible}<span class="model-tooltip-panel" role="tooltip">${rows}</span></span>`;
}

let activeModelTooltipTrigger=null;

function positionModelTooltip(trigger){
  const source=trigger?.querySelector('.model-tooltip-panel');
  if(!source) return;

  if(activeModelTooltipTrigger && activeModelTooltipTrigger!==trigger){
    closeModelTooltip(activeModelTooltipTrigger);
  }
  closeModelTooltip(trigger);
  activeModelTooltipTrigger=trigger;
  trigger.classList.add('open');

  const panel=source.cloneNode(true);
  panel.classList.add('viewport-tooltip-panel');

  document.body.appendChild(panel);
  trigger._viewportTooltip=panel;

  panel.style.position='fixed';
  panel.style.display='block';
  panel.style.visibility='hidden';
  panel.style.opacity='1';
  panel.style.left='0px';
  panel.style.top='0px';
  panel.style.right='auto';
  panel.style.bottom='auto';
  panel.style.transform='none';
  panel.style.zIndex='10000';
  panel.style.pointerEvents='none';

  const rect=trigger.getBoundingClientRect();
  const width=panel.offsetWidth;
  const height=panel.offsetHeight;
  const gap=8;
  const margin=8;

  let left=rect.left+(rect.width-width)/2;
  left=Math.max(
    margin,
    Math.min(left,window.innerWidth-width-margin)
  );

  const roomAbove=rect.top-margin;
  const roomBelow=window.innerHeight-rect.bottom-margin;

  let top;

  // Prefer below for top rows; otherwise use whichever side fully fits.
  if(roomBelow>=height+gap){
    top=rect.bottom+gap;
  }else if(roomAbove>=height+gap){
    top=rect.top-height-gap;
  }else{
    top=Math.max(
      margin,
      Math.min(
        rect.bottom+gap,
        window.innerHeight-height-margin
      )
    );
  }

  panel.style.left=`${Math.round(left)}px`;
  panel.style.top=`${Math.round(top)}px`;
  panel.style.visibility='visible';
}

function closeModelTooltip(trigger){
  const panel=trigger?._viewportTooltip;

  if(panel){
    panel.remove();
    trigger._viewportTooltip=null;
  }

  trigger?.classList.remove('open');
  if(activeModelTooltipTrigger===trigger){
    activeModelTooltipTrigger=null;
  }
}

function handleModelTooltipPointer(event,trigger){
  if(event.pointerType==='mouse') return;
  event.preventDefault();
  event.stopPropagation();
  if(activeModelTooltipTrigger===trigger){
    closeModelTooltip(trigger);
  }else{
    positionModelTooltip(trigger);
  }
}

document.addEventListener('pointerdown',event=>{
  if(activeModelTooltipTrigger && !activeModelTooltipTrigger.contains(event.target)){
    closeModelTooltip(activeModelTooltipTrigger);
  }
},true);
window.addEventListener('scroll',()=>{
  if(activeModelTooltipTrigger) closeModelTooltip(activeModelTooltipTrigger);
},true);
window.addEventListener('resize',()=>{
  if(activeModelTooltipTrigger) closeModelTooltip(activeModelTooltipTrigger);
});


const TEAM_LOGO_SLUGS = {
  'Texas A&M':'texas-a-m'
};

function teamLogoSlug(team){
  if(!team) return '';

  if(TEAM_LOGO_SLUGS[team]){
    return TEAM_LOGO_SLUGS[team];
  }

  return String(team)
    .toLowerCase()
    .replace(/&/g, 'a')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function compositeRankClass(rank){
  const value=Number(rank);
  if(!Number.isInteger(value) || value<1) return '';
  if(value<=28) return 'rank-tier-1';
  if(value<=56) return 'rank-tier-2';
  if(value<=83) return 'rank-tier-3';
  if(value<=111) return 'rank-tier-4';
  if(value<=138) return 'rank-tier-5';
  return '';
}

function l2TrendRankClass(rank){
  const value=Number(rank);
  if(!Number.isInteger(value) || value<1 || value>138) return '';
  if(value<=28) return 'l2-tier-1';
  if(value<=55) return 'l2-tier-2';
  if(value<=83) return 'l2-tier-3';
  if(value<=110) return 'l2-tier-4';
  return 'l2-tier-5';
}

function l2TrendTeam(team,row,source){
  const slug=teamLogoSlug(team);
  const logo=`<span class="team-logo-holder"><img src="logos/${esc(slug)}.png" alt="${esc(team)}" onerror="this.parentElement.style.display='none'"></span>`;
  const change=Number(row?.l2_change);
  const rank=Number(row?.l2_rank);
  if(!Number.isFinite(change) || !Number.isInteger(rank)){
    return `<span class="l2-trend-team" title="${esc(team)} · two-week rating history unavailable">${logo}<span class="l2-trend-value unavailable">—</span><span class="l2-trend-rank">NR</span></span>`;
  }
  const signed=`${change>=0?'+':''}${change.toFixed(1)}`;

  const title=[
    team,
    `L2 Rating Change: ${signed}`,
    `L2 Improvement Rank: ${rank}/138`,
    source?.snapshot_date ? `Current Snapshot: ${source.snapshot_date}` : null,
    source?.baseline_snapshot_date ? `Two-Week Baseline: ${source.baseline_snapshot_date}` : null,
  ].filter(Boolean).join('\n');

  return `<span class="l2-trend-team" title="${esc(title)}">${logo}<span class="l2-trend-value">${signed}</span><span class="l2-trend-rank ${l2TrendRankClass(rank)}">${rank}</span></span>`;
}

function l2TrendCell(game){
  const trend=game.l2_trend || {};
  const source=MATRIX?.l2_trend_policy || {};
  return `<span class="l2-trend-stack">${l2TrendTeam(game.away_team,trend.away,source)}${l2TrendTeam(game.home_team,trend.home,source)}</span>`;
}

function modelFitNumber(value){
  if(value===null || value===undefined || value==='') return '—';
  const n=Number(value);
  return Number.isFinite(n)?`${n>=0?'+':''}${n.toFixed(1)}`:'—';
}

function modelFitDisplayNumber(value){
  if(value===null || value===undefined || value==='') return '—';
  const n=Number(value);
  if(!Number.isFinite(n)) return '—';
  const rounded=Math.round(n);
  return `${rounded>=0?'+':''}${rounded}`;
}

function modelFitState(value){
  return String(value||'UNAVAILABLE').replaceAll('_',' ');
}

function performanceValueClass(value){
  const n=Number(value);
  if(!Number.isFinite(n)) return '';
  if(n>=2) return 'positive';
  if(n<=-2) return 'negative';
  return 'neutral';
}

function modelFitTeam(team,row){
  const fit=row||{};
  const slug=teamLogoSlug(team);
  const games=Number(fit.performance_games_available)||0;
  const disagreement=fit.agreement==='DISAGREE';
  const title=[
    `${team} PERFORMANCE VS MODEL`,
    `${games} game${games===1?'':'s'} · ${modelFitState(fit.model_fit_health)} · ${modelFitState(fit.sample_state)}`,
    `Performance vs Model ${modelFitNumber(fit.performance_vs_model)}`,
    `Score vs Model ${modelFitNumber(fit.score_vs_model)}`,
    `SP+ vs Model ${modelFitNumber(fit.sp_plus_vs_model)}`,
    `CFBD vs Model ${modelFitNumber(fit.cfbd_vs_model)}`,
    disagreement && `DISAGREE${Number.isFinite(Number(fit.lens_gap))?` · gap ${Math.abs(Number(fit.lens_gap)).toFixed(1)}`:''}`
  ].filter(Boolean).join('\n');
  const disagree=disagreement?' disagree':'';
  const value=fit.performance_vs_model;
  const rank=fit.performance_vs_model_rank;
  return `<span class="model-fit-team${disagree}" title="${esc(title)}"><span class="team-logo-holder"><img src="logos/${esc(slug)}.png" alt="${esc(team)}" onerror="this.parentElement.style.display='none'"></span><span class="model-fit-value ${performanceValueClass(value)}">${modelFitDisplayNumber(value)}</span><span class="model-fit-rank ${compositeRankClass(rank)}">${rank?esc(rank):'—'}</span></span>`;
}

function modelFitCell(game){
  const fit=game.model_fit||{};
  return `<span class="model-fit-stack">${modelFitTeam(game.away_team,fit.away)}${modelFitTeam(game.home_team,fit.home)}</span>`;
}

function matchupTeam(team,rank,score=null,availability=null,portal=null){
  const slug = teamLogoSlug(team);
  const value=Number(rank);
  const valid=Number.isInteger(value) && value>=1 && value<=138;
  const scoreHtml=score===null || score===undefined || score==='' ? '' : `<span class="matchup-live-score">${esc(score)}</span>`;
  const outCount=Number(availability?.confirmed_out||0)+Number(availability?.expected_out||0);
  const availabilityHtml=outCount?`<span class="availability-count" title="${outCount} confirmed or expected bowl absences">OUT ${outCount}</span>`:'';
  const portalCount=Number(portal?.outgoing_available||0);
  const portalHtml=portalCount?`<span class="portal-count" title="${portalCount} outgoing players currently available in the transfer portal">PORTAL ${portalCount}</span>`:'';
  return `<div class="matchup-team"><span class="team-logo-holder"><img src="logos/${esc(slug)}.png" alt="${esc(team)}" onerror="this.parentElement.style.display='none'"></span><span class="team-composite-rank ${compositeRankClass(rank)}" title="Canonical composite rank">${valid?esc(value):'—'}</span><span class="matchup-team-name" title="${esc(team)}">${esc(team)}</span>${availabilityHtml}${portalHtml}${scoreHtml}</div>`;
}

function liveGameDisplay(game){
  const status=String(game?.live_status || '').toLowerCase();
  const hasScores=game?.live_away_score!==null && game?.live_away_score!==undefined &&
                  game?.live_home_score!==null && game?.live_home_score!==undefined;

  if(status==='in_progress'){
    const period=Number(game?.live_period);
    const periodText=Number.isFinite(period) ? `Q${period}` : 'LIVE';
    const clock=game?.live_clock ? ` · ${game.live_clock}` : '';
    return {
      active:true,
      label:`LIVE · ${periodText}${clock}`,
      awayScore:hasScores ? game.live_away_score : null,
      homeScore:hasScores ? game.live_home_score : null
    };
  }

  if(status==='final' || status==='completed'){
    return {
      active:true,
      label:'FINAL',
      awayScore:hasScores ? game.live_away_score : null,
      homeScore:hasScores ? game.live_home_score : null
    };
  }

  return {
    active:false,
    label:null,
    awayScore:null,
    homeScore:null
  };
}

function signalChip(team, count){
  const n = Number(count);

  if(!team || !Number.isFinite(n) || n <= 0){
    return '';
  }

  const slug = teamLogoSlug(team);

  return `
    <span
      class="signal-chip"
      title="${esc(team)} · ${n} betting signal${n === 1 ? '' : 's'}"
    >
      <span class="team-logo-holder"><img
        class="signal-logo"
        src="logos/${esc(slug)}.png"
        alt="${esc(team)}"
        onerror="this.parentElement.style.display='none'"
      ></span>
      <span class="signal-count">×${n}</span>
    </span>
  `;
}

function signalCell(game){
  const s = game?.betting_signals;

  if(!s || !s.total_count){
    return `<span class="signal-placeholder">—</span>`;
  }

  const chips = [
    signalChip(
      s.away?.team,
      s.away?.count
    ),
    signalChip(
      s.home?.team,
      s.home?.count
    )
  ].filter(Boolean);

  return `
    <div class="signal-stack">
      ${chips.join('')}
    </div>
  `;
}



function shadowTeamChip(team,ready){
  const slug=teamLogoSlug(team);
  return `<span class="shadow-team-chip" title="${esc(team)} · ${ready?'Shadow input ready':'Shadow input not ready'}"><span class="team-logo-holder"><img src="logos/${esc(slug)}.png" alt="${esc(team)}" onerror="this.parentElement.style.display='none'"></span><span class="shadow-team-mark ${ready?'ready':'waiting'}">${ready?'✓':'✕'}</span></span>`;
}

function signedImpact(value){
  if(value===null || value===undefined || value==='') return '—';
  const n=Number(value);
  return Number.isFinite(n)?`${n>=0?'+':''}${n.toFixed(2)}`:'—';
}

function shadowTooltipText(game,market,readyCount){
  const readiness=game?.shadow_readiness||{};
  const model=game?.models?.[`shadow_${market}`]||{};
  const historicalFrozen=model?.selection_reason==='EXACT_FROZEN_PREGAME_SNAPSHOT';
  if(historicalFrozen){
    return market==='spread'
      ? 'Historical Shadow spread unavailable — exact game-level value was not persisted pregame'
      : 'Exact frozen pregame Shadow total · component readiness remains as recorded';
  }
  if(game?.projection_freeze?.status==='FROZEN_PREKICKOFF' && market==='spread' && model?.value_home_line==null){
    return 'Historical Shadow spread unavailable — exact game-level value was not persisted pregame';
  }
  const contributions=readiness.team_contributions||{};
  const teamText=(side)=>{
    const team=side==='away'?game.away_team:game.home_team;
    const short=TEAM_ABBREVIATIONS[team]||team;
    const row=contributions?.[side]?.[market]||{};
    return `${short} ${signedImpact(row.net_impact)} ${market}`;
  };
  if(readyCount===2) return `${teamText('away')} · ${teamText('home')}`;
  if(readyCount===1){
    const readySide=readiness[`away_${market}_shadow_ready`]?'away':'home';
    const pendingSide=readySide==='away'?'home':'away';
    const pendingTeam=pendingSide==='away'?game.away_team:game.home_team;
    return `${teamText(readySide)} · ${(TEAM_ABBREVIATIONS[pendingTeam]||pendingTeam)} pending`;
  }
  const reasons=market==='spread'?readiness.spread_missing_reasons:readiness.total_missing_reasons;
  const reason=(reasons||[])[0]||readiness.market_readiness_reason||readiness.activation_reason||'no prior game';
  return `0/2 ready · ${String(reason).replace(/^validated\s+/i,'').replace(/\s+inputs unavailable$/i,' unavailable')}`;
}

function shadowDisplay(game, model, market){
  const readiness=game?.shadow_readiness||{};
  const awayReady=Boolean(readiness[`away_${market}_shadow_ready`]);
  const homeReady=Boolean(readiness[`home_${market}_shadow_ready`]);
  const readyCount=Number(awayReady)+Number(homeReady);
  const value=market==='spread'?model?.value_home_line:model?.value_total;
  const historicalFrozen=model?.selection_reason==='EXACT_FROZEN_PREGAME_SNAPSHOT';
  const available=(readyCount===2 || historicalFrozen) && model?.selection_status==='AVAILABLE' && value!==null && value!==undefined;
  const label=available?modelDisplay(value,market):(readyCount===0?'WAIT':readyCount===1?'PARTIAL':'UNAVAILABLE');
  const valueMarkup=available && market==='spread'
    ? `<span class="shadow-value-line">${spreadFavoriteLogo(game,value)}<span>${label}</span></span>`
    : label;
  const tooltip=shadowTooltipText(game,market,readyCount);
  return `<span class="model-tooltip" data-no-game-select tabindex="0" onmouseenter="positionModelTooltip(this)" onmouseleave="closeModelTooltip(this)" onfocus="positionModelTooltip(this)" onblur="closeModelTooltip(this)" onpointerdown="handleModelTooltipPointer(event,this)"><span class="shadow-team-state"><span class="shadow-team-icons">${shadowTeamChip(game.away_team,awayReady)}${shadowTeamChip(game.home_team,homeReady)}</span><span class="shadow-state-label ${available?'shadow-ready':'shadow-wait'}">${valueMarkup}</span></span><span class="model-tooltip-panel shadow-tooltip-panel" role="tooltip">${esc(tooltip)}</span></span>`;
}

const BOOK_LOGOS = {
  DraftKings:'draftkings', FanDuel:'fanduel', BetMGM:'betmgm',
  Caesars:'caesars', Pinnacle:'pinnacle', Novig:'novig',
  ProphetX:'prophetx', Kalshi:'kalshi'
};

function elapsedMinutes(value){
  const stamp=new Date(value).getTime();
  return Number.isFinite(stamp) ? Math.max(0,(Date.now()-stamp)/60000) : null;
}

function ageLabel(value){
  const minutes=elapsedMinutes(value);
  if(minutes===null) return 'age unavailable';
  if(minutes<1) return 'less than 1 minute ago';
  if(minutes<60) return `${Math.floor(minutes)} minutes ago`;
  const hours=Math.floor(minutes/60);
  return `${hours} hour${hours===1?'':'s'} ago`;
}

function openerRecency(value){
  const minutes=elapsedMinutes(value);
  if(minutes===null || minutes>90) return '';
  return minutes<=30 ? 'open-new' : 'open-recent';
}

function compactOpenerTimeET(value){
  if(!value) return '—';
  const opened=new Date(value);
  if(Number.isNaN(opened.getTime())) return '—';
  const dateKey=d=>new Intl.DateTimeFormat('en-CA',{
    timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'
  }).format(d);
  if(dateKey(opened)===dateKey(new Date())) return fmtStatusTimeET(value);
  return new Intl.DateTimeFormat('en-US',{
    timeZone:'America/New_York',month:'numeric',day:'numeric',
    hour:'numeric',minute:'2-digit',hour12:true
  }).format(opened);
}

function movementRecency(move){
  const minutes=elapsedMinutes(move?.detected_at);
  if(minutes===null || minutes>90) return '';
  const ids=MATRIX?.fast_market_refresh?.recent_completed_refresh_ids || [];
  const generation=ids.indexOf(String(move?.detected_refresh_id || ''));
  if(minutes<=15 || generation===0) return 'move-very-recent';
  if(minutes<=45 || generation===1 || generation===2) return 'move-recent';
  return 'move-older-recent';
}

function moveGlyph(direction){
  return direction==='UP'?'▲':direction==='DOWN'?'▼':'↔';
}

function movementTitle(game,move){
  if(!move) return '';
  const side=move.side==='away'?game.away_team:move.side==='home'?game.home_team:'';
  const transition=move.market==='spread'
    ? `${side ? `${side} ` : ''}${fmtLine(move.old_line)} → ${fmtLine(move.new_line)}`
    : `${Number(move.old_line)} → ${Number(move.new_line)}`;
  const magnitude=move.market==='spread'
    ? `Line moved ${move.direction}: ${move.magnitude_old} → ${move.magnitude_new}`
    : `Line moved ${move.direction}`;
  const previous=Number(move.previous_qualifying_moves)>0
    ? `\nPrevious qualifying moves: ${move.previous_qualifying_moves}`:'';
  return `${game.away_team} @ ${game.home_team}\n${move.book} ${move.market}\n${transition}\n${magnitude}\nDetected ${fmtDateTimeET(move.detected_at)} · ${ageLabel(move.detected_at)}\nDetected refresh: ${move.detected_refresh_id || 'unavailable'}\nProvider quote time: ${move.quote_timestamp ? fmtDateTimeET(move.quote_timestamp) : 'unavailable'}${previous}`;
}

const BEST_TOOLTIP_BOOKS = [
  ['DraftKings','DK'],
  ['FanDuel','FD'],
  ['BetMGM','MGM'],
  ['Caesars','CZR'],
  ['Pinnacle','PINN']
];

function recentBestMovePanel(game,market){
  const event=recentBestEvent(game,market);
  if(!event) return '';

  const p=event.payload || {};
  const oldBest=p.old_best || {};
  const newBest=p.new_best || {};

  const oldBook=p.old_book || oldBest.book || null;
  const newBook=p.new_book || newBest.book || event.book || null;

  const oldLine=Number(event.old_line);
  const newLine=Number(event.new_line);
  const oldPrice=Number(event.old_price);
  const newPrice=Number(event.new_price);

  const haveOldLine=Number.isFinite(oldLine);
  const haveNewLine=Number.isFinite(newLine);
  const haveOldPrice=Number.isFinite(oldPrice);
  const haveNewPrice=Number.isFinite(newPrice);

  if(!haveOldLine && !haveNewLine && !haveOldPrice && !haveNewPrice) return '';

  const lineText=(line)=>{
    if(!Number.isFinite(line)) return '—';
    return market==='spread' ? fmtLine(line) : Number(line).toFixed(1);
  };

  const priceText=(price)=>{
    if(!Number.isFinite(price)) return '';
    return ` ${fmtPrice(price) || ''}`;
  };

  const oldQuote=`${lineText(oldLine)}${priceText(oldPrice)}`.trim();
  const newQuote=`${lineText(newLine)}${priceText(newPrice)}`.trim();

  const oldLabel=oldBook ? (BOOK_ABBR[oldBook] || oldBook) : '';
  const newLabel=newBook ? (BOOK_ABBR[newBook] || newBook) : '';

  const bookLine=
    oldLabel && newLabel && oldLabel!==newLabel
      ? `${oldLabel} → ${newLabel}`
      : (newLabel || oldLabel || '');

  const timestamp=
    event.observed_at ||
    event.detected_at ||
    event.created_at ||
    '';

  return `<span class="best-latest-move">
    <span class="best-latest-move-label">LATEST MOVE</span>
    ${bookLine ? `<span class="best-latest-move-book">${esc(bookLine)}</span>` : ''}
    <span class="best-latest-move-value">${esc(oldQuote)} → ${esc(newQuote)}</span>
    ${timestamp ? `<span class="best-latest-move-time">${esc(fmtDateTimeET(timestamp))}</span>` : ''}
  </span>`;
}

function bestBookTooltip(game,market,side,bestQuote){
  if(!bestQuote) return '—';

  const rows=BEST_TOOLTIP_BOOKS.map(([book,label])=>{
    const bundle=quoteBundle(game,book);
    const q=bundle?.[market]?.[side];

    let shown='—';

    if(q){
      if(market==='spread'){
        shown=`${fmtLine(q.line)} ${fmtPrice(q.price) || '—'}`;
      }else{
        const prefix=side==='under'?'U':'O';
        const line=Number(q.line);
        shown=`${prefix}${Number.isFinite(line)?line:'—'} ${fmtPrice(q.price) || '—'}`;
      }
    }

    const isBest=Boolean(
      q &&
      String(q.book || '')===String(bestQuote.book || '') &&
      Number(q.line)===Number(bestQuote.line) &&
      Number(q.price)===Number(bestQuote.price)
    );

    return `<span class="model-component ${q?'available':'unavailable'}">
      <span>${esc(label)}</span>
      <span class="${isBest?'best-tooltip-value':''}">${esc(shown)}</span>
    </span>`;
  }).join('');

  const latestMove=recentBestMovePanel(game,market);

  return `<span class="model-tooltip" data-no-game-select tabindex="0"
    onmouseenter="positionModelTooltip(this)"
    onmouseleave="closeModelTooltip(this)"
    onfocus="positionModelTooltip(this)"
    onblur="closeModelTooltip(this)"
    onpointerdown="handleModelTooltipPointer(event,this)">
      ${compactQuote(bestQuote,market,game,true)}
      <span class="model-tooltip-panel" role="tooltip">${rows}${latestMove}</span>
    </span>`;
}

function compactQuote(q, market, game, highlightFirst=false){
  if(!q) return '—';

  const book = q.book || '';
  const logo = BOOK_LOGOS[book] || 'default';
  const line = market === 'spread'
    ? fmtLine(q.line)
    : `${q.side === 'under' ? 'U' : 'O'}${Number.isFinite(Number(q.line)) ? Number(q.line) : '—'}`;
  const price = fmtPrice(q.price) || '—';
  const move=q.last_material_move;
  const moveClass=movementRecency(move);
  const first=highlightFirst?game?.market?.first_available?.[market]:null;
  const firstClass=firstMarketRecency(first);

  return `
    <span class="market-best ${moveClass?'has-move':''} ${firstClass}" data-first-market-available-at="${esc(first?.first_market_available_at||'')}" data-first-market-baseline="${first?.baseline===true?'true':'false'}" title="${esc(book)}">
      <img class="market-book-logo" src="logos/books/${esc(logo)}.png" alt="${esc(book)}">
      <span class="market-line">${line}</span>
      <span class="market-juice">${price}</span>
      ${move ? `<span class="move-marker ${moveClass}" data-move-detected-at="${esc(move.detected_at || '')}" data-move-refresh-id="${esc(move.detected_refresh_id || '')}" title="${esc(movementTitle(game,move))}">${moveGlyph(move.direction)}</span>` : ''}
    </span>
  `;
}

function firstMarketRecency(first){
  if(!first || first.baseline===true) return '';
  const minutes=elapsedMinutes(first.first_market_available_at);
  return minutes!==null && minutes<=60?'market-first-new':'';
}

function compactOpen(game,market){
  const opener=game.market?.openers?.[market];
  if(!opener) return '<span class="open-missing">NOT TRACKED</span>';
  const logo=BOOK_LOGOS[opener.book] || 'default';
  const line=market==='spread'
    ? fmtLine(opener.line)
    : `${Number.isFinite(Number(opener.line)) ? Number(opener.line) : '—'}`;
  const price=fmtPrice(opener.price) || '—';
  const recency=openerRecency(opener.observed_at);
  const label=recency==='open-new'?'NEW':recency==='open-recent'?'RECENT':'';
  const tooltip=`Opened ${fmtDateTimeET(opener.observed_at)} · ${opener.book || opener.source || 'Unknown source'} · ${line} ${price}`;
  return `<span class="open-cell" data-opened-at="${esc(opener.observed_at || '')}" title="${esc(tooltip)}"><span class="open-quote"><img class="market-book-logo" src="logos/books/${esc(logo)}.png" alt="${esc(opener.book || '')}"><span class="open-line">${line}</span><span class="open-price">${price}</span><span class="open-meta"><span class="open-time">${esc(compactOpenerTimeET(opener.observed_at))}</span><span class="recency-marker ${recency}">${label}</span></span></span></span>`;
}

function updateMatrixRecencyMarkers(){
  document.querySelectorAll('[data-opened-at]').forEach(cell=>{
    const marker=cell.querySelector('.recency-marker');
    if(!marker)return;
    marker.classList.remove('open-new','open-recent');
    const state=openerRecency(cell.dataset.openedAt);
    if(state)marker.classList.add(state);
    marker.textContent=state==='open-new'?'NEW':state==='open-recent'?'RECENT':'';
  });
  document.querySelectorAll('[data-move-detected-at]').forEach(marker=>{
    const move={detected_at:marker.dataset.moveDetectedAt,detected_refresh_id:marker.dataset.moveRefreshId};
    marker.classList.remove('move-very-recent','move-recent','move-older-recent');
    const state=movementRecency(move);
    if(state)marker.classList.add(state);
    marker.closest('.market-best')?.classList.toggle('has-move',Boolean(state));
    marker.title=marker.title.replace(
      /Detected [^\n]*/,
      `Detected ${fmtDateTimeET(move.detected_at)} · ${ageLabel(move.detected_at)}`
    );
  });
  document.querySelectorAll('[data-first-market-available-at]').forEach(quote=>{
    const first={
      first_market_available_at:quote.dataset.firstMarketAvailableAt,
      baseline:quote.dataset.firstMarketBaseline==='true'
    };
    quote.classList.toggle('market-first-new',firstMarketRecency(first)==='market-first-new');
  });
}

function recentChangeTimestamp(event){
  return (
    event?.detected_at ||
    event?.created_at ||
    event?.observed_at ||
    event?.timestamp ||
    null
  );
}

function recentChangeWithinMinutes(event,minutes=30){
  const raw=recentChangeTimestamp(event);
  const ts=Date.parse(raw || '');
  if(!Number.isFinite(ts)) return false;

  const ageMs=Date.now()-ts;
  return ageMs>=0 && ageMs<=minutes*60*1000;
}

function refreshRecentChangeHighlights(){
  let expired=false;
  document.querySelectorAll('.cell-hot-market').forEach(cell=>{
    const container=cell.closest('[data-game-id]');
    const game=(MATRIX?.games || []).find(row=>
      String(row.game_id || '')===String(container?.dataset.gameId || '')
    );
    const market=cell.classList.contains('spread-group') ? 'spread' : 'total';
    if(game && recentBestEvent(game,market)) return;
    cell.classList.remove('cell-hot-market');
    cell.querySelectorAll('.cell-change-badge.market').forEach(badge=>badge.remove());
    expired=true;
  });
  return expired;
}

function mobileRecentChangeCount(game){
  return (ACTIVITY?.recent_change_events || []).filter(event=>
    String(event.game_id || '')===String(game?.game_id || '') &&
    recentChangeWithinMinutes(event,30)
  ).length;
}

function mobileRecentChangeBadge(game){
  const count=mobileRecentChangeCount(game);
  if(!count) return '';
  return `<span class="mobile-change-count">${count} CHANGE${count===1?'':'S'}</span>`;
}

function mobileMetric(label,content,extraClass=''){
  return `<div class="mobile-metric ${extraClass}"><span class="mobile-metric-label">${label}</span>${content}</div>`;
}

function mobileCurrentSpread(game,side){
  const quote=game?.market?.best_sportsbook?.spread?.[side];
  if(!quote) return '<span class="mobile-command-market-line">—</span>';
  return `<span class="mobile-command-market-line">${mobileBookLogo(quote.book)}<span>${fmtLine(quote.line)} ${fmtPrice(quote.price) || ''}</span></span>`;
}

function mobileBookLogo(book){
  const name=String(book || 'Sportsbook');
  const logo=BOOK_LOGOS[book] || 'default';
  const fallback=BOOK_ABBR[book] || name;
  return `<span title="${esc(name)}" aria-label="${esc(name)}"><img class="mobile-command-book-logo" src="logos/books/${esc(logo)}.png" alt="${esc(name)}" onerror="this.style.display='none';this.nextElementSibling.style.display='inline'"><span class="activity-book-fallback">${esc(fallback)}</span></span>`;
}

function mobileCurrentTotal(game,preferredSide){
  const side=preferredSide==='under'?'under':'over';
  const quote=game?.market?.best_sportsbook?.total?.[side] ||
    game?.market?.best_sportsbook?.total?.over ||
    game?.market?.best_sportsbook?.total?.under;
  if(!quote) return '<span class="mobile-command-total">TOTAL —</span>';
  return `<span class="mobile-command-total">TOTAL <strong>${Number(quote.line).toFixed(1)}</strong> · ${mobileBookLogo(quote.book)} ${fmtPrice(quote.price) || ''}</span>`;
}

function mobileMatchupWithMarket(game,live,totalSide){
  const away=`<div class="mobile-command-team-line">${matchupTeam(game.away_team,game.team_composite_rank?.away,live.awayScore,game.bowl_availability?.away)}${mobileCurrentSpread(game,'away')}</div>`;
  const home=`<div class="mobile-command-team-line">${matchupTeam(game.home_team,game.team_composite_rank?.home,live.homeScore,game.bowl_availability?.home)}${mobileCurrentSpread(game,'home')}</div>`;
  return `${away}${home}${mobileCurrentTotal(game,totalSide)}`;
}

function mobileBestEdge(spreadEdge,totalEdge){
  const spread=numericSortValue(spreadEdge);
  const total=numericSortValue(totalEdge);
  if(spread===null && total===null) return '<span class="mobile-command-best-value">—</span>';
  const useSpread=total===null || (spread!==null && spread>=total);
  const value=useSpread?spread:total;
  return `<span class="mobile-command-best-value">${edgeDisplay(value)}</span><span class="mobile-command-best-market">${useSpread?'SPREAD':'TOTAL'}</span>`;
}

function mobileEdgeDisplay(game,market,side,edge){
  const value=numericSortValue(edge);
  const team=side==='away'?game.away_team:game.home_team;
  let recommendation='';
  if(value!==null && value>0 && market==='spread' && side){
    const slug=teamLogoSlug(team);
    recommendation=`<span class="team-logo-holder" title="Bet ${esc(team)}"><img src="logos/${esc(slug)}.png" alt="${esc(team)}" onerror="this.parentElement.style.display='none'"></span>`;
  }else if(value!==null && value>0 && market==='total' && side){
    recommendation=`<span class="mobile-edge-direction">${side==='under'?'UNDER':'OVER'}</span>`;
  }
  const modelValue=displayedModelValue(game,market);
  const reference=mobileModelReference(game,market,modelValue);
  const shown=`<span class="mobile-edge-stack"><span class="mobile-edge-display"><strong class="mobile-edge-value ${mobileEdgeMagnitudeClass(edge)}">${edgeDisplay(edge)}</strong>${recommendation}</span><span class="mobile-edge-reference">${reference}</span></span>`;
  return modelTooltip(game,market,shown);
}

function mobileModelReference(game,market,value){
  const n=Number(value);
  if(!Number.isFinite(n)) return market==='spread'?'Model: —':'Model Total: —';
  if(market==='total') return `Model Total: ${n.toFixed(1)}`;
  if(Math.abs(n)<.05) return 'Model: PK';
  const team=n<0?game.home_team:game.away_team;
  return `Model: ${esc(team)} -${Math.abs(n).toFixed(1)}`;
}

function mobileEdgeMagnitudeClass(edge){
  const n=numericSortValue(edge);
  if(n===null) return 'mobile-edge-unavailable';
  if(n>3) return 'mobile-edge-green';
  if(n>=2) return 'mobile-edge-yellow';
  return 'mobile-edge-red';
}

function syncMobileHeaderOffset(){
  const controls=document.getElementById('mobileStickyBar');
  if(!controls) return;
  document.documentElement.style.setProperty('--mobile-controls-height',`${controls.getBoundingClientRect().height}px`);
}

function renderMobileMatrixHeader(){
  const header=document.getElementById('mobileMatrixHeader');
  if(!header) return;
  header.querySelectorAll('[data-mobile-sort]').forEach(button=>{
    const key=button.dataset.mobileSort;
    const label=key==='home_team'?'GAME':key==='spread_edge'?'SPREAD EDGE':'TOTAL EDGE';
    button.classList.toggle('active',SORT_KEY===key);
    button.innerHTML=`${label} ${sortArrow(key) || '↕'}`;
    button.onclick=()=>setSort(key);
  });
}

function renderMobileMatrix(rows){
  const mobile=document.getElementById('mobileMatrix');
  if(!mobile) return;
  const rail=document.querySelector('.right-rail');
  const grid=document.querySelector('.command-grid');
  if(rail && grid && rail.parentElement!==grid) grid.appendChild(rail);
  syncMobileHeaderOffset();
  renderMobileMatrixHeader();
  mobile.innerHTML=`<div class="mobile-command-table">
    <div class="mobile-command-body">
    ${rows.map(game=>{
    const displayedSpreadEdge=displayedEdge(game,'spread');
    const displayedTotalEdge=displayedEdge(game,'total');
    const sprSide=displayedSpreadEdge?.best_side;
    const totSide=displayedTotalEdge?.best_side;
    const sprEdge=sprSide?displayedSpreadEdge?.best_edge:null;
    const totEdge=totSide?displayedTotalEdge?.best_edge:null;
    const sprBest=sprSide?game.market?.best_sportsbook?.spread?.[sprSide]:null;
    const totBest=totSide?game.market?.best_sportsbook?.total?.[totSide]:null;
    const sprShadow=game.models?.shadow_spread;
    const totShadow=game.models?.shadow_total;
    const live=liveGameDisplay(game);
    return `<div class="mobile-command-row game-start ${String(game.game_id)===String(SELECTED_GAME_ID)?'game-selected':''}" data-game-id="${esc(game.game_id)}">
      <button type="button" class="mobile-command-game" data-game-select aria-label="Open ${esc(game.away_team)} at ${esc(game.home_team)} matchup activity">
        <div class="mobile-command-game-top">${live.active
          ? `<span class="game-live-state">${esc(live.label)}</span>`
          : `<span>${esc(game.bowl_name || fmtKickoffDateET(gameCalendarDate(game)))} · ${esc(fmtKickoffDateET(gameCalendarDate(game)))}${game.kickoff_time?` · ${esc(fmtKickoffTimeET(game.kickoff_time))}`:''}${game.assignment_status==='PROJECTED'?' · PROJECTED':''}</span>`
        }${game.neutral_site?'<span class="neutral-marker">N</span>':''}${mobileRecentChangeBadge(game)}<span class="badge ${esc(game.state)}">${esc(game.state)}</span><a class="matchup-card-link" data-no-game-select target="_blank" rel="noopener" href="matchup-analysis.html?game_id=${encodeURIComponent(game.game_id)}">MATCHUP</a></div>
        <div class="mobile-command-matchup">${mobileMatchupWithMarket(game,live,totSide)}</div>
      </button>
      <div class="mobile-command-edge spread-group ${recentEdgeCellClass(game,'spread')}">${recentEdgeBadge(game,'spread')}<span class="edge ${edgeClass(sprEdge)}">${mobileEdgeDisplay(game,'spread',sprSide,sprEdge)}</span></div>
      <div class="mobile-command-edge total-group ${recentEdgeCellClass(game,'total')}">${recentEdgeBadge(game,'total')}<span class="edge ${edgeClass(totEdge)}">${mobileEdgeDisplay(game,'total',totSide,totEdge)}</span></div>
      ${String(game.game_id)===String(SELECTED_GAME_ID)?'<div class="mobile-command-detail mobile-activity-slot"></div>':''}
    </div>`;
  }).join('')}
    </div>
  </div>`;
  mobile.querySelectorAll('.mobile-command-row[data-game-id]').forEach(card=>card.querySelector('[data-game-select]')?.addEventListener('click',()=>{
    const game=rows.find(item=>String(item.game_id)===String(card.dataset.gameId));
    if(game) selectActivityGame(game);
  }));
  placeActivityRail();
}

function isMobileView(){
  return window.matchMedia('(max-width:900px)').matches;
}

function placeActivityRail(){
  const rail=document.querySelector('.right-rail');
  const grid=document.querySelector('.command-grid');
  if(!rail || !grid) return;
  if(isMobileView() && SELECTED_GAME_ID){
    const selected=[...document.querySelectorAll('.mobile-command-row[data-game-id]')]
      .find(card=>String(card.dataset.gameId)===String(SELECTED_GAME_ID));
    const slot=selected?.querySelector('.mobile-activity-slot');
    if(slot && rail.parentElement!==slot) slot.appendChild(rail);
    return;
  }
  if(rail.parentElement!==grid) grid.appendChild(rail);
}

function renderMatrix(){
  renderHead();

  const rows = currentRows();
  const body = document.getElementById('matrixBody');

  body.innerHTML = rows.map(game=>{

    const displayedSpreadEdge =
      displayedEdge(game,'spread');

    const displayedTotalEdge =
      displayedEdge(game,'total');

    const sprSide =
      displayedSpreadEdge?.best_side;

    const totSide =
      displayedTotalEdge?.best_side;

    const sprEdge =
      sprSide
        ? displayedSpreadEdge?.best_edge
        : null;

    const totEdge =
      totSide
        ? displayedTotalEdge?.best_edge
        : null;

    const sprBest =
      sprSide
        ? game.market?.best_sportsbook?.spread?.[sprSide]
        : null;

    const totBest =
      totSide
        ? game.market?.best_sportsbook?.total?.[totSide]
        : null;

    const sprModel =
      game.models?.standard_spread?.value_home_line;

    const sprShadow =
      game.models?.shadow_spread;

    const totModel =
      game.models?.standard_total?.value_total;

    const totShadow =
      game.models?.shadow_total;

    const live=liveGameDisplay(game);

    return `
      <tr class="game-start ${String(game.game_id)===String(SELECTED_GAME_ID)?'game-selected':''}" data-game-id="${esc(game.game_id)}">

        <td class="matchup-col">
          <div class="matchup-kickoff">
            ${game.bowl_name?`<span class="game-live-state">${esc(game.bowl_name)}${game.assignment_status==='PROJECTED'?' · PROJECTED':''}</span>`:''}
            ${live.active
              ? `<span class="game-live-state">${esc(live.label)}</span>`
              : `<span class="game-date">${esc(fmtKickoffDateET(gameCalendarDate(game)))}</span>
                 ${game.kickoff_time?`<span class="game-time">${esc(fmtKickoffTimeET(game.kickoff_time))}</span>`:''}`
            }
            ${game.neutral_site ? '<span class="neutral-marker" title="Neutral site">N</span>' : ''}
          </div>
          ${matchupTeam(game.away_team,game.team_composite_rank?.away,live.awayScore,game.bowl_availability?.away,game.transfer_portal?.away)}
          ${matchupTeam(game.home_team,game.team_composite_rank?.home,live.homeScore,game.bowl_availability?.home,game.transfer_portal?.home)}
        </td>

        <td class="model-col spread-group">
          ${modelTooltip(game, 'spread')}
        </td>

        <td class="shadow-col spread-group">
          ${shadowDisplay(game, sprShadow, 'spread')}
        </td>

        <td class="best-col spread-group ${recentBestCellClass(game,'spread')}">
          ${recentBestBadge(game,'spread')}
          ${bestBookTooltip(game,'spread',sprSide,sprBest)}
        </td>

        <td class="edge-col spread-group edge-focus ${recentEdgeCellClass(game,'spread')}">
          ${recentEdgeBadge(game,'spread')}
          <span class="edge ${edgeClass(sprEdge)}">
            ${spreadDecision(game, sprSide, sprEdge)}
          </span>
        </td>

        <td class="model-col total-group">
          ${modelTooltip(game, 'total')}
        </td>

        <td class="shadow-col total-group">
          ${shadowDisplay(game, totShadow, 'total')}
        </td>

        <td class="best-col total-group ${recentBestCellClass(game,'total')}">
          ${recentBestBadge(game,'total')}
          ${bestBookTooltip(game,'total',totSide,totBest)}
        </td>

        <td class="edge-col total-group edge-focus ${recentEdgeCellClass(game,'total')}">
          ${recentEdgeBadge(game,'total')}
          <span class="edge ${edgeClass(totEdge)}">
            ${totalDecision(totSide, totEdge)}
          </span>
        </td>

        <td class="l2-trend-col context-group">
          ${l2TrendCell(game)}
        </td>

        <td class="model-fit-col context-group">
          ${modelFitCell(game)}
        </td>

        <td class="state-col context-group">
          <span class="badge ${esc(game.state)}">
            ${esc(game.state)}
          </span>
          <a class="matchup-card-link" data-no-game-select target="_blank" rel="noopener" href="matchup-analysis.html?game_id=${encodeURIComponent(game.game_id)}">MATCHUP</a>
        </td>

      </tr>
    `;
  }).join('');

  body.querySelectorAll('tr[data-game-id]').forEach(row=>row.addEventListener('click',event=>{
    if(event.target.closest('button,a,input,select,summary,[role="button"],[data-no-game-select]')) return;
    const game=rows.find(item=>String(item.game_id)===String(row.dataset.gameId));
    if(game) selectActivityGame(game);
  }));

  renderMobileMatrix(rows);

  renderSummary();
}

function recentChangeEvent(game,market,eventTypes){
  return (ACTIVITY?.recent_change_events || []).find(event=>
    String(event.game_id || '')===String(game?.game_id || '') &&
    (!market || event.market===market) &&
    eventTypes.includes(event.event_type) &&
    recentChangeWithinMinutes(event,30)
  ) || null;
}

function recentBestEvent(game,market){
  return recentChangeEvent(game,market,[
    market==='spread' ? 'BEST_SPREAD_CHANGED' : 'BEST_TOTAL_CHANGED'
  ]);
}

function recentEdgeEvent(game,market){
  return recentChangeEvent(game,market,[
    'EDGE_BECAME_ACTIONABLE',
    'EDGE_ACTIONABLE_CHANGED',
    'EDGE_LOST_ACTIONABLE'
  ]);
}

function recentBestCellClass(game,market){
  return recentBestEvent(game,market) ? 'cell-hot-market' : '';
}

function recentEdgeCellClass(game,market){
  const event=recentEdgeEvent(game,market);
  if(!event) return '';
  if(event.event_type==='EDGE_BECAME_ACTIONABLE') return 'cell-hot-edge-new';
  if(event.event_type==='EDGE_LOST_ACTIONABLE') return 'cell-hot-edge-lost';
  return 'cell-hot-edge';
}

function bestChangeState(event){
  if(!event) return null;

  const p=event.payload || {};
  const oldBest=p.old_best || {};
  const newBest=p.new_best || {};

  const oldSide=oldBest.best_side ?? null;
  const newSide=newBest.best_side ?? event.side ?? null;
  const oldBook=p.old_book || oldBest.book || null;
  const newBook=p.new_book || newBest.book || event.book || null;

  const oldLine=Number(event.old_line);
  const newLine=Number(event.new_line);
  const oldPrice=Number(event.old_price);
  const newPrice=Number(event.new_price);

  const haveLines=Number.isFinite(oldLine) && Number.isFinite(newLine);
  const havePrices=Number.isFinite(oldPrice) && Number.isFinite(newPrice);

  if(oldSide && newSide && String(oldSide)!==String(newSide)){
    return {kind:'SIDE',label:'SIDE CHANGE',arrow:''};
  }

  if(haveLines && oldLine!==newLine){
    if(event.market==='total'){
      return {
        kind:'LINE',
        label:'CHANGED',
        arrow:newLine>oldLine?'↑':'↓'
      };
    }

    // Spread lines are already stored from the selected betting side's
    // perspective. Numerically larger is a better number for that side:
    // +28.5 -> +29.5 and -7.5 -> -7 are both improvements.
    return {
      kind:'LINE',
      label:'CHANGED',
      arrow:newLine>oldLine?'▲':'▼'
    };
  }

  if(havePrices && oldPrice!==newPrice){
    return {kind:'PRICE',label:'BEST PRICE',arrow:''};
  }

  if(oldBook!==newBook){
    return {kind:'BOOK',label:'BEST BOOK',arrow:''};
  }

  return {kind:'OTHER',label:'BEST CHANGE',arrow:''};
}

function bestChangeTooltip(game,market){
  const event=recentBestEvent(game,market);
  if(!event) return '';

  const p=event.payload || {};
  const oldBest=p.old_best || {};
  const newBest=p.new_best || {};

  const oldBook=p.old_book || oldBest.book || null;
  const newBook=p.new_book || newBest.book || event.book || null;

  const oldLine=Number(event.old_line);
  const newLine=Number(event.new_line);
  const oldPrice=Number(event.old_price);
  const newPrice=Number(event.new_price);

  const lineText=(line)=>{
    if(!Number.isFinite(line)) return '—';
    return market==='spread'
      ? fmtLine(line)
      : Number(line).toFixed(1);
  };

  const priceText=(price)=>{
    if(!Number.isFinite(price)) return '';
    return ` (${price>0?'+':''}${price})`;
  };

  const oldQuote=`${lineText(oldLine)}${priceText(oldPrice)}`;
  const newQuote=`${lineText(newLine)}${priceText(newPrice)}`;

  const bookText=
    oldBook && newBook && oldBook!==newBook
      ? `${oldBook} → ${newBook}`
      : (newBook || oldBook || 'Sportsbook unavailable');

  const label=market==='spread'
    ? 'LATEST SPREAD MOVE'
    : 'LATEST TOTAL MOVE';

  const timestamp=
    event.observed_at || event.detected_at || event.created_at;

  return [
    label,
    bookText,
    `${oldQuote} → ${newQuote}`,
    timestamp ? fmtDateTimeET(timestamp) : ''
  ].filter(Boolean).join(' · ');
}

function bestSideText(event,side){
  const value=String(side || '').trim();
  if(!value) return '';

  if(event?.market==='spread'){
    if(value==='away') return event.away_team || 'Away';
    if(value==='home') return event.home_team || 'Home';
    return value;
  }

  if(value.toLowerCase()==='over') return 'OVER';
  if(value.toLowerCase()==='under') return 'UNDER';
  return value.toUpperCase();
}

function recentBestBadge(game,market){
  const event=recentBestEvent(game,market);
  if(!event) return '';

  const state=bestChangeState(event);
  const arrow=state?.arrow ? `${state.arrow} ` : '';
  const label=state?.label || 'BEST CHANGE';

  return `<span class="cell-change-badge market">${arrow}${label}</span>`;
}

function recentEdgeBadge(game,market){
  return '';
}

function activityCategory(event){
  if(event?.prior_context) return 'POSTGAME';
  if(String(event?.event_type || '').startsWith('EDGE_')) return 'EDGE';
  if(['BEST_SPREAD_CHANGED','BEST_TOTAL_CHANGED'].includes(event?.event_type)) return 'MARKET';
  if(['MARKET_OPENED','PINNACLE_OPENED'].includes(event?.event_type)) return 'OPEN';
  if(String(event?.event_type || '').startsWith('MARKET_') || String(event?.event_type || '').startsWith('PINNACLE_')) return 'MARKET';
  if(['FINAL_POSTED','POSTGAME_REFRESHED'].includes(event?.event_type)) return 'POSTGAME';
  if(String(event?.event_type || '').startsWith('PROVIDER_')) return 'DATA';
  return 'MODEL';
}

function activityTime(value){
  if(!value) return '—';
  const d = new Date(value);
  if(Number.isNaN(d.getTime())) return esc(value);
  return new Intl.DateTimeFormat('en-US',{
    timeZone:'America/New_York',
    month:'numeric',day:'numeric',hour:'numeric',minute:'2-digit'
  }).format(d);
}

function activityMatchup(event){
  return event.away_team && event.home_team
    ? `${event.away_team} @ ${event.home_team}`
    : '';
}

function activityBooks(event){
  const books = event?.payload?.books || (event.book ? [event.book] : []);
  return [...new Set(books.filter(Boolean))];
}

function activityBookLogos(event){
  return activityBooks(event).map(book=>{
    const logo=BOOK_LOGOS[book];
    const fallback=BOOK_ABBR[book] || book;
    if(!logo) return `<span class="activity-book-fallback" style="display:inline" title="${esc(book)}">${esc(fallback)}</span>`;
    return `<span title="${esc(book)}"><img class="activity-book-logo" src="logos/books/${esc(logo)}.png" alt="${esc(book)}" onerror="this.style.display='none';this.nextElementSibling.style.display='inline'"><span class="activity-book-fallback">${esc(fallback)}</span></span>`;
  }).join('');
}

function activityTitle(event){
  const p = event.payload || {};
  const book = p.sportsbook ? `${BOOK_ABBR[p.sportsbook] || p.sportsbook} ` : '';

  if(['BEST_SPREAD_CHANGED','BEST_TOTAL_CHANGED'].includes(event.event_type)){
    const state=bestChangeState(event);
    const domain=event.market==='total'?'total':'spread';

    if(state?.kind==='LINE') return `Best ${domain} line moved`;
    if(state?.kind==='SIDE') return `Best ${domain} side changed`;
    if(state?.kind==='PRICE') return `Best ${domain} price changed`;
    if(state?.kind==='BOOK') return `Best ${domain} book changed`;
    return `Best ${domain} changed`;
  }

  const labels = {
    MARKET_OPENED:`${String(event.market || 'Market').toUpperCase()} market opened`, PINNACLE_OPENED:'Pinnacle open',
    MARKET_MOVE:'Market move', PINNACLE_MOVE:'Pinnacle move', MARKET_FOLLOW:'Market follow',
    BEST_SPREAD_CHANGED:'Best spread changed',
    BEST_TOTAL_CHANGED:'Best total changed',
    EDGE_BECAME_ACTIONABLE:'NEW GREEN EDGE',
    EDGE_ACTIONABLE_CHANGED:'Green edge changed',
    EDGE_LOST_ACTIONABLE:'Green edge lost',
    RATINGS_UPDATED:'Ratings update',
    MODEL_STATE_CHANGED:`${p.domain || 'Model'} state changed`,
    SHADOW_SPREAD_READY:'Shadow spread ready', SHADOW_TOTAL_READY:'Shadow total ready',
    FINAL_POSTED:'Final posted', POSTGAME_REFRESHED:'Postgame refreshed',
    PROVIDER_DEGRADED:`${event.book || 'Provider'} degraded`,
    PROVIDER_RECOVERED:`${event.book || 'Provider'} recovered`,
    PROVIDER_UNAVAILABLE:`${event.book || 'Provider'} unavailable`,
    PRIOR_GAME_STATUS:'Prior game status'
  };
  return labels[event.event_type] || String(event.event_type || 'Activity').replaceAll('_',' ');
}

function activityDetail(event){
  const p = event.payload || {};
  if(event.event_type==='PRIOR_GAME_STATUS') return String(event.prior_context?.status || 'WAITING').replaceAll('_',' ');
  if(['MARKET_MOVE','PINNACLE_MOVE','MARKET_FOLLOW'].includes(event.event_type)){
    const prefix=event.event_type==='PINNACLE_MOVE'?'Pinnacle ':event.event_type==='MARKET_FOLLOW'?'Market follow ':'';
    const team=event.market==='spread' && event.home_team ? `${event.home_team} ` : '';
    const oldValue=event.market==='total'?(event.old_line ?? '—'):fmtLine(event.old_line);
    const newValue=event.market==='total'?(event.new_line ?? '—'):fmtLine(event.new_line);
    return `${prefix}${team}${oldValue} → ${newValue}`;
  }
  if(['MARKET_OPENED','PINNACLE_OPENED'].includes(event.event_type)){
    if(event.market==='spread'){
      const n=Number(event.new_line);
      if(!Number.isFinite(n) || Math.abs(n)<.05) return 'SPREAD MARKET OPENED · PK';
      const favorite=n<0?event.home_team:event.away_team;
      return `SPREAD MARKET OPENED · ${favorite || 'Favorite'} -${Math.abs(n)}`;
    }
    return `TOTAL MARKET OPENED · ${event.new_line ?? '—'}`;
  }
  if(['BEST_SPREAD_CHANGED','BEST_TOTAL_CHANGED'].includes(event.event_type)){
    const oldBest=p.old_best || {};
    const newBest=p.new_best || {};

    const oldBook=p.old_book || oldBest.book || '—';
    const newBook=p.new_book || newBest.book || event.book || '—';

    const oldSide=oldBest.best_side || '';
    const newSide=newBest.best_side || event.side || '';
    const oldSideText=bestSideText(event,oldSide);
    const newSideText=bestSideText(event,newSide);

    const oldValue=event.market==='total'
      ? (event.old_line ?? '—')
      : fmtLine(event.old_line);

    const newValue=event.market==='total'
      ? (event.new_line ?? '—')
      : fmtLine(event.new_line);

    const oldPrice=Number(event.old_price);
    const newPrice=Number(event.new_price);
    const oldPriceText=Number.isFinite(oldPrice) ? ` (${fmtLine(oldPrice)})` : '';
    const newPriceText=Number.isFinite(newPrice) ? ` (${fmtLine(newPrice)})` : '';

    const state=bestChangeState(event);

    if(state?.kind==='SIDE'){
      return `${oldSideText || '—'} · ${oldBook} ${oldValue}${oldPriceText} → ` +
        `${newSideText || '—'} · ${newBook} ${newValue}${newPriceText}`;
    }

    const sideText=newSideText || oldSideText;
    const prefix=sideText ? `${sideText} · ` : '';

    return `${prefix}${oldBook} ${oldValue}${oldPriceText} → ` +
      `${newBook} ${newValue}${newPriceText}`;
  }

  if(['EDGE_BECAME_ACTIONABLE','EDGE_ACTIONABLE_CHANGED','EDGE_LOST_ACTIONABLE'].includes(event.event_type)){
    const oldEdge=Number(p.old_edge);
    const newEdge=Number(p.new_edge);

    const oldShown=Number.isFinite(oldEdge) ? oldEdge.toFixed(1) : '—';
    const newShown=Number.isFinite(newEdge) ? newEdge.toFixed(1) : '—';

    const side=p.new_side || event.side || '';
    const sideText=side ? ` · ${String(side).toUpperCase()}` : '';
    return `${String(event.market || '').toUpperCase()} EDGE ${oldShown} → ${newShown}${sideText}`;
  }

  if(event.event_type === 'RATINGS_UPDATED') return (p.sources || []).join(' · ');
  if(event.event_type === 'MODEL_STATE_CHANGED'){
    if(p.old_state !== p.new_state) return `${p.old_state || '—'} → ${p.new_state || '—'}`;
    if(p.old_spread_authority !== p.spread_authority) return `Spread ${p.old_spread_authority || '—'} → ${p.spread_authority || '—'}`;
    return `Total ${p.old_total_authority || '—'} → ${p.total_authority || '—'}`;
  }
  if(event.event_type === 'SHADOW_SPREAD_READY') return 'Spread Shadow available';
  if(event.event_type === 'SHADOW_TOTAL_READY') return 'Total Shadow available';
  if(event.event_type === 'FINAL_POSTED') return `Final: ${event.home_team || 'Home'} ${p.home_score ?? '—'}, ${event.away_team || 'Away'} ${p.away_score ?? '—'}`;
  if(String(event.event_type || '').startsWith('PROVIDER_')){
    const c=p.current || {};
    return `Week ${event.week ?? '—'} · ${c.games ?? 0}/${c.required ?? 0} games · S ${c.spread ?? 0} · T ${c.total ?? 0}`;
  }
  return p.reason || p.market || p.status || '';
}

function activityRefreshTimestamp(){
  const refreshes=ACTIVITY?.pipeline_refreshes || {};
  if(ACTIVITY_FILTER==='MARKET' || ACTIVITY_FILTER==='EDGE') return refreshes.market || HEALTH?.fast_market_refresh?.last_fast_pull_at;
    if(ACTIVITY_FILTER==='POSTGAME') return refreshes.postgame;
  return [refreshes.market,refreshes.model,refreshes.postgame]
    .filter(Boolean).sort((a,b)=>new Date(b)-new Date(a))[0] || ACTIVITY?.built_at;
}

function selectedGame(){
  return (MATRIX?.games || []).find(game=>String(game.game_id)===String(SELECTED_GAME_ID)) || null;
}

function fallbackGameActivity(game){
  const openers=(ACTIVITY?.opening_markets || {})[game.game_id] || {};
  return {
    schema_version:'war-room-game-activity-fallback-v1',
    built_at:ACTIVITY?.built_at,
    latest_refresh_id:ACTIVITY?.latest_refresh_id,
    game_id:game.game_id,season:game.season,week:game.week,
    away_team:game.away_team,home_team:game.home_team,
    openers,
    prior_games:((ACTIVITY?.game_contexts || {})[game.game_id] || {}).prior_games || {},
    events:[...openerEventsFromSummary(game,openers),
      ...(ACTIVITY?.events || []).filter(event=>
        String(event.game_id)===String(game.game_id) && !['MARKET_OPENED','PINNACLE_OPENED'].includes(event.event_type)
      )].sort((a,b)=>new Date(b.observed_at||0)-new Date(a.observed_at||0))
  };
}

function openerEventsFromSummary(game,openers){
  return Object.entries(openers || {}).filter(([,row])=>row).map(([key,row])=>({
    event_id:`static-opener-${game.game_id}-${key}`,
    event_type:key.startsWith('pinnacle_')?'PINNACLE_OPENED':'MARKET_OPENED',
    entity_type:'market_opener',source_system:'canonical_market_history',
    observed_at:row.observed_at,event_timestamp:row.observed_at,
    game_id:game.game_id,season:game.season,week:game.week,
    away_team:game.away_team,home_team:game.home_team,
    book:row.book,market:row.market,new_line:row.line,new_price:row.price,
    payload:{opening_book:row.book,opener_key:key,provenance:row.provenance,authority:row.authority},
    metadata:{opening_book:row.book,opener_key:key,provenance:row.provenance,authority:row.authority}
  }));
}

async function fetchGameActivity(game){
  const cacheKey=`${ACTIVITY_VERSION || ACTIVITY?.built_at || 'static'}|${game.game_id}`;
  if(GAME_ACTIVITY_CACHE.has(cacheKey)) return GAME_ACTIVITY_CACHE.get(cacheKey);
  let payload;
  try{
    const separator=LIVE_ACTIVITY_URL.includes('?')?'&':'?';
    const response=await fetch(`${LIVE_ACTIVITY_URL}${separator}game_id=${encodeURIComponent(game.game_id)}&v=${Date.now()}`,{cache:'no-store'});
    if(!response.ok) throw new Error(`Game Activity HTTP ${response.status}`);
    payload=await response.json();
  }catch(_error){
    payload=fallbackGameActivity(game);
  }
  GAME_ACTIVITY_CACHE.set(cacheKey,payload);
  return payload;
}

function applySelectedRow(){
  document.querySelectorAll('tr[data-game-id],.mobile-command-row[data-game-id]').forEach(row=>{
    row.classList.toggle('game-selected',String(row.dataset.gameId)===String(SELECTED_GAME_ID));
  });
}

async function selectActivityGame(game,{toggle=true}={}){
  if(!game?.game_id) return;
  if(toggle && String(SELECTED_GAME_ID)===String(game.game_id)){
    clearActivityGame();
    return;
  }
  SELECTED_GAME_ID=String(game.game_id);
  SELECTED_GAME_ACTIVITY=null;
  if(String(game.week)==='99' && !['AVAILABILITY','PORTAL'].includes(ACTIVITY_FILTER)){
    ACTIVITY_FILTER='AVAILABILITY';
    document.querySelectorAll('.activity-filter').forEach(button=>
      button.classList.toggle('active',button.dataset.filter===ACTIVITY_FILTER)
    );
  }
  renderMobileMatrix(currentRows());
  applySelectedRow();
  renderActivity();
  const requested=SELECTED_GAME_ID;
  const payload=await fetchGameActivity(game);
  if(requested!==SELECTED_GAME_ID) return;
  SELECTED_GAME_ACTIVITY=payload;
  renderActivity();
}

function clearActivityGame(){
  SELECTED_GAME_ID=null;
  SELECTED_GAME_ACTIVITY=null;
  renderMobileMatrix(currentRows());
  applySelectedRow();
  renderActivity();
}

function reconcileSelectedGame(){
  if(!SELECTED_GAME_ID) return;
  if(!currentRows().some(game=>String(game.game_id)===String(SELECTED_GAME_ID))){
    SELECTED_GAME_ID=null;
    SELECTED_GAME_ACTIVITY=null;
  }
}

function priorContextEvents(){
  if(!SELECTED_GAME_ID) return [];
  const gameData=SELECTED_GAME_ACTIVITY || fallbackGameActivity(selectedGame() || {});
  const seen=new Set();
  const output=[];
  for(const role of ['away','home']){
    const prior=gameData?.prior_games?.[role];
    const selectedTeam=prior?.selected_team || selectedGame()?.[`${role}_team`];
    if(!prior || !prior.game_id) continue;
    const rows=prior.events || [];
    if(!rows.length) continue;
    rows.forEach(event=>{
      if(seen.has(event.event_id)) return;
      seen.add(event.event_id);
      output.push({...event,prior_context:{role,selected_team:selectedTeam,status:prior.status}});
    });
  }
  return output;
}


async function ensureMatchupsContext(){
  if(MATCHUPS_CONTEXT) return MATCHUPS_CONTEXT;
  if(MATCHUPS_CONTEXT_PROMISE) return MATCHUPS_CONTEXT_PROMISE;

  MATCHUPS_CONTEXT_PROMISE=(async()=>{
    try{
      const resp=await fetch(`${MATCHUPS_CONTEXT_URL}?v=${Date.now()}`,{cache:'no-store'});
      if(!resp.ok) throw new Error(`Matchups context HTTP ${resp.status}`);
      MATCHUPS_CONTEXT=await resp.json();
      return MATCHUPS_CONTEXT;
    }catch(err){
      console.warn('War Room matchup context unavailable',err);
      MATCHUPS_CONTEXT=null;
      return null;
    }finally{
      MATCHUPS_CONTEXT_PROMISE=null;
    }
  })();

  return MATCHUPS_CONTEXT_PROMISE;
}

function selectedContextGame(){
  const game=selectedGame();
  if(!game || !MATCHUPS_CONTEXT?.games) return null;

  return MATCHUPS_CONTEXT.games.find(row=>
    String(row?.game?.game_id || '')===String(game.game_id || '')
  ) || MATCHUPS_CONTEXT.games.find(row=>
    String(row?.game?.away_team || '')===String(game.away_team || '') &&
    String(row?.game?.home_team || '')===String(game.home_team || '') &&
    (!row?.game?.date || !game?.kickoff_time ||
      String(row.game.date).slice(0,10)===String(game.kickoff_time).slice(0,10))
  ) || null;
}

function pctText(value){
  const n=Number(value);
  return Number.isFinite(n) ? `${(n*100).toFixed(1)}%` : '—';
}

function compactOuRecord(value){
  if(!value) return '—';

  const raw=String(value).trim();

  const over=raw.match(/(\d+)\s*O\b/i);
  const under=raw.match(/(\d+)\s*U\b/i);
  const push=raw.match(/(\d+)\s*P\b/i);

  if(over || under){
    const parts=[];
    if(over) parts.push(`${over[1]}O`);
    if(under) parts.push(`${under[1]}U`);
    if(push) parts.push(`${push[1]}P`);
    return parts.join(' / ');
  }

  return raw;
}

function bettingPctClass(value){
  const n=Number(value);
  if(!Number.isFinite(n)) return 'bet-neutral';
  const pct=n<=1 ? n*100 : n;
  if(pct>60) return 'bet-good';
  if(pct<40) return 'bet-bad';
  return 'bet-mid';
}

function atsRecordPct(record){
  const parts=String(record || '').match(/(\d+)\D+(\d+)(?:\D+(\d+))?/);
  if(!parts) return null;
  const wins=Number(parts[1]);
  const losses=Number(parts[2]);
  const pushes=Number(parts[3] || 0);
  const decisions=wins+losses;
  return decisions>0 ? wins/decisions : null;
}

function ouRecordPct(record){
  const raw=String(record || '');
  const over=raw.match(/(\d+)\s*O\b/i);
  const under=raw.match(/(\d+)\s*U\b/i);

  if(over && under){
    const o=Number(over[1]);
    const u=Number(under[1]);
    return o+u>0 ? o/(o+u) : null;
  }

  const parts=raw.match(/(\d+)\D+(\d+)/);
  if(!parts) return null;

  const o=Number(parts[1]);
  const u=Number(parts[2]);
  return o+u>0 ? o/(o+u) : null;
}

function rankTierClass(rank){
  const n=Number(rank);
  if(!Number.isFinite(n)) return '';
  if(n<=25) return 'rank-tier-1';
  if(n<=50) return 'rank-tier-2';
  if(n<=75) return 'rank-tier-3';
  if(n<=100) return 'rank-tier-4';
  return 'rank-tier-5';
}

function resultClass(value,type){
  const v=String(value || '').toUpperCase();
  if(type==='ats'){
    if(v==='W') return 'bet-good';
    if(v==='L') return 'bet-bad';
  }
  if(type==='ou'){
    if(v==='O') return 'bet-good';
    if(v==='U') return 'bet-bad';
  }
  return 'bet-neutral';
}

function coachPeriodLabel(period){
  return period==='full_game' ? 'FULL' :
    period==='first_half' ? '1H' :
    period==='second_half' ? '2H' :
    String(period || '').toUpperCase();
}

function currentTeamRole(game,team){
  const homeLine=Number(game?.market?.best_sportsbook?.spread?.home?.line);
  if(!Number.isFinite(homeLine) || Math.abs(homeLine)<.05) return 'Pick';
  const isHome=String(team)===String(game.home_team);
  const homeRole=homeLine<0 ? 'Favorite' : 'Underdog';
  return isHome ? homeRole : (homeRole==='Favorite' ? 'Underdog' : 'Favorite');
}

function renderCoachCard(coach,game){
  if(!coach) return '';

  let coachLogoSlug='';
  try{
    coachLogoSlug=teamLogoSlug(coach.team);
  }catch(err){
    console.error('Coach logo render failed',coach?.team,err);
  }

  // Some current coaches legitimately have no matched historical sample.
  // Preserve the standard FULL / 1H / 2H fields and render blanks rather
  // than throwing on null period rows or replacing the card entirely.
  const validPeriods=(coach.periods || []).filter(row=>row && typeof row==='object');
  const periodSource=validPeriods.length ? validPeriods : [
    {period:'full_game'},
    {period:'first_half'},
    {period:'second_half'}
  ];

  const periods=periodSource.map(row=>{
    const rank=Number.isFinite(Number(row?.ats_rank)) ? ` #${row.ats_rank}` : '';
    const atsPct=atsRecordPct(row?.ats_record);
    const ouPct=ouRecordPct(row?.ou_record);

    return `<div class="coach-period"><strong>${esc(coachPeriodLabel(row?.period))}</strong> ` +
      `<span class="${bettingPctClass(atsPct)}">ATS ${esc(row?.ats_record || '—')}</span>${esc(rank)} · ` +
      `<span class="${bettingPctClass(ouPct)}">O/U ${esc(compactOuRecord(row?.ou_record))}</span>` +
      `</div>`;
  }).join('');

  const role=currentTeamRole(game,coach.team);
  const matchedRoleRows=(coach.role_splits || [])
    .filter(row=>row && String(row.role || '').toLowerCase()===String(role).toLowerCase())
    .sort((a,b)=>{
      const order={'Full Game':0,'1H':1,'2H':2};
      return (order[a.period] ?? 9)-(order[b.period] ?? 9);
    });

  const roleSource=matchedRoleRows.length ? matchedRoleRows : [
    {period:'Full Game',role},
    {period:'1H',role},
    {period:'2H',role}
  ];

  const roleRows=roleSource.map(row=>{
    const ouPct=Number.isFinite(Number(row?.over_pct))
      ? Number(row.over_pct)
      : ouRecordPct(row?.ou_record);

    return `<div class="coach-period"><strong>${esc(row?.period || '')}</strong> ` +
      `<span class="${bettingPctClass(row?.ats_pct)}">${esc(row?.ats_record || '—')} ATS (${esc(pctText(row?.ats_pct))})</span> · ` +
      `<span class="${bettingPctClass(ouPct)}">O/U ${esc(compactOuRecord(row?.ou_record))}${Number.isFinite(ouPct) ? ` (${esc(pctText(ouPct))})` : ''}</span>` +
      `</div>`;
  }).join('');

  return `<div class="coach-card">
    <div class="coach-head">
      <span class="coach-name">${esc(coach.coach || 'Coach unavailable')}</span>
      <span class="coach-team-stack">
        <span class="coach-team">${esc(coach.team || '')}</span>
        <img
          class="coach-team-logo"
          src="logos/${esc(coachLogoSlug)}.png"
          alt="${esc(coach.team || '')}"
          title="${esc(coach.team || '')}"
          onerror="this.style.display='none'"
        >
      </span>
    </div>
    ${periods || '<div class="coach-period">Historical period records unavailable.</div>'}
    <div class="coach-role">
      <div class="coach-role-title">CURRENT ROLE · ${esc(String(role).toUpperCase())}</div>
      ${roleRows || '<div class="coach-period">Applicable role sample unavailable.</div>'}
    </div>
  </div>`;
}

function dedupedContextAngles(rows){
  const seen=new Set();
  return (rows || []).filter(row=>{
    const key=[
      row.signal_group,
      row.signal_type,
      row.team,
      row.opponent,
      row.direction,
      row.headline,
      row.detail
    ].map(v=>String(v || '').trim().toLowerCase()).join('|');

    if(seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function renderSignalsPanel(game){
  if(!game) return '<div class="context-empty">Select a game to view signals.</div>';
  if(!MATCHUPS_CONTEXT) return '<div class="context-empty">Signals context unavailable.</div>';

  const context=selectedContextGame();
  if(!context) return '<div class="context-empty">No matchup context found for this game.</div>';

  const coaches=context?.matchup?.coaches || [];
  const angles=dedupedContextAngles(context?.angles || []);

  const coachByTeam=new Map(
    coaches
      .filter(row=>row && row.team)
      .map(row=>[String(row.team),row])
  );

  const coachHtml=[game.away_team,game.home_team]
    .map(team=>renderCoachCard(
      coachByTeam.get(String(team)) || {
        team,
        coach:null,
        periods:[],
        role_splits:[]
      },
      game
    ))
    .join('');

  const angleHtml=angles.length
    ? angles.map(row=>{
        const direction=row.direction || row.team || '';
        const strength=row.strength ? String(row.strength).toUpperCase() : '';
        const meta=[direction,strength].filter(Boolean).join(' · ');
        return `<div class="signal-card">
          <div class="signal-head">
            <span class="signal-title">${esc(row.headline || row.signal_type || 'Betting signal')}</span>
            <span class="signal-meta">${esc(meta)}</span>
          </div>
          ${row.detail ? `<div class="signal-detail">${esc(row.detail)}</div>` : ''}
        </div>`;
      }).join('')
    : '<div class="context-empty">No qualifying betting signals for this matchup.</div>';

  return `<div class="context-panel">
    <div class="context-section">
      <div class="context-title">COACHING BETTING PROFILE</div>
      ${coachHtml}
    </div>
    <div class="context-section">
      <div class="context-title">QUALIFYING BETTING SIGNALS</div>
      ${angleHtml}
    </div>
  </div>`;
}

function renderAvailabilityPanel(game){
  if(!game) return '<div class="context-empty">Select a bowl game to view player availability.</div>';
  const renderTeam=(team,data)=>{
    const rows=Array.isArray(data?.players)
      ? data.players.slice().sort((a,b)=>Number(b.rating||0)-Number(a.rating||0))
      : [];
    const impact=[
      Number(data?.spread_impact||0)?`Spread ${Number(data.spread_impact)>0?'+':''}${Number(data.spread_impact).toFixed(1)}`:'',
      Number(data?.total_impact||0)?`Total ${Number(data.total_impact)>0?'+':''}${Number(data.total_impact).toFixed(1)}`:''
    ].filter(Boolean).join(' · ') || 'No quantified adjustment';
    return `<div class="availability-team-card">
      <div class="availability-team-head"><span>${esc(team)}</span><span class="availability-impact">${esc(impact)}</span></div>
      ${rows.length?rows.map(row=>`<div class="availability-player">
        <strong>${esc(row.player)} · ${esc(row.position||'—')}</strong><span>${row.rating!=null?`${esc(row.rating)} · `:''}${esc(String(row.status||'').replaceAll('_',' '))}</span>
        <small>${esc(row.reason||'')} ${row.reported_at?`· ${esc(fmtDateTimeET(row.reported_at))}`:''}</small>
      </div>`).join(''):'<div class="context-empty">No verified opt-outs reported.</div>'}
    </div>`;
  };
  return `<div class="context-panel"><div class="context-section">
    <div class="context-title">BOWL PLAYER AVAILABILITY</div>
    ${renderTeam(game.away_team,game.bowl_availability?.away)}
    ${renderTeam(game.home_team,game.bowl_availability?.home)}
    <div class="context-empty">Source checked ${esc(fmtDateTimeET(game.bowl_availability?.checked_at || game.bowl_availability?.source_updated_at || game.bowl_availability?.built_at))}. Only sourced reports are shown. Unverified rumors do not change projections.</div>
  </div></div>`;
}

function renderPortalPanel(game){
  if(!game) return '<div class="context-empty">Select a bowl game to view portal activity.</div>';
  const renderTeam=(team,data)=>{
    const available=Number(data?.outgoing_available||0), outgoing=Number(data?.outgoing||0), incoming=Number(data?.incoming||0);
    const players=Array.isArray(data?.players)?data.players:[];
    const link=data?.source_url?`<a href="${esc(data.source_url)}" target="_blank" rel="noopener">OPEN CFBDEPTH TRACKER →</a>`:'';
    return `<div class="availability-team-card">
      <div class="availability-team-head"><span>${esc(team)}</span><span class="availability-impact">${outgoing} OUT · ${available} AVAILABLE · ${incoming} IN</span></div>
      ${players.length?players.slice().sort((a,b)=>Number(b.rating||0)-Number(a.rating||0)).slice(0,5).map(row=>`<div class="availability-player"><strong>${esc(row.player)} · ${esc(row.position||'—')}</strong><span>${esc(row.rating??'—')}</span><small>${esc(row.status||'')}</small></div>`).join(''):'<div class="context-empty">Player ratings require the licensed CFBDepth member export.</div>'}
      ${link}
    </div>`;
  };
  return `<div class="context-panel"><div class="context-section"><div class="context-title">TRANSFER PORTAL</div>${renderTeam(game.away_team,game.transfer_portal?.away)}${renderTeam(game.home_team,game.transfer_portal?.home)}<div class="context-empty">Portal entry is a warning signal, not automatically a confirmed bowl absence.</div></div></div>`;
}

function fmtContextDate(value){
  if(!value) return '—';
  const raw=String(value);
  const dateOnly=raw.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if(dateOnly) return `${Number(dateOnly[2])}/${Number(dateOnly[3])}`;
  const d=new Date(raw);
  if(Number.isNaN(d.getTime())) return String(value).slice(5,10);
  return new Intl.DateTimeFormat('en-US',{
    timeZone:'America/New_York',
    month:'numeric',
    day:'numeric'
  }).format(d);
}

function scheduleOpponentName(name){
  return String(name || '—');
}

function scheduleRows(teamData,weekCalendar=MATCHUPS_CONTEXT?.regular_season_week_calendar || []){
  const recent=(teamData?.recent_form || [])
    .filter(row=>String(row?.date || '').startsWith('2026-'))
    .map(row=>({
    date:row.date,
    week:Number(row.week),
    opponent:row.opponent,
    site:row.site,
    ranks:row.opponent_ranks || {},
    completed:true,
    teamPoints:row.team_points,
    opponentPoints:row.opponent_points,
    ats:row.ats_result,
    ou:row.total_result
  }));

  const upcoming=(teamData?.upcoming_schedule || [])
    .filter(row=>String(row?.date || '').startsWith('2026-'))
    .map(row=>({
    date:row.date,
    week:Number(row.week),
    opponent:row.opponent,
    site:row.site,
    ranks:row.opponent_ranks || {},
    completed:false,
    teamPoints:null,
    opponentPoints:null,
    ats:null,
    ou:null
  }));

  const games=[...recent,...upcoming];
  const scheduledWeeks=new Set(
    games.map(row=>Number(row.week)).filter(Number.isFinite)
  );
  const byeRows=[];
  const seenByeWeeks=new Set();
  for(const slot of weekCalendar || []){
    const week=Number(slot?.week);
    if(!Number.isFinite(week) || scheduledWeeks.has(week) || seenByeWeeks.has(week)) continue;
    seenByeWeeks.add(week);
    byeRows.push({
      date:slot?.date,
      week,
      opponent:'BYE',
      site:null,
      ranks:{},
      completed:false,
      bye:true,
      teamPoints:null,
      opponentPoints:null,
      ats:null,
      ou:null
    });
  }

  return [...games,...byeRows].sort((a,b)=>{
    const weekDelta=Number(a.week)-Number(b.week);
    if(Number.isFinite(weekDelta) && weekDelta!==0) return weekDelta;
    return new Date(a.date || 0)-new Date(b.date || 0);
  });
}

function renderTeamSchedule(teamName,teamData){
  const betting=teamData?.betting_record || {};
  const rows=scheduleRows(teamData);

  const body=rows.map(row=>{
    if(row.bye){
      return `<tr class="bye" data-schedule-week="${esc(row.week)}" data-row-type="bye">
        <td>${esc(fmtContextDate(row.date))}</td>
        <td>BYE</td>
        <td>—</td><td>—</td><td>—</td><td>—</td><td>—</td><td>—</td>
      </tr>`;
    }
    const opponentFull=String(row.opponent || '—');
    const opponentShort=scheduleOpponentName(opponentFull);
    const opp=row.site==='Away' ? `@ ${opponentShort}` : opponentShort;
    let score='—';
    if(row.completed && row.teamPoints!==null && row.opponentPoints!==null){
      const a=Number(row.teamPoints);
      const b=Number(row.opponentPoints);
      const result=a>b?'W':a<b?'L':'T';
      score=`${result} ${row.teamPoints}-${row.opponentPoints}`;
    }

    return `<tr class="${row.completed?'completed':''}" data-schedule-week="${esc(row.week)}" data-row-type="game">
      <td>${esc(fmtContextDate(row.date))}</td>
      <td title="${esc(opponentFull)}">${esc(opp)}</td>
      <td class="${rankTierClass(row.ranks?.overall)}">${esc(row.ranks?.overall ?? '—')}</td>
      <td class="${rankTierClass(row.ranks?.offense)}">${esc(row.ranks?.offense ?? '—')}</td>
      <td class="${rankTierClass(row.ranks?.defense)}">${esc(row.ranks?.defense ?? '—')}</td>
      <td>${esc(score)}</td>
      <td class="${resultClass(row.ats,'ats')}">${esc(row.ats || '—')}</td>
      <td class="${resultClass(row.ou,'ou')}">${esc(row.ou || '—')}</td>
    </tr>`;
  }).join('');

  return `<div class="context-section">
    <div class="team-context-head">
      <span class="team-context-name">${esc(teamName)}</span>
      <span class="team-context-record">2026 ATS ${esc(betting.ats || '—')} · O/U ${esc(betting.ou || '—')}</span>
    </div>
    <div class="team-table-wrap">
      <table class="team-context-table">
        <thead>
          <tr>
            <th>DATE</th><th>OPP</th><th>OVR</th><th>OFF</th><th>DEF</th><th>SCORE</th><th>ATS</th><th>O/U</th>
          </tr>
        </thead>
        <tbody>${body || '<tr><td colspan="8">Schedule unavailable.</td></tr>'}</tbody>
      </table>
    </div>
  </div>`;
}

function renderTeamsPanel(game){
  if(!game) return '<div class="context-empty">Select a game to view team schedules.</div>';
  if(!MATCHUPS_CONTEXT) return '<div class="context-empty">Team context unavailable.</div>';

  const context=selectedContextGame();
  if(!context) return '<div class="context-empty">No matchup context found for this game.</div>';

  return `<div class="context-panel">
    ${renderTeamSchedule(game.away_team,context?.teams?.away || {})}
    ${renderTeamSchedule(game.home_team,context?.teams?.home || {})}
  </div>`;
}

function visibleActivity(){
  const gameData=SELECTED_GAME_ID ? (SELECTED_GAME_ACTIVITY || fallbackGameActivity(selectedGame() || {})) : null;
  const selectedEvents=gameData?.events || [];
  const priorEvents=priorContextEvents();
  const selectedHasFinal=selectedEvents.some(event=>event.event_type==='FINAL_POSTED');
  const genuineSelectedEvents=selectedEvents.filter(event=>event.entity_type!=='market_opener');
  if(['SIGNALS','TEAMS'].includes(ACTIVITY_FILTER)) return [];

  const source=SELECTED_GAME_ID
    ? (ACTIVITY_FILTER==='POSTGAME'
      ? [...selectedEvents.filter(event=>activityCategory(event)==='POSTGAME'),...priorEvents]
      : selectedEvents)
    : (ACTIVITY?.events || []);
  const deduped=new Set();
  return source.filter(event=>{
    const identity=`${event.event_id || ''}|${event.prior_context?.selected_team || ''}`;
    if(deduped.has(identity)) return false;
    deduped.add(identity);
    const category = activityCategory(event);
    if(SELECTED_GAME_ID && event.event_type==='RATINGS_UPDATED') return false;
    if(ACTIVITY_FILTER === 'MARKET' && !['OPEN','MARKET'].includes(category)) return false;
    if(ACTIVITY_FILTER === 'POSTGAME' && category !== 'POSTGAME') return false;
    if(SELECTED_GAME_ID) return event.prior_context || String(event.game_id)===String(SELECTED_GAME_ID);
    if(ACTIVE_WEEK === 'ALL') return true;
    return event.week === null || event.week === undefined || String(event.week) === String(ACTIVE_WEEK);
  });
}

async function focusActivityGame(event){
  if(!event.game_id) return;

  if(
    event.week !== null &&
    event.week !== undefined &&
    String(event.week) !== String(ACTIVE_WEEK)
  ){
    const option = [...document.getElementById('weekSelect').options]
      .find(o=>o.value===String(event.week));

    if(option){
      await switchMatrixWeek(String(event.week));
    }
  }

  const game=(MATRIX?.games || []).find(item=>String(item.game_id)===String(event.game_id));
  if(game) await selectActivityGame(game,{toggle:false});
  requestAnimationFrame(()=>{
    const row = [...document.querySelectorAll('tr[data-game-id],.mobile-game-card[data-game-id]')].find(el=>{
      if(el.dataset.gameId!==String(event.game_id)) return false;
      return el.offsetParent!==null;
    });
    if(!row) return;
    const matrix=document.querySelector('.matrix-scroll');
    if(matrix && getComputedStyle(matrix).display!=='none'){
      matrix.scrollTo({top:Math.max(0,row.offsetTop-(matrix.clientHeight-row.offsetHeight)/2),behavior:'smooth'});
    }else{
      row.scrollIntoView({block:'center',behavior:'smooth'});
    }
    row.classList.add('activity-flash');
    setTimeout(()=>row.classList.remove('activity-flash'),1800);
  });
}

function renderGameFocus(){
  const focus=document.getElementById('activityFocus');
  const game=selectedGame();
  if(!SELECTED_GAME_ID || !game){focus.classList.remove('active');focus.innerHTML='';return}
  focus.classList.add('active');
  focus.innerHTML=`<div class="activity-focus-head"><span class="activity-focus-game">${esc(game.away_team)} @ ${esc(game.home_team)}</span><button class="activity-clear" id="activityClear" type="button">× CLEAR</button></div>`;
  document.getElementById('activityClear').addEventListener('click',clearActivityGame);
}

function snapshotBook(book){
  if(!book) return '—';
  const logo=BOOK_LOGOS[book];
  const label=BOOK_ABBR[book] || book;
  return `<span class="snapshot-book" title="${esc(book)}">${logo?`<img src="logos/books/${esc(logo)}.png" alt="${esc(book)}" onerror="this.style.display='none'">`:''}<span>${esc(label)}</span></span>`;
}

function snapshotAuthority(model){
  const raw=model?.authority || model?.availability_status || 'UNAVAILABLE';
  return String(raw).replace('OPERATIONAL_DEGRADED','DEGRADED').replaceAll('_',' ');
}

function componentText(model,names,market,game){
  const values=model?.component_values || {};
  const labels={'TeamRankings':'TR','Sagarin Rating':'SAG','DRatings':'DR','DRatings Total':'DR','Massey Dual':'MAS','Sagarin Total':'SAG'};
  return names.map(name=>{
    const value=values[name];
    const missing=value===null || value===undefined || !Number.isFinite(Number(value));
    const shown=missing?'—':market==='spread'?spreadComponentDisplay(value,game):Number(value).toFixed(1);
    return `${labels[name] || name} ${shown}`;
  }).join(' · ');
}

function renderMarketSnapshot(game,gameData){
  const openers=gameData?.openers || {};
  const events=Array.isArray(gameData?.events) ? gameData.events : [];

  const spreadOpen=openers.spread;
  const totalOpen=openers.total;

  const priceText=(price)=>{
    if(price===null || price===undefined || price==='') return '';
    const n=Number(price);
    return ` (${n>0?'+':''}${n})`;
  };

  const bookText=(book)=>book ? snapshotBook(book) : '—';

  const quoteTimestamp=(quote)=>quote?.last_update || quote?.pulled_at || null;
  const spreadLabel=(sides)=>{
    const away=sides?.away;
    const home=sides?.home;
    if(!away && !home) return null;
    const candidates=[
      away ? {team:game.away_team,quote:away} : null,
      home ? {team:game.home_team,quote:home} : null
    ].filter(Boolean);
    const favored=candidates.find(row=>Number(row.quote?.line)<0) || candidates[0];
    return {
      value:`${esc(favored.team)} ${fmtLine(favored.quote.line)}${priceText(favored.quote.price)}`,
      observed_at:quoteTimestamp(favored.quote)
    };
  };
  const totalLabel=(sides)=>{
    const quote=sides?.over || sides?.under;
    if(!quote) return null;
    return {
      value:`${Number(quote.line).toFixed(1)}${priceText(quote.price)}`,
      observed_at:quoteTimestamp(quote)
    };
  };

  const currentBookBundles={...(game?.market?.primary_sportsbooks || {})};
  if(game?.market?.pinnacle && !currentBookBundles.Pinnacle){
    currentBookBundles.Pinnacle=game.market.pinnacle;
  }
  const currentBookRows=Object.entries(currentBookBundles).map(([book,bundle])=>{
    const spread=spreadLabel(bundle?.spread);
    const total=totalLabel(bundle?.total);
    const observed_at=[spread?.observed_at,total?.observed_at].filter(Boolean).sort().slice(-1)[0] || null;
    return {book,spread,total,observed_at};
  }).filter(row=>row.spread || row.total);

  const preferredBooks=[
    'DraftKings',
    'FanDuel',
    'BetMGM',
    'Caesars',
    'Pinnacle'
  ];

  currentBookRows.sort((a,b)=>{
    const ai=preferredBooks.indexOf(a.book);
    const bi=preferredBooks.indexOf(b.book);
    return (ai<0?preferredBooks.length:ai)-(bi<0?preferredBooks.length:bi) || a.book.localeCompare(b.book);
  });

  const openerLine=(label,opener,market)=>{
    if(!opener){
      return `<div class="snapshot-open-row">
        <div class="snapshot-open-kind">${label}</div>
        <div class="snapshot-open-value">OPENING LINE NOT CAPTURED</div>
      </div>`;
    }

    const line=market==='spread'
      ? `${esc(game.home_team)} ${fmtLine(opener.line)}${priceText(opener.price)}`
      : `${Number(opener.line).toFixed(1)}${priceText(opener.price)}`;

    return `<div class="snapshot-open-row">
      <div class="snapshot-open-kind">${label}</div>
      <div class="snapshot-open-value">${line}</div>
      <div class="snapshot-open-meta">${bookText(opener.book)} · ${fmtDateTimeET(opener.observed_at)}</div>
    </div>`;
  };

  const bestMoveEvents=events.filter(event=>
    ['BEST_SPREAD_CHANGED','BEST_TOTAL_CHANGED'].includes(event?.event_type)
  ).sort((a,b)=>{
    const timestampOrder=String(recentChangeTimestamp(b)||'').localeCompare(String(recentChangeTimestamp(a)||''));
    if(timestampOrder) return timestampOrder;
    return a.event_type==='BEST_SPREAD_CHANGED' ? -1 : b.event_type==='BEST_SPREAD_CHANGED' ? 1 : 0;
  });
  const mostRecentMove=bestMoveEvents[0] || null;
  const moveValue=(event)=>{
    if(!event) return '';
    const payload=event.payload || event.metadata || {};
    const oldBest=payload.old_best || {};
    const newBest=payload.new_best || {};
    const oldSide=oldBest.best_side || event.side;
    const newSide=newBest.best_side || event.side;
    const sideTeam=(side)=>side==='away'?game.away_team:side==='home'?game.home_team:'';
    const quote=(line,price,side)=>{
      if(event.market==='spread'){
        const team=sideTeam(side);
        return `${team?`${esc(team)} `:''}${fmtLine(line)}${priceText(price)}`;
      }
      const prefix=String(side||'').toLowerCase()==='under'?'U':'O';
      return `${prefix}${Number(line).toFixed(1)}${priceText(price)}`;
    };
    return `${quote(event.old_line,event.old_price,oldSide)} → ${quote(event.new_line,event.new_price,newSide)}`;
  };

  const mostRecentMoveHtml=mostRecentMove
    ? `<div class="snapshot-latest-move-card">
         <div class="snapshot-latest-move-head">
           <span>MOST RECENT MOVE</span>
           <time>${fmtDateTimeET(recentChangeTimestamp(mostRecentMove))}</time>
         </div>
         <div class="snapshot-latest-move-meta">
           ${bookText(mostRecentMove.book)} · ${esc(String(mostRecentMove.market || '').toUpperCase())}
         </div>
         <div class="snapshot-latest-move-value">${moveValue(mostRecentMove)}</div>
       </div>`
    : `<div class="snapshot-latest-move-card">
         <div class="snapshot-latest-move-head"><span>MOST RECENT MOVE</span></div>
         <div class="snapshot-latest-move-value">NO BEST-LINE MOVE CAPTURED</div>
       </div>`;

  const currentBooksHtml=currentBookRows.length
    ? `<div class="snapshot-market-section">
         <div class="snapshot-market-section-title">CURRENT BY BOOK</div>
         <div class="snapshot-book-grid">
           ${currentBookRows.map(row=>{
             const cls={
               'DraftKings':'dk','FanDuel':'fd','BetMGM':'mgm',
               'Caesars':'czr','Pinnacle':'pinn'
             }[row.book] || 'other';
             return `<div class="snapshot-book-card ${cls}">
               <div class="snapshot-book-card-head">
                 <span>${bookText(row.book)}</span>
                 <time>${row.observed_at?fmtDateTimeET(row.observed_at):'—'}</time>
               </div>
               ${row.spread ? `<div class="snapshot-book-card-market"><span>SPREAD</span><strong>${row.spread.value}</strong></div>` : ''}
               ${row.total ? `<div class="snapshot-book-card-market"><span>TOTAL</span><strong>${row.total.value}</strong></div>` : ''}
             </div>`;
           }).join('')}
         </div>
       </div>`
    : '';

  return `<div class="snapshot-title">MARKET HISTORY</div>

    <div class="snapshot-opener-box">
      <div class="snapshot-market-section-title">OPENERS</div>
      ${openerLine('SPREAD',spreadOpen,'spread')}
      ${openerLine('TOTAL',totalOpen,'total')}
    </div>

    ${mostRecentMoveHtml}

    ${currentBooksHtml}`;
}

function renderModelSnapshot(game){
  const spread=game?.models?.standard_spread || {};
  const total=game?.models?.standard_total || {};
  return `<div class="snapshot-title">MODEL SNAPSHOT</div>
    <div class="snapshot-row"><span class="snapshot-key">SPREAD</span><span class="snapshot-value">${modelDisplay(spread.value_home_line,'spread')} · ${esc(snapshotAuthority(spread))}<span class="snapshot-components">${componentText(spread,SPREAD_COMPONENTS,'spread',game)}</span></span></div>
    <div class="snapshot-row"><span class="snapshot-key">TOTAL</span><span class="snapshot-value">${modelDisplay(total.value_total,'total')} · ${esc(snapshotAuthority(total))}<span class="snapshot-components">${componentText(total,TOTAL_COMPONENTS,'total',game)}</span></span></div>`;
}

function priorStatusLine(prior){
  if(!prior?.game_id) return 'NO PRIOR GAME';

  const opponent=prior.selected_team===prior.home_team
    ? prior.away_team
    : prior.home_team;

  const result=prior.result || {};
  const awayScore=result.away_score;
  const homeScore=result.home_score;

  if(
    prior.status!=='FINAL_POSTED' ||
    awayScore===null || awayScore===undefined ||
    homeScore===null || homeScore===undefined
  ){
    return `${opponent?`vs ${opponent}`:'OPPONENT UNAVAILABLE'} · RESULT UNAVAILABLE`;
  }

  const selectedScore=prior.selected_team===prior.home_team ? homeScore : awayScore;
  const opponentScore=prior.selected_team===prior.home_team ? awayScore : homeScore;

  const outcome=Number(selectedScore)>Number(opponentScore)
    ? 'W'
    : Number(selectedScore)<Number(opponentScore)
      ? 'L'
      : 'T';

  const date=prior.date || prior.kickoff_time;
  const dateText=date ? ` · ${fmtKickoffDateET(date)}` : '';

  return `${opponent?`vs ${opponent}`:'OPPONENT UNAVAILABLE'} · ${outcome} ${selectedScore}-${opponentScore} · FINAL${dateText}`;
}

function currentGameStatus(game,gameData){
  const finalEvent=(gameData?.events || []).find(event=>event.event_type==='FINAL_POSTED');
  if(finalEvent){
    const p=finalEvent.payload || finalEvent.metadata || {};
    return `FINAL${p.away_score!==undefined && p.home_score!==undefined?` · ${game.away_team} ${p.away_score}, ${game.home_team} ${p.home_score}`:''}`;
  }
  const kickoff=new Date(game?.kickoff_time || 0).getTime();
  if(Number.isFinite(kickoff) && kickoff>Date.now()) return `PREGAME · ${fmtKickoffDateET(game.kickoff_time)} ${fmtKickoffTimeET(game.kickoff_time)} ET`;
  return 'STATUS UNAVAILABLE';
}

function priorResultClass(prior){
  const result=prior?.result || {};
  if(prior?.status!=='FINAL_POSTED') return 'unknown';

  const selectedScore=
    prior.selected_team===prior.home_team
      ? result.home_score
      : result.away_score;

  const opponentScore=
    prior.selected_team===prior.home_team
      ? result.away_score
      : result.home_score;

  if(selectedScore===null || selectedScore===undefined ||
     opponentScore===null || opponentScore===undefined) return 'unknown';

  if(Number(selectedScore)>Number(opponentScore)) return 'win';
  if(Number(selectedScore)<Number(opponentScore)) return 'loss';
  return 'unknown';
}

function renderPostgameSnapshot(game,gameData){
  const prior=gameData?.prior_games || {};

  return `<div class="snapshot-title">PRIOR GAME RESULTS</div>
    <div class="snapshot-postgame-grid">
      <div class="snapshot-postgame-card ${priorResultClass(prior.away)}">
        <div class="snapshot-postgame-team">${esc(game.away_team)}</div>
        <div class="snapshot-postgame-result">${esc(priorStatusLine(prior.away))}</div>
      </div>

      <div class="snapshot-postgame-card ${priorResultClass(prior.home)}">
        <div class="snapshot-postgame-team">${esc(game.home_team)}</div>
        <div class="snapshot-postgame-result">${esc(priorStatusLine(prior.home))}</div>
      </div>
    </div>`;
}

function renderSelectedSnapshot(){
  const snapshot=document.getElementById('activitySnapshot');
  const game=selectedGame();
  if(
    !game ||
    !SELECTED_GAME_ID ||
    !['MARKET','POSTGAME'].includes(ACTIVITY_FILTER)
  ){
    snapshot.classList.remove('active');snapshot.innerHTML='';return;
  }
  const gameData=SELECTED_GAME_ACTIVITY || fallbackGameActivity(game);
  snapshot.innerHTML=ACTIVITY_FILTER==='MARKET'
    ? renderMarketSnapshot(game,gameData)
    : renderPostgameSnapshot(game,gameData);
  snapshot.classList.add('active');
}

function renderActivity(){
  placeActivityRail();
  const events = visibleActivity();
  const latestIds = new Set(ACTIVITY?.latest_refresh_event_ids || []);
  const latestEvents = (ACTIVITY?.events || []).filter(event=>
    latestIds.has(event.event_id) &&
    (ACTIVE_WEEK === 'ALL' || event.week === null || event.week === undefined || String(event.week) === String(ACTIVE_WEEK))
  );
  const since = {
    open:0,
    moves:0,
    best:0,
    newEdge:0,
    edgeChanged:0,
    edgeLost:0,
    ratings:0,
    model:0,
    final:0
  };
  latestEvents.forEach(event=>{
    if(['MARKET_OPENED','PINNACLE_OPENED'].includes(event.event_type)) since.open++;
    else if(['MARKET_MOVE','PINNACLE_MOVE','MARKET_FOLLOW'].includes(event.event_type)) since.moves++;
    else if(['BEST_SPREAD_CHANGED','BEST_TOTAL_CHANGED'].includes(event.event_type)) since.best++;
    else if(event.event_type==='EDGE_BECAME_ACTIONABLE') since.newEdge++;
    else if(event.event_type==='EDGE_ACTIONABLE_CHANGED') since.edgeChanged++;
    else if(event.event_type==='EDGE_LOST_ACTIONABLE') since.edgeLost++;
    else if(event.event_type==='RATINGS_UPDATED') since.ratings++;
    else if(['FINAL_POSTED','POSTGAME_REFRESHED'].includes(event.event_type)) since.final++;
  });
  const summaryRows = [
    ['NEW LINES',since.open,''],
    ['MARKET MOVES',since.moves,''],
    ['BEST MOVES',since.best,''],
    ['NEW EDGES',since.newEdge,'edge'],
    ['EDGE MOVES',since.edgeChanged,'edge'],
    ['EDGES LOST',since.edgeLost,'lost'],
    ['RATINGS',since.ratings,''],
    ['FINAL',since.final,'']
  ].filter(([,count])=>Number(count)>0);
  const activityRefresh=activityRefreshTimestamp();
  const updated=document.getElementById('activityUpdated');
  updated.textContent=`UPDATED ${fmtDateTimeET(activityRefresh)}`;
  updated.title=`${ACTIVITY_FILTER} pipeline refresh${ACTIVITY?.latest_refresh_id ? ` · ${ACTIVITY.latest_refresh_id}` : ''}`;
  const summary=document.getElementById('activitySummary');
  summary.classList.toggle('hidden',Boolean(SELECTED_GAME_ID));
  summary.classList.toggle('has-activity',summaryRows.length>0);
  summary.classList.toggle('has-edge',since.newEdge>0);

  summary.innerHTML=summaryRows.length
    ? `<span class="activity-summary-label">SINCE LAST REFRESH</span>
       <span class="activity-summary-values">
         ${summaryRows.map(([label,count,kind])=>
           `<span class="activity-summary-chip ${kind}">
             <strong>${count}</strong> ${esc(label)}
           </span>`
         ).join('')}
       </span>`
    : `<span class="activity-summary-label">SINCE LAST REFRESH</span>
       <span class="activity-no-change">✓ NO MATERIAL CHANGES</span>`;
  renderGameFocus();
  renderSelectedSnapshot();

  const activityList=document.getElementById('activityList');

  if(
    SELECTED_GAME_ID &&
    ['MARKET','POSTGAME'].includes(ACTIVITY_FILTER)
  ){
    activityList.innerHTML='';
    return;
  }

  if(ACTIVITY_FILTER==='SIGNALS'){
    activityList.innerHTML=renderSignalsPanel(selectedGame());
    return;
  }

  if(ACTIVITY_FILTER==='TEAMS'){
    activityList.innerHTML=renderTeamsPanel(selectedGame());
    return;
  }

  if(ACTIVITY_FILTER==='AVAILABILITY'){
    activityList.innerHTML=renderAvailabilityPanel(selectedGame());
    return;
  }

  if(ACTIVITY_FILTER==='PORTAL'){
    activityList.innerHTML=renderPortalPanel(selectedGame());
    return;
  }

  activityList.innerHTML = events.length ? events.map((event,index)=>`
    <button class="activity-row ${event.game_id ? 'game-event' : ''}" data-activity-index="${index}">
      <span class="activity-line"><time class="activity-time">${esc(activityTime(event.observed_at || event.created_at))}</time><span class="activity-kind ${activityCategory(event).toLowerCase()}">${esc(activityCategory(event))}</span></span>
      ${event.prior_context ? `<span class="activity-prior-owner">${esc(event.prior_context.selected_team || 'TEAM')} PRIOR GAME · ${esc(String(event.prior_context.status || 'WAITING').replaceAll('_',' '))}</span>` : ''}
      <span class="activity-game">${esc(activityMatchup(event) || activityTitle(event))}</span>
      ${activityDetail(event) ? `<span class="activity-detail"><span class="activity-detail-text">${esc(activityDetail(event))}</span><span class="activity-book-logos">${activityBookLogos(event)}</span></span>` : ''}
    </button>`).join('') : '<div class="activity-empty">No activity for this selection.</div>';
  document.querySelectorAll('[data-activity-index]').forEach((el)=>el.addEventListener('click',()=>focusActivityGame(events[Number(el.dataset.activityIndex)])));
}

function runtimeBustUrl(url){
  const separator=url.includes('?')?'&':'?';
  return `${url}${separator}runtime=${Date.now()}`;
}

async function fetchJsonWithFallback(liveUrl,staticUrl,label){
  try{
    const liveResp=await fetch(runtimeBustUrl(liveUrl),{cache:'no-store'});
    if(!liveResp.ok)throw new Error(`${label} live HTTP ${liveResp.status}`);
    return await liveResp.json();
  }catch(liveError){
    console.warn(`${label} live unavailable; using static snapshot`,liveError);

    const staticResp=await fetch(runtimeBustUrl(staticUrl),{cache:'no-store'});
    if(!staticResp.ok)throw new Error(`${label} static HTTP ${staticResp.status}`);
    return await staticResp.json();
  }
}

function matrixLiveUrlForWeek(week){
  const requested = String(week || 'AUTO');
  const separator = LIVE_MATRIX_URL.includes('?') ? '&' : '?';
  return `${LIVE_MATRIX_URL}${separator}week=${encodeURIComponent(requested)}&scope=${encodeURIComponent(ACTIVE_SCOPE)}`;
}

async function fetchMatrixForWeek(week){
  const liveUrl = matrixLiveUrlForWeek(week);

  const payload = await fetchJsonWithFallback(
    liveUrl,
    MATRIX_URL,
    'Matrix'
  );

  if(payload?.selected_week){
    ACTIVE_WEEK = String(payload.selected_week);
  }

  return payload;
}

async function switchMatrixWeek(week){
  ACTIVE_WEEK = String(week || 'AUTO');
  MATRIX = await fetchMatrixForWeek(ACTIVE_WEEK);

  if(MATRIX?.selected_week){
    ACTIVE_WEEK = String(MATRIX.selected_week);
  }

  fillWeeks();
  reconcileSelectedGame();
  syncModelModeControls();
  renderHealth();
  renderMatrix();
  renderActivity();
}

async function loadData(){
  GAME_ACTIVITY_CACHE.clear();
  const priorActivityVersion=ACTIVITY_VERSION;

  [MATRIX,HEALTH,ACTIVITY]=await Promise.all([
    fetchMatrixForWeek(ACTIVE_WEEK),
    fetchJsonWithFallback(LIVE_HEALTH_URL,HEALTH_URL,'Health'),
    fetchJsonWithFallback(LIVE_ACTIVITY_URL,ACTIVITY_URL,'Activity')
  ]);

  ACTIVITY_VERSION=[ACTIVITY?.built_at,ACTIVITY?.latest_refresh_id,ACTIVITY?.public_event_count].join('|');
  if(priorActivityVersion && priorActivityVersion!==ACTIVITY_VERSION){
    GAME_ACTIVITY_CACHE.clear();
    if(SELECTED_GAME_ID){
      const game=selectedGame();
      SELECTED_GAME_ACTIVITY=game ? await fetchGameActivity(game) : null;
    }
  }

  fillWeeks();
  reconcileSelectedGame();
  syncModelModeControls();
  renderHealth();
  renderMatrix();
  renderActivity();
  syncWorkingViewport();
}

function syncWorkingViewport(){
  const grid=document.querySelector('.command-grid');
  if(!grid || window.innerWidth<=900){ if(grid) grid.style.height=''; return; }
  const footer=document.querySelector('.footer');
  const available=window.innerHeight-grid.getBoundingClientRect().top-(footer?.offsetHeight || 0)-5;
  grid.style.height=`${Math.max(280,available)}px`;
}

window.addEventListener('resize',()=>{
  syncWorkingViewport();
  syncMobileHeaderOffset();
  placeActivityRail();
});

document.getElementById('teamSearch').addEventListener('input',e=>{
  SEARCH_QUERY=String(e.target.value || '');
  const mobileSearch=document.getElementById('mobileTeamSearch');
  if(mobileSearch && mobileSearch.value!==SEARCH_QUERY){
    mobileSearch.value=SEARCH_QUERY;
  }
  reconcileSelectedGame();
  renderHealth();
  renderMatrix();
  renderActivity();
});

document.getElementById('mobileTeamSearch').addEventListener('input',e=>{
  SEARCH_QUERY=String(e.target.value || '');
  const desktopSearch=document.getElementById('teamSearch');
  if(desktopSearch && desktopSearch.value!==SEARCH_QUERY){
    desktopSearch.value=SEARCH_QUERY;
  }
  reconcileSelectedGame();
  renderHealth();
  renderMatrix();
  renderActivity();
});

document.getElementById('scopeSelect').addEventListener(
  'change',
  e=>{
    ACTIVE_SCOPE = e.target.value;

    if(ACTIVE_WEEK !== 'ALL'){
      ACTIVE_WEEK = 'AUTO';
    }

    fillWeeks();
    reconcileSelectedGame();
    renderHealth();
    renderMatrix();
    renderActivity();
  }
);

document.getElementById('weekSelect').addEventListener(
  'change',
  async e=>{
    await switchMatrixWeek(e.target.value);
  }
);

document.getElementById('mobileScopeSelect').addEventListener('change',e=>{
  ACTIVE_SCOPE=e.target.value;
  if(ACTIVE_WEEK!=='ALL') ACTIVE_WEEK='AUTO';
  fillWeeks();
  reconcileSelectedGame();
  renderHealth();
  renderMatrix();
  renderActivity();
});

document.getElementById('mobileWeekSelect').addEventListener('change',async e=>{
  await switchMatrixWeek(e.target.value);
  document.getElementById('weekSelect').value=String(ACTIVE_WEEK);
});

document.getElementById('mobileSortSelect').addEventListener('change',e=>{
  SORT_KEY=e.target.value;
  SORT_DIR=(SORT_KEY==='date' || SORT_KEY==='home_team')?'asc':'desc';
  renderMatrix();
  syncMobileControls();
});

document.getElementById('mobileControlsToggle').addEventListener('click',e=>{
  const controls=document.querySelector('.wr-top-right');
  const open=controls?.classList.toggle('mobile-open') || false;
  e.currentTarget.setAttribute('aria-expanded',String(open));
});

document.querySelectorAll('.activity-filter').forEach(button=>button.addEventListener('click',async()=>{
  ACTIVITY_FILTER=button.dataset.filter;
  document.querySelectorAll('.activity-filter').forEach(b=>b.classList.toggle('active',b===button));

  if(['SIGNALS','TEAMS'].includes(ACTIVITY_FILTER) && !MATCHUPS_CONTEXT){
    const label=ACTIVITY_FILTER==='SIGNALS'
      ? 'Loading coaches…'
      : 'Loading team schedules…';
    document.getElementById('activityList').innerHTML=`<div class="context-empty">${label}</div>`;
    await ensureMatchupsContext();
  }

  renderActivity();
}));


document.getElementById('refreshBtn').addEventListener(
  'click',
  async ()=>{
    const btn = document.getElementById('refreshBtn');
    const old = btn.textContent;

    btn.textContent = '↻ RELOADING…';

    try{
      await loadData();
      btn.textContent = '✓ MARKET RELOADED';
    }catch(err){
      console.error(err);
      btn.textContent = '⚠ RELOAD FAILED';
    }

    setTimeout(()=>{
      btn.textContent = old;
    },1500);
  }
);

const CONTROL_BASE_URL = __CONTROL_BASE_URL__;
const VERSION_POLL_MS = __VERSION_POLL_MS__;
const CONTROL_ORIGIN = CONTROL_BASE_URL ? new URL(CONTROL_BASE_URL).origin : '';
const CONTROL_CHANNEL = 'ncaaf-war-room-control-v1';
const CONTROL_ACTIONS = new Set(['market','ratings','massey','postgame','model-override']);
const RELAY_REQUESTS = new Map();
let CONTROL_WINDOW = null;
const CONTROL_NONCE_KEY = 'ncaaf-war-room-control-nonce-v1';
let CONTROL_NONCE = sessionStorage.getItem(CONTROL_NONCE_KEY) || '';

function ensureControlNonce(){
  if(!CONTROL_NONCE){
    CONTROL_NONCE=crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    sessionStorage.setItem(CONTROL_NONCE_KEY,CONTROL_NONCE);
  }
  return CONTROL_NONCE;
}

function setOperatorControls(enabled){
  document.querySelectorAll('.operator-control').forEach(el=>el.disabled=!enabled);
}

function connectOperator(){
  const status=document.getElementById('operatorStatus');
  CONTROL_WINDOW=window.open(
    `${CONTROL_BASE_URL}/war-room/bootstrap?channel_nonce=${encodeURIComponent(ensureControlNonce())}`,
    'ncaaf-war-room-control',
    'popup=yes,width=520,height=260,resizable=yes,scrollbars=yes'
  );
  if(!CONTROL_WINDOW){status.textContent='Operator connection blocked · allow popups and retry';return}
  status.textContent='Waiting for operator authentication…';
}

function requestViaRelay(action, button, old, payload=null, lifecycle={}){
  if(!CONTROL_ACTIONS.has(action) || !CONTROL_WINDOW || CONTROL_WINDOW.closed) throw new Error('Operator session is not connected');
  const requestId=crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
  RELAY_REQUESTS.set(requestId,{button,old,lifecycle});
  CONTROL_WINDOW.postMessage(
    {
      channel:CONTROL_CHANNEL,
      channelNonce:ensureControlNonce(),
      type:'REQUEST',
      requestId,
      action,
      payload
    },
    CONTROL_ORIGIN
  );
}

addEventListener('message',event=>{
  if(event.origin!==CONTROL_ORIGIN)return;
  const message=event.data||{};
  if(message.channel!==CONTROL_CHANNEL || message.channelNonce!==ensureControlNonce())return;
  if(message.type==='READY' && !CONTROL_WINDOW) CONTROL_WINDOW=event.source;
  if(event.source!==CONTROL_WINDOW)return;
  const status=document.getElementById('operatorStatus');
  const connect=document.getElementById('connectOperatorBtn');
  if(message.type==='READY'){
    setOperatorControls(true);
    connect.hidden=true;
    if(RELAY_REQUESTS.size===0){
      status.textContent='Operator ready';
    }
    return;
  }
  const pending=RELAY_REQUESTS.get(message.requestId);
  if(!pending)return;
  if(message.type==='ACK'){
    pending.button.textContent='✓ REQUESTED';
    status.textContent=`Task ${message.payload.task_id} · ${message.payload.status || 'REQUESTED'}`;
  }else if(message.type==='TASK'){
    status.textContent=operationDetail(message.task||{});
    const terminal=new Set(['COMPLETED','COMPLETED_WITH_WARNINGS','FAILED','BLOCKED_BY_OVERLAP','DEFERRED_BY_DAILY_BACKBONE','DEFERRED_BY_MARKET_PRIORITY']);
    if(terminal.has(message.task?.status)){
      const succeeded=message.task.status==='COMPLETED' || message.task.status==='COMPLETED_WITH_WARNINGS';
      if(succeeded){
        Promise.resolve(loadData()).then(()=>pending.lifecycle.onSuccess?.(message.task));
      }else{
        pending.lifecycle.onError?.(message.task?.error || message.task?.status || 'Task failed');
      }
      RELAY_REQUESTS.delete(message.requestId);
      setTimeout(()=>{pending.button.textContent=pending.old;pending.button.disabled=false},2500);
    }
  }else if(message.type==='SESSION_EXPIRED'){
    pending.button.textContent=pending.old;
    RELAY_REQUESTS.delete(message.requestId);
    setOperatorControls(false);
    connect.hidden=false;
    connect.disabled=false;
    status.textContent='Operator session expired · reconnect required';
    pending.lifecycle.onError?.(message.message || 'Operator session expired');
    CONTROL_WINDOW=null;
  }else if(message.type==='ERROR'){
    pending.button.textContent='⚠ REQUEST FAILED';
    status.textContent=`Request failed · ${message.message}`;
    RELAY_REQUESTS.delete(message.requestId);
    pending.lifecycle.onError?.(message.message || 'Request failed');
    setTimeout(()=>{pending.button.textContent=pending.old;pending.button.disabled=false},2500);
  }
});

function requestOperation(action, button, runningLabel, payload=null, lifecycle={}){
  const old = button.textContent;
  button.disabled = true;
  button.textContent = runningLabel;
  const status = document.getElementById('operatorStatus');
  status.textContent = 'Submitting authenticated request…';
  try{requestViaRelay(action,button,old,payload,lifecycle)}catch(err){
    button.textContent='⚠ REQUEST FAILED';
    status.textContent = `Request failed · ${err.message}`;
    lifecycle.onError?.(err.message);
    setTimeout(()=>{button.textContent=old;button.disabled=false},2500);
  }
}

function operationDetail(task){
  const parts=[`Task ${task.task_id}`,task.status];
  if(task.credits_consumed != null) parts.push(`${task.credits_consumed} credits`);
  if(task.provider_result) parts.push(String(task.provider_result));
  if(task.publication_result) parts.push(String(task.publication_result));
  if(task.action==='massey'){
    if(task.massey_status) parts.push(`Massey ${String(task.massey_status).replaceAll('_',' ')}`);
    if(task.massey_changed === true) parts.push('UPDATED');
    if(task.massey_changed === false) parts.push('NO CHANGE');
    if(task.ratings_triggered) parts.push(`Ratings ${task.ratings_status || 'triggered'}`);
  }
  if(task.error) parts.push(String(task.error));
  return parts.filter(Boolean).join(' · ');
}

function detectOperator(){
  const status=document.getElementById('operatorStatus');
  const connect=document.getElementById('connectOperatorBtn');
  if(!CONTROL_BASE_URL){status.textContent='Operator authentication unavailable';return}
  setOperatorControls(false);
  connect.hidden=false;
  connect.disabled=false;
  ensureControlNonce();
  status.textContent='Reconnecting operator session…';
  setTimeout(()=>{
    if(!CONTROL_WINDOW){status.textContent='Connect authenticated operator session';connect.hidden=false}
  },2000);
}

function currentOperatorModel(){
  const game=(MATRIX?.games || []).find(g=>g?.operator_model);
  return game?.operator_model || {
    mode:'AUTO',
    spread_sources:['SP+','FPI','TeamRankings','DRatings'],
    total_sources:['SP+','Massey Dual','DRatings Total']
  };
}

function selectedManualSources(selector){
  return Array.from(document.querySelectorAll(selector))
    .filter(input=>input.checked)
    .map(input=>input.value);
}

function setManualCheckboxes(selector,selected){
  const wanted=new Set(selected || []);
  document.querySelectorAll(selector).forEach(input=>{
    input.checked=wanted.has(input.value);
  });
}

function syncModelModeControls(){
  const config=currentOperatorModel();
  const mode=String(config.mode || 'AUTO').toUpperCase();
  const auto=document.getElementById('modelAutoBtn');
  const manual=document.getElementById('modelManualBtn');
  const panel=document.getElementById('manualSourcePanel');

  if(auto) auto.classList.toggle('active',mode==='AUTO');
  if(manual) manual.classList.toggle('active',mode==='MANUAL');

  if(config.spread_sources){
    setManualCheckboxes('.manual-spread-source',config.spread_sources);
  }

  if(config.total_sources){
    setManualCheckboxes('.manual-total-source',config.total_sources);
  }

  // Mode reconciliation must not open the editor. The active MANUAL button and
  // the editor's disclosure state are separate: refreshes/reloads reconcile the
  // former while only an explicit MANUAL click opens the latter.
  if(panel && mode==='AUTO') panel.hidden=true;
}

function submitModelOverride(mode,button){
  const spread=selectedManualSources('.manual-spread-source');
  const total=selectedManualSources('.manual-total-source');
  const closeManualPanelOnSuccess=mode==='MANUAL' && button?.id==='manualApplyBtn';

  if(mode==='MANUAL' && spread.length===0 && total.length===0){
    document.getElementById('manualSourceStatus').textContent='Select at least one source';
    return;
  }

  const payload={
    mode,
    spread_sources:spread,
    total_sources:total
  };

  const panel=document.getElementById('manualSourcePanel');
  const persistedMode=String(currentOperatorModel().mode || 'AUTO').toUpperCase();
  const auto=document.getElementById('modelAutoBtn');
  const manual=document.getElementById('modelManualBtn');
  const status=document.getElementById('manualSourceStatus');

  if(auto) auto.classList.toggle('active',mode==='AUTO');
  if(manual) manual.classList.toggle('active',mode==='MANUAL');
  if(panel) panel.hidden=mode!=='MANUAL';
  if(status) status.textContent=mode==='MANUAL' ? 'Applying selected sources…' : 'Switching to automatic model…';

  requestOperation(
    'model-override',
    button,
    mode==='AUTO' ? 'AUTO…' : 'APPLYING…',
    payload,
    {
      onSuccess:()=>{
        if(status) status.textContent=mode==='MANUAL' ? 'Manual mode active · equal-weight selected sources' : 'Automatic model active';
        if(panel && closeManualPanelOnSuccess) panel.hidden=true;
      },
      onError:error=>{
        if(auto) auto.classList.toggle('active',persistedMode==='AUTO');
        if(manual) manual.classList.toggle('active',persistedMode==='MANUAL');
        if(panel) panel.hidden=mode==='MANUAL' ? false : persistedMode!=='MANUAL';
        if(status) status.textContent=`Mode unchanged · ${error}`;
      }
    }
  );
}

document.getElementById('modelAutoBtn').addEventListener('click',e=>{
  document.getElementById('manualSourcePanel').hidden=true;
  submitModelOverride('AUTO',e.currentTarget);
});

document.getElementById('modelManualBtn').addEventListener('click',()=>{
  document.getElementById('manualSourcePanel').hidden=false;
  document.getElementById('manualSourceStatus').textContent='Select sources, then apply manual mode';
});

document.getElementById('manualCancelBtn').addEventListener('click',()=>{
  const config=currentOperatorModel();

  setManualCheckboxes(
    '.manual-spread-source',
    config.spread_sources || []
  );

  setManualCheckboxes(
    '.manual-total-source',
    config.total_sources || []
  );

  document.getElementById('manualSourcePanel').hidden=true;
});

document.getElementById('manualApplyBtn').addEventListener('click',e=>{
  submitModelOverride('MANUAL',e.currentTarget);
});

document.getElementById('connectOperatorBtn').addEventListener('click',connectOperator);

document.getElementById('acquireBtn').addEventListener(
  'click',
  async ()=>{
    const btn = document.getElementById('acquireBtn');
    if(!window.confirm('Acquire a fresh spreads + totals market snapshot? Expected cost: 2 Odds API credits.')) return;
    requestOperation('market', btn, '⚡ REQUESTING MARKET…');
  }
);

document.getElementById('ratingsBtn').addEventListener('click', e=>requestOperation('ratings',e.currentTarget,'↻ REQUESTING RATINGS…'));
document.getElementById('postgameBtn').addEventListener('click', e=>requestOperation('postgame',e.currentTarget,'↻ REQUESTING POSTGAME…'));

let LAST_BUILD_ID = null;
async function pollPublishedVersion(){
  try{
    const response = await fetch(`${LIVE_VERSION_URL}?version=${Date.now()}`,{cache:'no-store'});
    if(!response.ok) return;
    const live = await response.json();
    const version = [live.refresh_id,live.matrix_built_at,live.activity_built_at,live.activity_event_count,live.scoreboard_pulled_at,live.schedule_built_at].join('|');
    if(LAST_BUILD_ID === null){LAST_BUILD_ID=version;return}
    if(version && version !== LAST_BUILD_ID){LAST_BUILD_ID=version;await loadData()}
  }catch(_err){ /* preserve the last valid rendered state */ }
}
setInterval(pollPublishedVersion, VERSION_POLL_MS);
setInterval(()=>{
  updateMatrixRecencyMarkers();
  refreshRecentChangeHighlights();
}, 30000);
detectOperator();

loadData().catch(err=>{
  console.error(err);

  document.getElementById('matrixBody').innerHTML = `
    <tr>
      <td colspan="11" class="red">
        Could not load War Room data: ${esc(err.message)}
      </td>
    </tr>
  `;
  const mobile=document.getElementById('mobileMatrix');
  if(mobile) mobile.innerHTML=`<div class="red">Could not load War Room data: ${esc(err.message)}</div>`;
});
</script>

</body>
</html>
'''

HTML = HTML.replace("__CONTROL_BASE_URL__", json.dumps(CONTROL_BASE_URL))
HTML = HTML.replace("__VERSION_POLL_MS__", str(POLL_SECONDS * 1000))
HTML = HTML.replace("__TEAM_ABBREVIATIONS__", json.dumps(TEAM_ABBREVIATIONS, sort_keys=True))
OUT.write_text(HTML)
print("wrote:", OUT)
