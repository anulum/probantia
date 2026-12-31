# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — tests of the table of steps
"""Hold the table of steps and the words of the package against the published pages, and the table against itself."""

from __future__ import annotations

import ast
from collections.abc import Iterable, Mapping, MutableMapping
from dataclasses import FrozenInstanceError
from pathlib import Path
from typing import TypeAliasType, get_args
from xml.etree import ElementTree

import pytest

from probantia import cycle_command, state, steps
from probantia.events import EventErrorCode
from probantia.steps import (
    ACTS,
    AUTHORITIES,
    CHALLENGE_ACT,
    EVIDENCE,
    FAILURE_STATES,
    FIXED_ROLES,
    PLACES,
    PROGRAM_ACTS,
    PROVISIONAL,
    REPEATED_EVIDENCE,
    ROLES,
    ROUTE,
    STALL_ACTS,
    STEPS,
    Act,
    Authority,
    Outcome,
    Window,
)
from published_pages import DOCS, first_column, table

FIGURE = DOCS / "assets/probantia_cycle_steps.svg"
#: The colour of each authority, as the legend of the figure explains it.
COLOURS: Mapping[Authority, str] = {
    "owner": "#c45a28",
    "named_peer": "#1b6e6a",
    "agent": "#3557a8",
    "machine": "#6b4fa0",
}


def _rows(title: str) -> list[tuple[str, ...]]:
    """Return the rows of the first table under a heading of the page of steps."""
    return table("cycle-steps.md", title)


def _words(names: Iterable[str]) -> str:
    return ", ".join(f"`{name}`" for name in names) or "—"


def _window(window: Window) -> str:
    if window.must_declare:
        assert (window.hours, window.declarable) == (None, True)
        return "must be declared"
    hours = "none" if window.hours is None else f"{window.hours} h"
    return f"{hours}, can be declared" if window.declarable else hours


def _condition(act: Act) -> tuple[str, ...]:
    waited = f"until `{act.until}`" if act.until else "yes"
    vendor = f"; another vendor than `{act.other_vendor_than}`" if act.other_vendor_than else ""
    return (
        f"`{act.name}`",
        _words(act.bars),
        f"`{act.frame}`",
        waited if act.awaited else "no",
        f"`{act.overdue}`" if act.overdue else "—",
        "yes" if act.clock_runs_on else "no",
        f"{act.hours} h" if act.hours else "—",
        f"the {act.word}" if act.word else "—",
        _words(act.apart_from) + vendor,
        f"`{act.unconfirmed}`" if act.unconfirmed else "—",
    )


def _end(act: Act, outcome: Outcome) -> tuple[str, ...]:
    failures = [f"`{outcome.failure}`"] if outcome.failure else []
    if outcome.without:
        failures.append(f"`{outcome.without[1]}` without `{outcome.without[0]}`")
    return (
        f"`{act.name}`",
        f"`{outcome.name}`",
        _words(outcome.needs),
        _words(outcome.cites),
        f"what `{outcome.releases}` decided" if outcome.releases else _words(outcome.leaves),
        _words(outcome.ends),
        f"{outcome.effect}, put off" if outcome.put_off else outcome.effect,
        "; ".join(failures) or "—",
        _words(outcome.repaired_by),
        outcome.terms or "—",
    )


def test_the_page_and_the_table_state_the_same_steps() -> None:
    """Compare the number, title, window, results and failure states of every step."""
    assert _rows("The sixteen steps") == [
        (
            str(step.number),
            step.title,
            _window(step.window),
            _words(step.done),
            _words(step.failures),
        )
        for step in STEPS
    ]


def test_the_page_and_the_table_state_the_same_ways() -> None:
    """Compare who may take each act, with which authority and after what."""
    assert _rows("Who may take which act") == [
        (
            f"`{act.name}`",
            str(act.step or "—"),
            f"`{way.role}`",
            f"`{way.authority}`",
            _words(way.needs),
        )
        for act in ACTS.values()
        for way in act.ways
    ]


