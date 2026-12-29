<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — tutorial: record a run
-->

# Record a run

This page takes a quarter of an hour. It writes down what a small program will read, starts the program, writes down what it left, and then shows what the check finds when somebody alters the stored run. The checks run every example on this page and compare its output.

## Prepare the program and its data

The program adds the numbers of a file. It and the numbers lie in two folders.

```pycon
>>> import subprocess
>>> import tempfile
>>> from pathlib import Path
>>> place = tempfile.TemporaryDirectory()
>>> reads = {"tools": Path(place.name, "tools"), "data": Path(place.name, "data")}
>>> for folder in reads.values():
...     folder.mkdir()
>>> program = reads["tools"] / "add"
>>> _ = program.write_text('#!/bin/sh\necho $(($(paste -sd+ "$1"))) > sum.txt\n')
>>> program.chmod(0o755)
>>> numbers = reads["data"] / "numbers"
>>> _ = numbers.write_text("19\n23\n")

```

## Say what is to run

The plan names the frozen frame, the attempt, the command with every variable that it will see, the bounds, the files that a complete run leaves, and the least that the machine must offer. It can also name the harness that starts the program; here nothing does, because the page starts it itself. The run needs one processor and 16 MiB, and it may lie on the root file system.

```pycon
>>> from probantia.run_record import Bounds, Need, Plan, Variable
>>> plan = Plan(
...     frame_sha256="f" * 64,
...     attempt_id="add-1",
...     command=(str(program), str(numbers)),
...     environment=(Variable("PATH", "/usr/bin:/bin"),),
...     bounds=Bounds(seconds=60, output_bytes=4096),
...     expected_files=("sum.txt",),
...     need=Need(1, 16 << 20, 0, root_filesystem=True),
... )

```

## Write down the start

`open_run` makes the folder of the run and stores the first document. The program may start only when the machine lacks nothing.

```pycon
>>> from probantia.run_folder import close_run, end_run, open_run
>>> run = Path(place.name, "run")
>>> before = open_run(run, plan, reads)
>>> before.shortfalls
()
>>> [(folder.name, [file.name for file in folder.image.files]) for folder in before.reads]
[('data', ['numbers']), ('tools', ['add'])]

```

## Start the program and write down its end

Starting the program is the caller's work. This page starts it directly. An experiment will start it through the harness of its own package, which also takes its network away.

```pycon
>>> variables = {one.name: one.value for one in plan.environment}
>>> ended = subprocess.run(plan.command, cwd=run / "output", env=variables)
>>> after = end_run(run, reads, "exited", ended.returncode)
>>> [(file.name, file.size) for file in after.output.files]
[('sum.txt', 3)]
>>> [(folder.name, folder.differences) for folder in after.reads]
[('data', ()), ('tools', ())]

```

## Close the run

A closed run says what the attempt used, or why that is missing. The manifest names all three documents by their digests.

```pycon
>>> from probantia.run_json import record_sha256
>>> from probantia.spend_entry import Entry, Missing
>>> unknown = (Missing("processor_time", "host-a", "not_collected"),)
>>> manifest = close_run(run, Entry("add-1", "completed", "a" * 64, (), unknown))
>>> manifest.state
'complete'
>>> kept = record_sha256(manifest)

```

The digest of the manifest belongs somewhere else than the run. In a discovery cycle the event `finish_run` cites it.

## Check the stored run

```pycon
>>> import io, json
>>> from probantia.command import main
>>> def check(*more):
...     output = io.StringIO()
...     code = main(["run", "check", str(run), *more], output=output)
...     return code, json.loads(output.getvalue())
>>> code, report = check(kept)
>>> code, report["status"], report["state"]
(0, 'sound', 'complete')

```

Somebody now writes a better result into the output.

```pycon
>>> _ = (run / "output" / "sum.txt").write_text("99\n")
>>> code, report = check(kept)
>>> code, report["status"]
(5, 'altered')
>>> [(finding["path"], finding["code"]) for finding in report["findings"]]
[('output/sum.txt', 'changed')]
>>> place.cleanup()

```

The [run reference](../api/run.md) lists every finding, and says what the check cannot see.
