<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2027 Miroslav Šotek. All rights reserved.
© Code 2020–2027 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — repository foundation
-->

# Validation

This checkout's repository foundation is under qualification. Another repository's tests or coverage do not qualify it.

**Not qualified here:**

- any schema of a cycle state, request, bundle or capsule;
- what a program does while it runs, beyond the folders that its run names;
- any request, bundle or capsule;
- any program that takes an act of a real cycle;
- any discovery cycle that was run.

## Maintained scope

The Python repository controls and their dedicated tests are enrolled in:

- Ruff linting and formatting;
- strict mypy;
- native NumPy-style documentation;
- statement and branch coverage.

**Coverage target:** full meaningful coverage of every maintained source file.

**Test surface:** each repository control exposes a public entry point tested on both success and refusal paths.

## Discovery cycle

The cycle of steps is `probantia.cycle.cycle_state`, run as `probantia cycle state` and `probantia cycle dry` through the command module `probantia.command`.

**What its tests establish** (`tests/test_steps.py`, `tests/test_event_json.py`, `tests/test_cycle.py`, `tests/test_cycle_rules.py`, `tests/test_program_trust.py`, `tests/test_cycle_properties.py`, `tests/test_dry_cycle.py`, `tests/test_cycle_command.py`):

- the table of the package and the published steps in `docs/cycle-steps.md` are equal row by row, so neither changes alone;
- the reader of events and the hosted JSON Schema give one answer for every kind of event with a member removed, added or given another type;
- one whole cycle, written by hand with four parties, is legal, and each of its windows, blockers, repairs and refusals gives the state that the tests write out;
- each of the first eight rules refuses or records what breaks it, and each refusal has a legal neighbour that differs in the one fact;
- what a program decided is provisional until a named peer confirms it, unless the freeze vouches for the program by a challenge that held, that tested exactly this program and that neither the planter nor the realiser ran; every other challenge gives the same states as none; a program that fails a challenge during a cycle is believed no longer, and after an admission only the party with the rights answers;
- for random walks, every act that the state offers is accepted and no other, a further event changes no earlier meaning, and an independent statement of the rules finds nothing in an accepted history;
- the dry cycle reaches everything that the published steps list, and misses something as soon as one of its scenarios is left out;
- the command ends with its own exit code for a legal, a refused, an unreadable and an unavailable file, in real processes.

**Limits.** All events of the tests are invented. The function takes an event as it is stated: who wrote it, and whether a cited record exists and says what it should, is not checked. A legal history is one whose order and authority were right, not one whose science was.

## Act programs

Programs that take an act are found and identified by `probantia.act_programs`.

**What its tests establish** (`tests/test_advance.py`), with packages laid as an installer lays them:

- a program is found by its one name, and two packages with one name are refused;
- the digest of the archive is given only as long as every listed file is there and has its digest; a changed file and a missing one are noticed;
- a package whose installer wrote no digest has none.

**Limits.** The notes of the installer are believed. No package of an index was installed in these tests.

## Blocker messages

Whether somebody has to be told that a window has passed is decided by `probantia.blockers`.

**What its tests establish** (`tests/test_blockers.py`, `tests/test_blocker_form.py`, and `tests/test_advance.py` with installed messengers):

- in drawn cycles with long silences, every message that is due gives an event that the table allows, and no overdue act is left without one;
- a silent peer, its group manager and the recorder are told in this order, once each, with the declared hours between them; the owner is told at once about the owner's own act, and never about that of a peer;
- a message is compared with one written by hand, and every drawn one has the form of the hosted JSON Schema;
- a messenger that breaks, gives no path, or gives a receipt for the second time leaves no event.

**Limits.** The messengers of the tests write a file. No message went over a network.

## Cycle folder

The history of a cycle is kept by `probantia.cycle_folder`, run as `probantia cycle open` and `probantia cycle record`.

**What its tests establish** (`tests/test_cycle_folder.py`):

