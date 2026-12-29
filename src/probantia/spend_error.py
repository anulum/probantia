# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — refusal of the spend modules
"""The one refusal of the modules that account for the spend of attempts.

Examples
--------
>>> error = SpendError("missing_field", "entry lacks attempt_id")
>>> str(error)
'missing_field: entry lacks attempt_id'
"""

from __future__ import annotations

from typing import Literal

from probantia._strict_json import StrictJsonCode

__all__ = ["SpendError"]

type SpendCode = (
    StrictJsonCode
    | Literal[
        "child_unavailable",
        "duplicate_member",
        "empty_set",
        "field_state_mismatch",
        "file_unavailable",
        "invalid_value",
        "line_not_an_object",
        "line_too_long",
        "member_of_another_form",
        "missing_field",
        "not_regular_file",
        "source_too_large",
        "unexpected_field",
        "wrong_schema",
        "wrong_type",
    ]
)


class SpendError(ValueError):
    """Refusal of a document, a value, a source or a child process.

    Parameters
    ----------
    code : SpendCode
        Stable refusal code.
    detail : str
        The place and the rule. It never repeats what stands at the place.
    """

    def __init__(self, code: SpendCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: SpendCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail in one line."""
        return f"{self.code}: {self.detail}"
