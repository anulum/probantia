<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — run reference
-->

# Starting and recording a run

A run is one execution of a program for an attempt. Before the program starts, the package writes down what will run and on what. After its end, it writes down how the program ended and what it left. Later anybody can compare the stored folder with both, without executing anything.

The package starts a program through an installed harness when the recorded events of a [cycle](../cycle-steps.md) allow it. A program that somebody else starts can be written down as well, with the functions of [`probantia.run_folder`](#writing-down-a-run).

```text
probantia run harnesses
probantia run open ORDER EVENTS FOLDER
probantia run start ORDER EVENTS FOLDER
probantia run close ORDER EVENTS FOLDER
probantia run check FOLDER [MANIFEST_SHA256]
```

`ORDER` is the file of the [order](#what-an-order-says), `EVENTS` that of the events of the cycle as one JSON array, and `FOLDER` the folder of the run. Each command prints one JSON report.

## The steps of a launch

| Command | When | What it does |
| --- | --- | --- |
| `open` | The cycle waits for `start_run`. | It makes the folder and stores the first document. It starts nothing. |
| `start` | The newest `start_run` cites that document, and the cycle waits for `finish_run`. | It compares the order, the machine, the harness and the folders with the opening, starts the program, waits for its end and closes the run. |
| `close` | As for `start`, when the launcher ended before it had closed the run. | It closes the run with what is stored. An end that nobody saw is written down as such. |

The report of a step holds the `event` that has to be recorded next, with its act, its outcome and the digests that it cites, and in `run` what the check says about the folder. The launcher writes no event itself.

| Exit code | Status in the report | Meaning |
| --- | --- | --- |
| 0 | `opened` | The first document is stored, and the machine suffices. |
| 0 | `complete` | The run is closed and complete. |
| 0 | `listed` | The installed harnesses stand in the report. |
| 2 | `refused` | A file, an event or the order is refused, or something is not as it was at the opening. |
| 3 | `unavailable` | Something cannot be read, stored or started. |
| 4 | `invalid_invocation` | The arguments are not those of the usage. |
| 5 | `not_admitted` | The machine does not suffice. There is no event to record. |
| 5 | `failed`, `incomplete` | The run is closed with this state. |

The [start-a-run tutorial](../tutorials/start-a-run.md) goes through all steps with a small harness.

## What an order says

An order is one JSON object of the schema `probantia.run_order.v1`, with at most 1 MiB. It is written by hand, so any layout is taken. Every member is required, and no other is allowed.

| Member | Holds |
| --- | --- |
| `schema_id` | `probantia.run_order.v1`. |
| `attempt_id` | The name of the attempt. |
| `command` | The program by its absolute path, and its arguments. No shell reads them. |
| `environment` | Every variable that the program sees, as `name` and `value`, in the order of the names. |
| `bounds` | `seconds`, at most 366 days, and `output_bytes` for the two outputs together. |
| `expected_files` | The files that a complete run leaves, by their path in the working folder of the program. |
| `need` | The least that the machine must offer: `processors`, `memory_bytes`, `free_bytes`, and whether the run may lie on the root file system. |
| `harness` | The name of the harness. |
| `host` | A public label of the machine, under which its use is accounted. |
| `reads` | Every folder that the program reads, as `name` and absolute `path`, in the order of the names. |
| `frame` | Where the frozen frame lies, as the name of one of these folders and a path in it. |
| `release` | Where the release of the frame's secret lies, in the same form, or null. |

The digest of the frozen frame and the request are not members. They come from the events.

## What a harness does

A package offers a harness in its metadata:

```toml
[project.entry-points."probantia.harnesses"]
isolated-step = "steps.harness:start"
```

It is a function that starts one program and returns when that has ended. [`probantia.harnesses`](#harnesses) states its arguments and its answer. The launcher calls it in a process of its own, whose standard input holds the call. What the package prints goes to the standard error of the launcher.

| The harness | The end of the run |
| --- | --- |
| returns `exited`, `signalled`, `time_limit`, `output_limit` or `not_started` | As it says. |
| raises an exception with the texts `code` and `detail` | `not_started`. Both texts stand in `output/refusal.json`. |
| cannot be loaded | `not_started`, with the code `harness_not_loadable`. |
| returns `unobserved` or anything else, breaks, or ends without an answer | `unobserved`. |
| has not returned a minute after the time of the program | It is ended, and the end is `unobserved`. |

In the output of a launched run, `files` is the working folder of the program. `stdout` and `stderr` hold what it wrote to its two outputs.

## Checking

`check` reads the folder of one run, changes no file and executes nothing.

| Exit code | Status in the report | Meaning |
| --- | --- | --- |
| 0 | `sound` | The run is closed, and the documents, the output and one another agree. |
| 2 | `refused` | The path names no folder. |
| 3 | `unavailable` | The folder or a document cannot be read. The code is also 3 when a report with exit code 0 cannot be written. |
| 4 | `invalid_invocation` | The arguments are not those of the usage. |
| 5 | `altered` | At least one finding stands in the report. |
| 5 | `unfinished` | The run was not closed, and nothing disagrees so far. |
| 5 | `not_admitted` | The machine did not suffice, so nothing was to start. |

The report names the attempt, the frame, the harness, the images of the folders that the program read, how it ended, which of these folders changed, the `state` of a closed run and the digest of the manifest.

The [run tutorial](../tutorials/record-a-run.md) records one run step by step and alters it.

## What stands in the folder

| Name | Written | Holds |
| --- | --- | --- |
| `before.json` | before the start | The plan with the harness that is to start the program, if one does; the images of the folders that the program reads, and what the machine offers. In the [cycle](../cycle-steps.md) it is the record `pre_execution_witness`. |
| `output` | by the program | Everything that the program leaves. |
| `after.json` | after the end | How the program ended, the image of the output, and what became of the folders that it read: the record `final_image_witness`. |
| `spend.json` | to close the run | What the attempt used, as a [spend entry](spend.md): the record `spend_entry`. |
| `manifest.json` | to close the run | The digests of the three documents and the state of the run: the record `run_manifest`. |

A document appears under its name whole or not at all, and replaces nothing. Each has exactly one form, its canonical bytes, so the digest of the file is the digest of the document.

## What an image is

An image lists every folder and every file of a folder. A file stands with its path, its size, its SHA-256 and whether anybody may execute it. Owners, times and other permissions are left out, so a copy has the same image. The SHA-256 of an image in canonical JSON is its identity.

Only folders and regular files with one name have an image. A folder with anything else in it has none, and the refusal names the path. An image has at most 50,000 entries and 64 levels.

## What the machine offers

The first document holds the machine type, the kernel, the processors, the memory and the free space that the process may use, and whether the run lies on the root file system. The limits of the control group count, also those of every group above it. The plan states the least that is needed. A machine that offers less is refused, and the document names every shortfall:

| Shortfall | What is lacking |
| --- | --- |
| `processors` | The process may use fewer whole processors. |
| `memory` | Less memory is available without swapping. |
| `free_space` | The file system of the run has less free space. |
| `root_filesystem` | The run would lie on the root file system, and the plan does not allow it. |

Nothing is reserved. Another program can take the memory or the space a moment later.

## How a run ends

The harness, or whoever starts the program, says how it ended: `exited` with its code, `signalled` with the number of the signal, at the `time_limit` or the `output_limit`, `not_started` when it never began, or `unobserved` when nobody saw the end. The state of the run follows from the documents and is never chosen.

| State | When |
| --- | --- |
| `complete` | The program exited with 0, every expected file is there, and nothing that it read has changed. |
| `failed` | The program ended in any other way or was not started, its output has no image, or a folder that it read has changed. |
| `incomplete` | Nobody saw the end, or the program exited with 0 and an expected file is missing. |

## What the check finds

| Finding | What disagrees |
| --- | --- |
| `added` | A file or folder that the documents do not name. |
| `changed` | A file with another size, content or right to be executed, or an output that can be read only now, or no longer as before. |
| `missing` | A file, a folder or a document that should be there. |
| `not_admitted` | Something was left although the machine was refused or no start was written down. |
| `reads_disagree` | The two witnesses name different folders. |
| `spend_disagrees` | The spend entry belongs to another attempt or another end. |
| `state_disagrees` | The manifest states another state than the one that follows. |
| `wrong_digest` | A document is another one than the one that a later document, or the caller, names. |

A document that cannot be read as such is a finding with the code of its refusal.

## Why something is refused

| Refusal | Meaning |
| --- | --- |
| `already_recorded` | The folder of the run, or a document in it, exists. |
| `already_started` | The working folder of the program exists, so a launcher has started this run before. |
| `ambiguous_harness` | More than one installed package offers the name. |
| `byte_order_mark` | The document starts with a byte order mark. |
| `changed_while_read` | A file or folder changed while its image was taken. |
| `document_too_large` | The document has more than 16 MiB. |
| `duplicate_key` | An object of the document has a member twice. |
| `duplicate_member` | A set names one thing twice. No document of a run causes it. |
| `empty_set` | The command names no program. |
| `file_has_other_names` | A file has a second name, through which it could change. |
| `float_not_allowed` | The document has a number with a point or an exponent. |
| `folder_too_deep` | A folder lies deeper than 64 levels. |
| `folder_too_large` | A folder holds more than 50,000 folders and files. |
| `frame_disagrees` | The file that the order names is not the frozen frame. |
| `harness_disagrees` | Another package, version or target now stands behind the name of the harness. |
| `history_refused` | An event of the cycle may not follow the ones before it. |
| `host_disagrees` | The run was opened on another machine type or another kernel. |
| `integer_out_of_range` | An integer is beyond 2⁵³ − 1 on either side. |
| `invalid_unicode` | A text holds half of a surrogate pair. |
| `invalid_value` | A text, a number or the order of a list breaks the rule of its member. |
| `missing_field` | An object of the document lacks a member. |
| `name_not_text` | The name of a file is not UTF-8. |
| `nesting_too_deep` | The document has more than 64 levels. |
| `no_witness` | The document that an earlier step should have written is not there. |
| `non_finite_number` | The document has a number that is not finite. |
| `not_a_folder` | The path names a file, or a link to a folder. |
| `not_admitted` | The machine did not suffice at the opening, or does not now. |
| `not_awaited` | The cycle does not wait for this step. |
| `not_canonical` | The document says something valid in bytes that are not its one form. |
| `not_json` | The document is not one strict JSON value. |
| `not_regular_file` | The name of a document belongs to a link, a folder, a pipe, a socket or a device. |
| `not_utf8` | The document is not UTF-8. |
| `order_disagrees` | The order or the frozen frame is not that of the opening. |
| `reads_disagree` | The folders at the end are not those of the start, or a folder has changed since the opening. |
| `spend_disagrees` | The spend entry belongs to another attempt or another end. |
| `start_not_recorded` | The newest start of the cycle cites another first document. |
| `still_running` | The launcher of the run or the process of its harness goes on. |
| `terms_do_not_apply` | A refusal of the events of a cycle. No document of a run causes it. |
| `time_before_last_event` | A refusal of the events of a cycle. No document of a run causes it. |
| `unavailable` | A file, a folder or a fact of the machine cannot be read, a document cannot be stored, or the harness cannot be started. |
| `unexpected_field` | An object of the document has a member that its schema does not name. |
| `unknown_harness` | No installed package offers the name. |
| `unsupported_file` | A symbolic link, a pipe, a socket or a device lies where only folders and files may be. |
| `unsupported_value` | A value without a JSON form was to be written. No document of a run causes it. |
| `window_not_declared` | A refusal of the events of a cycle. No document of a run causes it. |
| `wrong_schema` | The document has another schema, or is another document of a run. |
| `wrong_type` | A member of the document has another type. |

## Limits

- **The launcher believes the events that it is given.** Who wrote them is not checked, and no signature is.
- **A harness has the rights of the user who calls the launcher.** What it takes away from the program is its own work. The document names its package, version and target, and does not hold its files. A folder with them can stand in `reads`.
- **A program that leaves the group of its harness is not ended with it,** and its time is not in the spend entry.
- **A copy of an opened folder can be started as well,** because the lock and the working folder belong to the folder and not to the cycle. Only one of the two ends can be recorded.
- **A document says what the writing program saw.** It is not signed, and its times come from the clock of the machine.
- **Whoever can write into the folder can replace a whole run by another sound one,** or take the last documents away. Both show only when the digest of the manifest was kept elsewhere, as the events of a cycle keep it, and is given to the check. The time in the manifest is likewise held by that digest alone.
- **What the program read is compared once, at the end.** A program that changes a folder and changes it back is not seen. The folders themselves are not stored with the run.
- **Only the folders that the caller names are seen.** What else the program read, and what it did outside the output, stands nowhere. Keeping a program from doing so is the work of the harness.
- **The command and its variables are stored as they are.** A secret must not stand in them.
- **A change that keeps the size of a file, within one tick of the clock of its file system while the image is taken, is not noticed.**
- A crash of the machine was not tested, only the death of the writing process and of the harness.

## Launching a run

::: probantia.run_launch

## Orders

::: probantia.run_order

## Harnesses

::: probantia.harnesses

## Writing down a run

::: probantia.run_folder

## Checking a stored run

::: probantia.run_check

## Images of folders

::: probantia.folder_image

## Offer of the machine

::: probantia.run_host

## Documents

::: probantia.run_record

## Documents as JSON

::: probantia.run_json

## Refusals

::: probantia.run_error

## Command

::: probantia.run_command
