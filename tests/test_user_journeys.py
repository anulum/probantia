# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — journeys of a user, a peer system, a manager, a visitor and a contributor
"""Follow six people from their first step to their last, with real commands, files, processes and HTTP.

A journey takes its commands from the page the person reads, so the page and the behaviour cannot drift apart. Every step
uses what the step before it left behind. Nothing comes from the network: files that the locked environment and the
checkout already hold take the place of the package index and of the tool downloads.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from base64 import urlsafe_b64encode
from collections.abc import Iterator
from functools import partial
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
from urllib.request import urlopen

import pytest

from cycle_documents import KEEPER, changed, until
from project_environment import environment_executable
from spend_documents import COSTS, account, ledger
from spend_documents import encode as encode_ledger

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENT = ROOT / environment_executable("python").parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
IDENTITY = {
    "GIT_AUTHOR_NAME": "Journey",
    "GIT_AUTHOR_EMAIL": "journey@example.invalid",
    "GIT_COMMITTER_NAME": "Journey",
    "GIT_COMMITTER_EMAIL": "journey@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}
#: What a second system runs: it knows the two documents and nothing of the package.
PEER = """
import json, sys
report, design = (json.load(open(name, encoding="utf-8")) for name in sys.argv[1:])
pairs = {"repository": "repository_name", "public_remote": "public_remote", "lifecycle": "lifecycle",
         "evidence_maturity": "evidence_maturity", "capabilities": "capabilities", "claims": "claims",
         "qualified_owned_schema_ids": "qualified_owned_schema_ids",
         "planned_owned_schema_ids": "planned_owned_schema_ids"}
design["capabilities"] = [entry["capability_id"] for entry in design["capabilities"]]
differing = sorted(name for name, source in pairs.items() if report[name] != design[source])
print(json.dumps(differing))
raise SystemExit(1 if differing else 0)
"""


def _run(
    command: list[str], cwd: Path, environment: dict[str, str], *, expected: int = 0
) -> subprocess.CompletedProcess[str]:
    """Run one step to its end and hold it to the exit code the person would see."""
    completed = subprocess.run(
        command, cwd=cwd, env=environment, capture_output=True, text=True, check=False, timeout=900
    )
    assert completed.returncode == expected, completed.stdout + completed.stderr
    return completed


def _checkout(directory: Path) -> Path:
    """Return a checkout of this version with a history of its own."""
    _run(
        ["/usr/bin/git", "checkout-index", "--all", f"--prefix={directory}/"],
        ROOT,
        dict(os.environ),
    )
    environment = {"PATH": "/usr/bin:/bin", "HOME": str(directory.parent), **IDENTITY}
    for arguments in (["init", "--quiet", "--initial-branch=main"], ["add", "--all"]):
        _run(["/usr/bin/git", *arguments], directory, environment)
    _run(
        ["/usr/bin/git", "commit", "--quiet", "--message", "chore: this version"],
        directory,
        environment,
    )
    return directory


def _printed_commands(page: str, heading: str) -> list[str]:
    """Return the lines of the first code block under one heading of a page."""
    section = (ROOT / page).read_text(encoding="utf-8").partition(f"\n## {heading}\n")[2]
    block = re.search(r"^```\w+\n(.*?)^```$", section, re.S | re.M)
    assert block is not None
    return block[1].splitlines()


@pytest.fixture(scope="module")
def installed(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict[str, str], str]:
    """Follow the installation of the tutorial; return the checkout, the user's variables and the printed report."""
    base = tmp_path_factory.mktemp("reader")
    checkout = _checkout(base / "checkout")
    own = base / "environment"
    _run(
        [str(ENVIRONMENT / "bin/python"), "-m", "venv", str(own)],
        base,
        {"PATH": "/usr/bin:/bin", "HOME": str(base)},
    )
    # The index would serve the build backend and the record package that pyproject.toml names; the locked environment
    # holds the same files.
    packages = next((own / "lib").glob("python3.*/site-packages"))
    locked = next((ENVIRONMENT / "lib").glob("python3.*/site-packages"))
    for name, metadata in (
        ("poetry/core", "poetry_core"),
        ("probantia_admission", "probantia_admission"),
    ):
        shutil.copytree(
            locked / name, packages / name, ignore=shutil.ignore_patterns("__pycache__")
        )
        for described in locked.glob(f"{metadata}-*.dist-info"):
            shutil.copytree(described, packages / described.name)
    variables = {
        "PATH": f"{own / 'bin'}:/usr/bin:/bin",
        "HOME": str(base),
        "TMPDIR": str(base),
        "PIP_NO_INDEX": "1",
        # pip reads this variable the other way round: 0 is what the option --no-build-isolation does.
        "PIP_NO_BUILD_ISOLATION": "0",
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
    }
    printed = ""
    for line in _printed_commands("docs/tutorials/first-report.md", "Install the package"):
        printed = _run(["/bin/bash", "-c", line], checkout, variables).stdout
    return checkout, variables, printed


