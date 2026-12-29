<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — tutorial: start a run
-->

# Start a run

This page takes a quarter of an hour. It orders a run of a small program, starts it through a harness when the events of a cycle allow it, and gives the records of the run back to the cycle. The checks run every example on this page and compare its output.

## Install a harness

A harness is the part of an installed package that starts a program and holds it to its bounds. Its package names it in its metadata, in the entry point group `probantia.harnesses`. This page writes a small package into a folder of its own, as an installer would. Its harness only waits for the program. A harness for an experiment also takes the network away and measures the output.

```pycon
>>> import os
>>> import sys
>>> import tempfile
>>> from pathlib import Path
>>> place = tempfile.TemporaryDirectory()
>>> site = Path(place.name, "site")
>>> metadata = site / "steps-1.0.dist-info"
>>> metadata.mkdir(parents=True)
>>> _ = (site / "steps.py").write_text('''
... import subprocess
... from types import SimpleNamespace
...
... def start(frame, frame_sha256, command, *, folder, seconds, output_bytes, environment, release):
...     ended = subprocess.run(command, cwd=folder, env=environment, capture_output=True)
...     return SimpleNamespace(
...         ending="exited", code=ended.returncode, stdout=ended.stdout, stderr=ended.stderr
...     )
... ''')
>>> _ = (metadata / "METADATA").write_text("Metadata-Version: 2.4\nName: steps\nVersion: 1.0\n")
>>> _ = (metadata / "entry_points.txt").write_text("[probantia.harnesses]\nplain-step = steps:start\n")

```

This process and those that it starts have to find the folder.

```pycon
>>> paths_before = os.environ.get("PYTHONPATH")
>>> sys.path.insert(0, str(site))
>>> os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, sys.path))

```

The command lists what is installed. It reads the metadata and loads none of the packages.

```pycon
>>> import io
>>> import json
>>> from probantia.command import main
>>> def probantia(*arguments):
...     output = io.StringIO()
...     code = main(["run", *map(str, arguments)], output=output)
...     return code, json.loads(output.getvalue())
>>> code, report = probantia("harnesses")
>>> [one for one in report["harnesses"] if one["package"] == "steps"]
[{'name': 'plain-step', 'package': 'steps', 'target': 'steps:start', 'version': '1.0'}]

```

## Write the order

The program adds the numbers of a file. It, the numbers and the frozen frame lie in three folders.

```pycon
>>> reads = {name: Path(place.name, name) for name in ("data", "protocol", "tools")}
>>> for folder in reads.values():
...     folder.mkdir()
>>> program = reads["tools"] / "add"
>>> _ = program.write_text('#!/bin/sh\necho $(($(paste -sd+ "$1"))) > sum.txt\n')
>>> program.chmod(0o755)
>>> _ = (reads["data"] / "numbers").write_text("19\n23\n")
>>> _ = (reads["protocol"] / "frame.json").write_text('{"question": "what is the sum?"}\n')

```

The order says what is to be started and where everything lies. It names every folder that the program reads. A folder that it leaves out is not in the record of the run.

```pycon
>>> order = Path(place.name, "order.json")
>>> _ = order.write_text(json.dumps({
...     "schema_id": "probantia.run_order.v1",
...     "attempt_id": "add-1",
...     "command": [str(program), str(reads["data"] / "numbers")],
...     "environment": [{"name": "PATH", "value": "/usr/bin:/bin"}],
...     "bounds": {"seconds": 600, "output_bytes": 4096},
...     "expected_files": ["sum.txt"],
...     "need": {"processors": 1, "memory_bytes": 16777216, "free_bytes": 0, "root_filesystem": True},
...     "harness": "plain-step",
...     "host": "host-a",
...     "reads": [{"name": name, "path": str(path)} for name, path in reads.items()],
...     "frame": {"folder": "protocol", "path": "frame.json"},
...     "release": None,
... }))

```

## Bring the cycle to the start

Nothing starts without a cycle that waits for it. In real use each event comes from the party that acted. Here `synthetic_event` makes them up, as in the [cycle tutorial](follow-a-cycle.md). Only the digest of the frame is that of the file above.

