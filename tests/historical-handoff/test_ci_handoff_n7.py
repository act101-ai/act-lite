import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPOSITORY = 'https://github.com/act101-ai/skills.git'
BASE = 'e5f66ffc82305f5c76aaee78e925c2cea1cb0fb4'
REVISION = 'a1c6f29b858f6611d990fde4b87fc97da2457d70'
PATHS = ['plugin/skills/ci-migrate/SKILL.md', 'plugin/skills/ci-migrate/scripts/migration.py', 'plugin/skills/ci-audit/scripts/parity.py', 'plugin/skills/work-graph/scripts/work_graph.py', 'tests/skills/test_ci_migrate.py']
COMMAND = ['python3', '-I', '-m', 'unittest', 'discover', '-s', 'tests/skills', '-p', 'test_ci_migrate.py', '-v']


class HandoffTests(unittest.TestCase):
    def test_pinned_external_migration_fixtures(self):
        evidence = json.loads((ROOT / 'docs/ci-skills-handoff/n7.json').read_text())
        self.assertEqual(evidence['repository'], REPOSITORY)
        self.assertEqual(evidence['base'], BASE)
        self.assertEqual(evidence['revision'], REVISION)
        self.assertEqual(evidence['paths'], PATHS)
        self.assertEqual(evidence['fixture_argv'], COMMAND)
        self.assertEqual(evidence['fixture_expected_tests'], 3)
        self.assertEqual(evidence['result'], 'pass')
        checkout = Path(evidence['checkout'])
        self.assertTrue(checkout.is_dir(), 'independent skills checkout is required')

        def git(*args):
            return subprocess.run(['git', '-C', str(checkout), *args], capture_output=True, text=True, timeout=10, check=True).stdout.strip()

        self.assertEqual(git('remote', 'get-url', 'origin'), REPOSITORY)
        self.assertEqual(git('rev-parse', 'HEAD'), REVISION)
        subprocess.run(['git', '-C', str(checkout), 'merge-base', '--is-ancestor', BASE, REVISION], check=True, timeout=10)
        for path in PATHS:
            self.assertTrue((checkout / path).is_file(), path)
            self.assertEqual(git('status', '--porcelain', '--', path), '', path)
            self.assertEqual(git('diff', REVISION, '--', path), '', path)
            self.assertEqual(git('diff', '--cached', REVISION, '--', path), '', path)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        result = subprocess.run(COMMAND, cwd=checkout, env=env, capture_output=True, text=True, timeout=10)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn('Ran 3 tests', output)
        self.assertNotIn('skipped=', output)
        self.assertIn('\nOK', output)


if __name__ == '__main__':
    unittest.main()
