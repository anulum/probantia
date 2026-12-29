# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — documents of a run
"""Say what is written down about one run of a program, as values that nothing can change.

Three documents belong to a run. :class:`Before` is written before the program starts: the plan,
the images of the folders that the program reads, and what the machine offered. :class:`After` is
written when it has ended: how it ended, what it left, and what became of the folders that it read.
:class:`Manifest` closes the run and names the other two, and what the run used, by their digests.

A document says what the writing program saw. It is not signed, and its times come from the clock of
the machine.

Examples
--------
>>> need = Need(processors=2, memory_bytes=1024, free_bytes=0, root_filesystem=False)
>>> host = Host("x86_64", "6.8.0", 1, 4096, 4096, root_filesystem=True)
>>> shortfalls(need, host)
('processors', 'root_filesystem')
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from probantia.folder_image import FolderImage, ImageDifference
from probantia.run_error import RunErrorCode

__all__ = [
    "ENDINGS",
    "RUN_STATES",
    "SHORTFALLS",
    "UNREADABLE_CODES",
    "After",
    "Before",
    "Bounds",
    "Harness",
    "Host",
    "Manifest",
    "Need",
    "Plan",
    "ReadAfter",
    "ReadFolder",
    "Unreadable",
    "Variable",
    "run_state",
    "shortfalls",
]

type Ending = Literal[
    "exited", "signalled", "time_limit", "output_limit", "not_started", "unobserved"
]
type RunState = Literal["complete", "failed", "incomplete"]
type Shortfall = Literal["processors", "memory", "free_space", "root_filesystem"]

#: How a program ended. One that never began is ``not_started``, and nobody saw the end of an
#: ``unobserved`` one.
ENDINGS: tuple[Ending, ...] = (
    "exited",
    "signalled",
    "time_limit",
    "output_limit",
    "not_started",
    "unobserved",
)
#: The first and the last code of an ending that has one.
CODES: dict[Ending, tuple[int, int]] = {"exited": (0, 255), "signalled": (1, 64)}
#: How a run is closed.
RUN_STATES: tuple[RunState, ...] = ("complete", "failed", "incomplete")
#: What a machine can lack.
SHORTFALLS: tuple[Shortfall, ...] = ("processors", "memory", "free_space", "root_filesystem")
#: Why a folder can have no image.
UNREADABLE_CODES: tuple[RunErrorCode, ...] = (
    "changed_while_read",
    "file_has_other_names",
    "folder_too_deep",
    "folder_too_large",
    "name_not_text",
    "not_a_folder",
    "unavailable",
    "unsupported_file",
)


@dataclass(frozen=True, slots=True)
class Variable:
    """One variable of the environment of the program. Its value is stored as it is."""

    name: str
    value: str


@dataclass(frozen=True, slots=True)
class Bounds:
    """The time and the output that the program may use."""

    seconds: int
    output_bytes: int


@dataclass(frozen=True, slots=True)
class Need:
    """The least that a machine must offer.

    Attributes
    ----------
    processors : int
        The least number of processors.
    memory_bytes : int
        The least memory that is available.
    free_bytes : int
        The least free space where the run is stored.
    root_filesystem : bool
        Whether the run may be stored on the root file system.
    """

    processors: int
    memory_bytes: int
    free_bytes: int
    root_filesystem: bool


@dataclass(frozen=True, slots=True)
class Host:
    """What a machine offers to the process that asks.

    Attributes
    ----------
    architecture : str
        The machine type, such as ``x86_64``.
    kernel : str
        The release of the kernel.
    processors : int
        The whole processors that the process may use.
    memory_bytes : int
        The memory that is available to it.
    free_bytes : int
        The free space where the run is stored.
    root_filesystem : bool
        Whether that is the root file system.
    """

    architecture: str
    kernel: str
    processors: int
    memory_bytes: int
    free_bytes: int
    root_filesystem: bool


@dataclass(frozen=True, slots=True)
class Harness:
    """The installed harness that starts a program.

    Attributes
    ----------
    name : str
        The name under which its package offers it.
    package : str
        The package.
    version : str
        The installed version of the package.
    target : str
        Where the package keeps it, as ``module:name``.
    """

    name: str
    package: str
    version: str
    target: str


@dataclass(frozen=True, slots=True)
class Plan:
    """What is to run, and under which conditions.

    Attributes
    ----------
    frame_sha256 : str
        The digest of the frozen frame.
    attempt_id : str
        The name of the attempt.
    command : tuple[str, ...]
        The program and its arguments.
    environment : tuple[Variable, ...]
        Every variable that the program sees, in the order of the names. A secret does not belong
        here.
    bounds : Bounds
        The time and the output that the program may use.
    expected_files : tuple[str, ...]
        The files that a complete run leaves, by their path in the output, in the order of the
        UTF-8 bytes of the paths.
    need : Need
        The least that the machine must offer.
    harness : Harness | None
        The harness that starts the program, or None when the caller starts it.
    """

    frame_sha256: str
    attempt_id: str
    command: tuple[str, ...]
    environment: tuple[Variable, ...]
    bounds: Bounds
    expected_files: tuple[str, ...]
    need: Need
    harness: Harness | None = None


@dataclass(frozen=True, slots=True)
class ReadFolder:
    """A folder that the program reads, under a short name, with its image."""

    name: str
    image: FolderImage


@dataclass(frozen=True, slots=True)
class Before:
    """What is written down before the program starts.

    Attributes
    ----------
    recorded_utc : str
        The time of the machine, in whole seconds of UTC.
    plan : Plan
        What is to run.
    reads : tuple[ReadFolder, ...]
        The folders that the program reads, in the order of their names.
    host : Host
        What the machine offers.
    shortfalls : tuple[Shortfall, ...]
        Everything in which the machine offers less than the plan needs. The program may start only
        when this is empty.
    """

    recorded_utc: str
    plan: Plan
    reads: tuple[ReadFolder, ...]
    host: Host
    shortfalls: tuple[Shortfall, ...]


@dataclass(frozen=True, slots=True)
class Unreadable:
    """Why a folder has no image: the code of the refusal and its detail."""

    code: RunErrorCode
    detail: str


@dataclass(frozen=True, slots=True)
class ReadAfter:
    """What became of one folder that the program read: its differences, or why it has no image."""

    name: str
    differences: tuple[ImageDifference, ...] | Unreadable


@dataclass(frozen=True, slots=True)
class After:
    """What is written down when the program has ended.

    Attributes
    ----------
    before_sha256 : str
        The digest of the first document.
    recorded_utc : str
        The time of the machine, in whole seconds of UTC.
    ending : Ending
        How the program ended.
    code : int | None
        The exit code of a program that exited, or the number of the signal that ended it.
    output : FolderImage | Unreadable
        What the program left, or why that has no image.
    reads : tuple[ReadAfter, ...]
        The folders of the first document, in the same order.
    """

    before_sha256: str
    recorded_utc: str
    ending: Ending
    code: int | None
    output: FolderImage | Unreadable
    reads: tuple[ReadAfter, ...]


@dataclass(frozen=True, slots=True)
class Manifest:
    """What closes a run.

    Attributes
    ----------
    before_sha256 : str
        The digest of the first document.
    after_sha256 : str
        The digest of the second one.
    spend_entry_sha256 : str
        The digest of the entry that says what the attempt used.
    recorded_utc : str
        The time of the machine, in whole seconds of UTC.
    state : RunState
        What :func:`run_state` says about the two documents.
    """

    before_sha256: str
    after_sha256: str
    spend_entry_sha256: str
    recorded_utc: str
    state: RunState


def shortfalls(need: Need, host: Host) -> tuple[Shortfall, ...]:
    """Say in what a machine offers less than is needed.

    Parameters
    ----------
    need : Need
        The least that it must offer.
    host : Host
        What it offers.

    Returns
    -------
    tuple[Shortfall, ...]
        Every shortfall in the order of ``SHORTFALLS``; empty when the machine suffices.
    """
    lacking = {
        "processors": host.processors < need.processors,
        "memory": host.memory_bytes < need.memory_bytes,
        "free_space": host.free_bytes < need.free_bytes,
        "root_filesystem": host.root_filesystem and not need.root_filesystem,
    }
    return tuple(name for name in SHORTFALLS if lacking[name])


def run_state(before: Before, after: After) -> RunState:
    """Say how a run is to be closed.

    Parameters
    ----------
    before : Before
        The first document.
    after : After
        The second one.

    Returns
    -------
    RunState
        ``incomplete`` when nobody saw the end, or when the program was content and an expected file
        is missing. ``failed`` when it ended in any other way than with exit code zero, when it left
        something that has no image, or when a folder that it read is no longer the same. Otherwise
        ``complete``.
    """
    if after.ending == "unobserved":
        return "incomplete"
    content = (after.ending, after.code) == ("exited", 0)
    if not content or isinstance(after.output, Unreadable):
        return "failed"
    if any(folder.differences != () for folder in after.reads):
        return "failed"
    left = {file.name for file in after.output.files}
    return "complete" if left.issuperset(before.plan.expected_files) else "incomplete"
