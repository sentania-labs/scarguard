"""Regression tests for the GitHub Release publication steps in release.yml."""
from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
RELEASE_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "release.yml"
SHA_PIN_RE = re.compile(r"@([0-9a-f]{40})$")


class WorkflowLoader(yaml.SafeLoader):
    """YAML loader that preserves GitHub Actions' ``on`` key as a string."""


WorkflowLoader.yaml_implicit_resolvers = copy.deepcopy(yaml.SafeLoader.yaml_implicit_resolvers)
for resolver_key, resolvers in WorkflowLoader.yaml_implicit_resolvers.items():
    WorkflowLoader.yaml_implicit_resolvers[resolver_key] = [
        resolver for resolver in resolvers if resolver[0] != "tag:yaml.org,2002:bool"
    ]


def _load_release_workflow() -> dict[str, Any]:
    workflow = yaml.load(RELEASE_WORKFLOW.read_text(encoding="utf-8"), Loader=WorkflowLoader)
    assert isinstance(workflow, dict)
    return workflow


def test_release_workflow_has_per_ref_concurrency() -> None:
    workflow = _load_release_workflow()
    concurrency = workflow.get("concurrency")
    assert isinstance(concurrency, dict)
    assert concurrency.get("group") == "release-${{ github.ref }}"
    assert str(concurrency.get("cancel-in-progress")).lower() == "false"


def test_tag_gate_checks_annotated_tag_and_main_ancestry() -> None:
    workflow = _load_release_workflow()
    steps_text = "\n".join(str(step) for step in workflow["jobs"]["tag-gate"]["steps"])
    assert "git cat-file -t" in steps_text
    assert "git merge-base --is-ancestor" in steps_text
    assert "origin/main" in steps_text


def test_create_release_uses_org_tag_to_release_action_with_digests() -> None:
    workflow = _load_release_workflow()
    job = workflow["jobs"]["create-release"]

    needs = job.get("needs", [])
    if isinstance(needs, str):
        needs = [needs]
    assert "publish-release-digests" in needs
    assert "update-benchmarks" not in needs
    assert job.get("permissions", {}).get("contents") == "write"

    steps = job.get("steps", [])
    download_steps = [
        step for step in steps if "actions/download-artifact@" in str(step.get("uses", ""))
    ]
    assert len(download_steps) == 1
    assert SHA_PIN_RE.search(download_steps[0]["uses"])
    assert download_steps[0].get("with", {}).get("name") == "release-digests"

    release_steps = [
        step
        for step in steps
        if str(step.get("uses", "")).startswith(
            "sentania-labs/.github/.github/actions/tag-to-release@"
        )
    ]
    assert len(release_steps) == 1
    assert SHA_PIN_RE.search(release_steps[0]["uses"])
    with_block = release_steps[0].get("with", {})
    assert with_block.get("tag") == "${{ github.ref_name }}"
    assert with_block.get("files") == "release-digests.json"
    assert not any("softprops/action-gh-release" in str(step.get("uses", "")) for step in steps)


def test_promote_latest_gates_on_tag_to_release_is_latest() -> None:
    workflow = _load_release_workflow()
    job = workflow["jobs"]["promote-latest"]
    needs = job.get("needs", [])
    if isinstance(needs, str):
        needs = [needs]
    assert "publish-release-digests" in needs
    assert "create-release" in needs
    assert job.get("if") == "needs.create-release.outputs.is-latest == 'true'"
