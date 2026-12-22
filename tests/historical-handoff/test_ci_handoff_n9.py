import hashlib
import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = Path('/home/kagemartin/Work/skills-n9')
TRIAL = Path('/tmp/act-lite-n9-trial.O4NOky')
REVISION = 'c1be2ce3596021c34abaada23a86f12a4c761be0'
SOURCE = '661850aa67258b6cb616bf1417a26863488e75da'
BINARY_HASH = 'd12cca14a29ceba63a3d5bbf425a8888f6fc32e16b9318e0064ed3c72db08593'
SCRIPT_HASH = '92c8b8b90f31aa63d9fc271db78813ff2accc3b9b8bcae028eeb0dc2003fc9ce'
COMMAND = ['python3', '-B', '-m', 'unittest', 'discover', '-s', 'tests/skills', '-p', 'test_ci_local_deploy.py', '-v']


def run(argv, cwd):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=10, check=True).stdout.strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class HandoffTests(unittest.TestCase):
    def test_pinned_fixtures(self):
        evidence = json.loads((ROOT / 'docs/ci-skills-handoff/n9.json').read_text())
        self.assertEqual(evidence['skills_repository'], 'https://github.com/act101-ai/skills.git')
        self.assertEqual(run(['git', 'remote', 'get-url', 'origin'], SKILLS), evidence['skills_repository'])
        self.assertEqual(run(['git', 'rev-parse', 'HEAD'], SKILLS), REVISION)
        self.assertEqual(evidence['skills_revision'], REVISION)
        self.assertEqual(run(['git', 'status', '--porcelain'], SKILLS), '')
        self.assertEqual(evidence['fixture_argv'], COMMAND)
        self.assertEqual(evidence['fixture_expected_tests'], 3)
        env = dict(os.environ, ACT_LITE_PILOT=str(ROOT), PYTHONDONTWRITEBYTECODE='1')
        result = subprocess.run(COMMAND, cwd=SKILLS, env=env, capture_output=True, text=True, timeout=10)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn('Ran 3 tests', output)
        self.assertNotIn('skipped=', output)
        self.assertIn('\nOK', output)

    def test_trial_evidence_and_limits(self):
        evidence = json.loads((ROOT / 'docs/ci-skills-handoff/n9.json').read_text())
        self.assertEqual(evidence['source_revision'], SOURCE)
        self.assertEqual(run(['git', 'rev-parse', SOURCE + '^{commit}'], ROOT), SOURCE)
        self.assertEqual(evidence['trial_skills_revision'], '1b6c08e120a2df1484c7ce95b51672f172bb511c')
        self.assertEqual(run(['git', 'rev-parse', evidence['trial_skills_revision'] + '^{commit}'], SKILLS), evidence['trial_skills_revision'])
        binary = TRIAL / 'evidence/act-lite'
        self.assertEqual(evidence['binary'], str(binary))
        self.assertEqual(evidence['binary_sha256'], BINARY_HASH)
        self.assertEqual(digest(binary), BINARY_HASH)
        self.assertEqual(run([str(binary), '--version'], TRIAL), evidence['binary_version'])
        self.assertEqual(evidence['binary_version'], 'act-lite 1.3.17')
        self.assertEqual(evidence['target'], 'Linux x86_64')
        script = TRIAL / 'config/plugins/cache/n9-local/act-lite/1.3.17/skills/work-graph/scripts/work_graph.py'
        self.assertEqual(digest(script), SCRIPT_HASH)
        self.assertEqual(digest(SKILLS / 'plugin/skills/work-graph/scripts/work_graph.py'), SCRIPT_HASH)
        self.assertIn(': ok', run(['python3', '-B', str(script), 'check', str(TRIAL / 'fixture/graph.md')], TRIAL))
        config = TRIAL / 'config/plugins'
        self.assertNotIn('act-lite@n9-local', json.loads((config / 'installed_plugins.json').read_text())['plugins'])
        self.assertNotIn('n9-local', json.loads((config / 'known_marketplaces.json').read_text()))
        self.assertEqual(evidence['trial'], 'isolated native discovery, installed script execution, uninstall and marketplace removal')
        self.assertEqual(evidence['rollback'], 'isolated registration removed; cached files may remain; byte-exact configuration restoration not established')
        self.assertEqual(evidence['limits'], 'no model invocation, cross-target parity, or shipped artifact coverage; existing safeguards remain authoritative')
        self.assertEqual(evidence['feedback'], 'operator testing and feedback required before any pull request; public release requires separate authorization')
        reference = (SKILLS / 'plugin/skills/ci-audit/references/act-lite-pilot.md').read_text()
        for text in (SOURCE, BINARY_HASH, evidence['trial_skills_revision'], 'marketplace remove', 'did not invoke the skill in a model session', 'not proof of byte-for-byte restoration'):
            self.assertIn(text, reference)


if __name__ == '__main__':
    unittest.main()
