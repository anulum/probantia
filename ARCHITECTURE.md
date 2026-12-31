<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — repository foundation
-->

# Architecture

## Current executable surface

The checkout contains:

- the package `probantia` with the table of steps, the events of a cycle, the function that decides from them, the folder that keeps them, the loop that takes the steps which need no person, the caller of installed experiments, the launcher and the record of a run, the accounting of spend, the proposals of a changed model and their command;
- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

Seven domain components are implemented: the discovery cycle as a function of its events, the folder of a cycle with the steps that need no person and programs for those after a run, the caller that asks an installed experiment about files, the proposal of a changed model with its answer, the launcher of a run, the record of a run with its check, and the accounting of spend. The metadata records their twenty-three capabilities and nine schemas, and no claim. The requests, the bundles and the capsules are planned.

## Intended data flow

1. **Frame and freeze.** A hypothesis becomes a frame, is reviewed, and is frozen with its roles by the owner's word.
2. **Request.** The cycle asks the domain to execute; the domain accepts, declines or defers.
3. **Execution and opening.** Digital runs execute inside the frozen protocol; outcomes are opened by the custodian after the forecasts are anchored.
4. **Verdict, replay and admission.** The domain's verdict, an independent replay and admission close the cycle; a withdrawal re-enters admission on restore.

## Ownership

**This project owns** the Probantia records, implemented and planned, and their boundary rules.

**Owned elsewhere:**

| Responsibility | Owner |
|---|---|
| admission and claim ceilings | Probantia Admission |
| benchmark format and synthesis | Congruentia Benchmark |
| experiment adapters | Probantia Experiments |
| record storage and projection | Probantia Registry |
| domain execution and verdicts | the domain projects |
| the run journal and transparency log | their operators outside this group |

## Interpretation

- **Authority is explicit.** A step that needs a word waits for it; nothing infers or batches it.
- **Silence is never a state.** A missed window raises a routed blocker.

Read [the steps of a cycle](docs/cycle-steps.md) for every act and its rules, and [the documentation architecture](docs/ARCHITECTURE.md) for the records, domain rules and schema identifiers.
