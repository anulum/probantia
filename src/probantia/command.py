# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — command line
"""Run the ``probantia`` command: one entry point, one subcommand group per part.

The command carries the project's name. Its groups are ``cycle``, ``describe``, ``experiment``,
``proposal``, ``run`` and ``spend``:

.. code-block:: text

    probantia cycle state EVENTS NOW
    probantia cycle stamped EVENTS STAMP CERTIFICATES
    probantia cycle dry [SCENARIO ...]
    probantia describe
    probantia experiment list
    probantia experiment ask NAME FOLDER
    probantia experiment compare NAME FIRST SECOND
    probantia proposal check DRAFT RECORD...
    probantia proposal write DRAFT FOLDER RECORD...
    probantia proposal answer ANSWER FOLDER PROPOSAL [DECISION...]
    probantia run harnesses
    probantia run open ORDER EVENTS FOLDER
    probantia run start ORDER EVENTS FOLDER
    probantia run close ORDER EVENTS FOLDER
    probantia run check FOLDER [MANIFEST_SHA256]
    probantia spend check LEDGER

Everything after the group name goes unchanged to the group's own entry point,
:func:`probantia.cycle_command.main`, :func:`probantia.describe.main`,
:func:`probantia.experiment_command.main`, :func:`probantia.update_command.main`,
:func:`probantia.run_command.main` or :func:`probantia.spend_command.main`. That entry point writes
the report and chooses the exit code.
"""

from __future__ import annotations

import io
import os
import sys
from collections.abc import Sequence
from typing import Protocol, TextIO

from probantia import (
    cycle_command,
    describe,
    experiment_command,
    run_command,
    spend_command,
    update_command,
)
from probantia._command_report import emit, invalid_invocation

__all__ = ["main", "run"]


class _Group(Protocol):
    """The entry point of one subcommand group."""

    def __call__(self, argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
        """Run the group with its own arguments and return its exit code."""
        ...


_GROUPS: dict[str, _Group] = {
    "cycle": cycle_command.main,
    "describe": describe.main,
    "experiment": experiment_command.main,
    "proposal": update_command.main,
    "run": run_command.main,
    "spend": spend_command.main,
}
_USAGE = (
    "usage: probantia GROUP ARGUMENTS\n"
    "groups:\n"
    "  cycle       say in which step a discovery cycle is and who may act next\n"
    "  describe    print the declared state of the project\n"
    "  experiment  ask an installed experiment about folders of files\n"
    "  proposal    propose a change of a model to its owner and record the answer\n"
    "  run         start a run that a cycle allows, and check a stored one\n"
    "  spend       check a ledger of what the attempts of a request used\n"
    "Run 'probantia GROUP --help' for a group's usage.\n"
    "Exit 0 done, 2 no valid input, 3 unavailable input, 4 invalid invocation, 5 the answer is no.\n"
)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run one subcommand group and return its exit code.

    Parameters
    ----------
    argv : Sequence[str] | None
        The group name followed by that group's arguments, for example ``cycle dry``.
        Defaults to the process arguments. ``--help`` prints the groups.
    output : TextIO | None
        Report destination, defaulting to standard output. It is passed on to the group.

    Returns
    -------
    int
        The group's exit code. 4, with a JSON ``invalid_invocation`` report, when no
        known group is named. Help exits zero.

    Examples
    --------
    >>> main(["unknown"])
    {"code": "invalid_arguments", "status": "invalid_invocation"}
    4
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"]):
        return emit(stream, _USAGE, 0)
    group = _GROUPS.get(arguments[0]) if arguments else None
    if group is None:
        return invalid_invocation(stream)
    return group(arguments[1:], output=stream)


def run(argv: Sequence[str] | None = None) -> int:
    """Run the command on the standard output of its process; the installed command starts here.

    Parameters
    ----------
    argv : Sequence[str] | None
        The arguments of :func:`main`. Defaults to the process arguments.

    Returns
    -------
    int
        The exit code of :func:`main`, and 3 or higher when standard output is closed or does not
        take the report.

    Notes
    -----
    What standard output refused stays in its buffer. The interpreter would write it again at its
    end, fail and exit with 120. The buffer is therefore emptied into the null device first, and
    standard output leads there afterwards.
    """
    output: TextIO | None = sys.stdout
    if output is None or output.closed:
        return max(3, main(argv, output=io.StringIO()))
    code = main(argv, output=output)
    try:
        output.flush()
    except OSError:
        nowhere = os.open(os.devnull, os.O_WRONLY)
        os.dup2(nowhere, output.fileno())
        os.close(nowhere)
        return max(3, code)
    return code
