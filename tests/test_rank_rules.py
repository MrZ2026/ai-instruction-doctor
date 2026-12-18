import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from rank_rules import assess


def rule(n, impact='high', value='low', disputed=False):
    return dict(id=f'R{n}', impact=impact, value=value, disputed=disputed)


class RankingTests(unittest.TestCase):
    def setUp(self):
        self.sample = dict(rules=[rule(1), rule(2, value='protected')],
                           target='R1', before={'R1': 'a'*64, 'R2': 'b'*64},
                           after={'R2': 'b'*64})

    def test_protected_and_unknown(self):
        report = assess(dict(rules=[rule(1, value='protected', disputed=True),
                                    rule(2, value='unknown'), rule(3, 'unknown')]))
        self.assertEqual(report['protected'], ['R1'])
        self.assertEqual(report['pending'], ['R2', 'R3'])
        self.assertFalse(report['candidates'])

    def test_priority_and_dispute(self):
        items = assess(dict(rules=[rule(1, 'low', disputed=True), rule(2),
                                   rule(3, 'medium', 'contextual')]))['candidates']
        self.assertEqual([(i['id'], i['experiment']) for i in items],
                         [('R2', 'single'), ('R3', 'same-class'), ('R1', 'single')])

    def test_single(self):
        self.assertEqual(assess(self.sample)['single_removal_only'], 'R1')

    def test_protection_cannot_be_ablated(self):
        for value in ('protected', 'unknown'):
            with self.assertRaises(ValueError):
                assess(dict(self.sample, rules=[rule(1, value=value), rule(2)]))

    def test_mixed_deltas(self):
        for after in ({}, self.sample['before'], {'R2': 'c'*64},
                      {'R2': 'b'*64, 'R3': 'a'*64}):
            with self.assertRaises(ValueError):
                assess(dict(self.sample, after=after))

    def test_invalid_scope(self):
        for change in (dict(before={'R1': 'a'*64}), dict(target='R3'),
                       dict(before={'R1': 'bad', 'R2': 'b'*64}),
                       dict(rules=[rule(1), rule(1)]), dict(extra=True)):
            with self.assertRaises(ValueError):
                assess({**self.sample, **change})

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'plan.json'
            for data, code in ((self.sample, 0), (dict(rules=[rule('private')]), 2)):
                content = json.dumps(data)
                path.write_text(content, encoding='utf8')
                run = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/rank_rules.py'),
                                      '--input', str(path)], capture_output=True, timeout=30)
                self.assertEqual(run.returncode, code)
                self.assertNotIn(b'private', run.stdout + run.stderr)
                self.assertEqual(path.read_text(encoding='utf8'), content)

    def test_upgrade_replay(self):
        import replay
        path = ROOT / 'references/upgrade-cases.json'
        manifest = replay.load_manifest(path)
        self.assertEqual({t['id'] for t in manifest['tasks']},
                         {'ablation', 'intent', 'partial', 'steer', 'proof', 'tool', 'behavior'})
        self.assertEqual(replay.replay(manifest)['counts'], {'manual-pending': 7})
