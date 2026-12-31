# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — who acts without a person
"""Read who may act in a cycle without a person: a program for an act, and the order of the run.

A roster belongs to one cycle and one machine. It is written by hand, and any layout of its JSON
is taken. It can name a program only for an act that the table leaves to an agent or a program. The
owner's word, the answer of a named peer and every confirmation stay with those who have to give
them.

Examples
--------
>>> parse_roster(b"{}")
Traceback (most recent call last):
...
probantia.events.EventError: missing_field: roster lacks schema_id
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from probantia._closed_object import Members, array, matching
from probantia._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia.event_json import OPAQUE_NAME, read_party
from probantia.events import EventError, Party
from probantia.steps import ACTS, ActName, Authority, Role

__all__ = ["OrderedRun", "Performer", "Roster", "covered_acts", "parse_roster"]

#: The name of the form of a roster.
ROSTER_SCHEMA_ID = "probantia.cycle_roster.v1"
#: The most bytes that a roster may have.
MAX_ROSTER_BYTES = 1024 * 1024
#: The most seconds that a program may have for one act: a day.
MAX_ACT_SECONDS = 86_400
_UNATTENDED: tuple[Authority, ...] = ("agent", "machine")
#: The acts of the launcher, which starts the program of a run and closes it.
RUN_ACTS: tuple[ActName, ...] = ("start_run", "finish_run")
#: The acts of the stall rule need a messenger, and this package has none.
_WITHOUT_A_STEP = tuple(name for name, act in ACTS.items() if act.step == 0)


def covered_acts() -> dict[ActName, tuple[Role, Authority]]:
    """Return each act for which a roster can name a program, with the role in which it acts.

    Returns
    -------
    dict[ActName, tuple[Role, Authority]]
        The acts in the order of the steps, without the two of the launcher.
    """
    return {
        name: (way.role, way.authority)
        for name, act in ACTS.items()
        for way in act.ways
        if way.authority in _UNATTENDED and name not in (*RUN_ACTS, *_WITHOUT_A_STEP)
    }


@dataclass(frozen=True, slots=True)
class Performer:
    """Who takes one act: the program by its name, the party for which it acts, and its time."""

    act: ActName
    program: str
    party: Party
    seconds: int


@dataclass(frozen=True, slots=True)
class OrderedRun:
    """What the launcher needs: the path of the order, and the party for which it acts."""

    order: Path
    executor: Party


@dataclass(frozen=True, slots=True)
class Roster:
    """Everybody who acts in a cycle without a person; ``run`` is None when nobody starts one."""

    performers: tuple[Performer, ...]
    run: OrderedRun | None

    def performer(self, act: ActName) -> Performer | None:
        """Return who takes an act, or None."""
        return next((one for one in self.performers if one.act == act), None)

    def covers(self, act: ActName) -> bool:
        """Say whether an act can be taken without a person."""
        return self.run is not None if act in RUN_ACTS else self.performer(act) is not None


def _performer(value: JsonValue, where: str) -> Performer:
    entry = Members(value, where)
    performer = Performer(
        act=entry.choice("act", tuple(covered_acts())),
        program=entry.part("program", lambda name, at: matching(name, at, OPAQUE_NAME)),
        party=entry.part("party", read_party),
        seconds=entry.number("seconds", 1, MAX_ACT_SECONDS),
    )
    entry.close()
    return performer


def _run(value: JsonValue, where: str) -> OrderedRun:
    entry = Members(value, where)
    run = OrderedRun(entry.part("order", _path), entry.part("executor", read_party))
    entry.close()
    return run


def _path(value: JsonValue, where: str) -> Path:
    if not isinstance(value, str) or not value.startswith("/") or "\0" in value:
        raise EventError("invalid_value", f"{where} is no absolute path")
    return Path(value)


def parse_roster(data: bytes) -> Roster:
    """Read a roster.

    Parameters
    ----------
    data : bytes
        One JSON object with at most 1 MiB.

    Returns
    -------
    Roster
        The programs in the order of the document, and the order of the run.

    Raises
    ------
    EventError
        When the document has not the strict form, ``wrong_schema`` when it is another one, and
        ``duplicate_member`` when it names two programs for one act.
    """
    try:
        value = parse_strict(data, max_bytes=MAX_ROSTER_BYTES)
    except StrictJsonError as error:
        raise EventError(error.code, error.detail) from None
    entry = Members(value, "roster")
    if entry.part("schema_id", lambda member, _: member) != ROSTER_SCHEMA_ID:
        raise EventError("wrong_schema", f"roster.schema_id is not {ROSTER_SCHEMA_ID}")
    listed = entry.part("programs", array)
    performers = tuple(_performer(one, f"roster.programs[{at}]") for at, one in enumerate(listed))
    run = entry.maybe("run", _run)
    entry.close()
    if len({one.act for one in performers}) != len(performers):
        raise EventError("duplicate_member", "roster.programs names an act twice")
    return Roster(performers, run)
