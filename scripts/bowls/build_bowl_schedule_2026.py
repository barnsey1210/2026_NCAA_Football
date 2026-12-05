#!/usr/bin/env python3
"""Build the canonical projected/official bowl schedule used by Command Center.

Projected rows are intentionally labeled. Official CFBD postseason rows replace
matching bowl names once assignments are published.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/canonical/bowl_schedule_2026.json"
CFBD = ROOT / "data/canonical/cfbd_schedule_2026.json"
CONFIRMED = ROOT / "data/canonical/bowl_confirmed_assignments_2026.json"

SOURCES = [
    "https://sports.yahoo.com/college-football/articles/college-football-bowl-projections-updated-090001819.html",
    "https://www.cbssports.com/college-football/bowls/predictions/",
]

# Current pre-selection projection board. This is replaced, not blended, when
# official postseason assignments become available from CFBD.
PROJECTED = [
    ("CFP First Round 5 vs 12", "2026-12-18", "Texas", "Boise State", False),
    ("CFP First Round 6 vs 11", "2026-12-18", "Tennessee", "Alabama", False),
    ("CFP First Round 7 vs 10", "2026-12-19", "Indiana", "Texas Tech", False),
    ("CFP First Round 8 vs 9", "2026-12-19", "Wake Forest", "BYU", False),
    ("Liberty Bowl", "2027-01-02", "UCF", "LSU", True),
    ("Arizona Bowl", "2027-01-02", "Wyoming", "Ohio", True),
    ("First Responder Bowl", "2027-01-02", "Cincinnati", "Michigan", True),
    ("Citrus Bowl", "2027-01-02", "Iowa", "Oklahoma", True),
    ("Texas Bowl", "2026-12-31", "Baylor", "Missouri", True),
    ("Las Vegas Bowl", "2026-12-31", "Washington", "Auburn", True),
    ("Sun Bowl", "2026-12-31", "Pittsburgh", "Oregon", True),
    ("ReliaQuest Bowl", "2026-12-31", "Ohio State", "Ole Miss", True),
    ("Music City Bowl", "2026-12-30", "Wisconsin", "Kentucky", True),
    ("Gator Bowl", "2026-12-30", "SMU", "Florida", True),
    ("Alamo Bowl", "2026-12-29", "Houston", "USC", True),
    ("Pop-Tarts Bowl", "2026-12-29", "Louisville", "Oklahoma State", True),
    ("Birmingham Bowl", "2026-12-29", "South Carolina", "South Florida", True),
    ("Holiday Bowl", "2026-12-28", "Clemson", "UCLA", True),
    ("Military Bowl", "2026-12-28", "North Carolina", "UTSA", True),
    ("Cactus Bowl", "2026-12-26", "Iowa State", "Penn State", True),
    ("68 Ventures Bowl", "2026-12-26", "Jacksonville State", "Miami-OH", True),
    ("Duke's Mayo Bowl", "2026-12-26", "Virginia", "Minnesota", True),
    ("Fenway Bowl", "2026-12-26", "Virginia Tech", "Memphis", True),
    ("Pinstripe Bowl", "2026-12-26", "Duke", "Nebraska", True),
    ("Hawaii Bowl", "2026-12-24", "Air Force", "Oregon State", True),
    ("New Mexico Bowl", "2026-12-24", "UNLV", "Tulsa", True),
    ("Frisco Bowl", "2026-12-23", "North Texas", "New Mexico", True),
    ("Poinsettia Bowl", "2026-12-23", "Arizona", "San Diego State", True),
    ("Armed Forces Bowl", "2026-12-23", "Northwestern", "Army", True),
    ("New Orleans Bowl", "2026-12-23", "Liberty", "Louisiana Tech", True),
    ("Independence Bowl", "2026-12-22", "Arizona State", "Illinois", True),
    ("Cure Bowl", "2026-12-22", "Middle Tennessee", "Georgia Southern", True),
    ("Puerto Rico Bowl", "2026-12-22", "Buffalo", "South Alabama", True),
    ("Idaho Potato Bowl", "2026-12-21", "Toledo", "North Dakota State", True),
    ("Myrtle Beach Bowl", "2026-12-21", "Louisiana", "Connecticut", True),
    ("Gasparilla Bowl", "2026-12-18", "Florida Atlantic", "Western Michigan", True),
    ("Boca Raton Bowl", "2026-12-18", "East Carolina", "James Madison", True),
    ("San Juan Bowl", "2026-12-16", "Stanford", "Appalachian State", True),
    ("Frisco Classic", "2026-12-15", "Tulane", "Texas State", True),
    ("Salute to Veterans Bowl", "2026-12-15", "Central Michigan", "Marshall", True),
]


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def official_rows() -> list[dict]:
    rows = []
    if CFBD.is_file():
        payload = json.loads(CFBD.read_text(encoding="utf-8"))
        rows.extend([
        {
            "game_id": f"cfbd-{row['cfbd_game_id']}",
            "season": 2026,
            "week": 99,
            "date": row.get("date"),
            "kickoff_time": row.get("start_date"),
            "away_team": row.get("away_team"),
            "home_team": row.get("home_team"),
            "neutral_site": bool(row.get("neutral_site")),
            "bowl_name": row.get("notes") or "Postseason",
            "assignment_status": "OFFICIAL",
            "source": "CollegeFootballData postseason schedule",
        }
        for row in payload.get("games", [])
        if str(row.get("season_type") or "").lower() == "postseason"
        and row.get("away_team") and row.get("home_team")
        ])
    if CONFIRMED.is_file():
        payload = json.loads(CONFIRMED.read_text(encoding="utf-8"))
        rows.extend(payload.get("games", []))
    deduped = {}
    for row in rows:
        matchup = tuple(sorted((str(row.get("away_team")), str(row.get("home_team")))))
        deduped[matchup] = row
    return list(deduped.values())


def projected_rows() -> list[dict]:
    return [
        {
            "game_id": f"bowl-2026-{slug(name)}",
            "season": 2026,
            "week": 99,
            "date": date,
            "kickoff_time": None,
            "away_team": away,
            "home_team": home,
            "neutral_site": neutral,
            "bowl_name": name,
            "assignment_status": "PROJECTED",
            "source": "CBS Sports bowl projections",
        }
        for name, date, away, home, neutral in PROJECTED
    ]


def merge_assignments(projected: list[dict], official: list[dict]) -> list[dict]:
    """Let each confirmed assignment replace conflicting projections."""
    confirmed_bowls = {slug(row.get("bowl_name") or "") for row in official}
    confirmed_teams = {
        team
        for row in official
        for team in (row.get("away_team"), row.get("home_team"))
        if team
    }
    remaining = [
        row for row in projected
        if not any(
            slug(row.get("bowl_name") or "") == name
            or name.endswith("-" + slug(row.get("bowl_name") or ""))
            for name in confirmed_bowls
        )
        and row.get("away_team") not in confirmed_teams
        and row.get("home_team") not in confirmed_teams
    ]
    return remaining + official


def main() -> None:
    official = official_rows()
    games = merge_assignments(projected_rows(), official)
    statuses = {row["assignment_status"] for row in games}
    board_status = "MIXED" if len(statuses) > 1 else next(iter(statuses))
    payload = {
        "schema_version": "bowl-schedule-2026-v1",
        "built_at": datetime.now(timezone.utc).isoformat(),
        "week_key": 99,
        "week_label": "Bowls",
        "board_status": board_status,
        "sources": SOURCES + ([str(CONFIRMED.relative_to(ROOT))] if CONFIRMED.is_file() else []),
        "games": sorted(games, key=lambda row: (row.get("date") or "", row["bowl_name"])),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}: {len(games)} {board_status.lower()} games")


if __name__ == "__main__":
    main()
