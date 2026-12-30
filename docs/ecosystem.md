<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — group and project map
-->

# Group and Project Map

## What this programme is for

The **Scientific Discovery and Experimentation** group builds the machinery of a scientific discovery loop. The loop
runs in five moves:

1. a hypothesis becomes a frozen protocol;
2. the domain that owns the science executes the protocol;
3. the outcomes are opened only after the forecasts are anchored;
4. each domain's verdict is carried verbatim;
5. an independent engine decides what the evidence may claim, and how strongly.

Every step leaves a record that someone else can check.

It serves:

- **domain teams** that want their models compared and their claims bounded by evidence;
- **laboratories** that want to close a loop without handing over their equipment;
- **reviewers** who need to see why a claim carries the strength it does;
- **operators of an agent fleet** who need the fleet itself measured.

_Last reviewed: 2026-12-30. Status describes each repository's documented delivery boundary, checked against the
live public services on 2026-12-30. It is not a qualification of any scientific result._

**In one sentence:** the group never owns a domain model, simulator or oracle. It owns the rules and records that let
evidence from those domains be admitted, compared, synthesised and traced, with every claim's strength **computed, not
asserted**.

## How to read status

| Label | Meaning on this page |
| --- | --- |
| **Foundation** | A repository with the common engineering foundation exists on `main` and is published. It holds validation tooling, governance and documentation, and an independent scaffold audit has passed. Domain capabilities and claims are empty |
| **Implemented** | A domain capability runs through the repository's real entry points and has tests. The repository's metadata states its evidence maturity |
| **Architecture documented** | A written, reviewed design and its interfaces exist, such as a specification or a build plan. Implementation, qualification and release are separate milestones |
| **Planned** | An adopted responsibility; no implementation is announced |

Architecture and delivery are separate axes, and different evidence establishes different facts:

- a reviewed specification;
- a passing test suite;
- an admitted record;
- an independently replicated result.

Releases and package publication are separate decisions again.

## Where your team fits

![Five kinds of partner, what each produces or consumes, and the repositories each starts with. Arrows show where to begin reading, not a package dependency.](assets/sdae_partner_entry_map.svg)

The map pairs each kind of partner with the repositories it should read first:

- **A domain team** (quantum, reactor, neuromorphic, control) brings its own verdicts, projections and replay
  receipts. It meets the group at admission, which decides what the evidence may claim, and at the benchmark format
  its cases and reports are written in.
- **A laboratory or facility** never hands over equipment. It answers requests with observation manifests and
  references to its own verdicts, through the read-only bridge.
- **A reviewer or evaluator** reads admission receipts, which show how each ceiling was computed, and the registry,
  which holds every admitted record and every refusal.
- **An operator of an agent fleet** reads the calibration reports, which score the fleet's stated confidence against
  admitted outcomes only.
- **An experiment designer** writes frames and experiment requests for the cycle and the adapters that inspect each
  experiment.

