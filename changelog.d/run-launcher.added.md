<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — changelog entry
-->

The package starts a run that the recorded events of a cycle allow. `probantia run open ORDER EVENTS FOLDER` stores the
first document of the run when the cycle waits for its start. Once the event that cites this document is on record,
`probantia run start` starts the program through an installed harness, waits for its end, stores what it left and used,
and closes the run. `probantia run close` closes a run whose launcher was itself ended. The reports hold the events that
have to be recorded; the launcher writes none.
A harness is found by the entry point group `probantia.harnesses` and is called in a process of its own.
`probantia run harnesses` lists what is installed. The JSON Schema `probantia.run_order.v1` is hosted in the repository
and shipped in the package. `describe` reports three more capabilities and the schema.
