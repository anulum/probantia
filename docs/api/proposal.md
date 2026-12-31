<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — proposal reference
-->

# Proposed changes of a model

Admitted evidence can speak for a change of a model. Whoever sees that proposes the change, and the owner of the model answers. The command holds the draft of a proposal against the receipts of its evidence, and stores the proposal and the answer as records. It changes no model.

```text
probantia proposal check DRAFT RECORD...
probantia proposal write DRAFT FOLDER RECORD...
probantia proposal answer ANSWER FOLDER PROPOSAL [DECISION...]
```

A `RECORD` is a file with the receipt of admitted evidence, or with a disposition that withdraws, replaces or restores one. `check` stores nothing. `write` and `answer` store each record as `<SHA-256 of the record>.json` in a folder that exists, first the statement and then its edges. A record that is there already is reported with `"written": false`, so an interrupted command can be repeated.

| Exit code | Status in the report | Meaning |
| --- | --- | --- |
| 0 | `carried`, `stored` | The receipts carry the proposal, or the records are stored. |
| 2 | `unreadable` | An argument is no regular file or holds no valid document or record. `argument` counts from 1 after the word `check`, `write` or `answer`. |
| 2 | `occupied` | Another file has the name of a record. It stays as it is. |
| 3 | `unavailable` | A file cannot be read or the folder cannot be used. The code is also 3 when a report with exit code 0 cannot be written. |
| 4 | `invalid_invocation` | The arguments are not those of the usage. |
| 5 | `refused` | The proposal or the answer is refused. Nothing is stored. |

The [tutorial](../tutorials/propose-a-change.md) goes from a receipt to the answer.

## What a draft says

The JSON Schema `probantia.model_update.v1` describes the draft and the answer. A draft names the model, the version that the change starts from and how the range in which the model is valid would change. Its producer is the role that proposes. Then it lists the expected effects, each for a quantity of its own:

- **what is expected** of the quantity, in words;
- **the claim**: whether it is about a `simulator` or something `physical`, and how strong it is;
- **the receipts** behind the claim, at least one, each by its SHA-256;
- **what was estimated**: the target, its unit or scale, the coordinates that stayed unknown and those that were held, with their values. An estimate without its conditions is no evidence for another condition, so a list may be empty and never missing.

| Refusal | When it applies |
| --- | --- |
| `receipt_missing` | An effect names a receipt that was not handed over. |
| `receipt_unused` | No effect names a receipt that was handed over. |
| `record_unrelated` | A record is neither a receipt nor a disposition of a named one. |
| `quantity_repeated` | Two effects are about one quantity. |
| `receipt_not_admitted` | A receipt admits nothing: the evidence is pending or was refused. |
| `receipt_withdrawn` | A receipt was withdrawn or replaced, also when that takes effect later. |
| `estimand_overlapping` | A coordinate has two places in one estimand, such as unknown and held. |
| `other_reference` | The claim is about something physical and the receipt about a simulator, or the reverse. |
| `strength_exceeded` | The claim is stronger than its receipt allows. |

`check` lists every fault with its quantity and its subject. `write` refuses with the first one. A record that breaks a rule of its own form is refused with the code that Probantia Admission gives it.

## What a proposal says

The proposal is a node of Probantia Admission with the model, its version, the receipts and one text for all effects. Each effect has four lines in the text. Everything that somebody wrote stands in quotation marks, so no sentence can pass for a condition, and a condition that does not exist is written as `nothing`:

```text
"damping rate": "It rises by 3 to 5 percent."
  estimated: "shear coefficient" in "1/s"; fixed: "field" at "2 T"; unknown: "density"
  claimed: development_comparison, simulator
  receipts: 3f0c…
```

An edge `proposes` leads from the proposal to each receipt.

## The answer

Only the owner of the model decides. An answer names the proposal by its SHA-256, the role of the owner and `accepted`, `rejected` or `deferred`. A deferred proposal stays open. The decision is a node of its own, with an edge `decides` to the proposal.

| Refusal | When it applies |
| --- | --- |
| `not_a_proposal` | The record in the place of the proposal is another one. |
| `other_proposal` | The answer names another proposal. |
| `own_proposal` | The role that proposed answers. |
| `answered_already` | An earlier decision accepted or rejected the proposal. |
| `record_unrelated` | An earlier record is no decision about this proposal. |

## What is not decided here

- Whether an effect is real. The command compares a claim with what the receipts allow.
- Whether a role is who it says, and whether all dispositions and earlier decisions were handed over. That cannot be seen from the files.
- How precisely the target was estimated, and whether the coordinates could be told apart. The report of the evidence has to say it.

When the program for this step is finished, it will write the draft from the admitted report of a cycle and hand the proposal to the owner of the model. The loop will then wait for the answer in step 15. Today a person or an agent writes both documents.

::: probantia.model_update

::: probantia.update_json

::: probantia.update_error

::: probantia.update_command
