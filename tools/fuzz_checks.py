# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — properties a fuzzer holds the package to
"""Hold the readers of documents to their promises for one arbitrary document.

The fuzzing engine calls the checks with bytes of its own making; the tests call them with the documents worth keeping.
The engine starts from the files of the wheel check, which hold sound ledgers, histories, rosters, runs and orders.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import tarfile
import zipfile
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from probantia._strict_json import JsonValue, StrictJsonError, canonical_bytes, parse_strict
from probantia.cycle import cycle_state
from probantia.cycle_folder import CycleFolderError
from probantia.event_json import read_events, write_events
from probantia.events import Event, EventError
from probantia.model_update import Draft, expected_effect
from probantia.planted_cycles import unpack_cycle
from probantia.roster import Roster, covered_acts, parse_roster
from probantia.run_error import RunError
from probantia.run_json import parse_after, parse_before, parse_manifest, record_bytes
from probantia.run_order import RunOrder, parse_order
from probantia.run_record import After, Before, Manifest
from probantia.spend import account, findings
from probantia.spend_error import SpendError
from probantia.spend_ledger import Ledger
from probantia.spend_record import ledger_bytes, parse_ledger
from probantia.state import CycleState, Refusal
from probantia.study_terms import StudyTerms, parse_study_terms
from probantia.update_error import UpdateError
from probantia.update_json import parse_answer, parse_draft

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


def answer_at_the_end(events: tuple[Event, ...]) -> CycleState | Refusal:
    """Ask the cycle function about a history at the time of its last event.

    Parameters
    ----------
    events : tuple[Event, ...]
        The history.

    Returns
    -------
    CycleState | Refusal
        The state, or the refusal of the first event that may not follow the ones before it.
    """
    return cycle_state(events, events[-1].recorded_utc if events else "2026-01-01T00:00:00Z")


def require_agreeing_answer(events: tuple[Event, ...], answer: CycleState | Refusal) -> None:
    """Require a history to read back as itself, and an answer to fit the events that it accepts.

    Parameters
    ----------
    events : tuple[Event, ...]
        What the reader made of a document.
    answer : CycleState | Refusal
        What the cycle function said about them.

    Raises
    ------
    AssertionError
        When the canonical bytes hold another history, or when the events that the answer accepts
        are refused on their own or do not each have a meaning.
    """
    if read_events(write_events(events)) != events:
        raise AssertionError("the canonical form of a history is another history")
    accepted = events[: answer.sequence - 1] if isinstance(answer, Refusal) else events
    state = answer_at_the_end(accepted)
    if isinstance(state, Refusal) or len(state.meanings) != len(accepted):
        raise AssertionError("an answer does not fit the events that it accepts")


def check_history(data: bytes) -> None:
    """Require a document to be refused by name as a history, or the cycle function to answer.

    Any other exception passes through, so the engine reports it as a finding. That includes a
    refusal of the form that the package itself wrote.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        events = read_events(data)
    except EventError:
        return
    require_agreeing_answer(events, answer_at_the_end(events))


def require_one_reading(form: bytes, records: Sequence[Before | After | Manifest]) -> None:
    """Require canonical bytes to be at most one document of a run, which writes itself back.

    Parameters
    ----------
    form : bytes
        The canonical bytes of a document.
    records : Sequence[Before | After | Manifest]
        What the three readers made of them.

    Raises
    ------
    AssertionError
        When two readers accept the same bytes, or a document is written back in another form.
    """
    if len(records) > 1:
        raise AssertionError("one document is read as two")
    for record in records:
        if record_bytes(record) != form:
            raise AssertionError("a document of a run is written back in another form")


