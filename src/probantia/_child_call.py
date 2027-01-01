# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — a call into a process of its own
"""Hand one document to a part of an installed package in a process of its own and take its answer."""

from __future__ import annotations

import os
import select
import signal
import subprocess  # nosec B404  # The one place of the package that starts a process.
import sys
import time
from collections.abc import Mapping, Sequence
from typing import BinaryIO

from probantia.spend_entry import Reading
from probantia.spend_meter import FinishedChild, finish_child, host_moment

#: All that a tool of the system sees of the environment: no setting of the caller changes what it finds.
_TOOL_ENVIRONMENT = {
    "PATH": "/usr/bin:/bin",
    "LC_ALL": "C",
    "TZ": "UTC",
    "OPENSSL_CONF": "/dev/null",
}


def _await_end(process: int, seconds: int) -> None:
    """Return when a child has ended, and at the latest after the given time."""
    ended = os.pidfd_open(process)
    late = os.timerfd_create(time.CLOCK_BOOTTIME, flags=os.TFD_CLOEXEC)
    try:
        os.timerfd_settime(late, initial=seconds)
        waiting = select.poll()
        waiting.register(ended, select.POLLIN)
        waiting.register(late, select.POLLIN)
        waiting.poll()
    finally:
        os.close(ended)
        os.close(late)


def _run(
    command: Sequence[str],
    given: BinaryIO | int,
    printed: BinaryIO | int,
    *,
    seconds: int,
    host: str,
    passed: tuple[int, ...] = (),
    environment: Mapping[str, str] | None = None,
) -> FinishedChild:
    """Run a program in a session of its own and end it after the given time with all that it started."""
    started = host_moment()
    process = subprocess.Popen(  # nosec B603  # A program that the package names; no shell.
        command,
        stdin=given,
        stdout=printed,
        pass_fds=passed,
        start_new_session=True,
        env=environment,
    )
    try:
        _await_end(process.pid, seconds)
    finally:
        # The child is not collected yet, so the number still belongs to its group.
        os.killpg(process.pid, signal.SIGKILL)
        finished = finish_child(process, started, host)
    return finished


def call_tool(command: Sequence[str], *, seconds: int, limit: int) -> tuple[int, bytes]:
    """Run a tool of the system and return its exit code and at most the given bytes of what it prints.

    It reads nothing and gets an environment of its own. What it says on the standard error goes to
    that of this process. A tool that cannot be started raises ``OSError``.
    """
    with os.fdopen(os.memfd_create("printed"), "w+b") as printed:
        finished = _run(
            command,
            subprocess.DEVNULL,
            printed,
            seconds=seconds,
            host="tool",
            environment=_TOOL_ENVIRONMENT,
        )
        printed.seek(0)
        return finished.exit_code, printed.read(limit)


def call_child(
    module: str, document: bytes, *, seconds: int, held: tuple[int, ...], host: str, limit: int
) -> tuple[bytes, Reading]:
    """Run ``main`` of a module of this package and return its answer and what the process used.

    The child reads the document from its standard input and writes its answer to the descriptor
    of its only argument. It is ended after the given time with everything that it has started in
    its session. The descriptors that are ``held`` stay open in it as long as it lives. What it
    prints goes to the standard error of this process. At most one byte more than the limit of the
    answer is returned. A child that cannot be started raises ``OSError``.
    """
    with (
        os.fdopen(os.memfd_create("call"), "w+b") as given,
        os.fdopen(os.memfd_create("answer"), "w+b") as answer,
    ):
        given.write(document)
        given.seek(0)
        program = f"from probantia.{module} import main; main()"
        finished = _run(
            [sys.executable, "-P", "-c", program, str(answer.fileno())],
            given,
            2,
            seconds=seconds,
            host=host,
            passed=(answer.fileno(), *held),
        )
        answer.seek(0)
        return answer.read(limit + 1), finished.reading
