#!/usr/bin/env python3
"""Build the compact 2026 performance view from immutable v2 evidence."""
from __future__ import annotations

import json
import math
import hashlib
import tempfile
import fcntl
import os
import resource
import time
from contextlib import contextmanager
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / "data/model_tracking/v2"
OUT = ROOT / "data/site/model_performance_view.json"
PROJECTION_CONTRACT = ROOT / "data/site/current_game_projection_contract.json"
PRESEASON_DB = ROOT / "data/snapshots/preseason/preseason_db.json"
MATCHUP_LINE_HISTORY = ROOT / "data/site/matchup_line_history.json"
RESULTS_CONTRACT = ROOT / "data/canonical/game_results_2026.json"
W0_STANDARD_SPREAD_COMPONENTS = (
    ROOT / "data/model_tracking/reconstructed/"
    "week0_standard_spread_component_snapshots_2026.json"
)
PREDICTIONTRACKER_REFERENCE = ROOT / "data/model_tracking/predictiontracker_reference_2026.json"
RESOURCE_STATUS = ROOT / "data/control/model_performance_resource_usage.json"
RESOURCE_LOCK_ROOT = Path(os.environ.get(
    "NCAA_AUTOMATION_STATE_ROOT",
    Path.home() / ".local/state/ncaa_automation",
))

SCORE_PRIORITY = {
    "settlement_v4_frozen_close": 4,
    "settlement_v3_official_checkpoint": 3,
}


def peak_rss_bytes():
    value=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return value if value>10_000_000 else value*1024


