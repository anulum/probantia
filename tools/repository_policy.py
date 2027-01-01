# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2027 Miroslav Šotek. All rights reserved.
# © Code 2020–2027 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA — repository inventory
"""Define the bounded initial repository cohort and safe inventory diagnostics."""

from __future__ import annotations

import hashlib
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

REQUIRED_PATHS = frozenset(
    (
        ".editorconfig",
        ".gitattributes",
        ".github/CODEOWNERS",
        ".github/FUNDING.yml",
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        ".github/ISSUE_TEMPLATE/config.yml",
        ".github/ISSUE_TEMPLATE/feature_request.yml",
        ".github/dependabot.yml",
        ".github/pull_request_template.md",
        ".github/workflows/ci.yml",
        ".github/workflows/codeql.yml",
        ".github/workflows/docs.yml",
        ".github/workflows/pre-commit.yml",
        ".github/workflows/sbom.yml",
        ".github/workflows/scorecard.yml",
        ".github/workflows/link-check.yml",
        ".github/workflows/security-audit.yml",
        ".gitignore",
        ".pre-commit-config.yaml",
        ".zenodo.json",
        "ARCHITECTURE.md",
        "CHANGELOG.md",
        "CITATION.cff",
        "CODE_OF_CONDUCT.md",
        "CONTRIBUTING.md",
        "CONTRIBUTORS.md",
        "GOVERNANCE.md",
        "LICENSE",
        "LICENSES",
        "Makefile",
        "NOTICE.md",
        "README.md",
        "RELEASING.md",
        "REUSE.toml",
        "ROADMAP.md",
        "SECURITY.md",
        "SUPPORT.md",
        "VALIDATION.md",
        "changelog.d/README.md",
        "docs/ARCHITECTURE.md",
        "docs/THREAT_MODEL.md",
        "docs/adr/0001-repository-boundary.md",
        "pyproject.toml",
        "requirements-dev.txt",
        "tests",
        "tools/preflight.py",
        "repository-domain.json",
        "schemas/repository-domain.schema.json",
        "capability-inventory.json",
        "mkdocs.yml",
        "tools/check_repository_metadata.py",
        "tools/check_source_provenance.py",
        "tools/check_workflow_policy.py",
        "tools/check_dependency_alignment.py",
        "tools/check_documentation.py",
        "tools/check_repository_inventory.py",
        "docs/assets/anulum_logo.png",
        "docs/assets/anulum_logo_company.jpg",
        "docs/assets/brand/PROTOSCIENCE.svg",
        "docs/assets/brand/PROTOSCIENCE_transparent.png",
        "docs/assets/brand/SDE_emblem_color.svg",
        "docs/assets/brand/SDE_emblem_color_2048.png",
        "docs/assets/brand/SDE_emblem_white.svg",
        "docs/assets/brand/SDE_emblem_white_2048.png",
        "docs/assets/brand/SDE_logo_color.svg",
        "docs/assets/brand/SDE_logo_color_2048.png",
        "docs/assets/brand/SDE_logo_white.svg",
        "docs/assets/brand/SDE_logo_white_2048.png",
        "docs/assets/brand/anulum_aaa.svg",
        "docs/assets/brand/anulum_aaa_transparent.png",
        "docs/assets/fortis_studio_logo.jpg",
        "docs/assets/probantia_header.png",
        "docs/assets/protoscience_logo.png",
        "docs/assets/sdae_delivery_status_2026.svg",
        "docs/assets/sdae_differentiators.svg",
        "docs/assets/sdae_group_map.png",
        "docs/assets/sdae_group_map.svg",
        "docs/assets/sdae_partner_entry_map.png",
        "docs/assets/sdae_partner_entry_map.svg",
        "docs/assets/sdae_partner_slide.png",
        "docs/assets/sdae_partner_slide.svg",
        "docs/assets/sdae_process_map.png",
        "docs/assets/sdae_process_map.svg",
        "docs/assets/sdae_process_slide.png",
        "docs/assets/sdae_process_slide.svg",
        "docs/assets/sdae_programme_catalogue.json",
        "docs/assets/sdae_programme_catalogue.json.license",
        "docs/assets/sdae_programme_trajectory.svg",
        "docs/assets/sdae_repository_standard.svg",
        "repository-domain.json.license",
        "schemas/repository-domain.schema.json.license",
        "capability-inventory.json.license",
        ".zenodo.json.license",
        "requirements-dev.in",
        "dependency-provenance.json",
        "dependency-provenance.json.license",
        "docs/index.md",
        "docs/validation-tooling.md",
        "tests/test_dependency_alignment.py",
        "pylock.dev.toml",
        "tests/temporary_directory.py",
        "tests/declared_dependencies.py",
        "tests/test_dead_code_report.py",
        "tests/test_development_lock_export.py",
        "tests/test_discipline_lanes.py",
        "tests/test_properties.py",
        "tools/dead_code_report.py",
        "tests/test_analysis_report.py",
        "tools/analysis_report.py",
        "tests/test_link_report.py",
        "tools/link_report.py",
        "tests/test_api_diff.py",
        "tools/api_diff.py",
        ".github/workflows/pages.yml",
        "tests/test_python_support.py",
        "tests/test_site_workflow.py",
        "tools/site_workflow_rules.py",
        ".github/workflows/benchmarks.yml",
        ".github/workflows/planted-variants.yml",
        ".github/workflows/compatibility.yml",
        "benchmarks/measure.py",
        "docs/tutorials/first-report.md",
        "tests/__snapshots__/test_report_snapshots.ambr",
        "tests/test_measure.py",
        "tests/test_recorded_texts.py",
        "tests/test_report_snapshots.py",
        "tests/test_scheduled_workflows.py",
        "tools/scheduled_workflow_rules.py",
        "requirements-diffoscope.in",
        "requirements-diffoscope.txt",
        "tests/test_release_statements.py",
        "tests/test_release_workflow.py",
        "tools/release_statements.py",
        "tools/release_workflow_rules.py",
        "vulnerability-analyses.json",
        "vulnerability-analyses.json.license",
        ".clusterfuzzlite/Dockerfile",
        ".clusterfuzzlite/build.sh",
        ".clusterfuzzlite/project.yaml",
        ".github/workflows/fuzzing.yml",
        "requirements-fuzz.in",
        "requirements-fuzz.txt",
        "tests/test_fuzz_checks.py",
        "tools/fuzz_checks.py",
        "tests/test_user_journeys.py",
        "tests/test_documentation.py",
        "tests/test_ecosystem_map_consistency.py",
        "tests/test_preflight.py",
        "tests/test_repository_inventory.py",
        "tests/test_repository_metadata.py",
        "tests/test_source_provenance.py",
        "tests/test_workflow_policy.py",
    )
)
PUBLIC_PATHS = REQUIRED_PATHS | frozenset(
    (
        "LICENSES/AGPL-3.0-or-later.txt",
        "LICENSES/LicenseRef-Owner-Supplied-Emblem.txt",
        "LICENSES/MPL-2.0.txt",
        "vendor/axe-core-4.14.1/LICENSE",
        "vendor/axe-core-4.14.1/axe.min.js",
        "native-tool-provenance.json",
        "native-tool-provenance.json.license",
        "requirements-rejection.in",
        "requirements-rejection.txt",
        "tests/test_command_runner.py",
        "tests/test_process_exit.py",
        "tests/test_documentation_html.py",
        "tests/test_documentation_policy.py",
        "tests/test_documentation_hooks.py",
        "tests/test_native_tools.py",
        "tests/test_preflight_checks.py",
        "tests/test_repository_git.py",
        "tests/test_repository_policy.py",
        "tests/test_repository_tree.py",
        "tests/test_workflow_rules.py",
        "tests/test_workflow_yaml.py",
        "tools/bootstrap_native_tools.py",
        "tools/check_accessibility.py",
        "tests/test_accessibility.py",
        "lychee.toml",
        "codecov.yml",
        ".devcontainer/devcontainer.json",
        ".devcontainer/devcontainer.json.license",
        ".devcontainer/setup.sh",
        "tests/test_devcontainer.py",
        "tools/osv_audit.py",
        "tests/test_osv_audit.py",
        "tools/project_environment.py",
        "tests/test_project_environment.py",
        "tools/command_runner.py",
        "tools/process_exit.py",
        "tools/documentation_html.py",
        "tools/documentation_policy.py",
        "tools/documentation_hooks.py",
        "tools/preflight_checks.py",
        "tools/repository_git.py",
        "tools/repository_policy.py",
        "tools/repository_tree.py",
        "tools/workflow_rules.py",
        "tools/workflow_yaml.py",
        "tools/ci_shards.py",
        "tools/shard_observations.py",
        "tests/test_ci_shards.py",
        "tests/test_shard_observations.py",
        "tools/release_check.py",
        "tests/test_release_check.py",
        ".github/workflows/publish.yml",
        ".github/workflows/release-build.yml",
        "docs/api/command.md",
        "docs/api/describe.md",
        "docs/api/experiments.md",
        "docs/api/proposal.md",
        "docs/api/spend.md",
        "docs/api/spend-collectors.md",
        "docs/tutorials/account-for-spend.md",
        "docs/tutorials/ask-an-experiment.md",
        "docs/tutorials/propose-a-change.md",
        "schemas/probantia.spend_entry.v1.schema.json",
        "schemas/probantia.spend_entry.v1.schema.json.license",
        "schemas/probantia.model_update.v1.schema.json",
        "schemas/probantia.model_update.v1.schema.json.license",
        "src/probantia/_command_report.py",
        "src/probantia/_regular_files.py",
        "src/probantia/_source_lines.py",
        "src/probantia/_spend_files.py",
        "src/probantia/_spend_form.py",
        "src/probantia/_spend_rules.py",
        "src/probantia/schemas/spend_entry.v1.schema.json",
        "src/probantia/schemas/spend_entry.v1.schema.json.license",
        "src/probantia/schemas/model_update.v1.schema.json",
        "src/probantia/schemas/model_update.v1.schema.json.license",
        "src/probantia/experiment_command.py",
        "src/probantia/experiments.py",
        "src/probantia/model_update.py",
        "src/probantia/update_command.py",
        "src/probantia/update_error.py",
        "src/probantia/update_json.py",
        "src/probantia/spend.py",
        "src/probantia/spend_command.py",
        "src/probantia/spend_entry.py",
        "src/probantia/spend_error.py",
        "src/probantia/spend_ledger.py",
        "src/probantia/spend_meter.py",
        "src/probantia/spend_record.py",
        "src/probantia/spend_sources.py",
        "tests/spend_documents.py",
        "tests/test_experiment_command.py",
        "tests/test_experiments.py",
        "tests/test_model_update.py",
        "tests/test_update_command.py",
        "tests/test_update_json.py",
        "tests/update_documents.py",
        "tests/weighings.py",
        "tests/test_spend.py",
        "tests/test_spend_command.py",
        "tests/test_spend_entry.py",
        "tests/test_spend_meter.py",
        "tests/test_spend_properties.py",
        "tests/test_spend_record.py",
        "tests/test_spend_schema.py",
        "tests/test_spend_sources.py",
        "docs/package.md",
        "src/probantia/__init__.py",
        "src/probantia/_strict_json.py",
        "src/probantia/command.py",
        "src/probantia/describe.py",
        "src/probantia/descriptor.json",
        "src/probantia/descriptor.json.license",
        "src/probantia/py.typed",
        "tests/test_capability_grounding.py",
        "tests/test_command.py",
        "tests/test_describe.py",
        "tests/test_guard_mutation.py",
        "tests/test_release_assets.py",
        "tests/test_repro_build.py",
        "tests/test_runtime_dependencies.py",
        "tests/test_strict_json.py",
        "tests/test_wheel_boundary.py",
        "tools/capability_grounding.py",
        "tools/guard_mutation.py",
        "tools/guard_mutation_equivalents.json",
        "tools/guard_mutation_equivalents.json.license",
        "tools/guard_mutation_expectations.json",
        "tools/guard_mutation_expectations.json.license",
        "tools/release_assets.py",
        "tools/codemeta.py",
        "tests/test_codemeta.py",
        "codemeta.json",
        "codemeta.json.license",
        "tools/repro_build.py",
        "tools/runtime_dependencies.py",
        "tools/wheel_boundary.py",
        "tools/wheel_boundary_cases.json",
        "tools/wheel_boundary_cases.json.license",
        ".semgrep.yml",
        ".vale.ini",
        ".vale/styles/House/British.yml",
        ".vale/styles/House/Promotional.yml",
        ".yamllint.yml",
        ".github/workflows/dependency-review.yml",
        ".github/workflows/semgrep.yml",
        "MAINTAINERS.md",
        "SECURITY-INSIGHTS.yml",
        "tests/test_changelog_fragments.py",
        "tests/test_commit_subject.py",
        "tests/test_download_retries.py",
        "tests/test_security_insights.py",
        "tests/test_outside_settings.py",
        "tests/test_semgrep.py",
        "tests/test_shell_check.py",
        "tools/check_commit_subject.py",
        "tools/semgrep_check.sh",
        ".github/workflows/proofs.yml",
        "docs/proofs.md",
        "proofs/Cases.lean",
        "proofs/FalseTable.lean",
        "proofs/lakefile.toml",
        "proofs/lean-toolchain",
        "proofs/Proofs/Audit.lean",
        "proofs/Proofs/Canonical.lean",
        "proofs/Proofs/Describe.lean",
        "proofs/Proofs/ExitCode.lean",
        "proofs/Proofs/Integers.lean",
        "tests/proved_cases.json",
        "tests/proved_cases.json.license",
        "tests/test_proofs.py",
        "tests/test_proved_functions.py",
        "tools/lean_proofs.sh",
        "workflow-provenance.json",
        "workflow-provenance.json.license",
        "docs/ecosystem.md",
        "docs/api/cycle.md",
        "docs/api/dry-cycle.md",
        "docs/api/events.md",
        "docs/assets/probantia_cycle_steps.svg",
        "docs/cycle-steps.md",
        "docs/tutorials/follow-a-cycle.md",
        "schemas/probantia.stage_transition.v1.schema.json",
        "schemas/probantia.stage_transition.v1.schema.json.license",
        "src/probantia/_closed_object.py",
        "src/probantia/_history_file.py",
        "src/probantia/_judgement.py",
        "src/probantia/_recording.py",
        "src/probantia/_scenarios.py",
        "src/probantia/_standing.py",
        "src/probantia/cycle.py",
        "src/probantia/cycle_command.py",
        "src/probantia/dry_cycle.py",
        "src/probantia/event_json.py",
        "src/probantia/events.py",
        "src/probantia/schemas/stage_transition.v1.schema.json",
        "src/probantia/schemas/stage_transition.v1.schema.json.license",
        "src/probantia/state.py",
        "src/probantia/steps.py",
        "src/probantia/synthetic.py",
        "docs/api/run.md",
        "docs/tutorials/start-a-run.md",
        "docs/api/unattended-steps.md",
        "docs/tutorials/close-a-cycle.md",
        "docs/api/cycle-programs.md",
        "docs/api/planted-cycles.md",
        "src/probantia/planted_cycles.py",
        "tests/test_planted_cycles.py",
        "tests/test_planted_variants.py",
        "tests/planted_variants.py",
        "tests/whole_cycles.py",
        "schemas/probantia.act_record.v1.schema.json",
        "schemas/probantia.act_record.v1.schema.json.license",
        "schemas/probantia.study_terms.v1.schema.json",
        "schemas/probantia.study_terms.v1.schema.json.license",
        "src/probantia/schemas/act_record.v1.schema.json",
        "src/probantia/schemas/act_record.v1.schema.json.license",
        "src/probantia/schemas/study_terms.v1.schema.json",
        "src/probantia/schemas/study_terms.v1.schema.json.license",
        "src/probantia/_cycle_view.py",
        "src/probantia/_time_stamp.py",
        "src/probantia/_history_stamp.py",
        "src/probantia/admission_program.py",
        "src/probantia/report_programs.py",
        "src/probantia/run_programs.py",
        "src/probantia/study_terms.py",
        "tests/test_cycle_programs.py",
        "tests/test_run_programs.py",
        "tests/test_study_terms.py",
        "tests/test_time_stamp.py",
        "tests/test_history_stamp.py",
        "tests/time_stamps.py",
        "schemas/probantia.blocker.v1.schema.json",
        "schemas/probantia.blocker.v1.schema.json.license",
        "src/probantia/_tell_process.py",
        "src/probantia/blockers.py",
        "src/probantia/schemas/blocker.v1.schema.json",
        "src/probantia/schemas/blocker.v1.schema.json.license",
        "tests/test_blocker_form.py",
        "tests/test_blockers.py",
        "docs/tutorials/keep-a-cycle.md",
        "schemas/probantia.cycle_roster.v1.schema.json",
        "schemas/probantia.cycle_roster.v1.schema.json.license",
        "src/probantia/_act_process.py",
        "src/probantia/_child_call.py",
        "src/probantia/_new_files.py",
        "src/probantia/act_programs.py",
        "src/probantia/advance.py",
        "src/probantia/cycle_folder.py",
        "src/probantia/roster.py",
        "src/probantia/schemas/cycle_roster.v1.schema.json",
        "src/probantia/schemas/cycle_roster.v1.schema.json.license",
        "tests/plain_programs.py",
        "tests/test_advance.py",
        "tests/test_cycle_folder.py",
        "tests/test_roster_form.py",
        "tests/unattended_cycles.py",
        "schemas/probantia.run_order.v1.schema.json",
        "schemas/probantia.run_order.v1.schema.json.license",
        "src/probantia/_entry_points.py",
        "src/probantia/_harness_call.py",
        "src/probantia/_harness_process.py",
        "src/probantia/_run_grant.py",
        "src/probantia/harnesses.py",
        "src/probantia/run_launch.py",
        "src/probantia/run_order.py",
        "src/probantia/schemas/run_order.v1.schema.json",
        "src/probantia/schemas/run_order.v1.schema.json.license",
        "tests/launches.py",
        "tests/order_documents.py",
        "tests/plain_harness.py",
        "tests/test_harnesses.py",
        "tests/test_launch_command.py",
        "tests/test_run_launch.py",
        "tests/test_run_order.py",
        "docs/tutorials/record-a-run.md",
        "schemas/probantia.run_record.v1.schema.json",
        "schemas/probantia.run_record.v1.schema.json.license",
        "src/probantia/_control_group.py",
        "src/probantia/_run_form.py",
        "src/probantia/_run_store.py",
        "src/probantia/folder_image.py",
        "src/probantia/run_check.py",
        "src/probantia/run_command.py",
        "src/probantia/run_error.py",
        "src/probantia/run_folder.py",
        "src/probantia/run_host.py",
        "src/probantia/run_json.py",
        "src/probantia/run_record.py",
        "src/probantia/schemas/run_record.v1.schema.json",
        "src/probantia/schemas/run_record.v1.schema.json.license",
        "tests/real_runs.py",
        "tests/run_documents.py",
        "tests/test_control_group.py",
        "tests/test_folder_image.py",
        "tests/test_run_check.py",
        "tests/test_run_command.py",
        "tests/test_run_folder.py",
        "tests/test_run_host.py",
        "tests/test_run_json.py",
        "tests/cycle_documents.py",
        "tests/published_pages.py",
        "tests/test_cycle.py",
        "tests/test_cycle_command.py",
        "tests/test_cycle_properties.py",
        "tests/test_cycle_rules.py",
        "tests/test_dry_cycle.py",
        "tests/test_event_json.py",
        "tests/test_program_trust.py",
        "tests/test_steps.py",
    )
)

