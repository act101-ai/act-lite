import copy
import json
import subprocess
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from test_ci_topology import ADR, EVIDENCE, POLICY, verification


class TargetGroupingTests(unittest.TestCase):
    def setUp(self):
        self.topology, _ = verification.validate_topology(
            POLICY.encode(), ADR.encode(),
            lambda path: EVIDENCE if path == 'docs/portable.md' else b'results')
        self.recommendations = [{'runner': 'python', 'argv': ['test', 'tests/test_x.py'],
                                 'test': 'tests/test_x.py', 'reason': 'explicit test mapping'}]
        self.impact = {'status': 'complete', 'files': []}

    def grouping(self, policy='candidate', impact=None):
        return verification.target_plan(self.topology, self.recommendations,
                                        impact or self.impact, policy, 'candidate')

    def test_valid_evidence_groups_tests_but_not_artifacts(self):
        result = self.grouping()
        self.assertEqual(result['tests'][0]['covered_targets'], ['linux', 'windows'])
        self.assertEqual(result['tests'][0]['target'], 'linux')
        self.assertEqual(result['tests'][0]['evidence'], ['docs/portable.md'])
        for kind in ('builds', 'smoke'):
            self.assertEqual([item['target'] for item in result[kind]], ['linux', 'windows'])
        self.assertFalse(result['unknowns'])

    def test_divergence_and_unknown_changes_require_all_targets(self):
        fixtures = {
            'conditional compilation': ('src/lib.rs', '#[cfg(windows)] fn platform() {}'),
            'flags/features': ('Cargo.toml', '[features]\nportable = []'),
            'native dependencies': ('build.rs', 'fn main() { println!("cargo:rustc-link-lib=foo"); }'),
            'OS APIs': ('src/lib.rs', 'fn platform() { std::os::windows::ffi::OsStrExt; }'),
            'environment/paths': ('src/lib.rs', 'fn platform() { std::env::var("PATH"); }'),
            'ABI/toolchain': ('rust-toolchain.toml', '[toolchain]\nchannel = "stable"'),
            'unknown': ('src/lib.rs', 'dynamic_behavior()'),
        }
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', '-C', directory, *args], text=True).strip()
            git('init', '-q')
            git('config', 'user.email', 'test@example.invalid')
            git('config', 'user.name', 'Test')
            git('commit', '--allow-empty', '-qm', 'evidence')
            policy = git('rev-parse', 'HEAD')
            for divergence, (path, content) in fixtures.items():
                with self.subTest(divergence=divergence):
                    file = repo / path
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_text(content)
                    git('add', path)
                    git('commit', '-qm', divergence)
                    candidate = git('rev-parse', 'HEAD')
                    result = verification.target_plan(self.topology, self.recommendations,
                                                       self.impact, policy, candidate)
                    self.assertEqual([item['target'] for item in result['tests']], ['linux', 'windows'])
                    self.assertTrue(result['unknowns'])
                    self.assertTrue(all(item['reason'] for item in result['tests']))

    def test_uncovered_scope_and_unknown_impact_require_all_targets(self):
        for case in ('scope', 'impact', 'full'):
            with self.subTest(case=case):
                if case == 'scope':
                    self.recommendations[0]['test'] = 'tests/other.py'
                if case == 'full':
                    self.recommendations[0].pop('test', None)
                result = self.grouping(impact={'status': 'unknown', 'files': []} if case == 'impact' else None)
                self.assertEqual([item['target'] for item in result['tests']], ['linux', 'windows'])
                self.assertTrue(result['unknowns'])


