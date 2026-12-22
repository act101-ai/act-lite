import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'docs/ci-skills-handoff/n5.json'
REPOSITORY = 'https://github.com/act101-ai/skills.git'
REVISION = '1ba7b50317ca99f252432f23055a42e6defe9664'
FILES = ['plugin/skills/ci-audit/SKILL.md', 'plugin/skills/ci-audit/scripts/parity.py', 'tests/skills/test_ci_audit.py']
COMMAND = ['-m', 'unittest', 'discover', '-s', 'tests/skills', '-p', 'test_ci_audit.py', '-v']


class HandoffTest(unittest.TestCase):
    def test_external_checkout_and_fixtures(self):
        evidence = json.loads(EVIDENCE.read_text())
        self.assertEqual(evidence['repository'], REPOSITORY)
        self.assertEqual(evidence['revision'], REVISION)
        self.assertEqual(evidence['files'], FILES)
        self.assertEqual(evidence['fixture_command'], ['python3'] + COMMAND)
        self.assertEqual(evidence['fixture_result'], 0)
        checkout = Path(evidence['checkout'])
        for args, expected in [(['remote', 'get-url', 'origin'], REPOSITORY), (['rev-parse', 'HEAD'], REVISION)]:
            result = subprocess.run(['git', *args], cwd=checkout, capture_output=True, text=True, timeout=10, check=True)
            self.assertEqual(result.stdout.strip(), expected)
        for path in FILES:
            self.assertTrue((checkout / path).is_file())
            result = subprocess.run(['git', 'diff', '--exit-code', 'HEAD', '--', path], cwd=checkout, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0)
        result = subprocess.run([sys.executable, *COMMAND], cwd=checkout, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Ran 3 tests', result.stderr)

if __name__ == '__main__':
    unittest.main()
