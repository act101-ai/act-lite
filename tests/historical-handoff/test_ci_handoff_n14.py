import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / "docs/ci-skills-handoff/n14.json"
SOURCE_REV = "deaab8875a0c0309de7a5586c8e2179cfad11d97"
SKILLS = set("audit-debt ci-architect ci-audit ci-migrate ci-verify define-work deliver-work diagnose-defect execute-work map-repo plan-work review-change take-it-from-here work-graph".split())
REPOS = [
    ("https://github.com/act101-ai/skills.git", SOURCE_REV),
    ("git@github.com:act101-ai/act.git", "97749acb8094a10d073bf49b9d1b97aa0db6bf5f"),
    ("git@github.com:act101-ai/act-lite.git", "21e4f0e72c06f991476da84939e11322f577b3d3"),
]


def run(argv, cwd, env=None):
    return subprocess.run(argv, cwd=cwd, env=env, text=True, capture_output=True, timeout=8)


def verify(path):
    data = json.loads(path.read_text())
    entries = [data["source"], *data["compositions"]]
    assert len(entries) == 3
    for entry, (remote, revision) in zip(entries, REPOS):
        assert (entry["repository"], entry["revision"]) == (remote, revision)
        checkout = Path(entry["path"])
        for args, expected in [(('remote', 'get-url', 'origin'), remote), (('rev-parse', 'HEAD'), revision), (('status', '--porcelain'), '')]:
            result = run(['git', *args], checkout)
            assert result.returncode == 0 and result.stdout.strip() == expected
    assert data['standalone'] == {'marketplace': 'act101-skills-marketplace', 'plugin': 'act101-skills', 'version': '0.1.0', 'result': 'passed', 'commands': ['marketplace add', 'install', 'list', 'uninstall', 'list']}
    assert data['composition_command'] == 'python3 scripts/compose-skills.py check SOURCE'
    assert data['composition_result'] == 'passed: 14 skill trees each'
    assert 'not proven' in data['qualification'] and data['cutover'] and data['rollback']
    source = Path(entries[0]['path'])
    assert {p.name for p in (source / 'plugin/skills').iterdir()} == SKILLS
    assert [(e['plugin'], e['version']) for e in entries[1:]] == [('act101', '2.9.15'), ('act-lite', '1.3.17')]
    for entry, name, version in zip(entries, ('act101-skills', 'act101', 'act-lite'), ('0.1.0', '2.9.15', '1.3.17')):
        checkout = Path(entry['path'])
        plugin = json.loads((checkout / 'plugin/.claude-plugin/plugin.json').read_text())
        market = json.loads((checkout / '.claude-plugin/marketplace.json').read_text())
        if name == 'act101-skills':
            assert market['name'] == 'act101-skills-marketplace'
        match = [p for p in market['plugins'] if p['name'] == name]
        assert plugin['name'] == name and plugin['version'] == version
        assert len(match) == 1 and match[0]['version'] == version and match[0]['source'] == './plugin'
    assert (Path(entries[1]['path']) / 'scripts/skills-revision.txt').read_text().strip() == SOURCE_REV
    pin = json.loads((Path(entries[2]['path']) / 'scripts/skills-pin.json').read_text())
    assert pin['repository'] == REPOS[0][0] and pin['revision'] == SOURCE_REV and set(pin['skills']) == SKILLS
    for entry in entries[1:]:
        result = run([sys.executable, 'scripts/compose-skills.py', 'check', str(source)], entry['path'])
        assert result.returncode == 0 and f'14 skill' in result.stdout and SOURCE_REV in result.stdout, result.stdout + result.stderr
    return data


class HandoffTest(unittest.TestCase):
    def test_evidence_and_drift_fixture(self):
        data = verify(HANDOFF)
        source = Path(data['source']['path'])
        with tempfile.TemporaryDirectory() as tmp:
            for entry in data['compositions']:
                checkout = Path(entry['path'])
                fixture = Path(tmp) / entry['plugin']
                shutil.copytree(checkout / 'scripts', fixture / 'scripts', ignore=shutil.ignore_patterns('__pycache__'))
                shutil.copytree(checkout / 'plugin/skills', fixture / 'plugin/skills')
                cmd = [sys.executable, 'scripts/compose-skills.py', 'check', str(source)]
                self.assertEqual(run(cmd, fixture).returncode, 0)
                (fixture / 'plugin/skills/ci-audit/SKILL.md').write_text('drift')
                self.assertNotEqual(run(cmd, fixture).returncode, 0)

    def test_missing_and_failed_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'handoff.json'
            with self.assertRaises(FileNotFoundError):
                verify(path)
            data = json.loads(HANDOFF.read_text())
            data['standalone']['result'] = 'failed'
            path.write_text(json.dumps(data))
            with self.assertRaises(AssertionError):
                verify(path)

    def test_native_standalone(self):
        data = verify(HANDOFF)
        source = Path(data['source']['path'])
        ident = 'act101-skills@act101-skills-marketplace'
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, HOME=tmp, CLAUDE_CONFIG_DIR=str(Path(tmp) / 'config'), DISABLE_AUTOUPDATER='1')
            env.pop('CLAUDECODE', None)
            def native(*args):
                result = run(['claude', 'plugin', *args], tmp, env)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout
            native('marketplace', 'add', str(source))
            native('install', ident)
            installed = json.loads(native('list', '--json'))
            matches = [p for p in installed if p['id'] == ident]
            self.assertEqual(len(matches), 1)
            self.assertEqual(matches[0]['version'], '0.1.0')
            self.assertEqual(Path(matches[0]['readFromFolder']).resolve(), (source / 'plugin').resolve())
            native('uninstall', ident)
            self.assertNotIn(ident, [p['id'] for p in json.loads(native('list', '--json'))])
