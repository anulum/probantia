# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — a small harness for the tests of the launcher
"""A harness that starts a program and holds it to its bounds, and others that break on the way.

The tests put this file into a folder under the name of an installed package's module. It takes no
network away from the program, and it uses nothing but the standard library.
"""

from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any


class Refusal(Exception):
    """Nothing was started."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(code, detail)
        self.code = code
        self.detail = detail


class Half(Exception):
    """An error with the code of a refusal and no detail."""

    code = "frame_not_pinned"


@dataclass(frozen=True)
class Report:
    """How a program ended."""

    ending: Any
    code: Any
    stdout: Any
    stderr: Any


def start(
    frame: Path,
    frame_sha256: str,
    command: tuple[str, ...],
    *,
    folder: Path,
    seconds: int,
    output_bytes: int,
    environment: dict[str, str],
    release: Path | None,
) -> Report:
    """Start the program when the frame and the release are there, and wait for its end."""
    if hashlib.sha256(frame.read_bytes()).hexdigest() != frame_sha256:
        raise Refusal("frame_not_pinned", "the frame has another digest")
    if release is not None and not release.is_file():
        raise Refusal("release_missing", "the secret is not released")
    with subprocess.Popen(
        command, cwd=folder, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    ) as program:
        try:
            stdout, stderr = program.communicate(timeout=seconds)
        except subprocess.TimeoutExpired:
            program.kill()
            stdout, stderr = program.communicate()
            return Report("time_limit", None, stdout, stderr)
    if len(stdout) + len(stderr) > output_bytes:
        return Report("output_limit", None, stdout[:output_bytes], b"")
    if program.returncode < 0:
        return Report("signalled", -program.returncode, stdout, stderr)
    return Report("exited", program.returncode, stdout, stderr)


def talk(*arguments: Any, **more: Any) -> Report:
    """Print something of its own before the start."""
    print("the harness says hello")
    return start(*arguments, **more)


def fail(*arguments: Any, **more: Any) -> Report:
    """Break after the program has run."""
    start(*arguments, **more)
    raise RuntimeError("the report was lost")


def half(*arguments: Any, **more: Any) -> Report:
    """Break after the program has run, with an error that is only half a refusal."""
    start(*arguments, **more)
    raise Half


def die(*arguments: Any, **more: Any) -> Report:
    """End itself after the program has run."""
    start(*arguments, **more)
    os.kill(os.getpid(), signal.SIGKILL)
    raise AssertionError


def stay(*arguments: Any, **more: Any) -> Report:
    """Never return."""
    start(*arguments, **more)
    while True:
        signal.pause()


def tell(frame: Path, *arguments: Any, **more: Any) -> Report:
    """Start nothing and tell the end that stands in a file beside the frame."""
    ending, code, stdout = json.loads((frame.parent / "tell.json").read_bytes())
    return Report(ending, code, stdout.encode() if isinstance(stdout, str) else stdout, b"")


def mortal(frame: Path, *arguments: Any, **more: Any) -> Report:
    """Run the program, and end its process before one of the files that it opens afterwards."""
    report = start(frame, *arguments, **more)
    left = [int((frame.parent / "steps").read_text(encoding="utf-8"))]

    def step(event: str, _: object) -> None:
        if event == "open":
            left[0] -= 1
            if left[0] == 0:
                os.kill(os.getpid(), signal.SIGKILL)

    sys.addaudithook(step)
    return report


def blind(*arguments: Any, **more: Any) -> Report:
    """Say that it did not see the end."""
    return replace(start(*arguments, **more), ending="unobserved", code=None)
