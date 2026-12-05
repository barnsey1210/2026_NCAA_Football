from __future__ import annotations

import json
from pathlib import Path


POSTSEASON_WEEK = 99


def load_bowl_games(path: Path) -> list[dict]:
    """Return matchup-defined bowl games from the canonical bowl artifact."""
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    rows = payload.get("games", []) if isinstance(payload, dict) else []
    return [
        {
            **row,
            "season": int(row.get("season") or 2026),
            "week": POSTSEASON_WEEK,
            "neutral_site": bool(row.get("neutral_site", True)),
        }
        for row in rows
        if row.get("game_id") and row.get("away_team") and row.get("home_team")
    ]


def merge_bowl_games(games: list[dict], bowl_path: Path) -> list[dict]:
    """Merge postseason games by game id, with the bowl artifact authoritative."""
    merged = {str(row.get("game_id")): dict(row) for row in games if row.get("game_id")}
    for row in load_bowl_games(bowl_path):
        merged[str(row["game_id"])] = row
    return list(merged.values())
