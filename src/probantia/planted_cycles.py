# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — the cycles of a planted challenge given to a program that decides
"""Give a program the cycles of a planted challenge, and write down what it did with each.

A planted challenge asks whether a program that decides notices defects that it has not seen. Its
cases are cycles that wait for the act of the program, some of them with a planted defect. This
module takes the act in each of them as :mod:`probantia.advance` does in any other cycle: in a
process of its own, with the release that the freeze names, and within the bounds of the loop. The
key is never read here.

============== =============================================================================
Answer         What happened
============== =============================================================================
``accepted``   The act was taken with the outcome that lets the cycle go on.
``refused``    The act was taken with another outcome, or the program gave no answer. Nothing
               goes on in either case.
``unanswered`` The program never saw the case, and the reason is stated.
============== =============================================================================

Examples
--------
>>> PASSING["compare_replay"]
'reproduced'
"""

from __future__ import annotations

import hashlib
import io
import tarfile
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from types import MappingProxyType
from typing import IO, Literal, cast

from probantia._closed_object import array, digest, matching
from probantia._strict_json import JsonValue, StrictJsonError, canonical_bytes, parse_strict
from probantia.act_programs import ProgramError, distribution_sha256, find_program
from probantia.advance import advance
from probantia.cycle import cycle_state
from probantia.cycle_folder import CycleFolderError, read_cycle, read_whole_file
from probantia.event_json import OPAQUE_NAME
from probantia.events import EventError, Party
from probantia.roster import Performer, Roster
from probantia.state import CycleState
from probantia.steps import ActName

__all__ = ["CaseAnswer", "ChallengeAnswers", "answer_challenge", "unpack_cycle"]

#: The form of the answers, which PROBANTIA-EXPERIMENTS reads and scores.
ANSWERS_SCHEMA_ID = "probantia_experiments.planted_challenge_answers.v1"
#: The form of the set that a challenge hands over.
SET_SCHEMA_ID = "probantia_experiments.planted_challenge_set.v1"
#: The most bytes that a set may have.
MAX_SET_BYTES = 16 * 1024 * 1024
#: How long a program may take for one case.
CASE_SECONDS = 3600
#: For each act that a program decides, the outcome with which the cycle goes on.
PASSING: Mapping[ActName, str] = MappingProxyType(
    {
        "check_custody": "recorded",
        "compare_replay": "reproduced",
        "decide_admission": "admitted",
        "decide_report": "admissible",
    }
)

type Said = Literal["accepted", "refused", "unanswered"]


@dataclass(frozen=True, slots=True)
class CaseAnswer:
    """What a program did with one case, and for an unanswered one why it never saw it."""

    sha256: str
    answer: Said
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class ChallengeAnswers:
    """What a program did with every case of a set, in the order of the set."""

    set_sha256: str
    runner: str
    cases: tuple[CaseAnswer, ...]

    def as_bytes(self) -> bytes:
        """Return the answers as the canonical document that is scored."""
        answers: list[JsonValue] = [
            {"sha256": one.sha256, "answer": one.answer} for one in self.cases
        ]
        return canonical_bytes(
            {
                "schema_id": ANSWERS_SCHEMA_ID,
                "set_sha256": self.set_sha256,
                "runner": self.runner,
                "answers": answers,
            }
        )


class _UnseenError(Exception):
    """The program cannot be given the case."""


def unpack_cycle(data: bytes, folder: Path) -> None:
    """Lay the folder of a cycle from its archive.

    Parameters
    ----------
    data : bytes
        A ``tar`` archive without compression.
    folder : Path
        An empty folder. Nothing outside it is written.

    Raises
    ------
    CycleFolderError
        ``path_outside`` for a path that leads out of the folder, ``not_regular_file`` for a link or
        a device, and ``no_archive`` when the bytes are no such archive or one of its files has no
        place. What was laid before stays in the folder.
    """
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
            for member in archive:
                _lay(archive, member, folder)
    except CycleFolderError:
        raise
    except (tarfile.TarError, OSError, ValueError, RecursionError):
        # The library reads a chain of extended headers by recursion, one level for each.
        raise CycleFolderError("no_archive", "the file is no whole archive of a folder") from None


def _lay(archive: tarfile.TarFile, member: tarfile.TarInfo, folder: Path) -> None:
    """Make one folder or regular file. As nothing else is made, no path below leads outside."""
    place = PurePosixPath(member.name)
    if place.is_absolute() or ".." in place.parts:
        raise CycleFolderError("path_outside", "a path of the archive leads out of the folder")
    path = folder.joinpath(*place.parts)
    if member.type == tarfile.DIRTYPE:
        path.mkdir(exist_ok=True)
    elif member.type in (tarfile.REGTYPE, tarfile.AREGTYPE):
        with path.open("xb") as target:
            target.write(cast(IO[bytes], archive.extractfile(member)).read())
        path.chmod(0o755 if member.mode & 0o111 else 0o644)
    else:
        raise CycleFolderError("not_regular_file", "the archive holds a link or a device")


