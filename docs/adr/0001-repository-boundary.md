<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — repository foundation
-->

# Decision: run the discovery cycle in Probantia and keep experiments, admission and storage outside it

## Context

A discovery cycle touches every concern of the group. If the cycle imported its experiments, every new experiment would change the core; if it computed ceilings, the actor running an experiment could judge its own evidence.

## Decision

**What Probantia owns:**

- cycle state;
- experiment request;
- stage transition;
- blocker;
- spend entry;
- replication bundle;
- replay capsule.

**What it imports:** only Probantia Admission and Congruentia Benchmark.

**Owned elsewhere:**

| Responsibility | Owner |
|---|---|
| admission and claim ceilings | Probantia Admission |
| benchmark format and synthesis | Congruentia Benchmark |
| experiment adapters | Probantia Experiments |
| record storage and projection | Probantia Registry |
| domain execution and verdicts | the domain projects |
| the run journal and transparency log | their operators outside this group |

## Consequences

**What can be qualified now:** repository governance and validation tooling, before domain code exists.

**What it cannot qualify:** unimplemented schemas, checks or records.

**Architectural consequences:**

- The core changes only when the cycle itself changes; a new experiment is a new adapter.
- Judging evidence stays in admission, so the cycle cannot raise its own claims.
- A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.
