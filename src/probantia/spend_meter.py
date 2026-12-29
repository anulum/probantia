# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — what a finished child process used
"""Measure the processor time, the wall time and the peak memory of a child process on Linux.

The kernel hands over what a child used when its parent collects it, once and only then. So the
meter takes the place of ``Popen.wait``: take a moment, start the child, and let
:func:`finish_child` wait for it.

The numbers cover the child and those of its own children that it waited for itself. They leave
out a descendant that nobody waited for, the memory that several processes held at one time, the
energy, accelerators, and what was read and written.

The peak that Linux reports for a child begins with the memory that its parent had when it started
the child. The meter states the peak only when it is above the peak of the measuring process, and
says ``not_separable`` otherwise.

Examples
--------
>>> import subprocess, sys
>>> started = host_moment()
>>> process = subprocess.Popen([sys.executable, "-c", "sum(range(10**6))"])
>>> child = finish_child(process, started, "host-a")
>>> child.exit_code
0
>>> sorted({item.component for item in (*child.reading.measured, *child.reading.missing)})
['accelerator_time', 'energy', 'peak_memory', 'processor_time', 'wall_time']
"""

from __future__ import annotations

import os
import resource
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Protocol

from probantia._spend_rules import LABEL, matching
from probantia.spend_entry import Interval, Measurement, Missing, Reading
from probantia.spend_error import SpendError

__all__ = ["ChildProcess", "FinishedChild", "HostMoment", "finish_child", "host_moment"]

_SECOND = 1_000_000_000


class ChildProcess(Protocol):
    """A child process that was started and not yet collected, such as ``subprocess.Popen``."""

    @property
    def pid(self) -> int:
        """Return the number of the process."""
        ...

    returncode: int | None


@dataclass(frozen=True, slots=True)
class HostMoment:
    """One moment on two clocks of the host.

    Attributes
    ----------
    utc_ns : int
        The time of day in nanoseconds since 1970 in UTC. It can be set, so it dates an interval
        and never measures one.
    boot_ns : int
        The nanoseconds since the host started, which also run while it sleeps.
    """

    utc_ns: int
    boot_ns: int


@dataclass(frozen=True, slots=True)
class FinishedChild:
    """How a child ended and what it used.

    Attributes
    ----------
    exit_code : int
        The exit code, or the negative number of the signal that ended the child.
    reading : Reading
        ``processor_time`` and ``wall_time`` in seconds and ``peak_memory`` in bytes, and what was
        not measured.
    """

    exit_code: int
    reading: Reading


def host_moment() -> HostMoment:
    """Return the present moment, to be taken just before the child starts.

    Returns
    -------
    HostMoment
        The moment on both clocks.
    """
    return HostMoment(time.time_ns(), time.clock_gettime_ns(time.CLOCK_BOOTTIME))


def _utc(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def finish_child(process: ChildProcess, started: HostMoment, source: str) -> FinishedChild:
    """Wait until a child process ends, and return what it used.

    The call waits as long as the child runs. It sets ``returncode``, so that a ``Popen`` knows
    that its process has ended. Nothing else may wait for the child, or ask ``Popen.poll``.

    Parameters
    ----------
    process : ChildProcess
        The child of the calling process.
    started : HostMoment
        The moment before the child was started.
    source : str
        The public label of the host.

    Returns
    -------
    FinishedChild
        The exit code and the reading. Its interval begins with the second of the start and ends
        after the second of the end. ``energy`` and ``accelerator_time`` are always missing.

    Raises
    ------
    SpendError
        ``child_unavailable`` when the process is no child of the caller or was collected before,
        and ``invalid_value`` when the moment lies in the future or the label has another form.
        The label is checked before the call waits.
    """
    if process.returncode is not None:
        raise SpendError("child_unavailable", "the child was collected before")
    matching(source, "source", LABEL)
    if started.boot_ns > host_moment().boot_ns:
        raise SpendError("invalid_value", "started lies in the future")
    try:
        _, status, usage = os.wait4(process.pid, 0)
    except ChildProcessError:
        raise SpendError("child_unavailable", "the process is no child to wait for") from None
    wall_ns = host_moment().boot_ns - started.boot_ns
    process.returncode = os.waitstatus_to_exitcode(status)
    first, last = started.utc_ns // _SECOND, (started.utc_ns + wall_ns) // _SECOND
    interval = Interval(_utc(first), _utc(last + 1))

    def measured(component: str, quantity: str, unit: str, method: str) -> Measurement:
        return Measurement(component, source, Decimal(quantity), unit, method, interval)

    # The kernel counts whole microseconds; the sum of two binary fractions is rounded to them.
    processor = round((usage.ru_utime + usage.ru_stime) * 1_000_000)
    found = [
        measured("processor_time", f"{processor}E-6", "second", "kernel_usage_of_child"),
        measured("wall_time", f"{wall_ns}E-9", "second", "boot_clock_around_child"),
    ]
    lost = [Missing(name, source, "no_meter") for name in ("accelerator_time", "energy")]
    if usage.ru_maxrss > resource.getrusage(resource.RUSAGE_SELF).ru_maxrss:
        peak = str(usage.ru_maxrss * 1024)
        found.append(measured("peak_memory", peak, "byte", "kernel_usage_of_child"))
    else:
        lost.append(Missing("peak_memory", source, "not_separable"))
    return FinishedChild(process.returncode, Reading(tuple(found), tuple(lost)))
