# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the steps of a discovery cycle
"""State the sixteen steps of a discovery cycle as data that nothing can change.

A step has one or more acts, because in some steps one party asks and another one answers. An act
says who may take it and with which authority, what must stand on record before it, what may not
stand, and for each of its outcomes which records the event cites, what stands afterwards and what
no longer does. :mod:`probantia.cycle` decides by this table alone.

The page ``docs/cycle-steps.md`` states the same table for people. A test compares the two row by
row, so neither can change without the other.

Four acts are decided by a program. What they leave counts at once when the freeze vouches for the
program: a planted challenge of exactly this program held, and somebody else ran it. Otherwise it is
provisional until a named peer confirms it.

Three further acts belong to no step. :data:`STALL_ACTS` tell the parties on a fixed route that the
window of a step has passed, and :data:`CHALLENGE_ACT` tells that a program missed planted defects.

Examples
--------
>>> freeze = ACTS["freeze_protocol"]
>>> freeze.step, freeze.ways[0].authority, freeze.ways[0].needs
(4, 'owner', ('domain_clearance', 'second_vendor_clearance'))
>>> [step.number for step in STEPS if step.window.hours == 48]
[3, 6, 11]
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

__all__ = [
    "ACTS",
    "AUTHORITIES",
    "CHALLENGE_ACT",
    "EVIDENCE",
    "FAILURE_STATES",
    "FIXED_ROLES",
    "PLACES",
    "PROGRAM_ACTS",
    "PROVISIONAL",
    "REPEATED_EVIDENCE",
    "ROLES",
    "ROUTE",
    "STALL_ACTS",
    "STEPS",
    "Act",
    "Outcome",
    "Step",
    "Way",
    "Window",
]

type Authority = Literal["machine", "agent", "named_peer", "owner"]
type Role = Literal[
    "agent",
    "author",
    "executor",
    "custodian",
    "evaluator",
    "domain_owner",
    "second_vendor_reviewer",
    "confirmer",
    "manager",
    "owner",
    "facility_owner",
    "producer",
    "replayer",
    "comparator",
    "admission_engine",
    "report_gate",
    "cycle_runner",
]
type Place = Literal["own_compute", "domain_system", "physical_facility"]
type Stop = Literal["awaited_party", "group_manager", "recorder", "owner"]
type Evidence = Literal[
    "admission_receipt",
    "blocker_record",
    "challenge_score",
    "compute_request",
    "confirmation",
    "custody_check",
    "deadlock_record",
    "delivery_receipt",
    "disposition",
    "domain_decision",
    "domain_verdict",
    "execution_request",
    "final_image_witness",
    "forecast",
    "frame",
    "frame_verdict",
    "freeze_record",
    "hypothesis",
    "model_decision",
    "model_update_proposal",
    "opening_record",
    "pre_execution_witness",
    "registration_anchor",
    "release_decision",
    "release_record",
    "replay_output",
    "replay_record",
    "report",
    "report_decision",
    "run_manifest",
    "spend_entry",
    "statement_of_absence",
    "usage_rights",
]
type Fact = Literal[
    "hypothesis",
    "frame",
    "domain_review",
    "domain_clearance",
    "second_vendor_review",
    "second_vendor_clearance",
    "freeze",
    "forecasts",
    "request",
    "own_compute",
    "domain_system",
    "physical_facility",
    "acceptance",
    "compute_request",
    "compute_word",
    "physical_word",
    "run_start",
    "run",
    "opening",
    "verdict",
    "custody_check",
    "unconfirmed_custody_check",
    "replay",
    "comparison",
    "reproduction",
    "unconfirmed_comparison",
    "admission",
    "rights_authority",
    "unconfirmed_admission",
    "doubt",
    "withdrawal",
    "report",
    "admissible_report",
    "unconfirmed_report",
    "model_update_proposal",
    "model_decision",
    "release",
    "publication",
]
type FailureState = Literal[
    "frame_review_overdue",
    "registration_late",
    "request_declined",
    "request_deferred",
    "domain_disposition_overdue",
    "run_failed",
    "run_incomplete",
    "opening_overdue",
    "opening_missing",
    "opened_before_registration",
    "verdict_overdue",
    "replay_not_reproduced",
    "custody_not_confirmed",
    "comparison_not_confirmed",
    "admission_not_confirmed",
    "foreign_authority_ignored",
    "restore_without_current_rights",
    "claim_overreach_refused",
    "use_not_covered_by_rights",
    "voided_by_upstream_retraction",
    "report_overdue",
    "report_not_confirmed",
    "decision_overdue",
]
type ActName = Literal[
    "propose_hypothesis",
    "draft_frame",
    "domain_review",
    "second_vendor_review",
    "freeze_protocol",
    "register_forecasts",
    "request_execution",
    "decide_request",
    "request_compute",
    "grant_compute",
    "approve_physical_part",
    "start_run",
    "finish_run",
    "open_outcomes",
    "give_verdict",
    "check_custody",
    "confirm_custody",
    "replay_run",
    "compare_replay",
    "confirm_comparison",
    "decide_admission",
    "confirm_admission",
    "withdraw_record",
    "restore_record",
    "keep_record",
    "assemble_report",
    "decide_report",
    "confirm_report",
    "propose_model_update",
    "decide_model_update",
    "decide_release",
    "publish",
    "raise_blocker",
    "hand_on_blocker",
    "report_failed_challenge",
]
type OutcomeName = Literal[
    "recorded",
    "clear",
    "changes_requested",
    "given",
    "refused",
    "accepted",
    "declined",
    "deferred",
    "complete",
    "failed",
    "incomplete",
    "opened",
    "missing",
    "reproduced",
    "not_reproduced",
    "confirmed",
    "admitted",
    "restored",
    "rights_missing",
    "admissible",
    "reference_overreach",
    "strength_overreach",
    "use_not_covered_by_rights",
    "voided_by_upstream_retraction",
    "rejected",
    "released",
    "withheld",
    "deadlock",
]
type Effect = Literal["taken", "refused", "failed", "told"]
type Terms = Literal["admission", "blocker", "challenge", "execution", "freeze", "report"]
type FrameBinding = Literal["none", "new", "drafted", "frozen", "awaited"]
type WordSubject = Literal["frame", "receipt", "report"]

#: Who can stand behind an act, from a program without judgement to the owner's own word.
AUTHORITIES: tuple[Authority, ...] = ("machine", "agent", "named_peer", "owner")
#: Every role in which a party can act or be named.
ROLES: tuple[Role, ...] = (
    "agent",
    "author",
    "executor",
    "custodian",
    "evaluator",
    "domain_owner",
    "second_vendor_reviewer",
    "confirmer",
    "manager",
    "owner",
    "facility_owner",
    "producer",
    "replayer",
    "comparator",
    "admission_engine",
    "report_gate",
    "cycle_runner",
)
#: The roles that one party holds as soon as it has acted in them. The freeze repeats the author and
#: the domain owner and names the executor, the custodian and the evaluator; only another freeze
#: names others.
FIXED_ROLES: frozenset[Role] = frozenset(
    {"author", "domain_owner", "executor", "custodian", "evaluator", "owner"}
)
#: Where an execution can take place. The request names the place, and the domain accepts it.
PLACES: tuple[Place, ...] = ("own_compute", "domain_system", "physical_facility")
#: Whom a blocker reaches, in this order.
ROUTE: tuple[Stop, ...] = ("awaited_party", "group_manager", "recorder", "owner")
#: Every kind of record that an event can cite.
EVIDENCE: tuple[Evidence, ...] = (
    "admission_receipt",
    "blocker_record",
    "challenge_score",
    "compute_request",
    "confirmation",
    "custody_check",
    "deadlock_record",
    "delivery_receipt",
    "disposition",
    "domain_decision",
    "domain_verdict",
    "execution_request",
    "final_image_witness",
    "forecast",
    "frame",
    "frame_verdict",
    "freeze_record",
    "hypothesis",
    "model_decision",
    "model_update_proposal",
    "opening_record",
    "pre_execution_witness",
    "registration_anchor",
    "release_decision",
    "release_record",
    "replay_output",
    "replay_record",
    "report",
    "report_decision",
    "run_manifest",
    "spend_entry",
    "statement_of_absence",
    "usage_rights",
)
#: The kinds of which one event can cite several.
REPEATED_EVIDENCE: frozenset[Evidence] = frozenset({"forecast", "spend_entry"})


@dataclass(frozen=True, slots=True)
class Window:
    """How long a step may wait for its acts.

    Attributes
    ----------
    hours : int | None
        The hours that hold when the freeze declares none; ``None`` when the wait has no window.
    declarable : bool
        Whether the freeze may declare another window.
    must_declare : bool
        Whether the freeze has to declare one, because there is no other.
    """

    hours: int | None
    declarable: bool = True
    must_declare: bool = False


@dataclass(frozen=True, slots=True)
class Way:
    """One way in which an act can be taken.

    Attributes
    ----------
    role : Role
        The role of the party that acts.
    authority : Authority
        The authority with which it acts.
    needs : tuple[Fact, ...]
        What must stand on record before.
    """

    role: Role
    authority: Authority
    needs: tuple[Fact, ...]


@dataclass(frozen=True, slots=True)
class Outcome:
    """One of the ends that an act can have.

    Attributes
    ----------
    name : OutcomeName
        The word that the event states.
    cites : tuple[Evidence, ...]
        The records that the event has to cite, no more and no fewer.
    leaves : tuple[Fact, ...]
        What stands on record afterwards.
    ends : tuple[Fact, ...]
        What no longer stands.
    needs : tuple[Fact, ...]
        What this outcome needs beyond what the act needs.
    effect : Effect
        Whether the event counts as taken, refused, failed or, for a blocker, as told.
    failure : FailureState | None
        The failure state that the outcome is.
    without : tuple[Fact, FailureState] | None
        What should stand before, and the failure state when it does not. The event is recorded all
        the same, but the cycle neither waits for the act nor offers it before that.
    repaired_by : tuple[ActName, ...]
        The acts that can repair it. The next of them has to name this event.
    put_off : bool
        Whether the matter was only put off, so that the cycle still waits for the next attempt.
    terms : Terms | None
        What the event states besides, if anything.
    releases : ActName | None
        The act whose provisional answer comes into force with it: what that act left, and what it
        stated.
    """

    name: OutcomeName
    cites: tuple[Evidence, ...]
    leaves: tuple[Fact, ...] = ()
    ends: tuple[Fact, ...] = ()
    needs: tuple[Fact, ...] = ()
    effect: Effect = "taken"
    failure: FailureState | None = None
    without: tuple[Fact, FailureState] | None = None
    repaired_by: tuple[ActName, ...] = ()
    put_off: bool = False
    terms: Terms | None = None
    releases: ActName | None = None


@dataclass(frozen=True, slots=True)
class Act:
    """One thing that one party does in a step.

    Attributes
    ----------
    name : ActName
        The word that the event states.
    step : int
        The number of the step; 0 for the two acts of the stall rule.
    ways : tuple[Way, ...]
        Who may take it, and what each of them needs.
    bars : tuple[Fact, ...]
        What may not stand on record.
    outcomes : tuple[Outcome, ...]
        The ends that it can have.
    frame : FrameBinding
        The frame digest that the event has to name: none, the one it brings, the newest version,
        the frozen one, or the one of the act that a blocker is about.
    awaited : bool
        Whether the cycle waits for it as soon as it is possible.
    until : Fact | None
        What ends the waiting although the act stays possible.
    overdue : FailureState | None
        The failure state when its window passes; a blocker is due with or without one.
    clock_runs_on : bool
        Whether the window goes on for the next act of the step instead of beginning again.
    word : WordSubject | None
        What the owner's word for this act has to name.
    apart_from : tuple[Role, ...]
        The roles whose holders may not take this act.
    other_vendor_than : Role | None
        The role from whose holder the acting party must have another vendor. Both vendors have to
        be known.
    unconfirmed : Fact | None
        For an act that a program decides: what stands in place of its result while the freeze
        vouches for no program that has shown what it notices. A confirmation puts the result in
        force.
    hours : int | None
        How long the act may wait when the window of its step does not hold for it.
    """

    name: ActName
    step: int
    ways: tuple[Way, ...]
    bars: tuple[Fact, ...]
    outcomes: tuple[Outcome, ...]
    frame: FrameBinding = "frozen"
    awaited: bool = True
    until: Fact | None = None
    overdue: FailureState | None = None
    clock_runs_on: bool = False
    word: WordSubject | None = None
    apart_from: tuple[Role, ...] = ()
    other_vendor_than: Role | None = None
    unconfirmed: Fact | None = None
    hours: int | None = None


@dataclass(frozen=True, slots=True)
class Step:
    """One step of the cycle.

    Attributes
    ----------
    number : int
        Its place, from 1 to 16.
    title : str
        What happens in it, in plain words.
    window : Window
        How long it may wait.
    done : tuple[Fact, ...]
        What stands on record when it is complete; empty for a step that is never complete.
    failures : tuple[FailureState, ...]
        Its failure states.
    acts : tuple[Act, ...]
        Its acts, in their order.
    """

    number: int
    title: str
    window: Window
    done: tuple[Fact, ...]
    failures: tuple[FailureState, ...]
    acts: tuple[Act, ...]


_REQUESTED: tuple[Fact, ...] = ("request", "own_compute", "domain_system", "physical_facility")
_ALLOWED: tuple[Fact, ...] = ("acceptance", "compute_request", "compute_word", "physical_word")
_BY_RIGHTS: tuple[tuple[Role, Authority], ...] = (
    ("domain_owner", "named_peer"),
    ("producer", "named_peer"),
    ("custodian", "named_peer"),
    ("owner", "owner"),
)


def _gate_refuses(name: OutcomeName, failure: FailureState) -> Outcome:
    """Return a refusal of the report gate, which only another report can repair."""
    return Outcome(
        name,
        ("report_decision",),
        ends=("report",),
        effect="failed",
        failure=failure,
        repaired_by=("assemble_report",),
    )


#: How long the cycle waits for a confirmation, and for the answer to a doubt.
_ANSWER_HOURS = 48


def _confirmation(
    confirmed: ActName,
    provisional: Fact,
    failure: FailureState,
    also_ends: tuple[Fact, ...] = (),
) -> tuple[Outcome, ...]:
    """Return the two ends of a confirmation: the answer of a program comes into force or is gone."""
    return (
        Outcome("confirmed", ("confirmation",), ends=(provisional,), releases=confirmed),
        Outcome(
            "refused",
            ("confirmation",),
            ends=(provisional, *also_ends),
            effect="failed",
            failure=failure,
            repaired_by=(confirmed,),
        ),
    )


STEPS: tuple[Step, ...] = (
    Step(
        1,
        "Propose a hypothesis",
        Window(None, declarable=False),
        ("hypothesis",),
        (),
        (
            Act(
                "propose_hypothesis",
                1,
                (Way("agent", "agent", ()),),
                ("hypothesis",),
                (Outcome("recorded", ("hypothesis",), leaves=("hypothesis",)),),
                frame="none",
            ),
        ),
    ),
    Step(
        2,
        "Draft the frame",
        Window(None, declarable=False),
        ("frame",),
        (),
        (
            Act(
                "draft_frame",
                2,
                (Way("author", "agent", ("hypothesis",)),),
                ("opening",),
                (
                    Outcome(
                        "recorded",
                        ("frame",),
                        leaves=("frame",),
                        ends=(
                            "domain_review",
                            "domain_clearance",
                            "second_vendor_review",
                            "second_vendor_clearance",
                        ),
                    ),
                ),
                frame="new",
                until="frame",
            ),
        ),
    ),
    Step(
        3,
        "Review the frame",
        Window(48, declarable=False),
        ("domain_clearance", "second_vendor_clearance"),
        ("frame_review_overdue",),
        (
            Act(
                "domain_review",
                3,
                (Way("domain_owner", "named_peer", ("frame",)),),
                ("domain_review", "opening"),
                (
                    Outcome(
                        "clear", ("frame_verdict",), leaves=("domain_review", "domain_clearance")
                    ),
                    Outcome(
                        "changes_requested",
                        ("frame_verdict",),
                        leaves=("domain_review",),
                        effect="refused",
                        repaired_by=("draft_frame",),
                    ),
                ),
                frame="drafted",
                overdue="frame_review_overdue",
                apart_from=("author", "second_vendor_reviewer"),
            ),
            Act(
                "second_vendor_review",
                3,
                (Way("second_vendor_reviewer", "named_peer", ("frame",)),),
                ("second_vendor_review", "opening"),
                (
                    Outcome(
                        "clear",
                        ("frame_verdict",),
                        leaves=("second_vendor_review", "second_vendor_clearance"),
                    ),
                    Outcome(
                        "changes_requested",
                        ("frame_verdict",),
                        leaves=("second_vendor_review",),
                        effect="refused",
                        repaired_by=("draft_frame",),
                    ),
                ),
                frame="drafted",
                overdue="frame_review_overdue",
                apart_from=("author", "domain_owner"),
                other_vendor_than="author",
            ),
        ),
    ),
    Step(
        4,
        "Freeze the protocol and fix the roles",
        Window(None, declarable=False),
        ("freeze",),
        (),
        (
            Act(
                "freeze_protocol",
                4,
                (Way("owner", "owner", ("domain_clearance", "second_vendor_clearance")),),
                ("run_start", "opening"),
                (
                    Outcome(
                        "given",
                        ("freeze_record",),
                        leaves=("freeze",),
                        ends=("forecasts", *_REQUESTED, *_ALLOWED, "run"),
                        terms="freeze",
                    ),
                    Outcome(
                        "refused",
                        (),
                        effect="refused",
                        repaired_by=("freeze_protocol", "draft_frame"),
                    ),
                ),
                frame="drafted",
                until="freeze",
                word="frame",
            ),
        ),
    ),
    Step(
        5,
        "Register the forecasts",
        Window(24),
        ("forecasts",),
        ("registration_late",),
        (
            Act(
                "register_forecasts",
                5,
                (Way("author", "agent", ("freeze",)),),
                ("forecasts", "opening"),
                (Outcome("recorded", ("forecast", "registration_anchor"), leaves=("forecasts",)),),
                overdue="registration_late",
            ),
        ),
    ),
    Step(
        6,
        "Request the execution from the domain and receive its answer",
        Window(48),
        ("acceptance",),
        ("request_declined", "request_deferred", "domain_disposition_overdue"),
        (
            Act(
                "request_execution",
                6,
                (Way("agent", "agent", ("freeze",)),),
                ("request",),
                (
                    Outcome(
                        "recorded",
                        ("execution_request",),
                        leaves=("request",),
                        terms="execution",
                    ),
                ),
            ),
            Act(
                "decide_request",
                6,
                (Way("domain_owner", "named_peer", ("request",)),),
                ("acceptance",),
                (
                    Outcome("accepted", ("domain_decision",), leaves=("acceptance",)),
                    Outcome(
                        "declined",
                        ("domain_decision",),
                        ends=_REQUESTED,
                        effect="failed",
                        failure="request_declined",
                        repaired_by=("request_execution",),
                    ),
                    Outcome(
                        "deferred",
                        ("domain_decision",),
                        ends=_REQUESTED,
                        effect="failed",
                        failure="request_deferred",
                        repaired_by=("request_execution",),
                        put_off=True,
                    ),
                ),
                overdue="domain_disposition_overdue",
            ),
        ),
    ),
    Step(
        7,
        "Request compute, when the cycle's own compute is used",
        Window(None),
        ("compute_word",),
        (),
        (
            Act(
                "request_compute",
                7,
                (Way("manager", "agent", ("acceptance", "own_compute")),),
                ("compute_request",),
                (Outcome("recorded", ("compute_request",), leaves=("compute_request",)),),
            ),
            Act(
                "grant_compute",
                7,
                (Way("owner", "owner", ("compute_request",)),),
                ("compute_word",),
                (
                    Outcome("given", (), leaves=("compute_word",)),
                    Outcome(
                        "refused",
                        (),
                        ends=("compute_request",),
                        effect="refused",
                        repaired_by=("request_compute",),
                    ),
                ),
                word="frame",
            ),
        ),
    ),
    Step(
        8,
        "Execute",
        Window(None, must_declare=True),
        ("run",),
        ("run_failed", "run_incomplete"),
        (
            Act(
                "approve_physical_part",
                8,
                (Way("owner", "owner", ("acceptance", "physical_facility")),),
                ("physical_word",),
                (
                    Outcome("given", (), leaves=("physical_word",)),
                    Outcome(
                        "refused",
                        (),
                        effect="refused",
                        repaired_by=("approve_physical_part",),
                    ),
                ),
                word="frame",
            ),
            Act(
                "start_run",
                8,
                (
                    Way(
                        "executor",
                        "agent",
                        ("freeze", "acceptance", "own_compute", "compute_word"),
                    ),
                    Way("domain_owner", "named_peer", ("freeze", "acceptance", "domain_system")),
                    Way(
                        "facility_owner",
                        "named_peer",
                        ("freeze", "acceptance", "physical_facility", "physical_word"),
                    ),
                ),
                ("run_start", "run"),
                (Outcome("recorded", ("pre_execution_witness",), leaves=("run_start",)),),
                clock_runs_on=True,
            ),
            Act(
                "finish_run",
                8,
                (
                    Way("executor", "agent", ("run_start", "own_compute")),
                    Way("domain_owner", "named_peer", ("run_start", "domain_system")),
                    Way("facility_owner", "named_peer", ("run_start", "physical_facility")),
                ),
                (),
                (
                    Outcome(
                        "complete",
                        ("final_image_witness", "run_manifest", "spend_entry"),
                        leaves=("run",),
                        ends=("run_start",),
                    ),
                    Outcome(
                        "failed",
                        ("run_manifest", "spend_entry"),
                        ends=("run_start", *_REQUESTED, *_ALLOWED),
                        effect="failed",
                        failure="run_failed",
                        repaired_by=("request_execution",),
                    ),
                    Outcome(
                        "incomplete",
                        ("final_image_witness", "run_manifest", "spend_entry"),
                        ends=("run_start", *_REQUESTED, *_ALLOWED),
                        effect="failed",
                        failure="run_incomplete",
                        repaired_by=("request_execution",),
                    ),
                ),
            ),
        ),
    ),
    Step(
        9,
        "Open the outcomes for the first time",
        Window(72),
        ("opening",),
        ("opening_overdue", "opening_missing", "opened_before_registration"),
        (
            Act(
                "open_outcomes",
                9,
                (Way("custodian", "agent", ("run",)),),
                ("opening",),
                (
                    Outcome(
                        "opened",
                        ("opening_record",),
                        leaves=("opening",),
                        without=("forecasts", "opened_before_registration"),
                    ),
                    Outcome(
                        "missing",
                        ("statement_of_absence",),
                        leaves=("opening",),
                        effect="failed",
                        failure="opening_missing",
                    ),
                ),
                overdue="opening_overdue",
            ),
        ),
    ),
    Step(
        10,
        "Receive the verdict of the domain",
        Window(72),
        ("verdict",),
        ("verdict_overdue",),
        (
            Act(
                "give_verdict",
                10,
                (Way("domain_owner", "named_peer", ("opening",)),),
                ("verdict",),
                (Outcome("recorded", ("domain_verdict",), leaves=("verdict",)),),
                overdue="verdict_overdue",
            ),
        ),
    ),
    Step(
        11,
        "Check the custody and replay the run",
        Window(48),
        ("comparison",),
        ("replay_not_reproduced", "custody_not_confirmed", "comparison_not_confirmed"),
        (
            Act(
                "check_custody",
                11,
                (Way("custodian", "agent", ("verdict",)),),
                ("custody_check", "unconfirmed_custody_check"),
                (
                    Outcome(
                        "recorded",
                        ("custody_check",),
                        leaves=("custody_check",),
                        ends=("comparison", "reproduction", "unconfirmed_comparison"),
                    ),
                ),
                clock_runs_on=True,
                unconfirmed="unconfirmed_custody_check",
            ),
            Act(
                "confirm_custody",
                11,
                (Way("confirmer", "named_peer", ("unconfirmed_custody_check",)),),
                (),
                _confirmation(
                    "check_custody",
                    "unconfirmed_custody_check",
                    "custody_not_confirmed",
                    (
                        "replay",
                        "comparison",
                        "reproduction",
                        "unconfirmed_comparison",
                        "unconfirmed_admission",
                    ),
                ),
                apart_from=("author", "executor", "custodian"),
                hours=_ANSWER_HOURS,
            ),
            Act(
                "replay_run",
                11,
                (Way("replayer", "agent", ("custody_check",)),),
                ("replay",),
                (Outcome("recorded", ("replay_output",), leaves=("replay",)),),
                clock_runs_on=True,
                apart_from=("author", "domain_owner", "executor", "custodian", "evaluator"),
            ),
            Act(
                "compare_replay",
                11,
                (Way("comparator", "machine", ("replay",)),),
                ("comparison", "unconfirmed_comparison"),
                (
                    Outcome(
                        "reproduced", ("replay_record",), leaves=("comparison", "reproduction")
                    ),
                    Outcome(
                        "not_reproduced",
                        ("replay_record",),
                        leaves=("comparison",),
                        effect="failed",
                        failure="replay_not_reproduced",
                    ),
                ),
                unconfirmed="unconfirmed_comparison",
            ),
            Act(
                "confirm_comparison",
                11,
                (Way("confirmer", "named_peer", ("unconfirmed_comparison",)),),
                (),
                _confirmation(
                    "compare_replay",
                    "unconfirmed_comparison",
                    "comparison_not_confirmed",
                    ("unconfirmed_admission",),
                ),
                apart_from=("author", "executor", "replayer", "comparator"),
                hours=_ANSWER_HOURS,
            ),
        ),
    ),
    Step(
        12,
        "Admit or refuse",
        Window(0, declarable=False),
        ("admission",),
        ("admission_not_confirmed",),
        (
            Act(
                "decide_admission",
                12,
                (Way("admission_engine", "machine", ("comparison",)),),
                (
                    "admission",
                    "withdrawal",
                    "unconfirmed_custody_check",
                    "unconfirmed_comparison",
                    "unconfirmed_admission",
                ),
                (
                    Outcome(
                        "admitted",
                        ("admission_receipt",),
                        leaves=("admission", "rights_authority"),
                        needs=("reproduction",),
                        terms="admission",
                    ),
                    Outcome(
                        "refused",
                        ("admission_receipt",),
                        ends=("custody_check", "replay"),
                        effect="refused",
                        repaired_by=("decide_admission", "check_custody"),
                    ),
                ),
                unconfirmed="unconfirmed_admission",
            ),
            Act(
                "confirm_admission",
                12,
                (Way("second_vendor_reviewer", "named_peer", ("unconfirmed_admission",)),),
                ("unconfirmed_custody_check", "unconfirmed_comparison"),
                _confirmation(
                    "decide_admission", "unconfirmed_admission", "admission_not_confirmed"
                ),
                apart_from=("author", "domain_owner", "admission_engine"),
                other_vendor_than="author",
                hours=_ANSWER_HOURS,
            ),
        ),
    ),
    Step(
        13,
        "Withdraw or restore the record",
        Window(None, declarable=False),
        (),
        ("foreign_authority_ignored", "restore_without_current_rights"),
        (
            Act(
                "withdraw_record",
                13,
                tuple(Way(role, level, ("rights_authority",)) for role, level in _BY_RIGHTS),
                ("withdrawal",),
                (
                    Outcome(
                        "recorded",
                        ("disposition",),
                        leaves=("withdrawal",),
                        ends=(
                            "admission",
                            "doubt",
                            "report",
                            "admissible_report",
                            "unconfirmed_report",
                            "model_update_proposal",
                            "model_decision",
                            "release",
                            "publication",
                        ),
                    ),
                ),
                awaited=False,
                word="receipt",
            ),
            Act(
                "restore_record",
                13,
                tuple(Way(role, level, ("withdrawal",)) for role, level in _BY_RIGHTS),
                (),
                (
                    Outcome("restored", ("disposition", "usage_rights"), ends=("withdrawal",)),
                    Outcome(
                        "rights_missing",
                        ("disposition",),
                        effect="failed",
                        failure="restore_without_current_rights",
                        repaired_by=("restore_record",),
                    ),
                ),
                awaited=False,
                word="receipt",
            ),
            Act(
                "keep_record",
                13,
                tuple(Way(role, level, ("doubt",)) for role, level in _BY_RIGHTS),
                (),
                (Outcome("recorded", ("disposition",), ends=("doubt",)),),
                word="receipt",
                hours=_ANSWER_HOURS,
            ),
        ),
    ),
    Step(
        14,
        "Render the report",
        Window(24),
        ("admissible_report",),
        (
            "claim_overreach_refused",
            "use_not_covered_by_rights",
            "voided_by_upstream_retraction",
            "report_overdue",
            "report_not_confirmed",
        ),
        (
            Act(
                "assemble_report",
                14,
                (Way("agent", "agent", ("admission",)),),
                ("report",),
                (Outcome("recorded", ("report",), leaves=("report",), terms="report"),),
                overdue="report_overdue",
                clock_runs_on=True,
            ),
            Act(
                "decide_report",
                14,
                (Way("report_gate", "machine", ("report",)),),
                ("admissible_report", "unconfirmed_report"),
                (
                    Outcome("admissible", ("report_decision",), leaves=("admissible_report",)),
                    _gate_refuses("reference_overreach", "claim_overreach_refused"),
                    _gate_refuses("strength_overreach", "claim_overreach_refused"),
                    _gate_refuses("use_not_covered_by_rights", "use_not_covered_by_rights"),
                    _gate_refuses("voided_by_upstream_retraction", "voided_by_upstream_retraction"),
                ),
                overdue="report_overdue",
                unconfirmed="unconfirmed_report",
            ),
            Act(
                "confirm_report",
                14,
                (Way("second_vendor_reviewer", "named_peer", ("unconfirmed_report",)),),
                (),
                _confirmation("decide_report", "unconfirmed_report", "report_not_confirmed"),
                apart_from=("author", "domain_owner", "report_gate"),
                other_vendor_than="author",
                hours=_ANSWER_HOURS,
            ),
        ),
    ),
    Step(
        15,
        "Propose an update of a model",
        Window(168),
        ("model_decision",),
        ("decision_overdue",),
        (
            Act(
                "propose_model_update",
                15,
                (Way("agent", "agent", ("admissible_report",)),),
                ("model_update_proposal", "release"),
                (
                    Outcome(
                        "recorded",
                        ("model_update_proposal",),
                        leaves=("model_update_proposal",),
                        ends=("model_decision",),
                    ),
                ),
                awaited=False,
            ),
            Act(
                "decide_model_update",
                15,
                (Way("domain_owner", "named_peer", ("model_update_proposal",)),),
                (),
                (
                    Outcome(
                        "accepted",
                        ("model_decision",),
                        leaves=("model_decision",),
                        ends=("model_update_proposal",),
                    ),
                    Outcome(
                        "rejected",
                        ("model_decision",),
                        leaves=("model_decision",),
                        ends=("model_update_proposal",),
                        effect="refused",
                    ),
                ),
                overdue="decision_overdue",
            ),
        ),
    ),
    Step(
        16,
        "Publish anything outward",
        Window(None),
        ("publication",),
        (),
        (
            Act(
                "decide_release",
                16,
                (Way("domain_owner", "named_peer", ("admissible_report",)),),
                ("model_update_proposal", "release"),
                (
                    Outcome("released", ("release_decision",), leaves=("release",)),
                    Outcome(
                        "withheld",
                        ("release_decision",),
                        effect="refused",
                        repaired_by=("decide_release",),
                    ),
                ),
                awaited=False,
            ),
            Act(
                "publish",
                16,
                (Way("owner", "owner", ("release",)),),
                (),
                (
                    Outcome(
                        "given", ("release_record",), leaves=("publication",), ends=("release",)
                    ),
                    Outcome(
                        "refused",
                        (),
                        ends=("release",),
                        effect="refused",
                        repaired_by=("decide_release",),
                    ),
                ),
                word="report",
            ),
        ),
    ),
)

#: The two acts of the stall rule. They tell the parties on the route that a window has passed.
STALL_ACTS: tuple[Act, ...] = (
    Act(
        "raise_blocker",
        0,
        (Way("cycle_runner", "machine", ()),),
        (),
        (
            Outcome(
                "recorded",
                ("blocker_record", "delivery_receipt"),
                effect="told",
                terms="blocker",
            ),
        ),
        frame="awaited",
        awaited=False,
    ),
    Act(
        "hand_on_blocker",
        0,
        (Way("cycle_runner", "machine", ()),),
        (),
        (
            Outcome("recorded", ("delivery_receipt",), effect="told", terms="blocker"),
            Outcome(
                "deadlock",
                ("deadlock_record", "delivery_receipt"),
                effect="told",
                terms="blocker",
            ),
        ),
        frame="awaited",
        awaited=False,
    ),
)

#: What tells the cycle, whatever its step is, that a program which it relies on missed defects.
CHALLENGE_ACT = Act(
    "report_failed_challenge",
    0,
    (Way("cycle_runner", "machine", ("freeze",)),),
    (),
    (Outcome("recorded", ("challenge_score",), effect="told", terms="challenge"),),
    awaited=False,
)

#: Every act by its name, first those of the steps in their order.
ACTS: Mapping[ActName, Act] = MappingProxyType(
    {
        act.name: act
        for act in (*(act for step in STEPS for act in step.acts), *STALL_ACTS, CHALLENGE_ACT)
    }
)
#: What stands in place of the result of each act that a program decides, until it is confirmed.
PROVISIONAL: Mapping[ActName, Fact] = MappingProxyType(
    {act.name: act.unconfirmed for act in ACTS.values() if act.unconfirmed is not None}
)
#: The acts that a program decides. A freeze names the program of each.
PROGRAM_ACTS: tuple[ActName, ...] = tuple(PROVISIONAL)
#: Every failure state, in the order of the steps.
FAILURE_STATES: tuple[FailureState, ...] = tuple(
    failure for step in STEPS for failure in step.failures
)
