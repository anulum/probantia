<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — cycle reference
-->

# The state of a cycle

The `cycle` group of the [`probantia` command](command.md) reads recorded events and says where a cycle stands. The [steps and their rules](../cycle-steps.md) are listed on a page of their own.

```text
probantia cycle state EVENTS NOW
probantia cycle dry [SCENARIO ...]
```

- `state` reads the file `EVENTS`, one JSON array of [events](events.md), and answers for the time `NOW`, in whole seconds of UTC such as `2026-12-27T09:00:00Z`. The command reads no clock.
- `dry` goes through [invented cycles](dry-cycle.md) until everything that the table knows has been reached. With names of scenarios it goes through these only.

Each prints one JSON report. Its `status` and the exit code say how it ended:

| Status | Exit code | Meaning |
| --- | --- | --- |
| `legal` | 0 | Every event was allowed. `state` holds the state of the cycle. |
| `complete` | 0 | The dry cycle has reached everything. |
| `unreadable` | 2 | The file holds no events in the strict form. `code` and `detail` name the fault and its place. |
| `unavailable` | 3 | The file cannot be opened or read. |
| `invalid_invocation` | 4 | The arguments are not those of the usage, or `NOW` is no time or lies before the last event. |
| `refused` | 5 | An event may not follow the ones before it. `refusal` names it with every reason. |
| `incomplete` | 5 | The dry cycle has missed something. `missing` lists it. |

When the report itself cannot be written, the exit code is 3 at least.

The file is read only when it is a regular file; a symbolic link, a pipe or a device is refused. A history has at most 16 MiB.

`vouched` in a state names the acts whose program is believed without a confirmation, because the freeze cites [a planted challenge](../cycle-steps.md#when-a-program-decides) that it held.

A legal history is one whose events respect the table. Whether the named parties wrote them, and whether the cited records exist and say what they should, is not checked.

::: probantia.cycle

::: probantia.state

::: probantia.steps

::: probantia.cycle_command
