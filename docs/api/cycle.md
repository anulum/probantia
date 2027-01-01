<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2027 Miroslav Šotek. All rights reserved.
© Code 2020–2027 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — cycle reference
-->

# The state of a cycle

The `cycle` group of the [`probantia` command](command.md) keeps the events of a cycle, says where it stands and takes the steps that need nobody. The [steps and their rules](../cycle-steps.md) are listed on a page of their own.

```text
probantia cycle open FOLDER CYCLE
probantia cycle record FOLDER EVENT
probantia cycle advance FOLDER ROSTER
probantia cycle answer BUNDLE ACT PROGRAM RUNNER NEW_FILE
probantia cycle state EVENTS NOW
probantia cycle stamped EVENTS STAMP CERTIFICATES
probantia cycle dry [SCENARIO ...]
```

- `open` makes a folder that [keeps a new cycle](#keeping-a-cycle-in-a-folder), and `record` adds an event to it.
- `advance` takes [the steps that need nobody](unattended-steps.md).
- `state` reads `EVENTS`, the folder of a cycle or a file with one JSON array of [events](events.md), and answers for the time `NOW`, in whole seconds of UTC such as `2026-12-27T09:00:00Z`. It reads no clock.
- `stamped` says which events [somebody outside has seen](#what-somebody-outside-has-seen), and by when.
- `dry` goes through [invented cycles](dry-cycle.md) until everything that the table knows has been reached. With names of scenarios it goes through these only.

Each prints one JSON report. Its `status` and the exit code say how it ended:

| Status | Exit code | Meaning |
| --- | --- | --- |
| `opened` | 0 | The folder is there and keeps no event yet. |
| `recorded` | 0 | The event has joined the history. `event` holds it as it was stored, and `state` the state with it. |
| `answered` | 0 | Every case of a [planted challenge](planted-cycles.md) was given to the program. |
| `legal` | 0 | Every event was allowed. `state` holds the state of the cycle. |
| `covered` | 0 | A time stamp covers the history or its beginning. `stamped` says how much, and `later_events` how many have come since. |
| `complete` | 0 | The dry cycle has reached everything. |
| `unreadable` | 2 | The file or the folder holds no events in the strict form. `code` and `detail` name the fault and its place. |
| `unavailable` | 3 | Something cannot be opened, read or stored, or another recorder holds the folder. |
| `invalid_invocation` | 4 | The arguments are not those of the usage, or `NOW` is no time or lies before the last event. |
| `refused` | 5 | An event may not follow the ones before it; `refusal` names it with every reason. Or the program for a challenge is unknown, altered or another release; `code` says which. |
| `not_covered` | 5 | The time stamp is about something else, is broken or leads to none of the certificates. |
| `clocks_disagree` | 5 | The stamp covers events, but the recorder dated the last of them after the moment at which the authority had seen it. |
| `incomplete` | 5 | The dry cycle has missed something. `missing` lists it. |

When the report itself cannot be written, the exit code is 3 at least.

The file is read only when it is a regular file; a symbolic link, a pipe or a device is refused. A history has at most 16 MiB.

`vouched` in a state names the acts whose program is believed without a confirmation, because the freeze cites [a planted challenge](../cycle-steps.md#when-a-program-decides) that it held.

A legal history is one whose events respect the table. Whether the named parties wrote them, and whether the cited records exist and say what they should, is not checked.

## What somebody outside has seen

A history dates its own events, and whoever may write into the folder can replace it by another legal one. The state prints `history_sha256`, which names every event with its time. A [time stamp](cycle-programs.md#when-the-forecasts-were-registered) over this digest shows that the history stood there, event by event, when the authority answered:

```sh
openssl ts -query -digest HISTORY_SHA256 -sha256 -cert -out head.tsq
curl -sS -H "Content-Type: application/timestamp-query" --data-binary @head.tsq ADDRESS > head.tsr
probantia cycle stamped cycle head.tsr certificates.pem
```

The authority sees the digest and nothing of the cycle. Later events do not harm a stamp: it covers the beginning that it was made for, and the answer says how many events came after. When one of the covered events was changed, left out or added later, the stamp covers nothing any more, and the answer is `not_covered`.

Keep the answers outside the folder of the cycle, where somebody else holds them too. A missing stamp proves nothing, so agree beforehand after which acts one is made. A stamp says nothing about the truth of an event, only that it was there, and the package asks no authority itself.

## Keeping a cycle in a folder

A history can be kept by anybody as one JSON array. The folder does it with less to go wrong: each event is a file of its own, and nothing is ever replaced.

| Name | Holds |
| --- | --- |
| `cycle.json` | The name of the cycle. |
| `events/00000001.json` and so on | One event each, in canonical JSON, named by its place in the history. |
| `records/` | The files of cited records, each named by its SHA-256, as far as they were given, and the order of each run that the loop has started. |
| `runs/`, `work/` | What the [unattended steps](unattended-steps.md) leave. |

`record` takes an event as one JSON object in any layout, without `cycle`, `sequence` and `recorded_utc`. The recorder states these three: the time is that of its own clock, so nobody states a time about himself. Wherever the event holds a digest, it can say `{"$file": "plan.md"}` instead. The path leads to a file below the folder of the event. The recorder computes the digest and keeps the bytes in `records`. A digest that is written out is taken as it is, because a domain keeps its own records.

The table then allows or refuses the event. A refused one leaves nothing behind. An allowed one appears whole or not at all, after the files that it names, so a recorder that is ended leaves at most a file that no event cites. One recorder at a time adds to a folder.

| Code | Exit code | Meaning |
| --- | --- | --- |
| `already_there` | 2 | The path of a new cycle is taken. |
| `altered` | 2 | An event or a record is not as it was written, or an event belongs to another cycle or place. |
| `event_missing` | 2 | The events are not numbered from one without a gap. |
| `file_too_large` | 2 | A file has more than 16 MiB. |
| `invalid_reference` | 2 | An object with `$file` has another member, or its path is no text. |
| `not_a_cycle` | 2 | The folder has no `cycle.json` in its form, or lacks one of its folders. |
| `not_regular_file` | 2 | A path leads to a folder, a pipe, a socket or a device, or a link lies on it. |
| `path_outside` | 2 | A path is not a plain one below the folder of the event. |
| `unexpected_entry` | 2 | `events` or `records` holds something that no cycle has. |
| `file_unavailable` | 3 | A file cannot be read. |
| `still_recording` | 3 | Another process adds an event. |
| `unavailable` | 3 | The folder cannot be made, or the event cannot be stored. |

A fault of the event itself has a [code of its own](events.md#why-a-document-is-refused).

**What the folder cannot show.** Nothing in it is signed. Whoever may write into it can take the last events away or write another history that is legal. The state in a report has the digest of the whole history, `history_sha256`. Keep the last one elsewhere, and a changed history shows.

The [tutorial](../tutorials/keep-a-cycle.md) goes through all of this.

::: probantia.cycle_folder

::: probantia.cycle

::: probantia.state

::: probantia.steps

::: probantia.cycle_command
