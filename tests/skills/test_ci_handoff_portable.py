"""Portable checks for recorded evidence and the checked-in skills product."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORDS = {
    'n1.json': '8cc69e5d7ab781f83c0d57b57b08d1d9005df5492c3dd57c64b4047b96f7b5dd',
    'n2.json': 'e28b5b3cc2e80de9d6e4ce70589b3a90b27417000b4118702938dc72b7a797eb',
    'n3.json': '81b5223e40ea90d8e840b00a66d3df38d787345e8747c8242ccb04aebe43d7da',
    'n4.json': 'ccc61af4d8ed323f19639236053dcc81253b254df27e1cb393f9cb9f9626f4d1',
    'n5.json': 'f947978fcdb66f20152578fd570c8e6128cd222319b195c5f7ae84d1ecc08779',
    'n6.json': '9f26163ef0a61dfe397d1b71e6e34644341cafd79b36ddf25e244db4a551870d',
    'n7.json': '63423e749952b7d442d9ae5aeb0ecd1d253dc2484a978df1cdf58ce7fa8dc777',
    'n8.json': 'f5869491f67f52396a82f1464295df555db27cc14d8592d48150de032bad899b',
    'n9.json': '7e8e692301343e3442942007b9d41c83956b60cb167322e838b8981d3616f333',
    'n10.json': 'ff5f96bc63da1bd2b1ec25ade86079934e89313faf58a6c7cd01319ebe74dbd9',
    'n11.json': '82cd0367bce19daeed6536147183f8f4e65e4821f9ad0480aab5d4956fa38ad7',
    'n12.json': 'c114c55b8c35f975ebaf60c55dba01bdbfaab45af4f81c9b7c5d54d16580ce35',
    'n13.json': 'b5055d276517f529bd9f3e7d66773e2303b4e4f834e203f5f5c241767ee065ce',
    'n14.json': '0ab78023be9cbdcdc0796134a3f629430e54a47afa26cb7c7eb4035f71be5564',
}
CI_SKILLS = {'ci-architect', 'ci-audit', 'ci-migrate', 'ci-verify'}


class PortableEvidenceTests(unittest.TestCase):
    def test_records_are_unchanged_and_valid_json(self):
        directory = ROOT / 'docs/ci-skills-handoff'
        self.assertEqual({p.name for p in directory.glob('n*.json')}, set(RECORDS))
        for name, expected in RECORDS.items():
            with self.subTest(record=name):
                data = (directory / name).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected)
                self.assertIsInstance(json.loads(data), dict)


class ComposedProductTests(unittest.TestCase):
    def test_composed_skills_and_entry_points(self):
        skills = ROOT / 'plugin/skills'
        pin = json.loads((ROOT / 'scripts/skills-pin.json').read_text())
        names = {p.name for p in skills.iterdir() if p.is_dir()}
        self.assertEqual(names, set(pin['skills']))
        self.assertTrue(CI_SKILLS <= names)
        for name in sorted(names):
            with self.subTest(skill=name):
                text = (skills / name / 'SKILL.md').read_text()
                self.assertTrue(text.startswith('---\n'))
                self.assertIn(f'name: {name}\n', text)
        for script in ('ci-audit/scripts/parity.py', 'ci-migrate/scripts/migration.py',
                       'ci-verify/scripts/verification.py'):
            with self.subTest(script=script):
                result = subprocess.run([sys.executable, str(skills / script), '--help'],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('usage:', result.stdout.lower())