- the whole hand-written cycle, recorded event by event, gives the same history and after each event the same state as the function gives for the file;
- drawn acts after a part of a legal cycle are taken or refused as the function says, and a refused event leaves nothing;
- a gap, a stranger, another layout, another place, another cycle, other bytes of a record and a link are each refused by name, and nothing is added to such a folder;
- of eight processes with the same first event one records it;
- a recorder that the system ends while it writes leaves no half event, and the next one goes on;
- the recorded time is that of the recorder's clock, and an event that states a time is refused.

**Limits.** Events that were taken from the end leave a shorter legal history; only the digest of the history shows it.

## Cycle roster

Who acts without a person is read by `probantia.roster`.

**What its tests establish** (`tests/test_advance.py`, `tests/test_roster_form.py`):

- a roster can name a program for every act of the table that an agent or a program may take, but for the launcher and the messages, and for no other;
- the reader and the hosted JSON Schema refuse the same documents.

## Unattended steps

The loop is `probantia.advance`, run as `probantia cycle advance`.

**What its tests establish** (`tests/test_advance.py`), with installed programs, real processes and a real run that adds two numbers:

- once a run may start, the loop goes on to the report by itself, but for the verdict of the domain, when a challenge vouches for the programs; without one it stops at the first confirmation;
- a program of another release, a changed one and a missing one decide nothing;
- a program that breaks, ends its process, never ends, answers too long, in another form or with a file outside of its folder leaves no event;
- a refusal of the table, a failed run and a replay that does not agree stop the loop, and what was recorded stays;
- a loop that is ended while the program of the run is at work is continued by the next call, with the same run;
- a run that was closed and not recorded is recorded and not repeated.

- the tutorial of a whole cycle, `docs/tutorials/close-a-cycle.md`, is run as a test: a small simulated study goes from the hypothesis to the decision about its report, through a real run, a real replay and the gates of Probantia Admission.

**Limits.** The programs are small ones made for the tests and the tutorial. Those of the package have the sections below.

## Study terms

What a study freezes for the programs of its cycle is read by `probantia.study_terms`.

**What its tests establish** (`tests/test_study_terms.py`):

- each member is read as it stands, and each listed fault has its own code; the hosted JSON Schema refuses the same documents but for a path that is no plain one;
- every record that the programs write in a whole cycle has the form of the hosted schema, and none lacks a member or has one more.

## Run programs

The opening, the custody, the replay and its comparison are `probantia.run_programs`.

**What its tests establish** (`tests/test_run_programs.py`, `tests/test_cycle_programs.py`), with real runs, a real harness and an installed experiment:

- the loop leads a study of which the programs know nothing but its terms from its run to the decision about its report;
- a replay whose numbers waver is not reproduced, and the record names what differs;
- each program gives the same answer when it is called once more on the same cycle;
- a changed output, a changed or missing record, a replay that lies elsewhere or breaks, a broken experiment and one with another plan end the program with the reason;
- the run itself, a copy of it and the replay of another run are no replay.

**Limits.** The experiment of the tests compares a few weights. No cycle with real evidence was run.

## Admission program

The submission of a cycle is written and decided by `probantia.admission_program`.

**What its tests establish** (the same files):

- a sound cycle is admitted with the ceiling that follows from the recorder's clock, and the domain owner is the authority for a withdrawal;
- a stamp of the frozen authority that is older than the run raises the ceiling; a later one, a foreign one and a sentence in its place do not;
- a comparison that differs is refused by the gates, and the receipt names the ground;
- without a registration before the run the labels count as open;
- another release, a scorer that the freeze does not name, refused results, a comparison of other results, a missing verdict and missing certificates end the program.

**What is established about a time stamp** (`tests/test_time_stamp.py`), with an authority that the tests run themselves:

- the last moment of a stamp is the stated time with the greatest stated error of the clock, and a minute later when none is stated;
- a stamp over another digest, one that leads to another root, a changed one, a refusal and a file that is none show nothing;
- language, zone and settings of the caller change nothing.

**Limits.** No envelope is known to this program.

## A history that somebody outside has seen

How much of a history a time stamp covers is said by `probantia cycle stamped`.

