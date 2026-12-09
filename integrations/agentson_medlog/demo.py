"""Synthetic AgentSON v1.2 → MedLog OpenAPI 0.1 demonstration.

Only synthetic CGM observations are generated. This is a software integration
fixture, not a medical device, diagnostic system, alarm or treatment tool.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

MEDLOG_VERSION = "0.1"
MAPPING_VERSION = "0.1.0"
UNIT = "mmol/L"
MODEL_ID = "synthetic-cgm-trend-demo"
BASE_URL = "https://example.invalid/agentson-medlog"


class ContractError(ValueError):
    """Input or mapping violates an integration invariant."""


class DeliveryError(RuntimeError):
    """The receiver did not provide a definitive successful response."""


def _uuid() -> str:
    return str(uuid.uuid4())


def _iso_utc(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ContractError("timestamps must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def simulate_cgm(count: int = 12, seed: int = 7, start: datetime | None = None) -> dict[str, Any]:
    """Create a reproducible AgentSON v1.2 session with synthetic sensor observations."""
    if count < 3 or count > 288:
        raise ContractError("count must be between 3 and 288")
    start = start or datetime(2026, 12, 9, 8, 0, tzinfo=timezone.utc)
    if start.tzinfo is None or start.utcoffset() is None:
        raise ContractError("start timestamp must include a timezone")
    # A tiny deterministic PRNG avoids a third-party dependency.
    state = seed & 0xFFFFFFFF

    def noise() -> float:
        nonlocal state
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        return ((state / 0xFFFFFFFF) - 0.5) * 0.28

    entries = []
    values = []
    for index in range(count):
        timestamp = start + timedelta(minutes=5 * index)
        value = round(6.2 + 0.018 * index + math.sin(index / 2.1) * 0.32 + noise(), 2)
        if not math.isfinite(value) or value <= 0:
            raise ContractError("simulator generated a non-finite or non-positive value")
        values.append(value)
        entries.append({
            "type": "observation",
            "timestamp": int(timestamp.timestamp() * 1000),
            "text": f"Synthetic CGM sample {index + 1}: {value:.2f} mmol/L",
            "source": "sensor",
            "agent": "synthetic-cgm-simulator",
            "provenance": {"confidence": "confirmed", "source": "system"},
            "data": {
                "value": value,
                "unit": UNIT,
                "reading_type": "CGM",
                "source_raw": "synthetic-sensor",
                "timestamp_utc": _iso_utc(timestamp),
                "timestamp_basis": "explicit-utc",
                "synthetic": True,
            },
        })

    session_id = f"synthetic-cgm-{seed:08x}"
    return {
        "$schema": "https://agentson.dev/schema/v1.2.json",
        "version": "1.2",
        "id": session_id,
        "task": "Synthetic CGM stream for AgentSON × MedLog integration testing",
        "tool": {"name": "other", "id": "synthetic-cgm", "label": "Synthetic CGM Simulator",
                 "version": "0.1.0", "session_id": session_id},
        "agent": {"id": "synthetic-cgm-simulator", "name": "Synthetic CGM Simulator", "model": "sensor"},
        "started_at": _iso_utc(start),
        "ended_at": _iso_utc(start + timedelta(minutes=5 * (count - 1))),
        "entries": entries,
        "metrics": {"total_readings": len(values), "mean_mmol_l": round(sum(values) / len(values), 2)},
        "metadata": {"synthetic": True, "generator": "agentson-medlog-demo", "seed": seed},
    }


def validate_session(session: dict[str, Any]) -> list[dict[str, Any]]:
    """Validate the minimum AgentSON observation contract used by this adapter."""
    if session.get("version") != "1.2" or not session.get("id"):
        raise ContractError("expected an AgentSON v1.2 session with an id")
    if session.get("tool", {}).get("name") not in {
        "opencode", "minimax", "antigravity", "chrome-devtools", "cursor",
        "cline", "aider", "claude-code", "copilot", "other",
    }:
        raise ContractError("AgentSON tool.name is not in the v1.2 enum")
    entries = session.get("entries")
    if not isinstance(entries, list) or not entries:
        raise ContractError("session must contain at least one observation")
    seen: set[tuple[int, str]] = set()
    observations = []
    previous_ts = None
    for entry in entries:
        if entry.get("type") != "observation":
            continue
        ts = entry.get("timestamp")
        data = entry.get("data") or {}
        value = data.get("value")
        if not isinstance(ts, int) or isinstance(ts, bool):
            raise ContractError("observation timestamp must be integer epoch milliseconds")
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise ContractError("observation value must be finite numeric data")
        if data.get("unit") != UNIT:
            raise ContractError(f"unsupported unit: {data.get('unit')!r}")
        if data.get("synthetic") is not True:
            raise ContractError("this demo adapter accepts synthetic observations only")
        key = (ts, str(value))
        if key in seen:
            raise ContractError("duplicate observation timestamp/value pair")
        seen.add(key)
        if previous_ts is not None and ts <= previous_ts:
            raise ContractError("observation timestamps must be strictly increasing")
        previous_ts = ts
        observations.append(entry)
    if len(observations) < 3:
        raise ContractError("at least three CGM observations are required")
    return observations


def build_medlog_events(session: dict[str, Any]) -> dict[str, Any]:
    """Map one real synthetic demo-model invocation to three MedLog events."""
    observations = validate_session(session)
    values = [float(entry["data"]["value"]) for entry in observations]
    first, last = values[0], values[-1]
    delta = round(last - first, 2)
    mean = round(sum(values) / len(values), 2)
    # Deliberately descriptive and non-clinical: no risk score, diagnosis or advice.
    trend = "increasing_numeric_series" if delta > 0.25 else (
        "decreasing_numeric_series" if delta < -0.25 else "approximately_stable_numeric_series"
    )
    run_id = _uuid()
    inference_id = _uuid()
    artifact_id = _uuid()
    output_id = _uuid()
    event_time = datetime.now(timezone.utc)
    timestamp = _iso_utc(event_time)
    source_uri = f"https://example.invalid/agentson/sessions/{session['id']}.json"
    artifact_uri = f"https://example.invalid/agentson-medlog/artifacts/{artifact_id}.json"
    output_uri = f"https://example.invalid/agentson-medlog/outputs/{output_id}.txt"
    common = {
        "run_id": run_id,
        "timestamp": timestamp,
        "medlog_version": MEDLOG_VERSION,
        "system_metadata": {"app_name": "agentson-medlog-synthetic-demo", "hostname": "synthetic-local"},
        "semantic_context": {
            "session": {"id": session["id"]},
            "provenance": {
                "entities": [{"id": source_uri}, {"id": artifact_uri}],
                "activities": [{"id": f"https://example.invalid/agentson-medlog/runs/{run_id}"}],
                "agents": [{"id": "https://example.invalid/agentson-medlog/agent/synthetic-demo",
                            "type": "SoftwareAgent"}],
                "relations": [{"type": "used", "source": artifact_uri, "target": source_uri}],
            },
        },
    }
    inference = {
        **common,
        "event_id": inference_id,
        "parent_event_id": None,
        "model_instance": {"model_id": MODEL_ID, "model_version": MAPPING_VERSION},
        "user_identity": {"caller_type": "service", "caller_id": "synthetic-demo-service"},
        "target_identity": {"target_type": "patient", "target_id": "synthetic-subject-001"},
        "inputs": {
            "prompt": "Describe the numeric trend in this synthetic CGM test window. Do not provide medical advice.",
            "input_uri": source_uri,
        },
    }
    artifact = {
        **common,
        "event_id": artifact_id,
        "parent_event_id": inference_id,
        "timestamp": _iso_utc(event_time + timedelta(milliseconds=1)),
        "artifact": {
            "artifact_type": "other",
            "artifact_uri": artifact_uri,
            "mime_type": "application/json",
            "description": "Synthetic feature summary generated by the demo model; not a clinical assessment.",
        },
    }
    output_summary = (
        f"SYNTHETIC SOFTWARE TEST ONLY. {len(observations)} readings in {UNIT}; "
        f"mean={mean:.2f}; first-to-last numeric delta={delta:+.2f}; "
        f"series label={trend}. Not a clinical interpretation or recommendation."
    )
    human_output = {
        **common,
        "event_id": output_id,
        "parent_event_id": inference_id,
        "timestamp": _iso_utc(event_time + timedelta(milliseconds=2)),
        "output": {"output_type": "text", "output_uri": output_uri, "summary": output_summary},
    }
    return {
        "run_id": run_id,
        "agentson_session_id": session["id"],
        "observation_count": len(observations),
        "model_summary": {"mean_mmol_l": mean, "delta_mmol_l": delta, "trend_label": trend},
        "events": [
            {"name": "inference-start", "path": "/event/inference-start", "payload": inference},
            {"name": "internal-artifact", "path": "/event/internal-artifact", "payload": artifact},
            {"name": "human-output", "path": "/event/human-output", "payload": human_output},
        ],
        "not_emitted": ["outcome", "user-feedback"],
    }


def post_event(base_url: str, api_key: str, event: dict[str, Any], timeout: float = 5.0) -> str:
    """Submit once. A timeout is ambiguous; never silently replay with a new event ID."""
    request = urllib.request.Request(
        base_url.rstrip("/") + event["path"],
        data=json.dumps(event["payload"]).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-API-Key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.status == 201:
                return "accepted_unverified"
            raise DeliveryError(f"{event['name']} returned HTTP {response.status}")
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "replace")
        raise DeliveryError(f"{event['name']} returned HTTP {error.code}: {body}") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise DeliveryError(
            f"{event['name']} delivery is uncertain ({error}); reconcile the same event_id "
            "against receiver logs/ClickHouse before any retry"
        ) from error


def run_demo(args: argparse.Namespace) -> int:
    session = simulate_cgm(args.readings, args.seed)
    bundle = build_medlog_events(session)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    session_path = out / f"{session['id']}.agentson.json"
    manifest_path = out / f"{session['id']}.medlog-outbound.json"
    session_path.write_text(json.dumps(session, indent=2) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    print(f"AgentSON session: {session_path}")
    print(f"Observations: {bundle['observation_count']} (synthetic only)")
    print(f"MedLog run_id: {bundle['run_id']}")
    print(f"Demo output: {bundle['model_summary']}")
    if args.dry_run:
        print("Dry run: no network requests made.")
        return 0
    if not args.url or not args.api_key:
        print("Set MEDLOG_API_URL and MEDLOG_API_KEY, or use --dry-run.", file=sys.stderr)
        return 2
    states = []
    for event in bundle["events"][:2]:
        states.append(post_event(args.url, args.api_key, event, args.timeout))
    # The output is explicitly printed above; only now send the human-output event.
    states.append(post_event(args.url, args.api_key, bundle["events"][2], args.timeout))
    print(f"Receiver states: {states}")
    print("Status: accepted_unverified. Verify this exact run_id in ClickHouse before claiming E2E persistence.")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readings", type=int, default=12)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--output-dir", default="output/agentson-medlog")
    parser.add_argument("--url", default=os.getenv("MEDLOG_API_URL"))
    parser.add_argument("--api-key", default=os.getenv("MEDLOG_API_KEY"))
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(run_demo(parse_args()))
