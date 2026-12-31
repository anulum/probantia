<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — unattended steps reference
-->

# The steps that need nobody

Many acts of a cycle belong to a program or to an agent: the start of a run, the opening of its outcomes, the check of the custody, the replay, the comparison, the admission, the report. `advance` takes them one after the other in a [folder of a cycle](cycle.md#keeping-a-cycle-in-a-folder), until the cycle waits for a person.

```text
probantia cycle advance FOLDER ROSTER
```

The command reads the history, finds the first act for which the cycle waits and which the roster covers, takes it and records one event. The table allows or refuses that event like any other. Then it begins again. When no such act is left, it has a messenger tell whoever let a window pass. It never gives the owner's word, answers for a named peer or confirms an answer.

## Who acts

A roster says who acts in this cycle, on this machine, without a person. It is one JSON object of the schema `probantia.cycle_roster.v1` with at most 1 MiB. It is written by hand, so any layout is taken. Every member is required, and no other is allowed.

| Member | Holds |
| --- | --- |
| `schema_id` | `probantia.cycle_roster.v1`. |
| `programs` | For each covered act the `act`, the name of an installed `program`, the `party` in whose name it acts, and the `seconds` that it may take, at most a day. |
| `run` | The absolute path of the `order` of the run and the `executor`, or null when no run is started here. |
| `messenger` | The name of an installed `program` that delivers messages, the `party` in whose name it does, the `seconds` for one delivery, and the `hours` after which the next stop is told. Null when nobody is to be told. |

A roster can name a program only for an act that the [table](../cycle-steps.md#who-may-take-which-act) leaves to an agent or a program. The role and the authority follow from the table. `start_run` and `finish_run` are taken by the launcher with the [order](run.md#what-an-order-says) of the run. The messages of the cycle runner belong to the messenger, and a failed challenge is reported with `cycle record`.

## What a program does

A package offers a program in its metadata:

```toml
[project.entry-points."probantia.acts"]
exact-comparison = "comparisons.exact:take"
```

It is a function that takes one act and says how it ended. [`probantia.act_programs`](#finding-the-programs) states its arguments and its answer. It is called in a process of its own, whose working folder is new and empty, and it is ended after its time with everything that it has started in its session. It can read the history, the files of cited records and the output of the runs. This package has [a program for each act after the run](cycle-programs.md). The [whole-cycle tutorial](../tutorials/close-a-cycle.md) has seven such programs. The files that it names in its answer are kept with the cycle, and the event cites their digests.

**Which program may decide.** Four acts are decided by a program: `check_custody`, `compare_replay`, `decide_admission` and `decide_report`. For these the freeze names one program by the digest of its distribution. The loop takes such an act only when the installed package came from exactly this archive and all its files are as they were installed. It reads both from what the installer wrote into the metadata of the package. An installer writes the digest of an archive that was named by its path or address, and none for a package from an index, so install such a program from its file:

```text
python -m pip install ./comparisons-1.0-py3-none-any.whl
```

Whether the answer counts at once or waits for a [confirmation](../cycle-steps.md#when-a-program-decides) follows from the freeze. The loop has no say in it.

## Telling a party that its window has passed

Silence is never a state. When nobody took an awaited act in time, the loop raises a blocker, and after more hours of silence it hands the blocker on to the next stop of the [route](../cycle-steps.md#when-a-window-passes): the awaited party, its group manager, the recorder. An act of the owner goes to the owner at once.

A package offers a messenger in its metadata:

```toml
[project.entry-points."probantia.messengers"]
post = "letters.post:tell"
```

It gets a message, the stop and the awaited party, delivers the message in its own way and names a file with the receipt. The addresses are its own: the cycle knows names only. The message is one JSON document of the schema `probantia.blocker.v1`:

| Member | Holds |
| --- | --- |
| `schema_id` | `probantia.blocker.v1`. |
| `cycle`, `history_sha256`, `written_utc` | The cycle, the digest of the events from which the message follows, and the time for which it was decided. |
| `act`, `step`, `role`, `authority`, `party` | The act that nobody took, and who has to take it. `party` is null when nobody holds the role yet. |
| `since`, `due` | Since when the cycle waits, and when the window ended. |
| `to`, `told_before` | Who is told now, and who was told already. |

The event cites the receipt, and the first message as well. A receipt that was cited before is refused by the table, so a messenger cannot repeat an old one. Each stop is told once.

The owner is not told about the act of a named peer. That needs the record of a deadlock between groups, which somebody has to write; `cycle record` takes it with the event.

## How the loop ends

| Exit code | Status in the report | Meaning |
| --- | --- | --- |
| 0 | `waiting` | The cycle waits for nothing that the roster covers. `waits_for` lists each awaited act with its role, its party and the end of its window. |
| 2 | `unreadable` | The folder, an event or the roster has a fault. |
| 3 | `unavailable` | The folder, an event or the roster cannot be read, or the report cannot be written. |
| 4 | `invalid_invocation` | The arguments are not those of the usage. |
| 5 | `stopped` | An act could not be taken, or was refused or has failed. `stopped` names it. |

`taken` lists every act that the call has recorded, also when it stopped afterwards. The loop goes on with nothing after an act that was refused or has failed, because a person should look at it first. The next call can.

| Code in `stopped` | Meaning |
| --- | --- |
| `another_program` | The freeze names another release for this act. |
| `no_answer` | The program or the messenger broke, took too long, or gave an answer of another form. |
| `no_run` | No run in the folder has the witness that the recorded start cites. |
| `not_admitted` | The machine does not suffice for the run. |
| `not_taken` | The act was recorded as refused or failed. |
| `program_altered` | A file of the package is not as it was installed. |
| `ambiguous_program`, `unknown_program` | More than one installed package offers the name, or none does. |
| `refused_by_the_table` | The event may not follow the others; `detail` has every reason. |
| `unavailable` | A file or a process cannot be made. |

Every other code is that of a [run](run.md#why-something-is-refused), of an [event](events.md#why-a-document-is-refused) or of a [folder](cycle.md#keeping-a-cycle-in-a-folder).

## What stays when it is ended

An event is recorded whole or not at all. The runs lie in `runs` and the working folders of the programs in `work`, both in the folder of the cycle; each attempt has its own, and none is removed. A run whose start is on record is found by its witness and closed by the next call. While its program is still at work, that call stops with `still_running`.

## What the loop does not do

- It does not check that a program says the truth. A [planted challenge](planted-cycles.md) can show whether it notices defects.
- It compares the package of a deciding program, and not the other packages that this one uses.
- It gives a program no walls. A program has the rights of whoever starts the loop.
- It believes the installer, and it believes whoever may write into the folder of the cycle.
- It believes the receipt of a messenger.
- It plans nothing. It takes what the table offers next.

## Taking the steps

::: probantia.advance

## Reading a roster

::: probantia.roster

## Finding the programs

::: probantia.act_programs

## Writing a message

::: probantia.blockers
