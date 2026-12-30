# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the installed experiments and what they answer
"""Find the installed experiments and ask one about bundles of files.

No module of this package imports an experiment. A package that holds one names it in its own
metadata, in the entry point group ``probantia.experiments``:

.. code-block:: toml

    [project.entry-points."probantia.experiments"]
    line-counts = "line_counts:LineCounts"

What stands behind the name makes an adapter when it is called without arguments. An adapter is
described by :mod:`probantia_admission.adapter`, which also checks every answer.

:func:`installed_experiments` reads metadata and runs nothing of a package. Only
:func:`examine_experiment` loads one, in this process and with its rights.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from importlib.metadata import EntryPoint
from pathlib import Path
from typing import Literal, cast

from probantia_admission.adapter import Adapter, AdapterFault, Examination, examine_adapter

from probantia._entry_points import offered

__all__ = [
    "ExperimentError",
    "InstalledExperiment",
    "examine_experiment",
    "find_experiment",
    "installed_experiments",
]

#: The entry point group in which a package names its experiments.
_GROUP = "probantia.experiments"

type ExperimentErrorCode = Literal["unknown_experiment", "ambiguous_experiment"]


class ExperimentError(ValueError):
    """No experiment, or more than one, has the name that was asked for.

    Parameters
    ----------
    code : ExperimentErrorCode
        ``unknown_experiment`` or ``ambiguous_experiment``.
    detail : str
        The packages in the way, or that there are none.
    """

    def __init__(self, code: ExperimentErrorCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: ExperimentErrorCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail."""
        return f"{self.code}: {self.detail}"


@dataclass(frozen=True, slots=True)
class InstalledExperiment:
    """An experiment as the metadata of its package names it.

    Attributes
    ----------
    name : str
        The name of the entry point.
    package : str
        The package that holds the experiment.
    version : str
        The installed version of that package.
    target : str
        Where the package keeps what makes the adapter, as ``module:name``.
    """

    name: str
    package: str
    version: str
    target: str


def installed_experiments() -> tuple[InstalledExperiment, ...]:
    """Return every experiment that an installed package names, by name and package.

    Returns
    -------
    tuple[InstalledExperiment, ...]
        One entry for each name in each package. Nothing of a package was loaded, so whether its
        experiment works is not known.
    """
    return tuple(InstalledExperiment(*one) for one in offered(_GROUP))


def find_experiment(name: str) -> InstalledExperiment:
    """Return the one installed experiment of a name.

    Parameters
    ----------
    name : str
        The name of its entry point.

    Returns
    -------
    InstalledExperiment
        The experiment.

    Raises
    ------
    ExperimentError
        ``unknown_experiment`` when no package has the name, and ``ambiguous_experiment`` when more
        than one does. Which of them is meant is never guessed.

    Examples
    --------
    >>> find_experiment("no such experiment")
    Traceback (most recent call last):
    ...
    probantia.experiments.ExperimentError: unknown_experiment: no installed package has it
    """
    found = [one for one in installed_experiments() if one.name == name]
    if not found:
        raise ExperimentError("unknown_experiment", "no installed package has it")
    if len(found) > 1:
        packages = ", ".join(one.package for one in found)
        raise ExperimentError("ambiguous_experiment", f"more than one has it: {packages}")
    return found[0]


def examine_experiment(
    experiment: InstalledExperiment, folders: Sequence[Path]
) -> Examination | tuple[AdapterFault, ...]:
    """Load an experiment and return its checked answers about bundles, or its faults.

    Parameters
    ----------
    experiment : InstalledExperiment
        One that :func:`find_experiment` or :func:`installed_experiments` returned.
    folders : Sequence[Path]
        The bundles to ask about, at least one.

    Returns
    -------
    Examination | tuple[AdapterFault, ...]
        What :func:`probantia_admission.adapter.examine_adapter` returns. A package that cannot be
        loaded is a fault of its experiment, ``raised`` with the type of the exception.
    """
    entry = EntryPoint(name=experiment.name, value=experiment.target, group=_GROUP)

    def make() -> Adapter:
        return cast(Adapter, entry.load()())

    return examine_adapter(make, folders)
