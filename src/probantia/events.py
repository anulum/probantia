# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the events of a discovery cycle
"""Say what one event of a discovery cycle states, as typed values that nothing can change.

An event says which act of which cycle was taken, with which outcome, by whom and with which
authority, on which frame, and which records it cites. A digest is an opaque value here: nothing
looks up the record behind it, and nothing checks that the record says what the event claims.

``sequence`` and ``recorded_utc`` come from the caller who keeps the history. The order of the
events is the caller's order. A time that an author wrote into a record is never used for it.

:func:`probantia.event_json.read_events` builds these classes from received bytes.

Examples
--------
>>> error = EventError("missing_field", "events[0] lacks actor")
>>> error.code
'missing_field'
>>> str(error)
'missing_field: events[0] lacks actor'
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from probantia._strict_json import StrictJsonCode
from probantia.steps import ActName, Authority, Evidence, OutcomeName, Place, Role, Stop

__all__ = [
    "CHALLENGE_OUTCOMES",
    "CLAIM_REFERENCES",
    "EVENT_SCHEMA_ID",
    "STRENGTHS",
    "Actor",
    "AdmissionTerms",
    "BlockerTerms",
    "Ceiling",
    "Challenge",
    "ChallengeTerms",
    "Citation",
    "DeclaredWindow",
    "Event",
    "EventError",
    "ExecutionTerms",
    "FreezeTerms",
    "OwnerWord",
    "Party",
    "Program",
    "ReportTerms",
    "RightsAuthority",
]

type ClaimReference = Literal["simulator", "physical"]
type ChallengeOutcome = Literal["held", "failed", "undecided"]
type Strength = Literal[
    "feasibility",
    "internal_development",
    "development_comparison",
    "prospective_single_vendor",
    "prospective_confirmed",
]
type EventErrorCode = (
    StrictJsonCode
    | Literal[
        "duplicate_member",
        "empty_set",
        "invalid_value",
        "missing_field",
        "not_regular_file",
        "program_not_named",
        "terms_do_not_apply",
        "time_before_last_event",
        "unexpected_field",
        "window_not_declared",
        "wrong_schema",
        "wrong_type",
    ]
)

#: The name of the form in which an event travels.
EVENT_SCHEMA_ID = "probantia.stage_transition.v1"
#: What a claim may be about.
CLAIM_REFERENCES: tuple[ClaimReference, ...] = ("simulator", "physical")
#: What a planted challenge can have shown about a program.
CHALLENGE_OUTCOMES: tuple[ChallengeOutcome, ...] = ("held", "failed", "undecided")
#: The strengths of a claim, from the weakest to the strongest.
STRENGTHS: tuple[Strength, ...] = (
    "feasibility",
    "internal_development",
    "development_comparison",
    "prospective_single_vendor",
    "prospective_confirmed",
)


class EventError(ValueError):
    """Refusal of a document that holds no events in the strict form, with a stable code.

    Parameters
    ----------
    code : EventErrorCode
        Stable refusal code.
    detail : str
        Bounded context that names the place, never the refused content.
    """

    def __init__(self, code: EventErrorCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: EventErrorCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail in one line."""
        return f"{self.code}: {self.detail}"


@dataclass(frozen=True, slots=True)
class Party:
    """One person or program by an opaque name, and who provides it.

    ``vendor`` is ``None`` when it is not known. An unknown vendor never counts as another one.
    """

    name: str
    vendor: str | None


@dataclass(frozen=True, slots=True)
class Actor:
    """The party that acted, the role in which it acted and the authority that it claims."""

    party: Party
    role: Role
    authority: Authority


@dataclass(frozen=True, slots=True)
class Citation:
    """One cited record: its kind and its SHA-256."""

    kind: Evidence
    sha256: str


@dataclass(frozen=True, slots=True)
class OwnerWord:
    """The owner's own word: for one act, on one digest, kept in one record.

    A refusal by the owner is a word as well.
    """

    act: ActName
    subject_sha256: str
    record_sha256: str


