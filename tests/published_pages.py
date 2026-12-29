# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tables of the published pages
"""Read the tables of the repository's pages, so that tests can compare them with the package.

The tests of the installed package meet no page. A test file that uses this module needs the
repository and is not one of them.
"""

from __future__ import annotations

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def table(page: str, heading: str) -> list[tuple[str, ...]]:
    """Return the cells of the first table under a second-level heading of a page."""
    text = (DOCS / page).read_text(encoding="utf-8")
    section = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    lines = re.findall(r"^\|(.*)\|$", section, flags=re.MULTILINE)
    return [tuple(cell.strip() for cell in line.split(" | ")) for line in lines[2:]]


def first_column(page: str, title: str) -> list[str]:
    """Return the words in the first column of the one table whose header starts with the title."""
    text = (DOCS / page).read_text(encoding="utf-8")
    [rows] = re.findall(
        rf"^\| {title} \|.*\n\|[ :|-]+\|\n((?:\| `\w+` \|.*\n)+)", text, re.MULTILINE
    )
    words: list[str] = re.findall(r"^\| `(\w+)` \|", rows, re.MULTILINE)
    return words
