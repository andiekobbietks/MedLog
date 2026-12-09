# MedLog: A Global Log for Medical AI

[![Website](https://img.shields.io/badge/Website-000000?style=for-the-badge)](https://medlogprotocol.ai)
[![Paper](https://img.shields.io/badge/Paper-B31B1B?style=for-the-badge&logo=arxiv&logoColor=white)](https://arxiv.org/abs/2510.04033)
[![Code](https://img.shields.io/badge/Code-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/mims-harvard/medlog)

## MedLog × AgentSON: an interoperability architecture

MedLog's significance for AgentSON is bigger than adding a healthcare example to a general-purpose agent log. It provides a domain-specific event model for a field where an AI interaction can influence a clinical workflow, a human decision, a diagnostic process, or a later patient outcome. AgentSON can preserve the wider execution trace across agent runtimes; MedLog supplies the medical-AI event vocabulary and outcome-oriented context. Together, they suggest a layered observability architecture for clinical AI.

The diagram below is a **proposed integration architecture**, not a description of an existing MedLog–AgentSON adapter or a validated clinical deployment.

```mermaid
flowchart TB
  subgraph CLINICAL["Clinical workflow and data sources"]
    EHR["EHR / OpenMRS / clinical systems"]
    DEV["Connected devices and observations"]
    HUMAN["Clinicians and care teams"]
  end

  subgraph AI["Clinical AI and agent runtime layer · producers"]
    MG["MedGemma and other medical models"]
    AG["Agent frameworks and tools"]
    APP["Clinical applications and workflow agents"]
  end

  EHR --> APP
  DEV --> APP
  HUMAN <--> APP
  MG <--> APP
  AG <--> APP

  subgraph AS["AgentSON · execution provenance layer"]
    CAP["Runtime-specific capture / readers"]
    FILE["Portable .agentson execution records"]
    VIEW["Local CLI · inspect · search · replay"]
    CAP --> FILE --> VIEW
  end

  APP --> CAP
  AG --> CAP
  MG --> CAP

  subgraph BRIDGE["Interoperability boundary · proposed"]
    MAP["Explicit field mapping and event correlation"]
    PRIV["Consent / authority · minimisation · redaction"]
    VALID["Schema validation · provenance · conformance tests"]
    MAP --> PRIV --> VALID
  end

  FILE --> MAP

  subgraph ML["MedLog · medical-AI event layer"]
    NINE["Nine fields: model · user · target · inputs · artifacts · outputs · outcomes · metadata · feedback"]
    SPEC["MedLog specification and reference system"]
    OBS["Workflow analysis · performance · safety signals · drift · outcomes"]
    NINE --> SPEC --> OBS
  end

  VALID --> NINE
  EHR --> NINE
  DEV --> NINE
  HUMAN --> NINE

  OBS --> REVIEW["Human review, governance and quality improvement"]
  REVIEW --> APP
```

### What each layer contributes

| Layer | Responsibility | Why it matters |
| --- | --- | --- |
| Clinical systems and devices | Supply clinical context and observations | A model interaction must be interpreted in relation to its source, patient/case and workflow |
| Medical models and agents | Perform inference, retrieval, tool use and workflow actions | Model output alone does not explain what the deployed system actually did |
| AgentSON | Preserve portable agent execution records across supported runtimes | Retains the broader chain of actions, tool calls, observations and execution context |
| Interoperability boundary | Correlate events and map only semantically compatible fields | Prevents false equivalence, silent data loss and unsafe assumptions |
| MedLog | Represent medical-AI interactions and their downstream context | Makes the interaction observable as part of a clinical workflow |
| Review and governance | Enable authorised human investigation and improvement | Logging is useful only when privacy, accountability and review processes exist |

### Why this matters: from an agent trace to a clinical event history

A clinical workflow may involve a device observation, an EHR record, a medical model, retrieval from a guideline library, one or more tool calls, a clinician's decision and a later outcome. A conventional chat transcript captures only a fraction of that chain.

AgentSON's contribution is the portable execution trace: which supported agent/runtime event occurred, what tools were invoked, what observations and outputs were recorded, and how the execution unfolded. MedLog's contribution is the medical-AI event structure: who or what interacted with the model, the target of the interaction, the inputs and artifacts, the model output, the downstream outcome and feedback.

### The bigger opportunity

The important distinction is:

> **AgentSON records how the agent executed. MedLog records how medical AI interacted with the clinical workflow and what followed.**

These are two connected, but different, questions. AgentSON is concerned with the execution path: the supported runtime events, model and tool interactions, observations, actions, outputs and their provenance. MedLog is concerned with the medical-AI event in its clinical setting: the model, user, target, inputs, artifacts, outputs, outcomes and feedback. The first helps reconstruct what the agent did; the second helps understand how medical AI participated in care-related work and what happened downstream.

Together, they could make complex healthcare AI systems much more inspectable, including interactions that span multiple models, tools, devices and human decisions. For example, an encounter might begin with a device reading, continue through EHR retrieval and a medical model, invoke OCR or a guideline-search tool, produce a recommendation, receive clinician review and later be associated with a verified outcome. AgentSON could preserve the execution chain across supported agent runtimes, while MedLog could structure the medical-AI interactions and connect them to workflow context and outcomes.

The opportunity is not simply to create a larger log. It is to connect **technical execution provenance** with **clinical workflow observability**, while preserving the distinction between machine-generated outputs, human decisions and verified outcomes. That distinction is essential for meaningful investigation, safety review, performance monitoring and governance.

The potential is therefore **complementary observability at two levels**:

- **Execution provenance:** what the agent and its tools did.
- **Medical workflow observability:** how AI was used in a clinical process and what followed.

This is particularly important for multi-step or agentic systems. A recommendation could be generated after guideline retrieval, OCR of a laboratory report, extraction of a device reading, or an EHR update. A useful audit trail needs to distinguish the source observation, transformations, model-generated content, tool actions, human decisions and verified outcomes.

The two formats should not be collapsed into one. AgentSON is not a patient record or a clinical audit system; MedLog is not a universal replacement for runtime-specific execution traces. A bridge must preserve identifiers and timestamps, mark missing or derived fields, retain source references, and never turn an unverified model output into a clinical outcome.

### Why the ClinicDx Kaggle write-up makes the opportunity tangible

The [ClinicDx: Clinical AI for Africa's Under-Resourced Health Centers](https://www.kaggle.com/competitions/med-gemma-impact-challenge/writeups/new-writeup-1771522062957) write-up by Brook A, published for the MedGemma Impact Challenge on **24 February 2026**, is a useful concrete example of the kind of multi-capability clinical application that makes this architecture relevant.

ClinicDx describes an OpenMRS module combining four capabilities: voice scribing, evidence-grounded clinical decision support, laboratory-result digitisation and imaging analysis. Its write-up describes the goal as “converting voice to structured data at the point of care” and says the system operates “without requiring new infrastructure beyond what these facilities already have.” It also describes a local deployment approach: “There is no cloud dependency, no external API, no new hardware.”

Those are quotations from the **ClinicDx project write-up**, not claims about MedLog or AgentSON. ClinicDx is an illustrative application, not evidence that it uses either protocol.

The relevance is the breadth of the workflow. A single patient encounter can generate voice-derived observations, guideline retrieval events, lab OCR outputs, image-analysis outputs, clinician review and later outcomes. AgentSON could preserve supported agent execution context across these steps; MedLog could represent the medical-AI interactions and their workflow/outcome context. That is the scale of the interoperability opportunity: not merely logging a chatbot response, but making complex clinical AI workflows inspectable.

The write-up reports its own prototype-specific model, training, evaluation and deployment claims. These should be assessed against the full write-up and independently validated before being treated as clinical evidence. Its described model is MedGemma 1.5 4B; it should not be conflated with MedGemma 2.

### What the open integration needs to build

The first implementation is deliberately scoped as a synthetic, end-to-end prototype in this fork. The detailed system design, Mermaid diagrams, event mapping, invariants and unhappy-path matrix are in [the integration system design](docs/architecture/agentson-medlog-system-design.md). The runnable prototype lives in [integrations/agentson_medlog/](integrations/agentson_medlog/).

1. **AgentSON adapter:** map supported v1.2 sensor observations and the actual demo-model invocation into MedLog's event contract without equating sensor readings with inference events.
2. **Correlation and identity:** retain AgentSON session references and MedLog event/run/parent IDs while using synthetic subject identifiers.
3. **Source and transformation provenance:** preserve timestamp, unit, reading type, source and synthetic status; record the derived feature artifact.
4. **Outcome linkage:** leave outcomes absent unless an independent source verifies one. The synthetic demo does not fabricate outcomes.
5. **Privacy and governance:** use synthetic data, outbound allow-lists, no credentials in records, and no claim that provenance creates consent or lawful authority.
6. **Conformance and failure testing:** cover invalid data, duplicate IDs, receiver errors, timeouts and downstream persistence uncertainty.
7. **Human-centred review:** the demo emits a human-output event only after it displays the synthetic result.

### Current status and boundary

The open integration branch adds a synthetic AgentSON v1.2 → MedLog OpenAPI 0.1 adapter and CGM demonstration. It reuses the upstream MedLog-system receiver rather than replacing it. This is a software integration prototype, not a clinically validated system. It does not ingest real Libre exports, produce medical advice, create clinical outcomes or establish regulatory compliance. The MedLog specification and reference system remain authoritative for MedLog semantics.


## Maintainer research: MedLog and AgentSON

This fork is a research-code workspace associated with the upstream [MedLog project](https://github.com/mims-harvard/MedLog). It is not the canonical MedLog specification or reference system. The protocol, research findings, deployment context, AgentSON development history, local-machine experiments, MedGemma 2 context and proposed interoperability boundary are documented in **[MedLog, AgentSON and the path from local experiments to medical-AI observability](docs/research/agentson-medlog-intersection.md)**.

The central connection is event provenance across a workflow: MedLog focuses on medical-AI interactions and downstream outcomes; [AgentSON](https://github.com/andiekobbietks/AgentSON) focuses on portable records of supported agent execution events. They are complementary formats, not interchangeable. This fork now contains a synthetic adapter prototype on the open integration branch; it is not a clinical integration or conformance certification.

The implementation is documented in the [system design and invariant catalogue](docs/architecture/agentson-medlog-system-design.md), the [field-level mapping contract](docs/interoperability/agentson-medlog-mapping-v0.1.md), and the [synthetic integration guide](integrations/agentson_medlog/README.md). The runnable demo creates AgentSON v1.2 observations from a fictional continuous-glucose-monitoring stream and sends only the resulting synthetic model-interaction events to the existing MedLog receiver.

## Maintainer research: MedLog and AgentSON

This fork is a research-code workspace associated with the upstream [MedLog project](https://github.com/mims-harvard/MedLog). It is not the canonical MedLog specification or reference system. The protocol, research findings, deployment context, AgentSON development history, local-machine experiments, MedGemma 2 context and proposed interoperability boundary are documented in **[MedLog, AgentSON and the path from local experiments to medical-AI observability](docs/research/agentson-medlog-intersection.md)**.

The central connection is event provenance across a workflow: MedLog focuses on medical-AI interactions and downstream outcomes; [AgentSON](https://github.com/andiekobbietks/AgentSON) focuses on portable records of supported agent execution events. They are complementary research directions, not interchangeable formats. No adapter, conformance claim or clinical integration is currently asserted.



Modern computer systems rely on syslog, a universal protocol that records critical events across heterogeneous infrastructure. Healthcare's rapidly growing AI stack has no equivalent. As hospitals deploy large language models and other AI tools, they still lack a standard way to record how, when, by whom, and for whom these models are used. Without such records, it is difficult to measure real-world performance and outcomes, detect adverse events, or identify bias and dataset drift. Here we introduce MedLog, a protocol for event-level logging of medical AI. Each time an AI model interacts with a human, another algorithm, or an automated workflow, MedLog creates a record. Each record contains nine core fields: model, user, target, inputs, artifacts, outputs, outcomes, metadata, and feedback.

![Overview of the MedLog protocol](docs/medlog-overview.webp)

We apply MedLog across four deployments in the US, Switzerland, and Vietnam: ICU deterioration prediction, tetanus progression monitoring from wearable signals, automated sepsis quality reporting, and patient attendance prediction. Event-level records capture model behavior, workflow interactions, and downstream outcomes, including AI performance degradation during severe weather events in patient attendance prediction and increased laboratory testing after ICU deterioration alerts.

This repository reproduces the figures and summary statistics for the four real-world deployments reported in the MedLog paper:

| Pilot | Location | Task | Paper |
| --- | --- | --- | --- |
| **BEACON** | Bern, Switzerland | ICU organ failure early warning | Figure 2 |
| **Vietnam** | Ho Chi Minh City, Vietnam | Tetanus progression from wearable PPG waveforms | Figure 3 |
| **UCSDH** | San Diego, California | LLM-based SEP-1 sepsis quality abstraction | Figure 4 |
| **MSSM** | New York, New York | Patient attendance prediction | Figure 5 |

Each pilot is a CLI subcommand: `uv run cli <pilot> <command>`.

## Specifications and reference implementation

The [MedLog specification](https://github.com/mims-harvard/MedLog-spec) contains the OpenTelemetry (OTEL)
semantic conventions and OpenAPI specification. The [MedLog system](https://github.com/mims-harvard/MedLog-system)
provides the reference implementation. Both are included as Git submodules in [`spec/`](spec/) and
[`system/`](system/), respectively, and are configured to track `main`.

From an existing checkout, initialize the submodules and then fetch the latest `main`:

```bash
git submodule update --init --recursive
git submodule update --remote --recursive
```

Alternatively, include the submodules when cloning:

```bash
git clone --recurse-submodules https://github.com/mims-harvard/medlog.git
```

Git records each submodule's checked-out commit in this repository. Initialization restores those recorded
commits; `--remote` updates to the latest `main`.

To begin working, enter `spec/` or `system/` and follow that submodule's README for setup and development
instructions. Before editing, check out a branch inside the relevant submodule (for example,
`git switch -c my-change`), since submodule updates normally leave a detached HEAD.

## Quick start

### Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [GNU Make](https://www.gnu.org/software/make/) (optional; for `make` targets)

### Install

```bash
make install      # or: uv sync
```

### Explore the CLI

```bash
uv run cli --help
uv run cli vietnam --help
```

## Input data

This repository contains code only. The pilot datasets are not included: they contain protected health
information (PHI) and/or are governed by data use agreements. Configuration for each pilot lives in
[`conf/default.config.yaml`](conf/default.config.yaml); by default the scripts read inputs from and write figures to
`data/<pilot>/`. To reproduce a figure, place the corresponding pilot data under `data/<pilot>/`
and run its command. Each command writes `PDF`, `SVG`, and `PNG` outputs to `data/<pilot>/figures/`.

| Pilot | Expected local input | Notes |
| --- | --- | --- |
| BEACON | `data/beacon/assembled.parquet` | Per-timestep model scores, alarms, labs, demographics, failure labels. |
| Vietnam | `data/vietnam/` raw alert export + PPG waveforms | `prepare` constructs the cleaned CSVs used by the figures. |
| UCSDH | `data/ucsdh/medlog_data.csv` | Agreement export (`batch,run,csn,question,answer`). |
| MSSM | `data/mssm/cache/*.pkl` | Pre-aggregated statistics, the encounter table is PHI. |

## Figure generation

### Figure 2: Bern, Switzerland

```bash
uv run cli beacon early-alarms      # panels b-d: alarm rates by failure group and admission time
uv run cli beacon feature-recency   # panels e-f: model prediction vs. arterial-lactate recency
uv run cli beacon human-response    # panels g-h: lab-order density and time-to-lab after alarms (Cox / log-rank)
uv run cli beacon fairness          # panels i-k: sex/age AUROC disparity + CUSUM change-point
uv run cli beacon stats             # Table 1 (Bern row)
```

The BEACON figure-generation code is adapted from the
[ETH Zurich Ratschlab ai4icu project](https://github.com/ratschlab); only
figure-generation logic is included here. All
commands read `data/beacon/assembled.parquet` (not included). For demonstration, `beacon fairness` falls back to
**synthetic** data (`src/fairness/testdata.py`) when the `.parquet` file is absent.

### Figure 3: Ho Chi Minh City, Vietnam

```bash
uv run cli vietnam prepare          # clean raw alerts/notes -> data/vietnam/cleaned/*.csv + per-alert MedLog JSON
uv run cli vietnam figures          # panels b-h: trajectories, model-probability ECDFs, reason/response bars
uv run cli vietnam waveforms        # panel a: four-panel raw PPG waveforms by alert cohort
uv run cli vietnam beat-overlay     # panel i: median-beat overlay (dismissed alert vs. baseline)
uv run cli vietnam stats            # Table 1 (Vietnam row)
```

Run `prepare` first: `figures` and `stats` read the cleaned CSVs it produces. `waveforms` and `beat-overlay` operate on
a single representative subject (`conf.vietnam.waveform_subject`, override with `--subject`); the baseline PPG windows in
`src/vietnam_analysis.py` are manually defined for the default subject.

### Figure 4: San Diego, California

```bash
uv run cli ucsdh heatmap            # panel c: pairwise-agreement heatmap (+ agreement/patient-id/summary CSVs)
```

### Figure 5: New York, New York

```bash
uv run cli mssm figures             # panels a-f: ROC, calibration by time/appt-change/outreach, weather deltas
uv run cli mssm stats               # reported calibration gaps + severe-weather deltas
```

MSSM figures are rendered from pre-aggregated statistics in `data/mssm/cache/`.

## Table 1

`<pilot> stats` reports statistics for the Vietnam and Switzerland pilots.

## Repository layout

```
conf/default.config.yaml     Per-pilot paths and settings
spec/                       MedLog specifications (Git submodule, tracks main)
system/                     Reference implementation (Git submodule, tracks main)
src/
  cli/                       Typer CLI (one sub-app per pilot)
  config/                    Pydantic settings loaded from conf/
  fairness/                  Fairness analysis library (from the ai4icu project)
  beacon_analysis.py         BEACON figure generation (Figure 2)
  vietnam_analysis.py        Vietnam figure generation (Figure 3)
  ucsdh_analysis.py          UCSDH figure generation (Figure 4)
  mssm_analysis.py           MSSM figure generation (Figure 5)
data/<pilot>/                Pilot inputs and generated figures (git-ignored)
```

To run code quality tools:

```bash
make check                   # lockfile consistency + ruff lint/format
```

## Development team

MedLog is developed by a global team across 51 institutions and 11 countries. Learn more at **[medlogprotocol.ai](https://medlogprotocol.ai/)**. Authors who contributed to code in this repository include:

- [Ayush Noori](https://www.ayushnoori.com/) (lead author)
- Aaron E. Boussina
- Hai Ho Bich
- James Anibal
- Julia Maslinski
- Manuel Burger
- Martin Faltys
- [Isaac S. Kohane](https://zaklab.org/) (co-corresponding author)
- [Marinka Zitnik](https://zitniklab.hms.harvard.edu/bio) (co-corresponding author)

For the full team, please see [medlogprotocol.ai/team](https://medlogprotocol.ai/team).

## Get involved

Interested in sharing feedback about the MedLog protocol design, joining the MedLog team, or piloting MedLog to
monitor a deployed health AI model at your institution? Please visit
[medlogprotocol.ai/get-involved](https://medlogprotocol.ai/get-involved) or contact
[Ayush Noori](mailto:ayush.noori@sjc.ox.ac.uk), [Zak Kohane](mailto:isaac_kohane@hms.harvard.edu), and
[Marinka Zitnik](mailto:marinka@hms.harvard.edu).

## License

This project is released under the [MIT License](LICENSE). The BEACON figure code is adapted from the
[ratschlab/ai4icu](https://github.com/ratschlab).