@dataclass(frozen=True, slots=True)
class DeclaredWindow:
    """The hours that the freeze declares for one step."""

    step: int
    hours: int


@dataclass(frozen=True, slots=True)
class Challenge:
    """What the score of a planted challenge says about a program.

    ``subject_sha256`` is the digest of the distribution that was tested, and ``separate_runner``
    says that neither the planter nor the realiser of the defects ran the program.
    """

    score_sha256: str
    subject_sha256: str
    outcome: ChallengeOutcome
    separate_runner: bool


@dataclass(frozen=True, slots=True)
class Program:
    """The program that decides one act, by the digest of its distribution, and its challenge."""

    act: ActName
    distribution_sha256: str
    challenge: Challenge | None

    @property
    def vouched_for(self) -> bool:
        """Whether a challenge of exactly this program held that somebody else ran."""
        shown = self.challenge
        return (
            shown is not None
            and shown.outcome == "held"
            and shown.separate_runner
            and shown.subject_sha256 == self.distribution_sha256
        )


@dataclass(frozen=True, slots=True)
class FreezeTerms:
    """What a freeze fixes: the software, the five roles, the declared windows and the programs.

    The window of the execution has no default, so ``windows`` always holds one for step 8.
    ``programs`` names one for each act that a program decides, in the order of the steps.
    """

    software_sha256s: tuple[str, ...]
    author: Party
    domain_owner: Party
    executor: Party
    custodian: Party
    evaluator: Party
    windows: tuple[DeclaredWindow, ...]
    programs: tuple[Program, ...]


@dataclass(frozen=True, slots=True)
class ChallengeTerms:
    """Which program missed planted defects, by the digest of its distribution."""

    subject_sha256: str


@dataclass(frozen=True, slots=True)
class ExecutionTerms:
    """Where a requested execution is to take place."""

    place: Place


@dataclass(frozen=True, slots=True)
class Ceiling:
    """The strongest claim that an admission allows, and what it refers to."""

    reference: ClaimReference
    strength: Strength


@dataclass(frozen=True, slots=True)
class RightsAuthority:
    """The one party that may withdraw an admitted record and restore it."""

    role: Role
    party: Party


@dataclass(frozen=True, slots=True)
class AdmissionTerms:
    """What an admission states: the computed ceiling and the rights authority."""

    ceiling: Ceiling
    rights_authority: RightsAuthority


@dataclass(frozen=True, slots=True)
class ReportTerms:
    """The ceiling that a report carries."""

    ceiling: Ceiling


@dataclass(frozen=True, slots=True)
class BlockerTerms:
    """Which act is overdue, and whom the message reached."""

    awaited: ActName
    to: Stop


type EventTerms = (
    FreezeTerms | ExecutionTerms | AdmissionTerms | ReportTerms | BlockerTerms | ChallengeTerms
)


@dataclass(frozen=True, slots=True)
class Event:
    """One event of a cycle.

    Attributes
    ----------
    cycle : str
        The opaque name of the cycle.
    sequence : int
        The place of the event in the history, from 1 on, as the caller gives it.
    recorded_utc : str
        When the caller recorded it, in whole seconds of UTC.
    act : ActName
        What was done.
    outcome : OutcomeName
        How it ended.
    actor : Actor
        Who did it, in which role and with which authority.
    frame_sha256 : str | None
        The digest of the frame that the event is about; ``None`` when there is none yet.
    records : tuple[Citation, ...]
        The records that it cites, in ascending order of kind and digest.
    repairs : tuple[int, ...]
        The places of the earlier refusals and failures that it repairs, in ascending order.
    word : OwnerWord | None
        The owner's word, for an act that needs one.
    terms : EventTerms | None
        What the outcome states besides, if anything.
    """

    cycle: str
    sequence: int
    recorded_utc: str
    act: ActName
    outcome: OutcomeName
    actor: Actor
    frame_sha256: str | None
    records: tuple[Citation, ...]
    repairs: tuple[int, ...]
    word: OwnerWord | None
    terms: EventTerms | None
