# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — package identity
"""Probantia: the spend accounting of a planned scientific discovery cycle.

:mod:`probantia.spend_record` reads and writes what each attempt used, :mod:`probantia.spend` adds
it up and compares a stated account with it, :mod:`probantia.spend_sources` and
:mod:`probantia.spend_meter` measure it, and :mod:`probantia.describe` prints the repository's
declared state. The package runs no discovery cycle and spends nothing.
"""

__all__ = ["__version__"]

__version__ = "0.0.2"