**What its tests establish** (`tests/test_history_stamp.py`), with an authority that the tests run themselves:

- a stamp covers the events that stood there, whatever came after, and the answer names the last of them and the moment;
- when a covered event is changed or left out, the stamp covers nothing; neither does one of a stranger or a file that only carries the digest;
- a recorder that dates an event after the authority has seen it is named;
- what cannot be read is told from a stamp that covers nothing.

**Limits.** A stamp shows that events stood there, not who wrote them or whether they are true.

## Planted cycles

A program that decides gets the cases of a planted challenge from `probantia.planted_cycles`.

**What its tests establish** (`tests/test_planted_cycles.py`), with archives of a real cycle and the installed programs of this package:

- for each of the four acts a sound cycle is accepted and a planted one refused, whether the program gives its refusal or ends;
- an archive with a link, a pipe, a path that leads out of the folder or a missing folder, a compressed or a cut one, one that is a long chain of headers, and a folder that is no cycle stay unanswered with the reason;
- a cycle at another act, one out of order, one with a changed record and one whose freeze names another release stay unanswered as well;
- nothing is started when the set tests another release or a case has other bytes than its name.

**What is established by cases that are made from numbers** (`tests/test_planted_variants.py`): a number draws a kind, a place and a value, and the right answer follows from how the case was made. Every run takes 120 fixed numbers for each of the four acts and 40 that it draws anew. A weekly run takes 21,000 numbers for each act and states the bound that follows. Half of the cases have one defect, which the program has to notice:

- of the run: a changed, longer, shorter, new, missing, moved or executable output, and a changed witness, record, opening or manifest;
- of the replay: another weight, the run itself or a copy of it in the place of a replay, and the replay of another run;
- of the evidence: a comparison that differs, one of other results, a missing record, and other terms, software or gates in the freeze;
- of the report: any member changed, missing or added at any depth, a claim above the receipt, also when the history states it too, and a receipt about other evidence or under other terms.

The other half changes what must not matter: a record that nobody cites, another day, another verdict of the domain, another layout of the report and other forecasts of a replay. These pass.

**Limits.** The author of the programs chose the planted defects of both tests. They say nothing about a defect of another kind, and no program is trusted for them: that takes a challenge that somebody else has planted.

## Report programs

The report and the decision about it are `probantia.report_programs`.

**What its tests establish** (the same files):

- a report that claims another reference, another strength or another use than was admitted is refused with the outcome of the table;
- a report with another count, or with more in it, ends the program;
- no report follows from evidence that was refused.

**Limits.** A withdrawal elsewhere is not known to the program.

## Run order

The reader of `probantia.run_order`, for what somebody wants to start.

**What its tests establish** (`tests/test_run_order.py`):

- every member is required and no other is taken, at every depth, and each listed breach of a rule is refused for its own reason;
- the reader and the hosted JSON Schema give one answer to every listed breach and to a value of each other type at each place, except for the rules that the schema's description leaves to the reader;
- no bytes make the reader fail in any other way than by a refusal.

## Installed harnesses

The finder of `probantia.harnesses`.

**What its tests establish** (`tests/test_harnesses.py`):

- the harnesses of real packages in folders of the test are found by their metadata, in one order, and none of the packages is loaded;
- an entry point of another group is no harness;
- a name that nobody offers, or that two packages offer, is refused.

## Run launch

The launcher of `probantia.run_launch`, run as `probantia run open`, `run start` and `run close` through `probantia.run_command`.

**What its tests establish** (`tests/test_run_launch.py`, `tests/test_launch_command.py`):

- a real program goes from the order to the closed run through a real harness in a process of its own, and the cycle accepts both events with the digests of the stored files;
- nothing is started when the history is refused, does not wait for this step or cites another witness, or when the order, the frame, the harness, the machine, the kernel or a folder is not that of the opening;
- the time of the processors in the spend entry is compared with what the kernel says about the same processes;
- a program that fails, that is ended by a signal or that reaches a bound, and a harness that refuses, that cannot be loaded, that breaks, that ends itself, that never returns or that answers anything else, each leave a closed run with the state that follows;
- a launcher that is killed before any file that it opens leaves a run that can be started, closed or checked, and nothing is started twice;
- a run whose program goes on after its launcher was killed cannot be closed until the program and its harness have ended, and an interrupted launcher ends the program;
- each outcome of the three commands has its own exit code.

