<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — repository foundation
-->

# Probantia

Probantia is being built to run the scientific discovery cycle with an agent fleet, asking for human authority exactly where the rules require it: cycle state machine, autonomy ladder, experiment requests, spend accounting and replay capsules. Its current executable surface is the package `probantia`, whose command keeps the events of a cycle, says in which step it is and who may act next, takes the steps that need no person, starts a run that these events allow, checks a stored run against its own documents, asks an installed experiment about folders of files, holds a proposed change of a model against the receipts of its evidence and adds up what attempts used, and repository validation tooling. It starts no program without a recorded start, sends no request and does not check who wrote an event.

Silence is never a state, and only the admission states a claim ceiling. The [steps of a cycle](cycle-steps.md) are listed with every act, window and failure state, and [`cycle state`](api/cycle.md) applies them to a file of events.

Probantia is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

Read the [tutorial](tutorials/first-report.md), the [cycle tutorial](tutorials/follow-a-cycle.md), the [folder tutorial](tutorials/keep-a-cycle.md), the [whole-cycle tutorial](tutorials/close-a-cycle.md), the [run tutorial](tutorials/record-a-run.md), the [start-a-run tutorial](tutorials/start-a-run.md), the [experiment tutorial](tutorials/ask-an-experiment.md), the [proposal tutorial](tutorials/propose-a-change.md), the [spend tutorial](tutorials/account-for-spend.md), [Architecture](ARCHITECTURE.md), [validation tooling](validation-tooling.md), [data boundaries](THREAT_MODEL.md) and the [repository boundary decision](adr/0001-repository-boundary.md).
