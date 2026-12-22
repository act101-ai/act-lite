import json
import os
import re
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / "docs/ci-skills-handoff/n12.json"
REPOSITORY = "https://github.com/act101-ai/skills.git"
CHECKS = [
    ["python3", "-m", "unittest", "discover", "-s", "tests/skills", "-p", "test_skill_text.py", "-k", "test_citations_resolve", "-v"],
    ["python3", "-m", "unittest", "discover", "-s", "tests/skills", "-p", "test_skill_text.py", "-k", "test_commands_match_the_tool", "-v"],
    ["python3", "-m", "unittest", "discover", "-s", "tests/skills", "-p", "test_work_graph.py", "-k", "test_valid_graph_passes", "-v"],
    ["python3", "-m", "unittest", "discover", "-s", "tests/skills", "-p", "test_work_graph.py", "-k", "test_cycle_refused", "-v"],
]


def run(argv, cwd):
    result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=10,
                            env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"})
    if result.returncode:
        raise ValueError(f"command failed: {argv}: {result.stderr}")
    return result.stdout + result.stderr


def verify(evidence, root=ROOT):
    if evidence.get("repository") != REPOSITORY:
        raise ValueError("wrong repository")
    checkout = Path(evidence.get("checkout", ""))
    if not checkout.is_dir():
        raise ValueError("missing checkout")
    git = lambda *args: run(["git", *args], checkout).strip()
    revision = evidence.get("revision", "")
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or git("rev-parse", "HEAD") != revision:
        raise ValueError("wrong revision")
    if git("remote", "get-url", "origin") != REPOSITORY or git("status", "--porcelain"):
        raise ValueError("wrong or dirty checkout")
    rows = evidence.get("checks", [])
    if [row.get("argv") for row in rows] != CHECKS or any(
        row.get("result") != 0 or row.get("tests") != 1 or row.get("output") != "OK" for row in rows
    ):
        raise ValueError("missing or failed check evidence")
    paths = sorted(p.relative_to(root).as_posix() for p in (root / "plugin/skills").rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths += sorted(p.relative_to(root).as_posix() for p in (root / "tests/skills").glob("test_*.py") if not p.name.startswith("test_ci_handoff_"))
    tracked = git("ls-files", "plugin/skills", "tests/skills").splitlines()
    if sorted(paths) != sorted(tracked) or sorted(paths) != sorted(evidence.get("paths", [])):
        raise ValueError("inventory differs")
    for path in paths:
        if (root / path).read_bytes() != (checkout / path).read_bytes():
            raise ValueError(f"retained copy differs: {path}")
    skills = sorted((checkout / "plugin/skills").glob("*/SKILL.md"))
    if [p.parent.name for p in skills] != evidence.get("skills"):
        raise ValueError("skill discovery differs")
    for skill in skills:
        if not re.search(r"(?m)^name: " + re.escape(skill.parent.name) + r"\s*$", skill.read_text()):
            raise ValueError(f"invalid skill name: {skill}")
    for row in rows:
        output = run(row["argv"], checkout)
        if not re.search(r"Ran 1 test in", output) or not re.search(r"(?m)^OK$", output):
            raise ValueError("behavior check did not pass one test")


class HandoffTest(unittest.TestCase):
    def test_external_handoff(self):
        verify(json.loads(HANDOFF.read_text()))

    def test_missing_and_failed_evidence(self):
        evidence = json.loads(HANDOFF.read_text())
        for change in ({"repository": "wrong"}, {"checkout": "/missing/checkout"},
                       {"revision": "0" * 40}, {"checks": []},
                       {"checks": [dict(row, result=1) for row in evidence["checks"]]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(evidence | change)

    def test_missing_and_failed_behavior(self):
        evidence = json.loads(HANDOFF.read_text())
        original = run
        def failing(argv, cwd):
            if argv[0] == "python3":
                return "Ran 0 tests in 0.000s\nOK\n"
            return original(argv, cwd)
        with patch(__name__ + ".run", side_effect=failing), self.assertRaises(ValueError):
            verify(evidence)