#: The recorded reports of one test module. The snapshot library writes and reads the file as a whole, so it has no header.
RECORDED_TEXTS = re.compile(r"tests/__snapshots__/test_[a-z0-9_]+\.ambr")

#: A block of code in the changelog, every heading of the second level outside one, and the form a section has.
_FENCED = re.compile(r"(?ms)^(`{3,}|~{3,})[^\n]*\n.*?^\1[`~]*[ \t]*$")
_SECOND_LEVEL = re.compile(r"(?m)^ {0,3}##(?:[ \t]+(.*))?$")
_BRACKETED = re.compile(r"\[([^\]]*)\](.*)")

#: A changelog fragment, the entry of one user-visible change that a release compiles into CHANGELOG.md. Fragments come
#: and go with every change, so the public tree admits them by this form instead of by name.
CHANGELOG_FRAGMENT = re.compile(
    r"changelog\.d/[a-z0-9]+(?:-[a-z0-9]+)*\.(?:added|changed|fixed|removed|security)\.md"
)

SELECTED_CONFIGURATION = {
    ".gitignore": "83d6ca0d14c6c9e31b60728a8874b63ff13961d37a6c5883756566934ddf7f4c",
    ".gitattributes": "40fa08c23c58b076e3b797b97ea2e7279718f19718528b3ea8dc342836c44986",
    ".github/dependabot.yml": "792ff8fb07366a58bb6d2bc247ddbcf431a3d3c0cc20fb032c12aac68226f42e",
}
DIRECTORIES = frozenset({"LICENSES", "tests"})
EXCLUDED = frozenset(
    {
        ".git",
        ".venv",
        ".tool-cache",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "site",
        "dist",
        "build",
        "node_modules",
        "target",
        "docs/internal",
    }
)
FORBIDDEN_NAMES = frozenset(
    {
        ".coordination",
        "04_ARCANE_SAPIENCE",
        "agentic-shared",
        "agentic_project_memory",
        "agentic_group_memory",
        "AGENTS.md",
        "CLAUDE.md",
        "CODEX.md",
        "GEMINI.md",
        "GROK.md",
        "KIMI.md",
        "CREDENTIALS.md",
        "BACKUP",
        "ARCHIVE",
    }
)
MAX_FILE_BYTES = 4_194_304
#: The bound on the files and folders that a check visits. Each of them must be a known one besides.
MAX_ENTRIES = 1024


