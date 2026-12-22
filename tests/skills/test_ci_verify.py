import base64
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[2] / 'plugin/skills/ci-verify/scripts/verification.py'
spec = importlib.util.spec_from_file_location('verification', SCRIPT)
verification = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verification)


class LocalExecutionTests(unittest.TestCase):
    def test_pass_requires_positive_test_count_and_preserves_log(self):
        log = b'output\nRan 2 tests in 0.001s\n\nOK\n'
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            return subprocess.CompletedProcess(argv, 0, log)

        result = verification.execute_local(['test', 'a; b'], '/repo', runner)
        self.assertEqual(result, {'status': 'passed', 'log': log, 'test_count': 2})
        self.assertEqual(calls, [(['test', 'a; b'], {
            'cwd': '/repo', 'stdout': subprocess.PIPE, 'stderr': subprocess.STDOUT,
            'timeout': 300, 'check': False,
        })])

    def test_python_excludes_skips_and_expected_failures(self):
        for summary, count, status in [
            (b'OK (skipped=3)', 0, 'unknown'),
            (b'OK (skipped=2)', 1, 'passed'),
            (b'OK (skipped=1, expected failures=2)', 0, 'unknown'),
            (b'OK (expected failures=1)', 2, 'passed'),
        ]:
            log = b'Ran 3 tests in 0.1s\n\n' + summary + b'\n'
            runner = lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0, log)
            with self.subTest(summary=summary):
                result = verification.execute_local(['test'], '/repo', runner)
                self.assertEqual((result['test_count'], result['status']), (count, status))

    def test_failed_unknown_and_rust_test_count(self):
        for code, log, status, count in [
            (1, b'Ran 1 test in 0.1s\n', 'failed', None),
            (0, b'Ran 0 tests in 0.1s\n', 'unknown', 0),
            (0, b'no evidence\n', 'unknown', None),
            (0, b'Ran 3 tests in 0.1s\n', 'unknown', None),
            (0, b'test result: ok. 3 passed; 0 failed;\n', 'passed', 3),
        ]:
            with self.subTest(log=log):
                runner = lambda argv, **kwargs: subprocess.CompletedProcess(argv, code, log)
                self.assertEqual(verification.execute_local(['test'], '/repo', runner),
                                 {'status': status, 'log': log, 'test_count': count})

    def test_timeout_and_launch_error_are_unknown(self):
        def timeout(argv, **kwargs):
            raise subprocess.TimeoutExpired(argv, 10, output=b'partial')

        def missing(argv, **kwargs):
            raise FileNotFoundError()

        self.assertEqual(verification.execute_local(['test'], '/repo', timeout),
                         {'status': 'unknown', 'log': b'partial', 'test_count': None, 'reason': 'test execution timed out'})
        self.assertEqual(verification.execute_local(['test'], '/repo', missing),
                         {'status': 'unknown', 'log': b'', 'test_count': None})

    def test_trusted_policy_accepts_explicit_target_and_count_format(self):
        from test_ci_topology import ADR, EVIDENCE, POLICY
        policy = POLICY.replace('[[runners]]', '[[runners]]\ncount_format = "python"', 1)
        policy = policy.replace('[[targets]]', '[[targets]]\nargv = ["env", "TARGET=linux"]', 1)
        topology, _ = verification.validate_topology(
            policy.encode(), ADR.encode(), lambda path: EVIDENCE if path == 'docs/portable.md' else b'results')
        self.assertEqual(topology['targets'][0]['argv'], ['env', 'TARGET=linux'])
        self.assertEqual(topology['runners'][0]['count_format'], 'python')
        contract = policy.replace('count_format = "python"', 'count_format = "exit-code"\nnonempty_tests = true')
        topology, _ = verification.validate_topology(contract.encode(), ADR.encode(), lambda path: EVIDENCE)
        self.assertTrue(topology['runners'][0]['nonempty_tests'])
        for invalid in (policy.replace('count_format = "python"', 'count_format = "other"'),
                        policy.replace('TARGET=linux', '{target}')):
            with self.assertRaises(verification.TopologyError):
                verification.validate_topology(invalid.encode(), ADR.encode(), lambda path: EVIDENCE)

    def test_count_format_and_non_test_checks(self):
        runner = lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0, b'Ran 2 tests in 0.1s\n\nOK\n')
        self.assertEqual(verification.execute_local(['test'], '/repo', runner, count_format='rust')['status'], 'unknown')
        self.assertEqual(verification.execute_local(['test'], '/repo', runner, count_format='python')['test_count'], 2)
        for kind in ('build', 'smoke'):
            empty = lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0, b'')
            self.assertEqual(verification.execute_local(['check'], '/repo', empty, kind=kind)['status'], 'passed')

    def test_exit_code_requires_nonempty_contract(self):
        runner = lambda argv, **kwargs: subprocess.CompletedProcess(argv, 0, b'')
        self.assertEqual(verification.execute_local(['test'], '/repo', runner, count_format='exit-code')['status'], 'unknown')
        self.assertEqual(verification.execute_local(['test'], '/repo', runner, count_format='exit-code', nonempty_tests=True)['status'], 'passed')
        failure = lambda argv, **kwargs: subprocess.CompletedProcess(argv, 1, b'')
        self.assertEqual(verification.execute_local(['test'], '/repo', failure, count_format='exit-code', nonempty_tests=True)['status'], 'failed')

    def test_rejects_non_argument_vectors(self):
        for argv in ('test', [], [''], [1]):
            with self.subTest(argv=argv), self.assertRaises(ValueError):
                verification.execute_local(argv, '/repo')


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / 'repo'
        self.repo.mkdir()
        self.logs = Path(self.tmp.name) / 'logs'
        self.check = {'runner': 'python', 'argv': ['fake-runner', 'tests/a.py'],
                      'test': 'tests/a.py', 'configuration': 'default',
                      'covered_targets': ['linux', 'windows']}
        self.plan = {'bindings': {'candidate': 'candidate', 'base': 'base',
                                  'tree': 'tree', 'policy': 'policy', 'policy_hash': 'digest'},
                     'targets': ['linux', 'windows'],
                     'target_checks': {'tests': [self.check]}}

    def run_verify(self):
        return verification.verify(self.repo, 'policy', 'base', 'candidate', self.logs)

    def test_no_changed_paths_selects_full_even_with_impact(self):
        runners = [{'id': 'python', 'roots': ['src'], 'full': ['all'],
                    'targeted': ['test', '{target}'], 'target_format': 'file',
                    'test_mapping': {'src': ['tests/a.py']}}]
        selected = verification.select_runners(self.repo, runners, [], [],
                                               {'status': 'complete', 'files': ['src/a.py']})
        self.assertEqual(selected[0]['argv'], ['all'])
        self.assertNotIn('test', selected[0])

    def test_remaining_budget_stops_later_checks(self):
        self.plan['target_checks']['tests'] = [self.check, self.check]
        with patch.object(verification, 'plan', return_value=self.plan), \
             patch.object(verification, '_clean_candidate', return_value=True), \
             patch.object(verification.time, 'monotonic', side_effect=[0, 100, 300]), \
             patch.object(verification, 'execute_local', return_value={
                 'status': 'passed', 'log': b'', 'test_count': 1}) as execute:
            result = self.run_verify()
        self.assertEqual(result['result'], 'unknown')
        self.assertIn('time budget exhausted', result['reason'])
        self.assertEqual(execute.call_args.kwargs['timeout'], 200)
        self.assertEqual(execute.call_count, 1)

    def test_group_executes_once_and_writes_log(self):
        with patch.object(verification, 'plan', return_value=self.plan), \
             patch.object(verification, '_clean_candidate', return_value=True) as clean, \
             patch.object(verification, 'execute_local', return_value={
                 'status': 'passed', 'log': b'Ran 1 test in 0.1s\n', 'test_count': 1}) as execute:
            result = self.run_verify()
        self.assertEqual(result['result'], 'passed')
        self.assertEqual(result['selection'], 'mapped')
        self.assertEqual(result['policy_digest'], 'digest')
        self.assertEqual(clean.call_count, 2)
        self.assertEqual(execute.call_args.args, (self.check['argv'], self.repo))
        self.assertGreater(execute.call_args.kwargs['timeout'], 0)
        self.assertLessEqual(execute.call_args.kwargs['timeout'], 300)
        self.assertEqual(result['logs'][0]['file'], 'verification-0.log')
        self.assertEqual((self.logs / result['logs'][0]['file']).read_bytes(), b'Ran 1 test in 0.1s\n')

    def test_fake_runner_process(self):
        import sys
        self.check['argv'] = [sys.executable, '-c', "print('Ran 1 test in 0.1s\\n\\nOK')"]
        with patch.object(verification, 'plan', return_value=self.plan), \
             patch.object(verification, '_clean_candidate', return_value=True):
            result = self.run_verify()
        self.assertEqual(result['result'], 'passed')
        self.assertIn(b'Ran 1 test', (self.logs / result['logs'][0]['file']).read_bytes())

    def test_full_and_unsupported_targets_do_not_execute(self):
        for change in ('full', 'configuration', 'targets'):
            with self.subTest(change=change):
                check = dict(self.check)
                if change == 'full':
                    del check['test']
                elif change == 'configuration':
                    check['configuration'] = 'custom'
                else:
                    check['covered_targets'] = ['linux']
                self.plan['target_checks']['tests'] = [check]
                with patch.object(verification, 'plan', return_value=self.plan), \
                     patch.object(verification, 'execute_local') as execute:
                    result = self.run_verify()
                self.assertEqual(result['result'], 'unknown')
                execute.assert_not_called()

    def test_plan_applies_trusted_target_commands(self):
        from test_ci_topology import ADR, EVIDENCE, POLICY
        policy = POLICY.replace('[[runners]]', '[[runners]]\ncount_format = "python"', 1)
        policy = policy.replace('[[targets]]', '[[targets]]\nargv = ["env", "TARGET=linux"]', 1)
        policy = policy.replace('[[targets]]\nid = "windows"',
                                '[[targets]]\nargv = ["env", "TARGET=windows"]\nid = "windows"')
        topology, _ = verification.validate_topology(
            policy.encode(), ADR.encode(), lambda path: EVIDENCE if path == 'docs/portable.md' else b'results')
        recommendation = {'runner': topology['runners'][0]['id'], 'argv': ['test', 'tests/a.py'], 'test': 'tests/a.py'}
        ok = subprocess.CompletedProcess([], 0, b'')
        with patch.object(verification, '_resolve', side_effect=lambda repo, ref, kind: 'candidate' if ref == 'HEAD' else ref), \
             patch.object(verification.subprocess, 'run', return_value=ok), \
             patch.object(verification, 'load_topology', return_value={'topology': topology, 'base': 'policy', 'policy_hash': 'digest'}), \
             patch.object(verification, 'changed_paths', return_value=[]), \
             patch.object(verification, 'changed_records', return_value=[]), \
             patch.object(verification, 'impact', return_value={'status': 'complete', 'files': []}), \
             patch.object(verification, 'select_runners', return_value=[recommendation]):
            checks = verification.plan(self.repo, 'base', 'candidate', 'policy')['target_checks']['tests']
        self.assertEqual([check['argv'][:2] for check in checks],
                         [['env', 'TARGET=linux'], ['env', 'TARGET=windows']])
        self.assertTrue(all(check['explicit_target'] and check['count_format'] == 'python' for check in checks))

    def test_approved_full_command_runs_with_same_limits(self):
        del self.check['test']
        with patch.object(verification, 'plan', return_value=self.plan), \
             patch.object(verification, '_clean_candidate', return_value=True), \
             patch.object(verification, 'execute_local', return_value={
                 'status': 'passed', 'log': b'Ran 1 test in 0.1s\n', 'test_count': 1}) as execute:
            result = verification.verify(self.repo, 'policy', 'base', 'candidate', self.logs, approve_full=True)
        self.assertEqual(result['result'], 'passed')
        self.assertEqual(result['selection'], 'full')
        self.assertEqual(execute.call_args.args, (self.check['argv'], self.repo))
        self.assertLessEqual(execute.call_args.kwargs['timeout'], 300)

    def test_explicit_targets_execute_separately(self):
        checks = [dict(self.check, argv=['env', f'TARGET={target}', 'fake-runner', 'tests/a.py'],
                       covered_targets=[target], configuration=target, explicit_target=True,
                       count_format='python') for target in ('linux', 'windows')]
        self.plan['target_checks']['tests'] = checks
        with patch.object(verification, 'plan', return_value=self.plan), \
             patch.object(verification, '_clean_candidate', return_value=True), \
             patch.object(verification, 'execute_local', return_value={
                 'status': 'passed', 'log': b'Ran 1 test in 0.1s\n', 'test_count': 1}) as execute:
            result = self.run_verify()
        self.assertEqual(result['result'], 'passed')
        self.assertEqual([call.args[0] for call in execute.call_args_list], [check['argv'] for check in checks])
        self.assertTrue(all(call.kwargs['count_format'] == 'python' and 0 < call.kwargs['timeout'] <= 300
                            for call in execute.call_args_list))

    def test_failure_and_dirty_checkout(self):
        for status, clean, expected in [('failed', [True, True], 'failed'),
                                         ('passed', [True, False], 'unknown'),
                                         ('unknown', [True, True], 'unknown')]:
            with self.subTest(status=status, clean=clean), \
                 patch.object(verification, 'plan', return_value=self.plan), \
                 patch.object(verification, '_clean_candidate', side_effect=clean), \
                 patch.object(verification, 'execute_local', return_value={
                     'status': status, 'log': b'', 'test_count': None}):
                self.assertEqual(self.run_verify()['result'], expected)

    def test_ci_never_plans_or_executes(self):
        with patch.object(verification, 'plan') as planner, \
             patch.object(verification, 'execute_local') as execute:
            result = verification.verify(self.repo, 'policy', 'base', 'candidate', self.logs, ci=True)
        self.assertEqual(result['result'], 'unknown')
        planner.assert_not_called()
        execute.assert_not_called()


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        (self.repo / '.gitignore').write_text('.zygo/cache/\n')
        self.input = self.repo / 'receipt.json'
        self.receipt = {'schema': 1, 'base': 'base', 'tree': 'tree', 'policy_hash': 'digest',
                        'provider': 'act-lite', 'gates': [{'check': 'test', 'status': 'failed'}],
                        'custody': {'work_unit': 'unit', 'intent': 'test', 'workspace': 'local'}}

    def inspect(self):
        def resolve(repo, revision, kind):
            return 'tree' if kind == 'tree' else revision
        policy = {'policy_hash': 'digest', 'topology': {'meta': {'provider': 'act-lite'}}}
        original_run = subprocess.run
        with patch.object(verification, '_resolve', side_effect=resolve), \
             patch.object(verification, 'load_topology', return_value=policy), \
             patch.object(verification.subprocess, 'run') as run:
            def execute(argv, **kwargs):
                if 'merge-base' in argv:
                    return subprocess.CompletedProcess(argv, 0)
                return original_run(argv, **kwargs)
            run.side_effect = execute
            return verification.inspect_receipt(self.repo, 'base', 'candidate', self.input)

    def test_forged_match_is_untrusted_and_cached_with_trailer(self):
        self.input.write_text(json.dumps(self.receipt))
        result = self.inspect()
        self.assertEqual(result['status'], 'matching-but-untrusted')
        self.assertFalse(result['trusted'])
        self.assertFalse(result['skip'])
        self.assertEqual(result['checks'][0]['status'], 'failed')
        self.assertTrue(result['cached'])
        encoded = result['trailer'].split(' ', 1)[1]
        self.assertEqual(json.loads(base64.b64decode(encoded)), self.receipt)
        self.assertEqual(json.loads((self.repo / '.zygo/cache/last-receipt.json').read_text()), self.receipt)

    def test_stale_bindings_and_malformed_or_missing(self):
        for field in ('base', 'tree', 'policy_hash', 'provider'):
            with self.subTest(field=field):
                value = dict(self.receipt, **{field: 'old'})
                self.input.write_text(json.dumps(value))
                result = self.inspect()
                self.assertEqual(result['status'], 'stale')
                self.assertFalse(result['skip'])
        for raw in ('{', '{"schema": 1, "schema": 1}', 'x' * 65537):
            self.input.write_text(raw)
            self.assertEqual(self.inspect()['status'], 'unknown')
        self.input.unlink()
        self.assertEqual(self.inspect()['reason'], 'missing receipt')


if __name__ == '__main__':
    unittest.main()
