# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — what the events allow a run
"""Say whether the recorded events of a cycle allow a run, and what they fix for it."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast

from probantia.cycle import cycle_state
from probantia.event_json import read_events
from probantia.events import Event, EventError
from probantia.run_error import RunError
from probantia.state import Refusal
from probantia.steps import ActName, Evidence


@dataclass(frozen=True, slots=True)
class Grant:
    """What the events fix for a run: the frozen frame, the request and the cited start."""

    frame_sha256: str
    request_sha256: str
    start_sha256: str | None


def _cited(events: Sequence[Event], act: ActName, kind: Evidence) -> str | None:
    """Return the digest of a record that the newest event with an act cites."""
    for event in reversed(events):
        if event.act == act:
            return next(cited.sha256 for cited in event.records if cited.kind == kind)
    return None


def granted(history: bytes, act: ActName) -> Grant:
    """Return what the events fix for a run, when the cycle offers an act of the run now."""
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        events = read_events(history)
        state = cycle_state(events, now)
    except EventError as error:
        raise RunError(error.code, error.detail) from None
    if isinstance(state, Refusal):
        reasons = ", ".join(state.reasons)
        raise RunError("history_refused", f"event {state.sequence} is refused: {reasons}")
    if all(offered.act != act for offered in state.next_acts):
        raise RunError("not_awaited", f"the cycle does not wait for {act}")
    # Both stand on record wherever the cycle offers an act of a run.
    return Grant(
        cast(str, state.frozen_sha256),
        cast(str, _cited(events, "request_execution", "execution_request")),
        _cited(events, "start_run", "pre_execution_witness"),
    )
