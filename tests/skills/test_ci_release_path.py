"""Offline release proposal fixtures; no workflow or release is dispatched."""
import importlib.util
import unittest
from pathlib import Path

from test_ci_audit import record
from test_ci_topology import ADR, EVIDENCE, POLICY, verification

ROOT = Path(__file__).resolve().parents[2]
PROPOSAL = (ROOT / 'plugin/skills/ci-audit/references/act-lite-pilot.md').read_text()
TARGETS = ('x86_64-unknown-linux-gnu', 'aarch64-unknown-linux-gnu',
           'aarch64-apple-darwin', 'x86_64-apple-darwin', 'x86_64-pc-windows-msvc')
spec = importlib.util.spec_from_file_location('release_parity', ROOT / 'plugin/skills/ci-audit/scripts/parity.py')
parity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parity)


class ReleasePathTests(unittest.TestCase):
    def test_proposal_boundaries_and_targets(self):
        for phrase in ('manual dispatch produces development artifacts but does not publish',
                       'After publication the Linux and Windows installer jobs run',
                       'post-publication failure does not undo publication',
                       'tag must match the Cargo version',
                       'matching versions in `Cargo.toml`',
                       '`plugin/.claude-plugin/plugin.json`',
                       '`.claude-plugin/marketplace.json`',
                       'all current archive, checksum, publication and installer safeguards stay unchanged',
                       *TARGETS):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, PROPOSAL)

    def test_equivalent_tests_do_not_group_artifacts(self):
        topology, _ = verification.validate_topology(POLICY.encode(), ADR.encode(),
            lambda path: EVIDENCE if path == 'docs/portable.md' else b'results')
        result = verification.target_plan(topology, [{'runner': 'python', 'argv': ['test'],
            'test': 'tests/test_x.py'}], {'status': 'complete', 'files': []}, 'same', 'same')
        self.assertEqual(result['tests'][0]['covered_targets'], ['linux', 'windows'])
        for kind in ('builds', 'smoke'):
            self.assertEqual([x['target'] for x in result[kind]], ['linux', 'windows'])

    def test_specific_semantics_and_unknown_keep_target_checks(self):
        for identity, linux, windows in (
            ('platform', record('platform', semantics='unix'), record('platform', 'windows', semantics='windows')),
            ('same-source', record('same-source', semantics='case-sensitive'), record('same-source', 'windows', semantics='case-insensitive')),
            ('unknown', record('unknown', equivalence='portable'), record('unknown', 'windows', equivalence='portable', evidence_missing=True)),
        ):
            with self.subTest(identity=identity):
                findings = parity.compare([linux, windows], [linux])['findings']
                self.assertFalse(any(f['classification'] == 'safe_skip_candidate' and f['target'] == 'windows' for f in findings))
                self.assertTrue(any(f['classification'] in ('false_negative', 'unknown') and f['target'] == 'windows' for f in findings))

    def test_unknown_cost_and_unapproved_removal(self):
        findings = parity.compare([record('test'), record('test', 'windows')], [record('test')])['findings']
        self.assertTrue(all(f.get('timing') is None for f in findings))
        self.assertIn('runner prices, savings and measured overlap are **unknown**', PROPOSAL)
        self.assertIn('separate approval for each proposed removal or move', PROPOSAL)
        self.assertIn('Current floor and all checks remain in force', PROPOSAL)
        self.assertIn('rollback restores that exact check', PROPOSAL)

    def test_independent_delivery_and_operator_pause(self):
        for phrase in ('skills-only update does not require a binary release',
                       'Before **any repository pull request**',
                       'Let the operator test their own repositories',
                       'separate explicit release authorization',
                       'Never move or delete a published tag',
                       'scripts/check_release.sh vX.Y.Z',
                       'native marketplace and independent `npx skills@latest add`',
                       'verify no drift'):
            self.assertIn(phrase, PROPOSAL)


if __name__ == '__main__':
    unittest.main()