**Limits of the launch.** The harnesses of the tests are small ones, made for them, and some break on purpose. None of them isolates a program, so nothing here shows an isolation. No run of an experiment was launched.

## Run record

The three documents of `probantia.run_json`: before the start of a program, after its end, and the manifest.

**What its tests establish** (`tests/test_run_json.py`):

- every member is required and no other is taken, at every depth, and each listed breach of a rule is refused for its own reason;
- the reader and the hosted JSON Schema give one answer to every listed breach and to a value of each other type at each place, except for the rules that the schema's description leaves to the reader;
- a document is read in its one form only, and is written back to the same bytes.

## Run witnesses

The writing of a run by `probantia.run_folder`, with the images of `probantia.folder_image` and the offer of `probantia.run_host`.

**What its tests establish** (`tests/test_run_folder.py`, `tests/test_folder_image.py`, `tests/test_run_host.py`, `tests/test_control_group.py`):

- a real program is run between the documents, and each document holds what independent readings of the same folders give;
- a folder with a link, a pipe, a socket, a second name of a file, a name that is no text or a file that changes meanwhile has no image, and every other change of a folder is a difference;
- a writer that is killed before any file that it opens, makes or links leaves no half document, and the run can be ended afterwards as incomplete;
- a machine that offers one unit less than the plan needs is refused with that reason, and the state of a run follows from each way to end;
- the events `start_run` and `finish_run` that cite the stored files of a real run are accepted by the cycle, for a complete, a failed and an incomplete run;
- the tightest limit of the control groups on the way to the root decides. Its cases are files in the form of the kernel; no process of the tests runs under such a limit.

## Run check

The comparison of `probantia.run_check`, run as `probantia run check` through `probantia.run_command`.

**What its tests establish** (`tests/test_run_check.py`, `tests/test_run_command.py`):

- each value of each document is altered once, and each alteration is found; the time in the manifest only against the digest that was kept elsewhere;
- each document that is missing or in another form, and each kind of change of the output, is named with its path;
- a run that was replaced as a whole, or that lost its last documents, is found with the kept digest and not without it;
- each outcome has its own exit code.

**Limits of the record.** The runs of the tests are short runs of a program that adds two numbers. A crash of the machine was not tested. Nothing here shows that a result is right, only that it is the stored one.

## Spend record

The documents of `probantia.spend_record`: the entry of one attempt and the ledger of one request.

**What its tests establish** (`tests/test_spend_entry.py`, `tests/test_spend_record.py`, `tests/test_spend_schema.py`):

- every member is required and no other is taken, at every depth, and each listed breach of a rule is refused for its own reason;
- the reader and the hosted JSON Schema give one answer to every listed breach and to a value of each other type at each kind of place, except for the rules that the schema's description leaves to the reader;
- an entry keeps the bytes that are fixed by hand in the test, and has one digest alone and in a ledger;
- every order of the same statements has one digest;
- only a regular file is read, up to its limit.

## Installed experiments

The caller of `probantia.experiments`, run as `probantia experiment` through `probantia.experiment_command`.

**What its tests establish** (`tests/test_experiments.py`, `tests/test_experiment_command.py`):

- packages that lie in a folder as an installer leaves them are found by their metadata, by name and package, and none of their code is loaded by that;
- a name that nobody has and a name in two packages are refused, each with its own code;
- the report of an accepted folder is compared member by member with one written by hand, with the digest of every file and the counts of the units;
- a refused folder has a ground, no outcome and no counts; an experiment that breaks or cannot be loaded has faults and no answer;
- two folders are compared in the order given, and each outcome has its own exit code;
- what the experiment prints does not reach the report, and the files stay as they were.

The import check refuses a module that imports the package with the group's experiments, and a test plants such an import.

