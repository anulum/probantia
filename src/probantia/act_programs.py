# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — installed programs that take an act
"""Find the installed programs that can take an act of a cycle, and say what each has to do.

A program takes one act when a cycle waits for it: it checks a custody, compares a replay or puts a
report together. No module of this package imports one. A package that has such a program names it
in its own metadata, in the entry point group ``probantia.acts``:

.. code-block:: toml

    [project.entry-points."probantia.acts"]
    exact-comparison = "comparisons.exact:take"

What stands behind the name is a :class:`TakeAct`. :func:`installed_programs` reads metadata and
loads nothing. :func:`distribution_sha256` says which release is installed, so that a program can
be held against the one that a freeze names.

Examples
--------
>>> find_program("no such program")
Traceback (most recent call last):
...
probantia.act_programs.ProgramError: unknown_program: no installed package offers it
"""

from __future__ import annotations

import base64
import csv
import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from importlib.metadata import Distribution, distribution
from pathlib import Path
from typing import Literal, Protocol

from probantia._entry_points import offered

__all__ = [
    "ActAnswer",
    "ActProgram",
    "NoAnswerError",
    "ProgramError",
    "TakeAct",
    "distribution_sha256",
    "find_program",
    "installed_programs",
]

#: The entry point group in which packages name their programs.
ACTS_GROUP = "probantia.acts"

type ProgramCode = Literal[
    "ambiguous_program", "another_release", "program_altered", "unknown_program"
]


class ProgramError(ValueError):
    """Refusal of a program by its name or its files, with a stable code.

    Parameters
    ----------
    code : ProgramCode
        Stable refusal code.
    detail : str
        Bounded context.
    """

    def __init__(self, code: ProgramCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: ProgramCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail in one line."""
        return f"{self.code}: {self.detail}"


class NoAnswerError(Exception):
    """A program of this package lacks something or found it changed, so it takes no act.

    The message says what it is. The process of the program ends with it, the loop records nothing
    and stops at the act.
    """


@dataclass(frozen=True, slots=True)
class ActProgram:
    """An installed program by its name, its package and version, and what stands behind it."""

    name: str
    package: str
    version: str
    target: str


class ActAnswer(Protocol):
    """What a program answers: any object with these three attributes."""

    @property
    def outcome(self) -> str:
        """The outcome: one of those that the table knows for the act."""
        ...

    @property
    def records(self) -> Sequence[tuple[str, str]]:
        """The kind of each record that the event cites, and its file below the folder."""
        ...

    @property
    def terms(self) -> Mapping[str, object] | None:
        """What the outcome states besides, in the form of an event, or None."""
        ...


class TakeAct(Protocol):
    """A program that takes an act."""

    def __call__(self, act: str, history: bytes, *, cycle: Path, folder: Path) -> ActAnswer:
        """Take one act of a cycle and say how it ended.

        Parameters
        ----------
        act : str
            The act that the cycle waits for.
        history : bytes
            The events of the cycle as one JSON array.
        cycle : Path
            The folder of the cycle, which the program only reads. ``records`` in it has the files
            of cited records, each named by its digest, and ``runs`` the runs with their output.
        folder : Path
            An empty folder for the files that the answer names. It is the working folder too.

        Returns
        -------
        ActAnswer
            The outcome, the files that the event has to cite, and the terms.
        """
        ...


def installed_programs() -> tuple[ActProgram, ...]:
    """Return every program that an installed package offers.

    Returns
    -------
    tuple[ActProgram, ...]
        The programs in the order of their names and then of their packages.
    """
    return tuple(ActProgram(*one) for one in offered(ACTS_GROUP))


def find_program(name: str) -> ActProgram:
    """Return the one installed program of a name.

    Parameters
    ----------
    name : str
        The name of its entry point.

    Returns
    -------
    ActProgram
        The program.

    Notes
    -----
    :class:`ProgramError` is raised with ``unknown_program`` when no package offers the name, and
    with ``ambiguous_program`` when more than one does. Which of them is meant is never guessed.
    """
    return program_of(ACTS_GROUP, name)


def program_of(group: str, name: str) -> ActProgram:
    """Return the one program of a name that a package offers in an entry point group."""
    found = [ActProgram(*one) for one in offered(group) if one[0] == name]
    if not found:
        raise ProgramError("unknown_program", "no installed package offers it")
    if len(found) > 1:
        packages = ", ".join(one.package for one in found)
        raise ProgramError("ambiguous_program", f"more than one package offers it: {packages}")
    return found[0]


def _archive_sha256(installed: Distribution) -> str | None:
    """Return the digest of the archive from which an installer took a package, if it wrote it."""
    origin = json.loads(installed.read_text("direct_url.json") or "{}")
    archive = origin.get("archive_info", {})
    found = archive.get("hashes", {}).get("sha256")
    return found if isinstance(found, str) else None


def _is_as_installed(installed: Distribution) -> bool:
    """Say whether every file with a digest in the installer's list is there and still has it."""
    for name, digest, *_ in csv.reader((installed.read_text("RECORD") or "").splitlines()):
        if not digest:  # the list does not hold its own digest
            continue
        form, _, listed = digest.partition("=")
        try:
            data = Path(str(installed.locate_file(name))).read_bytes()
        except OSError:
            return False
        found = base64.urlsafe_b64encode(hashlib.new(form, data).digest()).rstrip(b"=")
        if found.decode() != listed:
            return False
    return True


def distribution_sha256(program: ActProgram) -> str | None:
    """Return the digest of the release from which a program was installed.

    An installer that takes a package from an archive writes the digest of the archive into its
    metadata, and the digest of every file that it lays. Both are read here; the installer is
    believed.

    Parameters
    ----------
    program : ActProgram
        An installed program.

    Returns
    -------
    str | None
        The SHA-256 of the archive, or None when the installer has not written one, as for a
        package from an index or from a folder.

    Raises
    ------
    ProgramError
        ``program_altered`` when a file of the package is not as it was installed.
    """
    installed = distribution(program.package)
    if not _is_as_installed(installed):
        raise ProgramError("program_altered", "a file of the package is not as it was installed")
    return _archive_sha256(installed)
