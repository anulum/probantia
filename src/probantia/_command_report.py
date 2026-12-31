# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — one report of a command
"""Write the one JSON report of a command and give each outcome its exit code."""

from __future__ import annotations

import json
from typing import TextIO

from probantia._strict_json import JsonValue


def emit(output: TextIO, text: str, code: int) -> int:
    """Write and flush one text; a destination that fails turns the exit code into 3 or higher."""
    try:
        output.write(text)
        output.flush()
    except (OSError, ValueError):
        return max(3, code)
    return code


def report(output: TextIO, content: dict[str, JsonValue], code: int) -> int:
    """Write one report as a line of JSON."""
    return emit(
        output,
        json.dumps(content, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n",
        code,
    )


def invalid_invocation(output: TextIO, code: str = "invalid_arguments") -> int:
    """Report arguments that the usage does not know, or that do not fit the input."""
    return report(output, {"status": "invalid_invocation", "code": code}, 4)
