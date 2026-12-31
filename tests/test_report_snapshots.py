# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — snapshots of the command's reports
"""Compare every report of the command with its recorded text.

The recorded texts are in ``tests/__snapshots__``. A deliberate change of a report renews them with
``pytest tests/test_report_snapshots.py --snapshot-update``; the difference is then part of the reviewed change.
"""

from __future__ import annotations

import io

import pytest
from syrupy.assertion import SnapshotAssertion

from probantia import __version__
from probantia.command import main


@pytest.mark.parametrize(
    "arguments",
    [
        ["--help"],
        ["cycle", "--help"],
        ["cycle", "advance", "no-such-folder", "no-such-roster.json"],
        ["cycle", "dry", "early opening"],
        ["cycle", "open", "a-cycle"],
        ["cycle", "record", "no-such-folder", "no-such-event.json"],
        ["cycle", "state", "no-such-file.json", "2026-12-27T09:00:00Z"],
        ["cycle", "state", "no-such-file.json", "now"],
        ["describe"],
        ["describe", "--help"],
        ["describe", "now"],
        ["experiment", "--help"],
        ["experiment", "ask", "no such experiment", "folder"],
        ["experiment", "find"],
        ["run", "--help"],
        ["run", "check"],
        ["spend", "--help"],
        ["spend", "check"],
        ["unknown"],
    ],
    ids=" ".join,
)
def test_the_report_is_the_recorded_one(arguments: list[str], snapshot: SnapshotAssertion) -> None:
    """Print exactly the recorded text and exit code; the version is the one part left open."""
    stream = io.StringIO()
    code = main(arguments, output=stream)
    text = stream.getvalue().replace(f'"{__version__}"', '"VERSION"')
    assert f"exit {code}\n{text}" == snapshot
