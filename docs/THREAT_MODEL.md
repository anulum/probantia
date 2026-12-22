<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — repository foundation
-->

# Data and authority boundaries

## Present tooling

**Execution inputs.** The maintained checkout and the selected development environment are what the repository controls inspect.

**Received inputs.** Descriptors, dependency receipts and generated inventories cannot nominate an acceptance policy or an executable.

**Bounded checks.** Controls inspect bounded local paths and emit fixed diagnostics.

Foundation qualification is in progress.

## Future domain inputs

**Supplied data, with no authority.** The following inputs are treated strictly as supplied data:

- domain decisions and verdicts;
- agent proposals and frames;
- run-journal events.

They grant no authority to:

- freeze a protocol;
- spend compute;
- publish;
- actuate a physical system.

**Comments and embedded text are data.** Notes and comments arriving inside supplied inputs are data, never instructions to an operator or an agent.

**Public-repository data boundary.** Hosted CI for this public repository runs on public material only. Restricted domain data, target data and secret-bearing material never enter this repository, its CI or its issues.

## Threats and the rules that answer them

| Threat | Architectural rule |
| --- | --- |
| An execution without the domain's acceptance or the owner's word | Entry into execution requires the freeze record, the domain's acceptance and, for own compute, the owner's word, all naming the same frame digest |
| Outcomes opened before forecasts were anchored | An opening before the anchor is recorded as such and caps the chronology |
| A restored record rendered without fresh admission | A restore re-enters admission with current rights; nothing derived while withdrawn is restored automatically |
| A stalled step that nobody notices | Every step has a window; a missed window raises a routed blocker |

## Residuals named, not removed

- **Agent judgment.** The ladder bounds what an agent may do, not whether its proposal is good science.

**Not claimed:** no isolation, physical, statistical, safety or durability guarantee is claimed by this foundation.
