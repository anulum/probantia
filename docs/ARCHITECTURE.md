<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2027 Miroslav Šotek. All rights reserved.
© Code 2020–2027 Miroslav Šotek. All rights reserved.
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

## The discovery cycle

![The sixteen steps of a discovery cycle, each with its window, its acts in the colour of the authority that may take them, and its failure states.](assets/probantia_cycle_steps.svg)

**A table and a function.** The [sixteen steps](cycle-steps.md) are data. One function reads the events of a cycle in their order and applies the table to them. It answers with the state after the last event, or with the first event that is refused and every reason for it.

**Nothing is hidden.** The function reads no clock, file or network. The time is an argument, the order is the order of the list, and the same events give the same answer. The digest of their canonical form identifies the history.

**The past is fixed.** What an event did follows from the events before it. A later event adds to the history and changes no earlier meaning, and a repair names the refusal that it answers.

**A program is not believed because it is a program.** Four acts are decided by one. The freeze names it by its digest and may cite a planted challenge that it held. Without such a challenge a named peer confirms each answer before anything rests on it, and a program that misses planted defects during a cycle loses the trust for the rest of it.

**Digests are opaque.** An event cites its records by digest. Nothing here opens a record or verifies who wrote an event. That is the work of the package that owns the record and of whoever keeps the history.

## The folder of a cycle and its unattended steps

**One recorder.** Events come from many parties, and one program writes them down. It gives each its number and its time and asks the function whether the event may follow. The function stays free of files and clocks.

**A loop without a plan.** The loop takes what the table offers next, as long as the roster covers it, and records each act as an event. It keeps no state of its own: whoever ends it loses nothing, and the next call reads where the cycle stands.

**Programs in their own processes.** A program is found by its entry point and never imported by the loop. It gets the history and the records, works in an empty folder and answers once. Everything that it leaves is an input that the table judges.

**A message is a step too.** When nobody took an awaited act in time, a function says from the same events who has to be told. An installed messenger delivers the message and gives a receipt, and the event cites both. It knows the addresses; the cycle knows names.

**The freeze decides who may decide.** For the four deciding acts the loop compares the installed release with the one in the freeze. What the answer is worth then follows from the table.

## The programs for any study

**One document for what does not follow.** A study freezes its terms: the experiment, its plan, the use of the results and what a claim may be about. Everything else that an admission has to state is derived from the cycle, so nobody can state it otherwise.

**The experiment stays outside.** Whether two results agree, and how many units were scored, is asked of the installed experiment through the adapter protocol. The programs hold its plan against the frozen one and import no study.

**The weakest true statement.** There is no custody envelope, and the recorder's clock is the only one unless the study froze whose time stamp it trusts. The submission says so, and the gates compute the ceiling from that. The signature of a stamp is checked by the system's `openssl`; the package computes none.

**A challenge meets the same loop.** The cycles of a planted challenge are taken by the same code as every other cycle, so nothing about the call tells a program that it is tested.

**No answer instead of a guess.** A program that finds something changed or missing ends with the reason. Its act then stays open, and a person looks.

## The record of a run

**Two witnesses and a manifest.** One document is stored before a program starts and one after its end. The manifest names both, and the spend entry, by their digests. The [cycle](cycle-steps.md) cites them when it records the start and the end of an execution.

**Images, not paths.** A folder is described by the names, sizes and digests of what is in it. Where it lies is not written down, so an image can be compared on another machine.

**Refusals are documents.** A machine that offers too little leaves the same first document as any other, with every shortfall in it. It can therefore be counted.

**States follow.** Whether a run is complete, failed or incomplete is computed from the two witnesses. Neither the caller nor the manifest chooses it, and the check computes it again.

**Once and whole.** Each document is written into a file without a name, which then gets its name in one step. A name that exists is never replaced, so a broken writing leaves an unfinished run and no half document.

## Starting a run

**The events decide.** The launcher starts nothing that the recorded events of a cycle do not allow. It applies the same function as everybody else to them, and takes the digest of the frozen frame and that of the request from them. The order cannot state either.

**Two steps, with a record between them.** Opening a run stores its first document. Only a start on record that cites this document lets the program start. The launcher writes no event itself.

**The harness is found, never imported.** A package names its harness in its own metadata. The launcher loads it in a process of its own, so what it breaks there is not broken here. The process gets the call as one document and answers with one. Whatever is not such an answer means that nobody saw the end.

**Everything is compared again.** The machine, the kernel, the harness and the images of the folders at the start must be those of the opening.

