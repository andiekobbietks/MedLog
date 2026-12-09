#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SYSTEM="$ROOT/system"
COMPOSE=(docker compose -f ClickStack/docker-compose.yml -f docker-compose.yml)
MEDLOG_SYSTEM_REF="${MEDLOG_SYSTEM_REF:-ece10656b0a23de4a06caf6d774a9da0c3990c92}"
export MEDLOG_API_KEY="${MEDLOG_API_KEY:-$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')}"
export MEDLOG_API_URL="${MEDLOG_API_URL:-http://localhost:5000}"
export MEDLOG_E2E_TIMEOUT="${MEDLOG_E2E_TIMEOUT:-120}"

if ! git -C "$SYSTEM" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "The MedLog-system submodule is missing. Run: git submodule update --init system" >&2
  exit 2
fi
git -C "$SYSTEM" fetch origin "$MEDLOG_SYSTEM_REF"
git -C "$SYSTEM" checkout --detach "$MEDLOG_SYSTEM_REF"
git -C "$SYSTEM" submodule update --init --recursive

# Some published MedLog-system snapshots declare ClickStack in .gitmodules
# without a materialised gitlink. Fetch the documented, pinned public source
# when the compose file is absent instead of silently skipping the real stack.
if [[ ! -f "$SYSTEM/ClickStack/docker-compose.yml" ]]; then
  rm -rf "$SYSTEM/ClickStack"
  git clone --depth 1 --no-checkout https://github.com/ClickHouse/ClickStack.git "$SYSTEM/ClickStack"
  git -C "$SYSTEM/ClickStack" checkout --detach 37e7be075c903a35901f079e53e6f46522c36326
fi

cd "$SYSTEM"
if [[ ! -f ClickStack/docker-compose.yml || ! -f spec/openapi.yaml ]]; then
  echo "The pinned MedLog-system snapshot is incomplete: ClickStack or spec source missing." >&2
  exit 2
fi
echo "Preparing writable bind-mount directories for the non-root OTel Collector..."
mkdir -p "$SYSTEM/.volumes/medlog-otelcol-queue" "$SYSTEM/.volumes/event-receiver-db"
chmod 0777 "$SYSTEM/.volumes/medlog-otelcol-queue" "$SYSTEM/.volumes/event-receiver-db"

cleanup() {
  if [[ "${MEDLOG_E2E_KEEP_STACK:-0}" != "1" ]]; then
    "${COMPOSE[@]}" down --remove-orphans || true
  fi
}
trap cleanup EXIT

echo "Starting the upstream MedLog receiver, OTel Collector and ClickHouse stack..."
"${COMPOSE[@]}" up -d --build ch-server ch-ddl-init medlog-otelcol event-receiver

echo "Waiting for the MedLog ClickHouse schema to be initialised..."
deadline=$((SECONDS + MEDLOG_E2E_TIMEOUT))
schema_ready=0
until [[ "$schema_ready" == "1" ]]; do
  schema_ready="$("${COMPOSE[@]}" exec -T ch-server clickhouse-client --format=TSV --query \
    "SELECT count() FROM system.tables WHERE database = 'medlog' AND name = 'medlog_events'" 2>/dev/null | tr -d '\\r' || true)"
  schema_ready="${schema_ready:-0}"
  if [[ "$schema_ready" == "1" ]]; then break; fi
  if (( SECONDS >= deadline )); then
    "${COMPOSE[@]}" ps || true
    "${COMPOSE[@]}" logs --no-color --tail=120 ch-ddl-init ch-server || true
    echo "MedLog ClickHouse DDL was not ready before timeout." >&2
    exit 1
  fi
  sleep 2
done

echo "Waiting for authenticated receiver readiness..."
deadline=$((SECONDS + MEDLOG_E2E_TIMEOUT))
until curl --silent --show-error --fail -H "X-API-Key: $MEDLOG_API_KEY" "$MEDLOG_API_URL/docs" >/dev/null; do
  if (( SECONDS >= deadline )); then
    "${COMPOSE[@]}" ps || true
    "${COMPOSE[@]}" logs --no-color --tail=120 event-receiver medlog-otelcol ch-server || true
    echo "Receiver did not become ready before timeout." >&2
    exit 1
  fi
  sleep 2
done

cd "$ROOT"
echo "Generating and posting one synthetic CGM run..."
demo_output="$(MEDLOG_API_URL="$MEDLOG_API_URL" MEDLOG_API_KEY="$MEDLOG_API_KEY" python3 -m integrations.agentson_medlog.demo --readings 12 --seed 20261209)"
printf '%s\n' "$demo_output"
run_id="$(printf '%s\n' "$demo_output" | sed -n 's/^MedLog run_id: //p' | tail -n 1)"
if [[ ! "$run_id" =~ ^[0-9a-fA-F-]{36}$ ]]; then
  echo "Could not extract a valid MedLog run_id from the adapter output." >&2
  exit 1
fi

cd "$SYSTEM"
echo "Waiting for the exact run_id to become visible in ClickHouse: $run_id"
deadline=$((SECONDS + MEDLOG_E2E_TIMEOUT))
event_count=0
until [[ "$event_count" == "3" ]]; do
  event_count="$("${COMPOSE[@]}" exec -T ch-server clickhouse-client --format=TSV --query \
    "SELECT count() FROM medlog.medlog_events WHERE RunId = '$run_id'" 2>/dev/null | tr -d '\r' || true)"
  event_count="${event_count:-0}"
  if [[ "$event_count" == "3" ]]; then break; fi
  if (( SECONDS >= deadline )); then
    echo "Timed out waiting for three persisted events; observed count=$event_count" >&2
    "${COMPOSE[@]}" logs --no-color --tail=160 event-receiver medlog-otelcol ch-server || true
    exit 1
  fi
  sleep 2
done

rows="$("${COMPOSE[@]}" exec -T ch-server clickhouse-client --format=TSV --query \
  "SELECT EventType, EventId, RunId FROM medlog.medlog_events WHERE RunId = '$run_id' ORDER BY Timestamp FORMAT TSV")"
printf '%s\n' "$rows"

CLICKHOUSE_ROWS="$rows" python3 - "$run_id" <<'PY'
import os
import sys
rows = [line.split("\t") for line in os.environ["CLICKHOUSE_ROWS"].splitlines() if line.strip()]
expected = {"inference-start", "internal-artifact", "human-output"}
actual = {row[0] for row in rows if len(row) == 3}
ids = [row[1] for row in rows if len(row) == 3]
runs = {row[2] for row in rows if len(row) == 3}
if len(rows) != 3 or actual != expected or len(set(ids)) != 3 or runs != {sys.argv[1]}:
    raise SystemExit(f"ClickHouse verification failed: rows={rows!r}")
print(f"PASS: {len(rows)} unique MedLog events persisted for run {sys.argv[1]}.")
PY

summary=""
deadline=$((SECONDS + MEDLOG_E2E_TIMEOUT))
until [[ -n "$summary" ]]; do
  summary="$("${COMPOSE[@]}" exec -T ch-server clickhouse-client --format=TSV --query \
    "SELECT RunId, event_count, model_id FROM medlog.medlog_run_summary WHERE RunId = '$run_id' FORMAT TSV" 2>/dev/null || true)"
  if [[ -n "$summary" ]]; then break; fi
  if (( SECONDS >= deadline )); then
    echo "Raw events persisted but the materialised run summary did not appear." >&2
    exit 1
  fi
  sleep 2
done
printf 'Run summary: %s\n' "$summary"
