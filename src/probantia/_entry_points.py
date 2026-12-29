# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — what installed packages offer
"""Read which parts installed packages offer to this one, without loading any of them."""

from __future__ import annotations

from importlib.metadata import Distribution, entry_points
from typing import cast


def offered(group: str) -> list[tuple[str, str, str, str]]:
    """Return name, package, version and target of every part that a package offers in a group.

    They stand in the order of the names and then of the packages. The target is ``module:name``.
    """
    found: list[tuple[str, str, str, str]] = []
    for entry in entry_points(group=group):
        # every entry point of an installed package has one
        package = cast(Distribution, entry.dist)
        found.append((entry.name, package.name, package.version, entry.value))
    return sorted(found)
