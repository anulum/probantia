<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — programs reference
-->

# Programs for any study

After the run, seven acts of a [cycle](cycle.md) need no person: the opening of the outcomes, the check of the custody, the replay, its comparison, the admission, the report and the decision about it. This package has a program for each. They know nothing about a study. What they need of it stands in one document that the freeze cites, and the rest follows from the cycle.

The [loop](unattended-steps.md) takes an act with a program that the roster names. A study can replace each of them by a program of its own.

| Program | Act | What it does |
| --- | --- | --- |
| `open-run-output` | `open_outcomes` | Holds the output of the newest run against its witness and lists every file with its digest. |
| `check-run-custody` | `check_custody` | Reads all kept records again, checks the run against its documents, and compares the output with the opened one. It names the records that only a domain keeps. |
| `replay-run` | `replay_run` | Starts the same program once more after the kept order, through the same harness and on the same inputs. |
| `compare-with-experiment` | `compare_replay` | Asks the installed experiment of the study whether both results agree. |
| `decide-by-gates` | `decide_admission` | Writes the submission and lets the ten gates of [Probantia Admission](https://anulum.github.io/probantia-admission/latest/api/gates/) decide. The receipt is the record. |
| `report-within-ceiling` | `assemble_report` | Puts together what the cycle has shown, with the claim ceiling of the receipt. |
| `hold-report-to-receipt` | `decide_report` | Derives the report once more and refuses one that says more. |

## The terms of a study

The record that `freeze_protocol` cites is one JSON object of the schema `probantia.study_terms.v1` with at most 64 KiB, in any layout. The owner freezes it with the frame, so none of it can be decided after the run.

| Member | Holds |
| --- | --- |
| `schema_id` | `probantia.study_terms.v1`. |
| `experiment` | The name of the installed [experiment](experiments.md) that answers for the results. |
| `plan_sha256` | The digest of its frozen plan: the last freeze that the experiment declares. |
| `results` | The folder of the results in the working folder of the run; `.` stands for all of it. |
| `metric` | What the verdict of the domain measures, in one line. |
| `reference` | What a claim may be about: `simulator` or `physical`. |
| `use` | For what the results may be used, in the words of a rights grant: `derivative_scope`, `permitted_use`, `audience` and `purpose`. |
| `producer` | The `distribution`, the `version` and the `commit_sha` of the software of the study. |
| `gate` | The same three for the release of this package whose programs decide. The version has to be the installed one. |

The freeze names the scorer of the experiment among its `software_sha256s`, and the cycle keeps its file. The verdict of the domain is kept as well, because the gates read it.

## What the submission states

A person who fills in a submission can state what the cycle does not show. This program derives every member:

- **the counts** from what the experiment says about each planned unit;
- **the order in time** from the events: the forecasts count as sealed only when they were registered before the start of the run;
- **evaluator and custodian** from the parties of the freeze and their relation to the author;
- **the replay** from the record of its comparison;
- **the use** from the terms, and nothing beyond it.

The terms are also the trust policy that the receipt names by its digest: whoever holds the receipt can see under which terms it was given.

The only clock of a cycle is that of its recorder, and there is no custody envelope. The program states both, so the [ceiling](https://anulum.github.io/probantia-admission/latest/api/ceiling/) is `internal_development` at most. A stronger anchor needs a proof in time from outside, and no program here has one.

## The records

Each program but `decide-by-gates` writes one record of the schema `probantia.act_record.v1`. It names the act and, by their digests, everything that the answer rests on. A replay stays below `work` in the folder of the cycle with the documents of a [run](run.md#what-stands-in-the-folder). Its attempt has the name of the first one with `.replay` behind it, so what it used is accounted apart.

## When a program gives no answer

A program that lacks something, or finds something changed, ends without an answer. The loop then stops at the act with `no_answer`, records nothing and leaves the reason on the standard error:

- the run is not complete, or its folder is not as its documents say;
- the opened output is another one, or a kept record has other bytes;
- the cycle does not keep the order of the run, the scorer or the verdict;
- the installed experiment is broken, refuses the results or has another plan than the frozen one;
- the terms name another release for the gates;
- a report has another content than the cycle gives.

Two answers are refusals and are recorded: `not_reproduced`, also when the experiment cannot tell, and a report that claims another reference, another strength or another use than was admitted.

## What is not shown

- These programs are trusted no more than any other. Until somebody else has tried to fool them with a [planted challenge](../cycle-steps.md#when-a-program-decides), a peer confirms what they decide.
- The programs that decide run on the machine of the loop, with its rights.
- A withdrawal that happened elsewhere is not known to them.

::: probantia.study_terms

::: probantia.run_programs

::: probantia.admission_program

::: probantia.report_programs