@contextmanager
def resource_guard(timeout_seconds=1800):
    RESOURCE_LOCK_ROOT.mkdir(parents=True,exist_ok=True);RESOURCE_STATUS.parent.mkdir(parents=True,exist_ok=True)
    started=time.monotonic();started_at=datetime.now(timezone.utc).isoformat();handles=[];status="COMPLETED";waited=0.0
    try:
        duplicate=(RESOURCE_LOCK_ROOT/"job-ncaaf_model_performance.lock").open("a+");handles.append(duplicate)
        fcntl.flock(duplicate.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        heavy=(RESOURCE_LOCK_ROOT/"heavy.lock").open("a+");handles.append(heavy)
        while True:
            try:fcntl.flock(heavy.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB);break
            except BlockingIOError:
                if time.monotonic()-started>=timeout_seconds:raise TimeoutError("cross-project heavy-job lock timed out")
                time.sleep(2);waited=time.monotonic()-started
        yield
    except Exception:
        status="FAILED";raise
    finally:
        payload={"schema_version":1,"job":"ncaaf_model_performance","status":status,"pid":os.getpid(),"started_at":started_at,"completed_at":datetime.now(timezone.utc).isoformat(),"elapsed_seconds":round(time.monotonic()-started,3),"lock_wait_seconds":round(waited,3),"peak_rss_bytes":peak_rss_bytes()}
        tmp=RESOURCE_STATUS.with_suffix(".json.tmp");tmp.write_text(json.dumps(payload,indent=2,sort_keys=True)+"\n");tmp.replace(RESOURCE_STATUS)
        for handle in reversed(handles):
            try:fcntl.flock(handle.fileno(),fcntl.LOCK_UN);handle.close()
            except OSError:pass


def iter_rows(name):
    path = STORE / name
    if not path.exists():
        return
    with path.open() as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def load(name, predicate=None):
    return [row for row in iter_rows(name) if predicate is None or predicate(row)]


def load_json(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, TypeError, ValueError):
        return default


def ledger_audit(names):
    evidence = {}
    for name in names:
        path = STORE / name
        if not path.exists():
            evidence[name] = {"status": "UNAVAILABLE", "rows": None, "sha256": None}
            continue
        digest=hashlib.sha256();rows=0
        with path.open('rb') as handle:
            for line in handle:
                digest.update(line);rows+=bool(line.strip())
        evidence[name] = {
            "status": "AVAILABLE",
            "rows": rows,
            "sha256": digest.hexdigest(),
        }
    return {"status": "AVAILABLE" if any(v["status"] == "AVAILABLE" for v in evidence.values()) else "UNAVAILABLE", "ledgers": evidence}


def omission_reasons(*, schedule_n, projection_n, captured_n, settled_n,
                     market_n, period, checkpoint, model_id, market_type):
    reasons = {}
    historical = period in {"W0", "W1"}
    known_uncaptured_history = historical and projection_n == 0 and captured_n == 0 and (
        model_id.startswith("standard_")
        or model_id.startswith("dratings_")
        or market_type == "total"
    )
    if known_uncaptured_history and schedule_n:
        reasons["model_projection_not_historically_captured"] = schedule_n
    elif historical and projection_n == 0 and schedule_n:
        reasons["not_projection_eligible"] = schedule_n
    elif projection_n < schedule_n:
        reasons["model_source_missing"] = schedule_n - projection_n
    if projection_n and captured_n < projection_n and not known_uncaptured_history:
        reasons["market_checkpoint_missing"] = projection_n - captured_n
    if checkpoint == "CLOSE" and historical and captured_n == 0:
        reasons["close_capture_not_active"] = schedule_n
    if captured_n > settled_n:
        reasons["settlement_pending"] = captured_n - settled_n
    if market_n < captured_n:
        reasons["no_valid_pre_checkpoint_market"] = captured_n - market_n
    if model_id.startswith("standard_") and projection_n < schedule_n and not historical:
        reasons["component_incomplete"] = schedule_n - projection_n
    return reasons


def coverage_metrics(rows, *, accuracy_rows=None, opener_clv_rows=None, checkpoint,
                     schedule_n, projection_n, captured_rows, model_id,
                     market_type, period):
    accuracy_rows = rows if accuracy_rows is None else accuracy_rows
    if opener_clv_rows is None:
        opener_clv_rows = [
            {"clv_vs_open": row.get("clv")}
            for row in rows
            if row.get("clv") is not None
        ]
    wins = sum(row.get("result") == 1 for row in rows)
    losses = sum(row.get("result") == -1 for row in rows)
    pushes = sum(row.get("result") == 0 for row in rows)
    ae = [float(row["absolute_error"]) for row in accuracy_rows if row.get("absolute_error") is not None]
    signed = [float(row["signed_error"]) for row in accuracy_rows if row.get("signed_error") is not None]
    squared = [float(row["squared_error"]) for row in accuracy_rows if row.get("squared_error") is not None]
    clv = [
        float(row["clv_vs_open"])
        for row in opener_clv_rows
        if row.get("clv_vs_open") is not None
    ]
    su_wins = su_losses = 0
    if market_type == "spread":
        for row in accuracy_rows:
            try:
                projection = float(row["projection"])
                actual = float(row["actual"])
            except (KeyError, TypeError, ValueError):
                continue
            if projection == 0 or actual == 0:
                continue
            if (projection > 0) == (actual > 0):
                su_wins += 1
            else:
                su_losses += 1
    captured_n = len({row.get("checkpoint_id") or row.get("checkpoint_observation_id") for row in captured_rows})
    market_n = len({row.get("checkpoint_id") or row.get("checkpoint_observation_id") for row in captured_rows if row.get("market_line") is not None or row.get("market_observation_id")})
    settled_n = len(rows)
    primary_n = wins + losses + pushes
    provenance_rows = captured_rows
    market_books = sorted({str(row.get("market_book")) for row in provenance_rows if row.get("market_book")})
    market_sources = sorted({str(row.get("market_source")) for row in provenance_rows if row.get("market_source")})
    target_times = sorted({str(row.get("checkpoint_at")) for row in provenance_rows if row.get("checkpoint_at")})
    return {
        "games": len(accuracy_rows), "record": f"{wins}-{losses}-{pushes}",
        "wins": wins, "losses": losses, "pushes": pushes,
        "su_record": f"{su_wins}-{su_losses}" if market_type == "spread" else None,
        "su_wins": su_wins if market_type == "spread" else None,
        "su_losses": su_losses if market_type == "spread" else None,
        "su_pct": (
            su_wins / (su_wins + su_losses)
            if market_type == "spread" and su_wins + su_losses else None
        ),
        "schedule_eligible_n": schedule_n, "projection_eligible_n": projection_n,
        "prediction_n": projection_n, "settled_prediction_n": len(accuracy_rows),
        "market_n": market_n, "market_eligible_n": market_n, "captured_n": captured_n,
        "settled_n": settled_n,
        "ats_n": wins + losses if market_type == "spread" else None,
        "ou_n": wins + losses if market_type == "total" else None,
        "roi_n": settled_n, "mae_n": len(ae), "rmse_n": len(squared),
        "bias_n": len(signed), "clv_n": len(clv),
        "ats_or_ou_pct": wins / (wins + losses) if wins + losses else None,
        "roi": sum(float(row.get("profit") or 0) for row in rows) / settled_n if settled_n else None,
        "mae": sum(ae) / len(ae) if ae else None,
        "bias": sum(signed) / len(signed) if signed else None,
        "rmse": math.sqrt(sum(squared) / len(squared)) if squared else None,
        "average_point_clv": sum(clv) / len(clv) if clv else None,
        "average_clv_vs_open": sum(clv) / len(clv) if clv else None,
        "median_clv": median(clv),
        "positive_clv": sum(value > 0 for value in clv),
        "positive_clv_pct": sum(value > 0 for value in clv) / len(clv) if clv else None,
        "beat_close_pct": None,
        "omission_reasons": omission_reasons(schedule_n=schedule_n, projection_n=projection_n, captured_n=captured_n, settled_n=settled_n, market_n=market_n, period=period, checkpoint=checkpoint, model_id=model_id, market_type=market_type),
        "provenance": {
            "checkpoint": checkpoint,
            "checkpoint_target_timestamps": target_times,
            "market_timestamp_semantics": "EXACT_FROZEN_CLOSE" if checkpoint == "CLOSE" else "LATEST_VALID_AT_OR_BEFORE_TARGET",
            "opener_timestamp_semantics": "EARLIEST_ACCEPTED_CANONICAL_LINE_HISTORY",
            "market_books": market_books,
            "market_sources": market_sources,
            "evidence_status": "AVAILABLE" if provenance_rows else "UNAVAILABLE",
        },
    }


def canonical_openers(line_history):
    """Select the earliest accepted canonical spread/total line per game."""
    output = {}
    for game_id, rows in line_history.items():
        if not isinstance(rows, list):
            continue
        game = {}
        for market_type, explicit_field, observed_field, update_field in (
            ("spread", "market_spread_open_home", "market_spread_home", "market_spread_last_update"),
            ("total", "market_total_open", "market_total", "market_total_last_update"),
        ):
            candidates = []
            for row in rows:
                raw = row.get(explicit_field)
                explicit = raw is not None
                if raw is None:
                    raw = row.get(observed_field)
                stamp = row.get(update_field) or row.get("snapshot_ts") or row.get("snapshot_date")
                try:
                    line = float(raw)
                except (TypeError, ValueError):
                    continue
                if not stamp:
                    continue
                try:
                    parsed = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                    sort_key = parsed.astimezone(timezone.utc).timestamp()
                except (TypeError, ValueError):
                    continue
                candidates.append((sort_key, str(stamp), row, line, explicit))
            if candidates:
                _, stamp, row, line, explicit = min(candidates, key=lambda item: item[0])
                game[market_type] = {
                    "line": line,
                    "observed_at": stamp,
                    "book": row.get("market_spread_book" if market_type == "spread" else "market_total_book"),
                    "source": row.get("source") or row.get("market_line_source"),
                    "authority": "PROVIDER_OPEN" if explicit else "FIRST_TRACKED_ACCEPTED",
                }
        if game:
            output[str(game_id)] = game
    return output


def checkpoint_clv_vs_open(
    captured_rows,
    predictions_by_id,
    openers,
    market_type,
    legacy_markets_by_id=None,
):
    """Measure opener-to-checkpoint movement in the model-selected direction."""
    legacy_markets_by_id = legacy_markets_by_id or {}
    comparisons = []
    for checkpoint in captured_rows:
        prediction = predictions_by_id.get(str(checkpoint.get("prediction_observation_id")))

        market_observation_id = str(
            checkpoint.get("market_observation_id") or ""
        )
        legacy_market = legacy_markets_by_id.get(market_observation_id)

        if legacy_market:
            checkpoint_side = checkpoint.get("bet_side")
            market_side = legacy_market.get("side")

            if (
                checkpoint_side in {"home", "away", "over", "under"}
                and market_side in {"home", "away", "over", "under"}
                and checkpoint_side != market_side
            ):
                continue

        opener = openers.get(str(checkpoint.get("canonical_game_id")), {}).get(market_type)
        if not prediction or not opener or checkpoint.get("market_line") is None:
            continue
        try:
            projection = float(prediction["projection"])
            opener_line = float(opener["line"])
            checkpoint_line = float(checkpoint["market_line"])
        except (KeyError, TypeError, ValueError):
            continue
        side = checkpoint.get("bet_side")
        if market_type == "spread":
            selected_side = "home" if projection + opener_line >= 0 else "away"
            if side not in {"home", "away"}:
                continue
            checkpoint_home = checkpoint_line if side == "home" else -checkpoint_line
            checkpoint_selected = checkpoint_home if selected_side == "home" else -checkpoint_home
            opener_selected = opener_line if selected_side == "home" else -opener_line
            clv = opener_selected - checkpoint_selected
        else:
            selected_side = "over" if projection >= opener_line else "under"
            if side not in {"over", "under"}:
                continue
            clv = checkpoint_line - opener_line if selected_side == "over" else opener_line - checkpoint_line
        comparisons.append({
            "canonical_game_id": checkpoint.get("canonical_game_id"),
            "clv_vs_open": clv,
            "opener": opener,
            "checkpoint_id": checkpoint.get("checkpoint_id"),
        })
    return comparisons


def reconstructed_w0_standard_spread_scores(schedule_games, results_payload):
    """Score only commit-proven, pre-kickoff Week 0 Standard components."""
    artifact = load_json(W0_STANDARD_SPREAD_COMPONENTS, {})
    if artifact.get("schema_version") != "reconstructed-standard-spread-component-snapshots-v1":
        return [], []
    schedule = {str(row.get("game_id")): row for row in schedule_games}
    results = {
        str(row.get("game_id")): row
        for row in results_payload.get("games", [])
        if row.get("completed") is True
    }
    predictions = []
    scores = []
    required = {"SP+", "FPI", "TeamRankings", "DRatings"}
    for row in artifact.get("games", []):
        game_id = str(row.get("game_id") or "")
        game = schedule.get(game_id)
        result = results.get(game_id)
        values = row.get("component_values") or {}
        if not game or not result or set(values) != required:
            continue
        try:
            commit_at = datetime.fromisoformat(str(row["source_commit_timestamp"]).replace("Z", "+00:00"))
            kickoff_at = datetime.fromisoformat(str(result["start_date"]).replace("Z", "+00:00"))
            projection = sum(float(values[key]) for key in required) / 4
            actual = float(result["home_margin_actual"])
        except (KeyError, TypeError, ValueError):
            continue
        if commit_at >= kickoff_at:
            continue
        observation_id = f"reconstructed-w0-standard-spread-{game_id}"
        predictions.append({
            "observation_id": observation_id,
            "canonical_game_id": game_id,
            "model_id": "standard_spread_4src_equal_v1",
            "model_version": "v1",
            "market_type": "spread",
            "week": 0,
            "projection": projection,
            "observed_at": row.get("observed_at"),
            "availability_status": "AVAILABLE",
            "formula_version": "standard_spread_4src_equal_v1",
            "provenance_flags": ["RECONSTRUCTED_FROM_PREKICKOFF_COMPONENT_SNAPSHOTS"],
        })
        error = projection - actual
        scores.append({
            "prediction_score_id": f"reconstructed-w0-standard-spread-score-{game_id}",
            "prediction_observation_id": observation_id,
            "canonical_game_id": game_id,
            "model_id": "standard_spread_4src_equal_v1",
            "model_version": "v1",
            "market_type": "spread",
            "week": 0,
            "projection": projection,
            "actual": actual,
            "absolute_error": abs(error),
            "signed_error": error,
            "squared_error": error * error,
            "scoring_version": "reconstructed_prediction_accuracy_v1",
            "frozen_at": row.get("observed_at"),
        })
    return predictions, scores


def atomic(payload):
    OUT.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        "w",
        dir=OUT.parent,
        delete=False,
        encoding="utf-8",
    ) as handle:
        json.dump(
            payload,
            handle,
            separators=(",", ":"),
            allow_nan=False,
        )
        handle.write("\n")
        temp = Path(handle.name)

    temp.replace(OUT)


