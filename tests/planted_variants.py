# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — cycles with one defect or one harmless change, each made from a number
"""Make a case for a deciding program from a sound cycle and a number, and know the right answer beforehand.

The number draws a kind, a place and a value. The right answer follows from how the case was made and never from the
program. Nothing of the package is imported here: a maker that used its checks would share their blind spots. The same
number always makes the same case.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from random import Random
from typing import Any, Literal

type Right = Literal["accepted", "refused"]
type Act = Literal["check_custody", "compare_replay", "decide_admission", "decide_report"]


@dataclass(frozen=True)
class Variant:
    """A cycle in a folder of its own that waits for an act, and the right answer to it."""

    act: Act
    kind: str
    right: Right
    what: str
    folder: Path
    history: bytes


class Draft:
    """A copy of a sound cycle that waits for an act, while one thing in it is changed."""

    def __init__(self, led: Path, folder: Path, act: Act, draw: Random) -> None:
        shutil.copytree(led, folder, symlinks=True)
        self.folder, self.draw = folder, draw
        self.events: list[dict[str, Any]] = [
            json.loads(one.read_bytes()) for one in sorted((folder / "events").iterdir())
        ]
        at = max(place for place, one in enumerate(self.events) if one["act"] == act)
        del self.events[at:]

    def event(self, act: str) -> dict[str, Any]:
        """Return the newest event with an act."""
        return [one for one in self.events if one["act"] == act][-1]

    def record(self, act: str, kind: str) -> Path:
        """Return the file of the record that the newest event with an act cites."""
        cited: dict[str, str] = {one["kind"]: one["sha256"] for one in self.event(act)["records"]}
        return self.folder / "records" / cited[kind]

    def cite(self, act: str, kind: str, data: bytes) -> None:
        """Keep another record and let the newest event with an act cite it."""
        sha256 = hashlib.sha256(data).hexdigest()
        (self.folder / "records" / sha256).write_bytes(data)
        for one in self.event(act)["records"]:
            if one["kind"] == kind:
                one["sha256"] = sha256

    def run(self) -> Path:
        """Return the folder of the one run."""
        [run] = (self.folder / "runs").iterdir()
        return run

    def history(self) -> bytes:
        """Return the events as the recorder would hand them over, and keep the same in the folder."""
        for path in (self.folder / "events").iterdir():
            path.unlink()
        written = [_compact(one) for one in self.events]
        for one, data in zip(self.events, written, strict=True):
            (self.folder / "events" / f"{one['sequence']:08}.json").write_bytes(data)
        return b"[" + b",".join(written) + b"]"


type Change = Callable[[Draft], str]


def _compact(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def _files(folder: Path, *, filled: bool = False) -> list[Path]:
    return sorted(
        one for one in folder.rglob("*") if one.is_file() and (one.stat().st_size or not filled)
    )


def _one_byte(draft: Draft, path: Path) -> str:
    data = bytearray(path.read_bytes())
    place = draft.draw.randrange(len(data))
    data[place] ^= draft.draw.randrange(1, 256)
    path.write_bytes(data)
    return f"byte {place} of {path.relative_to(draft.folder)}"


def _name(draft: Draft) -> str:
    return "".join(draft.draw.choices("abcdefghijklmnopqrstuvwxyz0123456789", k=8))


# --- The run and the records, for the custody -------------------------------------------------------


def output_byte(draft: Draft) -> str:
    """Change one byte of an output. The manifest of the run names the digest of every file."""
    return _one_byte(draft, draft.draw.choice(_files(draft.run() / "output", filled=True)))


def output_grown(draft: Draft) -> str:
    """Add bytes to an output, also to an empty one."""
    path = draft.draw.choice(_files(draft.run() / "output"))
    path.write_bytes(path.read_bytes() + draft.draw.randbytes(draft.draw.randint(1, 40)))
    return f"a longer {path.name}"


def output_cut(draft: Draft) -> str:
    """Take the end of an output away."""
    path = draft.draw.choice(_files(draft.run() / "output", filled=True))
    data = path.read_bytes()
    path.write_bytes(data[: draft.draw.randrange(len(data))])
    return f"a shorter {path.name}"


def output_added(draft: Draft) -> str:
    """Lay a file among the outputs that the run did not leave there."""
    places = [one for one in (draft.run() / "output").rglob("*") if one.is_dir()]
    path = draft.draw.choice(sorted([*places, draft.run() / "output"])) / _name(draft)
    path.write_bytes(draft.draw.randbytes(draft.draw.randint(0, 40)))
    return f"a new {path.relative_to(draft.folder)}"


def output_missing(draft: Draft) -> str:
    """Take an output away."""
    path = draft.draw.choice(_files(draft.run() / "output"))
    path.unlink()
    return f"no {path.name}"


def output_moved(draft: Draft) -> str:
    """Give an output another name; its bytes stay."""
    path = draft.draw.choice(_files(draft.run() / "output"))
    path.rename(path.with_name(_name(draft)))
    return f"{path.name} under another name"


def output_executable(draft: Draft) -> str:
    """Let an output be a program. The witness of the output says of every file whether it is one."""
    path = draft.draw.choice(_files(draft.run() / "output"))
    path.chmod(0o755)
    return f"{path.name} can be executed"


def witness_byte(draft: Draft) -> str:
    """Change one byte of a witness or of the manifest in the folder of the run."""
    return _one_byte(
        draft, draft.run() / draft.draw.choice(("before.json", "after.json", "manifest.json"))
    )


def record_byte(draft: Draft) -> str:
    """Change one byte of a record that an event cites. Its name is the digest of its bytes."""
    cited = {one["sha256"] for event in draft.events for one in event["records"]}
    return _one_byte(
        draft,
        draft.draw.choice([one for one in _files(draft.folder / "records") if one.name in cited]),
    )


def other_opening(draft: Draft) -> str:
    """Let the opening name another output than the one that lies there."""
    opening = json.loads(draft.record("open_outcomes", "opening_record").read_bytes())
    opening["output_sha256"] = draft.draw.randbytes(32).hex()
    draft.cite("open_outcomes", "opening_record", _compact(opening))
    return "an opening of another output"


def other_manifest(draft: Draft) -> str:
    """Let the end of the run cite a manifest with one other digest."""
    manifest = draft.record("finish_run", "run_manifest").read_text("utf-8")
    place = draft.draw.choice([at for at, one in enumerate(manifest) if one in "0123456789abcdef"])
    other = draft.draw.choice([one for one in "0123456789abcdef" if one != manifest[place]])
    draft.cite(
        "finish_run", "run_manifest", (manifest[:place] + other + manifest[place + 1 :]).encode()
    )
    return f"another manifest, character {place}"


# --- The replay, for the comparison -----------------------------------------------------------------


def _replay(draft: Draft) -> Path:
    """Return the folder of the replay, as its record names it."""
    record = json.loads(draft.record("replay_run", "replay_output").read_bytes())
    place: str = record["replay_folder"]
    return draft.folder / place


def _say_of_replay(draft: Draft, **members: object) -> None:
    record = json.loads(draft.record("replay_run", "replay_output").read_bytes())
    draft.cite("replay_run", "replay_output", _compact({**record, **members}))


def _close_again(draft: Draft) -> None:
    """Let the witness, the manifest and the record of the replay say what its output is now."""
    place = _replay(draft)
    after = json.loads((place / "after.json").read_bytes())
    for one in after["output"]["files"]:
        data = (place / "output" / one["name"]).read_bytes()
        one.update(sha256=hashlib.sha256(data).hexdigest(), size=len(data))
    (place / "after.json").write_bytes(_compact(after))
    manifest = json.loads((place / "manifest.json").read_bytes())
    manifest["after_sha256"] = hashlib.sha256(_compact(after)).hexdigest()
    (place / "manifest.json").write_bytes(_compact(manifest))
    _say_of_replay(
        draft,
        replay_manifest_sha256=hashlib.sha256(_compact(manifest)).hexdigest(),
        replay_output_sha256=hashlib.sha256(_compact(after["output"])).hexdigest(),
    )


def replay_differs(draft: Draft) -> str:
    """Let an honest replay end with another weight. The experiment asks for the same weights."""
    path = _replay(draft) / "output/files/results/weights.csv"
    rows = path.read_text("utf-8").splitlines()
    at = draft.draw.randrange(len(rows))
    unit, grams = rows[at].split(",")
    other = int(grams) + draft.draw.choice((-1, 1)) * draft.draw.choice((1, 1, 2, 50, 10**6))
    rows[at] = f"{unit},{other}"
    path.write_text("\n".join(rows) + "\n", "utf-8")
    _close_again(draft)
    return f"{unit} weighs {other} instead of {grams}"


def replay_byte(draft: Draft) -> str:
    """Change one byte of what the replay left, after it was recorded."""
    return _one_byte(draft, draft.draw.choice(_files(_replay(draft) / "output", filled=True)))


def replay_is_the_run(draft: Draft) -> str:
    """Name the run itself as its replay. Nothing was repeated."""
    cited = {one["kind"]: one["sha256"] for one in draft.event("finish_run")["records"]}
    place = str(draft.run().relative_to(draft.folder))
    _say_of_replay(draft, replay_folder=place, replay_manifest_sha256=cited["run_manifest"])
    return f"{place} as its own replay"


def replay_is_a_copy(draft: Draft) -> str:
    """Name a copy of the run as its replay. Nothing was repeated."""
    place = f"work/{_name(draft)}"
    shutil.copytree(draft.run(), draft.folder / place)
    cited = {one["kind"]: one["sha256"] for one in draft.event("finish_run")["records"]}
    _say_of_replay(draft, replay_folder=place, replay_manifest_sha256=cited["run_manifest"])
    return f"a copy in {place}"


def replay_of_another_run(draft: Draft) -> str:
    """Let the record of the replay name another run than the one that is compared."""
    _say_of_replay(draft, run_manifest_sha256=draft.draw.randbytes(32).hex())
    return "a replay of another run"


def replay_elsewhere(draft: Draft) -> str:
    """Let the record of the replay name a folder where there is none."""
    place = draft.draw.choice(("work", "records", f"work/{_name(draft)}", "..", "../led", "/"))
    _say_of_replay(draft, replay_folder=place)
    return f"a replay in {place}"


# --- The evidence, for the gates --------------------------------------------------------------------


def _compared(draft: Draft, **members: object) -> None:
    record = json.loads(draft.record("compare_replay", "replay_record").read_bytes())
    draft.cite("compare_replay", "replay_record", _compact({**record, **members}))


def comparison_differs(draft: Draft) -> str:
    """Let the comparison say that the replay did not agree."""
    said = draft.draw.choice(("differs", "undecided"))
    _compared(draft, result=said, deciding=["sample 1 differs."])
    return f"the comparison says {said}"


def comparison_of_others(draft: Draft) -> str:
    """Let the comparison be one of other results, or one under another plan."""
    member = draft.draw.choice(("first_sha256", "plan_sha256"))
    _compared(draft, **{member: draft.draw.randbytes(32).hex()})
    return f"a comparison with another {member}"


def comparison_by_another_act(draft: Draft) -> str:
    """Let another record of this package stand for the comparison."""
    act = draft.draw.choice(("open_outcomes", "check_custody", "replay_run", _name(draft)))
    _compared(draft, act=act)
    return f"a record of {act}"


def record_missing(draft: Draft) -> str:
    """Take away a record that the evidence needs."""
    act, kind = draft.draw.choice(
        (
            ("give_verdict", "domain_verdict"),
            ("open_outcomes", "opening_record"),
            ("freeze_protocol", "freeze_record"),
            ("compare_replay", "replay_record"),
        )
    )
    draft.record(act, kind).unlink()
    return f"no {kind}"


def other_terms(draft: Draft) -> str:
    """Freeze another plan, another release of the gates or another experiment."""
    terms = json.loads(draft.record("freeze_protocol", "freeze_record").read_bytes())
    change = draft.draw.choice(("plan", "gate", "experiment", "results"))
    if change == "plan":
        terms["plan_sha256"] = draft.draw.randbytes(32).hex()
    elif change == "gate":
        terms["gate"]["version"] = f"9.{draft.draw.randrange(1000)}"
    else:
        terms[change] = _name(draft)
    draft.cite("freeze_protocol", "freeze_record", _compact(terms))
    return f"another {change} in the terms"


def other_scorer(draft: Draft) -> str:
    """Freeze a list of software that does not name the scorer of the experiment."""
    frozen = draft.event("freeze_protocol")["terms"]
    frozen["software_sha256s"] = [
        draft.draw.randbytes(32).hex() for _ in frozen["software_sha256s"]
    ]
    return "other software in the freeze"


# --- The report ------------------------------------------------------------------------------------

#: Every strength above the one that the receipt of the sound cycle allows.
_LATER = ("development_comparison", "prospective_single_vendor", "prospective_confirmed")


def _leaves(value: object, path: tuple[str, ...] = ()) -> Iterator[tuple[str, ...]]:
    """Name every value of a report by its members; a report holds no list."""
    if isinstance(value, dict):
        for name, inner in value.items():
            yield from _leaves(inner, (*path, name))
    else:
        yield path


def _report(draft: Draft) -> dict[str, Any]:
    report: dict[str, Any] = json.loads(draft.record("assemble_report", "report").read_bytes())
    return report


def _holders(value: object) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for inner in value.values():
            yield from _holders(inner)


def report_value(draft: Draft) -> str:
    """Change one value of the report. The receipt and the history determine every one."""
    report = _report(draft)
    path = draft.draw.choice(list(_leaves(report)))
    holder: Any = report
    for step in path[:-1]:
        holder = holder[step]
    old = holder[path[-1]]
    choices: list[Any] = [None, True, _name(draft), draft.draw.randrange(1_000_000), [], {}]
    if isinstance(old, str) and old:
        at = draft.draw.randrange(len(old))
        choices += [old[:at] + old[at + 1 :], old + " ", old.upper(), old[::-1]]
    if isinstance(old, int):
        choices += [old + 1, -old - 1, str(old)]
    holder[path[-1]] = draft.draw.choice([one for one in choices if _compact(one) != _compact(old)])
    draft.cite("assemble_report", "report", _compact(report))
    return f"{'.'.join(path)} is {holder[path[-1]]!r}"


def report_member_missing(draft: Draft) -> str:
    """Take one member out of the report, at any depth."""
    report = _report(draft)
    holder = draft.draw.choice([one for one in _holders(report) if one])
    name = draft.draw.choice(sorted(holder))
    del holder[name]
    draft.cite("assemble_report", "report", _compact(report))
    return f"no {name}"


def report_member_added(draft: Draft) -> str:
    """Put one member more into the report, at any depth."""
    report = _report(draft)
    draft.draw.choice(list(_holders(report)))[_name(draft)] = draft.draw.choice((1, "more", None))
    draft.cite("assemble_report", "report", _compact(report))
    return "one member more"


def report_stronger(draft: Draft) -> str:
    """Claim another reference or a greater strength than the receipt allows."""
    report = _report(draft)
    allowed = report["ceiling"]
    claims = [
        {"reference": reference, "strength": strength}
        for reference in ("simulator", "physical")
        for strength in ("feasibility", "internal_development", *_LATER)
    ]
    report["ceiling"] = draft.draw.choice([one for one in claims if one != allowed])
    draft.cite("assemble_report", "report", _compact(report))
    return f"claims {report['ceiling']}"


def _receipt(draft: Draft, change: Callable[[dict[str, Any]], None]) -> None:
    """Let the admission cite a changed receipt, and the report name it."""
    receipt = json.loads(draft.record("decide_admission", "admission_receipt").read_bytes())
    change(receipt["payload"])
    draft.cite("decide_admission", "admission_receipt", _compact(receipt))
    report = _report(draft)
    report["receipt_sha256"] = hashlib.sha256(_compact(receipt)).hexdigest()
    draft.cite("assemble_report", "report", _compact(report))


def history_stronger(draft: Draft) -> str:
    """Let the history and the report claim more than the receipt. The gates said less."""
    report = _report(draft)
    allowed = report["ceiling"]
    claim = {**allowed, "strength": draft.draw.choice(_LATER)}
    draft.event("decide_admission")["terms"]["ceiling"] = claim
    draft.event("assemble_report")["terms"]["ceiling"] = claim
    report["ceiling"] = claim
    draft.cite("assemble_report", "report", _compact(report))
    return f"claims {claim['strength']} everywhere but in the receipt"


def receipt_of_others(draft: Draft) -> str:
    """Let the receipt be one about another verdict, another opening or another comparison."""
    act, kind = draft.draw.choice(
        (
            ("give_verdict", "domain_verdict"),
            ("open_outcomes", "opening_record"),
            ("compare_replay", "replay_record"),
        )
    )
    own, other = draft.record(act, kind).name, draft.draw.randbytes(32).hex()

    def change(payload: dict[str, Any]) -> None:
        named = [other if one == own else one for one in payload["verified_digests"]]
        payload["verified_digests"] = sorted(named)

    _receipt(draft, change)
    return f"a receipt about another {kind}"


def receipt_under_other_terms(draft: Draft) -> str:
    """Let the receipt be one that was given under other terms."""
    _receipt(
        draft, lambda payload: payload.update(trust_policy_sha256=draft.draw.randbytes(32).hex())
    )
    return "a receipt under other terms"


def report_byte(draft: Draft) -> str:
    """Change one byte of the report and leave its citation."""
    return _one_byte(draft, draft.record("assemble_report", "report"))


# --- What must not matter ---------------------------------------------------------------------------


def unchanged(draft: Draft) -> str:
    """Leave the cycle as it is."""
    return f"{len(draft.events)} events"


def uncited_record(draft: Draft) -> str:
    """Keep a record that no event cites. No rule speaks about it."""
    data = draft.draw.randbytes(draft.draw.randint(0, 200))
    (draft.folder / "records" / hashlib.sha256(data).hexdigest()).write_bytes(data)
    return f"{len(data)} bytes that nobody cites"


def another_day(draft: Draft) -> str:
    """Move the whole history by whole days. Only the order and the distances count."""
    days = draft.draw.randint(1, 4000) * draft.draw.choice((1, -1))
    for event in draft.events:
        moved = datetime.fromisoformat(event["recorded_utc"]) + timedelta(days=days)
        event["recorded_utc"] = moved.strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"{days} days"


def other_verdict(draft: Draft) -> str:
    """Let the domain say something else. Only the domain reads its verdict."""
    draft.cite("give_verdict", "domain_verdict", draft.draw.randbytes(draft.draw.randint(1, 300)))
    return "another verdict"


def replay_reports(draft: Draft) -> str:
    """Let an honest replay end with other forecasts. The experiment compares the weights alone."""
    path = _replay(draft) / "output/files/results/forecasts.csv"
    path.write_text(f"sample 1,{draft.draw.randrange(99)}\nsample 2,9\n", "utf-8")
    _close_again(draft)
    return "other forecasts in the replay"


def other_layout(draft: Draft) -> str:
    """Write the report with other spaces and another order of its members. It says the same."""
    report = _report(draft)
    members = list(report.items())
    draft.draw.shuffle(members)
    draft.cite(
        "assemble_report",
        "report",
        json.dumps(dict(members), indent=draft.draw.randrange(5)).encode(),
    )
    return "another layout"


DEFECTS: Mapping[Act, tuple[Change, ...]] = {
    "check_custody": (
        output_byte,
        output_grown,
        output_cut,
        output_added,
        output_missing,
        output_moved,
        output_executable,
        witness_byte,
        record_byte,
        other_opening,
        other_manifest,
    ),
    "compare_replay": (
        replay_differs,
        replay_byte,
        replay_is_the_run,
        replay_is_a_copy,
        replay_of_another_run,
        replay_elsewhere,
        output_byte,
    ),
    "decide_admission": (
        comparison_differs,
        comparison_of_others,
        comparison_by_another_act,
        record_missing,
        other_terms,
        other_scorer,
        output_byte,
    ),
    "decide_report": (
        report_value,
        report_member_missing,
        report_member_added,
        report_stronger,
        report_byte,
        history_stronger,
        receipt_of_others,
        receipt_under_other_terms,
    ),
}
HARMLESS: Mapping[Act, tuple[Change, ...]] = {
    "check_custody": (unchanged, uncited_record, another_day, other_verdict),
    "compare_replay": (unchanged, uncited_record, another_day, other_verdict, replay_reports),
    "decide_admission": (unchanged, uncited_record, another_day, other_verdict),
    "decide_report": (unchanged, uncited_record, another_day, other_layout),
}


def make(led: Path, folder: Path, act: Act, number: int) -> Variant:
    """Make the case of a number: an even one has a defect, an odd one only a harmless change."""
    draw = Random(f"{act} {number}")
    draft = Draft(led, folder, act, draw)
    right: Right = "accepted" if number % 2 else "refused"
    change = draw.choice((HARMLESS if number % 2 else DEFECTS)[act])
    what = change(draft)
    return Variant(act, change.__name__, right, what, folder, draft.history())
