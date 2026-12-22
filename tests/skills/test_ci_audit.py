import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'plugin/skills/ci-audit/scripts/parity.py'


def record(identity, target='linux', **fields):
    return dict(identity=identity, context='pr', base='a', candidate='b', kind='test',
                target=target, config='default', evidence=['fixture'], **fields)


class AuditTests(unittest.TestCase):
    def test_classification_and_read_only(self):
        observed = [record('same', equivalence='portable'), record('same', 'windows', equivalence='portable'),
                    record('different', semantics='linux'), record('different', 'windows', semantics='windows'),
                    record('flake', outcome='flaky'), record('build', kind_override='build')]
        observed[-1]['kind'] = 'build'
        recommended = [record('same', equivalence='portable'), record('different', semantics='linux'),
                       record('missing'), record('build', kind_override='build')]
        recommended[-1]['kind'] = 'build'
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp) / n for n in ('observed.json', 'recommended.json')]
            for path, records in zip(paths, (observed, recommended)):
                path.write_text(json.dumps(records))
            before = [p.read_bytes() for p in paths]
            run = subprocess.run([sys.executable, str(SCRIPT), '--observed', str(paths[0]), '--recommended', str(paths[1])], capture_output=True, text=True, timeout=10, check=True)
            result = json.loads(run.stdout)
            self.assertEqual(before, [p.read_bytes() for p in paths])
        labels = {x['classification'] for x in result['findings']}
        self.assertTrue({'duplicate', 'distinct', 'false_negative', 'flake', 'safe_skip_candidate', 'true_positive'} <= labels)
        self.assertTrue(all(x.get('timing') is None for x in result['findings']))
        self.assertFalse(any(x['classification'] == 'safe_skip_candidate' and x['identity'] in ('different', 'build') for x in result['findings']))

    def test_target_coverage_and_equivalence(self):
        def run(observed, recommended):
            with tempfile.TemporaryDirectory() as tmp:
                a, b = Path(tmp) / 'a', Path(tmp) / 'b'
                a.write_text(json.dumps(observed)); b.write_text(json.dumps(recommended))
                return json.loads(subprocess.check_output([sys.executable, str(SCRIPT), '--observed', str(a), '--recommended', str(b)], text=True, timeout=10))['findings']

        def labels(findings, identity, target):
            return {f['classification'] for f in findings if f['identity'] == identity and f['target'] == target}

        linux = record('portable', equivalence='portable')
        windows = record('portable', 'windows', equivalence='portable')
        findings = run([linux, windows], [linux])
        self.assertTrue({'duplicate', 'safe_skip_candidate'} <= labels(findings, 'portable', 'windows'))
        self.assertNotIn('false_negative', labels(findings, 'portable', 'windows'))
        linux = record('specific', semantics='linux')
        windows = record('specific', 'windows', semantics='windows')
        findings = run([linux, windows], [linux])
        self.assertTrue({'distinct', 'false_negative'} <= labels(findings, 'specific', 'windows'))
        self.assertNotIn('safe_skip_candidate', labels(findings, 'specific', 'windows'))
        missing_config = record('config'); missing_config['config'] = 'required'
        findings = run([record('config')], [missing_config])
        self.assertIn('false_negative', labels(findings, 'config', 'linux'))
        for retained in (record('portable', equivalence='portable', evidence_missing=True),
                         record('portable', equivalence='portable', semantics='different')):
            findings = run([record('portable', equivalence='portable'), record('portable', 'windows', equivalence='portable')], [retained])
            self.assertNotIn('safe_skip_candidate', labels(findings, 'portable', 'windows'))
        findings = run([record('uncertain', equivalence='portable'), record('uncertain', 'windows', equivalence='portable', evidence_missing=True)], [record('uncertain', equivalence='portable')])
        self.assertIn('unknown', labels(findings, 'uncertain', 'windows'))
        self.assertNotIn('safe_skip_candidate', labels(findings, 'uncertain', 'windows'))
        for kind in ('build', 'smoke'):
            a = record(kind, equivalence='portable'); a['kind'] = kind
            b = record(kind, 'windows', equivalence='portable'); b['kind'] = kind
            findings = run([a, b], [a])
            self.assertIn('false_negative', labels(findings, kind, 'windows'))
            self.assertNotIn('safe_skip_candidate', labels(findings, kind, 'windows'))

    def test_missing_timing_does_not_make_coverage_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / 'a', Path(tmp) / 'b'
            a.write_text(json.dumps([record('covered')]))
            b.write_text(json.dumps([record('covered')]))
            result = json.loads(subprocess.check_output([sys.executable, str(SCRIPT), '--observed', str(a), '--recommended', str(b)], text=True, timeout=10))
        self.assertEqual([f['classification'] for f in result['findings']], ['true_positive'])
        self.assertEqual(len(result['timing_unknown']), 2)

    def test_incomplete_coverage_remains_unknown_with_timing(self):
        incomplete = record('uncertain', timing=12, evidence_missing=True)
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / 'a', Path(tmp) / 'b'
            a.write_text(json.dumps([incomplete])); b.write_text(json.dumps([incomplete]))
            result = json.loads(subprocess.check_output([sys.executable, str(SCRIPT), '--observed', str(a), '--recommended', str(b)], text=True, timeout=10))
        self.assertTrue(any(f['classification'] == 'unknown' for f in result['findings']))
        self.assertEqual(result['timing_unknown'], [])

    def test_unknown_and_context_never_prove_skip(self):
        observed = [record('x'), record('x', 'windows'), record('y', equivalence='portable'), record('y', 'windows', equivalence='portable', evidence_missing=True)]
        recommended = [record('x'), record('y')]
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/'a', Path(tmp)/'b'
            a.write_text(json.dumps(observed)); b.write_text(json.dumps(recommended))
            result = json.loads(subprocess.check_output([sys.executable, str(SCRIPT), '--observed', str(a), '--recommended', str(b)], text=True, timeout=10))
        self.assertFalse(any(x['classification'] == 'safe_skip_candidate' for x in result['findings']))

if __name__ == '__main__':
    unittest.main()
