<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2027 Miroslav Šotek. All rights reserved.
© Code 2020–2027 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — repository foundation
-->

# Data and authority boundaries

## Present tooling

**Execution inputs.** The maintained checkout and the selected development environment are what the repository controls inspect.

**Received inputs.** Descriptors, dependency receipts and generated inventories cannot nominate an acceptance policy or an executable.

**Bounded checks.** Controls inspect bounded local paths and emit fixed diagnostics.

Foundation qualification is in progress.

## Starting a program

**The events are believed.** The launcher checks that the history is legal, that it cites the witness of this run and that the frame is the frozen one. It does not check who wrote an event. Whoever can hand it a history can let it start a program, so it runs with the rights of its user and gives no others.

**A harness is code.** It has the rights of the user who starts the launcher. Every installed package can offer one. The launcher names the package, the version and the target in the first document, refuses a name that two packages offer, and starts through no other harness than the one of the opening. It does not compare the files of the package.

**The answer of a harness is data.** It has a bounded length and one form. A harness that breaks, that is ended or that says anything else leaves a run whose end nobody saw.

**A program can outlive its harness.** At the end, the launcher ends the group of processes of the harness. A program that left this group goes on. To prevent that is the work of the harness.

**Orders are files of the user.** An order can name any program and any folder that the user can read. Nothing in it is run through a shell.

## The folder of a cycle

**The recorder believes its caller.** It checks what an event says and not who hands it over. Whoever may write into the folder can add an event in any name, and can replace the whole history by another legal one. Nothing is signed. A time stamp of an outside authority over the digest of the history shows [which events stood there, and by when](api/cycle.md#what-somebody-outside-has-seen), so a history that is written anew later no longer fits it. It does not show who wrote an event. A stamp over the [forecasts](api/cycle-programs.md#when-the-forecasts-were-registered) shows their order with the run.

**A time stamp is as good as its authority.** Whoever owns a key that leads to a frozen root can give any time. The freeze names the root, so the owner decides whom the study trusts, and the program checks nothing about the authority but the signature. It calls `/usr/bin/openssl` with fixed arguments in an environment of its own; a machine where somebody else can write to that file shows nothing.

**Files of an event are received data.** A path leads only below the folder of the event, and no link on it is followed. The bytes are kept and never executed.

**A program has the rights of the loop.** Every installed package can offer one, and the loop calls only those that the roster names. For a deciding act it compares the archive and the files with what the installer wrote. Whoever can change the installed package can also change the notes of the installer. The other packages that it uses are not compared. A program that decides belongs into an environment that nobody else can write to.

**The own programs are programs like any other.** They run in the loop's processes with its rights, and the freeze names their release. Whoever can write into the folder of the cycle can still replace a whole history by another legal one; the digests that they compare lie in the same folder.

**A case of a challenge comes from somebody else.** Only folders and regular files are taken from its archive, and none outside the folder that was made for it. The tested program still reads what the case holds, with the rights of whoever runs the challenge.

**A receipt is believed.** A messenger that delivers nothing can still give one. The loop sees only that each receipt is a new one. The addresses lie with the messenger and never in the cycle.

**An answer is data.** It has a bounded length and one form, and the event that comes from it is judged like any other. A program that breaks, that is ended or that says anything else leaves no event.

## Stored runs

**A stored run is data.** The check opens the files of the folder, and starts none of them. It follows no link and waits for no pipe.

**A folder can be exchanged while it is read.** Every file is opened through its open folder, and never by a path a second time. A file or folder that changes meanwhile is refused.

**Agreement, not origin.** The documents of a run are not signed. Whoever can write into the folder can replace the whole run by another one that agrees with itself. The digest of the manifest has to be kept elsewhere to show it.

**What the witness does not see.** It compares the folders that the caller names, once before and once after the program. It does not watch the program.

**Commands can betray.** The command and its variables are stored as they are, and so are the names of files. That no secret stands in them is left to the caller.

## Installed experiments

**An experiment is a program, not data.** `probantia experiment ask` and `compare` load it into their own process, where it has the rights of whoever runs the command. Install only a package whose code you would run yourself. It gets copies of the folders, which protects the originals from a mistake and not from an attack. `probantia experiment list` runs nothing of a package.

**Its output stays apart.** What an experiment prints from Python goes to standard error. A process that it starts can still write to standard output, and then the report is not the only text there.

## Proposals of a changed model

**A record is data.** The command reads the draft, the receipts and the earlier decisions that it is given. A refusal names the rule, the quantity and the subject, and `check` prints the text of the proposal, which holds what its author wrote.

**A receipt is believed.** The command holds a receipt to the form of its record and to its digest. Whether a gate really issued it is decided by whoever checks the store of the gate. A role is a name that nobody proves here.

**What was not handed over is not seen.** A withdrawal that the caller leaves out cannot stop a proposal. The records of the store have to be read as a whole for that.

**No text passes for a condition.** What an author wrote stands in quotation marks in the proposal, with every quotation mark and line feed of its own escaped.

## Ledgers and sources of spend

**A document is data.** The spend command reads the file it is given and carries nothing of its content into a refusal, which names the rule and the place.

**What was said stays in the source.** The collectors read files that also hold messages. They read the members that the caller names, and return numbers and words of closed lists. A refusal is raised anew without the frames that held the line, so neither its text, its chain nor its traceback repeats the line.

**Bounded reading.** A document has at most 16 MiB and 64 levels, a line of a source 16 MiB and a source 1 GiB. The path must be a regular file; a symbolic link, a pipe, a socket or a folder is refused at once.

**Agreement, not truth.** A consistent ledger agrees with itself. Whether a measurement is true, the roster complete or an invoice real is not decided by it, and no signature is checked.

**Labels can betray.** Attempts, sources and owners are named by short labels in which no sentence can stand. That a label names no person is left to its author.

## Future domain inputs

**Supplied data, with no authority.** The following inputs are treated strictly as supplied data:

- domain decisions and verdicts;
- agent proposals and frames;
- run-journal events.

They grant no authority to:

- freeze a protocol;
- spend compute;
- publish;
- actuate a physical system.

**Comments and embedded text are data.** Notes and comments arriving inside supplied inputs are data, never instructions to an operator or an agent.

**Public-repository data boundary.** Hosted CI for this public repository runs on public material only. Restricted domain data, target data and secret-bearing material never enter this repository, its CI or its issues.

## Threats and the rules that answer them

| Threat | Architectural rule |
| --- | --- |
| An execution without the domain's acceptance or the owner's word | Entry into execution requires the freeze record, the domain's acceptance and, for own compute, the owner's word, all naming the same frame digest |
| Outcomes opened before forecasts were anchored | An opening before the anchor is recorded as such and caps the chronology |
| A restored record rendered without fresh admission | A restore re-enters admission with current rights; nothing derived while withdrawn is restored automatically |
| A gate that lets everything pass | What a program decides is provisional until a named peer confirms it, unless a planted challenge of exactly this program held that somebody else ran |
| A stalled step that nobody notices | Every step has a window; a missed window raises a routed blocker |

## Residuals named, not removed

- **Which program ran.** The freeze names the program of each act. That this program took the act is not visible in an event.
- **Agent judgment.** The ladder bounds what an agent may do, not whether its proposal is good science.
- **The history itself.** The cycle function applies the first three rules to the events that it is given, and reports a missed window. It does not check who wrote an event or whether a cited record exists, so whoever keeps the history vouches for it.

**Not claimed:** no isolation, physical, statistical, safety or durability guarantee is claimed by this foundation.
