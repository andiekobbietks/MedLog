# MedLog, AgentSON and the path from local experiments to medical-AI observability

**Status:** Research and architecture note. This document records the maintainer's project history and an interoperability analysis. It does not claim that this repository implements AgentSON, that AgentSON is MedLog-conformant, or that either project is clinically validated.

## Why this note exists

This repository is a fork of the MedLog research codebase. Its upstream is [mims-harvard/MedLog](https://github.com/mims-harvard/MedLog), the code repository associated with the Harvard-led MedLog project. The upstream project provides reproduction code for figures and summary statistics from the paper's four deployments. The protocol specification and reference system are maintained separately in [MedLog-spec](https://github.com/mims-harvard/MedLog-spec) and [MedLog-system](https://github.com/mims-harvard/MedLog-system), which this repository references as submodules.

My interest in MedLog is also connected to a separate project I created: [AgentSON](https://github.com/andiekobbietks/AgentSON). AgentSON began with a general engineering problem: agent activity and useful execution context were scattered across runtime-specific stores and exports. MedLog approaches a related observability problem in a high-stakes domain: medical AI interactions need a common, event-level record that can be related to workflows and outcomes.

The projects meet at the need for portable, structured, inspectable records. They are not the same protocol and neither is a drop-in replacement for the other.

## The MedLog research

### The paper

The paper is **“A universal log for medical AI”**, led by **Ayush Noori**, with **Isaac S. Kohane** and **Marinka Zitnik** among its co-corresponding authors and a broad international collaboration.

- Published in *Nature*: **8 December 2026**
- DOI: [10.1038/s41586-026-11510-7](https://doi.org/10.1038/s41586-026-11510-7)
- [Nature paper](https://www.nature.com/articles/s41586-026-11510-7)
- [Harvard Medical School research announcement](https://hms.harvard.edu/news/monitoring-medical-ai-real-world)
- [MedLog project site](https://medlogprotocol.ai)

The paper's central argument is that healthcare lacks a common equivalent of system logging for medical AI. Without a consistent event record, it is difficult to reconstruct how, when, by whom and for whom an AI system was used, then connect that interaction to workflow changes and downstream outcomes. That weakens the ability to study real-world performance, detect adverse events, identify bias and notice dataset or operational drift.

MedLog proposes event-level records whenever an AI system interacts with a person, another algorithm or an automated workflow. A record is organised around nine core fields:

1. **Header**: event identity and timing/context.
2. **Model**: the AI system involved.
3. **User**: the person or system initiating or interacting with the event.
4. **Target**: the person, case, object or workflow the AI interaction concerns.
5. **Inputs**: information supplied to the AI system.
6. **Artifacts**: associated files or other artefacts.
7. **Outputs**: what the AI system returned.
8. **Outcomes**: what happened downstream.
9. **Feedback**: human or system feedback about the interaction.

The important contribution is not simply collecting prompts and responses. It is making the AI interaction observable as part of a wider operational process, including what happened after the model produced an output.

### The four reported deployments

The paper evaluates MedLog across four real-world settings:

| Deployment | Location | Workflow studied | Why the log matters |
| --- | --- | --- | --- |
| BEACON | Bern, Switzerland | ICU deterioration / organ-failure early warning | Relates predictions and alerts to clinical responses, laboratory activity and patient outcomes |
| Vietnam | Ho Chi Minh City, Vietnam | Tetanus progression monitoring using wearable PPG signals | Connects wearable-derived signals, alerts and clinical progression |
| UCSDH | San Diego, California, USA | LLM-assisted SEP-1 sepsis quality abstraction | Makes model outputs and abstraction workflow reviewable |
| MSSM | New York, New York, USA | Patient attendance prediction | Supports analysis of operational conditions and changing model performance |

The reported analyses illustrate why downstream context matters. The paper describes performance degradation during severe weather for patient-attendance prediction and increased laboratory testing after ICU deterioration alerts. These are examples of operational effects and associations surfaced by event-level records, not proof that a log alone establishes causation.

### What this repository contains

This fork retains the research-code purpose of the upstream repository: reproducing figures and summary statistics reported for the four deployments. It is not the canonical protocol specification and it is not the reference implementation.

- [MedLog protocol specification](https://github.com/mims-harvard/MedLog-spec)
- [MedLog reference system](https://github.com/mims-harvard/MedLog-system)
- [Upstream research code](https://github.com/mims-harvard/MedLog)

The pilot datasets are not included here. The upstream README explains that some contain protected health information or are governed by data-use agreements. Do not add patient-level source data, credentials or restricted research data to this fork.

## The AgentSON origin: local-first records for agent work

AgentSON is an independent, general-purpose format for portable records of supported AI-agent execution events. Its original motivation was to avoid losing useful execution history inside the database, logs or interface of one particular agent runtime.

The public repository contains a verifiable early milestone:

- **6 July 2026:** AgentSON v0.2.0 was released as a dogfood milestone. The release included a first-party session artifact, `examples/dogfood-session-2026-07-06.agentson`, described in the release notes as validated against schema v1.1.
- **8 July 2026:** a subsequent commit records a dogfood export of **50 OpenCode sessions** into AgentSON format, with secrets redacted, alongside an automatic export script.
- Later development added and refined runtime readers, schema validation, CLI workflows, a local viewer and additional import/export paths. The current public README identifies v1.2 as the canonical schema and describes the project as alpha, pre-release software.

These are repository-history milestones, not a claim that the exact first idea or first local experiment occurred on those dates. See the [6 July release commit](https://github.com/andiekobbietks/AgentSON/commit/5ffe6b8e5313e78537f9beed839b3dfbacfb6b9f) and [8 July development commit](https://github.com/andiekobbietks/AgentSON/commit/bbd848d33003423eaba19cdf4f15927713f0c623).

### The machine and the experiments

The maintainer's documented development machine is an **ASUS VivoBook X513EA**, with an **Intel Core i5-1135G7**, **8 GB RAM** and **Intel Iris Xe integrated graphics**. It has no dedicated NPU. Local model experiments using OpenVINO have been reported at approximately **35–46 tokens per second** in the tested configurations.

Those hardware measurements are useful context for the local-compute constraints under which the work developed. They should not be mistaken for a benchmark of AgentSON, a benchmark of MedLog, or evidence that the first AgentSON session artifact was produced by a particular model/runtime on that exact machine. The public AgentSON release history establishes the dogfood artifact and later OpenCode session export; it does not, by itself, identify the precise machine, operating-system build or model configuration used for each capture.

The practical engineering thread was local-first inspection and preservation: work with agent-session exports, understand what a runtime actually exposes, convert supported events into a stable representation, and retain source context rather than treating a transcript as an unstructured blob. Subsequent AgentSON work also explored importing Libre glucose-monitor CSV exports as sensor observations. That is a later health-data ingestion direction, distinct from the original OpenCode dogfood logs.

A key lesson from this history is to separate three evidence types:

- **Observed source data:** what a runtime export or device file actually contains.
- **Normalised records:** what a reader maps into the AgentSON schema, including any transformations or gaps.
- **Claims about completeness or integrity:** properties that require explicit implementation and tests. A valid schema document alone does not prove complete capture, correct source attribution, tamper resistance or privacy.

## Where MedLog and AgentSON intersect

The conceptual overlap is **event provenance across a workflow**. Their emphasis differs:

| Concern | MedLog | AgentSON |
| --- | --- | --- |
| Primary domain | Medical AI deployments | General AI-agent execution |
| Main unit | Medical-AI interaction event | Agent session and supported execution entry |
| Context | People, targets, clinical/workflow inputs, outputs, outcomes and feedback | Runtime, agent, user input, actions, observations, tool outputs, side effects and outcomes |
| Main purpose | Observe medical AI in real workflows and connect interactions to downstream outcomes | Preserve and inspect agent execution history across runtime boundaries |
| Status in this work | Published research protocol and associated implementation ecosystem | Independent alpha/pre-release project |

A future integration could use an adapter or mapping layer to relate supported AgentSON execution events to MedLog's nine-field event structure. For example, a clinical assistant's model invocation could have model identity, actor, target/case reference, input references, output, workflow action and later outcome. But mapping is not automatic: the two formats have different semantics, and a responsible adapter would need to define identifiers, timestamps, units, missing values, provenance, consent/authority, retention and field-level privacy rules.

A useful division of responsibility would be:

- **MedGemma or another model:** produces model outputs. A model is not itself an audit or logging system.
- **Application/orchestration layer:** applies permissions, validates inputs and outputs, routes work and requires human review where appropriate.
- **MedLog:** represents medical-AI interaction events in the healthcare observability model.
- **AgentSON:** can preserve the broader agent execution trace and source provenance where its supported readers and schema are appropriate.
- **Clinical application:** presents the workflow to patients and/or clinicians and manages the domain-specific experience.

This is a proposed architecture, not an existing integration. No MedLog-to-AgentSON adapter, MedLog conformance claim, MedGemma integration or clinical deployment is asserted by this repository note.

## MedGemma 2: model capability is not observability

Google announced **MedGemma 2 on 3 December 2026** as a family of open models for health-AI developers. The announcement describes an E4B variant oriented towards more compact and edge-oriented use, and a 26B mixture-of-experts variant for larger deployments. The model family adds health-focused multimodal capabilities and developer-oriented workflows.

- [Google announcement](https://blog.google/innovation-and-ai/technology/health/medgemma-2/)
- [Google Research technical overview](https://research.google/blog/introducing-medgemma-2-our-most-capable-open-model-for-health-ai-developers/)
- [MedGemma model card](https://developers.google.com/health-ai-developer-foundations/medgemma/model-card)

MedGemma is a model-development starting point, not a clinical safety guarantee. Google's guidance requires developers to validate and adapt models for their intended use; model outputs should not be treated as independently verified diagnoses or treatment instructions. A model card, an orchestration policy and an event log solve different problems.

The distinction is central to the combined picture: MedGemma may generate an answer; an application governs how that answer is used; MedLog records the medical-AI interaction and its workflow context; AgentSON may preserve a broader execution trace. Each layer needs its own validation.

## Data governance and privacy boundaries

Logging health-related interactions can itself create sensitive records. The fact that a system can technically export data does not automatically authorise every later use of it.

The EU Data Act (Regulation (EU) 2023/2854) has applied since 12 September 2025 and includes access and sharing rights for certain data generated by connected products, subject to its scope, conditions and exceptions. It does not create an unrestricted right to every derived insight, proprietary model or clinical conclusion, and it does not displace GDPR requirements. Territorial scope and the particular product, data and parties matter. UK rules should not be assumed to be identical to the EU regime.

For any health-data workflow, design must address lawful basis and authority, purpose limitation, data minimisation, access control, retention, security, patient rights and the distinction between raw device data and derived clinical interpretation. A provenance record can help explain where a value came from; it cannot create consent or legal authority.

## Licensing and attribution

This repository's own `LICENSE` file governs this repository's code, subject to the licences and notices of included or referenced components. The upstream MedLog project, its specification, reference system, datasets and third-party dependencies must each be assessed under their applicable terms. An open-source licence on code does not make protected pilot data open or grant rights to patient records.

The upstream MedLog project publishes its code under the MIT License. Preserve upstream attribution and notices when reusing covered code. This fork should remain clearly identified as an independent fork and research workspace, not as the official MedLog project or a Harvard-affiliated implementation.

## Research questions and next engineering steps

1. Define a field-by-field mapping between AgentSON v1.2 entries and MedLog's nine fields.
2. Specify how a record distinguishes observed data, derived data, model output, human decision and downstream outcome.
3. Define privacy and retention rules before creating any health-data adapter.
4. Build conformance fixtures using synthetic data only.
5. Test missing events, duplicate events, clock skew, partial exports, transformations and provenance loss.
6. Keep the MedLog specification and reference implementation as the authoritative sources for MedLog semantics.
7. Make no claims of clinical safety, regulatory compliance, complete capture or tamper-evident operation without implementation evidence and independent review.

## References

- Noori et al., “A universal log for medical AI,” *Nature* (8 December 2026), [doi:10.1038/s41586-026-11510-7](https://doi.org/10.1038/s41586-026-11510-7).
- [Harvard Medical School: Monitoring medical AI in the real world](https://hms.harvard.edu/news/monitoring-medical-ai-real-world).
- [MedLog protocol website](https://medlogprotocol.ai).
- [MedLog specification](https://github.com/mims-harvard/MedLog-spec).
- [MedLog reference system](https://github.com/mims-harvard/MedLog-system).
- [AgentSON repository](https://github.com/andiekobbietks/AgentSON).
- [AgentSON v0.2.0 dogfood release](https://github.com/andiekobbietks/AgentSON/commit/5ffe6b8e5313e78537f9beed839b3dfbacfb6b9f).
- [AgentSON OpenCode dogfood export commit](https://github.com/andiekobbietks/AgentSON/commit/bbd848d33003423eaba19cdf4f15927713f0c623).
- [Google MedGemma 2 announcement](https://blog.google/innovation-and-ai/technology/health/medgemma-2/).
- [EU Data Act, Regulation (EU) 2023/2854](https://eur-lex.europa.eu/eli/reg/2023/2854/oj).
