# AgentSON × MedLog interoperability contract (proposal v0.1)

**Status:** Versioned mapping contract with a synthetic CGM prototype in this fork. The prototype covers a deliberately narrow path and is not a complete runtime adapter, MedLog certification, clinical integration or clinical validation.

The runnable implementation is in [integrations/agentson_medlog/](../../integrations/agentson_medlog/). Its system boundaries, diagrams, invariants and failure matrix are in [the system design](../architecture/agentson-medlog-system-design.md).

## Purpose and scope

This document turns the repository's layered observability diagram into an implementable boundary. It defines how an adapter could correlate an AgentSON v1.2 execution stream with MedLog events while keeping both protocols authoritative for their own concerns.

- **AgentSON v1.2** remains the source format for supported runtime execution entries.
- **MedLog** remains the event protocol for medical-AI interactions and their workflow context.
- **The adapter** creates links and selected MedLog events. It must not rewrite either source record or claim that one format is a lossless translation of the other.

This contract is based on the public AgentSON v1.2 schema and the MedLog OpenAPI 0.1 contract. The current implementation demonstrates synthetic CGM observation capture and a single explicitly simulated model invocation. Re-check both upstream specifications before extending the adapter because they may evolve independently.

## Core design rules

1. **One medical-AI interaction is not one AgentSON entry.** A single inference may involve a user query, model invocation, tool actions, observations, a user-facing answer, feedback and later outcomes.
2. **Keep the source trace.** Preserve the AgentSON session ID, source entry identifiers where available, source runtime, schema version and source provenance as references. Do not copy an entire trace into every MedLog event.
3. **Emit MedLog events only when their semantics are met.** In particular, do not convert every `answer` or `observation` into a verified clinical outcome.
4. **Do not export private reasoning by default.** AgentSON `thought` entries may contain sensitive or privileged material. The adapter must exclude them unless a separately approved, lawful and purpose-limited policy explicitly permits a narrowly scoped artifact.
5. **Keep patient identity outside the general agent trace.** Use a governed pseudonymous target reference in the MedLog boundary. Never place direct patient identifiers in AgentSON prompts, filenames, session IDs, tool arguments or public fixtures.
6. **Fail closed on ambiguity.** If actor, target, model, timestamp, display status or outcome provenance cannot be established, omit the corresponding MedLog event/field or mark the mapping as unknown. Never invent values.
7. **Preserve time semantics.** AgentSON entry timestamps are Unix milliseconds; MedLog event timestamps are RFC 3339 date-time values. Convert only when a valid source timestamp exists and retain the original precision/source.
8. **Treat MedLog as write-once.** Corrections and later outcomes should be new linked events, not silent mutation of an earlier event.

## Mapping matrix

| MedLog concept / event | AgentSON source | Mapping rule |
| --- | --- | --- |
| Inference start | The runtime event that actually invokes a medical model, represented by a supported `action` or an explicitly captured model-invocation event | Create one `InferenceStartEvent` per model invocation. Populate model, caller, target and inputs only from authoritative application context. A generic tool action is not sufficient evidence that a medical model was invoked. |
| Model identity | AgentSON session `agent` metadata and/or the invocation's captured model metadata | Map to `model_instance.model_id` and `model_version` only when the actual model and version are known. The orchestration agent name is not necessarily the model identity. |
| User / caller | Authenticated application context, not an assumed AgentSON agent name | Map to `user_identity.caller_type` and an appropriately pseudonymised `caller_id`. An AgentSON `user-query` identifies an input event, not necessarily a verified clinician or patient identity. |
| Target | Authorised clinical application context | Map to `target_identity` only when the patient/document/claim target is explicitly known and the adapter is authorised to process it. Never infer a patient from free text. |
| Inputs | AgentSON `user-query`, relevant `observation` entries and approved source references | Map to `inputs.prompt` only if policy permits storing the content. Prefer a protected `input_uri` reference for large/sensitive material. Redact or omit secrets and unnecessary PHI. |
| Internal artifacts | Selected AgentSON `action`, `observation` or attachment records | Map to `InternalArtifactEvent` only when an actual artifact exists and is accessible through an authorised URI. Use `tool_call` for a tool-call artifact; do not represent every action as an artifact. |
| Human-visible output | AgentSON `answer` only when application evidence confirms it was actually presented to a human | Map to `HumanOutputEvent`. An answer generated but never displayed is not a human output. Use an output URI and a safe summary where possible. |
| Outcome | A later, independently recorded clinical/workflow event | Map to `OutcomeEvent` only when downstream evidence supports it. AgentSON `outcome` at session level or a successful tool status is not, by itself, a patient outcome. |
| Feedback | Explicit AgentSON `user-feedback` or a governed application feedback event | Map to `UserFeedbackEvent` while preserving the feedback type and source. Do not treat silence or an absent correction as positive feedback. |
| Workflow and execution metadata | AgentSON session ID, tool/runtime identity, timestamps and source provenance | Preserve through MedLog `system_metadata` and optional `semantic_context.session`, `tool`, `provenance` and `lineage` fields where their schemas permit. Keep the original AgentSON file as the detailed execution record. |

