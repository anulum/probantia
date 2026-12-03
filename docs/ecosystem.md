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

The **Scientific Discovery and Experimentation** group builds the machinery of a scientific discovery loop. A
hypothesis becomes a frozen protocol. The protocol is executed by the domain that owns the science. The outcomes are
opened only after the forecasts are anchored, and each domain's verdict is carried verbatim. An independent engine
then decides what the evidence may claim and how strongly. Every step leaves a record that someone else can check.

It serves:
- **domain teams** that want their models compared and their claims bounded by evidence;
- **laboratories** that want to close a loop without handing over their equipment;
- **reviewers** who need to see why a claim carries the strength it does;
- **operators of an agent fleet** who need the fleet itself measured.

_Last reviewed: 2026-12-03. Status describes the documented delivery boundary of each repository, not a
qualification of any scientific result._

**In one sentence:** the group never owns a domain model, simulator or oracle. It owns the rules and records that let
evidence from those domains be admitted, compared, synthesised and traced, with every claim's strength **computed, not
asserted**.

## How to read status

| Label | Meaning on this page |
| --- | --- |
| **Foundation** | A repository at the enterprise Tier 0 standard exists on `main` and is published. It holds validation tooling, governance and documentation, and an independent scaffold audit has passed. Domain capabilities and claims are empty |
| **Architecture documented** | A written, reviewed design and its interfaces exist, such as a specification or a build plan. Implementation, qualification and release are separate milestones |
| **Implemented** | A domain capability is exercised through the repository's real entry points with tests. Its evidence maturity is stated in the repository's metadata |
| **Planned** | An adopted responsibility; no implementation is announced |

Architecture and delivery are separate axes. A reviewed specification, a passing test suite, an admitted record and an
independently replicated result each establish different facts. Releases and package
publication are separate decisions.

## Where your team fits

