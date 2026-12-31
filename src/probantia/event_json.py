# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — reading and writing events
"""Read the events of a cycle from strict JSON and write them back.

A history is one JSON array of events in the caller's order. Every event is a closed object: each
member is always there, ``null`` where it does not apply, and nothing else may stand beside it. The
schema ``probantia.stage_transition.v1`` describes one event.

Reading decides whether the bytes have the form of events. Whether the events follow the steps of
the cycle is decided by :func:`probantia.cycle.cycle_state`.

Examples
--------
>>> read_events(b"[]")
()
>>> read_events(b'[{"cycle": "demo", "cycle": "other"}]')
Traceback (most recent call last):
...
probantia.events.EventError: duplicate_key: an object repeats a key
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import fields

from probantia._closed_object import (
    Members,
    array,
    digest,
    flag,
    matching,
    number,
    plain,
    utc_second,
)
from probantia._strict_json import (
    I_JSON_MAX,
    JsonValue,
    StrictJsonError,
    canonical_bytes,
    parse_strict,
)
from probantia.events import (
    CHALLENGE_OUTCOMES,
    CLAIM_REFERENCES,
    EVENT_SCHEMA_ID,
    STRENGTHS,
    Actor,
    AdmissionTerms,
    BlockerTerms,
    Ceiling,
    Challenge,
    ChallengeTerms,
    Citation,
    DeclaredWindow,
    Event,
    EventError,
    EventTerms,
    ExecutionTerms,
    FreezeTerms,
    OwnerWord,
    Party,
    Program,
    ReportTerms,
    RightsAuthority,
)
from probantia.steps import (
    ACTS,
    AUTHORITIES,
    EVIDENCE,
    PLACES,
    PROGRAM_ACTS,
    ROLES,
    ROUTE,
    STEPS,
    ActName,
    Outcome,
    OutcomeName,
    Role,
    Terms,
)

__all__ = ["MAX_HISTORY_BYTES", "event_value", "history_sha256", "read_events", "write_events"]

#: The largest history that is read, in bytes.
MAX_HISTORY_BYTES = 16 * 1024 * 1024

#: The form of an opaque name, of a cycle or of a party.
OPAQUE_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
_MAX_WINDOW_HOURS = 87_600
_ACT_NAMES: tuple[ActName, ...] = tuple(ACTS)
# The stall rule waits for the acts of the steps, never for its own.
_AWAITED: tuple[ActName, ...] = tuple(name for name, act in ACTS.items() if act.step)
_RIGHTS_ROLES: tuple[Role, ...] = tuple(way.role for way in ACTS["withdraw_record"].ways)
_DECLARABLE = frozenset(step.number for step in STEPS if step.window.declarable)
_MUST_DECLARE = frozenset(step.number for step in STEPS if step.window.must_declare)


def read_events(data: bytes) -> tuple[Event, ...]:
    """Read a history from the bytes of one JSON document.

    Parameters
    ----------
    data : bytes
        The exact bytes of a JSON array of events.

    Returns
    -------
    tuple[Event, ...]
        The events in the order of the array. The members of each set stand in ascending order,
        whatever their order in the document was.

    Raises
    ------
    EventError
        When the document is larger than ``MAX_HISTORY_BYTES``, is not strict JSON, or holds
        anything that is not an event in the closed form. The detail names the place.
    """
    try:
        value = parse_strict(data, max_bytes=MAX_HISTORY_BYTES)
    except StrictJsonError as error:
        raise EventError(error.code, error.detail) from None
    return tuple(_event(item, f"events[{at}]") for at, item in enumerate(array(value, "events")))


def write_events(events: Iterable[Event]) -> bytes:
    """Return a history as the canonical bytes of one JSON array.

    Parameters
    ----------
    events : Iterable[Event]
        The events in their order.

    Returns
    -------
    bytes
        The RFC 8785 form. :func:`read_events` returns equal events from it.

    Raises
    ------
    EventError
        When an event made by hand holds a value that strict JSON has no form for.
    """
    try:
        return canonical_bytes([event_value(event) for event in events])
    except StrictJsonError as error:
        raise EventError(error.code, error.detail) from None


def history_sha256(events: Iterable[Event]) -> str:
    """Return the SHA-256 that identifies a history.

    Parameters
    ----------
    events : Iterable[Event]
        The events in their order.

    Returns
    -------
    str
        The digest of the bytes of :func:`write_events`, in lowercase hexadecimal.
    """
    return hashlib.sha256(write_events(events)).hexdigest()


def event_value(event: Event) -> dict[str, JsonValue]:
    """Return one event as the JSON object in which it travels.

    :class:`~probantia.events.EventError` with ``wrong_type`` refuses an event made by hand that
    holds a value for which strict JSON has no form.

    Parameters
    ----------
    event : Event
        The event.

    Returns
    -------
    dict[str, JsonValue]
        Every member of the event and the name of the schema.
    """
    members = {field.name: plain(getattr(event, field.name)) for field in fields(event)}
    return {"schema_id": EVENT_SCHEMA_ID, **members}


def _event(value: JsonValue, where: str) -> Event:
    entry = Members(value, where)
    if entry.part("schema_id", lambda member, _: member) != EVENT_SCHEMA_ID:
        raise EventError("wrong_schema", f"{where}.schema_id is not {EVENT_SCHEMA_ID}")
    name: ActName = entry.choice("act", _ACT_NAMES)
    act = ACTS[name]
    outcomes: dict[OutcomeName, Outcome] = {found.name: found for found in act.outcomes}
    outcome: OutcomeName = entry.choice("outcome", tuple(outcomes))
    stated: Terms | None = outcomes[outcome].terms
    event = Event(
        cycle=entry.part("cycle", _name),
        sequence=entry.number("sequence", 1, I_JSON_MAX),
        recorded_utc=entry.part("recorded_utc", utc_second),
        act=act.name,
        outcome=outcome,
        actor=entry.part("actor", _actor),
        frame_sha256=entry.maybe("frame_sha256", digest),
        records=entry.set_of("records", _citation),
        repairs=tuple(sorted(entry.set_of("repairs", _place))),
        word=entry.maybe("word", _word),
        terms=entry.part("terms", lambda member, at: _terms(member, at, stated)),
    )
    entry.close()
    return event


def _terms(value: JsonValue, where: str, stated: Terms | None) -> EventTerms | None:
    """Read what the outcome states besides; null where it states nothing."""
    if (value is None) != (stated is None):
        raise EventError("terms_do_not_apply", f"{where} does not agree with the outcome")
    return None if stated is None else _READERS[stated](value, where)


def _name(value: JsonValue, where: str) -> str:
    return matching(value, where, OPAQUE_NAME)


def _place(value: JsonValue, where: str) -> int:
    return number(value, where, 1, I_JSON_MAX)


def read_party(value: JsonValue, where: str) -> Party:
    """Return a party with its name and its vendor."""
    entry = Members(value, where)
    party = Party(name=entry.part("name", _name), vendor=entry.maybe("vendor", _name))
    entry.close()
    return party


def _actor(value: JsonValue, where: str) -> Actor:
    entry = Members(value, where)
    actor = Actor(
        party=entry.part("party", read_party),
        role=entry.choice("role", ROLES),
        authority=entry.choice("authority", AUTHORITIES),
    )
    entry.close()
    return actor


def _citation(value: JsonValue, where: str) -> Citation:
    entry = Members(value, where)
    citation = Citation(kind=entry.choice("kind", EVIDENCE), sha256=entry.part("sha256", digest))
    entry.close()
    return citation


def _word(value: JsonValue, where: str) -> OwnerWord:
    entry = Members(value, where)
    word = OwnerWord(
        act=entry.choice("act", _ACT_NAMES),
        subject_sha256=entry.part("subject_sha256", digest),
        record_sha256=entry.part("record_sha256", digest),
    )
    entry.close()
    return word


def _window(value: JsonValue, where: str) -> DeclaredWindow:
    entry = Members(value, where)
    window = DeclaredWindow(
        step=entry.number("step", 1, len(STEPS)),
        hours=entry.number("hours", 1, _MAX_WINDOW_HOURS),
    )
    entry.close()
    if window.step not in _DECLARABLE:
        raise EventError("invalid_value", f"{where}.step has no window that a freeze can declare")
    return window


def _windows(entry: Members, where: str) -> tuple[DeclaredWindow, ...]:
    """Read at most one window for each step, and one for every step that has no default."""
    windows = entry.set_of("windows", _window)
    steps = {window.step for window in windows}
    if len(steps) != len(windows):
        raise EventError("duplicate_member", f"{where}.windows names a step twice")
    if not steps >= _MUST_DECLARE:
        raise EventError("window_not_declared", f"{where}.windows lacks the one of the execution")
    return tuple(sorted(windows, key=lambda window: window.step))


def _challenge(value: JsonValue, where: str) -> Challenge:
    entry = Members(value, where)
    challenge = Challenge(
        score_sha256=entry.part("score_sha256", digest),
        subject_sha256=entry.part("subject_sha256", digest),
        outcome=entry.choice("outcome", CHALLENGE_OUTCOMES),
        separate_runner=entry.part("separate_runner", flag),
    )
    entry.close()
    return challenge


def _program(value: JsonValue, where: str) -> Program:
    entry = Members(value, where)
    program = Program(
        act=entry.choice("act", PROGRAM_ACTS),
        distribution_sha256=entry.part("distribution_sha256", digest),
        challenge=entry.maybe("challenge", _challenge),
    )
    entry.close()
    return program


def _programs(entry: Members, where: str) -> tuple[Program, ...]:
    """Read one program for each act that a program decides."""
    programs = entry.set_of("programs", _program)
    named = [program.act for program in programs]
    if len(set(named)) != len(named):
        raise EventError("duplicate_member", f"{where}.programs names an act twice")
    if set(named) != set(PROGRAM_ACTS):
        raise EventError("program_not_named", f"{where}.programs lacks an act")
    return tuple(sorted(programs, key=lambda program: PROGRAM_ACTS.index(program.act)))


def _failed_challenge(value: JsonValue, where: str) -> ChallengeTerms:
    entry = Members(value, where)
    terms = ChallengeTerms(subject_sha256=entry.part("subject_sha256", digest))
    entry.close()
    return terms


def _freeze(value: JsonValue, where: str) -> FreezeTerms:
    entry = Members(value, where)
    terms = FreezeTerms(
        software_sha256s=entry.set_of("software_sha256s", digest, minimum=1),
        author=entry.part("author", read_party),
        domain_owner=entry.part("domain_owner", read_party),
        executor=entry.part("executor", read_party),
        custodian=entry.part("custodian", read_party),
        evaluator=entry.part("evaluator", read_party),
        windows=_windows(entry, where),
        programs=_programs(entry, where),
    )
    entry.close()
    return terms


def _execution(value: JsonValue, where: str) -> ExecutionTerms:
    entry = Members(value, where)
    terms = ExecutionTerms(place=entry.choice("place", PLACES))
    entry.close()
    return terms


def _ceiling(value: JsonValue, where: str) -> Ceiling:
    entry = Members(value, where)
    ceiling = Ceiling(
        reference=entry.choice("reference", CLAIM_REFERENCES),
        strength=entry.choice("strength", STRENGTHS),
    )
    entry.close()
    return ceiling


def _rights_authority(value: JsonValue, where: str) -> RightsAuthority:
    entry = Members(value, where)
    authority = RightsAuthority(
        role=entry.choice("role", _RIGHTS_ROLES), party=entry.part("party", read_party)
    )
    entry.close()
    return authority


def _admission(value: JsonValue, where: str) -> AdmissionTerms:
    entry = Members(value, where)
    terms = AdmissionTerms(
        ceiling=entry.part("ceiling", _ceiling),
        rights_authority=entry.part("rights_authority", _rights_authority),
    )
    entry.close()
    return terms


def _report(value: JsonValue, where: str) -> ReportTerms:
    entry = Members(value, where)
    terms = ReportTerms(ceiling=entry.part("ceiling", _ceiling))
    entry.close()
    return terms


def _blocker(value: JsonValue, where: str) -> BlockerTerms:
    entry = Members(value, where)
    terms = BlockerTerms(awaited=entry.choice("awaited", _AWAITED), to=entry.choice("to", ROUTE))
    entry.close()
    return terms


_READERS: Mapping[Terms, Callable[[JsonValue, str], EventTerms]] = {
    "admission": _admission,
    "blocker": _blocker,
    "challenge": _failed_challenge,
    "execution": _execution,
    "freeze": _freeze,
    "report": _report,
}
