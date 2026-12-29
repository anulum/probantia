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

- the package `probantia` with the accounting of spend and its command;
- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

One domain component is implemented, the accounting of spend. The metadata records its four capabilities and its schema, and no claim. The cycle, requests, blockers, bundles and capsules are planned.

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

Read [the documentation architecture](docs/ARCHITECTURE.md) for the planned records, domain rules and schema identifiers.
