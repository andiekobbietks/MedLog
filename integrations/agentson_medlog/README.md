# AgentSON × MedLog synthetic integration

This package is an open, synthetic-only integration prototype. It reads AgentSON v1.2 observation entries, performs one clearly labelled deterministic demo-model invocation and emits MedLog OpenAPI 0.1 events to the existing MedLog receiver.

**It is not a clinical monitor, medical device, diagnosis, alarm or treatment tool. Do not use real patient or Libre sensor exports with this demo.**

## Requirements

- Python 3.10+
- The MedLog-system submodule initialised for live receiver testing
- No third-party Python package is needed for the adapter or its unit tests

## Run the synthetic CGM demo

From the repository root:

```bash
python -m integrations.agentson_medlog.demo --dry-run
python -m unittest discover -s tests -p "test_agentson_medlog_integration.py" -v
```

The demo writes two local artefacts under `output/agentson-medlog/`:
- `*.agentson.json`: AgentSON v1.2 session containing timestamped synthetic CGM `observation` entries.
- `*.medlog-outbound.json`: the three outbound MedLog event payloads and their shared run ID.

Use `--readings 24 --seed 99` to change the deterministic sample stream. Values are fictional software-test inputs, not a physiological simulation.

## Send to the existing MedLog receiver

Initialise the fork's submodules:

```bash
git submodule update --init --recursive
```

Start the upstream reference stack from the system submodule:

```bash
cd system
export MEDLOG_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export MEDLOG_API_URL="http://localhost:5000"
docker compose -f ClickStack/docker-compose.yml -f docker-compose.yml up -d --build
```

In another terminal, from the repository root, set the same key and send one synthetic run:

```bash
export MEDLOG_API_KEY="the-same-generated-key"
export MEDLOG_API_URL="http://localhost:5000"
python -m integrations.agentson_medlog.demo
```

The sender posts, in order:
1. `POST /event/inference-start` for the explicit synthetic model invocation.
2. `POST /event/internal-artifact` for the derived feature summary.
3. `POST /event/human-output` after displaying the synthetic result.

It deliberately sends no `outcome` or `user-feedback` event. A sensor observation is not an inference, a model output is not a clinical outcome, and absence of feedback is not positive feedback.

## Full synthetic end-to-end test

With Docker Engine and Compose installed, initialise all submodules and run the automated stack test from the repository root:

```bash
git submodule update --init --recursive
bash scripts/e2e_synthetic_cgm.sh
```

The script starts the existing MedLog reference receiver, OpenTelemetry Collector and ClickHouse stack; waits for authenticated receiver readiness; generates and posts a synthetic CGM run; then polls ClickHouse for the exact run ID. It asserts that exactly three unique event IDs are persisted with event types `inference-start`, `internal-artifact` and `human-output`, and checks the materialised run summary. It shuts the stack down when complete. Set `MEDLOG_E2E_KEEP_STACK=1` to leave the stack running for inspection.

The GitHub Actions workflow runs this same Docker-backed path on pull requests, in addition to unit tests and tests against the actual FastAPI receiver.

## Verify persistence, not just HTTP acceptance

The adapter reports `accepted_unverified` after HTTP 201. The upstream receiver can acknowledge a request before asynchronous OTLP export is durably visible in ClickHouse. The end-to-end script therefore treats the ClickHouse rows and run summary, not HTTP 201, as the acceptance criteria.

Copy the exact `run_id` printed by the demo and query ClickHouse from the `system/` directory:

```bash
docker compose -f ClickStack/docker-compose.yml -f docker-compose.yml exec -T ch-server \
  clickhouse-client --query \
  "SELECT EventType, EventId, RunId FROM medlog.medlog_events WHERE RunId = '<RUN_ID>' ORDER BY Timestamp"
```

Expected event types: `inference-start`, `internal-artifact`, `human-output`. There should be exactly three distinct event IDs for the one demo invocation. If the run is absent or incomplete, do not report the integration as end-to-end verified. Inspect receiver and collector logs and reconcile the same event IDs before retrying.

## Architecture and guarantees

See [the system design](../../docs/architecture/agentson-medlog-system-design.md) for:
- system-context and sequence diagrams;
- the field/event mapping contract;
- invariants and correlation rules;
- unhappy-path and delivery-failure matrix;
- privacy boundary and test/acceptance plan.

The prototype uses an explicit allow-list. It never exports AgentSON `thought` entries. It uses synthetic subject/session identifiers and `example.invalid` artifact URIs. No credentials are written to generated records.

## Receiver reliability work still required

The detailed receiver-side design and failure-injection acceptance criteria are documented in [the durable outbox implementation contract](../../docs/architecture/receiver-durable-outbox.md). This is a required change to the MedLog-system receiver source, not something the AgentSON adapter can claim to have fixed.

## Known upstream delivery limitation

The current reference receiver records event IDs in SQLite before forwarding to OTLP. If downstream export fails, the API may already have returned 201 and a replay may be rejected as a duplicate. The adapter therefore does not blindly retry ambiguous timeouts and does not claim exactly-once delivery. A production-ready acknowledgement needs a durable outbox or equivalent receiver-side transactional delivery status.
