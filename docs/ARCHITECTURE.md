<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — repository foundation
-->

# Repository architecture

## Current executable tooling

**What it contains:** the repository's metadata, source-provenance, workflow, dependency-alignment, documentation, inventory and preflight controls.

**What each control does:** it inspects its fixed, declared local scope.

**What received metadata cannot do:** select another acceptance policy or grant domain authority.

Foundation qualification is in progress.

## Spend accounting

**One entry for each attempt.** An entry names its attempt, how the attempt ended and the request. It belongs to them by these names, never because its content is equal.

**Measured or missing.** Each component of an entry is a quantity with its source, unit, method and interval, or a gap with a reason. A cost that another owner has on record is named by the digest of that record and not repeated.

**Derived, never taken over.** Amounts, totals and what the budget says come from the entries. A stated account is only compared with them.

**Sets.** The arrays of a document are sets. In the canonical bytes, whose SHA-256 is the identity of an entry or a ledger, they stand in the ascending order of their members' canonical bytes.

**Content stays outside.** A collector is given the names of the members it may read. It returns numbers and words of closed lists, and its refusals name a line by its number.

**Layers.** The command stands above the groups `spend` and `describe`. Below them stand the account, the documents, the collectors and the meter, which do not import one another, then the readers of documents and lines, the values of a ledger and of an entry, their rules and the strict JSON reader. The import check of the repository holds this order.

## Intended domain boundaries

| Record | Responsibility | Required evidence |
| --- | --- | --- |
| Cycle state | Where one cycle stands | Step, frame digest, next actor, window |
| Experiment request | Asking a domain to execute | Frozen frame digest, applicability, limits, resource envelope |
| Stage transition | A permitted step | The evidence the transition requires |
| Blocker | A missed window | Route, recipient, receipt check |
| Spend entry | Resource use of one attempt | Request reference and measured use |
| Replication bundle | Independent replay | Every digest a replayer needs |
| Replay capsule | Long-term replayability | Distribution and container digests, build epoch, schema versions |

## Isolation

- **Dependency inversion.** Experiments implement the adapter protocol from Probantia Admission and register through an entry point; this repository never imports them.
- **No domain code.** Domain systems are reached by requests and their outputs arrive as data.
- **Dependencies.** A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

## Planned record schemas

- `probantia.cycle_state.v1`
- `probantia.experiment_request.v1`
- `probantia.stage_transition.v1`
- `probantia.blocker.v1`
- `probantia.spend_entry.v1`
- `probantia.replication_bundle.v1`
- `probantia.replay_capsule.v1`

`probantia.spend_entry.v1` is implemented here as a prototype, with its schema in `schemas/`. It covers the entry and the ledger that holds entries. The other six are planned identifiers, and none of them is registered or qualified here.

Read [validation tooling](validation-tooling.md) for the executable repository interfaces.
