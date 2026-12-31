<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — planted cycles reference
-->

# Cycles of a planted challenge

A program that decides an act of a [cycle](cycle.md) is believed only when it has shown that it notices defects that its author has not seen. For that somebody else makes cycles, plants defects in some of them and [seals](https://anulum.github.io/probantia-experiments/latest/api/challenge/) all of them as a challenge. This command gives them to the program and writes down what it did with each.

```text
probantia cycle answer BUNDLE ACT PROGRAM RUNNER NEW_FILE
```

| Argument | Is |
| --- | --- |
| `BUNDLE` | The folder that was handed over, with `set.json` and `cases/`. |
| `ACT` | One of the four acts that a program decides: `check_custody`, `compare_replay`, `decide_admission` or `decide_report`. |
| `PROGRAM` | The name of the installed program. |
| `RUNNER` | Who runs it: a name of at most 64 lowercase letters, digits, dots, dashes and underscores. It must be neither the planter nor whoever made the cases, or the score vouches for nothing. |
| `NEW_FILE` | Where the answers go. A file that is there is never replaced. |

## A case

A case is the folder of a cycle that waits for the act, as a `tar` archive without compression:

```text
tar --create --file=case.tar --directory=CYCLE .
```

Only folders and regular files are taken from it. The freeze of the cycle has to name the release that the set tests, for the act in question. The archives of one set have at most 16 MiB each and 64 MiB together, as the challenge allows.

## What happens with it

Each case is unpacked into a new folder, which is removed afterwards. The [loop](unattended-steps.md) then takes the act as in every other cycle, and the program has an hour for it. The key of the challenge is not asked for.

| Answer | Meaning |
| --- | --- |
| `accepted` | The act was taken with the outcome that lets the cycle go on: `recorded`, `reproduced`, `admitted` or `admissible`. |
| `refused` | The act was taken with another outcome, or the program gave no answer. Either way nothing goes on. |
| `unanswered` | The program never saw the case. The report states the reason. |

A program that ends on every case refuses every planted one, and every sound one too. The score counts those as false alarms.

| Reason | Meaning |
| --- | --- |
| `no_archive` | The file is no archive of this form, or it is cut. |
| `not_regular_file`, `path_outside` | The archive holds a link or a device, or a path that leads out of the folder. |
| `not_legal` | The events may not follow each other. |
| `not_awaited` | The cycle does not wait for the act. |
| `another_program` | The freeze names another release for the act. |

Any other reason is the code with which the folder of a cycle or the loop refuses, such as `altered` for a record with other bytes than its name says. The loop notices that before any program is called, so such a defect tests no program.

## The answers

`NEW_FILE` has the form `probantia_experiments.planted_challenge_answers.v1`. The [score](https://anulum.github.io/probantia-experiments/latest/api/challenge/#the-score) of Probantia Experiments opens the key and says whether the program held. A freeze can cite this score for exactly the tested release.

The report counts the answers and names the digests of the set and of the file. The command returns `0` when every case was given to the program, whatever the answers are; `2` when the set has a fault or a case has other bytes than its name says; `3` when a file cannot be read or written, `4` for an invalid invocation, and `5` when the program is unknown, was altered or is another release than the set tests.

## What is not shown

- **Who planted the defects.** The names in the set and in the answers are what somebody wrote.
- **The order in time.** That the answers were there before the key was opened has to be shown by a registry of records.
- **More than the case.** A program that notices the planted defects can miss others.

::: probantia.planted_cycles