```pycon
>>> import hashlib
>>> from dataclasses import replace
>>> from datetime import UTC, datetime
>>> from probantia.event_json import write_events
>>> from probantia.events import Citation
>>> from probantia.synthetic import synthetic_event
>>> frame = hashlib.sha256((reads["protocol"] / "frame.json").read_bytes()).hexdigest()
>>> events, history = Path(place.name, "events.json"), []
>>> def record(act, outcome, **changes):
...     event = synthetic_event(history, act, outcome, datetime.now(UTC))
...     history.append(replace(event, **changes))
...     _ = events.write_bytes(write_events(history))
>>> record("propose_hypothesis", "recorded")
>>> record("draft_frame", "recorded", frame_sha256=frame, records=(Citation("frame", frame),))
>>> record("domain_review", "clear")
>>> record("second_vendor_review", "clear")
>>> record("freeze_protocol", "given")
>>> record("register_forecasts", "recorded")
>>> record("request_execution", "recorded")
>>> record("decide_request", "accepted")
>>> record("request_compute", "recorded")
>>> record("grant_compute", "given")

```

## Open the run

`open` stores the first document of the run: the plan, the images of the three folders and what the machine offers. It starts nothing. Its report holds the event that has to be recorded now.

```pycon
>>> run = Path(place.name, "run")
>>> code, report = probantia("open", order, events, run)
>>> code, report["status"]
(0, 'opened')
>>> opened = report["event"]
>>> opened["act"], opened["outcome"], [one["kind"] for one in opened["records"]]
('start_run', 'recorded', ['pre_execution_witness'])

```

As long as the start is not on record, the program cannot be started.

```pycon
>>> probantia("start", order, events, run)
(2, {'code': 'not_awaited', 'detail': 'the cycle does not wait for finish_run', 'status': 'refused'})

```

## Start it

Whoever keeps the events records the start. Then `start` compares the machine, the harness and the folders with the first document, starts the program and waits for its end.

```pycon
>>> def take(event):
...     cited = tuple(Citation(one["kind"], one["sha256"]) for one in event["records"])
...     record(event["act"], event["outcome"], records=cited)
>>> take(opened)
>>> code, report = probantia("start", order, events, run)
>>> code, report["status"], report["run"]["end"]["ending"], report["run"]["end"]["code"]
(0, 'complete', 'exited', 0)
>>> (run / "output" / "files" / "sum.txt").read_text()
'42\n'
>>> sorted(path.name for path in (run / "output").iterdir())
['files', 'stderr', 'stdout']

```

The files of the program lie in `files`, beside what it wrote to its two outputs. A run is started once:

```pycon
>>> code, report["event"]["act"], [one["kind"] for one in report["event"]["records"]]
(0, 'finish_run', ['final_image_witness', 'run_manifest', 'spend_entry'])
>>> probantia("start", order, events, run)[1]["code"]
'already_started'

```

## Give the end back to the cycle

The event of the end cites the three documents. With it, the cycle goes on, and the digest of the manifest is kept outside the run.

```pycon
>>> from probantia.cycle import cycle_state
>>> take(report["event"])
>>> now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
>>> state = cycle_state(history, now)
>>> [act.act for act in state.next_acts if act.awaited]
['open_outcomes']
>>> [kept] = [one["sha256"] for one in report["event"]["records"] if one["kind"] == "run_manifest"]
>>> code, report = probantia("check", run, kept)
>>> code, report["status"]
(0, 'sound')

```

When the launcher itself is ended, the run stays open. `probantia run close ORDER EVENTS FOLDER` then closes it, as soon as the harness is gone. What nobody saw is written down as `unobserved`, and what the attempt used as not collected.

```pycon
>>> sys.path.remove(str(site))
>>> _ = os.environ.pop("PYTHONPATH")
>>> if paths_before is not None:
...     os.environ["PYTHONPATH"] = paths_before
>>> place.cleanup()

```

The [run reference](../api/run.md) lists every member of an order and every refusal, and says what the launcher does not see.