**One launcher at a time.** The folder of a run is locked by the launcher and by the process of the harness. A run can therefore be closed by somebody else only when both are gone.

**Isolation is the work of the harness.** The launcher bounds the time of the harness, ends its group of processes and measures what they used. It takes nothing away from the program.

## Installed experiments

**Found, never imported.** A package that holds an experiment names it in the entry point group `probantia.experiments`. Finding it reads metadata and runs nothing of the package. A name in two packages is refused, because a guess would ask the wrong one.

**Asked, then trusted with its own field only.** An experiment answers about whole folders in its own words: accepted or refused, what became of every planned unit, one outcome, and whether two folders agree. The check of Probantia Admission asks everything twice over copies. Only answers that passed it are printed.

**A broken experiment says nothing.** An experiment that raises an exception, changes its answer or writes into the files has a fault. That is never reported as a refusal of the files.

## Proposals of a changed model

**Held against the receipts.** A draft names its effects, and each effect the receipts behind it. The check compares what is claimed with what each receipt allows, and lists every fault.

**Two records, two roles.** The proposal and the answer are nodes of Probantia Admission, stored under their digests with their edges. The role that proposed cannot answer.

**No model is changed.** The owner of the model decides, and changes it outside this package.

## Spend accounting

**One entry for each attempt.** An entry names its attempt, how the attempt ended and the request. It belongs to them by these names, never because its content is equal.

**Measured or missing.** Each component of an entry is a quantity with its source, unit, method and interval, or a gap with a reason. A cost that another owner has on record is named by the digest of that record and not repeated.

**Derived, never taken over.** Amounts, totals and what the budget says come from the entries. A stated account is only compared with them.

**Sets.** The arrays of a document are sets. In the canonical bytes, whose SHA-256 is the identity of an entry or a ledger, they stand in the ascending order of their members' canonical bytes.

**Content stays outside.** A collector is given the names of the members it may read. It returns numbers and words of closed lists, and its refusals name a line by its number.

## Layers

The command stands above its groups `cycle`, `describe`, `experiment`, `proposal`, `run` and `spend`. Below the group `run` stands the launcher, which uses the cycle, the record of a run and the meter of the accounting. The experiment group stands above the caller of experiments, which rests on Probantia Admission. The proposal group stands above the reader of its two documents, and this above the check of a draft against its receipts, which rests on Probantia Admission too. In the cycle, the dry cycle stands above the made-up events, and these above the function. Below the function lie its judgement of one event, the state it hands out, the events and the table of steps. In the record of a run, the writer, the check and the call of a harness do not import one another. Below them stand the files of a stored run, the documents as JSON, the offer of the machine and the images of folders. Both use the spend entry, and never the reverse. In the accounting, the account, the documents, the collectors and the meter do not import one another. Below them stand the readers of documents and lines, the values of a ledger and of an entry, and their rules. All three stand on the strict JSON reader and on one way to open a regular file. Harnesses and experiments are found by one reader of entry points. The import check of the repository holds this order, and refuses an import of the package that holds the group's experiments.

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

- **Dependency inversion.** Experiments implement the adapter protocol from Probantia Admission and register in the entry point group `probantia.experiments`, harnesses in `probantia.harnesses`, programs that take an act in `probantia.acts` and messengers in `probantia.messengers`. This repository never imports them. All but the experiments are loaded by their name in a process of their own.
- **No domain code.** Domain systems are reached by requests and their outputs arrive as data.
- **Dependencies.** A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

## Record schemas

- `probantia.cycle_state.v1`
- `probantia.experiment_request.v1`
- `probantia.stage_transition.v1`
- `probantia.blocker.v1`
- `probantia.spend_entry.v1`
- `probantia.run_record.v1`
- `probantia.run_order.v1`
- `probantia.replication_bundle.v1`
- `probantia.replay_capsule.v1`
- `probantia.model_update.v1`
- `probantia.cycle_roster.v1`

`probantia.stage_transition.v1`, `probantia.cycle_roster.v1`, `probantia.blocker.v1`, `probantia.spend_entry.v1`, `probantia.run_record.v1`, `probantia.run_order.v1` and `probantia.model_update.v1` are implemented as prototypes, hosted in `schemas/` and shipped in the package. They are the form of one event; the roster that says who acts without a person; the message about a window that has passed; the entry of one attempt with the ledger that holds entries; the three documents of a run; the order from which one is started; and the draft of a proposed change of a model with the answer to it. The other four are planned identifiers. None of the eleven is registered.

Read [validation tooling](validation-tooling.md) for the executable repository interfaces.
