<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — package description
-->

# Probantia

Probantia is the repository of a part of the Probantia evidence programme. This package holds its first part, the accounting of what the attempts of a request used. It is a prototype, and it runs no discovery cycle.

- The command `probantia spend check LEDGER` derives the account of a ledger from its entries, compares a stated account with it and lists everything that is missing. The modules `probantia.spend_record` and `probantia.spend` offer the same to a program.
- `probantia.spend_sources` counts messages and sums token counts in files of other programs, and `probantia.spend_meter` measures a finished child process on Linux.
- The command `probantia describe` prints the declared state as one JSON report: the repository, the lifecycle, the prototype maturity, the implemented capabilities, no claim, the qualified and the planned record schemas, the public remote and the concept DOI.
- Each command prints one JSON report and exits 0 when done, 2 when refused, 3 when a file is unavailable or the report cannot be written, 4 for an invalid invocation and 5 when a ledger has differences.
- The package ships the JSON Schema `probantia.spend_entry.v1`. The other six planned record schemas are declarations, not registered or qualified formats.

The package makes no claim about any result of the planned capabilities. Source, documentation, the validation gates and the archived releases are in the repository at <https://github.com/anulum/probantia>. The licence is AGPL-3.0-or-later; a commercial licence is available.
