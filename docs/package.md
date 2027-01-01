<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2027 Miroslav Šotek. All rights reserved.
© Code 2020–2027 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — package description
-->

# Probantia

Probantia is being built to run the scientific discovery cycle with an agent fleet, under explicit authority. This package is a prototype. It holds the sixteen steps of the cycle, decides from recorded events in which step a cycle is, who may act next and why an event is refused, starts a run that these events allow, writes it down before its start and after its end, asks an installed experiment about folders of files, accounts for what the attempts of a request used, and holds a proposed change of a model against the receipts of its evidence.

- The commands `probantia cycle open` and `cycle record` keep the events of a cycle in a folder. An event joins it only when the table allows it, and it gets its number and its time from the recorder.
- The command `probantia cycle advance FOLDER ROSTER` takes the steps that need no person: the launcher starts and closes the run, and installed programs that a roster names take the acts of agents and programs. When a window has passed, an installed messenger tells the party. The command stops when the cycle waits for a person. A program that decides an act must be the release that the freeze names.
- The command `probantia cycle state EVENTS NOW` reads the folder of a cycle or a file of events and prints the state of the cycle at that time.
- The command `probantia cycle stamped EVENTS STAMP CERTIFICATES` says which events of a history a time stamp of an outside authority covers, and by when they stood there. It uses the system's `/usr/bin/openssl`.
- The command `probantia cycle dry` goes through invented cycles until every step, failure state, refusal and repair has been reached.
- The commands `probantia run open`, `run start` and `run close` take an order, the events of a cycle and a folder. They open a run, start its program through an installed harness once the start is on record, and close it. `probantia run harnesses` lists the harnesses. The module `probantia.run_launch` offers the same to a program.
- The command `probantia run check FOLDER` compares a stored run with its own documents and names everything that was altered, that is missing or that was added. The module `probantia.run_folder` writes the documents of a run that somebody else starts.
- The command `probantia experiment list` prints the experiments that installed packages name in the entry point group `probantia.experiments`. `probantia experiment ask NAME FOLDER` says whether one accepts the files of a folder and what it finds in them, and `probantia experiment compare NAME FIRST SECOND` whether two folders agree.
- The command `probantia proposal check DRAFT RECORD...` says whether the receipts of admitted evidence carry a proposed change of a model, and names every fault. `probantia proposal write` stores the proposal and `probantia proposal answer` the answer of the model's owner. The module `probantia.model_update` offers the same to a program.
- The command `probantia spend check LEDGER` derives the account of a ledger from its entries, compares a stated account with it and lists everything that is missing. The modules `probantia.spend_record` and `probantia.spend` offer the same to a program.
- `probantia.spend_sources` counts messages and sums token counts in files of other programs, and `probantia.spend_meter` measures a finished child process on Linux.
- A study can freeze whose time stamps it trusts. The admission then checks the stamp over the registered forecasts with the system's `/usr/bin/openssl`, which has to be installed for that, and a stamp that is older than the run raises the claim ceiling.
- The command `probantia describe` prints the declared state as one JSON report: the repository, the lifecycle, the prototype maturity, the implemented capabilities, no claim, the qualified and the planned record schemas, the public remote and the concept DOI.
- Each command prints one JSON report and exits 0 when done, 2 when an input is not valid, 3 when it is unavailable or the report cannot be written, 4 for an invalid invocation and 5 when the answer is no: an event or a folder is refused, two folders do not agree, the dry cycle misses something, a run was not admitted, not complete or is not sound, a proposal or its answer is refused, or a ledger has differences.
- The package ships the JSON Schemas `probantia.stage_transition.v1`, the form of one event, `probantia.cycle_roster.v1`, who acts in a cycle without a person, `probantia.blocker.v1`, the message about a window that has passed, `probantia.study_terms.v1`, what a study freezes for the programs of its cycle, `probantia.act_record.v1`, what these programs write down, `probantia.run_order.v1`, the order of a run, `probantia.run_record.v1`, its documents, `probantia.spend_entry.v1`, and `probantia.model_update.v1`, the draft of a proposal and the answer to one. The other four planned schemas are declarations, and none of the thirteen is registered.

The package starts no run without a recorded start, sends no request to a domain and does not check who wrote an event. The package makes no claim about any scientific result. Source, documentation, the validation gates and the archived releases are in the repository at <https://github.com/anulum/probantia>. The licence is AGPL-3.0-or-later; a commercial licence is available.
