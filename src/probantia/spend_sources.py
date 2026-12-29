# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — counts of messages and tokens from the files of other programs
"""Count messages and sum token counts from files of newline-separated JSON.

The files hold more than counts: they hold what was said. The collectors read only the members that
the caller names, and return only numbers and words of closed lists. Neither a reading nor a
refusal holds a text from the file, and a refusal carries no trace of the line that caused it.

What a line does not say is not guessed. A line that cannot be told apart from those of another
attempt, or that has no time, is not counted, and the reading says that a part is missing. When no
line fits, the reading says that there is no record, because the file cannot show that nothing was
used.

Examples
--------
>>> import json, tempfile
>>> from probantia.spend_entry import Interval
>>> lines = [
...     {"at": "2026-12-27T09:00:07Z", "run": "run-1", "use": {"out": 40}, "said": "Good morning."},
...     {"at": "2026-12-27T09:01:00Z", "run": "run-2", "use": {"out": 7}, "said": "Good evening."},
... ]
>>> shape = SourceShape(time=("at",), time_form="iso_text", attempt=("run",))
>>> hour = Interval("2026-12-27T09:00:00Z", "2026-12-27T10:00:00Z")
>>> with tempfile.TemporaryDirectory() as folder:
...     path = Path(folder, "usage.jsonl")
...     with path.open("w") as stream:
...         for line in lines:
...             print(json.dumps(line), file=stream)
...     scope = Scope("run-1", hour, "agent-records")
...     reading = sum_usage_counts(path, shape, scope, {"output_tokens": ("use", "out")})
>>> [(item.component, int(item.quantity), item.method) for item in reading.measured]
[('output_tokens', 40, 'usage_records_of_attempt')]
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Literal

from probantia._source_lines import MemberPath, SourceLine, source_lines
from probantia._spend_rules import IDENTIFIER, LABEL, choice, filled, matching, utc_second
from probantia.spend_entry import Interval, Measurement, Missing, MissingReason, Reading
from probantia.spend_error import SpendError

__all__ = [
    "Scope",
    "SourceShape",
    "count_journal_messages",
    "sum_usage_counts",
]

type TimeForm = Literal["iso_text", "epoch_seconds", "epoch_milliseconds"]

#: The most bytes that a source may have, unless the caller sets another bound.
MAX_SOURCE_BYTES = 1024 * 1024 * 1024
_TIME_FORMS: tuple[TimeForm, ...] = ("iso_text", "epoch_seconds", "epoch_milliseconds")
#: How many steps of the clock of each form a second has.
_STEPS = {"iso_text": 1_000_000, "epoch_seconds": 1, "epoch_milliseconds": 1_000}


@dataclass(frozen=True, slots=True)
class SourceShape:
    """Where the lines of a source hold what a collector reads.

    A member is named by its path: ``("use", "out")`` is the member ``out`` of the object in the
    member ``use``. A member that is null counts as absent.

    Attributes
    ----------
    time : tuple[str, ...]
        The member that states when the line was written.
    time_form : TimeForm
        ``iso_text`` for a text such as ``2026-12-27T10:00:00.25+01:00``, whose offset is required,
        ``epoch_seconds`` or ``epoch_milliseconds`` for a number since 1970 in UTC.
    attempt : tuple[str, ...] | None
        The member that names the attempt, or ``None`` when the lines name none. Then the interval
        alone decides, and the method of the reading says so.
    identity : tuple[str, ...] | None
        The member that names the record, a text or an integer. Lines with one identity are one
        record. ``None`` makes each line a record.
    kind : tuple[str, ...] | None
        The member that says what a line is about, or ``None`` when every line is a record to read.
    kinds : tuple[str, ...]
        The words of that member whose lines are read. Other lines are passed over.

    Raises
    ------
    SpendError
        When a path is empty, the form is unknown, or ``kinds`` does not agree with ``kind``.
    """

    time: tuple[str, ...]
    time_form: TimeForm
    attempt: tuple[str, ...] | None = None
    identity: tuple[str, ...] | None = None
    kind: tuple[str, ...] | None = None
    kinds: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Refuse a path without a name, and a member without the words to compare it with."""
        for name in ("time", "attempt", "identity", "kind"):
            path: MemberPath | None = getattr(self, name)
            if path is not None:
                filled(path, name)
        choice(self.time_form, "time_form", _TIME_FORMS)
        if (self.kind is None) != (not self.kinds):
            raise SpendError("field_state_mismatch", "kinds does not agree with kind")


