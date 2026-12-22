import io
import json
import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = Path('/home/kagemartin/Work/skills')
REVISION = 'b1454040d232b880333cae5fcf9c94bb53310a4f'
PILOT = '55fbc3a355eeaadddb7e10899ef29d3bcf7215a3'
BASE = '177f4ae94b74a5c4393f72c092faf1a51526271c'
COMMAND = ['python3', '-I', '-m', 'unittest', 'discover', '-s', 'tests/skills', '-p', 'test_ci_pilot.py', '-v']
WORKFLOWS = ['.github/workflows/ci.yml', '.github/workflows/skills.yml', '.github/workflows/release.yml']
OMISSIONS = ['formatting', 'check', 'lint', 'dependency audit', 'license', 'minimum Rust version', 'launcher shell checks', 'proven Rust targeted coverage']


class HandoffTests(unittest.TestCase):
    def test_pinned_pilot_fixtures(self):
        evidence = json.loads((ROOT / 'docs/ci-skills-handoff/n8.json').read_text())
        self.assertEqual(evidence['skills_revision'], REVISION)
        self.assertEqual(evidence['pilot_revision'], PILOT)
        self.assertEqual(evidence['pilot_base'], BASE)
        self.assertEqual(evidence['fixture_argv'], COMMAND)
        self.assertEqual(evidence['omissions'], OMISSIONS)
        self.assertEqual(evidence['fixture_expected_tests'], 6)
        self.assertEqual(evidence['result'], 'pass')
        self.assertEqual(evidence['contract'], 'advisory detection, not parity')
        self.assertEqual(evidence['target_grouping'], 'synthetic only')
        self.assertEqual(evidence['disabled_workflow_and_protection'], 'unverified')
        self.assertEqual(evidence['candidate_execution'], 'none')
        diff = subprocess.run(['git', '-C', str(ROOT), 'diff', '--exit-code', BASE, PILOT, '--', *WORKFLOWS], capture_output=True, text=True, timeout=10)
        self.assertEqual(diff.returncode, 0, diff.stdout + diff.stderr)
        archive = subprocess.run(['git', '-C', str(SKILLS), 'archive', REVISION], capture_output=True, timeout=10, check=True)
        with tempfile.TemporaryDirectory() as directory:
            with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as source:
                source.extractall(directory, filter='data')
            env = dict(os.environ, ACT_LITE_PILOT=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
            result = subprocess.run(COMMAND, cwd=directory, env=env, capture_output=True, text=True, timeout=10)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn('Ran 6 tests', output)
        self.assertNotIn('skipped=', output)
        self.assertIn('\nOK', output)


if __name__ == '__main__':
    unittest.main()
