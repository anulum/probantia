<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — repository foundation
-->

# Validation

This checkout's repository foundation is under qualification. Another repository's tests or coverage do not qualify it.

**Not qualified here:**

- any schema of a cycle state, transition, request, blocker, bundle or capsule;
- any state machine, request or bundle;
- any discovery cycle.

## Maintained scope

The Python repository controls and their dedicated tests are enrolled in:

- Ruff linting and formatting;
- strict mypy;
- native NumPy-style documentation;
- statement and branch coverage.

**Coverage target:** full meaningful coverage of every maintained source file.

**Test surface:** each repository control exposes a public entry point tested on both success and refusal paths.

## Spend record

The documents of `probantia.spend_record`: the entry of one attempt and the ledger of one request.

**What its tests establish** (`tests/test_spend_entry.py`, `tests/test_spend_record.py`, `tests/test_spend_schema.py`):

- every member is required and no other is taken, at every depth, and each listed breach of a rule is refused for its own reason;
- the reader and the hosted JSON Schema give one answer to every listed breach and to a value of each other type at each kind of place, except for the rules that the schema's description leaves to the reader;
- an entry keeps the bytes that are fixed by hand in the test, and has one digest alone and in a ledger;
- every order of the same statements has one digest;
- only a regular file is read, up to its limit.

## Spend accounting

The account and the findings of `probantia.spend`, run as `probantia spend check` through `probantia.spend_command`.

**What its tests establish** (`tests/test_spend.py`, `tests/test_spend_command.py`, `tests/test_spend_properties.py`):

- five false accounts are refused although each is a sound document: the amounts of two attempts exchanged under the same total, the failed attempt left out, another currency, a wrong total and a wrong word about the budget;
- every finding has a ledger that causes it and no other finding;
- for generated ledgers each total equals the sum that exact fractions give, a ledger agrees with its own account, the order of the entries makes no difference, and one changed quantity is found;
- a measurement that is turned into a gap never brings a ledger within its budget;
- each outcome has its own exit code.

## Spend collectors

The counts of `probantia.spend_sources` from files of newline-separated JSON.

**What its tests establish** (`tests/test_spend_sources.py`):

- lines of other kinds, attempts and times are passed over, a repeated record counts once, and doubt is stated as a gap;
- the interval is half-open for each of the three forms of a time;
- a sentence planted in the source appears neither in a reading nor in a refusal, its arguments, its chain or its traceback with the values of every frame, nor in what a real program writes to its output and its log.

## Child process meter

The numbers of `probantia.spend_meter` for a finished child process.

**What its tests establish** (`tests/test_spend_meter.py`): real children that work, sleep, fill memory, fail and are killed have the processor time, the wall time, the peak and the exit code that belong to them; a peak that the kernel took over from the parent is stated as a gap; and a child that somebody else collected is refused.

**Limits of all four.** The ledgers and sources of the tests are invented. The numbers of a child are those of the kernel, and no other instrument was compared with them. A consistent ledger agrees with itself; nothing here checks an invoice, a signature or whether the roster names every attempt.

## Local and CI entry points

- **Environment:** the selected interpreter and hash-locked dependencies in [Contributing](CONTRIBUTING.md).
- **Named make targets:** inspect their declared local scopes only.
- **Full runs:** full `make ci` and `make preflight` belong in CI or in an admitted pre-push environment.
- **Partial preflight:** records omitted checks as not run and never clears whole-repository acceptance.
- **Public CI:** runs on public material only.

## Evidence limits

- **Cycles.** A dry cycle on synthetic records shows reachability, not a scientific result.
- **Workflows.** A static workflow policy check is not hosted execution.

**The maintained repository controls do not establish:**

- domain correctness;
- a package release;
- hosted acceptance.
