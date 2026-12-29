<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — command reference
-->

# The probantia command

The package installs one command, named after the project. Its two subcommand groups are `describe` and `spend`:

```text
probantia describe
probantia spend check LEDGER
probantia --help
```

Everything after the group name goes unchanged to that group, which prints one JSON report, or its usage for `--help`, and chooses the exit code: 0 when done, 2 when refused, 3 when a file is unavailable or the report cannot be written, 4 for an invalid invocation, also when its report cannot be written, and 5 when the answer is no. A missing or unknown group is an invalid invocation. See the [describe reference](describe.md) and the [spend reference](spend.md) for the two groups.

::: probantia.command
