# MedLog receiver durable outbox: implementation contract

**Status:** required receiver-side reliability work; not implemented by the AgentSON adapter.

## Problem

The pinned MedLog-system receiver currently inserts an event ID into SQLite before it emits the event to the OpenTelemetry pipeline. The API can therefore acknowledge an event even though downstream export later fails. Because the event ID has already been recorded, a replay can be rejected as a duplicate. The AgentSON adapter correctly treats HTTP 201 as `accepted_unverified`; the synthetic end-to-end test separately verifies ClickHouse persistence.

This document specifies the receiver change needed to close that gap. It does not claim that the change has been implemented.

## Proposed architecture

```mermaid
flowchart LR
  C[Authenticated event request] --> V[OpenAPI and semantic validation]
  V --> T[SQLite transaction]
  T --> I[Idempotency record]
  T --> O[Durable outbox payload]
  T --> A[202 durably_queued receipt]
  O --> W[Leased outbox worker]
  W --> X[OTLP exporter]
  X -->|confirmed success| D[delivered]
  X -->|retryable failure| R[Backoff and retry]
  X -->|permanent failure or exhausted policy| Q[dead_lettered]
  R --> W
```

The event payload, idempotency key, and initial outbox row must commit in one database transaction. A successful HTTP acknowledgement means only that this transaction committed. It must not imply collector or ClickHouse persistence.

## Data model

A minimal outbox row should contain:

| Field | Purpose |
| --- | --- |
| `event_id` | Stable idempotency key, unique |
| `payload_json` | Canonical validated event payload |
| `payload_sha256` | Detect event-ID reuse with different content |
| `status` | `pending`, `in_flight`, `delivered`, or `dead_lettered` |
| `attempt_count` | Number of export attempts |
| `next_attempt_at` | Retry scheduling |
| `lease_owner` / `lease_expires_at` | Safe worker claiming and crash recovery |
| `created_at` / `updated_at` | UTC lifecycle timestamps |
| `delivered_at` | Set only after exporter-confirmed success |
| `last_error_code` | Bounded, non-sensitive operational classification |
| `last_error_at` | Last failed attempt time |

An append-only attempt table should record attempt number, start/end time, outcome class, and a bounded error code. Do not store API keys or copy PHI into operational error strings.

## Request and idempotency semantics

1. Authenticate and validate before writing.
2. Begin a transaction and insert the event and outbox row atomically.
3. Commit before acknowledging.
4. For a repeated event ID with the same canonical payload hash, return the existing receipt and current status. Do not enqueue a second delivery.
5. For a repeated event ID with a different payload hash, return `409 Conflict`.
6. Return `202 Accepted` with an explicit `durably_queued` state. A status resource should be included.
7. Keep downstream delivery state separate from request acceptance state.

## Worker behaviour

- Claim work transactionally using a lease so multiple workers cannot concurrently own the same row.
- Export outside the database transaction.
- On confirmed exporter success, atomically mark the row delivered and record the delivery timestamp.
- On retryable failure, increment the attempt count and schedule bounded exponential backoff with jitter.
- On permanent failure or exhaustion of the configured retry policy, move the row to a dead-letter state for operator review.
- Expired leases become eligible for recovery after process restart.
- Bound batch size, payload size, queue growth and retry duration. Define disk-full behaviour explicitly; never silently acknowledge an event that could not be committed.
- Graceful shutdown stops new claims and allows in-flight work a bounded completion window. Unfinished leases recover after expiry.

## Delivery guarantees and limits

This provides durable receiver admission and retryable at-least-once export attempts. It does **not** by itself provide exactly-once delivery to ClickHouse. An exporter timeout can be ambiguous: the downstream may have accepted the event even though the receiver did not observe confirmation. Exactly-once claims require an idempotency contract at the downstream sink or a verified deduplication layer.

The API must distinguish:

- `durably_queued`: committed to the receiver's outbox;
- `delivering`: currently leased by a worker;
- `delivered`: exporter reported success;
- `dead_lettered`: automatic retries stopped and operator action is required.

Do not label `delivered` as `persisted_in_clickhouse` unless ClickHouse itself has been independently queried or acknowledged under a defined sink contract.

## Delivery-status API

Provide an authenticated lookup by event ID that returns only the receipt, state, timestamps, attempt count, and bounded error classification. It must not return the full event payload or sensitive clinical content. The endpoint must not allow enumeration of unrelated event IDs.

Operational metrics should include pending queue depth, oldest pending age, in-flight count, retry count, dead-letter count, export latency and storage pressure. Metrics must not contain event payloads or patient identifiers.

## Required failure-injection tests

- Restart after durable enqueue and before first export.
- Collector unavailable, then restored; verify eventual export.
- Export timeout after possible downstream acceptance; verify documented duplicate boundary.
- Same event ID and same payload submitted concurrently.
- Same event ID with a different payload.
- Permanent export rejection and dead-letter handling.
- SQLite busy/locked and disk-full conditions.
- Multiple workers and expired lease recovery.
- Graceful shutdown with pending and in-flight rows.
- Status endpoint authentication, privacy and unknown-ID behaviour.
- Migration from the existing `seen_event_ids` table without losing idempotency history.

## Integration acceptance test

Extend the synthetic CGM Docker test to:

1. Submit one synthetic AgentSON-derived MedLog event.
2. Wait for the `durably_queued` receipt.
3. Stop the receiver before export is confirmed.
4. Restart the receiver with the same persistent database volume.
5. Restore the collector if needed.
6. Verify the same event ID reaches the downstream store.
7. Verify status progresses to `delivered`.
8. Verify replaying the same payload does not create a second logical event.
9. Verify reusing the event ID with altered content returns conflict.

The test must use synthetic fixtures only.

## Ownership and next implementation step

The receiver source is maintained in the MedLog-system repository, which this project currently consumes as a pinned submodule. The AgentSON × MedLog adapter repository cannot change that upstream receiver by editing its own files. Implement this contract in an owned MedLog-system fork or an accepted upstream contribution, then pin that exact receiver revision in the integration and run the failure-injection suite above.

Until that work is merged and tested, the existing adapter's `accepted_unverified` status and ClickHouse verification remain necessary. The current healthy-path E2E result must not be presented as proof of durable delivery under failure.
