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
import os
import select
import signal
import subprocess  # nosec B404  # The one place of the package that starts a process.
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from probantia._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia.run_error import RunError
from probantia.run_record import CODES, Ending, Harness, Plan
from probantia.spend_entry import Reading
from probantia.spend_meter import finish_child, host_moment

_MAX_ANSWER_BYTES = 4096
_PROGRAM = "from probantia._harness_process import main; main()"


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


def _await_end(process: int, seconds: int) -> None:
    """Return when a child has ended, and at the latest after the given time."""
    ended = os.pidfd_open(process)
    late = os.timerfd_create(time.CLOCK_BOOTTIME, flags=os.TFD_CLOEXEC)
    try:
        os.timerfd_settime(late, initial=seconds)
        waiting = select.poll()
        waiting.register(ended, select.POLLIN)
        waiting.register(late, select.POLLIN)
        waiting.poll()
    finally:
        os.close(ended)
        os.close(late)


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
        with (
            os.fdopen(os.memfd_create("call"), "w+b") as given,
            os.fdopen(os.memfd_create("answer"), "w+b") as answer,
        ):
            given.write(call.document())
            given.seek(0)
            started = host_moment()
            process = subprocess.Popen(  # nosec B603  # The package's own program; no shell.
                [sys.executable, "-P", "-c", _PROGRAM, str(answer.fileno())],
                stdin=given,
                stdout=2,
                pass_fds=(answer.fileno(), held),
                start_new_session=True,
            )
            try:
                _await_end(process.pid, call.plan.bounds.seconds + patience)
            finally:
                # The child is not collected yet, so the number still belongs to its group.
                os.killpg(process.pid, signal.SIGKILL)
                finished = finish_child(process, started, host)
            answer.seek(0)
            ending, code = _ending(answer.read(_MAX_ANSWER_BYTES + 1))
    except OSError:
        raise RunError("unavailable", "the harness cannot be started or awaited") from None
    return ending, code, finished.reading
