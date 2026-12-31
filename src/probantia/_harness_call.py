# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — call of a harness in a process of its own
"""Call a harness in a process of its own, measure it and believe only a well-formed answer."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from probantia._child_call import call_child
from probantia._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia.run_error import RunError
from probantia.run_record import CODES, Ending, Harness, Plan
from probantia.spend_entry import Reading

_MAX_ANSWER_BYTES = 4096


@dataclass(frozen=True, slots=True)
class HarnessCall:
    """Everything that a harness is told, and where the output of the run lies."""

    harness: Harness
    plan: Plan
    frame: Path
    release: Path | None
    output: Path
    folder: Path

    def document(self) -> bytes:
        """Return the call as the process of the harness reads it."""
        plan = self.plan
        return json.dumps(
            {
                "name": self.harness.name,
                "target": self.harness.target,
                "frame": str(self.frame),
                "frame_sha256": plan.frame_sha256,
                "command": plan.command,
                "folder": str(self.folder),
                "seconds": plan.bounds.seconds,
                "output_bytes": plan.bounds.output_bytes,
                "environment": {one.name: one.value for one in plan.environment},
                "release": None if self.release is None else str(self.release),
                "output": str(self.output),
            }
        ).encode()


def _ending(answer: bytes) -> tuple[Ending, int | None]:
    """Return the end that an answer tells; what is no such answer means that nobody saw the end."""
    try:
        told: JsonValue = parse_strict(answer, max_bytes=_MAX_ANSWER_BYTES)
    except StrictJsonError:
        return "unobserved", None
    match told:
        case {"ending": "exited" | "signalled" as ending, "code": int(code)}:
            first, last = CODES[ending]
            if not isinstance(code, bool) and first <= code <= last:
                return ending, code
        case {"ending": "time_limit" | "output_limit" | "not_started" as ending, "code": None}:
            return ending, None
        case _:
            pass
    return "unobserved", None


def call_harness(
    call: HarnessCall, *, patience: int, held: int, host: str
) -> tuple[Ending, int | None, Reading]:
    """Let a harness start the program of a run; return how it ended and what all of it used.

    The harness is ended when it has not returned ``patience`` seconds after the bound of the
    program. The descriptor ``held`` stays open in its process as long as that lives. What the
    package prints goes to the standard error of this process.
    """
    try:
        answer, reading = call_child(
            "_harness_process",
            call.document(),
            seconds=call.plan.bounds.seconds + patience,
            held=(held,),
            host=host,
            limit=_MAX_ANSWER_BYTES,
        )
    except OSError:
        raise RunError("unavailable", "the harness cannot be started or awaited") from None
    return *_ending(answer), reading