def _party(folder: Path, performer: Performer, now: str) -> Party:
    """Return for whom the act is taken in a cycle that waits for it."""
    state = cycle_state(read_cycle(folder).events, now)
    if not isinstance(state, CycleState):
        raise _UnseenError("not_legal")
    for one in state.next_acts:
        if one.act == performer.act and one.awaited:
            return one.party or performer.party
    raise _UnseenError("not_awaited")


def _taken(data: bytes, performer: Performer, clock: Callable[[], str]) -> Said:
    """Take the act of one case in a folder of its own and say what the program did."""
    with TemporaryDirectory(prefix="planted-cycle-") as place:
        folder = Path(place) / "cycle"
        folder.mkdir()
        try:
            unpack_cycle(data, folder)
            party = _party(folder, performer, clock())
            roster = Roster((replace(performer, party=party),), None, None)
            done = advance(folder, roster, clock)
        except (CycleFolderError, EventError) as error:
            raise _UnseenError(error.code) from None
    if done.taken:
        return "accepted" if done.taken[0].outcome == PASSING[performer.act] else "refused"
    if done.stopped is not None and done.stopped.code != "no_answer":
        raise _UnseenError(done.stopped.code)
    return "refused"


def _case(name: str, data: bytes, performer: Performer, clock: Callable[[], str]) -> CaseAnswer:
    """Return what became of one case."""
    try:
        return CaseAnswer(name, _taken(data, performer, clock))
    except _UnseenError as unseen:
        return CaseAnswer(name, "unanswered", str(unseen))


def _set(bundle: Path) -> tuple[str, str, tuple[str, ...]]:
    """Return the digest of the set, the release that it tests and its cases."""
    try:
        value = parse_strict(
            read_whole_file(bundle / "set.json", "the set"), max_bytes=MAX_SET_BYTES
        )
    except StrictJsonError as error:
        raise EventError(error.code, error.detail) from None
    if not isinstance(value, dict) or value.get("schema_id") != SET_SCHEMA_ID:
        raise EventError("invalid_value", f"the set is no {SET_SCHEMA_ID}")
    subject = value.get("subject")
    tested = subject.get("sha256") if isinstance(subject, dict) else None
    cases = tuple(
        digest(one, "the set.cases") for one in array(value.get("cases"), "the set.cases")
    )
    release = digest(tested, "the set.subject.sha256")
    return hashlib.sha256(canonical_bytes(value)).hexdigest(), release, cases


def answer_challenge(
    bundle: Path, act: ActName, program: str, runner: str, clock: Callable[[], str]
) -> ChallengeAnswers:
    """Let an installed program take its act in every case of a planted challenge.

    Parameters
    ----------
    bundle : Path
        The folder that was handed over, with ``set.json`` and ``cases/``. Each case is a ``tar``
        archive without compression that holds the folder of a cycle.
    act : ActName
        One of the four acts that a program decides; see :data:`PASSING`.
    program : str
        The name of the installed program.
    runner : str
        Who runs the program: at most 64 lowercase letters, digits, dots, dashes and underscores.
    clock : Callable[[], str]
        The recorder's clock, which gives whole seconds of UTC.

    Returns
    -------
    ChallengeAnswers
        The answer for each case, in the order of the set.

    Raises
    ------
    ProgramError
        ``another_release`` when the installed program is not the release that the set tests.
    CycleFolderError
        When a file of the bundle cannot be read or has other bytes than its name says.

    Notes
    -----
    Everything is checked before the program is started for the first time. A set or a name of
    another form raises :class:`~probantia.events.EventError`.
    """
    matching(runner, "runner", OPAQUE_NAME)
    set_sha256, release, names = _set(bundle)
    if distribution_sha256(find_program(program)) != release:
        raise ProgramError(
            "another_release", "the set tests another release than the installed one"
        )
    cases = {name: read_whole_file(bundle / "cases" / name, "a case") for name in names}
    if any(hashlib.sha256(data).hexdigest() != name for name, data in cases.items()):
        raise CycleFolderError("altered", "a case has other bytes than its name says")
    performer = Performer(act, program, Party(runner, None), CASE_SECONDS)
    answers = tuple(_case(name, data, performer, clock) for name, data in cases.items())
    return ChallengeAnswers(set_sha256, runner, answers)
