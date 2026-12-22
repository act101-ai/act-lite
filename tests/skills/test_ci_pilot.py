"""Offline fixture comparison against the pinned act-lite shadow proposal."""
import importlib.util
import unittest
from pathlib import Path

from test_ci_topology import ADR, EVIDENCE, POLICY, verification

class PilotParity(unittest.TestCase):
    def test_portable_scope_fixtures(self):
        policy, _ = verification.validate_topology(POLICY.encode(), ADR.encode(),
            lambda path: EVIDENCE if path == 'docs/portable.md' else b'results')
        for path, expected in (('src/example.py', {'python'}),
                               ('unmapped/unknown.file', {'python'})):
            with self.subTest(path=path):
                result = verification.select_runners(Path('.'), policy['runners'], [path],
                    [{'status': 'M', 'path': path}], {'status': 'complete', 'files': []})
                self.assertEqual({item['runner'] for item in result}, expected)
                self.assertTrue(all(item['argv'] == policy['runners'][0]['full'] for item in result))

    def test_synthetic_evidence_and_divergence(self):
        # This is synthetic evidence, not an evidence group in the pilot policy.
        topology, _ = verification.validate_topology(POLICY.encode(), ADR.encode(),
            lambda path: EVIDENCE if path == 'docs/portable.md' else b'results')
        recommendation = [{'runner': 'python', 'argv': ['test'], 'test': 'tests/test_x.py'}]
        same = verification.target_plan(topology, recommendation, {'status': 'complete', 'files': []}, 'same', 'same')
        self.assertEqual(same['tests'][0]['covered_targets'], ['linux', 'windows'])
        for kind in ('builds', 'smoke'):
            self.assertEqual([item['target'] for item in same[kind]], ['linux', 'windows'])
        # A changed candidate invalidates the pinned evidence, even for identical source text.
        changed = verification.target_plan(topology, recommendation, {'status': 'complete', 'files': []}, 'base', 'candidate')
        self.assertEqual([item['target'] for item in changed['tests']], ['linux', 'windows'])
        self.assertTrue(changed['unknowns'])

    def test_identical_source_with_divergent_semantics(self):
        script = Path(__file__).resolve().parents[2] / 'plugin/skills/ci-audit/scripts/parity.py'
        spec = importlib.util.spec_from_file_location('pilot_parity', script)
        parity = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(parity)
        common = dict(identity='same-source-test', context='fixture', base='base',
                      candidate='candidate', kind='test', config='default',
                      evidence=['synthetic'], timing=1)
        linux = dict(common, target='linux', semantics='case-sensitive')
        windows = dict(common, target='windows', semantics='case-insensitive')
        findings = parity.compare([linux, windows], [linux])['findings']
        self.assertTrue(any(f['classification'] == 'distinct' for f in findings))
        self.assertTrue(any(f['classification'] == 'false_negative' and f['target'] == 'windows'
                            for f in findings))
        self.assertFalse(any(f['classification'] == 'safe_skip_candidate' for f in findings))

if __name__ == '__main__':
    unittest.main()
