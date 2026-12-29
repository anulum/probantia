# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — counts from the files of other programs
"""Check the counts of messages and tokens, and that no text of a source ever leaves it."""

from __future__ import annotations

import json
import subprocess
import sys
import traceback
from decimal import localcontext
from pathlib import Path
from typing import Any

import pytest

from probantia.spend_entry import Interval, Reading
from probantia.spend_error import SpendError
from probantia.spend_sources import (
    Scope,
    SourceShape,
    count_journal_messages,
    sum_usage_counts,
)
from real_runs import child_environment

PLANTED = "Nobody may ever read this sentence"
AT = "2026-12-27T09:30:00Z"
COUNTERS = {"input_tokens": ("use", "in"), "output_tokens": ("use", "out")}


def _hour() -> Interval:
    return Interval("2026-12-27T09:00:00Z", "2026-12-27T10:00:00Z")


def _scope() -> Scope:
    return Scope("run-1", _hour(), "agent-records")


def _message_shape() -> SourceShape:
    """Return the shape of the messages, of which two kinds count."""
    kinds = ("chat", "reply")
    return SourceShape(
        ("at",), "iso_text", attempt=("run",), identity=("id",), kind=("kind",), kinds=kinds
    )


def _usage_shape() -> SourceShape:
    return SourceShape(("at",), "iso_text", attempt=("run",), identity=("id",))


def _file(folder: Path, *lines: Any) -> Path:
    """Store lines as a journal and return its path."""
    path = folder / "source.jsonl"
    path.write_text("".join(f"{json.dumps(line)}\n" for line in lines), encoding="utf-8")
    return path


def _message(identity: Any, **changes: Any) -> dict[str, Any]:
    sound = {"id": identity, "at": AT, "run": "run-1", "kind": "chat", "text": PLANTED}
    return {**sound, **changes}


def _usage(identity: Any, given: Any, out: Any, **changes: Any) -> dict[str, Any]:
    use = {"in": given, "out": out, "said": [PLANTED, 0.5]}
    return {"id": identity, "at": AT, "run": "run-1", "use": use, **changes}


def _rows(reading: Reading) -> tuple[dict[str, tuple[int, str, str]], list[tuple[str, str]]]:
    """Return what was measured and what is missing as plain rows."""
    measured = {
        item.component: (int(item.quantity), item.unit, item.method) for item in reading.measured
    }
    return measured, [(item.component, item.reason) for item in reading.missing]


def test_the_messages_of_one_attempt_are_counted_once(tmp_path: Path) -> None:
    """Pass over other kinds, other attempts and other hours, and count a repetition once."""
    path = _file(
        tmp_path,
        _message("a"),
        _message("b", kind="reply"),
        _message("b", kind="reply"),
        _message(3),
        _message("d", kind="presence"),
        _message("e", run="run-2"),
        _message("f", at="2026-12-27T08:59:59.999999Z"),
        _message("g", at="2026-12-27T10:00:00Z"),
        {"kind": "presence", "at": 17},
    )
    reading = count_journal_messages(path, _message_shape(), _scope())
    assert _rows(reading) == ({"messages": (3, "message", "journal_lines_of_attempt")}, [])
    assert {(item.source, item.interval) for item in reading.measured} == {
        ("agent-records", _hour())
    }


def test_an_interval_alone_can_attribute_and_the_method_says_so(tmp_path: Path) -> None:
    """Count every line of the hour as its own record when the shape names nothing else."""
    path = _file(tmp_path, _message("a"), _message("a", run="run-2"), _message("b", kind="other"))
    shape = SourceShape(("at",), "iso_text")
    reading = count_journal_messages(path, shape, _scope(), component="lines")
    assert _rows(reading) == ({"lines": (3, "message", "journal_lines_of_interval")}, [])
    path = _file(tmp_path, _usage("a", 1, 2), _usage("a", 1, 2))
    reading = sum_usage_counts(path, shape, _scope(), COUNTERS, unit="word")
    assert _rows(reading)[0]["input_tokens"] == (2, "word", "usage_records_of_interval")


@pytest.mark.parametrize("member", ["id", "at", "run", "kind"])
def test_a_line_that_says_too_little_is_missing(tmp_path: Path, member: str) -> None:
    """Leave a line out that may belong to the attempt, and say that a part is missing."""
    absent = {name: value for name, value in _message("b").items() if name != member}
    for doubtful in (absent, _message("b", **{member: None})):
        reading = count_journal_messages(
            _file(tmp_path, _message("a"), doubtful), _message_shape(), _scope()
        )
        assert _rows(reading) == (
            {"messages": (1, "message", "journal_lines_of_attempt")},
            [("messages", "not_attributed")],
        )
        reading = count_journal_messages(_file(tmp_path, doubtful), _message_shape(), _scope())
        assert _rows(reading) == ({}, [("messages", "not_attributed")])