@dataclass(frozen=True)
class InventoryIssue:
    """Locate an inventory diagnosis without exposing received contents.

    Parameters
    ----------
    path : str
        Repository-relative input or fixed operation name.
    code : str
        Authored diagnosis.
    exit_code : int
        Refusal, unavailability or invocation/configuration failure.
    """

    path: str
    code: str
    exit_code: int = 2


@dataclass(frozen=True)
class InventoryReport:
    """Describe generation or independent complete-tree inspection.

    Parameters
    ----------
    reasons : tuple of InventoryIssue
        All fixed diagnoses, in deterministic order.
    operation : str
        Generate or verify; generation never qualifies the complete tree.
    """

    reasons: tuple[InventoryIssue, ...]
    operation: str

    @property
    def exit_code(self) -> int:
        """Return configuration, availability, refusal, then success precedence."""
        return max((x.exit_code for x in self.reasons), default=0)

    def as_dict(self) -> dict[str, object]:
        """Return only the requested repository-infrastructure result."""
        return {
            "gate": "repository_inventory",
            "scope": (
                "validated_metadata_generation"
                if self.operation == "generate"
                else "initial_repository_tree_and_index"
            ),
            "operation": self.operation,
            "status": {0: "pass", 2: "refused", 3: "unavailable", 4: "invalid"}[self.exit_code],
            "reasons": [{"path": x.path, "code": x.code} for x in self.reasons],
        }


