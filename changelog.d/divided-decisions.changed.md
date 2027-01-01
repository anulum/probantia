<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2027 Miroslav Šotek. All rights reserved.
© Code 2020–2027 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — changelog fragment
-->

On hosted machines four jobs share the weakened decisions, which took most of the time of one job before. Each part says
which mutants it planned and which files it judged, and the run passes only when the parts together are one whole run.
`tools/guard_mutation.py` takes `--part`, `--parts` and `--combine` for this, and the report of the other checks has the
scope `full_preflight_without_sharded_checks`. A run on one machine stays as it was, but
for the limit of one run of the tests: half an hour instead of five minutes, so that it stops only what hangs and not
a busy machine.
