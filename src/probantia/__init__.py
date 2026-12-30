# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — package identity
"""Probantia: the steps of a scientific discovery cycle, who may take them and what they used.

:mod:`probantia.steps` states the steps, :mod:`probantia.events` what is recorded of them,
:mod:`probantia.cycle` where a cycle stands, and :mod:`probantia.dry_cycle` goes through
invented cycles until every state has been reached. :mod:`probantia.experiments` finds the installed
experiments and asks one about files. :mod:`probantia.spend_record` reads and writes what each
attempt used, :mod:`probantia.spend` adds it up and compares a stated account with it, and
:mod:`probantia.spend_sources` and :mod:`probantia.spend_meter` measure it.
:mod:`probantia.describe` prints the repository's declared state.
"""

__all__ = ["__version__"]

__version__ = "0.0.2"
