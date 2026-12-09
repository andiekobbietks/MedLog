# AgentSON × MedLog open integration: system design

**Status:** implementation design and synthetic demonstration scope  
**Contract versions:** AgentSON v1.2; MedLog OpenAPI 0.1 (plus optional semantic context)  
**Data classification:** synthetic CGM data only  
**Clinical status:** not a medical device, clinical monitor, diagnostic system or validated decision-support tool.

## 1. Existing system and integration boundary

The fork is a research/analysis repository. Its `spec/` and `system/` Git submodules point to the authoritative MedLog specification and the upstream MedLog-system reference implementation. The reference system already provides a FastAPI receiver, OpenAPI validation, API-key authentication, SQLite event-ID de-duplication, OTLP log/span export, an OpenTelemetry Collector pipeline and ClickHouse storage/analytics.

This integration therefore does **not** fork or replace the receiver. It adds an independently runnable AgentSON producer/adapter that targets the existing MedLog API.

The upstream receiver has a material delivery caveat: its current request dependency records the event ID before emitting to OTLP, and the HTTP handler returns 201 after the emit call. The receiver README and DEBUG guide document that a collector outage can cause an event to be acknowledged while its downstream export is ultimately lost. A 201 is therefore an API acceptance acknowledgement, not proof of durable ClickHouse persistence. The demo must distinguish these states and verify the run in ClickHouse when deployed with the full stack.

## 2. Scope and non-goals

### In scope
- Generate a deterministic, entirely fictional CGM time series in mmol/L.
- Represent each sensor reading as an AgentSON v1.2 `observation` entry, preserving timestamp, unit, reading type, source and synthetic provenance.
- Run an explicitly labelled deterministic *synthetic demonstration model* over a bounded observation window.
- Emit MedLog events only for the actual simulated model invocation, generated internal artifact and output explicitly displayed by the demo.
- Preserve cross-system correlation using AgentSON session/entry references, MedLog run/event/parent IDs and MedLog semantic context.
- Validate mappings and unhappy paths with standard-library tests and a fake HTTP receiver.
- Provide an optional HTTP mode for the existing MedLog receiver.

### Out of scope
- Real Libre exports, real patient data, live device connectivity or identifiable data.
- Clinical thresholds as personal guidance, diagnosis, treatment, alarms or care recommendations.
- Generating a clinical outcome from a model output or synthetic glucose threshold.
- Modifying upstream MedLog receiver internals or claiming durable writes from HTTP 201 alone.
- Exporting AgentSON `thought` entries or arbitrary prompts/tool arguments.
- Claiming AgentSON conformance, MedLog certification, clinical validation or regulatory compliance beyond the tested contract mapping.

## 3. System context

```mermaid
flowchart LR
  SIM["Synthetic CGM simulator"] --> OBS["AgentSON v1.2 observations"]
  OBS --> VALID["Input and invariant validation"]
  VALID --> MODEL["Synthetic demo model invocation"]
  MODEL --> MAP["AgentSON → MedLog adapter"]
  MAP --> API["Existing MedLog FastAPI receiver"]
  API --> OTEL["OTel Collector"]
  OTEL --> CH["ClickHouse event store"]
  CH --> VERIFY["Run-level persistence verification"]
  OBS --> FILE["Synthetic .agentson JSON"]
  MAP --> FILE
```

The AgentSON file is the source-side record of the synthetic observation stream and its execution context. MedLog is the destination-side event model for the simulated medical-AI interaction. A sensor observation by itself is **not** a model invocation and must not be converted into an `inference-start` event.

## 4. Sequence: one synthetic CGM window

```mermaid
sequenceDiagram
  autonumber
  participant S as Simulator
  participant A as AgentSON session
  participant M as Demo model
  participant B as Adapter
  participant R as MedLog receiver
  participant C as Collector / ClickHouse
  S->>A: Append timestamped observation entries
  A->>B: Validated session + selected observation window
  B->>M: Invoke synthetic model once
  M-->>B: Synthetic result + feature artifact
  B->>R: POST inference-start (root event)
  R-->>B: 201 accepted
  B->>R: POST internal-artifact (child)
  R-->>B: 201 accepted
  B->>R: POST human-output only after demo displays it
  R-->>B: 201 accepted
  R->>C: OTLP export (asynchronous downstream path)
  Note over B,C: HTTP 201 does not prove durable ClickHouse persistence.
  B->>C: Operator verifies exact run_id and event count
```