def test_the_page_and_the_table_state_the_same_conditions() -> None:
    """Compare when each act is possible and awaited, and whose act it may not be."""
    assert _rows("When an act is possible") == [_condition(act) for act in ACTS.values()]


def test_the_page_and_the_table_state_the_same_ends() -> None:
    """Compare every outcome with the records it cites and with what it does."""
    assert _rows("How an act can end") == [
        _end(act, outcome) for act in ACTS.values() for outcome in act.outcomes
    ]


@pytest.mark.parametrize(
    ("title", "words"),
    [
        ("Who can stand behind an act", AUTHORITIES),
        ("When a window passes", ROUTE),
        ("Why an event is refused", state.REASONS),
        ("What a cycle can no longer claim", state.BOUNDS),
    ],
)
def test_the_page_lists_the_same_words(title: str, words: tuple[str, ...]) -> None:
    """List authorities, stops, reasons and bounds completely and in the same order."""
    assert [row[0] for row in _rows(title)] == [f"`{word}`" for word in words]


@pytest.mark.parametrize(
    ("words", "alias"),
    [
        (AUTHORITIES, steps.Authority),
        (EVIDENCE, steps.Evidence),
        (PLACES, steps.Place),
        (ROLES, steps.Role),
        (ROUTE, steps.Stop),
        (tuple(ACTS), steps.ActName),
        (state.BOUNDS, state.Bound),
        (state.REASONS, state.Reason),
    ],
)
def test_the_lists_hold_every_word_of_their_types(
    words: tuple[str, ...], alias: TypeAliasType
) -> None:
    """Keep each published list and the type that it lists together."""
    assert words == get_args(alias.__value__)


def test_the_table_uses_every_word_and_no_other() -> None:
    """Leave no fact without an act that leaves it, and no failure state without its cause."""
    outcomes = [outcome for act in ACTS.values() for outcome in act.outcomes]
    left = {fact for outcome in outcomes for fact in outcome.leaves} | set(PLACES)
    left |= {
        *PROVISIONAL.values(),
        "doubt",
    }  # what a program decides, and what remains when it fails
    asked = {need for act in ACTS.values() for way in act.ways for need in way.needs}
    asked |= {bar for act in ACTS.values() for bar in act.bars}
    asked |= {fact for step in STEPS for fact in step.done}
    asked |= {need for outcome in outcomes for need in outcome.needs}
    assert left == set(get_args(steps.Fact.__value__))
    assert asked <= left
    assert {kind for outcome in outcomes for kind in outcome.cites} == set(EVIDENCE)
    assert {way.role for act in ACTS.values() for way in act.ways} | {"evaluator"} == set(ROLES)
    assert set(EVIDENCE) >= REPEATED_EVIDENCE
    assert set(ROLES) >= FIXED_ROLES


def test_each_step_owns_its_acts_and_failure_states() -> None:
    """Give every failure state to exactly the step whose act reaches it."""
    assert [step.number for step in STEPS] == list(range(1, 17))
    assert set(FAILURE_STATES) == set(get_args(steps.FailureState.__value__))
    assert len(set(FAILURE_STATES)) == len(FAILURE_STATES)
    for step in STEPS:
        reached = {act.overdue for act in step.acts}
        reached |= {outcome.failure for act in step.acts for outcome in act.outcomes}
        reached |= {
            outcome.without[1] for act in step.acts for outcome in act.outcomes if outcome.without
        }
        stated = set(step.failures)
        if step.number == 13:  # the event of a party without the right, whatever its outcome is
            reached.add("foreign_authority_ignored")
        assert reached - {None} == stated
        assert {act.step for act in step.acts} == {step.number}
    assert {act.step for act in (*STALL_ACTS, CHALLENGE_ACT)} == {0}


