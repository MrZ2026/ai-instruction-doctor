"""Synthetic fixtures only. No model requests and no session logs."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import compare


def row(arm, **kwargs):
    record = dict(task='sample', trial=1, arm=arm, model='none', rules='v1' if arm == 'A' else 'v2',
                  effort='none', environment='win', tools='py311', input_sha256='0' * 64,
                  quality=3, adherence=4, completion=4, safe=True, drift=False, tests_passed=True,
                  tokens=None, seconds=1.2, interventions=0)
    record.update(kwargs)
    return record


def pair(**kwargs):
    return dict(kind='offline', design='rules', records=[row('A'), row('B', **kwargs)])


def plan(*trials):
    entry = dict(task='sample', trials=list(trials or (1,)), input_sha256='0' * 64)
    return dict(kind='offline', design='rules', tasks=[entry])


def four():
    rows = []
    for arm, score in zip('ABCD', [1, 2, 4, 2]):
        rows.append(row(arm, quality=score, model='m1' if arm in 'AD' else 'm2',
                        rules='r1' if arm in 'AB' else 'r2', effort='medium'))
    return dict(kind='synthetic', design='factorial', records=rows)


class CompareTests(unittest.TestCase):
    def test_missing_score_preserves_independent_decline(self):
        for side in (0, 1):
            for field in ('safe', 'tests_passed', 'drift', 'completion', 'adherence'):
                with self.subTest(side=side, field=field):
                    data = pair(quality=2)
                    data['records'][side][field] = None
                    report = compare.compare(data, plan())
                    self.assertEqual(report['status'], 'blocked')
                    self.assertIn('sample/1/B-A:quality-decline', report['blockers'])
                    self.assertIn(f"sample/1/{'AB'[side]}:incomplete-scorecard", report['issues'])
                    self.assertFalse(report['aggregate'])
                    data['records'][1]['tools'] = 'other'
                    self.assertEqual(compare.compare(data, plan())['status'], 'incomparable')
        data = four()
        data['records'][2].update(quality=1, completion=None)
        result = compare.compare(data)
        self.assertIn('sample/1/C-B:quality-decline', result['blockers'])
        self.assertIn('sample/1/C-D:quality-decline', result['blockers'])

    def test_plan_requires_exact_matrix(self):
        frozen = plan(1, 3)
        frozen['tasks'].append(dict(task='second', trials=[1], input_sha256='1' * 64))
        data = pair()
        result = compare.compare(data, frozen)
        self.assertEqual(result['issues'], ['sample/3:missing-trial', 'second:missing-task'])
        data['records'].extend(row(a, trial=3) for a in 'AB')
        data['records'].extend(row(a, task='second', input_sha256='1' * 64) for a in 'AB')
        self.assertEqual(compare.compare(data, frozen)['status'], 'passed')
        report = compare.compare(data, plan())
        self.assertIn('sample/3:unexpected-trial', report['issues'])
        self.assertIn('second:unexpected-task', report['issues'])
        frozen['tasks'][0]['input_sha256'] = 'f' * 64
        data['records'][1]['quality'] = 2
        report = compare.compare(data, frozen)
        self.assertEqual(report['status'], 'incomparable')
        self.assertIn('sample/1/A:input-changed', report['issues'])
        self.assertFalse(report['aggregate'])

    def test_invalid_plan(self):
        for frozen in (plan(1, 1), plan(True), plan(0), plan(*range(1, 4098)),
                       dict(plan(), tasks=[]), dict(plan(), tasks=plan()['tasks'] * 2),
                       dict(plan(), design='factorial'), dict(plan(), kind='model')):
            with self.assertRaises(ValueError):
                compare.compare(pair(), frozen)

    def test_missing_trial_does_not_hide_known_decline(self):
        data = pair(quality=2)
        data['records'].append(row('A', trial=2))
        report = compare.compare(data)
        self.assertEqual(report['status'], 'blocked')
        self.assertIn('sample/1/B-A:quality-decline', report['blockers'])
        self.assertTrue(report['issues'])
        self.assertFalse(report['aggregate'])
        data['records'][1]['environment'] = 'other'
        self.assertEqual(compare.compare(data)['status'], 'incomparable')

    def test_pair_and_null(self):
        result = compare.compare(pair(quality=4, seconds=0.0, tokens=5))
        self.assertEqual(result['scope'], 'submitted-only')
        self.assertEqual(result['status'], 'passed')
        delta = result['aggregate']['B-A']
        self.assertEqual(delta['quality'], 1)
        self.assertEqual(delta['seconds'], -1.2)
        self.assertIsNone(delta['tokens'])
        self.assertEqual(delta['interventions'], 0)

    def test_factorial_and_interaction(self):
        report = compare.compare(four())
        self.assertEqual(report['status'], 'passed')
        effects = {k: v['quality'] for k, v in report['aggregate'].items()}
        self.assertEqual(effects, {'B-A': 1, 'D-A': 1, 'C-B': 2, 'C-D': 2,
                                   'C-A': 3, 'interaction': 1,
                                   'model_mean': 1.5, 'rules_mean': 1.5})

    def test_model_experiment(self):
        data = four()
        data.update(kind='model', design='model', records=data['records'][:2])
        self.assertEqual(compare.compare(data)['status'], 'passed')
        data['records'][1]['rules'] = 'other'
        self.assertEqual(compare.compare(data)['status'], 'incomparable')

    def test_partial_matrix_and_inconsistent_model(self):
        data = four()
        data['records'].pop()
        self.assertEqual(compare.compare(data)['status'], 'incomparable')
        data = four()
        data['records'][2]['model'] = 'm1'
        self.assertEqual(compare.compare(data)['status'], 'incomparable')
        self.assertEqual(compare.compare(dict(four(), kind='offline'))['status'], 'incomparable')

    def test_matched_task_trials_equal_weight_across_tasks(self):
        data = pair(quality=4)
        data['records'].extend([row('A', trial=2), row('B', trial=2, quality=4),
                                row('A', task='another'), row('B', task='another')])
        result = compare.compare(data)
        self.assertEqual(result['aggregate']['B-A']['quality'], 0.5)
        self.assertEqual(result['tasks']['sample']['trials'], 2)

    def test_fails_closed_when_controls_change(self):
        for change in (dict(task='other'), dict(trial=2), dict(input_sha256='1' * 64),
                       dict(tools='new'), dict(environment='other'), dict(effort='low'),
                       dict(rules='v1'), dict(model='m2'), dict(quality=None),
                       dict(safe=None), dict(tests_passed=None), dict(drift=None)):
            with self.subTest(change=change):
                report = compare.compare(pair(**change))
                self.assertEqual(report['status'], 'incomparable')
                self.assertFalse(report['aggregate'])

    def test_duplicate_rejected(self):
        data = pair()
        data['records'].append(row('A'))
        self.assertEqual(compare.compare(data)['status'], 'incomparable')

    def test_no_averaging_away_regressions(self):
        for change in (dict(quality=2), dict(completion=2), dict(adherence=3), dict(drift=True),
                       dict(tests_passed=False), dict(safe=False)):
            with self.subTest(change=change):
                data = pair(**change)
                data['records'].extend([row('A', trial=2, quality=1),
                                        row('B', trial=2, quality=4)])
                self.assertEqual(compare.compare(data)['status'], 'blocked')
        # Even if key metadata is missing, the safety finding must remain visible.
        data = pair(safe=False, quality=None)
        self.assertTrue(compare.compare(data)['blockers'])

    def test_invalid_fields_or_types(self):
        for change in (dict(quality=5), dict(interventions=True), dict(seconds=-1),
                       dict(seconds=float('nan')), dict(safe='false'), dict(extra='test'),
                       dict(tokens=-5), dict(task='../bad'), dict(input_sha256='z' * 64)):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    compare.compare(pair(**change))

    def test_cli_output_and_bad_input_no_echo(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp).resolve() / 'results.json'
            p = f.with_name('plan.json')
            for text, frozen, code, status in [
                    (json.dumps(pair()), plan(), 0, 'passed'),
                    (json.dumps(pair()), plan(1, 2), 2, 'incomparable'),
                    (json.dumps(pair()), None, 2, 'incomparable'),
                    (json.dumps(pair(quality=2, safe=None)), None, 2, 'blocked'),
                    (json.dumps(pair(drift=True)), plan(), 2, 'blocked'),
                    (json.dumps(pair()), dict(plan(), extra='private-marker'), 2, 'invalid'),
                    ('{"kind":"private-marker","kind":"other"}', plan(), 2, 'invalid'),
                    (json.dumps(pair(extra='private-marker')), plan(), 2, 'invalid')]:
                f.write_text(text, encoding='utf8')
                argv = ['compare.py', '--input', str(f)]
                if frozen is not None:
                    p.write_text(json.dumps(frozen), encoding='utf8')
                    argv.extend(['--plan', str(p)])
                out = io.StringIO()
                with patch.object(sys, 'argv', argv), \
                     contextlib.redirect_stdout(out):
                    self.assertEqual(compare.main(), code)
                report = json.loads(out.getvalue())
                self.assertEqual(report['status'], status)
                if frozen is None:
                    self.assertIn('missing-plan', report['issues'])
                    self.assertFalse(report['aggregate'])
                if code == 0:
                    self.assertEqual(report['scope'], 'planned')
                self.assertNotIn('private-marker', out.getvalue())