## 5. Event mapping contract

| Source fact | AgentSON v1.2 | MedLog destination | Rule |
|---|---|---|---|
| Sensor sample | `observation` with timestamp, data.value, data.unit, reading_type and provenance | Referenced from inference inputs/artifact; not a standalone inference event | Preserve source observation; never label it an AI inference |
| Synthetic model invocation | Adapter-created correlation to the exact observation window | `InferenceStartEvent` | Emit only because the demo actually invokes its named synthetic model |
| Derived feature bundle | Explicitly generated by demo model | `InternalArtifactEvent` | Use a synthetic `example.invalid` URI and describe the transformation |
| Result shown in terminal/demo | Explicit presentation action | `HumanOutputEvent` | Emit only after display; do not equate generated-but-hidden output with human output |
| Clinical outcome | None in this demo | No `OutcomeEvent` | No independent outcome source exists |
| User feedback | None in this demo | No `UserFeedbackEvent` | Missing feedback is not positive feedback |

MedLog OpenAPI 0.1 has five write endpoints: `inference-start`, `internal-artifact`, `human-output`, `outcome` and `user-feedback`. This demo deliberately uses only the first three. The nine core MedLog fields are **model, user, target, inputs, artifacts, outputs, outcomes, metadata and feedback**. The API's `BaseEvent` envelope separately carries event/run/parent IDs, timestamp, version, system metadata and optional semantic context.

## 6. Invariants

| ID | Invariant | Enforcement |
|---|---|---|
| INV-01 | Every reading is synthetic, finite and expressed in mmol/L | Simulator and input validator |
| INV-02 | Timestamps are timezone-aware UTC in the demo; source-local timestamps are never silently relabelled UTC | Timestamp parser and serializer |
| INV-03 | Every AgentSON observation has a unique stable entry reference and integer epoch-ms timestamp | Session builder/validator |
| INV-04 | Sensor observations do not create MedLog inference events by themselves | Mapping boundary |
| INV-05 | Every MedLog event ID is a UUID and stable across any operator-controlled retry | Event builder |
| INV-06 | All events in one simulated invocation share one run_id | Event builder |
| INV-07 | Child events reference a known parent; no orphan artifact/output event is emitted | Event graph validation |
| INV-08 | Inference-start has explicit model, caller, target and inputs required by the OpenAPI contract | Payload validator |
| INV-09 | Human-output is emitted only after the output is displayed | CLI orchestration |
| INV-10 | No outcome is emitted without an independent outcome source and evidence reference | Deliberately absent in demo |
| INV-11 | No feedback is inferred from silence or successful delivery | Deliberately absent in demo |
| INV-12 | No PHI, real sensor export, patient identifier, access token or secret appears in fixture data | Synthetic fixture review |
| INV-13 | AgentSON thought/reasoning content is never exported | Allow-listed field mapping |
| INV-14 | A 201 response means accepted by receiver, not persisted in ClickHouse | Delivery status and documentation |
| INV-15 | A timeout is an ambiguous delivery state; do not mint a new event ID and blindly replay | Sender stops and reports uncertain delivery |
| INV-16 | Duplicate event IDs are not treated as successful delivery | HTTP response classification |
| INV-17 | Mapping is versioned and deterministic for a fixed source session/window | Mapping version and deterministic IDs where required |
| INV-18 | No clinical interpretation, alarm or treatment recommendation is generated | Demo model wording and README |

## 7. Unhappy paths and required behaviour