**Limits.** The experiment of the tests is invented. No actual study has been asked. The report names the package and its version as the metadata state them, and does not compare the installed files with the released ones.

## Model update proposals

The drafts, proposals and answers of `probantia.model_update` and `probantia.update_json`, run as `probantia proposal` through `probantia.update_command`.

**What its tests establish** (`tests/test_model_update.py`, `tests/test_update_json.py`, `tests/test_update_command.py`):

- every fault has a draft and records that cause it and no other fault, and `check` lists several faults at once in one order, whatever the order of the arguments;
- every pair of a claimed and an allowed strength and reference is decided as the order of the strengths says;
- the text of a proposal is compared with one written by hand, and a text with quotation marks and line feeds adds no line to it;
- the reader and the hosted JSON Schema give one answer to a missing member, an unknown member and a value of another type at every place, and to each listed breach of a rule;
- the stored records are read back and hold their edges by the rules of Probantia Admission; a repeated command writes nothing, a file under the name of a record is never replaced, and a refused proposal or answer stores nothing;
- a deferred proposal can be answered again, an accepted or rejected one never, and the role that proposed cannot answer.

**Limits.** The receipts, models and roles of the tests are invented. No proposal for an actual model has been made. The command cannot see whether a receipt was issued by a gate, whether a role is who it says, or whether a withdrawal was left out, and it says nothing about the precision of an estimate.

## Spend accounting

The account and the findings of `probantia.spend`, run as `probantia spend check` through `probantia.spend_command`.

**What its tests establish** (`tests/test_spend.py`, `tests/test_spend_command.py`, `tests/test_spend_properties.py`):

- five false accounts are refused although each is a sound document: the amounts of two attempts exchanged under the same total, the failed attempt left out, another currency, a wrong total and a wrong word about the budget;
- every finding has a ledger that causes it and no other finding;
- for generated ledgers each total equals the sum that exact fractions give, a ledger agrees with its own account, the order of the entries makes no difference, and one changed quantity is found;
- a measurement that is turned into a gap never brings a ledger within its budget;
- each outcome has its own exit code.

## Spend collectors

The counts of `probantia.spend_sources` from files of newline-separated JSON.

**What its tests establish** (`tests/test_spend_sources.py`):

- lines of other kinds, attempts and times are passed over, a repeated record counts once, and doubt is stated as a gap;
- the interval is half-open for each of the three forms of a time;
- a sentence planted in the source appears neither in a reading nor in a refusal, its arguments, its chain or its traceback with the values of every frame, nor in what a real program writes to its output and its log.

## Child process meter

The numbers of `probantia.spend_meter` for a finished child process.

**What its tests establish** (`tests/test_spend_meter.py`): real children that work, sleep, fill memory, fail and are killed have the processor time, the wall time, the peak and the exit code that belong to them; a peak that the kernel took over from the parent is stated as a gap; and a child that somebody else collected is refused.

**Limits of the accounting.** The ledgers and sources of the tests are invented. The numbers of a child are those of the kernel, and no other instrument was compared with them. A consistent ledger agrees with itself; nothing here checks an invoice, a signature or whether the roster names every attempt.

## Local and CI entry points

- **Environment:** the selected interpreter and hash-locked dependencies in [Contributing](CONTRIBUTING.md).
- **Named make targets:** inspect their declared local scopes only.
- **Full runs:** full `make ci` and `make preflight` belong in CI or in an admitted pre-push environment.
- **Partial preflight:** records omitted checks as not run and never clears whole-repository acceptance.
- **Public CI:** runs on public material only.

## Evidence limits

- **Cycles.** A dry cycle on synthetic records shows reachability, not a scientific result.
- **Workflows.** A static workflow policy check is not hosted execution.

**Proved statements.** Nine statements about the canonical form, integers, exit codes and the packaged descriptor are proved with Lean, and the tests compare the package with the proved functions on 274 cases. The page `docs/proofs.md` names each statement and what stays outside.

**The maintained repository controls do not establish:**

- domain correctness;
- a package release;
- hosted acceptance.