@dataclass(frozen=True, slots=True)
class Scope:
    """Whose records a collector looks for, and when they were written.

    Attributes
    ----------
    attempt_id : str
        The attempt, as the source names it.
    interval : Interval
        The interval that the attempt took.
    source : str
        The public label under which the entry names the source.

    Raises
    ------
    SpendError
        When a text has another form.
    """

    attempt_id: str
    interval: Interval
    source: str

    def __post_init__(self) -> None:
        """Check both texts."""
        matching(self.attempt_id, "attempt_id", IDENTIFIER)
        matching(self.source, "source", LABEL)


class _Attribution:
    """Tell the lines of one attempt from all others."""

    def __init__(self, shape: SourceShape, scope: Scope) -> None:
        self._shape = shape
        self._attempt_id = scope.attempt_id
        self._started, self._ended = (
            int(utc_second(text, "interval").timestamp()) * _STEPS[shape.time_form]
            for text in (scope.interval.started_utc, scope.interval.ended_utc)
        )

    def _answers(self, line: SourceLine) -> Iterator[bool | None]:
        """Ask a line for its kind, its attempt and its time; an absent member answers nothing."""
        shape = self._shape
        if shape.kind is not None:
            word = line.text(shape.kind)
            yield None if word is None else word in shape.kinds
        if shape.attempt is not None:
            name = line.text(shape.attempt)
            yield None if name is None else name == self._attempt_id
        iso = shape.time_form == "iso_text"
        at = line.microseconds(shape.time) if iso else line.number_at(shape.time)
        yield None if at is None else self._started <= at < self._ended

    def of(self, line: SourceLine) -> bool | None:
        """Say whether a line belongs to the attempt; one clear no is enough, also after a gap."""
        certain = True
        for answer in self._answers(line):
            if answer is False:
                return False
            certain = certain and answer is True
        return certain or None


class _Tally:
    """The counts of each record of an attempt, and what could not be counted."""

    def __init__(self) -> None:
        self._records: dict[str | int, tuple[int | None, ...]] = {}
        self._contradicted: set[str | int] = set()
        self._unattributed = False

    def add(self, identity: str | int | None, counts: tuple[int | None, ...]) -> None:
        """Keep a record once, and note when a repetition states other counts."""
        if identity is None:
            self._unattributed = True
        elif self._records.setdefault(identity, counts) != counts:
            self._contradicted.add(identity)

    def certain(self) -> list[tuple[int | None, ...]]:
        """Return the counts of every record that does not contradict itself."""
        return [counts for name, counts in self._records.items() if name not in self._contradicted]

    def gaps(self) -> list[MissingReason]:
        """Say why records are missing from the certain ones."""
        gaps: list[MissingReason] = ["not_attributed"] if self._unattributed else []
        return [*gaps, "contradictory_records"] if self._contradicted else gaps


def _tally(
    path: Path,
    shape: SourceShape,
    scope: Scope,
    counters: tuple[MemberPath, ...],
    max_bytes: int,
) -> _Tally:
    """Read the counters of every line of the attempt."""
    tally, attribution = _Tally(), _Attribution(shape, scope)
    for line in source_lines(path, max_bytes):
        belongs = attribution.of(line)
        if belongs is None:
            tally.add(None, ())
        elif belongs:
            identity = line.number if shape.identity is None else line.key(shape.identity)
            tally.add(identity, tuple(line.count(counter) for counter in counters))
    return tally


