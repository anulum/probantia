# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — what one attempt used
"""State what one attempt used: what was measured, and what is missing and why.

Every value checks itself when it is made and cannot be changed afterwards. A quantity is an exact
decimal with its unit, the word of its method and the interval in which it was measured. What
nobody measured is stated as missing, with a reason. It is never written as zero.

Examples
--------
>>> hour = Interval("2026-12-27T09:00:00Z", "2026-12-27T10:00:00Z")
>>> time = Measurement("processor_time", "host-a", Decimal("12.50"), "second", "child_usage", hour)
>>> time.quantity
Decimal('12.5')
>>> entry = Entry("run-7", "failed", "0" * 64, (time,), (Missing("energy", "host-a", "no_meter"),))
>>> [missing.reason for missing in entry.missing]
['no_meter']
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from probantia._spend_rules import (
    DIGEST,
    IDENTIFIER,
    LABEL,
    MEASURED_DIGITS,
    UNIT,
    WORD,
    choice,
    exact_quantity,
    matching,
    once,
    utc_second,
)
from probantia.spend_error import SpendError

__all__ = [
    "MISSING_REASONS",
    "TERMINAL_STATES",
    "Entry",
    "Interval",
    "Measurement",
    "Missing",
    "OwnerRecord",
    "Reading",
]

type TerminalState = Literal["completed", "failed", "refused", "abandoned"]
type MissingReason = Literal[
    "contradictory_records",
    "held_by_another_owner",
    "no_meter",
    "no_record",
    "not_attributed",
    "not_collected",
    "not_recorded",
    "not_separable",
    "source_unavailable",
]

#: How an attempt ended.
TERMINAL_STATES: tuple[TerminalState, ...] = ("completed", "failed", "refused", "abandoned")
#: Why a component, or a part of it, was not measured.
MISSING_REASONS: tuple[MissingReason, ...] = (
    "contradictory_records",
    "held_by_another_owner",
    "no_meter",
    "no_record",
    "not_attributed",
    "not_collected",
    "not_recorded",
    "not_separable",
    "source_unavailable",
)


@dataclass(frozen=True, slots=True)
class Interval:
    """The time from one whole second up to, and without, another one.

    Attributes
    ----------
    started_utc : str
        The first second, such as ``2026-12-27T09:00:00Z``.
    ended_utc : str
        The first second after the interval, which must be later.

    Raises
    ------
    SpendError
        When a text is no such time, or the interval does not end after its start.
    """

    started_utc: str
    ended_utc: str

    def __post_init__(self) -> None:
        """Refuse a text that is no time, and an interval without a second."""
        started = utc_second(self.started_utc, "started_utc")
        if utc_second(self.ended_utc, "ended_utc") <= started:
            raise SpendError("invalid_value", "ended_utc is not after the start")


@dataclass(frozen=True, slots=True)
class Measurement:
    """One quantity that a source measured.

    Attributes
    ----------
    component : str
        What was used, such as ``output_tokens``.
    source : str
        A public label of the meter or record, such as ``host-a``.
    quantity : Decimal
        The exact amount, not negative. A zero says that zero was measured.
    unit : str
        The unit in lowercase, such as ``second``, or a currency such as ``EUR``.
    method : str
        The word of the method.
    interval : Interval
        The time over which the source was read.

    Raises
    ------
    SpendError
        When a text has another form, or the quantity is negative, not exact or too long.
    """

    component: str
    source: str
    quantity: Decimal
    unit: str
    method: str
    interval: Interval

    def __post_init__(self) -> None:
        """Check each text and keep the quantity in its one spelling."""
        matching(self.component, "component", WORD)
        matching(self.source, "source", LABEL)
        exact = exact_quantity(self.quantity, "quantity", MEASURED_DIGITS)
        object.__setattr__(self, "quantity", exact)
        matching(self.unit, "unit", UNIT)
        matching(self.method, "method", WORD)


@dataclass(frozen=True, slots=True)
class OwnerRecord:
    """A record in which another owner states a cost.

    Attributes
    ----------
    owner : str
        A public label of the owner.
    sha256 : str
        The SHA-256 of the record, in lowercase hexadecimal.

    Raises
    ------
    SpendError
        When a text has another form.
    """

    owner: str
    sha256: str

    def __post_init__(self) -> None:
        """Check the label and the digest."""
        matching(self.owner, "owner", LABEL)
        matching(self.sha256, "sha256", DIGEST)


@dataclass(frozen=True, slots=True)
class Missing:
    """A component, or a part of it, that a source did not measure.

    Attributes
    ----------
    component : str
        What was not measured.
    source : str
        A public label of the meter or record that should have measured it.
    reason : MissingReason
        One word of ``MISSING_REASONS``.
    owner_record : OwnerRecord | None
        The record that holds the cost, for the reason ``held_by_another_owner`` and no other. The
        cost itself is not repeated here.

    Raises
    ------
    SpendError
        When a text has another form, or the record does not agree with the reason.
    """

    component: str
    source: str
    reason: MissingReason
    owner_record: OwnerRecord | None = None

    def __post_init__(self) -> None:
        """Check each word, and that another owner's cost names the record."""
        matching(self.component, "component", WORD)
        matching(self.source, "source", LABEL)
        choice(self.reason, "reason", MISSING_REASONS)
        if (self.owner_record is not None) != (self.reason == "held_by_another_owner"):
            raise SpendError("field_state_mismatch", "owner_record does not agree with the reason")


