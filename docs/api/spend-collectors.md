<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA — collectors reference
-->

# Collectors of spend

A collector reads a real source and returns a reading: what it measured, and what is missing and why. The entry of the attempt takes both over. Each measurement carries the word of its method.

| Collector | Component | Method |
| --- | --- | --- |
| `count_journal_messages` | `messages` | `journal_lines_of_attempt` or `journal_lines_of_interval` |
| `sum_usage_counts` | the names that the caller gives | `usage_records_of_attempt` or `usage_records_of_interval` |
| `finish_child` | `processor_time`, `peak_memory` | `kernel_usage_of_child` |
| `finish_child` | `wall_time` | `boot_clock_around_child` |

## Files of other programs

Both file collectors read a regular file with one JSON object in each line. The names of its members are parameters, so no format of a particular program is built in. The caller says which member holds the time and in which form, and, when the file has them, which members name the attempt, the record and the kind of the line.

- **Only the named members are read.** What was said in a message reaches neither the reading nor a refusal. A refusal names the line by its number and the member by the name that the caller gave.
- **A line is strict.** One line that is no JSON object, repeats a member or has a named member of another form refuses the whole source. A count that is negative or no integer is refused as well.
- **Doubt is a gap.** A line that may belong to the attempt and lacks its time, its attempt, its kind or its identity is not counted, and the reading has the gap `not_attributed`.
- **A repeated record counts once.** Records with one identity that state different counts are all left out, with the gap `contradictory_records`.
- **No fitting line is no zero.** The reading then has the gap `no_record`. A zero stands in a reading only when a record states it.

When the lines name no attempt, the interval alone decides, and the method ends with `_of_interval`. Work of others in the same interval is then counted too. Whether a file covers the whole interval is not known to the collector.

A line has at most 16 MiB. A file has at most 1 GiB unless the caller sets another bound.

## Child processes

The meter works on Linux. It waits for a child process of the caller and takes the numbers that the kernel hands over once, when the child is collected. They cover the child and those of its own children that it waited for.

**Not measured:**

- descendants that nobody waited for;
- the memory that several processes held at one time: the peak is that of the largest single process;
- energy and accelerators, which the reading states as gaps with the reason `no_meter`;
- what was read, written or sent.

**The peak has a floor.** Linux starts the peak of a child at the memory that its parent had when it started the child. A small child of a large program would seem as large as the program. The meter therefore states `peak_memory` only when it is above the peak of the measuring process itself, and the gap `not_separable` otherwise. Start the child from a small process when the peak matters.

The wall time comes from a clock that nobody can set and that also runs while the host sleeps. The time of day only dates the interval. It begins with the second of the start and ends after the second of the end.

## Files

::: probantia.spend_sources

## Processes

::: probantia.spend_meter
