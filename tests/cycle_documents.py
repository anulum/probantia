# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — hand-written events of one whole cycle
"""State the events of one whole cycle by hand, so that no test asks the package what is right.

Every document says in full who acts in which role, with which authority, on which frame and with
which kinds of records. None of it is taken from the table of steps.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

from probantia.cycle import cycle_state
from probantia.event_json import read_events
from probantia.events import Event, ExecutionTerms, FreezeTerms, Program
from probantia.state import CycleState, Refusal
from probantia.steps import ActName, OutcomeName, Place
from probantia.synthetic import synthetic_event

type Document = dict[str, Any]

START = datetime(2026, 3, 2, 8, tzinfo=UTC)
CEILING = {"reference": "simulator", "strength": "development_comparison"}


def digest(text: str) -> str:
    """Return the SHA-256 of a text, which stands for some record."""
    return hashlib.sha256(text.encode()).hexdigest()


def party(name: str, vendor: str | None = "vendor-one") -> Document:
    """Name a party and its vendor."""
    return {"name": name, "vendor": vendor}


WRITER = party("writer")
SPHERE = party("domain-desk")
SECOND = party("second-reader", "vendor-two")
KEEPER = party("keeper", "vendor-two")
SCORER = party("scorer", None)
RUNNER = party("runner")
OWNER = party("the-owner", None)
ENGINE = party("engine", None)
FRAME = digest("frame version 1")


def _event(
    act: str,
    outcome: str,
    who: tuple[Document, str, str],
    *kinds: str,
    frame: str | None = FRAME,
    word: str | None = None,
    terms: Document | None = None,
) -> Document:
    """Write down one event; its place and time follow from its position in the cycle."""
    actor, role, authority = who
    return {
        "schema_id": "probantia.stage_transition.v1",
        "cycle": "example-cycle",
        "act": act,
        "outcome": outcome,
        "actor": {"party": actor, "role": role, "authority": authority},
        "frame_sha256": frame,
        "records": [{"kind": kind, "sha256": digest(f"{act}: {kind}")} for kind in kinds],
        "repairs": [],
        "word": word
        and {"act": act, "subject_sha256": word, "record_sha256": digest(f"{act}: word")},
        "terms": terms,
    }


_FREEZE = {
    "software_sha256s": [digest("software")],
    "author": WRITER,
    "domain_owner": SPHERE,
    "executor": RUNNER,
    "custodian": KEEPER,
    "evaluator": SCORER,
    "windows": [{"step": 8, "hours": 12}],
    "programs": [
        {
            "act": act,
            "distribution_sha256": digest(f"program of {act}"),
            "challenge": {
                "score_sha256": digest(f"score of {act}"),
                "subject_sha256": digest(f"program of {act}"),
                "outcome": "held",
                "separate_runner": True,
            },
        }
        for act in ("check_custody", "compare_replay", "decide_admission", "decide_report")
    ],
}
_PEER = (SPHERE, "domain_owner", "named_peer")
_WORD = (OWNER, "owner", "owner")
_AUTHOR = (WRITER, "author", "agent")
_AGENT = (party("helper"), "agent", "agent")
_KEEPER = (KEEPER, "custodian", "agent")
_RUNNER = (RUNNER, "executor", "agent")

_ACTS = [
    _event("propose_hypothesis", "recorded", _AGENT, "hypothesis", frame=None),
    _event("draft_frame", "recorded", _AUTHOR, "frame"),
    _event("domain_review", "clear", _PEER, "frame_verdict"),
    _event(
        "second_vendor_review",
        "clear",
        (SECOND, "second_vendor_reviewer", "named_peer"),
        "frame_verdict",
    ),
    _event("freeze_protocol", "given", _WORD, "freeze_record", word=FRAME, terms=_FREEZE),
    _event("register_forecasts", "recorded", _AUTHOR, "forecast", "registration_anchor"),
    _event(
        "request_execution",
        "recorded",
        _AGENT,
        "execution_request",
        terms={"place": "own_compute"},
    ),
    _event("decide_request", "accepted", _PEER, "domain_decision"),
    _event(
        "request_compute",
        "recorded",
        (party("lead"), "manager", "agent"),
        "compute_request",
    ),
    _event("grant_compute", "given", _WORD, word=FRAME),
    _event("start_run", "recorded", _RUNNER, "pre_execution_witness"),
    _event(
        "finish_run",
        "complete",
        _RUNNER,
        "final_image_witness",
        "run_manifest",
        "spend_entry",
    ),
    _event("open_outcomes", "opened", _KEEPER, "opening_record"),
    _event("give_verdict", "recorded", _PEER, "domain_verdict"),
    _event("check_custody", "recorded", _KEEPER, "custody_check"),
    _event("replay_run", "recorded", (party("repeater"), "replayer", "agent"), "replay_output"),
    _event("compare_replay", "reproduced", (ENGINE, "comparator", "machine"), "replay_record"),
    _event(
        "decide_admission",
        "admitted",
        (ENGINE, "admission_engine", "machine"),
        "admission_receipt",
        terms={
            "ceiling": CEILING,
            "rights_authority": {"role": "domain_owner", "party": SPHERE},
        },
    ),
    _event("assemble_report", "recorded", _AGENT, "report", terms={"ceiling": CEILING}),
    _event("decide_report", "admissible", (ENGINE, "report_gate", "machine"), "report_decision"),
    _event("propose_model_update", "recorded", _AGENT, "model_update_proposal"),
    _event("decide_model_update", "accepted", _PEER, "model_decision"),
    _event("decide_release", "released", _PEER, "release_decision"),
    _event("publish", "given", _WORD, "release_record", word=digest("assemble_report: report")),
]
_ACTS[1]["frame_sha256"] = FRAME
_ACTS[1]["records"][0]["sha256"] = FRAME


def text(at: datetime) -> str:
    """Write a time in whole seconds of UTC."""
    return at.strftime("%Y-%m-%dT%H:%M:%SZ")


#: The whole cycle: 24 events, one in each hour.
WHOLE: tuple[Document, ...] = tuple(
    {**event, "sequence": place, "recorded_utc": text(START + timedelta(hours=place))}
    for place, event in enumerate(_ACTS, start=1)
)
PLACES = {event["act"]: place for place, event in enumerate(WHOLE, start=1)}


def until(act: str) -> list[Document]:
    """Return a copy of the events before the first one with the given act, and that one."""
    return copy.deepcopy(list(WHOLE[: PLACES[act]]))


def changed(document: Document, place: tuple[str | int, ...], value: Any) -> Document:
    """Return a copy of a document with another value at one place."""
    result = copy.deepcopy(document)
    target: Any = result
    for step in place[:-1]:
        target = target[step]
    target[place[-1]] = value
    return result


def draft(document: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of an event without what only the recorder knows."""
    return {
        name: copy.deepcopy(value)
        for name, value in document.items()
        if name not in ("cycle", "sequence", "recorded_utc")
    }


