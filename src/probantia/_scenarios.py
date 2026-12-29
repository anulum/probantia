# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the scenarios of the dry cycle
"""List the synthetic cycles that together reach everything that the table of steps knows.

A scenario is a list of moves. A move names an act and an outcome, says how many hours pass before
it, and may spoil the made-up event so that it has to be refused.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from types import MappingProxyType

from probantia.events import (
    AdmissionTerms,
    BlockerTerms,
    Ceiling,
    Citation,
    Event,
    ExecutionTerms,
    OwnerWord,
    ReportTerms,
    RightsAuthority,
)
from probantia.steps import ActName, OutcomeName, Place, Role
from probantia.synthetic import synthetic_freeze, synthetic_party

type Change = Callable[[Event, Sequence[Event]], Event]


@dataclass(frozen=True, slots=True)
class Move:
    """One event to make up: its act and outcome, the hours before it and how to change it."""

    act: ActName
    outcome: OutcomeName = "recorded"
    hours: int = 1
    change: Change | None = None


def _spoil(act: ActName, outcome: OutcomeName, change: Callable[[Event], Event]) -> Move:
    """Return a move whose event is changed without a look at the history."""
    return Move(act, outcome, change=lambda event, _: change(event))


def _request_at(place: Place) -> Move:
    """Request an execution at a place that is not the cycle's own compute."""
    terms = ExecutionTerms(place)
    return _spoil("request_execution", "recorded", lambda event: replace(event, terms=terms))


def _as_role(event: Event, role: Role) -> Event:
    actor = replace(event.actor, role=role, party=synthetic_party(role))
    return replace(event, actor=actor)


def _by_agent(event: Event) -> Event:
    """Let the executor, an agent, take the place of the domain."""
    acting = _as_role(event, "executor")
    return replace(acting, actor=replace(acting.actor, authority="agent"))


def _by_someone_else(event: Event) -> Event:
    party = replace(event.actor.party, name="someone-else")
    return replace(event, actor=replace(event.actor, party=party))


def _by_same_vendor(event: Event) -> Event:
    party = replace(event.actor.party, vendor=synthetic_party("author").vendor)
    return replace(event, actor=replace(event.actor, party=party))


def _on_used_record(event: Event, history: Sequence[Event]) -> Event:
    """Bring the record of the first event as if it were a new frame."""
    used = history[0].records[0].sha256
    return replace(event, frame_sha256=used, records=(Citation("frame", used),))


def _on_word_for_publication(event: Event) -> Event:
    subject = event.frame_sha256 or ""
    return replace(event, word=OwnerWord("publish", subject, subject))


def _on_used_word(event: Event, history: Sequence[Event]) -> Event:
    """Rest a word on the record of an earlier word of the same owner."""
    earlier = next(before.word for before in history if before.word is not None)
    word = replace(earlier, act=event.act)
    return replace(event, word=word)


_TOO_STRONG = Ceiling(reference="simulator", strength="prospective_confirmed")
_UNEARNED = AdmissionTerms(
    ceiling=_TOO_STRONG,
    rights_authority=RightsAuthority("domain_owner", synthetic_party("domain_owner")),
)

_REVIEWED = (
    Move("propose_hypothesis"),
    Move("draft_frame"),
    Move("domain_review", "clear"),
    Move("second_vendor_review", "clear"),
)
_FROZEN = (*_REVIEWED, Move("freeze_protocol", "given"))
_REGISTERED = (*_FROZEN, Move("register_forecasts"))
_ALLOWED = (
    Move("request_execution"),
    Move("decide_request", "accepted"),
    Move("request_compute"),
    Move("grant_compute", "given"),
)
_RUN = (*_ALLOWED, Move("start_run"), Move("finish_run", "complete"))
_JUDGED = (Move("open_outcomes", "opened"), Move("give_verdict"))
_REPLAYED = (Move("check_custody"), Move("replay_run"), Move("compare_replay", "reproduced"))
_COMPARED = (*_REGISTERED, *_RUN, *_JUDGED, *_REPLAYED)
_ADMITTED = (*_COMPARED, Move("decide_admission", "admitted"))
_REPORTED = (*_ADMITTED, Move("assemble_report"), Move("decide_report", "admissible"))
_HANDED_ON = (
    Move("raise_blocker"),
    Move("hand_on_blocker"),
    Move("hand_on_blocker"),
    Move("hand_on_blocker", "deadlock"),
)
_LATE = Move("raise_blocker", hours=169)

