# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — what a finished child process used
"""Measure real child processes and compare the numbers with what they did."""

from __future__ import annotations

import os
import resource
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal, localcontext

import pytest

from probantia.spend_entry import Measurement
from probantia.spend_error import SpendError
from probantia.spend_meter import FinishedChild, HostMoment, finish_child, host_moment


def _run(program: str) -> FinishedChild:
    """Run a Python program as a child and return what it used."""
    started = host_moment()
    return finish_child(subprocess.Popen([sys.executable, "-c", program]), started, "host-a")


def _measured(child: FinishedChild) -> dict[str, Measurement]:
    return {item.component: item for item in child.reading.measured}


def _missing(child: FinishedChild) -> dict[str, str]:
    return {item.component: item.reason for item in child.reading.missing}


def test_a_child_that_works_uses_the_processor() -> None:
    """State at least the processor time that the child itself counted, and no more than passed."""
    child = _run("import time\nwhile time.process_time() < 0.5: pass")
    found = _measured(child)
    assert (child.exit_code, found["processor_time"].quantity >= Decimal("0.5")) == (0, True)
    assert found["wall_time"].quantity >= Decimal("0.5")
    assert {(item.unit, item.method) for item in found.values() if item.unit == "second"} == {
        ("second", "kernel_usage_of_child"),
        ("second", "boot_clock_around_child"),
    }
    assert _missing(child).items() >= {"energy": "no_meter", "accelerator_time": "no_meter"}.items()


def test_a_child_that_sleeps_uses_only_time() -> None:
    """Keep the two times apart, and cover both with one interval."""
    before = datetime.now(UTC)
    child = _run("import time; time.sleep(1.2)")
    after = datetime.now(UTC)
    found = _measured(child)
    assert found["wall_time"].quantity >= Decimal("1.2") > found["processor_time"].quantity
    assert found["processor_time"].interval == found["wall_time"].interval
    interval = found["wall_time"].interval
    second = timedelta(seconds=1)
    assert before - second < datetime.fromisoformat(interval.started_utc) <= after
    assert before < datetime.fromisoformat(interval.ended_utc) <= after + second


def test_the_interval_covers_the_first_and_the_last_second() -> None:
    """Begin with the second of the start, and end after the second in which the child ended."""
    before = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    child = finish_child(process, HostMoment(1_999_999_999, before), "host-a")
    wall = _measured(child)["wall_time"]
    assert wall.interval.started_utc == "1970-01-01T00:00:01Z"
    last = int(Decimal("1.999999999") + wall.quantity)
    ended = datetime.fromisoformat(wall.interval.ended_utc)
    assert ended == datetime.fromtimestamp(last + 1, UTC)


def test_the_peak_is_stated_when_the_child_exceeds_its_parent() -> None:
    """State the memory of a child that used more than the measuring process ever did."""
    own = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    size = own + 50_000_000
    child = _run(f"kept = b'x' * {size}")
    peak = _measured(child)["peak_memory"]
    assert (peak.unit, peak.method) == ("byte", "kernel_usage_of_child")
    assert size <= peak.quantity < size + 500_000_000
    assert "peak_memory" not in _missing(child)


def test_a_small_child_has_no_peak_of_its_own() -> None:
    """Say that the peak cannot be told apart when the kernel reports the one of the parent."""
    kept = b"x" * 100_000_000
    child = _run("pass")
    assert len(kept) == 100_000_000
    assert "peak_memory" not in _measured(child)
    assert _missing(child)["peak_memory"] == "not_separable"


@pytest.mark.parametrize(
    ("program", "code"),
    [
        ("raise SystemExit(7)", 7),
        ("import os, signal; os.kill(os.getpid(), signal.SIGKILL)", -signal.SIGKILL),
    ],
)
def test_a_child_that_fails_is_measured_as_well(program: str, code: int) -> None:
    """Return the exit code or the signal with the numbers, and tell the process object."""
    started = host_moment()
    process = subprocess.Popen([sys.executable, "-c", program])
    child = finish_child(process, started, "host-a")
    assert (child.exit_code, process.returncode, process.wait()) == (code, code, code)
    assert _measured(child)["processor_time"].quantity > 0


def test_a_child_is_collected_once() -> None:
    """Refuse a process that was collected before, by this meter or by anybody else."""
    started = host_moment()
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    finish_child(process, started, "host-a")
    with pytest.raises(SpendError) as caught:
        finish_child(process, started, "host-a")
    assert caught.value.args == ("child_unavailable", "the child was collected before")
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    os.waitpid(process.pid, 0)
    with pytest.raises(SpendError) as caught:
        finish_child(process, started, "host-a")
    assert caught.value.args == ("child_unavailable", "the process is no child to wait for")
    process.returncode = 0


def test_a_wrong_question_leaves_the_child_alone() -> None:
    """Refuse a label or a moment before the wait, so that the child can still be measured."""
    started = host_moment()
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    later = HostMoment(started.utc_ns, time.clock_gettime_ns(time.CLOCK_BOOTTIME) + 10**15)
    for moment, source, detail in (
        (started, "my own host", "source has an invalid form"),
        (later, "host-a", "started lies in the future"),
    ):
        with pytest.raises(SpendError) as caught:
            finish_child(process, moment, source)
        assert caught.value.args == ("invalid_value", detail)
    assert finish_child(process, started, "host-a").exit_code == 0


def test_the_numbers_are_exact_under_any_decimal_context() -> None:
    """Keep every digit of the clocks, also when the caller works with three digits."""
    with localcontext(prec=3):
        started = host_moment()
        process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1)"])
        found = _measured(finish_child(process, started, "host-a"))
    assert found["wall_time"].quantity >= 1
    assert len(format(found["wall_time"].quantity, "f")) > 5
