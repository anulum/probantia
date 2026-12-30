<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — experiment tutorial
-->

# Ask an experiment

This page takes ten minutes. It puts a small package with an experiment into a folder, finds it, asks it about files and compares a replay with the run. The checks run every example on this page and compare its output.

## Put a package into a folder

The experiment forecasts the weight of two samples. Its adapter says whether it accepts a folder, what became of each sample, and whether two folders agree.

```pycon
>>> import tempfile
>>> from pathlib import Path
>>> folder = tempfile.TemporaryDirectory()
>>> site = Path(folder.name) / "site"
>>> site.mkdir()
>>> _ = (site / "sample_weights.py").write_text('''
... from probantia_admission.adapter import (
...     Comparison, Declaration, Inspection, Outcome, PlannedUnit, UnitState
... )
...
... def weights(bundle):
...     rows = (bundle.folder / "weights.csv").read_text().splitlines()
...     return dict(row.split(",") for row in rows)
...
... class SampleWeights:
...     declaration = Declaration(
...         name="sample weights",
...         freeze_sha256s=("1" * 64,),
...         units=(PlannedUnit("s1", None), PlannedUnit("s2", None)),
...         refusal_grounds=("no_weights",),
...         outcome_words=("supported", "not_supported"),
...         decided_by="experiment",
...         scorer_sha256="2" * 64,
...     )
...
...     def inspect(self, bundle):
...         if "weights.csv" not in bundle.files:
...             return Inspection("no_weights", ())
...         found = weights(bundle)
...         return Inspection(None, tuple(
...             UnitState(name, "scored", None) if name in found
...             else UnitState(name, "missing", "It was not weighed.")
...             for name in ("s1", "s2")
...         ))
...
...     def outcome(self, bundle):
...         if self.inspect(bundle).ground:
...             return None
...         misses = [abs(int(grams) - 5) for grams in weights(bundle).values()]
...         word = "supported" if max(misses) <= 1 else "not_supported"
...         return Outcome(word, misses.count(0), "experiment")
...
...     def compare(self, first, second):
...         one, two = weights(first), weights(second)
...         differing = tuple(name for name in one if one[name] != two.get(name))
...         return Comparison("differs" if differing else "agrees", differing, ())
... ''', encoding="utf-8")

```

An installer such as `pip` writes the metadata of a package beside its code. Here two files do it, so that nothing has to be installed. The second one names the experiment.

```pycon
>>> metadata = site / "sample_weights-1.0.dist-info"
>>> metadata.mkdir()
>>> _ = (metadata / "METADATA").write_text(
...     "Metadata-Version: 2.4\nName: sample-weights\nVersion: 1.0\n"
... )
>>> _ = (metadata / "entry_points.txt").write_text(
...     "[probantia.experiments]\nsample-weights = sample_weights:SampleWeights\n"
... )
>>> import sys
>>> sys.path.insert(0, str(site))

```

## Find it

`find_experiment` reads only the metadata. The module of the experiment has not been loaded yet.

```pycon
>>> from probantia.experiments import find_experiment
>>> find_experiment("sample-weights").package
'sample-weights'
>>> "sample_weights" in sys.modules
False

```

## Ask it about a run

A run left the weight of both samples. The function `ask` below runs the command `probantia experiment` and returns its exit code and its report.

```pycon
>>> import io
>>> import json
>>> from probantia.command import main
>>> def ask(*arguments):
...     printed = io.StringIO()
...     code = main(["experiment", *arguments], output=printed)
...     return code, json.loads(printed.getvalue())
>>> def run(name, text):
...     place = Path(folder.name) / name
...     place.mkdir()
...     _ = (place / "weights.csv").write_text(text, encoding="utf-8")
...     return str(place)
>>> first = run("run", "s1,5\ns2,6\n")
>>> code, report = ask("ask", "sample-weights", first)
>>> code, report["status"], report["outcome"]["word"]
(0, 'accepted', 'supported')
>>> report["counts"]["enrolled"], report["counts"]["paired"], report["counts"]["scored_zero"]
(2, 2, 1)

```

The report names every file by its digest, so it is clear which bytes the answer is about.

```pycon
>>> [(file["name"], file["sha256"][:12]) for file in report["files"]]
[('weights.csv', 'e7bc0f0a7c30')]

```

## Compare a replay

Somebody repeated the weighing and got another number for the second sample. The command exits 5, and the experiment says what differs.

```pycon
>>> code, report = ask("compare", "sample-weights", first, run("replay", "s1,5\ns2,7\n"))
>>> code, report["status"], report["comparison"]["deciding"]
(5, 'differs', ['s2'])

```

## See a fault

The experiment refuses a folder without weights when it is asked about that folder alone. Its comparison forgets that case and breaks. The command does not take that for an answer: it exits 2 and names the fault.

```pycon
>>> empty = Path(folder.name) / "empty"
>>> empty.mkdir()
>>> code, report = ask("ask", "sample-weights", str(empty))
>>> code, report["status"]
(2, 'faulty')
>>> report["faults"]
[{'code': 'raised', 'detail': 'FileNotFoundError', 'where': 'compare(0, 0)'}]
>>> sys.path.remove(str(site))
>>> folder.cleanup()

```

Whoever writes an experiment finds such a fault earlier with `check_adapter` of Probantia Admission. The [experiments reference](../api/experiments.md) lists every exit code and every member of the report.
