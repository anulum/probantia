<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — changelog entry
-->

The package holds its first capability, the discovery cycle. `probantia.steps` states the sixteen steps with their acts,
authorities, windows and failure states, `probantia.events` and `probantia.event_json` the strict form of an event, and
`probantia.cycle` decides from a list of events in which step a cycle is, who may act next, what is overdue and why an
event is refused. `probantia cycle state` answers for a file of events, and `probantia cycle dry` goes through invented
cycles until every state, refusal and repair has been reached. The function starts nothing and opens no cited record.
The JSON Schema `probantia.stage_transition.v1` is hosted in the repository and shipped in the package. `describe` now
reports this capability, its schema and the maturity of a prototype. A fuzzer reads events.

What a program decides in a cycle is provisional until a named peer confirms it, unless the freeze vouches for this
program: by the score of a planted challenge that held, that tested exactly this distribution and that neither the
planter nor the realiser ran. The freeze names the programs in `programs`. The acts `confirm_custody`,
`confirm_comparison`, `confirm_admission` and `confirm_report` put an answer in force or refuse it,
`report_failed_challenge` takes the trust from a program during a cycle, and `keep_record` answers the doubt that this
leaves beside an admitted record. The state lists the acts whose program is believed in `vouched`.
