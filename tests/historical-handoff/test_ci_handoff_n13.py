import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / "docs/ci-skills-handoff/n13.json"
REPOSITORY = "https://github.com/act101-ai/skills.git"
REVISION = "ae2108d6052eede85794a36337baa39712a5cc63"
SKILLS = {"audit-debt", "define-work", "deliver-work", "diagnose-defect", "execute-work", "map-repo", "plan-work", "review-change", "take-it-from-here", "work-graph"}


def run(argv, cwd, env=None):
    return subprocess.run(argv, cwd=cwd, env=env, text=True, capture_output=True, timeout=8)


def verify(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["repository"] == REPOSITORY and data["revision"] == REVISION
    assert data["installer_version"] == "1.12.1"
    assert data["install_argv"] == ["npx", "skills@latest", "add", "act101-ai/skills", "--agent", "claude-code", "--skill", "*", "--copy", "--yes"]
    assert data["remove_argv"] == ["npx", "skills@latest", "remove", "--all", "--agent", "claude-code", "--yes"]
    assert data["install_result"] == data["remove_result"] == 0
    assert data["discovered"] == data["removed"] == len(SKILLS)
    assert "not proven" in data["qualification"]
    assert data["rewrite"] == "https://github.com/act101-ai/skills[.git] -> file:///tmp/n13-mirror.git"
    checkout = Path(data["checkout"])
    installed = Path(data["installed_copy"])
    removed = Path(data["removed_project"])
    assert checkout.is_dir() and installed.is_dir() and removed.is_dir()
    for argv, expected in [(["git", "remote", "get-url", "origin"], REPOSITORY), (["git", "rev-parse", "HEAD"], REVISION), (["git", "status", "--porcelain"], "")]:
        result = run(argv, checkout)
        assert result.returncode == 0 and result.stdout.strip() == expected
    package = json.loads(Path(data["installer_package"]).read_text())
    assert package["name"] == "skills" and package["version"] == data["installer_version"]
    mirror = Path(data["mirror"])
    assert mirror == Path("/tmp/n13-mirror.git") and mirror.is_dir()
    assert all(not p.stat().st_mode & 0o222 for p in [mirror, *mirror.rglob("*")])
    for argv, expected in [(["git", "--git-dir", str(mirror), "rev-parse", "HEAD"], REVISION), (["git", "--git-dir", str(mirror), "config", "--get", "remote.origin.url"], REPOSITORY)]:
        result = run(argv, checkout)
        assert result.returncode == 0 and result.stdout.strip() == expected
    config = Path(data["git_config"])
    result = run(["git", "config", "--file", str(config), "--get-all", "url.file:///tmp/n13-mirror.git.insteadOf"], checkout)
    assert result.returncode == 0 and set(result.stdout.splitlines()) == {REPOSITORY, REPOSITORY.removesuffix(".git")}
    source = checkout / "plugin/skills"
    assert {p.name for p in source.iterdir()} == SKILLS
    assert {p.name for p in installed.iterdir()} == SKILLS
    expected = {p.relative_to(source) for p in source.rglob("*") if p.is_file()}
    actual = {p.relative_to(installed) for p in installed.rglob("*") if p.is_file()}
    assert expected == actual
    for name in expected:
        assert not (installed / name).is_symlink()
        assert (source / name).read_bytes() == (installed / name).read_bytes()
    assert not any((removed / ".claude/skills").rglob("SKILL.md"))
    for skill in ("audit-debt", "map-repo", "review-change"):
        text = (installed / skill / "SKILL.md").read_text()
        assert "command -v act-lite" in text and "If neither" in text
    return installed


def graph_fixture(root, cyclic):
    (root / "nodes").mkdir()
    contract = "# node\n\n**Spec:** spec.md §1\n**Files:** —\n**Consumes:** —\n**Produces:** —\n**Acceptance:** `make test` → pass\n\n## Plan\n"
    for name in ("N1", "N2"):
        (root / "nodes" / f"{name}.md").write_text(contract)
    dep = "N2" if cyclic else "—"
    graph = ("# Test Work Graph\n\n<!-- work-graph -->\n\n**Goal:** test.\n**Authority:** spec.md\n"
             "**Run:** parallel=3 · worktrees=.worktrees/test/ · disk-per-node=—\n"
             "## Nodes\n\n| ID | Node | Depends | State | Capability | Refs |\n"
             "|----|------|---------|-------|------------|------|\n"
             f"| N1 | Node N1 | {dep} | TODO | implementation | — |\n"
             "| N2 | Node N2 | N1 | TODO | implementation | — |\n\n"
             "## Log\n\n| Date | Event |\n|------|-------|\n| 2026-10-21 | Graph created. |\n")
    (root / "graph.md").write_text(graph)
    return root / "graph.md"


class HandoffTest(unittest.TestCase):
    def test_independent_delivery(self):
        installed = verify(HANDOFF)
        script = installed / "work-graph/scripts/work_graph.py"
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            env = {"HOME": str(base), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}
            for tool in ("act-lite", "act101"):
                self.assertNotEqual(run(["sh", "-c", 'command -v "$1"', "sh", tool], base, env).returncode, 0)
            for cyclic in (False, True):
                case = base / str(cyclic)
                case.mkdir()
                graph = graph_fixture(case, cyclic)
                result = run([sys.executable, str(script), "check", str(graph)], base, env)
                self.assertEqual(result.returncode, int(cyclic), result.stdout + result.stderr)
                if cyclic:
                    self.assertIn("cycle", result.stdout.lower())

    def test_missing_failed_and_malformed_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            with self.assertRaises(FileNotFoundError):
                verify(path)
            path.write_text("not json")
            with self.assertRaises(ValueError):
                verify(path)
            data = json.loads(HANDOFF.read_text())
            data["install_result"] = 1
            path.write_text(json.dumps(data))
            with self.assertRaises(AssertionError):
                verify(path)