def _said_anew[T](work: Callable[[], T]) -> T:
    """Repeat a refusal without the frames that still hold a line of the source."""
    try:
        return work()
    except SpendError as error:
        code, detail = error.code, error.detail
    raise SpendError(code, detail)


def _method(shape: SourceShape, what: str) -> str:
    """Name the method with what attributed the lines."""
    return f"{what}_of_{'interval' if shape.attempt is None else 'attempt'}"


def _missing(component: str, scope: Scope, reasons: list[MissingReason]) -> tuple[Missing, ...]:
    return tuple(Missing(component, scope.source, reason) for reason in reasons)


def count_journal_messages(
    path: Path,
    shape: SourceShape,
    scope: Scope,
    *,
    component: str = "messages",
    max_bytes: int = MAX_SOURCE_BYTES,
) -> Reading:
    """Count the messages of one attempt in a journal.

    :class:`~probantia.spend_error.SpendError` refuses a file that cannot be read or is too large,
    and one in which a line or a named member has another form.

    Parameters
    ----------
    path : Path
        A regular file with one JSON object in each line.
    shape : SourceShape
        Where a line holds its time, its attempt, its identity and its kind.
    scope : Scope
        The attempt, the interval and the label of the source.
    component : str
        The name of the component. Its unit is ``message``.
    max_bytes : int
        The most bytes that the file may have.

    Returns
    -------
    Reading
        The count with the method ``journal_lines_of_attempt`` or ``journal_lines_of_interval``.
        ``not_attributed`` says that a line may belong to the attempt and does not say enough, and
        ``no_record`` that no line belongs to it.
    """
    tally = _said_anew(lambda: _tally(path, shape, scope, (), max_bytes))
    found, reasons = len(tally.certain()), tally.gaps()
    if not found:
        return Reading((), _missing(component, scope, reasons or ["no_record"]))
    method = _method(shape, "journal_lines")
    count = Measurement(component, scope.source, Decimal(found), "message", method, scope.interval)
    return Reading((count,), _missing(component, scope, reasons))


def sum_usage_counts(
    path: Path,
    shape: SourceShape,
    scope: Scope,
    counters: Mapping[str, tuple[str, ...]],
    *,
    unit: str = "token",
    max_bytes: int = MAX_SOURCE_BYTES,
) -> Reading:
    """Add up the counts that the usage records of one attempt state.

    :class:`~probantia.spend_error.SpendError` refuses an empty set of counters, a file that cannot
    be read or is too large, and one in which a line or a named member has another form.

    Parameters
    ----------
    path : Path
        A regular file with one JSON object in each line.
    shape : SourceShape
        Where a line holds its time, its attempt, its identity and its kind.
    scope : Scope
        The attempt, the interval and the label of the source.
    counters : Mapping[str, tuple[str, ...]]
        For each component, the member that holds its count, an integer that is not negative.
    unit : str
        The unit of every count.
    max_bytes : int
        The most bytes that the file may have.

    Returns
    -------
    Reading
        One sum for each component with the method ``usage_records_of_attempt`` or
        ``usage_records_of_interval``. ``not_recorded`` says that a record lacks the count,
        ``contradictory_records`` that lines with one identity state different counts, of which
        none is added, and ``not_attributed`` and ``no_record`` are as for messages.
    """
    paths = tuple(filled(path, component) for component, path in counters.items())
    filled(paths, "counters")
    tally = _said_anew(lambda: _tally(path, shape, scope, paths, max_bytes))
    method = _method(shape, "usage_records")
    measured: list[Measurement] = []
    missing: list[Missing] = []
    for at, component in enumerate(counters):
        stated = [counts[at] for counts in tally.certain()]
        known = [value for value in stated if value is not None]
        reasons = tally.gaps()
        if len(known) < len(stated):
            reasons.append("not_recorded")
        if known:
            total = Decimal(sum(known))
            measured.append(
                Measurement(component, scope.source, total, unit, method, scope.interval)
            )
        elif not reasons:
            reasons.append("no_record")
        missing.extend(_missing(component, scope, reasons))
    return Reading(tuple(measured), tuple(missing))
