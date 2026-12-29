<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — dry cycle reference
-->

# The dry cycle

`probantia cycle dry` goes through invented cycles and asks the same function that judges a recorded one. It ends with 0 only when each of these was reached at least once:

- every step as the current one, and every step that can be completed as completed;
- every outcome of every act;
- every failure state, every bound on a later claim and every reason of a refusal;
- every repair of a refusal by every act that can repair it;
- every stop of a blocker and every place of an execution.

Each scenario is a short list of acts. The events between them, their parties and their digests are made up by `probantia.synthetic`, so that a scenario states only what is special about it.

A complete dry cycle shows that the table has no state that cannot be reached. It is no scientific result, and none of its digests belongs to a record.

::: probantia.dry_cycle

::: probantia.synthetic
