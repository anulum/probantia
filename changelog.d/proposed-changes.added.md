<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — changelog entry
-->

`probantia proposal check DRAFT RECORD...` holds a proposed change of a model against the receipts of its evidence: every
effect names its receipts, what was estimated and under which conditions, and claims no more than its receipts allow.
`probantia proposal write` stores the proposal with its edges, and `probantia proposal answer` the answer of the model's
owner; the role that proposed cannot answer, and nothing can follow an acceptance or a rejection.
`probantia.model_update` offers the same to a program, and the package ships the JSON Schema `probantia.model_update.v1`
for the draft and the answer. No command changes a model.