def encode(value: Any) -> bytes:
    """Write a value as JSON."""
    return json.dumps(value, ensure_ascii=False).encode()


def events(documents: list[Document]) -> tuple[Event, ...]:
    """Read events from their documents."""
    return read_events(encode(documents))


def legal(history: tuple[Event, ...] | list[Event], now: str | None = None) -> CycleState:
    """Return the state after a history that must be legal, by default at its last event."""
    answer = cycle_state(history, now or (history[-1].recorded_utc if history else text(START)))
    assert isinstance(answer, CycleState), answer
    return answer


def refused(history: tuple[Event, ...] | list[Event]) -> Refusal:
    """Return the refusal of the last event of a history."""
    answer = cycle_state(history, "2027-01-01T00:00:00Z")
    assert isinstance(answer, Refusal), answer
    assert answer.sequence == len(history)
    return answer


def time_of(event: Event) -> datetime:
    """Return when an event was recorded."""
    return datetime.fromisoformat(event.recorded_utc)


type Move = tuple[ActName, OutcomeName]

#: The moves of a cycle on its own compute, one part after another.
REVIEWED: tuple[Move, ...] = (
    ("propose_hypothesis", "recorded"),
    ("draft_frame", "recorded"),
    ("domain_review", "clear"),
    ("second_vendor_review", "clear"),
)
FROZEN: tuple[Move, ...] = (*REVIEWED, ("freeze_protocol", "given"))
REGISTERED: tuple[Move, ...] = (*FROZEN, ("register_forecasts", "recorded"))
ACCEPTED: tuple[Move, ...] = (("request_execution", "recorded"), ("decide_request", "accepted"))
ALLOWED: tuple[Move, ...] = (
    *ACCEPTED,
    ("request_compute", "recorded"),
    ("grant_compute", "given"),
)
RUN: tuple[Move, ...] = (*ALLOWED, ("start_run", "recorded"), ("finish_run", "complete"))
OPENED: tuple[Move, ...] = (("open_outcomes", "opened"), ("give_verdict", "recorded"))
REPLAYED: tuple[Move, ...] = (
    ("check_custody", "recorded"),
    ("replay_run", "recorded"),
    ("compare_replay", "reproduced"),
)
COMPARED: tuple[Move, ...] = (*REGISTERED, *RUN, *OPENED, *REPLAYED)
ADMITTED: tuple[Move, ...] = (*COMPARED, ("decide_admission", "admitted"))
REPORTED: tuple[Move, ...] = (
    *ADMITTED,
    ("assemble_report", "recorded"),
    ("decide_report", "admissible"),
)


