<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — spend reference
-->

# Spend entries and the spend ledger

A spend entry states what one attempt used. A ledger holds the entries of every attempt of one request, the failed, the refused and the abandoned ones included. The package derives the account from the entries and compares a stated account with it. It measures no value of a domain and pays nothing.

```text
probantia spend check LEDGER
```

The command reads one ledger file, changes no file and prints one JSON report.

| Exit code | Status in the report | Meaning |
| --- | --- | --- |
| 0 | `consistent` | Nothing disagrees. An incomplete total or an exceeded budget is no disagreement; the report states both. |
| 2 | `refused` | The file holds no valid ledger, or the path names no regular file. |
| 3 | `unavailable` | The file cannot be read. The code is also 3 when a report with exit code 0 cannot be written. |
| 4 | `invalid_invocation` | The arguments are not those of the usage. |
| 5 | `different` | At least one finding stands in the report. |

The report has the derived `account` in the form in which a ledger states one, the `methods` behind each component, everything that is `missing` with its reason, and the `findings`. It names the ledger by two digests: `ledger_sha256` for what the ledger says, and `full_byte_sha256` for the bytes of the file.

The [tutorial](../tutorials/account-for-spend.md) builds a ledger step by step.

## What an entry says

An entry names the attempt, how the attempt ended, and the SHA-256 of the request. It then lists what was measured and what is missing.

- A **measurement** has a component, a source, an exact quantity, a unit, the word of its method and an interval. One source states one quantity for a component.
- A **gap** has a component, a source and a reason. What nobody measured is never written as zero, and a zero says that zero was measured.
- A cost that another owner has on record is not repeated. The gap has the reason `held_by_another_owner` and names the record by its digest.

| Reason | When it applies |
| --- | --- |
| `contradictory_records` | Records with one identity state different quantities. |
| `held_by_another_owner` | Another owner states the cost in a record of its own. |
| `no_meter` | Nothing measures the component there. |
| `no_record` | The source holds no record of the attempt. |
| `not_attributed` | A record may belong to the attempt and does not say enough. |
| `not_collected` | A source exists and nobody has read it. |
| `not_recorded` | A record of the attempt lacks the quantity. |
| `not_separable` | The quantity cannot be told apart from another one. |
| `source_unavailable` | The source could not be read. |

A quantity is a decimal text with one spelling: `12.5`, never `12.50`, `1.25E1` or a JSON number. It is not negative, and it has at most 30 digits before the point and 30 after it. A refund is therefore no measurement. An interval starts and ends at a whole second in UTC, and its end is the first second that is no longer part of it.

## How the account is derived

- **Every attempt of the roster** has its amounts, also one without an entry.
- **An entry counts** when it is the only one of an attempt of the roster under the request of the ledger. When an entry does not count, no total is complete.
- **A component has one kind and one unit.** The kinds `count`, `amount` and `money` are added up. Of a `peak`, the largest value counts. A count is a whole number, and the unit of money is one currency.
- **Nothing is converted.** A measurement in another unit or currency is left out, the amount is not complete, and the finding `unit_differs` says so.
- **An amount is complete** when something was measured, all of it could be added and nothing is missing. An amount of which nothing was measured has the quantity `null`.
- **The budget** follows from the totals. A known part above the limit has `exceeded` it, whatever else is missing. A complete total up to the limit is `within` it. Everything else is `undecided`.

Sums are exact. A stated account is compared attempt by attempt and component by component, because two amounts that were exchanged leave the total as it was.