def test_a_line_that_is_certainly_foreign_may_lack_the_rest(tmp_path: Path) -> None:
    """Pass over a line of another attempt or another hour, whatever else it does not say."""
    path = _file(
        tmp_path,
        _message("a"),
        {"run": "run-2"},
        {"kind": "chat", "run": "run-2"},
        {"at": "2026-12-27T11:00:00Z"},
    )
    assert _rows(count_journal_messages(path, _message_shape(), _scope()))[1] == []


def test_no_record_is_not_zero(tmp_path: Path) -> None:
    """Say that there is no record when no line fits, and count a zero that a record states."""
    empty = _file(tmp_path)
    assert _rows(count_journal_messages(empty, _message_shape(), _scope())) == (
        {},
        [("messages", "no_record")],
    )
    assert _rows(sum_usage_counts(empty, _usage_shape(), _scope(), COUNTERS)) == (
        {},
        [("input_tokens", "no_record"), ("output_tokens", "no_record")],
    )
    measured, missing = _rows(
        sum_usage_counts(_file(tmp_path, _usage("a", 0, 5)), _usage_shape(), _scope(), COUNTERS)
    )
    assert (measured["input_tokens"][0], missing) == (0, [])


def test_token_counts_are_added_without_guessing(tmp_path: Path) -> None:
    """Add what the records state, and give a reason for each part that they do not state."""
    path = _file(
        tmp_path,
        _usage("a", 100, 40),
        _usage("a", 100, 40),
        _usage("b", 7, None),
        _usage("c", 1, 1),
        _usage("c", 1, 2),
        _usage("d", 5, 5, run="run-2"),
    )
    assert _rows(sum_usage_counts(path, _usage_shape(), _scope(), COUNTERS)) == (
        {
            "input_tokens": (107, "token", "usage_records_of_attempt"),
            "output_tokens": (40, "token", "usage_records_of_attempt"),
        },
        [
            ("input_tokens", "contradictory_records"),
            ("output_tokens", "contradictory_records"),
            ("output_tokens", "not_recorded"),
        ],
    )
    path = _file(
        tmp_path, _usage("b", None, None), _usage(None, 1, 1), {**_usage("c", 1, 1), "use": None}
    )
    assert _rows(sum_usage_counts(path, _usage_shape(), _scope(), COUNTERS)) == (
        {},
        [
            ("input_tokens", "not_attributed"),
            ("input_tokens", "not_recorded"),
            ("output_tokens", "not_attributed"),
            ("output_tokens", "not_recorded"),
        ],
    )


def test_long_counts_are_exact(tmp_path: Path) -> None:
    """Add integers of many digits exactly, also under a short decimal context of the caller."""
    path = _file(tmp_path, _usage("a", 10**29, 1), _usage("b", 1, 1))
    with localcontext(prec=3):
        measured, _ = _rows(sum_usage_counts(path, _usage_shape(), _scope(), COUNTERS))
    assert measured["input_tokens"][0] == 10**29 + 1


@pytest.mark.parametrize(
    ("form", "inside", "outside"),
    [
        (
            "iso_text",
            [
                "2026-12-27T09:00:00Z",
                "2026-12-27T10:59:59.999999999+01:00",
                "2026-12-27 04:00-05:00",
            ],
            [
                "2026-12-27T08:59:59.999999Z",
                "2026-12-27T10:00:00+00:00",
                "2026-12-27T09:30:00+02:00",
            ],
        ),
        ("epoch_seconds", [1798362000, 1798365599.9999999], [1798361999.9999999, 1798365600]),
        ("epoch_milliseconds", [1798362000000, 1798365599999.5], [1798361999999, 1798365600000]),
    ],
)
def test_the_interval_is_half_open_on_every_clock(
    tmp_path: Path, form: Any, inside: list[Any], outside: list[Any]
) -> None:
    """Count the first second of the interval and not the first one after it."""
    shape = SourceShape(("when", "written"), form)
    path = _file(tmp_path, *({"when": {"written": at}} for at in (*inside, *outside)))
    measured, missing = _rows(count_journal_messages(path, shape, _scope()))
    assert (measured["messages"][0], missing) == (len(inside), [])


