<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — repository foundation
-->

<p align="center">
  <img src="docs/assets/probantia_header.png" width="1280" alt="Probantia — the scientific discovery cycle under explicit authority">
</p>

# Probantia

[![Repository correctness](https://github.com/anulum/probantia/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anulum/probantia/actions/workflows/ci.yml)
[![Documentation](https://github.com/anulum/probantia/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/anulum/probantia/actions/workflows/docs.yml)
[![Coverage](https://codecov.io/gh/anulum/probantia/graph/badge.svg)](https://codecov.io/gh/anulum/probantia)
[![Sponsor](https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-ea4aaa?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/anulum)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-anulum-ffdd00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/anulum)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![REUSE status](https://api.reuse.software/badge/github.com/anulum/probantia)](https://api.reuse.software/info/github.com/anulum/probantia)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/17489/badge)](https://www.bestpractices.dev/projects/17489)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/anulum/probantia/badge)](https://scorecard.dev/viewer/?uri=github.com/anulum/probantia)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24905877.svg)](https://doi.org/10.5281/zenodo.24905877)

Probantia is being built to run the scientific discovery cycle with a multi-vendor agent fleet, asking for human authority exactly where the rules require it and never stalling silently. It covers:

- the cycle state machine, from hypothesis to frozen protocol, domain request, execution, first opening, domain verdict, replay, admission, withdrawal and report;
- the autonomy ladder that states, for every step, who may act and what evidence the step leaves;
- experiment requests to domain projects and the record of their sovereign decisions;
- spend accounting, replication bundles and replay capsules that keep an experiment replayable years later.

Probantia is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

**What this checkout holds:** the package `probantia` with the sixteen steps of the cycle, the function that decides from recorded events where a cycle stands, the launcher that starts a run when these events allow it, the record of that run, the caller that asks an installed experiment, the proposals of a changed model, and the accounting of what attempts used, together with the repository's validation tooling and documentation. Full foundation qualification is in progress.

The package says in which step a cycle is, who may act next and why an event is refused, with `probantia cycle state`. It starts a run that the events allow, through an installed harness, and writes down what the run starts with and what it leaves, with `probantia run`. It finds what was altered later, with `probantia run check`. It asks an installed experiment whether it accepts a folder of files and what it finds in them, with `probantia experiment ask`. It holds a proposed change of a model against the receipts of its evidence, with `probantia proposal check`. It adds up what the attempts of a request used and names what is missing, with `probantia spend check`. It starts no program without a recorded start, sends no request and does not check who wrote an event.

**What does not exist yet:**

- a loop that takes the next step by itself;
- the sending of experiment requests and blockers;
- a replication bundle or replay capsule;
- the other five planned record schemas, and a registration of any of the ten;
- any discovery cycle that was run.

## Following a cycle

A cycle is a list of events, kept as one JSON array. Each event says who acted, with which authority and on which frame, and cites its records by digest. The command reads the file and answers for the time that it is given:

```text
probantia cycle state events.json 2026-12-27T09:00:00Z
```

It exits with 0 when every event was allowed, with 5 when one is refused and with 2 when the file holds no valid events. The report names the current step, what is overdue and who may act next, or the refused event with every reason.

Four acts of a cycle are decided by programs: the check of the custody, the comparison of the replay, the admission and the report gate. Such an answer is provisional until a named peer confirms it, unless the freeze cites a planted challenge which shows that this very program notices defects.

`probantia cycle dry` goes through invented cycles until every step, failure state, refusal and repair has been reached, and exits with 5 when one is missing. See the [steps and their rules](docs/cycle-steps.md), the [cycle tutorial](docs/tutorials/follow-a-cycle.md), the [cycle reference](docs/api/cycle.md) and [Validation](VALIDATION.md#discovery-cycle).

When the loop is finished, it will take the steps that need no person by itself, ask the named peers and the owner for the others, and hand the cited records to the packages that check them.

## Starting a run

A run is one execution of a program for an attempt. An order names the program, the folders that it reads, its bounds, the least that the machine must offer and a harness. The harness is the part of another installed package that starts the program and holds it to its bounds.

```text
probantia run harnesses
probantia run open ORDER EVENTS FOLDER
probantia run start ORDER EVENTS FOLDER
probantia run close ORDER EVENTS FOLDER
```

`open` needs a cycle that waits for the start. It stores the first document of the run and reports the event `start_run`, which whoever keeps the events then records. `start` refuses a run whose start is not on record, and one whose machine, harness or folders are no longer those of the opening. It starts the program, waits for its end, stores what it left and used, and reports the event `finish_run`. `close` closes a run whose launcher was itself ended.

The launcher believes the events that it is given, and a harness has the rights of the user who calls it. When the loop is finished, it will record these events and take these steps by itself where no person is needed. See the [launch tutorial](docs/tutorials/start-a-run.md), the [run reference](docs/api/run.md) and [Validation](VALIDATION.md#run-launch).

## The record of a run

Before the start, the package writes down the plan, the images of the folders that the program will read, and what the machine offers. A machine that offers less than the plan needs is refused, with every reason. After the end, it writes down how the program ended, what it left and what became of the folders that it read. A manifest closes the run. The command compares a stored run with its documents and executes nothing:

```text
probantia run check FOLDER [MANIFEST_SHA256]
```

It exits with 0 when everything agrees and with 5 when something was altered or is unfinished, and names each path. The documents are not signed: a run that was replaced as a whole shows only against the digest of the manifest that was kept elsewhere. See the [run tutorial](docs/tutorials/record-a-run.md), the [run reference](docs/api/run.md) and [Validation](VALIDATION.md#run-check).

## Asking an experiment

An experiment lives in a package of its own, which names it in the entry point group `probantia.experiments`. Probantia never imports one. It finds the installed ones by their metadata and asks each the same questions about a folder of files:

```text
probantia experiment list
probantia experiment ask line-counts run-7/
probantia experiment compare line-counts run-7/ replay-of-run-7/
```

`ask` exits 0 when the experiment accepts the files and 5 when it refuses them, `compare` 0 when two folders agree and 5 when they differ or cannot be compared. The experiment sees copies and is asked everything twice. When it changes an answer or a file, breaks, or uses a word that it has not declared, the command exits 2, names the faults and prints no answer. See the [experiment tutorial](docs/tutorials/ask-an-experiment.md), the [experiments reference](docs/api/experiments.md) and [Validation](VALIDATION.md#installed-experiments).

No package with an experiment is published yet. When the loop is finished, it will ask the experiment of a frozen protocol at the replay and hand the counts of its units to the admission.

## Proposing a change of a model

Admitted evidence can speak for a change of a model. The draft of a proposal says what is expected, which receipts stand behind each effect, what was estimated under which conditions, and how strong the claim is. The command holds it against the receipts and stores the proposal, and later the answer of the model's owner:

```text
probantia proposal check draft.json receipt.json
probantia proposal write draft.json records/ receipt.json
probantia proposal answer answer.json records/ proposal.json
```

`check` exits 0 when the receipts carry the proposal and 5 when they do not, and names every fault. A claim that is stronger than its receipt, a withdrawn receipt and an estimate with a coordinate in two places are refused. The role that proposed cannot answer. No command changes a model. When the loop is finished, it will write the draft from the admitted report of a cycle and wait for the owner. See the [proposal tutorial](docs/tutorials/propose-a-change.md), the [proposal reference](docs/api/proposal.md) and [Validation](VALIDATION.md#model-update-proposals).

## Spend accounting

A ledger states what each attempt of a request used, the failed attempts included: a quantity with its unit, method and interval, or a gap with its reason. The command derives the amounts of every attempt, the totals and what the budget says, and compares a stated account with them:

```text
probantia spend check ledger.json
```

It exits 0 when everything agrees and 5 when something differs. A total with a gap says that it is not complete, and two currencies are never added. Collectors count messages and tokens in files of other programs without returning their text, and measure finished child processes on Linux. See the [spend tutorial](docs/tutorials/account-for-spend.md), the [spend reference](docs/api/spend.md), the [collectors reference](docs/api/spend-collectors.md) and [Validation](VALIDATION.md#spend-accounting).

## Boundary

**What this project owns:**

| Record | Scope |
|---|---|
| Cycle state | The step of one cycle, the frame digest it binds and the actor that may act next |
| Experiment request | A request to a domain project naming the frozen frame, applicability, limits and resource envelope |
| Stage transition | One permitted transition with the evidence it requires |
| Blocker | A routed blocker raised when a step's window passes without an event; silence is never a state |
| Spend entry | Compute and resource use per attempt, bound to the request it served |
| Replication bundle | Everything an independent party needs to replay a cycle |
| Replay capsule | The pinned environment of a frozen protocol: distributions, container digests, build epoch and schema versions |

**Static imports allowed by the design:** only Probantia Admission, whose adapter interface the experiment command uses, and Congruentia Benchmark, which is not imported yet. A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

**Records read without importing their code:**

| Source | Records consumed |
|---|---|
| Domain projects | sovereign decisions on experiment requests and domain verdicts, as data |
| Probantia Registry | records by digest, never by import |
| The run journal | content-addressed lifecycle events, operated outside this group |

**Downstream:** experiments register in the entry point group `probantia.experiments` and are never imported.

**Explicit non-claims and operating boundaries:**

- A Discovery agent executes only digital or simulated runs; a run on a domain system is that domain's act.
- Physical actuation is never performed by this repository or its agents.
- Compute, freeze, publication and every outward act need the owner's word, each separately.
- No step may produce a claim ceiling; only admission does.

## Current tooling

Repository controls inspect:

- metadata and source attribution;
- workflows and dependency alignment;
- native documentation and repository inventory;
- preflight orchestration.

Metadata declares computational-prototype maturity with thirteen implemented capabilities, one of the discovery cycle, three of starting a run, three of its record, one of the installed experiments, one of the proposals of a changed model and four of the spend accounting, and an empty claim inventory.

## Checks

- Use the exact environment in [Contributing](CONTRIBUTING.md).
- Full CI and preflight belong in CI or in an explicitly admitted pre-push environment.
- See [Validation](VALIDATION.md) for the maintained validation scope.

## Intended evidence

Every cycle will leave one event per step in the run journal, bound to the frame digest, and every failure state will leave a record that its denominators count.

Five of the ten planned record schemas are implemented as prototypes: `probantia.stage_transition.v1`, `probantia.run_order.v1`, `probantia.run_record.v1`, `probantia.spend_entry.v1` and `probantia.model_update.v1`. None of the ten is registered.

## Documentation and support

The [documentation](https://anulum.github.io/probantia/) has five tutorials, the steps of a cycle, the command, cycle, run, spend and collectors references and the validation tooling. Read also [Architecture](ARCHITECTURE.md), [support](SUPPORT.md), [security reporting](SECURITY.md) and [citation metadata](CITATION.cff). Each release is archived on Zenodo. The DOI badge links the concept DOI, which always resolves to the newest archived release.

**Not claimed:**

- a hosted service or a package on PyPI;
- a completed discovery cycle, an autonomous experiment or a replication.

## Licence

Source is licensed under [AGPL-3.0-or-later](LICENSE). A commercial licence is available through the contact in [NOTICE](NOTICE.md).

<p align="center">
  <a href="https://www.anulum.li">
    <img src="docs/assets/protoscience_logo.png" height="44" alt="PROTOSCIENCE">
  </a>
  <br><br>
  <a href="https://www.anulum.li">
    <img src="docs/assets/brand/anulum_aaa_transparent.png" height="70" alt="ANULUM">
  </a>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.anulum.li">
    <img src="docs/assets/fortis_studio_logo.jpg" height="70" alt="Fortis Studio">
  </a>
  <br>
  <em>Developed by <a href="https://www.anulum.li">ANULUM</a> / Fortis Studio under PROTOSCIENCE</em>
</p>

## Text and data mining reservation

The rightsholder, Miroslav Šotek (ANULUM), expressly reserves the use of the
works in this repository for text and data mining, including the collection of
this content for, and its use in, training, fine-tuning or evaluating machine
learning and artificial intelligence models, in accordance with Article 4(3) of
Directive (EU) 2019/790 and the national provisions transposing it.

No permission for such use has been granted beyond what the licence in
`LICENSE` grants. This reservation does not change that licence: uses the
licence permits remain permitted on its terms, including its attribution and
share-alike conditions.

Reservation made on 2026-12-03. Requests for permission: contact the
rightsholder through the contact listed in this repository.
