# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — refusals of a proposed model change and of its answer
"""The error that refuses a proposed change of a model, or the answer to one.

Examples
--------
>>> error = UpdateError("other_proposal", "the answer names another proposal")
>>> str(error)
'other_proposal: the answer names another proposal'
"""

from __future__ import annotations

from typing import Literal

from probantia_admission.payload import RefusalCode

from probantia.events import EventErrorCode

__all__ = ["UpdateError"]

#: What can stand between a draft and its proposal, in the order in which it is reported.
type FaultCode = Literal[
    "receipt_missing",
    "receipt_unused",
    "record_unrelated",
    "quantity_repeated",
    "receipt_not_admitted",
    "receipt_withdrawn",
    "estimand_overlapping",
    "other_reference",
    "strength_exceeded",
]
type UpdateErrorCode = (
    EventErrorCode
    | RefusalCode
    | FaultCode
    | Literal["answered_already", "not_a_proposal", "other_proposal", "own_proposal"]
)


class UpdateError(ValueError):
    """Refusal of a document about a model change, of its evidence or of an answer.

    Parameters
    ----------
    code : UpdateErrorCode
        Stable refusal code.
    detail : str
        The place and the rule, never what stands there.
    """

    def __init__(self, code: UpdateErrorCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: UpdateErrorCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail in one line."""
        return f"{self.code}: {self.detail}"