def median(values):
    if not values:
        return None

    values = sorted(values)
    n = len(values)

    if n % 2:
        return values[n // 2]

    return (
        values[n // 2 - 1]
        + values[n // 2]
    ) / 2


def authoritative_scores(scores_all):
    selected = {}

    for row in scores_all:
        key = (
            row.get("checkpoint_observation_id")
            or row.get("score_id")
        )

        priority = SCORE_PRIORITY.get(
            row.get("scoring_version"),
            0,
        )

        current = selected.get(key)

        if current is None:
            selected[key] = row
            continue

        current_priority = SCORE_PRIORITY.get(
            current.get("scoring_version"),
            0,
        )

        if priority > current_priority:
            selected[key] = row

    return list(selected.values())


def authoritative_prediction_scores(rows):
    selected = {}
    for row in rows:
        key = (
            row.get("canonical_game_id"), row.get("model_id"),
            row.get("model_version"), row.get("market_type"),
        )
        prior = selected.get(key)
        if prior is None or str(row.get("frozen_at") or "") > str(prior.get("frozen_at") or ""):
            selected[key] = row
    return list(selected.values())



def normalized_decisions(allowed_game_ids=None):
    states = {
        row["decision_state_id"]: row
        for row in load("decision_states.jsonl",lambda row:allowed_game_ids is None or str(row.get("canonical_game_id")) in allowed_game_ids)
    }

    confirmations = load(
        "decision_confirmations.jsonl"
    )

    rows = []

    for confirmation in confirmations:
        state = states.get(
            confirmation.get("decision_state_id")
        )

        if state is None:
            continue

        rows.append({
            **state,
            "decision_id": (
                confirmation.get("legacy_decision_id")
                or state.get("decision_state_id")
            ),
            "market_observation_id": (
                confirmation.get(
                    "legacy_market_observation_id"
                )
            ),
            "created_at": confirmation.get(
                "created_at"
            ),
            "decision_state_id": state.get(
                "decision_state_id"
            ),
            "decision_confirmation_id": (
                confirmation.get("confirmation_id")
            ),
            "market_confirmation_id": (
                confirmation.get(
                    "market_confirmation_id"
                )
            ),
        })

    return rows



def main():
    registry = json.loads(
        (STORE / "model_registry.json").read_text()
    )["models"]

    fbs_teams = {
        str(row.get("team"))
        for row in load_json(PRESEASON_DB, {}).get("teams", [])
        if row.get("team")
    }
    schedule_games = [
        game
        for game in load_json(PROJECTION_CONTRACT, {}).get("games", [])
        if game.get("away_team") in fbs_teams
        and game.get("home_team") in fbs_teams
    ]
    fbs_game_ids = {
        str(game.get("game_id"))
        for game in schedule_games
        if game.get("game_id")
    }
    checkpoints = load("checkpoint_observations.jsonl",lambda row:str(row.get("canonical_game_id")) in fbs_game_ids)
    decisions = normalized_decisions(fbs_game_ids)
    prediction_scores = authoritative_prediction_scores(load("prediction_scores.jsonl",lambda row:str(row.get("canonical_game_id")) in fbs_game_ids))
    referenced_prediction_ids={str(row.get("prediction_observation_id")) for row in checkpoints+decisions+prediction_scores if row.get("prediction_observation_id")}
    scores_all=load("scores.jsonl")
    referenced_prediction_ids.update(str(row.get("prediction_observation_id")) for row in scores_all if row.get("prediction_observation_id"))
    latest_predictions={};predictions_by_reference={};prediction_summaries={}
    for row in iter_rows("prediction_observations.jsonl"):
        if str(row.get("canonical_game_id")) not in fbs_game_ids:continue
        observation_id=str(row.get("observation_id") or "")
        if observation_id in referenced_prediction_ids:
            predictions_by_reference[observation_id]=row
        else:
            prediction_summaries[observation_id]={key:row.get(key) for key in (
                "observation_id","canonical_game_id","model_id","model_version",
                "market_type","week","availability_status","source_updated_at",
                "away_team","home_team")}
        latest_predictions[(row.get("model_id"),row.get("model_version"))]=row
    predictions=list({**prediction_summaries,**{str(row.get("observation_id")):row for row in latest_predictions.values()},**predictions_by_reference}.values())
    fbs_prediction_ids={str(row.get("observation_id")) for row in predictions}
    scores=authoritative_scores([row for row in scores_all if str(row.get("prediction_observation_id")) in fbs_prediction_ids])
    reconstructed_predictions, reconstructed_scores = reconstructed_w0_standard_spread_scores(
        schedule_games, load_json(RESULTS_CONTRACT, {})
    )
    existing_prediction_keys = {
        (str(row.get("canonical_game_id")), row.get("model_id"), row.get("model_version"), row.get("market_type"))
        for row in prediction_scores
    }
    reconstructed_scores = [
        row for row in reconstructed_scores
        if (str(row.get("canonical_game_id")), row.get("model_id"), row.get("model_version"), row.get("market_type"))
        not in existing_prediction_keys
    ]
    reconstructed_ids = {row["prediction_observation_id"] for row in reconstructed_scores}
    predictions.extend(
        row for row in reconstructed_predictions
        if row["observation_id"] in reconstructed_ids
    )
    prediction_scores.extend(reconstructed_scores)

    latest = {}

    for prediction in predictions:
        latest[
            (
                prediction["model_id"],
                prediction.get("model_version"),
            )
        ] = prediction

    predictions_by_id = {
        str(row["observation_id"]): row
        for row in predictions
    }
    needed_market_ids={str(row.get("market_observation_id")) for row in checkpoints+decisions if row.get("market_observation_id")}
    legacy_markets_by_id = {str(row.get("observation_id")):row for row in iter_rows("market_observations.jsonl") if str(row.get("observation_id")) in needed_market_ids}
    openers = canonical_openers(load_json(MATCHUP_LINE_HISTORY, {}))
    predictiontracker_reference = load_json(PREDICTIONTRACKER_REFERENCE, {})

    grouped = defaultdict(list)
    accuracy_grouped = defaultdict(list)

    for score in scores:
        grouped[
            (
                score.get("model_id"),
                score.get("model_version"),
            )
        ].append(score)

    for score in prediction_scores:
        accuracy_grouped[(score.get("model_id"), score.get("model_version"))].append(score)

    matrices = {
        "spread": [],
        "total": [],
    }

    for spec in registry:
        key = (
            spec["model_id"],
            spec["model_version"],
        )

        rows = grouped[key]
        accuracy_rows = accuracy_grouped[key]
        latest_prediction = latest.get(key, {})

        wins = sum(
            row.get("result") == 1
            for row in rows
        )
        losses = sum(
            row.get("result") == -1
            for row in rows
        )
        pushes = sum(
            row.get("result") == 0
            for row in rows
        )

        clv = [
            row["clv"]
            for row in rows
            if row.get("clv") is not None
        ]

        absolute_error = [
            row["absolute_error"]
            for row in accuracy_rows
            if row.get("absolute_error") is not None
        ]

        squared_error = [
            row["squared_error"]
            for row in accuracy_rows
            if row.get("squared_error") is not None
        ]

        signed_error = [
            row["signed_error"]
            for row in accuracy_rows
            if row.get("signed_error") is not None
        ]

        observed = [
            row
            for row in predictions
            if row["model_id"] == spec["model_id"]
            and row.get("model_version")
            == spec["model_version"]
        ]

        available = [
            row
            for row in observed
            if row.get("availability_status")
            == "AVAILABLE"
        ]

        role = spec.get("role", "individual")

        if role == "individual":
            model_type = "individual"
        elif "shadow" in role:
            model_type = "shadow"
        else:
            model_type = "composite"

        n = len(rows)
        prediction_n = len({row.get("canonical_game_id") for row in available})
        settled_prediction_n = len(accuracy_rows)

        beat_close_rows = [
            row
            for row in rows
            if row.get("beat_close") is not None
        ]

        won_move_rows = [
            row
            for row in rows
            if row.get("won_line_move") is not None
        ]

        matrices[spec["market_type"]].append({
            "model": spec["model_id"],
            "model_id": spec["model_id"],
            "model_version": spec["model_version"],
            "display_name": (
                spec["model_id"]
                .replace("_", " ")
                .title()
            ),
            "market_type": spec["market_type"],
            "model_type": model_type,
            "role": role,
            "status": latest_prediction.get(
                "availability_status",
                "NOT_YET_CAPTURED",
            ),
            "tracking_status": "ACTIVE_PROSPECTIVE_V2",
            "latest_source_timestamp": (
                latest_prediction.get(
                    "source_updated_at"
                )
            ),
            "default_visible": role in {
                "active_standard_authority",
                "prospective_challenger",
                "shadow_production_unchanged",
            },
            "rank": None,
            "ranking_status": (
                "UNRANKED — SMALL SAMPLE"
                if settled_prediction_n < 30
                else "ELIGIBLE"
            ),
            "games": settled_prediction_n,
            "prediction_n": prediction_n,
            "settled_prediction_n": settled_prediction_n,
            "mae_n": len(absolute_error),
            "rmse_n": len(squared_error),
            "bias_n": len(signed_error),
            "market_n": n,
            "ats_n": wins + losses if spec["market_type"] == "spread" else None,
            "ou_n": wins + losses if spec["market_type"] == "total" else None,
            "roi_n": n,
            "clv_n": len(clv),
            "availability_pct": (
                len(available) / len(observed)
                if observed
                else None
            ),
            "record": f"{wins}-{losses}-{pushes}",
            "win_pct": (
                wins / (wins + losses)
                if wins + losses
                else None
            ),
            "ats_or_ou_pct": (
                wins / (wins + losses)
                if wins + losses
                else None
            ),
            "roi": (
                sum(
                    row.get("profit") or 0
                    for row in rows
                ) / n
                if n
                else None
            ),
            "average_point_clv": (
                sum(clv) / len(clv)
                if clv
                else None
            ),
            "median_clv": median(clv),
            "positive_clv_pct": (
                sum(value > 0 for value in clv)
                / len(clv)
                if clv
                else None
            ),
            "beat_close_pct": (
                sum(
                    bool(row.get("beat_close"))
                    for row in beat_close_rows
                )
                / len(beat_close_rows)
                if beat_close_rows
                else None
            ),
            "won_line_move_pct": (
                sum(
                    bool(row.get("won_line_move"))
                    for row in won_move_rows
                )
                / len(won_move_rows)
                if won_move_rows
                else None
            ),
            "mae": (
                sum(absolute_error)
                / len(absolute_error)
                if absolute_error
                else None
            ),
            "bias": (
                sum(signed_error)
                / len(signed_error)
                if signed_error
                else None
            ),
            "rmse": (
                math.sqrt(
                    sum(squared_error)
                    / len(squared_error)
                )
                if squared_error
                else None
            ),
        })

    for market in matrices:
        eligible = sorted(
            [
                row
                for row in matrices[market]
                if row["settled_prediction_n"] >= 30
            ],
            key=lambda row: (
                -(
                    row["roi"]
                    if row["roi"] is not None
                    else -999
                ),
                (
                    row["mae"]
                    if row["mae"] is not None
                    else 999
                ),
            ),
        )

        for rank, row in enumerate(
            eligible,
            1,
        ):
            row["rank"] = rank
            row["ranking_status"] = "RANKED"

    public_decisions_by_key = {}

    for decision in decisions:
        prediction = predictions_by_id.get(
            decision.get(
                "prediction_observation_id"
            ),
            {},
        )

        model_identity = (
            prediction.get("model_id")
            or decision.get(
                "prediction_observation_id"
            )
            or decision.get("decision_id")
        )

        key = (
            decision.get("canonical_game_id"),
            decision.get("market_type"),
            decision.get("checkpoint"),
            model_identity,
        )

        prior = public_decisions_by_key.get(key)

        if (
            prior is None
            or str(decision.get("created_at") or "")
            >= str(prior.get("created_at") or "")
        ):
            public_decisions_by_key[key] = decision

    public_decisions = sorted(
        public_decisions_by_key.values(),
        key=lambda row: (
            str(row.get("created_at") or ""),
            str(row.get("decision_id") or ""),
        ),
    )

    opportunities = []

    for decision in public_decisions:
        prediction = predictions_by_id.get(
            decision.get(
                "prediction_observation_id"
            ),
            {},
        )

        market_provenance = (
            decision.get("market_provenance")
            if isinstance(
                decision.get("market_provenance"),
                dict,
            )
            else {}
        )

        opportunities.append({
            "canonical_game_id":
                decision.get("canonical_game_id"),
            "site_week":
                prediction.get("week"),
            "away_team":
                prediction.get("away_team"),
            "home_team":
                prediction.get("home_team"),
            "market_type":
                decision.get("market_type"),
            "checkpoint":
                decision.get("checkpoint"),
            "consensus_versions": (
                [prediction.get("model_id")]
                if prediction
                and prediction.get("model_id")
                else []
            ),
            "opener_market_observation_id":
                decision.get("market_observation_id"),
            "estimated_ev_pct": None,
            "qualification_status":
                "TRACKED_NOT_QUALIFIED",
            "opener_provenance_grade":
                market_provenance.get(
                    "freshness_status"
                ),
            "bet_side":
                decision.get("bet_side"),
            "edge":
                decision.get("edge"),
            "created_at":
                decision.get("created_at"),
        })

    checkpoint_order = [
        "SUNDAY_9PM_ET",
        "TUESDAY_9PM_ET",
        "CLOSE",
    ]

    periods = (
        ["W0"]
        + [f"W{i}" for i in range(1, 15)]
        + ["Season"]
    )

    tracker = {
        "spread": {},
        "total": {},
    }

    # These immutable ledgers can contain hundreds of thousands of rows. The
    # tracker previously rescanned each full list for every market/week/model/
    # checkpoint cell, turning normal in-season growth into quadratic work.
    predictions_by_model = {}
    available_predictions = {}
    scores_index = {}
    accuracy_index = {}
    official_checkpoints = {}
    schedule_ids = {}
    for prediction in predictions:
        model_key = (
            prediction.get("model_id"), prediction.get("model_version")
        )
        predictions_by_model.setdefault(model_key, []).append(prediction)
        if prediction.get("availability_status") == "AVAILABLE":
            key = (
                prediction.get("market_type"), prediction.get("week"),
                *model_key,
            )
            available_predictions.setdefault(key, []).append(prediction)
            available_predictions.setdefault(
                (prediction.get("market_type"), None, *model_key), []
            ).append(prediction)
    for score in scores:
        key = (
            score.get("market_type"), score.get("week"),
            score.get("model_id"), score.get("model_version"),
            score.get("checkpoint"),
        )
        scores_index.setdefault(key, []).append(score)
        scores_index.setdefault(
            (key[0], None, *key[2:]), []
        ).append(score)
    for score in prediction_scores:
        key = (
            score.get("market_type"), score.get("week"),
            score.get("model_id"), score.get("model_version"),
        )
        accuracy_index.setdefault(key, []).append(score)
        accuracy_index.setdefault(
            (key[0], None, *key[2:]), []
        ).append(score)
    for checkpoint_row in checkpoints:
        if checkpoint_row.get("selection_status") != "OFFICIAL":
            continue
        key = (
            checkpoint_row.get("market_type"), checkpoint_row.get("week"),
            checkpoint_row.get("model_id"),
            checkpoint_row.get("model_version"), checkpoint_row.get("checkpoint"),
        )
        official_checkpoints.setdefault(key, []).append(checkpoint_row)
        official_checkpoints.setdefault(
            (key[0], None, *key[2:]), []
        ).append(checkpoint_row)
    for game in schedule_games:
        if game.get("game_id"):
            schedule_ids.setdefault(game.get("week"), set()).add(str(game["game_id"]))

    for market_type in ["spread", "total"]:
        market_specs = [
            spec
            for spec in registry
            if spec.get("market_type") == market_type
        ]

        for period in periods:
            period_rows = []

            if period == "Season":
                period_rows = [
                    row
                    for row in scores
                    if row.get("market_type") == market_type
                ]
                period_accuracy_rows = [
                    row for row in prediction_scores
                    if row.get("market_type") == market_type
                ]
            else:
                week = int(period[1:])

                period_rows = [
                    row
                    for row in scores
                    if row.get("market_type") == market_type
                    and row.get("week") == week
                ]
                period_accuracy_rows = [
                    row for row in prediction_scores
                    if row.get("market_type") == market_type
                    and row.get("week") == week
                ]

            model_rows = []

            for spec in market_specs:
                model_id = spec["model_id"]
                model_version = spec["model_version"]
                model_prediction_rows = predictions_by_model.get(
                    (model_id, model_version), []
                )
                formula_versions = sorted({
                    str(prediction.get("formula_version"))
                    for prediction in model_prediction_rows
                    if prediction.get("formula_version")
                })

                row = {
                    "model_id": model_id,
                    "model_version": model_version,
                    "display_name": {
                        "standard_spread_4src_equal_v1": "Standard Spread",
                        "sp_plus_spread": "SP+",
                        "fpi_spread": "FPI",
                        "teamrankings_spread": "TeamRankings",
                        "dratings_spread": "DRatings",
                        "standard_total_sp_massey_dratings_v1": "Standard Total",
                        "sp_plus_total": "SP+ Total",
                        "massey_dual_total": "Massey Dual",
                        "dratings_total": "DRatings Total",
                    }.get(model_id, model_id.replace("_", " ").title()),
                    "role": spec.get("role"),
                    "formula_version": formula_versions[-1] if len(formula_versions) == 1 else None,
                    "formula_versions": formula_versions,
                    "weights": spec.get("weights"),
                    "authority_status": (
                        "REFERENCE_ONLY"
                        if model_id.startswith("sagarin_")
                        else "PRODUCTION_AUTHORITY"
                        if spec.get("role") == "active_standard_authority"
                        else "TRACKED_COMPARISON"
                    ),
                    "historical_status": "HISTORICAL_PARTIAL" if period in {"W0", "W1"} else "PROSPECTIVE",
                    "checkpoints": {},
                }
                reference = (
                    predictiontracker_reference.get("periods", {})
                    .get(period, {})
                    .get(model_id)
                )
                if reference:
                    row["predictiontracker_reference"] = {
                        **reference,
                        "source_url": predictiontracker_reference.get("source_url"),
                        "source_as_of": predictiontracker_reference.get("source_as_of"),
                        "universe_reconciled": len(accuracy_index.get(
                            (market_type, None if period == "Season" else week, model_id, model_version), []
                        )) == reference.get("games"),
                        "display_metrics_source": "PREDICTIONTRACKER_REFERENCE",
                        "local_checkpoint_clv_preserved": True,
                    }

                for checkpoint in checkpoint_order:
                    index_week = None if period == "Season" else week
                    selected_rows = scores_index.get(
                        (market_type, index_week, model_id, model_version, checkpoint), []
                    )
                    selected_accuracy_rows = accuracy_index.get(
                        (market_type, index_week, model_id, model_version), []
                    )

                    if period == "Season":
                        schedule_n = len(set().union(*schedule_ids.values())) if schedule_ids else 0
                        prediction_rows = available_predictions.get(
                            (market_type, None, model_id, model_version), []
                        )
                        captured_rows = official_checkpoints.get(
                            (market_type, None, model_id, model_version, checkpoint), []
                        )
                    else:
                        schedule_n = len(schedule_ids.get(week, set()))
                        prediction_rows = available_predictions.get(
                            (market_type, week, model_id, model_version), []
                        )
                        captured_rows = official_checkpoints.get(
                            (market_type, week, model_id, model_version, checkpoint), []
                        )

                    row["checkpoints"][checkpoint] = coverage_metrics(
                        selected_rows, accuracy_rows=selected_accuracy_rows,
                        opener_clv_rows=checkpoint_clv_vs_open(
                            captured_rows,
                            predictions_by_id,
                            openers,
                            market_type,
                            legacy_markets_by_id,
                        ),
                        checkpoint=checkpoint,
                        schedule_n=schedule_n,
                        projection_n=len({p.get("canonical_game_id") for p in prediction_rows}),
                        captured_rows=captured_rows, model_id=model_id,
                        market_type=market_type, period=period,
                    )

                model_rows.append(row)

            tracker[market_type][period] = model_rows

    payload = {
        "schema_version": "model-performance-view-v8",
        "built_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "season": 2026,
        "status": (
            "ACTIVE_PROSPECTIVE"
            if predictions
            else "READY_NOT_YET_CAPTURED"
        ),
        "tracking_started": bool(predictions),
        "ranking_minimum": 30,
        "summary": {
            "opportunities": len(public_decisions),
            "predictions": len(predictions),
            "score_rows_all_versions": len(
                scores_all
            ),
            "settled": len(scores),
            "settled_predictions": len(prediction_scores),
            "prediction_score_rows_all_versions": len(prediction_scores_all),
            "spread": {
                "opportunities": sum(
                    row.get("market_type")
                    == "spread"
                    for row in public_decisions
                ),
                "settled_selections": sum(
                    row.get("market_type")
                    == "spread"
                    for row in scores
                ),
            },
            "totals": {
                "opportunities": sum(
                    row.get("market_type")
                    == "total"
                    for row in public_decisions
                ),
                "settled_selections": sum(
                    row.get("market_type")
                    == "total"
                    for row in scores
                ),
            },
        },
        "spread_matrix": matrices["spread"],
        "total_matrix": matrices["total"],
        "spread_checkpoint_tracker": tracker["spread"],
        "total_checkpoint_tracker": tracker["total"],
        "checkpoint_order": checkpoint_order,
        "opportunities": opportunities,
        "audit": ledger_audit([
            "prediction_observations.jsonl", "checkpoint_observations.jsonl",
            "market_states.jsonl", "market_confirmations.jsonl",
            "decision_states.jsonl", "decision_confirmations.jsonl",
            "settlements.jsonl", "scores.jsonl", "prediction_scores.jsonl",
        ]),
        "methodology": {
            "source": "immutable-model-tracking-v2",
            "prediction_contract": (
                "data/site/"
                "current_game_projection_contract.json"
            ),
            "market_contract": (
                "data/site/current_market_contract.json"
            ),
            "results_contract": (
                "data/canonical/"
                "game_results_2026.json"
            ),
            "no_fake_backfill": True,
            "w0_standard_spread_reconstruction": {
                "source": "data/model_tracking/reconstructed/week0_standard_spread_component_snapshots_2026.json",
                "policy": "four complete component values from a git commit strictly before verified kickoff; never current ratings",
                "accepted_games": len(reconstructed_scores),
            },
            "score_authority": (
                "prediction accuracy uses the latest valid pre-kickoff observation per game/model; betting metrics use the newest scoring version per official checkpoint"
            ),
            "closing_authority": (
                "current_market_contract "
                "FROZEN_CLOSE"
            ),
            "checkpoint_contract": (
                "one game x one model x checkpoint; "
                "SUNDAY_9PM_ET, TUESDAY_9PM_ET, CLOSE"
            ),
            "clv": (
                "canonical opener to checkpoint movement in the side selected by the immutable checkpoint prediction; positive means the opener beat the checkpoint line"
            ),
            "opener_authority": (
                "earliest accepted canonical matchup line history; explicit provider opener preferred when present"
            ),
            "benchmark_reconciliation": (
                "PredictionTracker NCAA IA reference counts and prediction metrics are retained on applicable W2 benchmark rows; local checkpoint ATS and opener CLV remain project-owned metrics"
            ),
            "spread_projection_formula": (
                "named canonical projection "
                "contract models"
            ),
            "hfa": {
                "non_neutral": None,
                "neutral": None,
                "method": (
                    "owned by each named model contract"
                ),
            },
            "spread_core_v1": {
                "models": [
                    "SP+",
                    "FPI",
                    "TeamRankings",
                    "DRatings",
                ],
                "model_id": (
                    "standard_spread_4src_equal_v1"
                ),
            },
            "total": {
                "baseline": (
                    "standard_total_sp_massey_"
                    "dratings_v1"
                ),
                "challenger": (
                    "total_sp50_massey50_v1"
                ),
                "minimum_independent_sources": 2,
            },
        },
        "periods": (
            ["W0"]
            + [f"W{i}" for i in range(1, 15)]
            + ["Season"]
        ),
    }

    atomic(payload)

    print(
        f"Wrote {OUT} "
        f"({len(predictions)} immutable predictions, "
        f"{len(scores)} authoritative scores, "
        f"{len(scores_all)} total score rows)"
    )


if __name__ == "__main__":
    with resource_guard():main()
