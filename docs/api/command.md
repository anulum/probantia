<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2027 Miroslav Šotek. All rights reserved.
© Code 2020–2027 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — command reference
-->

# The probantia command

The package installs one command, named after the project. Its six subcommand groups are `cycle`, `describe`, `experiment`, `proposal`, `run` and `spend`:

```text
probantia cycle open FOLDER CYCLE
probantia cycle record FOLDER EVENT
probantia cycle advance FOLDER ROSTER
probantia cycle answer BUNDLE ACT PROGRAM RUNNER NEW_FILE
probantia cycle state EVENTS NOW
probantia cycle stamped EVENTS STAMP CERTIFICATES
probantia cycle dry [SCENARIO ...]
probantia describe
probantia experiment list
probantia experiment ask NAME FOLDER
probantia experiment compare NAME FIRST SECOND
probantia proposal check DRAFT RECORD...
probantia proposal write DRAFT FOLDER RECORD...
probantia proposal answer ANSWER FOLDER PROPOSAL [DECISION...]
probantia run harnesses
probantia run open ORDER EVENTS FOLDER
probantia run start ORDER EVENTS FOLDER
probantia run close ORDER EVENTS FOLDER
probantia run check FOLDER [MANIFEST_SHA256]
probantia spend check LEDGER
probantia --help
```

Everything after the group name goes unchanged to that group, which prints one JSON report, or its usage for `--help`, and chooses the exit code: 0 when done, 2 when an input is not valid, 3 when it is unavailable or the report cannot be written, 4 for an invalid invocation and 5 when the answer is no: an event or a folder is refused, two folders do not agree, a dry cycle misses something, a run was not admitted, not complete or is not sound, a proposal or its answer is refused, or a ledger has differences. The codes 4 and 5 stay when their report cannot be written. A missing or unknown group is an invalid invocation. See the [cycle reference](cycle.md), the [describe reference](describe.md), the [experiments reference](experiments.md), the [proposal reference](proposal.md), the [run reference](run.md) and the [spend reference](spend.md) for the groups.

::: probantia.command
