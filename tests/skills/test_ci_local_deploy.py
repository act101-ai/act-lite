"""Isolated launcher selection and rollback fixtures; no shared installation is used."""
import hashlib
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LocalDeployment(unittest.TestCase):
    def test_composed_skill_identity(self):
        source = Path(__file__).resolve().parents[2] / 'plugin/skills/ci-audit/SKILL.md'
        with tempfile.TemporaryDirectory() as tmp:
            composed = Path(tmp) / 'plugin/skills/ci-audit/SKILL.md'
            composed.parent.mkdir(parents=True)
            shutil.copy2(source, composed)
            self.assertEqual(digest(composed), digest(source))
            composed.write_text(composed.read_text() + '\nwrong revision\n')
            self.assertNotEqual(digest(composed), digest(source))

    def test_composed_work_graph_script(self):
        source = Path(__file__).resolve().parents[2] / 'plugin/skills/work-graph/scripts'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scripts = root / 'plugin/skills/work-graph/scripts'
            shutil.copytree(source, scripts)
            self.assertEqual(digest(scripts / 'work_graph.py'), digest(source / 'work_graph.py'))
            (root / 'nodes').mkdir()
            (root / 'graph.md').write_text(
                '# Test Work Graph\n\n<!-- work-graph -->\n\n'
                '**Goal:** test.\n**Authority:** spec.md\n'
                '**Run:** parallel=3 · worktrees=.worktrees/test/ · disk-per-node=—\n'
                '## Nodes\n\n| ID | Node | Depends | State | Capability | Refs |\n'
                '|----|------|---------|-------|------------|------|\n'
                '| N1 | Node N1 | — | TODO | implementation | — |\n\n'
                '## Log\n\n| Date | Event |\n|------|-------|\n| 2026-10-21 | Graph created. |\n'
            )
            (root / 'nodes/N1.md').write_text(
                '# node\n\n**Spec:** spec.md §1\n**Files:** —\n**Consumes:** —\n'
                '**Produces:** —\n**Acceptance:** `make test` → pass\n\n## Plan\n'
            )
            result = subprocess.run(
                ['python3', '-B', str(scripts / 'work_graph.py'), 'check', str(root / 'graph.md')],
                cwd=root, capture_output=True, text=True, timeout=10, check=True,
            )
            self.assertIn(': ok', result.stdout)

if __name__ == '__main__':
    unittest.main()
