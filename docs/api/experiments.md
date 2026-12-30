<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — experiments reference
-->

# Experiments

`probantia experiment` asks an installed experiment about folders of files. An experiment lives in a package of its own, and no module here imports one.

## How an experiment is found

A package names its experiments in its own metadata, in the entry point group `probantia.experiments`:

```toml
[project.entry-points."probantia.experiments"]
line-counts = "line_counts:LineCounts"
```

What stands behind the name is called without arguments and returns an adapter, so it is usually a class. The [adapter reference](https://anulum.github.io/probantia-admission/latest/api/adapter/) of Probantia Admission lists what an adapter answers and how to check one.

## The command

```text
probantia experiment list
probantia experiment ask NAME FOLDER
probantia experiment compare NAME FIRST SECOND
```

`NAME` is one that `list` prints. A folder is a bundle: all the files that the experiment needs to answer, and nothing but regular files and folders.

| Exit | Status | When |
| --- | --- | --- |
| 0 | `listed`, `accepted`, `agrees` | The experiments are listed, the folder is accepted, or the two folders agree. |
| 5 | `refused`, `differs`, `undecided` | The experiment refuses the folder, the folders differ, or the experiment cannot tell. |
| 2 | `faulty` | The experiment has a fault, so nothing was said about a folder. |
| 2 | `unreadable` | A folder holds something that is neither a file nor a folder, such as a link. |
| 3 | `unavailable` | No installed package has the name (`unknown_experiment`), more than one has it (`ambiguous_experiment`), or a folder cannot be read (`file_unavailable`). |
| 4 | `invalid_invocation` | The arguments do not fit the usage. |

When the report cannot be written, 0 and 2 become 3.

`list` runs nothing of a package. `ask` and `compare` load the experiment into the process of the command. What it prints from Python goes to standard error.

## The report

`experiment` holds the `name`, the `package`, its `version` and the `target`, which is where the package keeps the adapter. `declaration` is the document in which the experiment names its frozen protocol, its planned units and its words.

The report of `ask` holds beside them:

| Member | Holds |
| --- | --- |
| `files` | The name and the SHA-256 digest of every file that the experiment was given. |
| `inspection` | The document of the inspection: the ground of a refusal or null, and what became of every planned unit. |
| `outcome` | The document of the outcome, or null for a refused folder. |
| `counts` | The counts of the units as a submission to the admission states them, or null for a refused folder. `record_sha256` is the digest of the canonical JSON (RFC 8785) of `inspection`. |

The report of `compare` holds the `comparison`, and in `bundles` the four members above for each of the two folders.

A `faulty` report holds `faults` in place of every answer. Each names its `code`, the question or folder in `where`, and a `detail`. An experiment that cannot be loaded has the fault `raised` with the type of the exception.

## What is not checked

- Whether an answer is right is the matter of the experiment and of whoever reviews it.
- The package and its version are taken from the metadata. Whether the installed files are those of the release is not compared.
- An experiment that never returns stops the command.

::: probantia.experiments

::: probantia.experiment_command
