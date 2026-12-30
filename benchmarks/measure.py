# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — time the package's functions beside the standard library
"""Time the strict JSON reader, the canonical writer, the account of a ledger, the state of a cycle and a witness of a run.

Every row is one operation on one fixed document, done by the package or by the standard library's plain work on the same
bytes. The two are not equivalent: the strict reader also refuses duplicate names, fractions, unpaired surrogates and
deep nesting, and the canonical writer orders names by UTF-16 code unit. The account of a ledger also holds every field
to its rules and keeps each gap, where the standard library only adds up the costs. The state of a cycle applies every
rule to every event, where the standard library only counts them. The reader of a witness holds each path of an image to its
rules and compares the bytes with the one form, where the standard library only reads them. The reader of a
draft holds every member to its rules and finds what is named twice, where the standard library only reads it. The pair shows what those checks cost; it is no
comparison of products.

The report records the command, the processors the process may use, the load, the frequency governor, the hardware and the
versions. It states ``isolated: false``: neither a hosted runner nor a shared workstation keeps other work away. A
figure from one report is valid for that report only.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from command_runner import ChildUnavailableError, run_child
from probantia import __version__
from probantia._strict_json import JsonValue, canonical_bytes, parse_strict
from probantia.cycle import cycle_state
from probantia.event_json import read_events, write_events
from probantia.events import Citation, Event
from probantia.folder_image import FolderImage, ImageFile
from probantia.run_json import parse_before, record_bytes
from probantia.run_record import Before, Bounds, Host, Need, Plan, ReadFolder
from probantia.spend import account
from probantia.spend_entry import Entry, Interval, Measurement
from probantia.spend_ledger import Attempt, Component, Ledger
from probantia.spend_record import ledger_bytes, parse_ledger
from probantia.state import CycleState
from probantia.synthetic import synthetic_event
from probantia.update_json import parse_draft

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "json-timing-report.v1"
#: The number of records in each document, of attempts in each ledger, of events in each history, of files in each witness and
#: of effects in each draft.
RECORDS = (1, 16, 256)
MAX_BYTES = 1 << 20
CPU_INFORMATION = Path("/proc/cpuinfo")
GOVERNOR = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")


@dataclass(frozen=True)
class Operation:
    """One timed call.

    Parameters
    ----------
    name : str
        What the call does: ``read``, ``write``, ``account``, ``state`` or ``witness``.
    implementation : str
        ``package`` or ``standard library``.
    document_bytes : int
        The size of the document in its canonical form.
    call : collections.abc.Callable
        The call without arguments; its result is discarded.
    """

    name: str
    implementation: str
    document_bytes: int
    call: Callable[[], object]


def document(records: int) -> JsonValue:
    """Return a fixed document of plain records, the same on every machine.

    Parameters
    ----------
    records : int
        The number of records.

    Returns
    -------
    JsonValue
        An object with a list of records of names, integers, flags and short text.
    """
    return {
        "records": [
            {
                "index": index,
                "name": f"record-{index:05d}",
                "signed": index % 3 == 0,
                "note": "measured at 20 °C",
                "parents": [index - 1, index - 2] if index > 1 else None,
            }
            for index in range(records)
        ]
    }


def ledger(attempts: int) -> bytes:
    """Return the canonical bytes of a ledger, the same on every machine.

    Parameters
    ----------
    attempts : int
        The number of attempts, each with one cost.

    Returns
    -------
    bytes
        A valid ledger in which every total is complete.
    """
    hour = Interval("2026-01-01T00:00:00Z", "2026-01-01T01:00:00Z")
    roster = tuple(Attempt(f"run-{index:05d}", "completed") for index in range(attempts))
    entries = tuple(
        Entry(
            attempt.attempt_id,
            attempt.terminal_state,
            "0" * 64,
            (Measurement("cost", "invoice", Decimal(f"{index}.25"), "EUR", "invoice_line", hour),),
            (),
        )
        for index, attempt in enumerate(roster)
    )
    return ledger_bytes(Ledger("0" * 64, (Component("cost", "money", "EUR"),), roster, entries))


def history(events: int) -> bytes:
    """Return the canonical bytes of a legal history, the same on every machine.

    Parameters
    ----------
    events : int
        The number of events: one hypothesis, then one new draft of the frame each hour.

    Returns
    -------
    bytes
        The events of one cycle, none of which is refused.
    """
    start = datetime(2026, 1, 1, tzinfo=UTC)
    first = synthetic_event((), "propose_hypothesis", "recorded", start)
    draft = synthetic_event((first,), "draft_frame", "recorded", start + timedelta(hours=1))

    def later(place: int) -> Event:
        frame = f"{place:064x}"
        return replace(
            draft,
            sequence=place,
            recorded_utc=(start + timedelta(hours=place)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            frame_sha256=frame,
            records=(Citation("frame", frame),),
        )

    return write_events((first, *map(later, range(2, events + 1))))


def witness(files: int) -> bytes:
    """Return the bytes of a first witness of a run, the same on every machine.

    Parameters
    ----------
    files : int
        The number of files in the image of the one folder that the program reads.

    Returns
    -------
    bytes
        A valid document of a machine that suffices.
    """
    image = FolderImage(
        ("data",),
        tuple(ImageFile(f"data/{at:05d}", at, f"{at:064x}", False) for at in range(files)),
    )
    plan = Plan("0" * 64, "run-1", ("/bin/true",), (), Bounds(60, 0), (), Need(1, 1, 1, True))
    host = Host("x86_64", "6.8.0", 1, 1, 1, root_filesystem=True)
    return record_bytes(
        Before("2026-01-01T00:00:00Z", plan, (ReadFolder("data", image),), host, ())
    )


def draft(effects: int) -> bytes:
    """Return the canonical bytes of the draft of a proposal, the same on every machine.

    Parameters
    ----------
    effects : int
        The number of expected effects, each with one receipt and one held coordinate.

    Returns
    -------
    bytes
        A valid draft.
    """
    expected: list[JsonValue] = [
        {
            "quantity": f"quantity-{at:05d}",
            "statement": "It rises.",
            "claimed_reference": "simulator",
            "claimed_strength": "feasibility",
            "receipt_sha256s": [f"{at:064x}"],
            "estimand": {
                "target": "coupling",
                "unit": "1/s",
                "nuisance_coordinates": ["noise"],
                "fixed_coordinates": [{"name": "field", "value": "2 T"}],
            },
        }
        for at in range(effects)
    ]
    producer: JsonValue = {
        "producer_distribution": "example",
        "producer_version": "1.0.0",
        "producer_commit_sha": "0" * 40,
        "author_role_id": "role-author",
        "schema_id": "probantia_admission.record_identity.v1",
    }
    return canonical_bytes(
        {
            "schema_id": "probantia.model_update.v1",
            "record": "draft",
            "artifact_identity": producer,
            "anchor_reference": None,
            "model": "transport",
            "model_version": "1",
            "validity_window_change": "None.",
            "effects": expected,
        }
    )


def _draft_rows(data: bytes) -> list[Operation]:
    def read_draft() -> object:
        return len(parse_draft(data).effects)

    def read_standard() -> object:
        return len(json.loads(data)["effects"])

    return [
        Operation("draft", "package", len(data), read_draft),
        Operation("draft", "standard library", len(data), read_standard),
    ]


def _witness_rows(data: bytes) -> list[Operation]:
    def read_witness() -> object:
        return len(parse_before(data).reads[0].image.files)

    def read_standard() -> object:
        return len(json.loads(data)["reads"][0]["image"]["files"])

    return [
        Operation("witness", "package", len(data), read_witness),
        Operation("witness", "standard library", len(data), read_standard),
    ]


def operations() -> list[Operation]:
    """Return every timed call: both implementations of each operation for each document.

    Returns
    -------
    list of Operation
        The calls in their fixed order.
    """
    rows: list[Operation] = []
    for records in RECORDS:
        value = document(records)
        data = canonical_bytes(value)
        spent = ledger(records)
        told = history(records)

        def read(data: bytes = data) -> object:
            return parse_strict(data, max_bytes=MAX_BYTES)

        def read_standard(data: bytes = data) -> object:
            return json.loads(data)

        def write(value: JsonValue = value) -> object:
            return canonical_bytes(value)

        def write_standard(value: JsonValue = value) -> object:
            text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            return text.encode("utf-8")

        def add(spent: bytes = spent) -> object:
            return account(parse_ledger(spent)).totals[0].quantity

        def add_standard(spent: bytes = spent) -> object:
            entries = json.loads(spent)["entries"]
            return sum(Decimal(item["quantity"]) for one in entries for item in one["measured"])

        def state(told: bytes = told) -> object:
            events = read_events(told)
            answer = cycle_state(events, events[-1].recorded_utc)
            return len(answer.meanings) if isinstance(answer, CycleState) else answer

        def state_standard(told: bytes = told) -> object:
            return len(json.loads(told))

        rows += [
            Operation("read", "package", len(data), read),
            Operation("read", "standard library", len(data), read_standard),
            Operation("write", "package", len(data), write),
            Operation("write", "standard library", len(data), write_standard),
            Operation("account", "package", len(spent), add),
            Operation("account", "standard library", len(spent), add_standard),
            Operation("state", "package", len(told), state),
            Operation("state", "standard library", len(told), state_standard),
            *_witness_rows(witness(records)),
            *_draft_rows(draft(records)),
        ]
    return rows


def summary(rounds: Sequence[Sequence[int]]) -> dict[str, object]:
    """Summarise the samples of one operation.

    Parameters
    ----------
    rounds : collections.abc.Sequence of sequences of int
        The nanoseconds of each call, by round; at least two rounds of the same size.

    Returns
    -------
    dict
        The minimum, the median, the 95th and 99th percentiles, the mean and the maximum in
        nanoseconds, the calls per second at the mean, and the median of every round, which shows
        how steady the machine was. The mean carries its standard uncertainty, evaluated from the
        spread of the round means as JCGM 100:2008 describes for a type A evaluation.
    """
    samples = [sample for one in rounds for sample in one]
    cuts = statistics.quantiles(samples, n=100, method="inclusive")
    mean = statistics.fmean(samples)
    uncertainty = statistics.stdev(statistics.fmean(one) for one in rounds) / len(rounds) ** 0.5
    return {
        "minimum_ns": min(samples),
        "p50_ns": round(cuts[49]),
        "p95_ns": round(cuts[94]),
        "p99_ns": round(cuts[98]),
        "mean_ns": round(mean),
        "mean_standard_uncertainty_ns": round(uncertainty, 1),
        "maximum_ns": max(samples),
        "calls_per_second": round(1e9 / mean, 1),
        "round_p50_ns": [round(statistics.median(one)) for one in rounds],
    }


def measure(operation: Operation, *, warm_up: int, samples: int, rounds: int) -> dict[str, object]:
    """Time one operation: discard the first calls of every round, then keep each call's time.

    Parameters
    ----------
    operation : Operation
        The call to time.
    warm_up : int
        Calls at the start of a round that are not kept.
    samples : int
        Calls of a round that are kept.
    rounds : int
        How often the whole is repeated.

    Returns
    -------
    dict
        The operation's identity and its summary.
    """
    kept: list[list[int]] = []
    clock = time.perf_counter_ns
    for _ in range(rounds):
        for _ in range(warm_up):
            operation.call()
        times: list[int] = []
        for _ in range(samples):
            start = clock()
            operation.call()
            times.append(clock() - start)
        kept.append(times)
    return {
        "operation": operation.name,
        "implementation": operation.implementation,
        "document_bytes": operation.document_bytes,
        **summary(kept),
    }


def first_value(path: Path, name: str | None = None) -> str | None:
    """Return the first line of a system file, or the first value of a named field in it.

    Parameters
    ----------
    path : pathlib.Path
        The file, for example ``/proc/cpuinfo``.
    name : str, optional
        The field before the colon; the whole first line when omitted.

    Returns
    -------
    str or None
        The text, or None when this machine has no such file or field.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    if name is None:
        return lines[0] if lines else None
    values = [
        value.strip()
        for key, _, value in (line.partition(":") for line in lines)
        if key.strip() == name
    ]
    return values[0] if values else None


