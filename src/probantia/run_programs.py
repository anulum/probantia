# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — programs that open, check, replay and compare a run
"""Take four acts of any cycle whose run was started here: its opening, its custody and its replay.

Each function is a program for :mod:`probantia.advance` and is named in the metadata of this
package. None of them knows the study. What they compare stands in the documents of the run, and
whether a replay agrees is asked of the experiment that the frozen terms of the study name.

=========================== ===================
Program                     Act
=========================== ===================
``open-run-output``         ``open_outcomes``
``check-run-custody``       ``check_custody``
``replay-run``              ``replay_run``
``compare-with-experiment`` ``compare_replay``
=========================== ===================

A program that lacks something, or finds that something is not as it was recorded, ends with an
exception. Then the loop records nothing and says at which act it stopped.

Examples
--------
Called without a cycle, a program gives no answer:

>>> from pathlib import Path
>>> compare_with_experiment("compare_replay", b"[]", cycle=Path("a"), folder=Path("b"))
Traceback (most recent call last):
...
probantia.act_programs.NoAnswerError: freeze_protocol cites no freeze_record
"""

from __future__ import annotations

import hashlib
from pathlib import Path, PurePosixPath
from typing import cast

from probantia_admission.adapter import Examination

from probantia._closed_object import digest, plain
from probantia._cycle_view import (
    Answer,
    CycleView,
    recorded,
    sound,
)
from probantia._run_store import OUTPUT
from probantia._strict_json import JsonValue
from probantia.act_programs import NoAnswerError
from probantia.experiments import examine_experiment, find_experiment
from probantia.folder_image import FolderImage, folder_image, image_sha256
from probantia.run_check import RunCheck
from probantia.run_json import record_sha256
from probantia.run_launch import FILES, planned_replay, repeat_ordered_run
from probantia.run_record import After, Before, Manifest

__all__ = ["check_run_custody", "compare_with_experiment", "open_run_output", "replay_run"]

_REPLAY = "replay"


def _output(found: RunCheck) -> FolderImage:
    """Return the image of the output of a sound run; such a run always has one."""
    return cast(FolderImage, cast(After, found.after).output)


def _opened_sha256(view: CycleView) -> str:
    """Return the identity of the output that the record of the opening names."""
    value = view.written("open_outcomes", "opening_record")
    if value is None:
        raise NoAnswerError("the outcomes were not opened by a program of this package")
    return digest(value.get("output_sha256"), "opening.output_sha256")


