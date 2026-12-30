<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — changelog entry
-->

`probantia experiment list` prints the experiments that installed packages name in the entry point group
`probantia.experiments`. `probantia experiment ask NAME FOLDER` asks one whether it accepts the files of a folder and
what it finds in them, and `probantia experiment compare NAME FIRST SECOND` whether two folders agree. The experiment
sees copies and is asked everything twice, so the report holds either answers that passed the check or the faults of the
experiment. `probantia.experiments` offers the same to a program. No module of the package imports an experiment, and the
import check holds that. The package now needs `probantia-admission` for the adapter interface.
