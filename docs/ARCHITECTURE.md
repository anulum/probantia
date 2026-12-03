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

## Intended domain boundaries

| Record | Responsibility | Required evidence |
| --- | --- | --- |
| Cycle state | Where one cycle stands | Step, frame digest, next actor, window |
| Experiment request | Asking a domain to execute | Frozen frame digest, applicability, limits, resource envelope |
| Stage transition | A permitted step | The evidence the transition requires |
| Blocker | A missed window | Route, recipient, receipt check |
| Spend entry | Resource use | Request reference and measured use |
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

These are planned identifiers. None of them is registered or qualified here.

Read [validation tooling](validation-tooling.md) for the executable repository interfaces.