## Event correlation

Use MedLog's native identifiers as follows:

- `event_id`: a new UUID for each MedLog event.
- `run_id`: one stable UUID for the medical model invocation and its related MedLog events.
- `parent_event_id`: the preceding MedLog event in the same causal chain, when known.
- `timestamp`: the source event time in RFC 3339 format, not the adapter processing time. If unavailable, do not fabricate it; follow the receiving contract's required-field policy and retain an explicit unknown-time state outside the timestamp field.
- `semantic_context.session.id`: the AgentSON session identifier, if available.
- `semantic_context.tool.call_id`: the AgentSON `tool_call_id` when the linked event is a tool call.
- `semantic_context.provenance`: PROV-style references to the source AgentSON record and relevant source activities/entities. Use stable, access-controlled URIs, not raw patient identifiers.

Where an AgentSON entry lacks a stable entry ID, the adapter must create a deterministic source reference from the source file identity plus entry position, and document that it is adapter-generated. It must not pretend that this was an ID supplied by the runtime.

## Provenance and confidence

Keep three concepts separate:

- **Source provenance:** where the value came from (runtime export, application, device, clinician, model or adapter).
- **Epistemic status:** whether the value is observed, inferred, estimated, model-generated or unknown.
- **Clinical authority:** whether the source is authorised to establish a clinical fact or outcome.

AgentSON's `provenance.confidence` and `provenance.source` can inform the first two concepts. They do not establish clinical authority. A model-generated output remains model-generated even if the schema validates.

## Privacy and security boundary

Before any export or write:

- establish the controller/processor roles, lawful basis, purpose and authority for each data flow;
- minimise data at collection, not merely after writing the logs;
- pseudonymise caller and target references with a controlled re-identification mechanism outside both logs;
- enforce role-based access, encryption, retention/deletion policy and auditable access;
- prevent secrets, credentials, raw clinical notes and unnecessary identifiers from entering AgentSON;
- keep PHI-bearing artifact URIs in an access-controlled store and avoid public URLs;
- use synthetic fixtures for development and conformance testing;
- document whether a field is omitted, redacted, transformed or linked by reference.

A provenance record does not create consent, lawful basis, clinical authority or regulatory compliance.

## Failure and replay behaviour

The adapter should be idempotent on the tuple (source AgentSON session, source entry reference, mapping version, MedLog event kind). It should:

- reject malformed AgentSON entries and unsupported schema versions;
- preserve duplicate-delivery evidence while preventing duplicate MedLog writes;
- tolerate partial traces and missing timestamps without fabricating data;
- preserve tool failure, retry and partial status as execution evidence;
- avoid emitting outcomes from model answers or tool success;
- record adapter version, mapping version and validation result;
- expose unmapped fields and dropped/redacted fields in an adapter report;
- never mutate the original AgentSON stream.

## Synthetic walkthrough

The accompanying `examples/agentson-medlog-synthetic.json` shows the shape of a synthetic MedLog inference-start event linked to a fictional AgentSON session. It is illustrative only and must not be submitted to a live clinical endpoint.

## Conformance plan

A first adapter release should not be described as conformant until automated tests cover:

1. AgentSON v1.2 schema validation and unsupported-version rejection.
2. Model invocation detection versus ordinary tool actions.
3. Correct actor/model/target separation.
4. Timestamp conversion, missing time and clock-skew handling.
5. Parent/run/session correlation and idempotent retries.
6. PHI/secret redaction and prohibited-field leakage.
7. Human-visible output versus generated-but-not-displayed answer.
8. Explicit feedback versus absence of feedback.
9. Verified downstream outcome versus model/tool status.
10. Round-trip preservation of the original AgentSON source reference and adapter report.

Use only synthetic data until privacy, security, legal, clinical safety and governance reviews approve a real deployment.

## Authority and references

- [AgentSON v1.2 schema](https://github.com/andiekobbietks/AgentSON/blob/master/spec/v1.2.json)
- [AgentSON v1.2 entry schema](https://github.com/andiekobbietks/AgentSON/blob/master/spec/v1.2-entries.json)
- [AgentSON ontology](https://github.com/andiekobbietks/AgentSON/blob/master/spec/ontology.md)
- [MedLog OpenAPI specification](https://github.com/mims-harvard/MedLog-spec/blob/main/openapi.yaml)
- [MedLog specification README](https://github.com/mims-harvard/MedLog-spec/blob/main/README.md)

MedLog's specification repository is authoritative for MedLog payload semantics. AgentSON's versioned schema is authoritative for AgentSON records. This document is a proposed mapping between them, not a change to either upstream protocol.