def _measured_once(measured: tuple[Measurement, ...]) -> tuple[Measurement, ...]:
    return once(measured, "measured", lambda item: (item.component, item.source))


def _missing_once(missing: tuple[Missing, ...]) -> tuple[Missing, ...]:
    return once(missing, "missing", lambda item: (item.component, item.source, item.reason))


@dataclass(frozen=True, slots=True)
class Reading:
    """What one collector found in a source.

    Attributes
    ----------
    measured : tuple[Measurement, ...]
        The quantities, at most one for each component and source.
    missing : tuple[Missing, ...]
        What the source does not hold, and why.

    Raises
    ------
    SpendError
        When a quantity or a reason stands twice for one component and source.
    """

    measured: tuple[Measurement, ...]
    missing: tuple[Missing, ...]

    def __post_init__(self) -> None:
        """Order both sets, so that their first order makes no difference."""
        object.__setattr__(self, "measured", _measured_once(self.measured))
        object.__setattr__(self, "missing", _missing_once(self.missing))


@dataclass(frozen=True, slots=True)
class Entry:
    """What one attempt used, whether it was completed or not.

    Attributes
    ----------
    attempt_id : str
        The identity of the attempt.
    terminal_state : TerminalState
        How the attempt ended, one word of ``TERMINAL_STATES``.
    request_sha256 : str
        The SHA-256 of the request that the attempt belongs to.
    measured : tuple[Measurement, ...]
        The quantities, at most one for each component and source.
    missing : tuple[Missing, ...]
        What was not measured, and why.

    Raises
    ------
    SpendError
        When a text has another form, a statement stands twice, or the entry states nothing.
    """

    attempt_id: str
    terminal_state: TerminalState
    request_sha256: str
    measured: tuple[Measurement, ...]
    missing: tuple[Missing, ...]

    def __post_init__(self) -> None:
        """Check each word and order both sets."""
        matching(self.attempt_id, "attempt_id", IDENTIFIER)
        choice(self.terminal_state, "terminal_state", TERMINAL_STATES)
        matching(self.request_sha256, "request_sha256", DIGEST)
        object.__setattr__(self, "measured", _measured_once(self.measured))
        object.__setattr__(self, "missing", _missing_once(self.missing))
        if not self.measured and not self.missing:
            raise SpendError("empty_set", "measured and missing have no member")
