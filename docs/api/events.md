<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — event reference
-->

# Events

An event says that one act of a cycle was taken, by whom and with which outcome. A history is one JSON array of events in the order in which the caller recorded them. The JSON Schema `probantia.stage_transition.v1` describes one event; it is hosted in the repository and shipped in the package.

Every member is always there. A member that does not apply is null, and no other member is allowed.

| Member | Content |
| --- | --- |
| `schema_id` | `probantia.stage_transition.v1` |
| `cycle` | The opaque name of the cycle. |
| `sequence` | The place in the history, from 1 on. |
| `recorded_utc` | When the caller recorded the event, in whole seconds of UTC. |
| `act`, `outcome` | What was done and how it ended, in the words of the [steps](../cycle-steps.md#how-an-act-can-end). |
| `actor` | The party with its name and vendor, the role in which it acted and the authority that it claims. |
| `frame_sha256` | The digest of the frame that the event is about. |
| `records` | The cited records, each with its kind and digest. |
| `repairs` | The places of the earlier refusals and failures that the event repairs. |
| `word` | The owner's word: its act, the digest that it is about and the digest of the record that holds it. |
| `terms` | What some outcomes state besides: the freeze its roles, its windows and the programs that decide four of the acts, each with the score of its challenge or null, a request its place, the admission its ceiling, a report the ceiling that it carries, a blocker its act and stop, a failed challenge the program that it tested. |

The order of an event comes from its place and from the time at which the caller recorded it. An author's own time has no member, because nothing is derived from it.

## Why a document is refused

A document that does not have this form is refused with one of these codes and the place of the fault. The refused content is never repeated.

| Code | Meaning |
| --- | --- |
| `byte_order_mark` | The document starts with a byte order mark. |
| `document_too_large` | It has more than 16 MiB. |
| `duplicate_key` | An object repeats a member. |
| `float_not_allowed` | A number is written with a fraction or an exponent. |
| `integer_out_of_range` | A number is beyond ±9007199254740991. |
| `invalid_unicode` | A text holds half of a surrogate pair. |
| `nesting_too_deep` | More than 64 levels are nested. |
| `non_finite_number` | A number is infinite or none. |
| `not_json` | The document is not one JSON value. |
| `not_utf8` | It is not UTF-8. |
| `unsupported_value` | An event made in Python holds a value that JSON does not have. |
| `duplicate_member` | A list that is a set names something twice. |
| `empty_set` | A list that needs an entry has none. |
| `invalid_value` | A value is outside its closed list or its pattern. |
| `missing_field` | A member is missing. |
| `not_regular_file` | The path leads to a link, a folder, a pipe, a socket or a device. |
| `program_not_named` | The freeze does not name a program for every act that a program decides. |
| `terms_do_not_apply` | The event lacks the terms that its outcome states besides, or has terms although the outcome states none. |
| `time_before_last_event` | The time of the question lies before the last event. |
| `unexpected_field` | An object has a member that the form does not know. |
| `window_not_declared` | The freeze declares no window for the execution. |
| `wrong_schema` | The event names another schema. |
| `wrong_type` | A value has another type. |

::: probantia.events

::: probantia.event_json
