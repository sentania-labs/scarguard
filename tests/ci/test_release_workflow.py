"""Regression tests for the GitHub Release publication steps in release.yml."""
from __future__ import annotations

import copy
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
RELEASE_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "release.yml"
VERIFY_TAG_SCRIPT = REPO_ROOT / ".github" / "scripts" / "verify-release-tag.sh"
RELEASE_BODY_SCRIPT = REPO_ROOT / ".github" / "scripts" / "build-release-body.py"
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


def _git(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _commit(cwd: Path, name: str) -> str:
    (cwd / name).write_text(name)
    _git(cwd, "add", name)
    _git(cwd, "commit", "-m", name)
    return _git(cwd, "rev-parse", "HEAD")


@pytest.fixture
def tag_repos(tmp_path: Path) -> tuple[Path, Path]:
    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    _git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    _git(tmp_path, "clone", str(origin), str(work))
    _git(work, "checkout", "-b", "main")
    _commit(work, "base")
    _git(work, "push", "origin", "main")
    return origin, work


def _run_gate(work: Path, tag: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "TAG": tag}
    return subprocess.run(
        ["bash", str(VERIFY_TAG_SCRIPT)],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
    )


def test_tag_gate_accepts_annotated_tag(tag_repos: tuple[Path, Path]) -> None:
    _, work = tag_repos
    _commit(work, "release")
    _git(work, "push", "origin", "main")
    _git(work, "tag", "-a", "v1.0.0", "-m", "release")
    _git(work, "push", "origin", "v1.0.0")
    result = _run_gate(work, "v1.0.0")
    assert result.returncode == 0, result.stderr


def test_tag_gate_rejects_lightweight_tag(tag_repos: tuple[Path, Path]) -> None:
    _, work = tag_repos
    _commit(work, "release")
    _git(work, "push", "origin", "main")
    _git(work, "tag", "v1.0.1")
    _git(work, "push", "origin", "v1.0.1")
    result = _run_gate(work, "v1.0.1")
    assert result.returncode != 0
    assert "not an annotated tag" in result.stderr


def test_tag_gate_rejects_missing_tag(tag_repos: tuple[Path, Path]) -> None:
    _, work = tag_repos
    result = _run_gate(work, "v9.9.9")
    assert result.returncode != 0


def test_create_release_uses_org_tag_to_release_action_with_digests() -> None:
    workflow = _load_release_workflow()
    job = workflow["jobs"]["create-release"]

    needs = job.get("needs", [])
    if isinstance(needs, str):
        needs = [needs]
    assert {"publish-release-digests", "release-detector", "release-detector-x86"} <= set(needs)
    assert "update-benchmarks" not in needs
    producer_uploads = [
        step["with"]
        for step in workflow["jobs"]["publish-release-digests"]["steps"]
        if "actions/upload-artifact@" in str(step.get("uses", ""))
    ]
    assert len(producer_uploads) == 1
    assert job.get("permissions", {}).get("contents") == "write"

    steps = job.get("steps", [])
    download_steps = [
        step for step in steps if "actions/download-artifact@" in str(step.get("uses", ""))
    ]
    assert len(download_steps) == 1
    assert SHA_PIN_RE.search(download_steps[0]["uses"])
    assert download_steps[0].get("with", {}).get("name") == producer_uploads[0]["name"]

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
    assert with_block.get("files") == producer_uploads[0]["path"]
    assert not any("softprops/action-gh-release" in str(step.get("uses", "")) for step in steps)


def test_release_body_script_renders_images_and_benchmark_rows(tmp_path: Path) -> None:
    env = {
        **os.environ,
        "TAG": "v1.2.3",
        "OWNER": "example",
        "ORIN_BENCH": '{"arch": "arm64", "device": "cuda", "gpu": "Orin", "fps": 30}',
        "X86_BENCH": '{"arch": "amd64", "device": "cpu", "cpu": "Xeon", "fps": 5}',
    }
    subprocess.run(
        ["python3", str(RELEASE_BODY_SCRIPT)],
        cwd=tmp_path,
        env=env,
        check=True,
        capture_output=True,
    )
    lines = (tmp_path / "release_body.md").read_text(encoding="utf-8").splitlines()
    assert "| web | `ghcr.io/example/scarguard-web:v1.2.3` | amd64, arm64 |" in lines
    assert "| arm64 | cuda | Orin | 30 | GPU inference |" in lines
    assert "| amd64 | cpu | Xeon | 5 | CPU fallback |" in lines