FORMS: dict[str, tuple[dict[str, Any], str]] = {
    "a time without an offset": (
        {"at": "2026-12-27T09:30:00"},
        "at is no time with an offset from UTC",
    ),
    "a sentence as a time": ({"at": PLANTED}, "at is no time with an offset from UTC"),
    "a number as a time": ({"at": 5}, "at is no text"),
    "an attempt in a list": ({"run": [PLANTED]}, "run is no text"),
    "an identity in a list": ({"id": [PLANTED]}, "id is neither a text nor an integer"),
    "a truth value as an identity": ({"id": True}, "id is neither a text nor an integer"),
    "a sentence for the use": ({"use": PLANTED}, "use.in is not in an object"),
    "a sentence as a count": ({"use": {"in": PLANTED, "out": 1}}, "use.in is no count"),
    "a count below zero": ({"use": {"in": 1, "out": -1}}, "use.out is no count"),
    "half a token": ({"use": {"in": 1, "out": 0.5}}, "use.out is no count"),
    "a truth value as a count": ({"use": {"in": True, "out": 1}}, "use.in is no count"),
}


def _everything(error: BaseException) -> str:
    """Return all that a program could print about an error, the values of each frame included."""
    shown = traceback.TracebackException.from_exception(error, capture_locals=True)
    # The frames of the test itself hold the planted sentence; those of the package follow.
    shown.stack[:] = [frame for frame in shown.stack if "/tests/" not in frame.filename]
    chained = (error.__context__, error.__cause__)
    return " ".join([*shown.format(), str(error), repr(error), repr(error.args), repr(chained)])


def _refused(path: Path, shape: SourceShape | None = None) -> SpendError:
    """Return the refusal of a source after a search for the planted sentence in all of it."""
    with pytest.raises(SpendError) as caught:
        sum_usage_counts(path, shape or _usage_shape(), _scope(), COUNTERS)
    assert (caught.value.__context__, caught.value.__cause__) == (None, None)
    assert "Nobody" not in _everything(caught.value)
    return caught.value


@pytest.mark.parametrize("name", FORMS)
def test_a_member_of_another_form_is_refused(tmp_path: Path, name: str) -> None:
    """Name the line and the member, and never what it holds."""
    changes, rule = FORMS[name]
    refusal = _refused(_file(tmp_path, _usage("a", 1, 1), {**_usage("b", 1, 1), **changes}))
    assert refusal.args == ("member_of_another_form", f"line 2: {rule}")


@pytest.mark.parametrize("value", [PLANTED, True, [1]])
def test_a_time_of_another_form_is_refused(tmp_path: Path, value: Any) -> None:
    """Refuse a time that is no number where the shape promises one."""
    shape = SourceShape(("at",), "epoch_seconds")
    refusal = _refused(_file(tmp_path, {"at": value, "said": PLANTED}), shape)
    assert refusal.detail == "line 1: at is no number"


SENTENCE = json.dumps(PLANTED).encode()
LINES: dict[str, tuple[bytes, str, str]] = {
    "no JSON": (b'{"said": ' + SENTENCE, "not_json", "line 1 is not strict JSON"),
    "an empty line": (b"\n{}", "not_json", "line 1 is not strict JSON"),
    "a byte order mark": (b"\xef\xbb\xbf{}", "not_json", "line 1 is not strict JSON"),
    "no UTF-8": (
        b'{"said": "\xff", "more": ' + SENTENCE + b"}",
        "not_json",
        "line 1 is not strict JSON",
    ),
    "a member twice": (
        b'{"said": ' + SENTENCE + b', "use": {"in": 1, "in": 2}}',
        "not_json",
        "line 1 is not strict JSON",
    ),
    "not a number": (
        b'{"said": ' + SENTENCE + b', "a": NaN}',
        "not_json",
        "line 1 is not strict JSON",
    ),
    "an endless number": (
        b'{"said": ' + SENTENCE + b', "a": 1e99999999999999999999}',
        "not_json",
        "line 1 is not strict JSON",
    ),
    "a list": (b"[" + SENTENCE + b"]", "line_not_an_object", "line 1 is not a JSON object"),
}


@pytest.mark.parametrize("name", LINES)
def test_a_line_that_is_no_object_is_refused(tmp_path: Path, name: str) -> None:
    """Refuse the whole source for one line that is no strict JSON object."""
    data, code, detail = LINES[name]
    path = tmp_path / "source.jsonl"
    path.write_bytes(data)
    assert _refused(path).args == (code, detail)