class ImpactTests(unittest.TestCase):
    def setUp(self):
        self.response = {
            'analysis': 'impact', 'status': 'findings', 'complete': True,
            'truncated': False, 'total': 1,
            'findings': [{'file': 'test.py', 'reaches': 'a.py', 'depth': 1}],
            'incomplete': {'truncated': False, 'skipped_files': [], 'parse_failures': [],
                           'unresolved': [], 'limits_hit': [],
                           'counts': dict.fromkeys(('skipped_files', 'parse_failures', 'unresolved',
                                                    'limits_hit', 'failed_inputs'), 0)},
            'details': {'focus': ['a.py', 'b.py'], 'focus_total': 2, 'max_depth': 1000,
                        'focus_not_analyzed': [], 'focus_not_analyzed_total': 0,
                        'focus_files_not_analyzed': [], 'focus_files_not_analyzed_total': 0,
                        'relationships': {'unresolved': 0}},
        }

    def call(self, response):
        result = subprocess.CompletedProcess([], 0, json.dumps(response), '')
        with mock.patch.object(verification.subprocess, 'run', return_value=result) as run:
            answer = verification.impact('/repo', ['a.py', 'b.py'], '/fake/act-lite')
        run.assert_called_once_with(
            ['/fake/act-lite', '--workspace', '/repo', 'analyze', 'impact', '--include-tests',
             '--limit', '1000', '--max-depth', '1000', '--focus', 'a.py', '--focus', 'b.py'],
            cwd='/repo', capture_output=True, text=True, check=False, timeout=60)
        return answer

    def test_complete_response(self):
        self.assertEqual(self.call(self.response), {'status': 'complete', 'files': ['test.py']})

    def test_incomplete_truncated_and_malformed_responses_are_unknown(self):
        for section, key, value in [
            (None, 'complete', False), (None, 'truncated', True), (None, 'total', 2),
            (None, 'analysis', 'other'), (None, 'status', 'unsupported'),
            ('incomplete', 'truncated', True), ('details', 'focus_total', 1),
            ('details', 'focus_not_analyzed_total', 1), ('details', 'max_depth', 1),
        ]:
            with self.subTest(section=section, key=key):
                response = copy.deepcopy(self.response)
                (response if section is None else response[section])[key] = value
                self.assertEqual(self.call(response)['status'], 'unknown')
        response = copy.deepcopy(self.response)
        response['incomplete']['counts']['unresolved'] = 1
        self.assertEqual(self.call(response)['status'], 'unknown')
        self.assertEqual(self.call({})['status'], 'unknown')

    def test_unavailable_provider_is_unknown(self):
        with mock.patch.object(verification.subprocess, 'run', side_effect=FileNotFoundError):
            self.assertEqual(verification.impact('/repo', ['a.py'])['status'], 'unknown')


class ChangedPathsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        (self.repo / 'old name.py').write_text('content\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        self.base = self.git('rev-parse', 'HEAD').strip()

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], text=True)

    def test_rename_includes_both_paths(self):
        self.git('mv', 'old name.py', 'new name.py')
        self.git('commit', '-qm', 'rename')
        self.assertEqual(verification.changed_paths(self.repo, self.base, 'HEAD'),
                         ['new name.py', 'old name.py'])

    def test_delete_is_included(self):
        self.git('rm', '-q', 'old name.py')
        self.git('commit', '-qm', 'delete')
        self.assertEqual(verification.changed_paths(self.repo, self.base, 'HEAD'), ['old name.py'])

    def test_change_records_preserve_rename(self):
        self.git('mv', 'old name.py', 'new name.py')
        self.git('commit', '-qm', 'rename')
        self.assertEqual(verification.changed_records(self.repo, self.base, 'HEAD'),
                         [{'status': 'R', 'old_path': 'old name.py', 'path': 'new name.py'}])

    def test_change_records_preserve_deletion(self):
        self.git('rm', '-q', 'old name.py')
        self.git('commit', '-qm', 'delete')
        self.assertEqual(verification.changed_records(self.repo, self.base, 'HEAD'),
                         [{'status': 'D', 'path': 'old name.py'}])

    def test_plan_binds_commits_and_recommends_all_runners_on_uncertainty(self):
        (self.repo / 'unknown.py').write_text('changed\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'candidate')
        candidate = self.git('rev-parse', 'HEAD').strip()
        policy = {'base': self.base, 'policy_hash': 'digest', 'topology': {
            'runners': [{'id': 'one', 'full': ['test-one']}, {'id': 'two', 'full': ['test-two']}],
            'targets': [{'id': 'linux'}, {'id': 'windows'}],
        }}
        with mock.patch.object(verification, 'load_topology', return_value=policy):
            plan = verification.plan(self.repo, self.base, candidate)
        self.assertEqual(plan['bindings']['base'], self.base)
        self.assertEqual(plan['bindings']['candidate'], candidate)
        self.assertEqual(plan['bindings']['tree'], self.git('rev-parse', 'HEAD^{tree}').strip())
        self.assertEqual(plan['bindings']['policy_hash'], 'digest')
        self.assertEqual(plan['changed_paths'], ['unknown.py'])
        self.assertEqual([item['runner'] for item in plan['recommendations']], ['one', 'two'])
        self.assertEqual(plan['targets'], ['linux', 'windows'])
        self.assertTrue(plan['unknowns'])

    def test_plan_uses_validated_candidate_pinned_evidence(self):
        files = {'.zygo/verification.toml': POLICY, 'docs/adr/0001.md': ADR,
                 'docs/portable.md': EVIDENCE.decode(), 'docs/results.txt': 'observed',
                 'src/example.py': 'value = 1', 'tests/test_x.py': 'pass'}
        for path, content in files.items():
            file = self.repo / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(content)
        self.git('add', '.')
        self.git('commit', '-qm', 'candidate')
        candidate = self.git('rev-parse', 'HEAD').strip()
        # Select only the mapped source to isolate target grouping from mapping fallbacks.
        with mock.patch.object(verification, 'changed_paths', return_value=['src/example.py']), \
             mock.patch.object(verification, 'changed_records', return_value=[{'status': 'M', 'path': 'src/example.py'}]), \
             mock.patch.object(verification, 'impact', return_value={'status': 'complete', 'files': []}):
            result = verification.plan(self.repo, self.base, candidate, policy_ref=candidate)
        self.assertEqual(result['target_checks']['tests'][0]['covered_targets'], ['linux', 'windows'])
        self.assertEqual(result['target_checks']['tests'][0]['test'], 'tests/test_x.py')

    def test_provider_failure_policy(self):
        (self.repo / 'new.py').write_text('new')
        self.git('add', '.')
        self.git('commit', '-qm', 'candidate')
        policy = {'base': self.base, 'policy_hash': 'digest', 'topology': {
            'meta': {'provider': 'act-lite', 'downgrade': 'fail-closed'},
            'runners': [{'id': 'one', 'full': ['test-all']}], 'targets': [{'id': 'linux'}],
        }}
        with mock.patch.object(verification, 'load_topology', return_value=policy), \
             mock.patch.object(verification, 'impact', return_value={'status': 'unknown', 'files': []}):
            with self.assertRaises(verification.TopologyError):
                verification.plan(self.repo, self.base, 'HEAD')
            policy['topology']['meta']['downgrade'] = 'degrade'
            result = verification.plan(self.repo, self.base, 'HEAD')
            self.assertEqual(result['recommendations'][0]['argv'], ['test-all'])
            self.assertEqual(result['targets'], ['linux'])
            self.assertTrue(any('cross-runner dependents are unknown' in item for item in result['unknowns']))

    def test_empty_diff_uses_full_with_fail_closed(self):
        policy = {'base': self.base, 'policy_hash': 'digest', 'topology': {
            'meta': {'provider': 'act-lite', 'downgrade': 'fail-closed'},
            'runners': [{'id': 'one', 'full': ['test-all']}], 'targets': [{'id': 'linux'}],
        }}
        with mock.patch.object(verification, 'load_topology', return_value=policy):
            result = verification.plan(self.repo, self.base, self.base)
        self.assertEqual(result['recommendations'][0]['argv'], ['test-all'])
        self.assertIn('empty diff or uncovered paths', result['target_checks']['tests'][0]['reason'])

    def test_plan_rejects_dirty_or_wrong_checkout_and_unrelated_base(self):
        policy = {'base': self.base, 'policy_hash': 'digest', 'topology': {
            'runners': [{'id': 'one', 'full': ['test-one']}], 'targets': [{'id': 'linux'}],
        }}
        (self.repo / 'new.py').write_text('new\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'candidate')
        candidate = self.git('rev-parse', 'HEAD').strip()
        with mock.patch.object(verification, 'load_topology', return_value=policy):
            with self.subTest('wrong checkout'), self.assertRaises(verification.TopologyError):
                verification.plan(self.repo, self.base, self.base)
            (self.repo / 'untracked').write_text('dirty')
            with self.subTest('dirty checkout'), self.assertRaises(verification.TopologyError):
                verification.plan(self.repo, self.base, candidate)
            (self.repo / 'untracked').unlink()
            self.git('checkout', '--orphan', 'unrelated', '-q')
            self.git('commit', '--allow-empty', '-qm', 'unrelated')
            unrelated = self.git('rev-parse', 'HEAD').strip()
            self.git('checkout', '-q', candidate)
            with self.subTest('unrelated base'), self.assertRaises(verification.TopologyError):
                verification.plan(self.repo, unrelated, candidate)

    def test_verify_keeps_full_selection_reason(self):
        selected = {'bindings': {'policy_hash': 'digest', 'tree': 'tree'},
                    'target_checks': {'tests': [{'runner': 'one', 'reason': 'impact evidence incomplete'}]}}
        with tempfile.TemporaryDirectory() as logs, \
             mock.patch.object(verification, 'plan', return_value=selected):
            result = verification.verify(self.repo, self.base, self.base, self.base, logs)
        self.assertIn('full test scope requires separate approval', result['reason'])
        self.assertIn('impact evidence incomplete', result['reason'])

    def test_unknown_revision_fails(self):
        with self.assertRaises(verification.TopologyError):
            verification.changed_paths(self.repo, self.base, 'missing-revision')


class MappingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        (self.repo / 'tests').mkdir()
        (self.repo / 'tests/test_a.py').write_text('test')
        self.runners = [
            {'id': 'a', 'roots': ['src', 'tests'], 'test_mapping': {'src': ['tests/test_a.py'], 'tests': ['tests/test_a.py']},
             'targeted': ['test', '{target}'], 'full': ['test-all'], 'target_format': 'file'},
            {'id': 'b', 'roots': ['other'], 'test_mapping': {'other': ['tests/test_a.py']},
             'targeted': ['other', '{target}'], 'full': ['other-all'], 'target_format': 'file'},
        ]

    def select(self, paths, files=(), changes=None, status='complete'):
        return verification.select_runners(self.repo, self.runners, paths,
            changes if changes is not None else [{'status': 'M', 'path': p} for p in paths],
            {'status': status, 'files': list(files)})

    def test_mapping_deduplicates_and_omits_unrelated_runner(self):
        result = self.select(['src/a.py'], ['src/b.py'])
        self.assertEqual([(r['runner'], r['argv']) for r in result], [('a', ['test', 'tests/test_a.py'])])

    def test_unmapped_covered_and_missing_test_use_full_runner(self):
        for path in ('src2/a.py', 'src/config.toml', 'src/deps.lock'):
            with self.subTest(path=path):
                result = self.select([path])
                expected = ['a', 'b'] if path.startswith('src2') else ['a']
                self.assertEqual([r['runner'] for r in result], expected)
                self.assertTrue(all(r['argv'] in (['test-all'], ['other-all']) for r in result))
        (self.repo / 'tests/test_a.py').unlink()
        self.assertEqual(self.select(['src/a.py'])[0]['argv'], ['test-all'])

    def test_unknown_impact_selects_full_covering_runners(self):
        result = self.select(['src/a.py'], status='unknown')
        self.assertEqual([(item['runner'], item['argv']) for item in result], [('a', ['test-all'])])
        self.assertIn('cross-runner dependents unknown', result[0]['reason'])
        self.assertEqual([item['runner'] for item in self.select(['src/a.py', 'other/b.py'], status='unknown')], ['a', 'b'])
        self.assertEqual([item['runner'] for item in self.select(['uncovered.py'], status='unknown')], ['a', 'b'])

    def test_uncertainty_and_removal_use_full_commands(self):
        for paths, changes, status in [([], [], 'unknown'), (['src/a.py'], None, 'unknown'),
                (['src/a.py'], [{'status': 'D', 'path': 'src/a.py'}], 'complete'),
                (['src/a.py'], [{'status': 'R', 'old_path': 'src/old.py', 'path': 'src/a.py'}], 'complete')]:
            with self.subTest(paths=paths, changes=changes, status=status):
                result = self.select(paths, changes=changes, status=status)
                self.assertTrue(result)
                self.assertTrue(all(r['argv'] in (['test-all'], ['other-all']) for r in result))
