#!/usr/bin/env python3
"""Pull the current CFBD inputs used by the public matchup-analysis cards."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASE = "https://api.collegefootballdata.com"
DEFAULT_OUT = ROOT / "data/canonical/cfbd_matchup_analysis_sources_2026"
ENDPOINTS = {
    "wepa_team_season_2026.json": "/wepa/team/season",
    "advanced_season_2026_fbs.json": "/stats/season/advanced",
    "core_ratings_2026.json": "/ratings/core",
    "wepa_players_passing_2026.json": "/wepa/players/passing",
    "wepa_players_rushing_2026.json": "/wepa/players/rushing",
    "wepa_players_kicking_2026.json": "/wepa/players/kicking",
}
MINIMUM_ROWS = {
    "wepa_team_season_2026.json": 130,
    "advanced_season_2026_fbs.json": 130,
    "core_ratings_2026.json": 130,
    "wepa_players_passing_2026.json": 150,
    "wepa_players_rushing_2026.json": 300,
    "wepa_players_kicking_2026.json": 100,
}


def get(endpoint: str, year: int, key: str):
    url = BASE + endpoint + "?" + urllib.parse.urlencode({"year": year})
    request = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)


def atomic_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as handle:
        json.dump(payload, handle, separators=(",", ":"))
        handle.write("\n")
        temporary = Path(handle.name)
    temporary.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--through-week", type=int, default=13)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    key = os.environ.get("CFBD_API_KEY", "").strip()
    if not key:
        raise SystemExit("Missing CFBD_API_KEY")

    accepted = {}
    for filename, endpoint in ENDPOINTS.items():
        rows = get(endpoint, args.year, key)
        if not isinstance(rows, list) or len(rows) < MINIMUM_ROWS[filename]:
            raise SystemExit(f"Coverage gate failed for {endpoint}: {len(rows) if isinstance(rows, list) else 'not-list'} rows")
        if filename == "core_ratings_2026.json":
            weeks = {row.get("throughWeek") for row in rows}
            if args.through_week not in weeks:
                raise SystemExit(f"CORE snapshot does not include Week {args.through_week}: {sorted(weeks)}")
        atomic_json(args.output_dir / "related" / filename, rows)
        accepted[endpoint] = len(rows)

    manifest = {
        "schema_version": "cfbd-matchup-analysis-sources-v1",
        "season": args.year,
        "through_week": args.through_week,
        "accepted_at": datetime.now(timezone.utc).isoformat(),
        "source": "CollegeFootballData API",
        "coverage": accepted,
    }
    atomic_json(args.output_dir / "manifest.json", manifest)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
