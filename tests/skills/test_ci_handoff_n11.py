import json
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / "docs/ci-skills-handoff/n11.json"


def verify(evidence):
    required = {"repository", "checkout", "revision", "default_branch", "commands",
                "visibility", "access", "setup_results"}
    if not required <= evidence.keys():
        raise ValueError("missing evidence")
    if evidence["repository"] != "https://github.com/act101-ai/skills.git":
        raise ValueError("wrong repository")
    if evidence["visibility"] != "PRIVATE" or evidence["access"] != "active organization admin":
        raise ValueError("missing access evidence")
    setup = evidence["setup_results"]
    if len(setup) != 4 or any(not row.get("command") or row.get("result") != 0
                              or not row.get("output") for row in setup):
        raise ValueError("missing or failed setup evidence")
    checkout = Path(evidence["checkout"])
    if not checkout.is_dir():
        raise ValueError("missing checkout")
    def git(*args):
        return subprocess.run(["git", "-C", str(checkout), *args], check=True,
                              capture_output=True, text=True, timeout=10).stdout.strip()
    if git("remote", "get-url", "origin") != evidence["repository"]:
        raise ValueError("wrong checkout identity")
    revision = evidence["revision"]
    if len(revision) != 40 or git("rev-parse", "HEAD") != revision:
        raise ValueError("wrong revision")
    if git("status", "--porcelain"):
        raise ValueError("checkout is dirty")
    if git("symbolic-ref", "--short", "HEAD") != evidence["default_branch"]:
        raise ValueError("wrong branch")
    commands = evidence["commands"]
    if commands != [{"argv": ["git", "show", "--format=", "--name-only", "HEAD"],
                     "result": 0, "output": "README.md"}]:
        raise ValueError("missing or failed command evidence")
    result = subprocess.run(commands[0]["argv"], cwd=checkout, check=True,
                            capture_output=True, text=True, timeout=10)
    if result.stdout.strip() != commands[0]["output"]:
        raise ValueError("command output differs")
    if not (checkout / "README.md").is_file():
        raise ValueError("missing initial file")


class HandoffTest(unittest.TestCase):
    def test_external_handoff(self):
        verify(json.loads(HANDOFF.read_text()))

    def test_success_and_invalid_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            def git(*args):
                return subprocess.run(["git", "-C", directory, *args], check=True,
                                      capture_output=True, text=True).stdout.strip()
            git("init", "-b", "main")
            git("config", "user.name", "Test")
            git("config", "user.email", "test@example.invalid")
            git("remote", "add", "origin", "https://github.com/act101-ai/skills.git")
            (path / "README.md").write_text("Initial repository\n")
            git("add", "README.md")
            git("commit", "-m", "Initial")
            evidence = {"repository": "https://github.com/act101-ai/skills.git",
                        "checkout": directory, "revision": git("rev-parse", "HEAD"),
                        "default_branch": "main", "visibility": "PRIVATE",
                        "access": "active organization admin",
                        "setup_results": [{"command": "setup", "result": 0, "output": "ok"}] * 4,
                        "commands": [{"argv": ["git", "show", "--format=", "--name-only", "HEAD"], "result": 0, "output": "README.md"}]}
            verify(evidence)
            for change in ({"commands": []}, {"revision": "0" * 40},
                           {"checkout": str(path / "missing")},
                           {"commands": [{"result": 1}]}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    verify(evidence | change)
