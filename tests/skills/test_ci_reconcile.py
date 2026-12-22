import base64
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_ci_topology import ADR, EVIDENCE, POLICY, verification


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        for path, content in (('.zygo/verification.toml', POLICY), ('docs/adr/0001.md', ADR),
                              ('docs/portable.md', EVIDENCE.decode()), ('docs/results.txt', 'results'),
                              ('src/a.py', 'a = 1\n'), ('src/b.py', 'b = 1\n')):
            self.write(path, content)
        self.git('add', '.')
        self.git('commit', '-qm', 'initial')
        self.previous = self.git('rev-parse', 'HEAD')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], text=True).strip()

    def write(self, path, content):
        file = self.repo / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)

    def commit(self, path, content, message):
        self.write(path, content)
        self.git('add', path)
        self.git('commit', '-qm', message)
        return self.git('rev-parse', 'HEAD')

    def histories(self, same=False, message='winner'):
        winner = self.commit('src/a.py', 'a = 2\n', message)
        self.git('checkout', '-q', '--detach', self.previous)
        candidate = self.commit('src/a.py' if same else 'src/b.py', 'value = 3\n', 'candidate')
        return winner, candidate

    def reconcile(self, winner, candidate, impact=None):
        with mock.patch.object(verification, '_snapshot_impact', side_effect=impact or
                               (lambda repo, rev, paths, executable: {'status': 'complete', 'files': []})):
            return verification.reconcile(self.repo, winner, candidate, self.previous)

    def test_disjoint_and_overlap_do_not_mutate_checkout_or_refs(self):
        winner, candidate = self.histories()
        self.write('untracked.txt', 'preserve')
        before = (self.git('status', '--porcelain'), self.git('show-ref'), self.git('rev-parse', 'HEAD'))
        result = self.reconcile(winner, candidate)
        self.assertEqual(result['status'], 'disjoint')
        self.assertIn('fresh verification', result['advice'])
        self.assertEqual(result['custody_claims'], [])
        self.assertEqual(before, (self.git('status', '--porcelain'), self.git('show-ref'), self.git('rev-parse', 'HEAD')))
        result = self.reconcile(winner, candidate, lambda *args: {'status': 'complete', 'files': ['shared.py']})
        self.assertEqual(result['status'], 'overlap')
        self.assertEqual(result['intersection'], ['shared.py'])
        self.assertIn('untrusted', result['advice'])

    def test_direct_overlap_and_custody_is_untrusted(self):
        custody = {'work_unit': 'unit', 'intent': 'claim', 'workspace': 'workspace'}
        encoded = base64.b64encode(json.dumps({'custody': custody}).encode()).decode()
        winner, candidate = self.histories(same=True, message='winner\n\nZygo-Receipt: ' + encoded)
        result = self.reconcile(winner, candidate)
        self.assertEqual(result['status'], 'overlap')
        self.assertEqual(result['custody_claims'], [{'commit': winner, 'custody': custody, 'trusted': False}])

    def test_incomplete_impact_escalates(self):
        winner, candidate = self.histories()
        result = self.reconcile(winner, candidate, lambda *args: {'status': 'unknown', 'files': []})
        self.assertEqual(result['status'], 'unknown')
        self.assertIn('impact evidence incomplete', result['unknowns'])
        self.assertIn('Escalate', result['advice'])
        self.assertEqual(result['max_attempts'], 3)

    def test_topology_drift_escalates(self):
        winner = self.commit('docs/adr/0001.md', ADR + '\nAdditional context.\n', 'drift')
        self.git('checkout', '-q', '--detach', self.previous)
        candidate = self.commit('src/b.py', 'b = 2\n', 'candidate')
        result = self.reconcile(winner, candidate)
        self.assertTrue(result['topology_drift'])
        self.assertEqual(result['status'], 'unknown')
        self.assertIn('Escalate', result['advice'])

    def test_diverged_previous_base_is_unknown(self):
        winner, candidate = self.histories()
        with mock.patch.object(verification, '_snapshot_impact', return_value={'status': 'complete', 'files': []}):
            result = verification.reconcile(self.repo, winner, candidate, winner)
        self.assertEqual(result['status'], 'unknown')
        self.assertIn('previous base is not an ancestor of both histories', result['unknowns'])

    def test_snapshot_uses_revision_without_checkout(self):
        winner, candidate = self.histories()
        def inspect(snapshot, paths, executable):
            self.assertEqual((snapshot / 'src/a.py').read_text(), 'a = 2\n')
            return {'status': 'complete', 'files': []}
        with mock.patch.object(verification, 'impact', side_effect=inspect):
            self.assertEqual(verification._snapshot_impact(self.repo, winner, ['src/a.py'])['status'], 'complete')
        self.assertEqual(self.git('rev-parse', 'HEAD'), candidate)


if __name__ == '__main__':
    unittest.main()
