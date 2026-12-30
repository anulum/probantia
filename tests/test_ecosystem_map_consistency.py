# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — group and project map consistency tests
"""Keep the group and project map, its catalogue and its figures in agreement."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any, NoReturn

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "ecosystem.md"
ASSETS = ROOT / "docs" / "assets"
CATALOGUE = ASSETS / "sdae_programme_catalogue.json"


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build one JSON object, refusing a repeated key."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key " + key)
        result[key] = value
    return result


def _finite(name: str) -> NoReturn:
    """Refuse the non-finite JSON constants."""
    raise ValueError("non-finite constant " + name)


def _strict(text: str) -> Any:
    """Parse JSON text, refusing duplicate keys and non-finite numbers."""
    return json.loads(text, object_pairs_hook=_unique, parse_constant=_finite)


def _catalogue() -> dict[str, Any]:
    """Return the programme catalogue as strictly parsed JSON."""
    loaded: dict[str, Any] = _strict(CATALOGUE.read_text(encoding="utf-8"))
    return loaded


@pytest.mark.parametrize("text", ['{"a": 1, "a": 2}', '{"a": NaN}', '{"a": Infinity}'])
def test_the_catalogue_reader_refuses_duplicate_keys_and_non_finite_numbers(text: str) -> None:
    """Refuse a catalogue the strict reader cannot represent faithfully."""
    with pytest.raises(ValueError):
        _strict(text)


def _page() -> str:
    """Return the group and project map page."""
    return PAGE.read_text(encoding="utf-8")


def test_catalogue_names_seven_repositories_with_one_way_imports() -> None:
    """Hold seven unique repositories whose imports name known repositories and form no cycle."""
    catalogue = _catalogue()
    assert catalogue["schema"] == "probantia.programme_catalogue.v2"
    repositories = {entry["key"]: entry for entry in catalogue["repositories"]}
    assert len(repositories) == len(catalogue["repositories"]) == 7
    for entry in repositories.values():
        assert set(entry["declared_imports"]) <= set(entry["imports"])
        assert set(entry["imports"]) <= set(repositories) - {entry["key"]}
        assert set(entry.get("validated_by", [])) <= set(repositories)
        assert entry["status"] in {"Foundation", "Implemented"}
        assert entry["url"] == "https://github.com/anulum/" + entry["key"].lower()
    order: list[str] = []
    while len(order) < len(repositories):
        ready = sorted(
            key
            for key, entry in repositories.items()
            if key not in order and set(entry["imports"]) <= set(order)
        )
        assert ready, "the imports form a cycle"
        order.extend(ready)


def _imports(entry: dict[str, Any], names: dict[str, str]) -> str:
    """Return what the table has to say about the imports of one repository."""
    today = [names[key] for key in entry["declared_imports"]]
    later = [names[key] for key in entry["imports"] if key not in entry["declared_imports"]]
    said = [", ".join(today)] if today else []
    if later:
        said.append(("by design also " if today else "by design ") + ", ".join(later))
    if entry.get("validated_by"):
        checked = " and ".join(names[key] for key in entry["validated_by"])
        said.append(f"by design the validators of {checked} in CI")
    return "; ".join(said) or "none of the group's repositories"


def test_page_table_states_each_repository_as_the_catalogue_does() -> None:
    """State every repository in the overview table with the catalogue's status and imports."""
    page = _page()
    catalogue = _catalogue()
    names = {entry["key"]: entry["name"] for entry in catalogue["repositories"]}
    for entry in catalogue["repositories"]:
        rows = [
            line for line in page.splitlines() if f"[**{entry['key']}**]({entry['url']})" in line
        ]
        assert len(rows) == 1, entry["key"]
        cells = [cell.strip() for cell in rows[0].strip("|").split("|")]
        assert cells[1] == entry["responsibility"]
        detail = entry["status_detail"]
        assert cells[3] == entry["status"] + ("; " + detail if detail else "")
        assert cells[2] == _imports(entry, names)


def test_an_import_is_stated_as_declared_only_when_a_package_declares_it() -> None:
    """Hold this repository's own entry against its package, and the group map against the catalogue."""
    catalogue = _catalogue()
    entries = {entry["key"]: entry for entry in catalogue["repositories"]}
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    needed = [re.split(r"[^a-z-]", one, maxsplit=1)[0].upper() for one in project["dependencies"]]
    assert entries["PROBANTIA"]["declared_imports"] == needed
    group_map = (ASSETS / "sdae_group_map.svg").read_text(encoding="utf-8")
    declaring = [entry for entry in entries.values() if entry["declared_imports"]]
    assert group_map.count(">Imports: ") == len(declaring) > 0
    assert group_map.count("Imports none of the group's repositories") == 1


def test_the_graph_of_the_page_draws_an_import_as_the_catalogue_states_it() -> None:
    """Draw a solid arrow for every declared import, and a dotted one for every other."""
    catalogue = _catalogue()
    graph = _page().split("### Dependency graph")[1].split("```")[1]
    nodes = {
        name: letter for letter, name in re.findall(r'^    (\w)\["([^"<]+)', graph, re.MULTILINE)
    }
    names = {entry["key"]: nodes[entry["name"]] for entry in catalogue["repositories"]}
    solid = set(re.findall(r"^    (\w) --> (\w)$", graph, re.MULTILINE))
    planned = set(re.findall(r'^    (\w) -\. "by design" \.-> (\w)$', graph, re.MULTILINE))
    for entry in catalogue["repositories"]:
        for target in entry["imports"]:
            drawn = solid if target in entry["declared_imports"] else planned
            assert (names[entry["key"]], names[target]) in drawn
    assert len(solid) + len(planned) == sum(len(e["imports"]) for e in catalogue["repositories"])


def test_every_referenced_figure_exists_and_names_what_it_shows() -> None:
    """Resolve every figure the page links and check that each map names its subjects."""
    page = _page()
    linked = set(re.findall(r"\(assets/([^)\s]+)\)", page))
    assert linked
    for name in linked:
        assert (ASSETS / name).is_file(), name
    catalogue = _catalogue()
    group_map = (ASSETS / "sdae_group_map.svg").read_text(encoding="utf-8")
    delivery = (ASSETS / "sdae_delivery_status_2026.svg").read_text(encoding="utf-8")
    process = (ASSETS / "sdae_process_map.svg").read_text(encoding="utf-8")
    for entry in catalogue["repositories"]:
        assert f">{entry['key']}<" in group_map
        assert f">{entry['name']}<" in delivery
    for step in catalogue["cycle"]:
        assert f">{step['step']}<" in process
    for item in catalogue["differentiators"]:
        assert f"**{item['title']}.**" in page


def test_partner_entries_point_at_catalogued_repositories() -> None:
    """Start every kind of partner at repositories the catalogue and the page both list."""
    page = _page()
    catalogue = _catalogue()
    keys = {entry["key"] for entry in catalogue["repositories"]}
    for role in catalogue["roles"]:
        assert set(role["start"]) <= keys
        assert f"| {role['role']} | {role['consumes']} |" in page