#: The same moves when nothing vouches for the programs, so that a peer confirms every answer.
CONFIRMED_COMPARED: tuple[Move, ...] = (
    *REGISTERED,
    *RUN,
    *OPENED,
    ("check_custody", "recorded"),
    ("confirm_custody", "confirmed"),
    ("replay_run", "recorded"),
    ("compare_replay", "reproduced"),
    ("confirm_comparison", "confirmed"),
)
CONFIRMED_ADMITTED: tuple[Move, ...] = (
    *CONFIRMED_COMPARED,
    ("decide_admission", "admitted"),
    ("confirm_admission", "confirmed"),
)


def attempt(
    history: tuple[Event, ...],
    act: ActName,
    outcome: OutcomeName = "recorded",
    change: Callable[[Event], Event] = lambda event: event,
) -> tuple[Event, ...]:
    """Add one made-up event an hour later and change it, without a look at the answer."""
    at = (time_of(history[-1]) if history else START) + timedelta(hours=1)
    return (*history, change(synthetic_event(history, act, outcome, at)))


def grow(
    history: tuple[Event, ...], *moves: Move, programs: tuple[Program, ...] | None = None
) -> tuple[Event, ...]:
    """Add made-up events, one each hour, every one of which must be legal.

    A freeze among them names the given programs, or without any those that are all vouched for.
    """
    for act, outcome in moves:
        history = attempt(history, act, outcome, lambda event: _naming(event, programs))
        legal(history)
    return history


def _naming(event: Event, programs: tuple[Program, ...] | None) -> Event:
    if programs is None or not isinstance(event.terms, FreezeTerms):
        return event
    return replace(event, terms=replace(event.terms, programs=programs))


def request_at(history: tuple[Event, ...], place: Place) -> tuple[Event, ...]:
    """Add an accepted request for an execution at a place."""
    asked = attempt(
        history,
        "request_execution",
        change=lambda event: replace(event, terms=ExecutionTerms(place)),
    )
    return grow(asked, ("decide_request", "accepted"))
