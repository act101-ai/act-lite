import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("compose-skills.py")


class CompositionTest(unittest.TestCase):
    def test_update_check_drift_and_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            subprocess.run(["git", "init", "-q", str(source)], check=True)
            subprocess.run(["git", "-C", str(source), "remote", "add", "origin", "https://example.invalid/skills.git"], check=True)
            skills = [f"skill-{i}" for i in range(14)]
            for name in skills:
                path = source / "plugin/skills" / name
                path.mkdir(parents=True)
                (path / "SKILL.md").write_text(name)
            subprocess.run(["git", "-C", str(source), "add", "."], check=True)
            env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                       GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
            subprocess.run(["git", "-C", str(source), "commit", "-qm", "fixture"], check=True, env=env)
            revision = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
            dest = root / "destination"
            (dest / "scripts").mkdir(parents=True)
            shutil.copy(SCRIPT, dest / "scripts/compose-skills.py")
            (dest / "scripts/skills-pin.json").write_text(json.dumps({"repository": "https://example.invalid/skills.git", "revision": revision, "skills": skills, "unrelated": ["unrelated"]}))
            other = dest / "plugin/skills/unrelated/SKILL.md"
            other.parent.mkdir(parents=True)
            other.write_text("keep")
            def run(action):
                return subprocess.run(["python3", "-I", str(dest / "scripts/compose-skills.py"), action, str(source)], capture_output=True, text=True)
            self.assertEqual(run("update").returncode, 0)
            self.assertEqual(run("check").returncode, 0)
            (dest / "plugin/skills/skill-0/SKILL.md").write_text("drift")
            self.assertNotEqual(run("check").returncode, 0)
            self.assertEqual(run("update").returncode, 0)
            self.assertEqual(run("check").returncode, 0)
            self.assertEqual(other.read_text(), "keep")
            managed = dest / "plugin/skills/skill-0/SKILL.md"
            self.assertEqual(managed.read_text(), "skill-0")
            managed.chmod(0o755)
            self.assertNotEqual(run("check").returncode, 0)
            self.assertEqual(run("update").returncode, 0)
            obsolete = dest / "plugin/skills/obsolete"
            obsolete.mkdir()
            self.assertNotEqual(run("check").returncode, 0)
            self.assertEqual(run("update").returncode, 0)
            self.assertFalse(obsolete.exists())
            link = managed.parent / "link"
            link.symlink_to(managed)
            self.assertNotEqual(run("check").returncode, 0)
            self.assertNotEqual(run("update").returncode, 0)
            link.unlink()
            self.assertEqual(run("check").returncode, 0)


if __name__ == "__main__":
    unittest.main()