| Finding | What disagrees |
| --- | --- |
| `amount_not_stated` | The stated account lacks an amount. |
| `attempt_not_in_roster` | An entry belongs to an attempt that the roster does not name. |
| `attempt_not_stated` | The stated account lacks an attempt. |
| `attempt_with_several_entries` | An attempt has more than one entry. None of them counts. |
| `attempt_without_entry` | An attempt of the roster has no entry. |
| `component_not_declared` | An entry or a limit names a component that the ledger does not declare. |
| `component_not_stated` | An entry says nothing about a declared component. |
| `count_not_whole` | A count has a fraction. |
| `entry_of_another_request` | An entry names another request. |
| `limit_not_stated` | The stated account lacks a limit. |
| `stated_amount_unknown` | The stated account has an amount of an undeclared component. |
| `stated_attempt_unknown` | The stated account has an attempt that the roster does not name. |
| `stated_completeness_differs` | An amount is called complete and is not, or the reverse. |
| `stated_disposition_differs` | The stated word about a limit is not the derived one. |
| `stated_limit_differs` | A stated limit has another quantity or unit. |
| `stated_limit_unknown` | The stated account has a limit that the budget lacks. |
| `stated_quantity_differs` | A stated quantity is not the derived one. |
| `stated_state_differs` | An attempt ended otherwise than stated. |
| `stated_unit_differs` | A stated amount has another unit. |
| `terminal_state_differs` | The entry and the roster say differently how the attempt ended. |
| `unit_differs` | A measurement or a limit has another unit than the component. |

A finding names its attempt and its component. The attempt is empty for a total or a limit, and the component is empty when the whole attempt is meant.

## The document

The JSON Schema `probantia.spend_entry.v1` describes both documents, and their member `record` says `entry` or `ledger`. An entry in a ledger is a whole entry document, so it has one digest there and alone. The arrays are sets: their order says nothing, and the digest does not depend on it.

A document has at most 16 MiB. It is strict JSON in which every member is required, none is repeated and no other is allowed. A refusal names the place and the rule, and never what stands at the place.

## Why something is refused

Every module of the spend accounting refuses with one of these codes. The first refusal ends the reading.

| Refusal | Meaning |
| --- | --- |
| `byte_order_mark` | The document starts with a byte order mark. |
| `child_unavailable` | The process is no child of the caller, or it was collected before. |
| `document_too_large` | The document has more than 16 MiB. |
| `duplicate_key` | An object of the document has a member twice. |
| `duplicate_member` | A set names one thing twice, such as an attempt in the roster. |
| `empty_set` | A set that needs a member has none. |
| `field_state_mismatch` | Two members do not go together, such as the kind `money` with a unit that is no currency. |
| `file_unavailable` | The file cannot be opened or read. The command exits with 3. |
| `float_not_allowed` | The document has a number with a point or an exponent. Exact quantities are texts. |
| `integer_out_of_range` | An integer is beyond 2⁵³ − 1 on either side. |
| `invalid_unicode` | A text holds half of a surrogate pair. |
| `invalid_value` | A text or a quantity breaks the rule of its member. |
| `line_not_an_object` | A line of a source is no JSON object. |
| `line_too_long` | A line of a source has more than 16 MiB. |
| `member_of_another_form` | A named member of a source line has another form. |
| `missing_field` | An object of the document lacks a member. |
| `nesting_too_deep` | The document has more than 64 levels. |
| `non_finite_number` | The document has a number that is not finite. |
| `not_json` | The document, or a line of a source, is not one strict JSON value. |
| `not_regular_file` | The path names a symbolic link, a folder, a pipe, a socket or a device. |
| `not_utf8` | The document is not UTF-8. |
| `source_too_large` | A source has more bytes than the caller allows. |
| `unexpected_field` | An object of the document has a member that its schema does not name. |
| `unsupported_value` | A value without a JSON form was to be written. No document and no source causes it. |
| `wrong_schema` | The document has another schema, or an entry stands where a ledger is expected. |
| `wrong_type` | A member of the document has another type. |

## Limits

- The roster comes with the ledger. That it names every attempt is not checked, and cannot be from the ledger alone.
- A currency is three capital letters. Whether such a currency exists is not checked.
- An entry says what its author measured. No digest of the source stands in it, and no signature is checked.
- The labels of sources and owners are public words. Whether one betrays a person is not checked.

## Documents and digests

::: probantia.spend_record

## Account and findings

::: probantia.spend

## Values of an entry

::: probantia.spend_entry

## Values of a ledger

::: probantia.spend_ledger

## Refusals

::: probantia.spend_error

## Command

::: probantia.spend_command