| You are | You produce or consume | Start with |
| --- | --- | --- |
| A domain team (quantum, reactor, neuromorphic, control) | Submissions of your verdicts, projections and replay receipts; benchmark cases and reports | [Probantia Admission](#probantia-admission), [Congruentia Benchmark](#congruentia-benchmark) |
| A laboratory or facility | Read-only observation manifests and verdict references | [Probantia Laboratory Bridge](#probantia-laboratory-bridge) |
| A reviewer or evaluator | Admission receipts with computed claim ceilings; replays | [Probantia Admission](#probantia-admission), [Probantia Registry](#probantia-registry) |
| An agent-fleet operator | Calibration reports and measured reviewer independence | [Probantia Agent Calibration](#probantia-agent-calibration) |
| An experiment designer | Frames, experiment requests and adapters | [Probantia](#probantia), [Probantia Experiments](#probantia-experiments) |

### Presentation

The detailed maps keep every repository and every boundary. These 16:9 figures carry larger text for presenting:

- [From a hypothesis to an admitted claim — PNG](assets/sdae_process_slide.png)
  ([SVG](assets/sdae_process_slide.svg));
- [Where your team fits — PNG](assets/sdae_partner_slide.png) ([SVG](assets/sdae_partner_slide.svg)).

## Programme overview

![The seven repositories of the group with their responsibilities and status. Solid arrows show what a repository imports today, dashed arrows what it will import by design, and dotted arrows the validators that the registry's CI will run without an import.](assets/sdae_group_map.svg)

Seven repositories, each with one responsibility. They depend on each other one way only, and only through pinned
releases, never through a sibling's source tree.

**Imported today:** Probantia, Probantia Experiments and Probantia Registry each declare Probantia Admission 0.1.0 from
the Python Package Index. They use its record model and its adapter interface.

**By design, not declared yet:**

- **Congruentia Benchmark**, **Probantia Laboratory Bridge** and **Probantia Agent Calibration** will import Probantia
  Admission.
- **Probantia**, **Probantia Experiments** and **Probantia Agent Calibration** will import Congruentia Benchmark.
- **Probantia Registry**'s CI will run the validators of both against every record that the repository holds.

**Probantia Admission** imports nothing from the group.

| Repository | Responsibility | Imports | Status (2026-12-30) |
| --- | --- | --- | --- |
| <a id="probantia-admission"></a>[**PROBANTIA-ADMISSION**](https://github.com/anulum/probantia-admission) | Record identity and canonical form; ordered admission gates; computed claim ceilings; receipts; the experiment adapter protocol; golden vectors | none of the group's repositories | Implemented; record model, ordered gates, claim ceilings, receipts and the experiment interface, computational prototype; release 0.1.0 on PyPI |
| <a id="congruentia-benchmark"></a>[**CONGRUENTIA-BENCHMARK**](https://github.com/anulum/congruentia-benchmark) | Cross-domain benchmark case and report format; reference validator; loss fixtures; units-and-windows catalogue; claim-synthesis reducer | by design Probantia Admission | Implemented; first capability: the units-and-windows catalogue verifier, computational prototype; release 0.1.2 on PyPI |
| <a id="probantia"></a>[**PROBANTIA**](https://github.com/anulum/probantia) | The discovery cycle: state machine under the autonomy ladder, experiment requests, routed blockers, run-journal client, stage launcher, spend accounting, replication bundles, replay capsules | Probantia Admission; by design also Congruentia Benchmark | Implemented; the cycle as a function of its events, the launcher and the record of a run, spend, installed experiments and proposed model changes, computational prototype; foundation release 0.0.1 |
| <a id="probantia-experiments"></a>[**PROBANTIA-EXPERIMENTS**](https://github.com/anulum/probantia-experiments) | Discovery-side experiment adapters: inspectors that never recompute domain decisions, planted challenges, intake validators, independent scorers | Probantia Admission; by design also Congruentia Benchmark | Implemented; the experiment harness, the improvement score and the frozen study, computational prototype; foundation release 0.0.1 |
| <a id="probantia-registry"></a>[**PROBANTIA-REGISTRY**](https://github.com/anulum/probantia-registry) | The append-only, content-addressed record graph; signed dispositions; intake provenance; rosters; the generated public projection | Probantia Admission; by design the validators of Probantia Admission and Congruentia Benchmark in CI | Implemented; the store of records with its checks, the questions to it and the order of a registration and an opening, computational prototype; foundation release 0.0.1 |
| <a id="probantia-agent-calibration"></a>[**PROBANTIA-AGENT-CALIBRATION**](https://github.com/anulum/probantia-agent-calibration) | The agent fleet measured as a scientific instrument: forecast bindings, cohorts, calibration reports, playbooks, reviewer independence | by design Probantia Admission, Congruentia Benchmark | Foundation; foundation release 0.0.1 |
| <a id="probantia-laboratory-bridge"></a>[**PROBANTIA-LABORATORY-BRIDGE**](https://github.com/anulum/probantia-laboratory-bridge) | Read-only bridge to partner laboratories: requests out; manifests, verdict references and receipts back; typed unavailability; the action boundary | by design Probantia Admission | Foundation; foundation release 0.0.1 |

### Dependency graph

```mermaid
flowchart LR
    A["Probantia Admission<br/>records · gates · ceilings"]
    B["Congruentia Benchmark<br/>format · catalogue · synthesis"]
    P["Probantia<br/>discovery cycle"]
    E["Probantia Experiments<br/>adapters"]
    R["Probantia Registry<br/>record graph (data)"]
    G["Probantia Agent Calibration"]
    L["Probantia Laboratory Bridge"]
    P --> A
    E --> A
    R --> A
    B -. "by design" .-> A
    G -. "by design" .-> A
    L -. "by design" .-> A
    P -. "by design" .-> B
    E -. "by design" .-> B
    G -. "by design" .-> B
    R -. "validators in CI" .-> B
    P -. "finds experiments by entry point<br/>(never imports them)" .-> E
```

Solid arrows point from a repository to what it imports today. Dotted arrows are no imports yet, or never:

- what a repository will import once the dependency is declared;
- the validators that the registry's CI will run;
- the experiments that the cycle finds by their entry point, through the protocol that Probantia Admission defines.

## Processes and interfaces

### The discovery cycle

![The ten steps of the discovery cycle, each placed in the lane of the authority that acts: the owner's word, the domain project, an agent inside the frozen protocol, or a machine step. Under each step is the evidence it leaves.](assets/sdae_process_map.svg)

The cycle has ten steps. Each step sits in the lane of the authority that may take it, and each leaves evidence that
another party can check:

1. **Hypothesis.** An agent records the hypothesis.
2. **Frame.** The domain reviews the frame, together with a second vendor.
3. **Freeze.** The owner's word freezes the protocol and fixes the roles. From here on, nothing in the protocol
   changes.
4. **Forecast.** Forecasts are registered and anchored before any outcome exists.
5. **Request.** An experiment request goes to the domain, and the domain's decision on it is recorded. A decline or a
   deferral is counted, not hidden.
6. **Execute.** The cycle runs digital experiments itself; a domain system is run by its domain.
7. **Open.** The custodian opens the outcomes for the first time, after the anchor.
8. **Verdict.** The domain's verdict is carried verbatim.
9. **Replay.** An independent replay reproduces the result, or records that it did not.
10. **Admit.** Admission runs its ordered gates and computes the claim ceiling. The result is a receipt or a refusal
    with its ground.

After admission, an admitted record can be:

- entered in the registry;
- rendered in a report under its ceiling;
- combined with other records in a synthesis, under a scope frozen before opening;
- withdrawn, and later restored, by the named authority.

A refusal is a record too, and a repair links back to it.

```mermaid
flowchart TD
    H["Hypothesis"] --> F["Frame drafted and reviewed<br/>by the domain and a second vendor"]
    F --> Z["Protocol frozen, roles fixed<br/>(owner's word)"]
    Z --> FC["Forecasts registered and anchored"]
    FC --> RQ["Experiment request to the domain"]
    RQ -->|accept| X["Execution<br/>(digital by the cycle; on a domain system by the domain)"]
    RQ -->|decline / defer| B1["Recorded; counted"]
    X --> O["First opening by the custodian<br/>after the anchor"]
    O --> V["Domain verdict, verbatim"]
    V --> RP["Independent replay"]
    RP --> AD["Admission: ordered gates,<br/>computed claim ceiling"]
    AD -->|admitted| REG["Registry record"]
    AD -->|refused| RF["Refusal record;<br/>a repair links back"]
    REG --> REP["Report rendered under its ceiling"]
    REG --> SY["Synthesis across records<br/>under a scope frozen before opening"]
    REG --> W["Withdrawal or restore<br/>by the named authority"]
    W -->|restore| AD
```

**Authority is explicit at every step.**

- A machine step runs alone.
- An agent acts only inside the frozen protocol.
- A domain decides what concerns its science.
- The owner's word is needed for compute, freeze, publication and every outward act, each separately.
- A step whose window passes without an event raises a routed blocker to a named authority. **Silence is never a
  state.**

### What crosses the boundary with other groups

| Group | What the domain delivers | What it gets back |
| --- | --- | --- |
| SCPN Quantum Computing Systems | Domain verdicts, projections, replay receipts; reconciled measurement cases; scored forecasts | Admission receipts with computed ceilings; benchmark reports; independent replays |
| SCPN Reactor Systems | Model-selection exchange submissions, with rights per use; decisions on experiment requests | Receipts, including refusals and linked repairs; a joint withdrawal test |
| SC Neuromorphic Computing Systems | Benchmark results through its own adapter; hardware autonomy envelopes, as data | Admission and benchmark records; the laboratory bridge's action boundary honouring those envelopes |
| SCPN Systems Integration and Control | Benchmark databank v2 packages; the transparency log's signed checkpoints; oracle parameters by digest | Conformance vectors as data; a sealed public projection that the Studio Hub reads and never writes |
| Agentic Coordination, Assurance and Continuity Systems | The run journal; the custody envelope and its verifier; independent reviews and scaffold audits | Calibration reports by digest; lifecycle events |

Domain records are always referenced by digest and owner. They are never copied or re-issued.

Five of these exchanges already have one project on each side. All five are goals: nothing of them is exchanged today.

| Project of this group | Project of the other group | What will cross when it is finished |
| --- | --- | --- |
| PROBANTIA | SYNAPSE-CHANNEL | The run journal will be held in SYNAPSE-CHANNEL, and PROBANTIA will read it. |
| PROBANTIA-ADMISSION | RIGOR-FOUNDRY | RIGOR-FOUNDRY will hold the custody envelope and its verifier. PROBANTIA-ADMISSION will use both as data. |
| PROBANTIA-ADMISSION | SCPN-QC-CONTRACTS | Evidence records will come from SCPN-QC-CONTRACTS, and admission receipts will go back, both as data. |
| PROBANTIA-ADMISSION | SCPN-FUSION-CORE | Model-selection submissions with rights per use will come from SCPN-FUSION-CORE. Receipts will go back, with refusals and linked repairs, and one withdrawal will be tested together. |
| PROBANTIA-REGISTRY | SCPN-STUDIO | SCPN-STUDIO will read a sealed public projection of the records and never write one. |

## What makes this different

![Eight properties that keep the strength of a scientific claim bounded by its evidence, under the statement that existing tools do not decide how strongly a claim may be stated.](assets/sdae_differentiators.svg)

- **Claim strength is computed.** A calculus derives each claim's strength from chronology, evaluator and custodian
  independence and fixed caps. Nobody can assert a stronger claim than the evidence carries.
- **Refusal is a record.** A refused submission keeps its ground, and a repair links back to it. Both stay in the
  history.
- **Verdicts stay verbatim.** The group never restates or derives a domain's verdict.
- **Rights are evaluated per use.** A record admitted for one purpose is refused for another its rights do not cover.
  A withdrawn record needs a fresh admission to return.
- **The origin of every value is explicit.** A value is in one of four states:
  - historical, as reported;
  - conditionally recomputed;
  - independently verified;
  - blocked by a missing source.

  A registered digest alone never promotes a value from one state to another.
- **Syntheses cannot inflate.**
  - A synthesis is bound to a scope frozen before opening.
  - A simulator never replicates hardware.
  - Two records that share an acquisition are one family.
  - A missing record caps the claim.
- **The fleet is measured too.** Agents' stated confidences are scored against admitted outcomes only, and never
  ranked on labels some of them could not see.
- **Silence is never a state.** A step whose window passes without an event raises a routed blocker to a named
  authority.

**Existing tools and what they do not do.**

- Preregistration registries hold human documents.
- Provenance standards describe lineage.
- Self-driving-laboratory orchestrators run experiments.
- Benchmarks rank one metric.

**None of them decides, deterministically and per use, how strongly a scientific claim may be stated.** That decision
is this group's purpose.

## Where the programme is heading

![Each repository today, the evidence that settles its next move, and its target.](assets/sdae_programme_trajectory.svg)

| Repository | Today (2026-12-30) | Target | What settles the move |
| --- | --- | --- | --- |
| Probantia Admission | Implemented | A released admission engine whose gates and ceilings are qualified against shared conformance vectors | Conformance vectors agreed with the domains; review by a second vendor; a first submission from a domain |
| Congruentia Benchmark | Implemented | A cross-domain benchmark specification with a reference validator, adopted by the domains | Validator agreeing with the databank's own decisions; loss fixtures; synthesis reducer |
| Probantia | Implemented | A discovery cycle that closes real experiments end to end, with explicit authority | A loop that takes the next step by itself; two closed simulator cycles |
| Probantia Experiments | Implemented | One adapter per experiment, each with planted challenges | First adapter of a named experiment passing the existing checks through the protocol; planted challenges |
| Probantia Registry | Implemented | A machine-checked record graph with a public projection per audience | The CI job that checks a store of real records; the joint withdrawal test; the sealed projection read by the Studio Hub |
| Probantia Agent Calibration | Foundation | Calibration of the fleet on admitted outcomes, round after round | Two measured rounds after closed cycles |
| Probantia Laboratory Bridge | Foundation | Laboratory loops through partners' own workflow engines, read-only | Interface contract; action boundary; a partner agreement |

Tiers describe delivery, not quality. A repository moves to the next tier through its own admission gate, never by a
date.

### Build order

1. **Foundations** of all seven repositories: done on 2026-12-03, each published with its own hosted checks.
2. **The first capability** in Congruentia Benchmark: done on 2026-12-04. The units-and-windows catalogue verifier
   keeps each domain's statements verbatim and refuses a record that restates a row instead of citing it.
3. **Record model and admission** in Probantia Admission: the canonical form, the observation basis, ordered gates,
   ceilings and receipts. A prototype of all of them is released since 2026-12-30 as version 0.1.0.
4. **Benchmark validator and synthesis reducer** in Congruentia Benchmark, against the databank's own decisions.
5. **The discovery cycle** in Probantia, together with the first experiment adapter. The cycle decides from its events,
   starts a run and asks an installed experiment. A loop that takes the steps by itself and the adapter of a named
   experiment are open.
6. **The registry's validators and queries**, then the joint withdrawal test and the public projection. The store, its
   checks and the queries exist as prototypes; the test and the projection are open.
7. **Two closed cycles.** Then calibration of the fleet, and the laboratory bridge with its first partner.

Each step is a complete change: code, tests at full statement and branch coverage, documentation and evidence
together.

## Delivery status

![What each repository has published and registered on 2026-12-30, checked against the live services. Open circles are planned steps.](assets/sdae_delivery_status_2026.svg)

Every repository's foundation is published, and two public checks back it:

- **REUSE.** Each repository is registered with the REUSE API. The service's check of the current `main` reports it
  compliant.
- **OpenSSF Best Practices.** Each repository has a project at the passing level:

  | Repository | Project |
  | --- | --- |
  | Congruentia Benchmark | 17488 |
  | Probantia | 17489 |
  | Probantia Admission | 17490 |
  | Probantia Experiments | 17491 |
  | Probantia Registry | 17492 |
  | Probantia Agent Calibration | 17493 |
  | Probantia Laboratory Bridge | 17494 |

Each repository's README carries both badges, each linked to its evidence page.

Every repository's releases are archived on Zenodo, each with a DOI, and its README shows the concept DOI as a badge.
Two packages are on the Python Package Index: Probantia Admission 0.1.0 and Congruentia Benchmark 0.1.2, each file
reproducible from the tagged tree and attested by the repository's publication workflow. The other five repositories have
published the foundation release 0.0.1, a source archive without a package. Publication of their packages is planned. Each
step needs its own gate and the owner's word.

## One repository standard

![The three stages of the repository standard, Foundation, Package and Release, and what each stage carries.](assets/sdae_repository_standard.svg)

Every repository of the group is built to one enterprise standard, so whoever knows one finds everything in the same
place in all of them.

| Stage | What the repository carries |
| --- | --- |
| Foundation | Identity, legal texts with REUSE metadata, governance, architecture and threat model, native documentation, pinned read-only workflows, hash-locked tooling, repository validation controls with full coverage, and one reviewed process launcher |
| Package | Everything above, plus a typed, installable package with its capability inventory, tests through real entry points, the installed-wheel boundary, reproducible builds, guard mutation and a reproducible local release |
| Release | Everything above, plus release notes, attested publishing, a software bill of materials, provenance and an archived DOI. Each step needs its own decision |

A repository never carries a file of a stage it has not reached.

## Reading paths by role

- **Domain team:**
  1. this map;
  2. Probantia Admission's architecture and threat model;
  3. Congruentia Benchmark's architecture and its catalogue reference.
- **Reviewer:**
  1. "How to read status";
  2. "What makes this different";
  3. each repository's validation scope.
- **Laboratory:**
  1. Probantia Laboratory Bridge's README and threat model;
  2. the action boundary in its architecture.
- **Contributor:** each repository's contributing guide and its exact development environment.

## Glossary

| Term | Meaning |
| --- | --- |
| Admission | The deterministic decision whether a submission may enter the record, with its ground when refused |
| Claim ceiling | The computed maximum strength a claim may carry, with the reference it is measured against |
| Frozen scope | What a claim or synthesis covers, fixed before outcomes are opened |
| Observation basis | Whether a value is historical, conditionally recomputed, independently verified or blocked by a missing source |
| Roster | Every attempted case in a scope at a registry head |
| Replay capsule | The pinned environment that lets a frozen protocol be replayed years later |
| Autonomy ladder | The table of who may act at each step of the cycle and what evidence the step leaves |
| Units-and-windows catalogue | Each domain's statements about its case kinds, kept verbatim as rows that records cite and never restate |

## Get involved

Questions about scope, licensing or contributions: Miroslav Šotek, ANULUM, protoscience@anulum.li. All projects run
under the PROTOSCIENCE umbrella.

The figures on this page are drawn from one machine-readable catalogue,
[`assets/sdae_programme_catalogue.json`](assets/sdae_programme_catalogue.json). A repository test keeps this page,
the catalogue and the figures consistent.
