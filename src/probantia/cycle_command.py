# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the cycle command
"""Print where a recorded cycle stands, or run the dry cycle.

.. code-block:: text

    probantia cycle state EVENTS NOW
    probantia cycle dry [SCENARIO ...]

``EVENTS`` is a file with one JSON array of events and ``NOW`` a time in whole seconds of UTC, such
as ``2026-01-05T09:00:00Z``. The command reads no clock, so the caller names the time.

Examples
--------
>>> main(["dry", "early opening", "no such scenario"])
{"code": "invalid_arguments", "status": "invalid_invocation"}
4
"""

from __future__ import annotations

import sys
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TextIO

from probantia._closed_object import plain, utc_second
from probantia._command_report import emit, invalid_invocation, report
from probantia._history_file import read_history_file
from probantia.cycle import cycle_state
from probantia.dry_cycle import DRY_SCENARIOS, dry_cycle
from probantia.event_json import read_events
from probantia.events import EventError
from probantia.state import Refusal

__all__ = ["main"]

_USAGE = (
    "usage: probantia cycle state EVENTS NOW\n"
    "       probantia cycle dry [SCENARIO ...]\n"
    "state  print where the cycle of a file of events stands at the time NOW\n"
    "dry    go through synthetic cycles until every step, failure and refusal was reached\n"
    f"scenarios: {', '.join(DRY_SCENARIOS)}\n"
    "Exit 0 legal or complete, 2 no valid events, 3 unavailable file, 4 invalid invocation,\n"
    "5 an event is refused or the dry cycle is incomplete.\n"
)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run ``cycle state`` or ``cycle dry`` and return the exit code.

    Parameters
    ----------
    argv : Sequence[str] | None
        The group's arguments, defaulting to the process arguments. ``--help`` prints the usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        0 when the history is legal or the dry cycle complete, 5 when an event is refused or the
        dry cycle incomplete, 2 when the file holds no valid events, 3 when it cannot be read or
        the report cannot be written, and 4 for an invalid invocation. Help exits zero.
    """
    stream = sys.stdout if output is None else output
    match list(sys.argv[1:] if argv is None else argv):
        case ["--help" | "-h"]:
            return emit(stream, _USAGE, 0)
        case ["state", events, now]:
            return _state(stream, Path(events), now)
        case ["dry", *names] if set(names) <= set(DRY_SCENARIOS):
            return _dry(stream, names or DRY_SCENARIOS)
        case _:
            return invalid_invocation(stream)


def _state(output: TextIO, path: Path, now: str) -> int:
    try:
        utc_second(now, "now")
    except EventError:
        return invalid_invocation(output)
    try:
        events = read_events(read_history_file(path))
    except EventError as error:
        return report(
            output, {"status": "unreadable", "code": error.code, "detail": error.detail}, 2
        )
    except OSError:
        return report(output, {"status": "unavailable", "code": "file_unavailable"}, 3)
    try:
        answer = cycle_state(events, now)
    except EventError as error:  # the one that is left: the time lies before the last event
        return invalid_invocation(output, error.code)
    if isinstance(answer, Refusal):
        return report(output, {"status": "refused", "refusal": plain(answer)}, 5)
    return report(output, {"status": "legal", "state": plain(answer)}, 0)


def _dry(output: TextIO, scenarios: Iterable[str]) -> int:
    result = dry_cycle(scenarios)
    status = "complete" if result.complete else "incomplete"
    return report(output, {"status": status, "result": plain(result)}, 0 if result.complete else 5)
