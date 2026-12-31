<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — tutorial
-->

# Read the declared state from Python

This page takes a few minutes. It prints the repository's declared state, reads one field of it and shows how the package refuses. The checks run every example on this page and compare its output.

## Install the package

From a checkout of the repository, with CPython 3.13.16 or later, up to 3.15:

```text
python -m pip install .
probantia describe
```

The second command prints one JSON report.

## Read the same report from Python

`main` takes the arguments of the command and writes to any text stream. It returns the exit code.

```pycon
>>> import io
>>> import json
>>> from probantia.command import main
>>> stream = io.StringIO()
>>> main(["describe"], output=stream)
0
>>> report = json.loads(stream.getvalue())
>>> report["repository"], report["status"]
('PROBANTIA', 'described')

```

The report states what the package holds: seventeen capabilities, as a prototype, and no claim.

```pycon
>>> report["evidence_maturity"], report["claims"]
('computational_prototype', [])
>>> report["capabilities"]
['child-process-meter', 'discovery-cycle', 'installed-experiments', 'installed-harnesses', 'model-update-proposals', 'run-check', 'run-launch', 'run-order', 'run-record', 'run-witnesses', 'spend-accounting', 'spend-collectors', 'spend-record']

```

## See a refusal

An unknown argument is no error in the Python sense. The command prints a report with a fixed code and returns 4.

```pycon
>>> main(["describe", "now"])
{"code": "invalid_arguments", "status": "invalid_invocation"}
4

```

The function `describe` checks a descriptor given as bytes. A document that is not this package's descriptor is refused with an exception that carries the code and the exit code of the command.

```pycon
>>> from probantia.describe import DescriptorError, describe
>>> try:
...     describe(b'{"repository_name": "another"}')
... except DescriptorError as refused:
...     print(refused.code, refused.exit_code)
descriptor_not_selected 2

```

The [command reference](../api/command.md) and the [describe reference](../api/describe.md) list every code. The next tutorials [follow a cycle](follow-a-cycle.md), [ask an experiment](ask-an-experiment.md), [propose a change of a model](propose-a-change.md) and [account for what attempts used](account-for-spend.md).
