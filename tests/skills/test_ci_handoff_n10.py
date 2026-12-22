import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = Path('/home/kagemartin/Work/skills-n10')
REVISION = '001906a995fff1e22a285786855fc3d1214890cc'
PILOT_REVISION = '55fbc3a355eeaadddb7e10899ef29d3bcf7215a3'
PROPOSAL = 'plugin/skills/ci-audit/references/act-lite-pilot.md'
FIXTURE = 'tests/skills/test_ci_release_path.py'
COMMAND = ['python3', '-B', '-m', 'unittest', 'discover', '-s', 'tests/skills', '-p', 'test_ci_release_path.py', '-v']


def run(argv, cwd):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=10, check=True).stdout.strip()


class HandoffTests(unittest.TestCase):
    def test_pinned_external_fixtures(self):
        evidence = json.loads((ROOT / 'docs/ci-skills-handoff/n10.json').read_text())
        self.assertEqual(evidence['skills_repository'], 'https://github.com/act101-ai/skills.git')
        self.assertEqual(run(['git', 'remote', 'get-url', 'origin'], SKILLS), evidence['skills_repository'])
        self.assertEqual(run(['git', 'rev-parse', 'HEAD'], SKILLS), REVISION)
        self.assertEqual(evidence['skills_revision'], REVISION)
        self.assertEqual(run(['git', 'status', '--porcelain'], SKILLS), '')
        self.assertEqual(evidence['pilot_revision'], PILOT_REVISION)
        self.assertEqual(run(['git', 'rev-parse', PILOT_REVISION + '^{commit}'], ROOT), PILOT_REVISION)
        self.assertEqual(evidence['proposal'], PROPOSAL)
        self.assertEqual(evidence['fixture'], FIXTURE)
        for path in (PROPOSAL, FIXTURE):
            self.assertTrue((SKILLS / path).is_file(), path)
            run(['git', 'ls-files', '--error-unmatch', path], SKILLS)
        self.assertEqual(evidence['fixture_argv'], COMMAND)
        self.assertEqual(evidence['fixture_expected_tests'], 6)
        env = dict(os.environ, ACT_LITE_PILOT=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        result = subprocess.run(COMMAND, cwd=SKILLS, env=env, capture_output=True, text=True, timeout=10)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn('Ran 6 tests', output)
        self.assertNotIn('skipped=', output)
        self.assertIn('\nOK', output)
        self.assertEqual(run(['git', 'status', '--porcelain'], SKILLS), '')

    def test_proposal_scope_and_delivery(self):
        evidence = json.loads((ROOT / 'docs/ci-skills-handoff/n10.json').read_text())
        self.assertEqual(evidence['limits'], 'offline proposal only; no release, dispatch or published-asset checks; existing safeguards remain authoritative')
        proposal = (SKILLS / PROPOSAL).read_text()
        for phrase in (
            PILOT_REVISION, 'Actual job durations, runner prices, savings and measured overlap are **unknown**',
            'Identical source alone is insufficient', 'Check every affected target',
            'separate approval for each proposed removal or move', 'rollback restores that exact check',
            'all current archive, checksum, publication and installer safeguards stay unchanged',
            'skills-only update does not require a binary release', 'compatible pinned skills revisions',
            'verify no drift', 'standalone discovery and fallback', 'Before **any repository pull request**',
            'Record feedback', 'separate explicit release authorization',
            'odd patches for project changes, even patches for externally reported defects',
            'approved merged commit', 'Never move or delete a published tag',
            'fix defects forward', 'scripts/check_release.sh vX.Y.Z',
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, proposal)


if __name__ == '__main__':
    unittest.main()
