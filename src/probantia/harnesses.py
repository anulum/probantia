# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the harnesses that installed packages offer
"""Find the installed harnesses that can start a program, and say what a harness has to do.

A harness starts one program under a frozen frame, holds it to its bounds and says how it ended.
No module of this package imports one. A package that has a harness names it in its own metadata, in
the entry point group ``probantia.harnesses``:

.. code-block:: toml

    [project.entry-points."probantia.harnesses"]
    isolated-step = "steps.harness:start"

What stands behind the name is a :class:`StartProgram`. :func:`installed_harnesses` reads metadata
and loads nothing.

Examples
--------
>>> find_harness("no such harness")
Traceback (most recent call last):
...
probantia.run_error.RunError: unknown_harness: no installed package offers it
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from probantia._entry_points import offered
from probantia.run_error import RunError
from probantia.run_record import Harness

__all__ = ["HarnessReport", "StartProgram", "find_harness", "installed_harnesses"]

#: The entry point group in which a package names its harnesses.
HARNESSES = "probantia.harnesses"


class HarnessReport(Protocol):
    """How a harness says that a program ended."""

    @property
    def ending(self) -> str:
        """Return how the program ended.

        ``exited`` or ``signalled``, ``time_limit`` or ``output_limit`` when a bound ended the
        program, ``not_started`` when the harness started nothing, or ``unobserved`` when it did not
        see the end.
        """
        ...

    @property
    def code(self) -> int | None:
        """Return the exit code of a program that exited, or the signal that ended it.

        It is None for every other ending.
        """
        ...

    @property
    def stdout(self) -> bytes:
        """Return what the program wrote to its standard output."""
        ...

    @property
    def stderr(self) -> bytes:
        """Return what the program wrote to its standard error."""
        ...


class StartProgram(Protocol):
    """A harness: one call that starts a program and returns when it has ended.

    An exception that has a ``code`` and a ``detail``, both text, says that nothing was started, and
    both are kept with the run.
    After any other exception nobody knows how the program ended.
    """

    def __call__(
        self,
        frame: Path,
        frame_sha256: str,
        command: tuple[str, ...],
        *,
        folder: Path,
        seconds: int,
        output_bytes: int,
        environment: dict[str, str],
        release: Path | None,
    ) -> HarnessReport:
        """Start a program and return how it ended.

        Parameters
        ----------
        frame : Path
            The frozen frame.
        frame_sha256 : str
            The digest that the frame must have.
        command : tuple[str, ...]
            The program, by its absolute path, and its arguments.
        folder : Path
            The working folder of the program.
        seconds : int
            The time that the program may take.
        output_bytes : int
            The bytes that it may write to its two outputs together.
        environment : dict[str, str]
            Every variable that it sees.
        release : Path | None
            The release of the secret of the frame's randomness, if the order names one.

        Returns
        -------
        HarnessReport
            How the program ended.
        """
        ...


def installed_harnesses() -> tuple[Harness, ...]:
    """Return every harness that an installed package names, by name and package.

    Returns
    -------
    tuple[Harness, ...]
        One entry for each name in each package. Nothing of a package was loaded, so whether its
        harness works is not known.
    """
    return tuple(Harness(*one) for one in offered(HARNESSES))


def find_harness(name: str) -> Harness:
    """Return the one installed harness of a name.

    Parameters
    ----------
    name : str
        The name of its entry point.

    Returns
    -------
    Harness
        The harness.

    Raises
    ------
    RunError
        ``unknown_harness`` when no package offers the name, and ``ambiguous_harness`` when more
        than one does. Which of them is meant is never guessed.
    """
    found = [one for one in installed_harnesses() if one.name == name]
    if not found:
        raise RunError("unknown_harness", "no installed package offers it")
    if len(found) > 1:
        packages = ", ".join(one.package for one in found)
        raise RunError("ambiguous_harness", f"more than one package offers it: {packages}")
    return found[0]