def check_run(data: bytes) -> None:
    """Require a document to be refused by name by each reader of a run, or to write itself back.

    The readers take canonical bytes only, which an engine seldom makes. A document that is strict
    JSON is therefore brought into that form first. Any other exception passes through, so the
    engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        form = canonical_bytes(parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES))
    except StrictJsonError:
        form = data
    records: list[Before | After | Manifest] = []
    for read in (parse_before, parse_after, parse_manifest):
        with contextlib.suppress(RunError):
            records.append(read(form))
    require_one_reading(form, records)


def require_files_in_read_folders(order: RunOrder) -> None:
    """Require each file of an order to lie in a folder that the program reads.

    Parameters
    ----------
    order : RunOrder
        An order that was read.

    Raises
    ------
    AssertionError
        When the frame or the release would lie outside every folder of the order.
    """
    folders = order.folders().values()
    for file in (order.frame, order.release):
        if file is not None and not any(
            order.place(file).is_relative_to(folder) for folder in folders
        ):
            raise AssertionError("an order names a file outside the folders that are read")


def check_order(data: bytes) -> None:
    """Require a document to be refused by name, or to be one order in every layout.

    Any other exception passes through, so the engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        One document, of any content.

    Raises
    ------
    AssertionError
        When the canonical bytes of the document are read as another order.
    """
    try:
        order = parse_order(data)
    except RunError:
        return
    require_files_in_read_folders(order)
    again = parse_order(canonical_bytes(parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)))
    require_same(again, order, "an order is read differently in another layout")


def require_unattended(roster: Roster) -> None:
    """Require a roster to name one program for an act, and none for the act of a person.

    Parameters
    ----------
    roster : Roster
        A roster that was read.

    Raises
    ------
    AssertionError
        When a program would act for the owner or a named peer, or two would take one act.
    """
    named = [one.act for one in roster.performers]
    if len(set(named)) != len(named) or not set(named) <= set(covered_acts()):
        raise AssertionError("a roster names a program that must not act")


def check_roster(data: bytes) -> None:
    """Require a document to be refused by name, or to be one roster in every layout.

    Any other exception passes through, so the engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        One document, of any content.

    Raises
    ------
    AssertionError
        When the canonical bytes of the document are read as another roster.
    """
    try:
        roster = parse_roster(data)
    except EventError:
        return
    require_unattended(roster)
    again = parse_roster(canonical_bytes(parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)))
    require_same(again, roster, "a roster is read differently in another layout")


def require_folder_in_the_output(terms: StudyTerms) -> None:
    """Require the folder of the results to lie in the output of a run.

    Parameters
    ----------
    terms : StudyTerms
        Terms that were read.

    Raises
    ------
    AssertionError
        When the path leads out of the folder in which it begins.
    """
    begin = Path("/output")
    if not Path(os.path.normpath(begin / terms.results)).is_relative_to(begin):
        raise AssertionError("the results of a study lie outside of the output")


def check_terms(data: bytes) -> None:
    """Require a document to be refused by name, or to be the same terms in every layout.

    Any other exception passes through, so the engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        One document, of any content.

    Raises
    ------
    AssertionError
        When the canonical bytes of the document are read as other terms.
    """
    try:
        terms = parse_study_terms(data)
    except EventError:
        return
    require_folder_in_the_output(terms)
    again = parse_study_terms(canonical_bytes(parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)))
    require_same(again, terms, "the terms of a study are read differently in another layout")


def named_members(data: bytes) -> bytes:
    """Return an archive with one empty member for each line, of its kind and its name.

    Parameters
    ----------
    data : bytes
        Lines whose first byte is the kind of a member and whose rest is its name.

    Returns
    -------
    bytes
        The archive. Its headers are sound, so the engine need not find their check sums.
    """
    made = io.BytesIO()
    with tarfile.open(fileobj=made, mode="w", errors="surrogateescape") as archive:
        for line in data.split(b"\n"):
            member = tarfile.TarInfo(line[1:].decode("utf-8", "surrogateescape"))
            member.type = line[:1] or tarfile.REGTYPE
            archive.addfile(member)
    return made.getvalue()


def require_nothing_else(place: Path) -> None:
    """Require a place to hold one folder ``cycle``, and that nothing but folders and files.

    Parameters
    ----------
    place : Path
        The folder in which the archive was unpacked into ``cycle``.

    Raises
    ------
    AssertionError
        When something was made beside the folder, or a link or a device in it.
    """
    if [one.name for one in place.iterdir()] != ["cycle"]:
        raise AssertionError("an archive has made something beside its folder")
    for one in place.rglob("*"):
        if one.is_symlink() or not (one.is_dir() or one.is_file()):
            raise AssertionError("an archive has made something that is no folder and no file")


def check_archive(data: bytes) -> None:
    """Require an archive to be refused by name, or to stay in the folder that was made for it.

    Any other exception passes through, so the engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        An archive, or lines that name the members of one.

    Raises
    ------
    AssertionError
        When something was made outside of the folder, or a link or a device in it.
    """
    for archive in (data, named_members(data)):
        with TemporaryDirectory() as made:
            place = Path(made)
            (place / "cycle").mkdir()
            with contextlib.suppress(CycleFolderError):
                unpack_cycle(archive, place / "cycle")
            require_nothing_else(place)


def require_plain_text(draft: Draft) -> None:
    """Require the text of a proposal to have four lines for each effect, whatever its author wrote.

    Parameters
    ----------
    draft : Draft
        An accepted draft.

    Raises
    ------
    AssertionError
        When something in the draft adds a line to the text or takes one away.
    """
    if expected_effect(draft.effects).count("\n") != 4 * len(draft.effects) - 1:
        raise AssertionError("a text of the draft passes for a line of the proposal")


def check_proposal(data: bytes) -> None:
    """Require a document to be refused by name, or to be one draft or one answer in every layout.

    Any other exception passes through, so the engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        One document, of any content.

    Raises
    ------
    AssertionError
        When the canonical bytes of the document are read as another draft or answer.
    """
    for reader in (parse_draft, parse_answer):
        try:
            said = reader(data)
        except UpdateError:
            continue
        if isinstance(said, Draft):
            require_plain_text(said)
        again = reader(canonical_bytes(parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)))
        require_same(again, said, "a draft or an answer is read differently in another layout")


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
