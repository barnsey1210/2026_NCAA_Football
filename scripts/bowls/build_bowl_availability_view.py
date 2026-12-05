#!/usr/bin/env python3
"""Validate and publish bowl opt-out/availability records without guessing."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data/canonical/bowl_player_availability_2026.json"
OUT = ROOT / "data/site/bowl_player_availability_2026.json"
ALLOWED = {"CONFIRMED_OUT", "EXPECTED_OUT", "QUESTIONABLE", "AVAILABLE", "RETURNED"}


def main() -> None:
    payload = json.loads(SOURCE.read_text(encoding="utf-8"))
    players = []
    by_team = defaultdict(list)
    for row in payload.get("players", []):
        status = str(row.get("status") or "").upper()
        if status not in ALLOWED:
            raise SystemExit(f"Invalid availability status: {status}")
        if not row.get("team") or not row.get("player") or not row.get("source_url"):
            raise SystemExit("Availability rows require team, player and source_url")
        clean = {
            **row,
            "status": status,
            "spread_impact": row.get("spread_impact"),
            "total_impact": row.get("total_impact"),
        }
        players.append(clean)
        by_team[str(row["team"])].append(clean)
    output = {
        "schema_version": "bowl-player-availability-view-v1",
        "built_at": datetime.now(timezone.utc).isoformat(),
        "source_updated_at": payload.get("updated_at"),
        "checked_at": payload.get("checked_at"),
        "sources": payload.get("sources", []),
        "players": players,
        "teams": {
            team: {
                "confirmed_out": sum(x["status"] == "CONFIRMED_OUT" for x in rows),
                "expected_out": sum(x["status"] == "EXPECTED_OUT" for x in rows),
                "questionable": sum(x["status"] == "QUESTIONABLE" for x in rows),
                "spread_impact": sum(float(x.get("spread_impact") or 0) for x in rows),
                "total_impact": sum(float(x.get("total_impact") or 0) for x in rows),
                "players": rows,
            }
            for team, rows in sorted(by_team.items())
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}: {len(players)} player records")


if __name__ == "__main__":
    main()