def open_run_output(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Open the output of the newest run: hold it against its witness and name every file.

    Parameters
    ----------
    act : str
        ``open_outcomes``.
    history : bytes
        The events of the cycle as one JSON array.
    cycle : Path
        The folder of the cycle.
    folder : Path
        The empty folder for the record.

    Returns
    -------
    Answer
        ``opened`` with the list of the files and the identity of the output.
    """
    _, found = CycleView(history, cycle).sound_run()
    output = _output(found)
    files: list[JsonValue] = [{"name": one.name, "sha256": one.sha256} for one in output.files]
    content: dict[str, JsonValue] = {
        "run_manifest_sha256": record_sha256(cast(Manifest, found.manifest)),
        "output_sha256": image_sha256(output),
        "files": files,
    }
    return Answer(
        "opened", [("opening_record", recorded(folder, "opening.json", "open_outcomes", content))]
    )


def check_run_custody(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Find whether everything is still as it was recorded: the records, the run and its output.

    Parameters
    ----------
    act : str
        ``check_custody``.
    history : bytes
        The events of the cycle as one JSON array.
    cycle : Path
        The folder of the cycle.
    folder : Path
        The empty folder for the record.

    Returns
    -------
    Answer
        ``recorded`` with the records whose bytes were read here and those that only a domain
        keeps. A changed file ends the program instead, because the act has no other outcome.

    Raises
    ------
    NoAnswerError
        When the output is not the one that was opened, or a record has other bytes.
    """
    view = CycleView(history, cycle)
    _, found = view.sound_run()
    output_sha256 = image_sha256(_output(found))
    if _opened_sha256(view) != output_sha256:
        raise NoAnswerError("the output is not the one that was opened")
    kept: set[str] = set()
    elsewhere: list[JsonValue] = []
    for event in view.events:
        for one in event.records:
            path = view.path(one.sha256)
            if not path.exists():
                elsewhere.append(
                    {"sequence": event.sequence, "kind": one.kind, "sha256": one.sha256}
                )
            elif hashlib.sha256(path.read_bytes()).hexdigest() != one.sha256:
                raise NoAnswerError(f"a record of event {event.sequence} has other bytes")
            else:
                kept.add(one.sha256)
    content: dict[str, JsonValue] = {
        "run_manifest_sha256": record_sha256(cast(Manifest, found.manifest)),
        "output_sha256": output_sha256,
        "kept": [*sorted(kept)],
        "elsewhere": elsewhere,
    }
    return Answer(
        "recorded", [("custody_check", recorded(folder, "custody.json", "check_custody", content))]
    )


def replay_run(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Run the program of the newest run once more, through the same harness and on the same inputs.

    Parameters
    ----------
    act : str
        ``replay_run``.
    history : bytes
        The events of the cycle as one JSON array.
    cycle : Path
        The folder of the cycle.
    folder : Path
        The empty folder in which the replay is kept.

    Returns
    -------
    Answer
        ``recorded`` with the place of the replay in the cycle and the digests of its manifest and
        of its output. A replay that does not end as a complete run ends the program.
    """
    view = CycleView(history, cycle)
    _, found = view.sound_run()
    first = cast(Before, found.before)
    place = folder / _REPLAY
    manifest = repeat_ordered_run(
        place,
        view.order(first.plan),
        first,
        view.cited("request_execution", "execution_request"),
    )
    again = sound(place, record_sha256(manifest))
    content: dict[str, JsonValue] = {
        "run_manifest_sha256": record_sha256(cast(Manifest, found.manifest)),
        "replay_folder": str(PurePosixPath(place.resolve().relative_to(cycle.resolve()))),
        "replay_manifest_sha256": record_sha256(manifest),
        "replay_output_sha256": image_sha256(_output(again)),
    }
    return Answer(
        "recorded", [("replay_output", recorded(folder, "replay.json", "replay_run", content))]
    )


def _replayed(view: CycleView, first: Before) -> Path:
    """Return the folder of the newest replay when it is as it was recorded and repeats the run."""
    value = view.written("replay_run", "replay_output")
    if value is None:
        raise NoAnswerError("the run was not replayed by a program of this package")
    if value.get("run_manifest_sha256") != view.cited("finish_run", "run_manifest"):
        raise NoAnswerError("the replay repeats another run")
    where, manifest = value.get("replay_folder"), value.get("replay_manifest_sha256")
    if not isinstance(where, str):
        raise NoAnswerError("the record of the replay names no folder")
    place = view.cycle / where
    if not place.resolve().is_relative_to(view.cycle.resolve()):
        raise NoAnswerError("the replay lies outside the cycle")
    found = sound(place, digest(manifest, "replay.replay_manifest_sha256"))
    again = cast(Before, found.before)
    # The run itself and a copy of it would agree with the run, and nothing would have been repeated.
    if (again.plan, again.reads) != (planned_replay(first.plan), first.reads):
        raise NoAnswerError("the folder holds no repetition of the run")
    return place


def compare_with_experiment(act: str, history: bytes, *, cycle: Path, folder: Path) -> Answer:
    """Let the experiment of the study say whether the replay gives the same results.

    Parameters
    ----------
    act : str
        ``compare_replay``.
    history : bytes
        The events of the cycle as one JSON array.
    cycle : Path
        The folder of the cycle.
    folder : Path
        The empty folder for the record.

    Returns
    -------
    Answer
        ``reproduced`` when the experiment finds that both agree, and ``not_reproduced`` when they
        differ or when it cannot tell. The record holds everything that it answered.

    Raises
    ------
    NoAnswerError
        When the experiment has a fault or another plan than the frozen one.
    """
    view = CycleView(history, cycle)
    terms = view.terms
    run, first = view.sound_run()
    experiment = find_experiment(terms.experiment)
    again = _replayed(view, cast(Before, first.before))
    folders = [place / OUTPUT / FILES / terms.results for place in (run, again)]
    if not all(one.is_dir() for one in folders):
        raise NoAnswerError("the run or its replay left no folder with the results")
    found = examine_experiment(experiment, folders)
    if not isinstance(found, Examination):
        said = ", ".join(f"{one.code} at {one.where}" for one in found)
        raise NoAnswerError(f"the experiment has a fault: {said}")
    if found.declaration.freeze_sha256s[-1:] != (terms.plan_sha256,):
        raise NoAnswerError("the installed experiment has another plan than the frozen one")
    comparison = found.comparisons[0][1]
    content: dict[str, JsonValue] = {
        "experiment": plain(experiment),
        "plan_sha256": terms.plan_sha256,
        "first_sha256": image_sha256(folder_image(folders[0])),
        "second_sha256": image_sha256(folder_image(folders[1])),
        "result": comparison.result,
        "deciding": list(comparison.deciding),
        "reported": list(comparison.reported),
    }
    outcome = "reproduced" if comparison.result == "agrees" else "not_reproduced"
    return Answer(
        outcome, [("replay_record", recorded(folder, "compared.json", "compare_replay", content))]
    )
