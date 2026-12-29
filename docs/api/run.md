<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — run reference
-->

# The record of a run

A run is one execution of a program for an attempt. Before the program starts, the package writes down what will run and on what. After its end, it writes down how the program ended and what it left. Later anybody can compare the stored folder with both, without executing anything. The package starts no program itself.

```text
probantia run check FOLDER [MANIFEST_SHA256]
```

The command reads the folder of one run, changes no file and prints one JSON report.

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

The [tutorial](../tutorials/record-a-run.md) records one run step by step.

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

The caller says how the program ended: `exited` with its code, `signalled` with the number of the signal, at the `time_limit` or the `output_limit`, `not_started` when it never began, or `unobserved` when nobody saw the end. The state of the run follows from the documents and is never chosen.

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
| `integer_out_of_range` | An integer is beyond 2⁵³ − 1 on either side. |
| `invalid_unicode` | A text holds half of a surrogate pair. |
| `invalid_value` | A text, a number or the order of a list breaks the rule of its member. |
| `missing_field` | An object of the document lacks a member. |
| `name_not_text` | The name of a file is not UTF-8. |
| `nesting_too_deep` | The document has more than 64 levels. |
| `no_witness` | The document that an earlier step should have written is not there. |
| `non_finite_number` | The document has a number that is not finite. |
| `not_a_folder` | The path names a file, or a link to a folder. |
| `not_admitted` | The machine did not suffice, so no end can be recorded. |
| `not_canonical` | The document says something valid in bytes that are not its one form. |
| `not_json` | The document is not one strict JSON value. |
| `not_regular_file` | The name of a document belongs to a link, a folder, a pipe, a socket or a device. |
| `not_utf8` | The document is not UTF-8. |
| `reads_disagree` | The folders at the end are not those of the start. |
| `spend_disagrees` | The spend entry belongs to another attempt or another end. |
| `terms_do_not_apply` | A refusal of the events of a cycle. No document of a run causes it. |
| `time_before_last_event` | A refusal of the events of a cycle. No document of a run causes it. |
| `unavailable` | A file, a folder or a fact of the machine cannot be read, or a document cannot be stored. |
| `unexpected_field` | An object of the document has a member that its schema does not name. |
| `unsupported_file` | A symbolic link, a pipe, a socket or a device lies where only folders and files may be. |
| `unsupported_value` | A value without a JSON form was to be written. No document of a run causes it. |
| `window_not_declared` | A refusal of the events of a cycle. No document of a run causes it. |
| `wrong_schema` | The document has another schema, or is another document of a run. |
| `wrong_type` | A member of the document has another type. |

## Limits

- **A document says what the writing program saw.** It is not signed, and its times come from the clock of the machine.
- **Whoever can write into the folder can replace a whole run by another sound one,** or take the last documents away. Both show only when the digest of the manifest was kept elsewhere, as the events of a cycle keep it, and is given to the check. The time in the manifest is likewise held by that digest alone.
- **What the program read is compared once, at the end.** A program that changes a folder and changes it back is not seen. The folders themselves are not stored with the run.
- **Only the folders that the caller names are seen.** What else the program read, and what it did outside the output, stands nowhere. Keeping a program from doing so is the work of the harness that starts it.
- **The command and its variables are stored as they are.** A secret must not stand in them.
- **A change that keeps the size of a file, within one tick of the clock of its file system while the image is taken, is not noticed.**
- A crash of the machine was not tested, only the death of the writing process.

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
