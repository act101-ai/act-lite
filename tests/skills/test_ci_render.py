import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_ci_topology import ADR, EVIDENCE, POLICY, SCRIPT


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write('.zygo/verification.toml', POLICY)
        self.write('docs/adr/0001.md', ADR)
        self.write('docs/portable.md', EVIDENCE.decode())
        self.write('docs/results.txt', 'matching test results')

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        return file

    def render(self, output='proposals', adr='docs/adr/0001.md'):
        return subprocess.run([sys.executable, '-B', str(SCRIPT), 'render',
                               '--topology', str(self.root / '.zygo/verification.toml'),
                               '--adr', str(self.root / adr), '--output', str(self.root / output)],
                              capture_output=True, text=True, timeout=10)

    def test_deterministic_inactive_shadow_and_target_evidence(self):
        first = self.render('one')
        second = self.render('two')
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(json.loads(first.stdout)['status'], 'proposed')
        for name in ('integration.yml.disabled', 'async.yml.disabled'):
            data = (self.root / 'one' / name).read_text()
            self.assertEqual(data, (self.root / 'two' / name).read_text())
            for expected in ('linux', 'windows', 'portable', 'docs/portable.md', 'configuration', 'fallback', 'smoke', 'plan --repo'):
                self.assertIn(expected, data)
            self.assertNotIn('pull_request_target', data)
            self.assertNotIn('verify --repo', data)
        integration = (self.root / 'one/integration.yml.disabled').read_text()
        self.assertIn('workflow_dispatch', integration)
        self.assertIn('contents: read', integration)
        self.assertIn('persist-credentials: false', integration)
        self.assertIn('github.event.repository.default_branch', integration)
        self.assertIn('git worktree add --detach "$RUNNER_TEMP/candidate" "$candidate"', integration)
        self.assertIn('python3 "$GITHUB_WORKSPACE/plugin/skills/ci-verify/scripts/verification.py" plan '
                      '--repo "$RUNNER_TEMP/candidate" --base-ref "$base" --policy-ref "$base" '
                      '--candidate "$candidate" --act-lite /usr/local/bin/act-lite', integration)
        self.assertNotIn('python3 "$RUNNER_TEMP/candidate/', integration)
        self.assertNotIn('cd "$RUNNER_TEMP/candidate"', integration)
        self.assertNotIn('schedule:', (self.root / 'one/async.yml.disabled').read_text())

    def test_invalid_references_fail_before_output(self):
        for old, new in [('#runner', '#missing'), ('runners = ["python"]', 'runners = ["missing"]'),
                         ('docs/portable.md', 'docs/missing.md')]:
            with self.subTest(new=new):
                self.write('.zygo/verification.toml', POLICY.replace(old, new, 1))
                result = self.render()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('error', json.loads(result.stdout))
                self.assertFalse((self.root / 'proposals').exists())
        self.write('.zygo/verification.toml', POLICY)
        self.write('docs/adr/other.md', ADR)
        self.assertNotEqual(self.render(adr='docs/adr/other.md').returncode, 0)

    def test_never_overwrites_existing_proposals(self):
        existing = self.write('proposals/async.yml.disabled', 'keep me')
        result = self.render()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(existing.read_text(), 'keep me')
        self.assertFalse((existing.parent / 'integration.yml.disabled').exists())

    def test_differing_targets_without_equivalence_use_affected_target_fallback(self):
        policy = 'equivalence_groups = []\n' + POLICY.split('[[equivalence_groups]]')[0].replace(
            'id = "windows"\nconfiguration = "default"',
            'id = "windows"\nconfiguration = "different"')
        self.write('.zygo/verification.toml', policy)
        result = self.render()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name in ('integration.yml.disabled', 'async.yml.disabled'):
            data = (self.root / 'proposals' / name).read_text()
            details = json.loads(data.splitlines()[0].removeprefix('# Proposal details: '))
            self.assertEqual(details['equivalence_groups'], [])
            self.assertEqual([target['configuration'] for target in details['targets']],
                             ['default', 'different'])
            self.assertIn('Differing or unknown semantics require affected-target checks',
                          details['safeguards'])
            self.assertIn('if affected targets are unknown, check all applicable targets',
                          details['safeguards'])
            self.assertIn('Retain all existing checks', details['safeguards'])

    def test_different_target_configuration_rejects_unsupported_grouping(self):
        self.write('.zygo/verification.toml', POLICY.replace('id = "windows"\nconfiguration = "default"',
                                                             'id = "windows"\nconfiguration = "different"'))
        result = self.render()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('configuration mismatch', result.stdout)


if __name__ == '__main__':
    unittest.main()