| Failure | Detection | Required behaviour |
|---|---|---|
| Empty observation window | No entries selected | Fail before any network request |
| Missing value/unit/timestamp | Input validation | Reject the sample; never substitute a plausible value |
| NaN / infinity / malformed number | Numeric validation | Reject; no MedLog event emitted |
| Naive/ambiguous timestamp | Timestamp validation | Require explicit timezone or preserve original basis; do not assume UTC |
| Unsupported unit | Unit validation | Reject rather than silently convert |
| Duplicate source entry reference | Session validation | Reject duplicate or deduplicate only by explicit stable source identity |
| Out-of-order samples | Timestamp ordering check | Preserve source order separately; sort only a derived analysis window and record that operation |
| Model invocation fails | Exception before event emission | Record failure in local run result; do not emit fabricated model output |
| Receiver 400 validation error | HTTP status | Permanent failure; surface response body, do not retry unchanged payload |
| Receiver 401/403 | HTTP status | Stop; configuration/authority error |
| Receiver 404 | HTTP status | Stop; wrong API base/path or incompatible receiver |
| Receiver 429 / 5xx | HTTP status | Bounded backoff may retry the same event ID; report exhaustion |
| Network timeout after POST | No definitive response | Mark delivery uncertain; do not automatically resend with a new ID |
| Duplicate event ID response | Receiver duplicate rejection | Treat as conflict requiring reconciliation, not as a new successful write |
| Receiver returns 201 while collector is down | API acknowledgement only | Mark accepted/unverified; verify exact run in ClickHouse |
| ClickHouse missing run/event | Persistence query | Report pipeline failure; do not claim end-to-end success |
| Late outcome/feedback | Not part of demo | If added later, use same run_id and correct parent reference; do not mutate earlier events |
| Secret/PHI detected in outbound payload | Allow-list and fixture checks | Block send and redact only when deterministic and auditable |

## 8. Delivery and idempotency

The upstream receiver de-duplicates on `event_id` in SQLite. It currently inserts the ID before OTLP export. This creates a non-atomic boundary: if downstream export fails after the insert, a retry can be rejected as duplicate even though ClickHouse never received the event. The adapter must not claim exactly-once delivery.

For this demonstration:
1. Construct all payloads and validate them before sending.
2. Persist the generated AgentSON session and an outbound event manifest locally before network transmission.
3. Reuse the same event IDs when an operator deliberately retries.
4. Stop on ambiguous timeout and require reconciliation against receiver logs / ClickHouse.
5. Call an API 201 state `accepted_unverified`.
6. Call the run `persisted_verified` only after a query confirms the expected event IDs/count in ClickHouse.

A production-grade change would make receiver persistence and acknowledgement atomic or add a durable outbox / queue and delivery-status endpoint. That belongs upstream or in a separately versioned receiver extension, not as a silent semantic change in this adapter.

## 9. Security and privacy

- Synthetic fixture uses fictional subject/session identifiers and `example.invalid` URIs only.
- No real Libre CSV or patient-level data is included.
- Outbound fields are constructed from an allow-list; AgentSON `thought`, raw prompts and arbitrary tool arguments are not copied.
- The API key is read from an environment variable and never written to session, manifest or logs.
- Do not expose the receiver publicly. Use a private network or authenticated tunnel.
- Provenance is not consent, lawful basis, clinical authority or regulatory compliance.

## 10. Test strategy and acceptance criteria

### Unit and contract tests
- Valid CGM observations serialize to AgentSON v1.2 shape.
- Missing/invalid/non-finite readings, invalid units and ambiguous timestamps fail closed.
- Mapping produces one inference-start, one internal-artifact and one human-output for the single explicit demo invocation.
- Event graph IDs and parent links are valid UUIDs and consistent.
- No outcome, feedback or thought content is emitted.
- Fake receiver confirms expected endpoint sequence, auth header and payload shapes.
- 400/401/403/404/429/5xx/timeout/duplicate cases have deterministic classifications.

### End-to-end acceptance
1. Generate the synthetic AgentSON session and outbound manifest.
2. Start the upstream MedLog-system stack with its submodules initialized and a non-default API key.
3. Send one demo run to `http://localhost:5000`.
4. Confirm all expected event POSTs receive 201.
5. Query ClickHouse for the exact run_id and verify the expected three event types and event IDs.
6. Report success only after step 5. If only step 4 passes, report `accepted_unverified`.

### Explicit non-claims
Passing these tests demonstrates a synthetic integration path against the configured receiver. It does not establish clinical validity, completeness of capture, production reliability, regulatory compliance or safety for real patient data.
