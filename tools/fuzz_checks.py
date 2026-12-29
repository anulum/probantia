# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — properties a fuzzer holds the package to
"""Hold the readers of documents to their promises for one arbitrary document.

The fuzzing engine calls the checks with bytes of its own making; the tests call them with the documents worth keeping.
The engine starts from the files of the wheel check, which hold sound ledgers.
"""

from __future__ import annotations

import json
import zipfile
from dataclasses import replace
from pathlib import Path

from probantia._strict_json import JsonValue, StrictJsonError, canonical_bytes, parse_strict
from probantia.spend import account, findings
from probantia.spend_error import SpendError
from probantia.spend_ledger import Ledger
from probantia.spend_record import ledger_bytes, parse_ledger

#: The largest document the reader is given; the engine stays far below it.
MAX_DOCUMENT_BYTES = 1 << 16


def require_canonical_form(value: JsonValue, canonical: bytes) -> None:
    """Require bytes to be the canonical form of a value.

    Parameters
    ----------
    value : JsonValue
        A value of the strict space.
    canonical : bytes
        The bytes said to be its canonical form.

    Raises
    ------
    AssertionError
        When the bytes do not read back as themselves, or differ from the independent encoder.
    """
    if canonical_bytes(parse_strict(canonical, max_bytes=MAX_DOCUMENT_BYTES)) != canonical:
        raise AssertionError("the canonical form does not read back as itself")
    # For ASCII text the standard library's sorted, compact output is an independent encoder of this form.
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if text.isascii() and text.encode("ascii") != canonical:
        raise AssertionError("the canonical form differs from the independent encoder")


def check_strict_json(data: bytes) -> None:
    """Require a refusal by name, or a value with a stable and independently confirmed canonical form.

    Any other exception passes through, so the engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        value = parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)
    except StrictJsonError:
        return
    require_canonical_form(value, canonical_bytes(value))


def require_same(one: object, other: object, finding: str) -> None:
    """Require two answers about one document to agree.

    Parameters
    ----------
    one : object
        The first answer.
    other : object
        The second answer.
    finding : str
        What it means when they differ.

    Raises
    ------
    AssertionError
        When they differ, with the finding.
    """
    if one != other:
        raise AssertionError(finding)


def require_same_account(ledger: Ledger, again: Ledger) -> None:
    """Require a ledger to give the same account after it was written and read, and to agree with it.

    Parameters
    ----------
    ledger : Ledger
        What the reader made of a document.
    again : Ledger
        What the reader made of its canonical bytes.

    Raises
    ------
    AssertionError
        When the two ledgers differ in their bytes or their account, or a ledger that states its
        own account disagrees with it.
    """
    derived = account(ledger)
    if ledger_bytes(again) != ledger_bytes(ledger) or account(again) != derived:
        raise AssertionError("the canonical form of a ledger is another ledger")
    silent = findings(replace(ledger, statement=None))
    stated = findings(replace(ledger, statement=derived))
    require_same(stated, silent, "a ledger disagrees with its own account")


def check_ledger(data: bytes) -> None:
    """Require a document to be refused by name as a ledger, or to keep its account.

    Any other exception passes through, so the engine reports it as a finding. That includes a
    refusal of the form that the package itself wrote.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        ledger = parse_ledger(data)
    except SpendError:
        return
    require_same_account(ledger, parse_ledger(ledger_bytes(ledger)))


def write_seeds(cases: Path, archive: Path) -> int:
    """Write the JSON files of the wheel check into the archive that the engine starts from.

    Parameters
    ----------
    cases : Path
        The cases of the wheel check, each with the files of its folder.
    archive : Path
        The archive, which must not exist.

    Returns
    -------
    int
        The number of different documents.
    """
    listed = json.loads(cases.read_bytes())["cases"]
    texts = {
        text for case in listed for name, text in case["files"].items() if name.endswith(".json")
    }
    with zipfile.ZipFile(archive, "x") as target:
        for number, text in enumerate(sorted(texts)):
            target.writestr(f"{number}.json", text)
    return len(texts)