| You are | You produce or consume | Start with |
| --- | --- | --- |
| A domain team (quantum, reactor, neuromorphic, control) | Submissions of your verdicts, projections and replay receipts; benchmark cases and reports | [Probantia Admission](#probantia-admission), [Congruentia Benchmark](#congruentia-benchmark) |
| A laboratory or facility | Read-only observation manifests and verdict references | [Probantia Laboratory Bridge](#probantia-laboratory-bridge) |
| A reviewer or evaluator | Admission receipts with computed claim ceilings; replays | [Probantia Admission](#probantia-admission), [Probantia Registry](#probantia-registry) |
| An agent-fleet operator | Calibration reports and measured reviewer independence | [Probantia Agent Calibration](#probantia-agent-calibration) |
| An experiment designer | Frames, experiment requests and adapters | [Probantia](#probantia), [Probantia Experiments](#probantia-experiments) |

## Programme overview

Seven repositories, each with one responsibility. Dependencies run one way only, and only through pinned releases,
never through a sibling's source tree.

| Repository | Responsibility | Imports | Status (2026-12-03) |
| --- | --- | --- | --- |
| <a id="probantia-admission"></a>[**PROBANTIA-ADMISSION**](https://github.com/anulum/probantia-admission) | Record identity and canonical form; ordered admission gates; computed claim ceilings; receipts; the experiment adapter protocol; golden vectors | none of the group's repositories | Foundation; build plan reviewed |
| <a id="congruentia-benchmark"></a>[**CONGRUENTIA-BENCHMARK**](https://github.com/anulum/congruentia-benchmark) | Cross-domain benchmark case and report format; reference validator; loss fixtures; units-and-windows catalogue; claim-synthesis reducer | Probantia Admission | Foundation; format and synthesis rule reviewed by four domains |
| <a id="probantia"></a>[**PROBANTIA**](https://github.com/anulum/probantia) | The discovery cycle: state machine under the autonomy ladder, experiment requests, routed blockers, run-journal client, stage launcher, spend accounting, replication bundles, replay capsules | Probantia Admission, Congruentia Benchmark | Foundation; autonomy ladder reviewed cross-vendor |
| <a id="probantia-experiments"></a>[**PROBANTIA-EXPERIMENTS**](https://github.com/anulum/probantia-experiments) | Discovery-side experiment adapters: inspectors that never recompute domain decisions, planted challenges, intake validators, independent scorers | Probantia Admission, Congruentia Benchmark | Foundation |
| <a id="probantia-registry"></a>[**PROBANTIA-REGISTRY**](https://github.com/anulum/probantia-registry) | The append-only, content-addressed record graph; signed dispositions; intake provenance; rosters; the generated public projection | Probantia Admission, Congruentia Benchmark (in CI) | Foundation |
| <a id="probantia-agent-calibration"></a>[**PROBANTIA-AGENT-CALIBRATION**](https://github.com/anulum/probantia-agent-calibration) | The agent fleet measured as a scientific instrument: forecast bindings, cohorts, calibration reports, playbooks, reviewer independence | Probantia Admission, Congruentia Benchmark | Foundation |
| <a id="probantia-laboratory-bridge"></a>[**PROBANTIA-LABORATORY-BRIDGE**](https://github.com/anulum/probantia-laboratory-bridge) | Read-only bridge to partner laboratories: requests out; manifests, verdict references and receipts back; typed unavailability; the action boundary | Probantia Admission | Foundation |

### Dependency graph

```mermaid
flowchart LR
    A["Probantia Admission<br/>records · gates · ceilings"]
    B["Congruentia Benchmark<br/>format · validator · synthesis"]
    P["Probantia<br/>discovery cycle"]
    E["Probantia Experiments<br/>adapters"]
    R["Probantia Registry<br/>record graph (data)"]
    G["Probantia Agent Calibration"]
    L["Probantia Laboratory Bridge"]
    B --> A
    P --> A
    P --> B
    E --> A
    E --> B
    R -. "validators in CI" .-> A
    R -. "validators in CI" .-> B
    G --> A
    G --> B
    L --> A
    P -. "loads adapters by entry point<br/>(never imports them)" .-> E
```

Arrows point from a repository to what it imports. Dotted arrows are not imports: the registry's CI runs the
validators, and the cycle discovers experiment adapters through the protocol that Probantia Admission defines.

## Processes and interfaces

### The discovery cycle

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
- A step whose window passes without an event raises a routed blocker. **Silence is never a state.**

### What crosses the boundary with other groups

| Group | What the domain delivers | What it gets back |
| --- | --- | --- |
| SCPN Quantum Computing Systems | Domain verdicts, projections, replay receipts; reconciled measurement cases; scored forecasts | Admission receipts with computed ceilings; benchmark reports; independent replays |
| SCPN Reactor Systems | Model-selection exchange submissions, with rights per use; decisions on experiment requests | Receipts, including refusals and linked repairs; a joint withdrawal test |
| SC Neuromorphic Computing Systems | Benchmark results through its own adapter; hardware autonomy envelopes, as data | Admission and benchmark records; the laboratory bridge's action boundary honouring those envelopes |
| SCPN Systems Integration and Control | Benchmark databank v2 packages; the transparency log's signed checkpoints; oracle parameters by digest | Conformance vectors as data; a sealed public projection that the Studio Hub reads and never writes |
| Agentic Coordination, Assurance and Continuity Systems | The run journal; the custody envelope and its verifier; independent reviews and scaffold audits | Calibration reports by digest; lifecycle events |

Domain records are always referenced by digest and owner. They are never copied or re-issued.

## What makes this different

- **Claim strength is computed.** A calculus derives each claim's strength from chronology, evaluator and custodian
  independence and fixed caps. Nobody can assert a stronger claim than the evidence carries.
- **Refusal is a record.** A refused submission keeps its ground, and a repair links back to it. Both stay in the
  history.
- **Verdicts stay verbatim.** The group never restates or derives a domain's verdict.
- **Rights are evaluated per use.** A record admitted for one purpose is refused for another its rights do not cover.
  A withdrawn record needs a fresh admission to return.
- **The origin of every value is explicit.** Historical as reported, conditionally recomputed, independently verified
  and blocked by a missing source are four different states. A registered digest alone never promotes a value.
- **Syntheses cannot inflate.**
  - A synthesis is bound to a scope frozen before opening.
  - A simulator never replicates hardware.
  - Two records that share an acquisition are one family.
  - A missing record caps the claim.
- **The fleet is measured too.** Agents' stated confidences are scored against admitted outcomes only, and never
  ranked on labels some of them could not see.

**Existing tools and what they do not do.** Preregistration registries hold human documents. Provenance standards
describe lineage. Self-driving-laboratory orchestrators run experiments. Benchmarks rank one metric. **None of them
decides, deterministically and per use, how strongly a scientific claim may be stated.** That decision is this
group's purpose.

## Where the programme is heading

| Repository | Today (2026-12-03) | Target | What settles the move |
| --- | --- | --- | --- |
| Probantia Admission | Foundation | A released admission engine whose gates and ceilings are qualified against shared conformance vectors | Implemented record model and gates; mutation-tested rules; cross-vendor review; local release |
| Congruentia Benchmark | Foundation | A cross-domain benchmark specification with a reference validator, adopted by the domains | Validator agreeing with the databank's own decisions; loss fixtures; synthesis reducer |
| Probantia | Foundation | A discovery cycle that closes real experiments end to end, with explicit authority | Dry cycle reaching every state; two closed simulator cycles |
| Probantia Experiments | Foundation | One adapter per experiment, each with planted challenges | First adapter passing the existing checks through the protocol |
| Probantia Registry | Foundation | A machine-checked record graph with a public projection per audience | Append-only CI; the joint withdrawal test; the sealed projection read by the Studio Hub |
| Probantia Agent Calibration | Foundation | Calibration of the fleet on admitted outcomes, round after round | Two measured rounds after closed cycles |
| Probantia Laboratory Bridge | Foundation | Laboratory loops through partners' own workflow engines, read-only | Interface contract; action boundary; a partner agreement |

Tiers describe delivery, not quality. A repository moves to the next tier through its own admission gate, never by a
date.

### Build order

1. **Foundations** of all seven repositories: done on 2026-12-03, each published with its own hosted checks.
2. **Record model and admission** in Probantia Admission: the canonical form, the observation basis, ordered gates,
   ceilings and receipts.
3. **Benchmark validator and synthesis reducer** in Congruentia Benchmark, against the databank's own decisions.
4. **The discovery cycle** in Probantia, together with the first experiment adapter.
5. **The registry's validators and queries**, then the joint withdrawal test and the public projection.
6. **Two closed cycles.** Then calibration of the fleet, and the laboratory bridge with its first partner.

Each step is a complete change: code, tests at full statement and branch coverage, documentation and evidence
together.

## One repository standard

Every repository of the group is built to one enterprise standard, so whoever knows one finds everything in the same
place in all of them.

| Stage | What the repository carries |
| --- | --- |
| Foundation | Identity, legal texts with REUSE metadata, governance, architecture and threat model, native documentation, pinned read-only workflows, hash-locked tooling, repository validation controls with full coverage, and one reviewed process launcher |
| Package | Everything above, plus a typed, installable package with its capability inventory, tests through real entry points, and a reproducible local release |
| Release | Everything above, plus release and attested publishing. Each step needs its own decision |

A repository never carries a file of a stage it has not reached.

## Reading paths by role

- **Domain team:**
  1. this map;
  2. Probantia Admission's architecture and threat model;
  3. Congruentia Benchmark's architecture.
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

## Get involved

Questions about scope, licensing or contributions: Miroslav Šotek, ANULUM, protoscience@anulum.li. All projects run
under the PROTOSCIENCE umbrella.