def release_headings(text: str) -> list[tuple[str, str]] | None:
    """Return the name and the rest of every section heading of the changelog.

    Parameters
    ----------
    text : str
        The changelog source.

    Returns
    -------
    list of tuple of str, or None
        ``Unreleased`` or a version, and what follows its brackets, in the order of the file. None when a
        heading of the second level has another form.
    """
    prose = _FENCED.sub("", text)
    headings = [_BRACKETED.fullmatch(heading) for heading in _SECOND_LEVEL.findall(prose)]
    found = [(match.group(1), match.group(2)) for match in headings if match is not None]
    return found if len(found) == len(headings) else None


def changelog_fragments(root: Path) -> frozenset[str]:
    """Return the names of the changelog fragments that await the next release.

    Parameters
    ----------
    root : pathlib.Path
        Repository checkout.

    Returns
    -------
    frozenset of str
        Repository-relative names; empty without a fragment directory, whose absence the tree check reports. A
        directory that cannot be read is named itself, so every reader of the names refuses it.
    """
    try:
        names = [f"changelog.d/{path.name}" for path in (root / "changelog.d").iterdir()]
    except FileNotFoundError:
        return frozenset()
    except OSError:
        return frozenset({"changelog.d"})
    return frozenset(name for name in names if CHANGELOG_FRAGMENT.fullmatch(name))