def test_a_deep_line_is_refused(tmp_path: Path) -> None:
    """Refuse a line that is nested more deeply than the parser can follow."""
    path = tmp_path / "source.jsonl"
    path.write_bytes(b'{"said": ' + b"[" * 1_000_000 + SENTENCE + b"]" * 1_000_000 + b"}")
    assert _refused(path).code == "not_json"


def test_a_source_is_bounded(tmp_path: Path) -> None:
    """Refuse a longer source than the caller allows, and a line that has no end."""
    path = _file(tmp_path, _message("a"), _message("b"))
    size = path.stat().st_size
    assert _rows(count_journal_messages(path, _message_shape(), _scope(), max_bytes=size))[1] == []
    with pytest.raises(SpendError) as caught:
        count_journal_messages(path, _message_shape(), _scope(), max_bytes=size - 1)
    assert caught.value.args == ("source_too_large", f"the source exceeds {size - 1} bytes")
    limit = 16 * 1024 * 1024
    path.write_bytes(b"{" + b" " * (limit - 2) + b"}")
    assert _rows(count_journal_messages(path, _message_shape(), _scope()))[1] == [
        ("messages", "not_attributed")
    ]
    path.write_bytes(b"{" + b" " * (limit - 1) + b"}")
    assert _refused(path).args == ("line_too_long", f"line 1 exceeds {limit} bytes")


def test_a_source_that_cannot_be_read_is_unavailable(tmp_path: Path) -> None:
    """Tell a file that is not there and one that fails from one that is no file."""
    assert _refused(tmp_path / "absent").detail == "the file cannot be opened"
    assert _refused(Path("/proc/self/mem")).args == ("file_unavailable", "the file cannot be read")
    assert _refused(tmp_path).code == "not_regular_file"


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"time": ()}, "time has no member"),
        ({"attempt": ()}, "attempt has no member"),
        ({"identity": ()}, "identity has no member"),
        ({"kind": (), "kinds": ("chat",)}, "kind has no member"),
        ({"kind": ("kind",)}, "kinds does not agree with kind"),
        ({"kinds": ("chat",)}, "kinds does not agree with kind"),
        (
            {"time_form": "clock"},
            "time_form is none of: iso_text, epoch_seconds, epoch_milliseconds",
        ),
    ],
)
def test_a_shape_that_says_nothing_is_refused(changes: dict[str, Any], detail: str) -> None:
    """Refuse an empty path, an unknown form, and a member without its words."""
    with pytest.raises(SpendError) as caught:
        SourceShape(**{"time": ("at",), "time_form": "iso_text", **changes})
    assert caught.value.detail == detail


def test_a_collector_needs_a_scope_and_a_counter(tmp_path: Path) -> None:
    """Refuse a sentence as an attempt or a source, and a sum of nothing."""
    for attempt_id, source in ((PLANTED, "journal"), ("run-1", PLANTED)):
        with pytest.raises(SpendError, match="has an invalid form"):
            Scope(attempt_id, _hour(), source)
    path = _file(tmp_path, _usage("a", 1, 1))
    for counters, detail in (({}, "counters"), ({"input_tokens": ()}, "input_tokens")):
        with pytest.raises(SpendError) as caught:
            sum_usage_counts(path, _usage_shape(), _scope(), counters)
        assert caught.value.args == ("empty_set", f"{detail} has no member")


CHILD = """
import logging, sys
from pathlib import Path
from probantia.spend_entry import Interval
from probantia.spend_sources import Scope, SourceShape, count_journal_messages, sum_usage_counts
logging.basicConfig(level=0)
hour = Interval("2026-12-27T09:00:00Z", "2026-12-27T10:00:00Z")
shape = SourceShape(("at",), "iso_text", attempt=("run",), identity=("id",))
scope = Scope("run-1", hour, "agent-records")
print(count_journal_messages(Path(sys.argv[1]), shape, scope))
print(sum_usage_counts(Path(sys.argv[1]), shape, scope, {"output_tokens": ("use", "out")}))
"""


@pytest.mark.parametrize("last", [[], [{"at": PLANTED, "run": "run-1"}]])
def test_a_program_prints_nothing_of_a_source(tmp_path: Path, last: list[Any]) -> None:
    """Search all that a real program writes, its log and its traceback included."""
    path = _file(tmp_path, _usage("a", 1, 2, text=PLANTED), *last)
    run = subprocess.run(
        [sys.executable, "-X", "dev", "-c", CHILD, str(path)],
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
        env=child_environment(),
    )
    assert run.returncode == (1 if last else 0)
    assert ("member_of_another_form: line 2" in run.stderr) == bool(last)
    assert ("messages" in run.stdout) == (not last)
    assert "Nobody" not in run.stdout + run.stderr