def test_every_answer_of_a_program_has_its_confirmation() -> None:
    """Pair each act that a program decides with one act that puts its answer in force or ends it."""
    confirming = {
        outcome.releases: act
        for act in ACTS.values()
        for outcome in act.outcomes
        if outcome.releases is not None
    }
    assert tuple(confirming) == PROGRAM_ACTS
    for name, act in confirming.items():
        provisional = PROVISIONAL[name]
        assert (act.step, act.hours) == (ACTS[name].step, 48)
        assert [way.needs for way in act.ways] == [(provisional,)]
        assert [way.authority for way in act.ways] == ["named_peer"]
        assert provisional in ACTS[name].bars
        confirmed, turned_down = act.outcomes
        assert confirmed.ends == (provisional,) and provisional in turned_down.ends
        assert turned_down.repaired_by == (name,)
        assert {"author"} < {*act.apart_from}
    assert {way.role for act in confirming.values() for way in act.ways} == {
        "confirmer",
        "second_vendor_reviewer",
    }


def test_only_the_owner_gives_words() -> None:
    """Ask for a word for exactly the acts that the owner can take."""
    for act in ACTS.values():
        owned = any(way.authority == "owner" for way in act.ways)
        assert owned == (act.word is not None)
        assert all((way.role == "owner") == (way.authority == "owner") for way in act.ways)


def test_the_figure_shows_every_step_as_the_table_states_it() -> None:
    """Read each step of the figure back: its title, window, acts with their colours and failures."""
    svg = "{http://www.w3.org/2000/svg}"
    figure = ElementTree.fromstring(FIGURE.read_bytes())
    shown = {str(group.get("id")): group for group in figure.iter(f"{svg}g") if group.get("id")}
    assert list(shown) == [f"step-{step.number}" for step in STEPS]
    for step in STEPS:
        group = shown[f"step-{step.number}"]
        words = " ".join(str(line.text) for line in group.iter(f"{svg}text"))
        parts = (_shown_window(step.window), *(act.name for act in step.acts))
        expected = " ".join((f"{step.number}. {step.title}", *parts, ", ".join(step.failures)))
        assert words == expected.strip()
        _card, *marks = (str(mark.get("fill")) for mark in group.iter(f"{svg}rect"))
        ways = [dict.fromkeys(way.authority for way in act.ways) for act in step.acts]
        assert marks == [COLOURS[authority] for act in ways for authority in act]


def _shown_window(window: Window) -> str:
    """Say a window as the figure does."""
    if window.must_declare:
        return "window stated at the freeze"
    named = {None: "no window", 0: "at once", 168: "7 days"}
    return named.get(window.hours, f"{window.hours} hours")


def _given_by(node: ast.expr) -> set[str]:
    """Return the texts that an expression can give: its own, or those of both ways of a condition."""
    if isinstance(node, ast.IfExp):
        return _given_by(node.body) | _given_by(node.orelse)
    return {node.value} if isinstance(node, ast.Constant) and isinstance(node.value, str) else set()


def printed_statuses() -> set[str]:
    """Return every status that the command of a cycle prints, as its own code has them."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(Path(cycle_command.__file__).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values, strict=True):
                if isinstance(key, ast.Constant) and key.value == "status":
                    found |= _given_by(value)
        elif isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "status":
            found |= _given_by(node.value)
    return found


def test_the_reference_names_every_status_and_every_code() -> None:
    """Keep the tables of the two reference pages equal to the words of the package."""
    codes = [
        str(code)
        for part in get_args(EventErrorCode.__value__)
        for code in get_args(getattr(part, "__value__", part))
    ]
    assert first_column("api/events.md", "Code") == codes
    # The end of a call that takes steps by itself stands on the page of these steps.
    elsewhere = {"waiting", "stopped"}
    page = (DOCS / "api/unattended-steps.md").read_text(encoding="utf-8")
    assert all(f"| `{status}` |" in page for status in elsewhere)
    statuses = first_column("api/cycle.md", "Status")
    assert len(statuses) == len(set(statuses))
    assert {*statuses} == printed_statuses() - elsewhere | {"invalid_invocation"}


def test_nothing_can_change_the_table() -> None:
    """Refuse to change a step, an act or the index of the acts."""
    for part in (STEPS[0], STEPS[0].window, *STALL_ACTS, STALL_ACTS[0].ways[0]):
        for name in ("name", "hours", "role"):
            with pytest.raises((FrozenInstanceError, TypeError)):
                setattr(part, name, "another value")
    assert not isinstance(ACTS, MutableMapping)
