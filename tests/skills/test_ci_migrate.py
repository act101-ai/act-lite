import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'plugin/skills/ci-migrate/scripts/migration.py'
GRAPH = ROOT / 'plugin/skills/work-graph/scripts/work_graph.py'


def record(identity, target='linux', **extra):
    return dict(identity=identity, context='pr', base='a', candidate='b', kind='test',
                target=target, config='default', evidence=['fixture'], timing=1, **extra)


class MigrationTests(unittest.TestCase):
    def run_migration(self, observed, recommended):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        a, b, out = root / 'observed.json', root / 'recommended.json', root / 'proposal'
        a.write_text(json.dumps(observed)); b.write_text(json.dumps(recommended))
        before = (a.read_bytes(), b.read_bytes())
        subprocess.run([sys.executable, '-B', str(SCRIPT), '--observed', str(a),
                        '--recommended', str(b), '--output', str(out)],
                       check=True, capture_output=True, text=True, timeout=10)
        self.assertEqual(before, (a.read_bytes(), b.read_bytes()))
        return out, json.loads((out / 'proposal.json').read_text())

    def test_graph_and_evidence_backed_candidate(self):
        linux = record('portable', equivalence='portable')
        windows = record('portable', 'windows', equivalence='portable')
        out, proposal = self.run_migration([linux, windows], [linux])
        self.assertEqual(proposal['retirement_status'], 'evidence required')
        self.assertEqual(proposal['paired_runs'], 'unknown')
        self.assertEqual(len(proposal['grouping_candidates']), 1)
        self.assertEqual(proposal['approval'], 'proposed, not granted')
        self.assertIn('Restore', proposal['rollback'])
        self.assertIn('Not granted', (out / 'approvals.md').read_text())
        check = subprocess.run([sys.executable, '-B', str(GRAPH), 'check', str(out / 'graph.md')],
                               capture_output=True, text=True, timeout=10)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        graph = (out / 'graph.md').read_text()
        self.assertIn('| N2 | Parity | N1 |', graph)
        self.assertIn('| N3 | Peel-off | N2 |', graph)

    def test_missing_divergent_and_target_checks_block_retirement(self):
        for kind, changes in [('test', {}), ('test', {'semantics': 'different'}),
                              ('build', {'equivalence': 'portable'}), ('smoke', {'equivalence': 'portable'})]:
            with self.subTest(kind=kind, changes=changes):
                a = record('check', equivalence='portable')
                b = record('check', 'windows', **changes)
                a['kind'] = b['kind'] = kind
                out, proposal = self.run_migration([a, b], [a])
                self.assertEqual(proposal['retirement_status'], 'blocked')
                self.assertFalse(proposal['grouping_candidates'])
                self.assertTrue(proposal['blockers'])

    def test_empty_inputs_block(self):
        _, proposal = self.run_migration([], [])
        self.assertEqual(proposal['retirement_status'], 'blocked')

    def test_missing_timing_requires_evidence_without_coverage_blocker(self):
        a = record('check'); del a['timing']
        out, proposal = self.run_migration([a], [a])
        parity = json.loads((out / 'parity.json').read_text())
        self.assertEqual(proposal['retirement_status'], 'evidence required')
        self.assertEqual(proposal['blockers'], [])
        self.assertEqual(proposal['paired_runs'], 'unknown')
        self.assertEqual(proposal['approval'], 'proposed, not granted')
        self.assertEqual([f['classification'] for f in parity['findings']], ['true_positive'])
        self.assertIsNone(parity['findings'][0]['timing'])
        self.assertEqual(len(parity['timing_unknown']), 2)
        self.assertIn('Not granted', (out / 'approvals.md').read_text())


if __name__ == '__main__':
    unittest.main()
