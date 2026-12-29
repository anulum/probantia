<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — changelog entry
-->

The package accounts for what the attempts of a request used. An entry states what one attempt used, by which method and
over which interval, and what is missing and why. A ledger holds the entries of every attempt, the failed ones included.
`probantia.spend` derives the amounts, the totals and what the budget says, and compares a stated account line by line.
`probantia spend check LEDGER` prints the account and exits 0 when everything agrees, 5 when something differs, 2 for a
file that is no ledger and 3 for one that cannot be read.
`probantia.spend_sources` counts messages and sums token counts from files of newline-separated JSON without returning any
of their text, and `probantia.spend_meter` measures a finished child process on Linux.
The JSON Schema `probantia.spend_entry.v1` is hosted in the repository and shipped in the package. `describe` now reports
four capabilities, the schema and the prototype maturity. The timing report times the account of a ledger, and a second
fuzzer reads ledgers.