def test_a_reader_installs_the_package_as_the_tutorial_says(
    installed: tuple[Path, dict[str, str], str],
) -> None:
    """Get this version's report from the printed commands, from an installation outside the checkout."""
    checkout, variables, printed = installed
    report = json.loads(printed)
    assert (report["status"], report["distribution"], report["version"]) == (
        "described",
        PROJECT["name"],
        PROJECT["version"],
    )
    command = shutil.which(PROJECT["name"], path=variables["PATH"])
    assert command is not None and not Path(command).is_relative_to(checkout)


def test_a_peer_system_checks_the_report_it_is_handed(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Hand the report over as a file; the other side agrees, and it names the field that was changed on the way."""
    checkout, variables, _ = installed
    sender, receiver = tmp_path / "sender", tmp_path / "receiver"
    sender.mkdir()
    receiver.mkdir()
    _run(["/bin/bash", "-c", f"{PROJECT['name']} describe > report.json"], sender, variables)
    shutil.copyfile(sender / "report.json", receiver / "report.json")
    design = _run(
        ["/usr/bin/git", "show", "HEAD:repository-domain.json"], checkout, variables
    ).stdout
    (receiver / "design.json").write_text(design, encoding="utf-8")
    peer = [sys.executable, "-I", "-c", PEER, "report.json", "design.json"]
    assert json.loads(_run(peer, receiver, {}).stdout) == []
    report = json.loads((receiver / "report.json").read_bytes())
    report["planned_owned_schema_ids"].append("one.more/1")
    (receiver / "report.json").write_text(json.dumps(report), encoding="utf-8")
    assert json.loads(_run(peer, receiver, {}, expected=1).stdout) == ["planned_owned_schema_ids"]


def _reported(
    place: Path, variables: dict[str, str], line: str, expected: int = 0
) -> dict[str, Any]:
    """Run a line of a page in a folder and return the report that it prints."""
    ended = _run(["/bin/bash", "-c", line], place, variables, expected=expected)
    report: dict[str, Any] = json.loads(ended.stdout)
    return report


def _draft(document: dict[str, Any]) -> dict[str, Any]:
    """Return an event as a party hands it over, without what only the recorder states."""
    stated = ("cycle", "sequence", "recorded_utc")
    return {name: value for name, value in document.items() if name not in stated}


def test_a_manager_keeps_a_cycle_and_asks_where_it_stands(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Record with the lines of the README, learn that the owner's word is missing, get it, and ask."""
    _, variables, _ = installed
    opening, recording, asking = _printed_commands("README.md", "Following a cycle")

    step = partial(_reported, tmp_path, variables)

    def record(document: dict[str, Any], expected: int = 0) -> dict[str, Any]:
        (tmp_path / "event.json").write_text(json.dumps(_draft(document)), encoding="utf-8")
        return step(recording, expected)

    step(opening)
    *before, freeze = until("freeze_protocol")
    for document in before:
        record(document)
    refusal = record(changed(freeze, ("word",), None), 5)["refusal"]
    assert (refusal["act"], refusal["reasons"]) == ("freeze_protocol", ["owner_word_missing"])
    kept = record(freeze)
    report = step(asking)
    assert (report["state"]["current_step"], report["state"]["completed_steps"]) == (
        5,
        [1, 2, 3, 4],
    )
    assert report["state"]["history_sha256"] == kept["state"]["history_sha256"]


#: A program that takes the check of the custody, as another project would package it.
PROGRAM = """
from types import SimpleNamespace


def take(act, history, *, cycle, folder):
    (folder / "custody.txt").write_text("Every record has its digest.")
    return SimpleNamespace(outcome="recorded", records=[("custody_check", "custody.txt")], terms=None)
"""


def _wheel(place: Path) -> Path:
    """Pack the program into an archive that an installer takes."""
    metadata = "custody-1.0.dist-info"
    files = {
        "custody.py": PROGRAM,
        f"{metadata}/METADATA": "Metadata-Version: 2.4\nName: custody\nVersion: 1.0\n",
        f"{metadata}/WHEEL": "Wheel-Version: 1.0\nGenerator: journey\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        f"{metadata}/entry_points.txt": "[probantia.acts]\nplain-custody = custody:take\n",
    }
    listed = "".join(
        f"{name},sha256={urlsafe_b64encode(hashlib.sha256(text.encode()).digest()).rstrip(b'=').decode()},{len(text)}\n"
        for name, text in files.items()
    )
    archive = place / "custody-1.0-py3-none-any.whl"
    with zipfile.ZipFile(archive, "w") as target:
        for name, text in {**files, f"{metadata}/RECORD": f"{listed}{metadata}/RECORD,,\n"}.items():
            target.writestr(name, text)
    return archive


def test_an_agent_installs_a_program_and_the_cycle_goes_on(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Install the program that the freeze names, see a changed one refused, repair it and go on."""
    _, variables, _ = installed
    opening, recording, _ = _printed_commands("README.md", "Following a cycle")
    [advancing] = _printed_commands("README.md", "Taking the steps that need nobody")

    step = partial(_reported, tmp_path, variables)

    archive = _wheel(tmp_path)
    release = hashlib.sha256(archive.read_bytes()).hexdigest()
    install = f"python -m pip install --quiet --force-reinstall --no-deps ./{archive.name}"
    _run(["/bin/bash", "-c", install], tmp_path, variables)
    step(opening)
    for document in until("give_verdict"):
        for one in document["terms"]["programs"] if document["act"] == "freeze_protocol" else ():
            if one["act"] == "check_custody":
                document = json.loads(
                    json.dumps(document).replace(one["distribution_sha256"], release)
                )
        (tmp_path / "event.json").write_text(json.dumps(_draft(document)), encoding="utf-8")
        step(recording)
    roster = {
        "schema_id": "probantia.cycle_roster.v1",
        "programs": [
            {
                "act": "check_custody",
                "program": "plain-custody",
                "party": KEEPER,
                "seconds": 600,
            }
        ],
        "run": None,
        "messenger": None,
    }
    (tmp_path / "roster.json").write_text(json.dumps(roster), encoding="utf-8")
    [module] = Path(variables["HOME"], "environment/lib").glob("python3.*/site-packages/custody.py")
    module.write_text(PROGRAM.replace("Every", "Nearly every"), encoding="utf-8")
    assert step(advancing, 5)["stopped"]["code"] == "program_altered"
    _run(["/bin/bash", "-c", install], tmp_path, variables)
    report = step(advancing)
    assert [one["act"] for one in report["taken"]] == ["check_custody"]
    assert [one["act"] for one in report["waits_for"]] == ["replay_run"]


#: What a user runs to see the programs of the installed package, each loaded once.
OWN_PROGRAMS = """
from importlib.metadata import EntryPoint
from probantia.act_programs import ACTS_GROUP, installed_programs
for one in installed_programs():
    entry = EntryPoint(one.name, one.target, ACTS_GROUP)
    print(one.package, one.name, callable(entry.load()))
"""


def test_the_installed_package_brings_its_programs(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Find every program of the reference page by its name, and load it."""
    checkout, variables, _ = installed
    page = (checkout / "docs/api/cycle-programs.md").read_text(encoding="utf-8")
    named = re.findall(r"^\| `([a-z-]+)` \| `[a-z_]+` \|", page, re.MULTILINE)
    printed = _run(["python", "-I", "-c", OWN_PROGRAMS], tmp_path, variables).stdout
    found = [line for line in printed.splitlines() if line.startswith("probantia ")]
    assert len(named) == 7
    assert found == [f"probantia {name} True" for name in sorted(named)]


#: How a runner looks into a case: it unpacks the archive and names the cycle in it.
UNPACK = """
from pathlib import Path
from probantia.cycle_folder import read_cycle
from probantia.planted_cycles import unpack_cycle
Path("unpacked").mkdir()
unpack_cycle(Path("case.tar").read_bytes(), Path("unpacked"))
print(read_cycle(Path("unpacked")).cycle)
"""


def test_a_planter_packs_a_cycle_and_a_runner_unpacks_it(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Pack a cycle with the line of the reference page and read it out of the archive again."""
    _, variables, _ = installed
    [line] = _printed_commands("docs/api/planted-cycles.md", "A case")
    _run(["probantia", "cycle", "open", "CYCLE", "packed"], tmp_path, variables)
    _run(["/bin/bash", "-c", line], tmp_path, variables)
    assert _run(["python", "-I", "-c", UNPACK], tmp_path, variables).stdout == "packed\n"


def test_an_accountant_finds_two_exchanged_amounts_in_a_ledger(
    installed: tuple[Path, dict[str, str], str], tmp_path: Path
) -> None:
    """Check with the line of the README an account whose total is right, correct it, and check again."""
    _, variables, _ = installed
    [line] = _printed_commands("README.md", "Spend accounting")

    def checked(costs: dict[str, str], expected: int) -> dict[str, Any]:
        (tmp_path / "ledger.json").write_bytes(
            encode_ledger(ledger(statement=account(costs, "11", "exceeded")))
        )
        report: dict[str, Any] = json.loads(
            _run(["/bin/bash", "-c", line], tmp_path, variables, expected=expected).stdout
        )
        return report

    exchanged = {**COSTS, "attempt-a": COSTS["attempt-f"], "attempt-f": COSTS["attempt-a"]}
    found = checked(exchanged, 5)["findings"]
    assert [(one["attempt_id"], one["code"]) for one in found] == [
        ("attempt-a", "stated_quantity_differs"),
        ("attempt-f", "stated_quantity_differs"),
    ]
    assert checked(COSTS, 0)["status"] == "consistent"


class _Page(HTMLParser):
    """The links of one page by the text a visitor reads, and where the page sends them on its own."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.links: dict[str, str] = {}
        self.forward: str | None = None
        self.words: list[str] = []
        self._open: str | None = None
        self.feed(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Remember an open link and a refresh of the page."""
        values = dict(attrs)
        if tag == "a" and values.get("href"):
            self._open = values["href"]
        if tag == "meta" and values.get("http-equiv") == "refresh":
            self.forward = str(values.get("content")).partition("url=")[2]

    def handle_endtag(self, tag: str) -> None:
        """Close the open link."""
        if tag == "a":
            self._open = None

    def handle_data(self, data: str) -> None:
        """Take the words of the page and the text of the open link."""
        words = " ".join(data.split())
        if words:
            self.words.append(words)
            if self._open is not None:
                self.links.setdefault(words, self._open)


@pytest.fixture
def public_address(tmp_path: Path) -> Iterator[str]:
    """Publish this version into a branch as the site workflow does, and serve the branch under its public path."""
    remote = tmp_path / "remote.git"
    checkout = _checkout(tmp_path / "checkout")
    git = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), **IDENTITY}
    _run(["/usr/bin/git", "init", "--quiet", "--bare", str(remote)], tmp_path, git)
    _run(["/usr/bin/git", "remote", "add", "origin", str(remote)], checkout, git)
    _run(
        ["/usr/bin/make", "site", f"PROJECT_ENVIRONMENT={ENVIRONMENT}"],
        checkout,
        {**git, "LANG": "C.UTF-8"},
    )
    bundle = checkout / ".tool-cache/site-bundle/site.bundle"
    served = tmp_path / "host" / PROJECT["name"]
    _run(
        ["/usr/bin/git", "clone", "--quiet", "--branch", "gh-pages", str(bundle), str(served)],
        tmp_path,
        git,
    )
    server = subprocess.Popen(
        [
            sys.executable,
            "-I",
            "-u",
            "-m",
            "http.server",
            "--bind",
            "127.0.0.1",
            "--directory",
            str(served.parent),
            "0",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    try:
        assert server.stdout is not None
        port = re.search(r"port (\d+)", server.stdout.readline())
        assert port is not None
        yield f"http://127.0.0.1:{port[1]}/{PROJECT['name']}/"
    finally:
        server.terminate()
        server.communicate(timeout=300)


def test_a_visitor_reaches_every_page_from_the_public_address(public_address: str) -> None:
    """Open the public address, be sent to the newest version, and follow the navigation to the tutorial's reference."""

    def visit(address: str) -> tuple[str, _Page]:
        with urlopen(address, timeout=300) as answer:
            assert answer.status == 200
            return answer.url, _Page(answer.read().decode("utf-8"))

    address, page = visit(public_address)
    assert page.forward is not None
    address, page = visit(urljoin(address, page.forward))
    newest = address
    assert newest == public_address + "latest/"
    navigation = dict(page.links)
    for label in ("Tutorial", "describe reference"):
        address, page = visit(urljoin(address, page.links[label]))
    assert "DescriptorError" in " ".join(page.words)
    assert {"Architecture", "Contributing", "Reporting a concern"} <= set(navigation)
    for label, target in navigation.items():
        if "://" not in target:
            assert visit(urljoin(newest, target))[1].words, label
    with urlopen(public_address + "versions.json", timeout=300) as answer:
        versions: list[dict[str, Any]] = json.load(answer)
    assert [entry["version"] for entry in versions] == [PROJECT["version"].rpartition(".")[0]]


def test_a_contributor_is_stopped_by_two_faults_and_then_commits(tmp_path: Path) -> None:
    """Prepare a checkout as the guide says, commit a spelling and a subject fault, and commit once both are gone."""
    checkout = _checkout(tmp_path / "checkout")
    guide = " ".join((ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8").split())
    install = re.search(r"commit-message hooks with \.venv/bin/(pre-commit install)\.", guide)
    assert install is not None and "Run make native-tools before hooks" in guide
    # The guide's own setting for one environment that serves several checkouts.
    assert "set PROJECT_ENVIRONMENT to that environment's path" in guide
    variables = {
        "PATH": f"{ENVIRONMENT / 'bin'}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "TMPDIR": str(tmp_path),
        "LANG": "C.UTF-8",
        "PROJECT_ENVIRONMENT": str(ENVIRONMENT),
        "PRE_COMMIT_HOME": str(tmp_path / "pre-commit"),
        **IDENTITY,
    }
    # The downloads the guide's command would fetch; it checks every one of them again.
    shutil.copytree(
        ROOT / ".tool-cache/native-downloads", checkout / ".tool-cache/native-downloads"
    )
    _run(["/usr/bin/make", "native-tools"], checkout, variables)
    _run([str(ENVIRONMENT / "bin" / install[1].split()[0]), "install"], checkout, variables)
    page = checkout / "docs/tutorials/first-report.md"
    text = page.read_text(encoding="utf-8")

    def commit(sentence: str, subject: str, expected: int) -> tuple[list[str], str]:
        """Record one change and return the names of the checks that refused it and everything printed."""
        page.write_text(f"{text}\n{sentence}\n", encoding="utf-8")
        _run(["/usr/bin/git", "add", "docs/tutorials/first-report.md"], checkout, variables)
        done = _run(
            ["/usr/bin/git", "commit", "--message", subject], checkout, variables, expected=expected
        )
        printed = done.stdout + done.stderr
        return re.findall(r"^(.+?)\.+Failed$", printed, re.MULTILINE), printed

    head = ["/usr/bin/git", "rev-list", "--count", "HEAD"]
    refused, printed = commit(
        "The color of the report does not matter.", "docs: name the format", 1
    )
    assert refused == ["Prose style"], printed
    assert "'colour', not 'color'" in printed
    refused, printed = commit("The report is one line of JSON.", "name the format", 1)
    assert refused == ["Conventional commit subject"], printed
    assert _run(head, checkout, variables).stdout == "1\n"
    refused, printed = commit("The report is one line of JSON.", "docs: name the format", 0)
    assert refused == [], printed
    assert _run(head, checkout, variables).stdout == "2\n"
