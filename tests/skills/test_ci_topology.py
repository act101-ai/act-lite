import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / 'plugin/skills/ci-verify/scripts/verification.py'
spec = importlib.util.spec_from_file_location('verification', SCRIPT)
verification = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verification)

POLICY = '''
[meta]
schema = 1
adr = "docs/adr/0001.md"
provider = "act-lite"
downgrade = "degrade"
mode = "shadow"
[receipt]
mode = "best-effort"
bind = ["base", "tree", "topology"]
cache = ".zygo/cache/last-receipt.json"
[reconciliation]
strategy = "manual"
max_attempts = 3
[[runners]]
id = "python"
roots = ["src"]
targeted = ["python3", "-m", "unittest", "{target}"]
full = ["python3", "-m", "unittest"]
target_format = "file"
test_mapping = { "src" = ["tests/test_x.py"] }
adr = "#runner"
[tiers.local]
execution = "manual"
checks = ["test"]
kind = "test"
runners = ["python"]
trigger = "manual"
provider = "optional"
adr = "#local"
[tiers.integration]
execution = "manual"
checks = ["test"]
kind = "test"
runners = ["python"]
trigger = "manual"
provider = "optional"
adr = "#integration"
[tiers.async]
execution = "manual"
checks = ["test"]
kind = "test"
runners = ["python"]
trigger = "manual"
provider = "optional"
adr = "#async"
cadence = "weekly"
[fallbacks]
full_local = "#fallback"
integration = "#fallback"
[[targets]]
id = "linux"
configuration = "default"
[[targets]]
id = "windows"
configuration = "default"
[[equivalence_groups]]
id = "portable"
targets = ["linux", "windows"]
configuration = "default"
scope = ["tests/test_x.py"]
evidence = ["docs/portable.md"]
assumptions = ["no platform calls"]
unknowns = []
'''
ADR = '# Context\n# Decision\n# Tier justification\n# Runner\n# Local\n# Integration\n# Async\n# Fallback\n# Deferred decisions\n# Retirement record\n'
EVIDENCE = b'''configuration = "default"
targets = ["linux", "windows"]
scope = ["tests/test_x.py"]
platform_differences = []
unknowns = []
[[findings]]
source = "docs/results.txt"
scope = ["tests/test_x.py"]
targets = ["linux", "windows"]
configuration = "default"
result = "equivalent"
'''

class TopologyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        self.write('.zygo/verification.toml', POLICY)
        self.write('docs/adr/0001.md', ADR)
        self.write('docs/portable.md', EVIDENCE.decode())
        self.write('docs/results.txt', 'Observed matching results')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')
        self.base = self.git('rev-parse', 'HEAD').strip()

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], text=True)

    def write(self, path, text):
        file = self.repo / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def load(self):
        return verification.load_topology(self.repo, self.base)

    def commit_policy(self, policy):
        self.write('.zygo/verification.toml', policy)
        self.git('add', '.')
        self.git('commit', '-qm', 'change')
        self.base = self.git('rev-parse', 'HEAD').strip()

    def test_pinned_objects_not_candidate_files(self):
        self.write('.zygo/verification.toml', 'invalid')
        self.write('docs/adr/0001.md', 'changed')
        result = self.load()
        self.assertEqual(result['base'], self.base)
        self.assertEqual(result['tree'], self.git('rev-parse', self.base + '^{tree}').strip())
        self.assertEqual(result['topology']['equivalence_groups'][0]['id'], 'portable')
        self.assertEqual(len(result['policy_hash']), 64)
        self.assertEqual(result['adr_anchors']['#runner'], {'path': 'docs/adr/0001.md', 'line': 4, 'heading': 'Runner'})
        self.assertNotIn('#missing', result['adr_anchors'])

    def test_invalid_policy_fails(self):
        for policy in ('not toml', POLICY.replace('schema = 1', 'schema = 2'), POLICY.replace('mode = "shadow"', 'mode = "enforced"'), POLICY.replace('#runner', '#missing'), POLICY.replace('roots = ["src"]', 'roots = ["../outside"]'), POLICY.replace('{target}', '{bad}')):
            with self.subTest(policy=policy[:30]):
                with self.assertRaises(verification.TopologyError):
                    verification.validate_topology(policy.encode(), ADR.encode(), lambda path: EVIDENCE)

    def test_missing_and_malformed_evidence_fail(self):
        for replacement in ('evidence = []', 'evidence = ["../bad"]', 'evidence = ["docs/missing.md"]'):
            policy = POLICY.replace('evidence = ["docs/portable.md"]', replacement)
            with self.subTest(replacement=replacement):
                with self.assertRaises(verification.TopologyError):
                    verification.validate_topology(policy.encode(), ADR.encode(), lambda path: None)

    def test_malformed_evidence_fails(self):
        for evidence in (b'not toml', b'configuration = "wrong"\ntargets = ["linux", "windows"]\nrationale = "claim"', b'configuration = "default"\ntargets = ["linux"]\nrationale = "claim"'):
            with self.subTest(evidence=evidence):
                with self.assertRaises(verification.TopologyError):
                    verification.validate_topology(POLICY.encode(), ADR.encode(), lambda path: evidence)

    def test_evidence_scope_and_findings_must_agree(self):
        cases = [
            b'configuration = "default"\ntargets = ["linux", "windows"]\nrationale = "claim"',
            EVIDENCE.replace(b'tests/test_x.py', b'tests/other.py', 1),
            EVIDENCE.replace(b'result = "equivalent"', b'result = "different"'),
            EVIDENCE.replace(b'platform_differences = []', b'platform_differences = ["paths"]'),
            EVIDENCE.replace(b'unknowns = []', b'unknowns = ["coverage"]'),
            EVIDENCE.replace(b'docs/results.txt', b'docs/missing.txt'),
        ]
        for evidence in cases:
            with self.subTest(evidence=evidence):
                def read(path):
                    return evidence if path == 'docs/portable.md' else None
                with self.assertRaises(verification.TopologyError):
                    verification.validate_topology(POLICY.encode(), ADR.encode(), read)

    def test_missing_policy_and_adr_fail(self):
        for path in ('.zygo/verification.toml', 'docs/adr/0001.md'):
            self.git('rm', '-q', path)
            self.git('commit', '-qm', 'remove')
            self.base = self.git('rev-parse', 'HEAD').strip()
            with self.assertRaises(verification.TopologyError):
                self.load()
            self.git('reset', '--hard', '-q', 'HEAD^')

    def test_duplicate_and_unknown_references_fail(self):
        for policy in (POLICY.replace('id = "windows"', 'id = "linux"'), POLICY.replace('["linux", "windows"]', '["linux", "unknown"]'), POLICY.replace('runners = ["python"]', 'runners = ["missing"]', 1), POLICY + '\nextra = true\n'):
            with self.subTest(policy=policy):
                with self.assertRaises(verification.TopologyError):
                    verification.validate_topology(policy.encode(), ADR.encode(), lambda path: EVIDENCE)

if __name__ == '__main__':
    unittest.main()