def _git(root: Path, *arguments: str) -> bytes | None:
    """Return what Git answers, or None when it gives no answer."""
    try:
        code, output = run_child(("/usr/bin/git", *arguments), cwd=root, timeout=60)
    except ChildUnavailableError:
        return None
    return output.strip() if code == 0 else None


def revision(root: Path) -> dict[str, object]:
    """Return the measured commit and whether tracked files differ from it.

    Parameters
    ----------
    root : pathlib.Path
        The checkout.

    Returns
    -------
    dict
        ``commit`` and ``modified``; None for what Git does not answer, so both outside a checkout.
    """
    head = _git(root, "rev-parse", "HEAD")
    if head is None:
        return {"commit": None, "modified": None}
    changes = _git(root, "status", "--porcelain", "--untracked-files=no")
    return {"commit": head.decode("ascii"), "modified": None if changes is None else bool(changes)}


def report(command: Sequence[str], *, warm_up: int, samples: int, rounds: int) -> dict[str, object]:
    """Measure every operation and return the complete report.

    Parameters
    ----------
    command : collections.abc.Sequence of str
        The command that asked for the report.
    warm_up : int
        Calls at the start of a round that are not kept.
    samples : int
        Calls of a round that are kept.
    rounds : int
        How often each operation is repeated.

    Returns
    -------
    dict
        The report: its origin, the machine, the settings and one row per operation and
        implementation.
    """
    before = os.getloadavg()
    rows = [measure(row, warm_up=warm_up, samples=samples, rounds=rounds) for row in operations()]
    return {
        "schema": SCHEMA,
        "command": list(command),
        "package_version": __version__,
        **revision(ROOT),
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": {
            "cpu_model": first_value(CPU_INFORMATION, "model name"),
            "architecture": platform.machine(),
            "platform": platform.platform(),
            "python": f"{platform.python_implementation()} {platform.python_version()}",
            "processors": sorted(os.sched_getaffinity(0)),
            "governor": first_value(GOVERNOR),
            "load_before": list(before),
            "load_after": list(os.getloadavg()),
            "isolated": False,
        },
        "settings": {"warm_up": warm_up, "samples": samples, "rounds": rounds},
        "rows": rows,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Measure and write one report.

    Parameters
    ----------
    argv : collections.abc.Sequence of str, optional
        The arguments; the process arguments when omitted.

    Returns
    -------
    int
        Zero once the report is written. The process ends with 2 for arguments that are refused and
        with 3 for a report that cannot be written.
    """
    parser = argparse.ArgumentParser(description="Time the package beside the standard library.")
    parser.add_argument("--output", type=Path, required=True, help="the report to write")
    parser.add_argument("--warm-up", type=int, default=50, help="calls not kept per round")
    parser.add_argument("--samples", type=int, default=400, help="calls kept per round")
    parser.add_argument("--rounds", type=int, default=5, help="repetitions of the whole")
    arguments = list(sys.argv[1:] if argv is None else argv)
    chosen = parser.parse_args(arguments)
    if chosen.warm_up < 0 or min(chosen.samples, chosen.rounds) < 2:
        parser.error("at least two samples, two rounds and no negative count")
    result = report(
        ["benchmarks/measure.py", *arguments],
        warm_up=chosen.warm_up,
        samples=chosen.samples,
        rounds=chosen.rounds,
    )
    try:
        chosen.output.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    except OSError:
        parser.exit(3, f"{parser.prog}: the report cannot be written\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
