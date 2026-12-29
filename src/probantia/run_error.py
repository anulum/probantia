# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — refusals of the run records
"""The one refusal of the modules that write down and check a run.

Examples
--------
>>> error = RunError("no_witness", "the run has no after.json")
>>> str(error)
'no_witness: the run has no after.json'
"""

from __future__ import annotations

from typing import Literal

from probantia.events import EventErrorCode

__all__ = ["RunError"]

type RunErrorCode = (
    EventErrorCode
    | Literal[
        "already_recorded",
        "already_started",
        "ambiguous_harness",
        "changed_while_read",
        "file_has_other_names",
        "folder_too_deep",
        "folder_too_large",
        "frame_disagrees",
        "harness_disagrees",
        "history_refused",
        "host_disagrees",
        "name_not_text",
        "no_witness",
        "not_a_folder",
        "not_admitted",
        "not_awaited",
        "not_canonical",
        "order_disagrees",
        "reads_disagree",
        "spend_disagrees",
        "start_not_recorded",
        "still_running",
        "unavailable",
        "unknown_harness",
        "unsupported_file",
    ]
)


class RunError(ValueError):
    """Refusal of a folder, a document or a step in the record of a run.

    Parameters
    ----------
    code : RunErrorCode
        Stable refusal code.
    detail : str
        The place and the rule. It can hold the name of a file, never what stands in it.
    """

    def __init__(self, code: RunErrorCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: RunErrorCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail in one line."""
        return f"{self.code}: {self.detail}"
