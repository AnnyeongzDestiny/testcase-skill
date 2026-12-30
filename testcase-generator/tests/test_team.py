import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class TeamChecks(unittest.TestCase):
    def test_examples(self):
        for folder, expected in [('good', 0), ('bad', 1)]:
            check = subprocess.run([sys.executable, '-B', 'testcase-generator/scripts/validate.py',
                                    f'examples/game/{folder}', '--schema', 'light', '--fresh'],
                                   cwd=ROOT, capture_output=True)
            self.assertEqual(check.returncode, expected, check.stderr)
            if expected:
                self.assertIn('编号不连续', check.stdout.decode())

    def test_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            skill = root/'prd-analysis'
            skill.mkdir()
            (skill/'SKILL.md').write_text('old', encoding='utf-8')
            result = subprocess.run([sys.executable, '-B', 'preflight.py', '--skills-root', temp],
                                    cwd=ROOT, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('同名副本', result.stdout.decode())
