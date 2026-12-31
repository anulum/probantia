# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — messages about a window that has passed
"""Say who has to be told that a window has passed, write the message, and find who delivers it.

Silence is never a state. When nobody took an awaited act in time, its party is told first, then
the group manager and the recorder. An act of the owner goes to the owner at once.
:func:`due_message` decides from the state and the events alone. An installed messenger delivers
the message; the addresses belong to it, and the cycle knows names only.

Examples
--------
>>> from probantia.cycle import cycle_state
>>> due_message(cycle_state([], "2026-03-02T08:00:00Z"), [], 24) is None
True
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Protocol, cast

from probantia._closed_object import plain
from probantia._standing import moment
from probantia._strict_json import canonical_bytes
from probantia.act_programs import ActProgram, program_of
from probantia.events import BlockerTerms, Event
from probantia.state import CycleState, NextAct
from probantia.steps import ActName, Stop

__all__ = ["Message", "Tell", "due_message", "find_messenger"]

#: The entry point group in which packages name their messengers.
MESSENGERS_GROUP = "probantia.messengers"
#: The name of the form of a message.
BLOCKER_SCHEMA_ID = "probantia.blocker.v1"


@dataclass(frozen=True, slots=True)
class Message:
    """A message that is due now.

    Attributes
    ----------
    cycle : str
        The name of the cycle.
    history_sha256 : str
        The digest of the events from which the message follows.
    written_utc : str
        The time for which it was decided.
    wait : NextAct
        The act that nobody took, with its role, its party and its window.
    to : Stop
        Who is told now.
    told_before : tuple[Stop, ...]
        Who was told already, in order; empty for the first message.
    """

    cycle: str
    history_sha256: str
    written_utc: str
    wait: NextAct
    to: Stop
    told_before: tuple[Stop, ...]

    def as_bytes(self) -> bytes:
        """Return the message as one canonical JSON document.

        Returns
        -------
        bytes
            A document of the schema ``probantia.blocker.v1``.
        """
        return canonical_bytes(
            {
                "schema_id": BLOCKER_SCHEMA_ID,
                "cycle": self.cycle,
                "history_sha256": self.history_sha256,
                "written_utc": self.written_utc,
                "act": self.wait.act,
                "step": self.wait.step,
                "role": self.wait.role,
                "authority": self.wait.authority,
                "party": plain(self.wait.party),
                "since": self.wait.since,
                "due": self.wait.due,
                "to": self.to,
                "told_before": list(self.told_before),
            }
        )


class Tell(Protocol):
    """A messenger."""

    def __call__(
        self, message: bytes, *, to: str, party: Mapping[str, str | None] | None, folder: Path
    ) -> str:
        """Deliver one message and keep the receipt.

        Parameters
        ----------
        message : bytes
            The message, a document of the schema ``probantia.blocker.v1``.
        to : str
            The stop: ``awaited_party``, ``group_manager``, ``recorder`` or ``owner``.
        party : Mapping[str, str | None] | None
            The name and the vendor of the party whose act is awaited, or None when no party holds
            the role yet.
        folder : Path
            An empty folder for the receipt. It is the working folder too.

        Returns
        -------
        str
            The path of the receipt below the folder. Two deliveries never have one receipt.
        """
        ...


def find_messenger(name: str) -> ActProgram:
    """Return the one installed messenger of a name.

    Parameters
    ----------
    name : str
        The name of its entry point.

    Returns
    -------
    ActProgram
        The messenger with its package.

    Notes
    -----
    :class:`~probantia.act_programs.ProgramError` is raised as for a program that takes an act.
    """
    return program_of(MESSENGERS_GROUP, name)


def _wait(state: CycleState, act: ActName) -> NextAct:
    return next(one for one in state.next_acts if one.awaited and one.act == act)


def _told_utc(events: Sequence[Event], act: ActName) -> str:
    """Return when the newest message about an act was recorded."""
    return next(
        event.recorded_utc
        for event in reversed(events)
        if isinstance(event.terms, BlockerTerms) and event.terms.awaited == act
    )


def due_message(state: CycleState, events: Sequence[Event], hours: int) -> Message | None:
    """Return the message that is due, if there is one.

    Parameters
    ----------
    state : CycleState
        The state of the cycle at the time for which somebody asks.
    events : Sequence[Event]
        The events from which the state follows.
    hours : int
        After how many hours without the act the next stop is told.

    Returns
    -------
    Message | None
        The first message about an act whose window has passed, or the next one about an open
        blocker. The owner is never told about the act of a named peer: that needs the record of a
        deadlock between groups, which somebody has to write.
    """
    due: list[tuple[ActName, Stop, tuple[Stop, ...]]] = []
    for act in state.overdue:
        owned = _wait(state, act).authority == "owner"
        due.append((act, "owner" if owned else "awaited_party", ()))
    for one in state.blockers:
        if one.next_stop not in (None, "owner"):
            waited = moment(state.now) - moment(_told_utc(events, one.act))
            if waited >= timedelta(hours=hours):
                due.append((one.act, one.next_stop, one.reached))
    if not due:
        return None
    act, to, before = due[0]
    cycle = cast(str, state.cycle)  # a window begins with an event, which names the cycle
    return Message(cycle, state.history_sha256, state.now, _wait(state, act), to, before)