def admit_root(root: Path) -> Path | InventoryIssue:
    """Normalize a caller root and refuse invalid names or linked ancestors.

    Parameters
    ----------
    root : pathlib.Path
        Caller-selected checkout.

    Returns
    -------
    pathlib.Path or InventoryIssue
        Absolute lexical path, or a controlled diagnostic.
    """
    try:
        str(root).encode("utf-8")
        if "\0" in str(root):
            raise ValueError("invalid name")
        root = Path(os.path.abspath(root))
        if any(p.is_symlink() for p in (root, *root.parents)):
            return InventoryIssue("repository_root", "root_link_refused")
    except (UnicodeError, ValueError):
        return InventoryIssue("invocation", "invalid_root", 4)
    return root


def read_inventory_input(root: Path, name: str) -> bytes | InventoryIssue:
    """Read one fixed regular input without following a linked parent.

    Parameters
    ----------
    root : pathlib.Path
        Admitted absolute repository.
    name : str
        Maintained relative input name, never a received path selector.

    Returns
    -------
    bytes or InventoryIssue
        At most four MiB, or a fixed located diagnosis.
    """
    path = root / name
    if any(p.is_symlink() for p in (path, *path.parents)):
        return InventoryIssue(name, "input_link_refused")
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            return InventoryIssue(name, "input_not_regular")
        with path.open("rb") as stream:
            data = stream.read(MAX_FILE_BYTES + 1)
    except OSError:
        return InventoryIssue(name, "input_unavailable", 3)
    if len(data) > MAX_FILE_BYTES:
        return InventoryIssue(name, "input_limit_exceeded")
    return data


def inspect_repository_configuration(root: Path) -> tuple[InventoryIssue, ...]:
    """Verify selected initial ignore, file-attribute and update-policy bytes.

    Parameters
    ----------
    root : pathlib.Path
        Caller-selected checkout; no received configuration chooses policy.

    Returns
    -------
    tuple of InventoryIssue
        Every unavailable or unselected configuration input. Exact ignore-byte
        selection complements native probes, which alone cannot establish the
        ignore result for every possible private filename.
    """
    admitted = admit_root(root)
    if isinstance(admitted, InventoryIssue):
        return (admitted,)
    reasons: list[InventoryIssue] = []
    for name, digest in SELECTED_CONFIGURATION.items():
        raw = read_inventory_input(admitted, name)
        if isinstance(raw, InventoryIssue):
            reasons.append(raw)
        elif hashlib.sha256(raw).hexdigest() != digest:
            reasons.append(InventoryIssue(name, "configuration_not_selected"))
    return tuple(reasons)
