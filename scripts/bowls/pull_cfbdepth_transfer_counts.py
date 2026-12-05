#!/usr/bin/env python3
"""Pull public CFBDepth portal counts for teams on the current bowl board.

Detailed player ratings are membership-protected and are never scraped here.
The schema accepts licensed player rows later without changing Command Center.
"""
from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
BOWLS = ROOT / "data/canonical/bowl_schedule_2026.json"
OUT = ROOT / "data/canonical/cfbdepth_bowl_transfer_portal_2026.json"
MEMBER_PLAYERS = ROOT / "data/canonical/cfbdepth_member_portal_players_2026.json"
BASE = "https://cfbdepth.com"
DIRECTORY = BASE + "/transfer-portal"


def get(url: str) -> str:
    request = Request(url, headers={"User-Agent": "NCAAF-War-Room/1.0"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def directory() -> dict[str, str]:
    text = get(DIRECTORY)
    pairs = re.findall(r'<a href="/([^"/]+)/transfer-portal">([^<]+?) transfer portal</a>', text)
    return {html.unescape(name).strip(): slug for slug, name in pairs}


def summary(slug: str) -> dict:
    url = f"{BASE}/{slug}/transfer-portal"
    text = get(url)
    match = re.search(
        r'<script id="cfb-portal-public-summary" type="application/json">(.*?)</script>',
        text,
        re.S,
    )
    if not match:
        raise ValueError(f"No public portal summary at {url}")
    row = json.loads(html.unescape(match.group(1)))
    return {
        "incoming": int(row.get("incoming") or 0),
        "outgoing": int(row.get("outgoing") or 0),
        "outgoing_available": int(row.get("available") or 0),
        "source_date": row.get("sourceDate"),
        "source_url": url,
        "players": [],
        "player_detail_status": "MEMBERSHIP_EXPORT_REQUIRED",
    }


def main() -> None:
    board = json.loads(BOWLS.read_text(encoding="utf-8"))
    teams = sorted({g[side] for g in board.get("games", []) for side in ("away_team", "home_team")})
    slugs = directory()
    aliases = {"Miami-OH": "Miami (OH)", "UCF": "UCF"}
    rows = {}
    unresolved = []
    for team in teams:
        slug = slugs.get(aliases.get(team, team))
        if not slug:
            unresolved.append(team)
            continue
        try:
            rows[team] = summary(slug)
        except Exception as exc:
            rows[team] = {"status": "UNAVAILABLE", "reason": str(exc), "players": []}
    member_payload = json.loads(MEMBER_PLAYERS.read_text()) if MEMBER_PLAYERS.is_file() else {}
    for player in member_payload.get("players", []):
        team = str(player.get("team") or "")
        if team in rows:
            rows[team].setdefault("players", []).append(player)
    for row in rows.values():
        row["players"] = sorted(row.get("players", []), key=lambda x: float(x.get("rating") or 0), reverse=True)
        if row["players"]:
            row["player_detail_status"] = "MEMBER_SESSION_CAPTURED"
            row["player_data_updated_at"] = member_payload.get("source_updated_display")
    payload = {
        "schema_version": "cfbdepth-bowl-transfer-portal-v1",
        "pulled_at": datetime.now(timezone.utc).isoformat(),
        "source": "CFBDepth public team portal summaries",
        "source_url": DIRECTORY,
        "coverage": {"requested": len(teams), "available": sum("source_url" in x for x in rows.values()), "unresolved": unresolved},
        "teams": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}: {payload['coverage']}")


if __name__ == "__main__":
    main()