#: The scenarios by name.
SCENARIOS: Mapping[str, tuple[Move, ...]] = MappingProxyType(
    {
        "publication": (
            *_REPORTED,
            Move("propose_model_update"),
            Move("decide_model_update", "rejected"),
            Move("propose_model_update"),
            Move("decide_model_update", "accepted"),
            Move("decide_release", "withheld"),
            Move("decide_release", "released"),
            Move("publish", "refused"),
            Move("decide_release", "released"),
            Move("publish", "given"),
        ),
        "review": (
            Move("propose_hypothesis"),
            Move("draft_frame"),
            Move("domain_review", "changes_requested"),
            Move("second_vendor_review", "changes_requested"),
            Move("draft_frame"),
            Move("domain_review", "clear"),
            Move("second_vendor_review", "clear"),
            Move("freeze_protocol", "refused"),
            Move("draft_frame"),
            Move("domain_review", "clear"),
            Move("second_vendor_review", "clear"),
            Move("freeze_protocol", "refused"),
            Move("freeze_protocol", "given"),
        ),
        "request": (
            *_REGISTERED,
            Move("request_execution"),
            Move("decide_request", "declined"),
            Move("request_execution"),
            Move("decide_request", "deferred"),
            Move("request_execution"),
            Move("decide_request", "accepted"),
            Move("request_compute"),
            Move("grant_compute", "refused"),
            Move("request_compute"),
            Move("grant_compute", "given"),
        ),
        "execution": (
            *_REGISTERED,
            *_ALLOWED,
            Move("start_run"),
            Move("finish_run", "failed"),
            *_ALLOWED,
            Move("start_run"),
            Move("finish_run", "incomplete"),
            _request_at("domain_system"),
            Move("decide_request", "accepted"),
            _spoil("start_run", "recorded", _by_agent),
            Move("start_run"),
            Move("finish_run", "complete"),
            Move("freeze_protocol", "given"),
            Move("register_forecasts"),
            _request_at("physical_facility"),
            Move("decide_request", "accepted"),
            Move("approve_physical_part", "refused"),
            Move("approve_physical_part", "given"),
            Move("start_run"),
            Move("finish_run", "complete"),
        ),
        "early opening": (*_FROZEN, *_RUN, Move("open_outcomes", "opened")),
        "missing opening": (*_REGISTERED, *_RUN, Move("open_outcomes", "missing")),
        "replay": (
            *_REGISTERED,
            *_RUN,
            *_JUDGED,
            Move("check_custody"),
            Move("replay_run"),
            Move("compare_replay", "not_reproduced"),
            Move("decide_admission", "refused"),
            Move("decide_admission", "refused"),
            *_REPLAYED,
            Move("decide_admission", "admitted"),
        ),
        "withdrawal": (
            *_REPORTED,
            _spoil("withdraw_record", "recorded", _by_someone_else),
            Move("withdraw_record"),
            Move("restore_record", "rights_missing"),
            Move("restore_record", "restored"),
            Move("decide_admission", "admitted"),
        ),
        "report": (
            *_ADMITTED,
            Move("assemble_report"),
            Move("decide_report", "reference_overreach"),
            Move("assemble_report"),
            Move("decide_report", "strength_overreach"),
            Move("assemble_report"),
            Move("decide_report", "use_not_covered_by_rights"),
            Move("assemble_report"),
            Move("decide_report", "voided_by_upstream_retraction"),
            Move("assemble_report"),
        ),
        "overdue before the run": (
            Move("propose_hypothesis"),
            Move("draft_frame"),
            _LATE,
            *_HANDED_ON,
            Move("domain_review", "clear"),
            Move("second_vendor_review", "clear"),
            Move("freeze_protocol", "given"),
            _LATE,
            Move("register_forecasts"),
            Move("request_execution"),
            _LATE,
            Move("decide_request", "accepted"),
        ),
        "overdue after the run": (
            *_REGISTERED,
            *_RUN,
            _LATE,
            Move("open_outcomes", "opened"),
            _LATE,
            Move("give_verdict"),
            *_REPLAYED,
            Move("decide_admission", "admitted"),
            _LATE,
            Move("assemble_report"),
            Move("decide_report", "admissible"),
            Move("propose_model_update"),
            _LATE,
        ),
        "author as custodian": (
            *_REVIEWED,
            _spoil(
                "freeze_protocol",
                "given",
                lambda event: replace(event, terms=synthetic_freeze(custodian="author")),
            ),
            Move("register_forecasts"),
            *_RUN,
            *_JUDGED,
            *_REPLAYED,
            _spoil("decide_admission", "admitted", lambda event: replace(event, terms=_UNEARNED)),
            Move("decide_admission", "admitted"),
            _spoil(
                "assemble_report",
                "recorded",
                lambda event: replace(event, terms=ReportTerms(_TOO_STRONG)),
            ),
        ),
        "refusals": (
            Move("draft_frame"),
            Move("propose_hypothesis"),
            Move("propose_hypothesis"),
            _spoil("draft_frame", "recorded", lambda event: replace(event, cycle="other-cycle")),
            _spoil("draft_frame", "recorded", lambda event: replace(event, sequence=99)),
            _spoil(
                "draft_frame",
                "recorded",
                lambda event: replace(event, recorded_utc="2000-01-01T00:00:00Z"),
            ),
            _spoil("draft_frame", "recorded", lambda event: _as_role(event, "manager")),
            _spoil(
                "draft_frame",
                "recorded",
                lambda event: replace(event, actor=replace(event.actor, authority="machine")),
            ),
            _spoil("draft_frame", "recorded", lambda event: replace(event, records=())),
            _spoil("draft_frame", "recorded", lambda event: replace(event, repairs=(1,))),
            Move("draft_frame", change=_on_used_record),
            Move("draft_frame"),
            _spoil("draft_frame", "recorded", _by_someone_else),
            _spoil("domain_review", "clear", lambda event: replace(event, frame_sha256=None)),
            _spoil("second_vendor_review", "clear", _by_same_vendor),
            Move("raise_blocker"),
            _spoil(
                "raise_blocker",
                "recorded",
                lambda event: replace(event, terms=BlockerTerms("domain_review", "recorder")),
            ),
            Move("domain_review", "clear"),
            Move("second_vendor_review", "clear"),
            _spoil("freeze_protocol", "given", lambda event: replace(event, word=None)),
            _spoil("freeze_protocol", "given", _on_word_for_publication),
            Move("freeze_protocol", "given"),
            *_ALLOWED[:3],
            Move("grant_compute", "given", change=_on_used_word),
        ),
    }
)
