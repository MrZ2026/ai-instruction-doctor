import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import review


def fixture(n):
    rows = [dict(path=f'private/{i}/SKILL.md', kind='skill', sha256='a' * 64,
                 lines=12, loading='found-candidate') for i in range(n)]
    return [dict(root='/private/root', files=rows, status='complete', inspect=True,
                 inventory_version='0.4.0', pending_count=0, gaps=[], excluded=0,
                 summary={'files': n})]


class QueueTests(unittest.TestCase):
    def test_bulk_exact_pagination(self):
        jobs = fixture(2763)
        plan = review.plan(jobs)
        offset, stamp, seen = 0, None, []
        while offset is not None:
            page = review.worklist(jobs, plan, {}, None, 499, offset, stamp)
            self.assertEqual(page['reading_groups'], 1)
            self.assertEqual(page['pending_ranges'], 2763)
            self.assertLessEqual(len(page['items'][0]['members']), 499)
            seen.extend(m['file'] for i in page['items'] for m in i['members'])
            offset, stamp = page['next_offset'], page['revision']
        self.assertEqual(seen, list(plan['files']))
        self.assertNotIn('private/', json.dumps(page))

    def test_context_and_manual(self):
        jobs = fixture(6)
        rows = jobs[0]['files']
        rows[1]['kind'] = 'instruction'
        rows[2]['issue'] = 'read-error'
        rows[3].pop('sha256')
        rows[4]['lines'] = 0
        rows[5]['loading'] = 'loaded-confirmed'
        page = review.worklist(jobs, review.plan(jobs), {}, None, 10)
        self.assertEqual(page['reading_groups'], 5)
        self.assertEqual(page['items'][0]['copies'], 2)
        self.assertEqual(page['items'][0]['members'][0]['row'], 6)
        self.assertEqual(page['roots'][1]['manual_items'], 1)
        self.assertEqual(page['roots'][1]['empty_items'], 1)
        self.assertEqual(page['roots'][1]['document_lines'], 48)

    def test_interval_proofs(self):
        jobs = fixture(2)
        plan = review.plan(jobs)
        key = next(iter(plan['files']))
        part = dict(first=2, last=7, read='R1', meaning='M1', decision='keep',
                    reason='D1', verification='V1')
        ledger = dict(version=1, phase='report', snapshot=plan['snapshot'],
                      checks={}, files={key: [part]})
        result = review.assess(jobs, ledger)
        page = review.worklist(jobs, plan, result, ledger, 10)
        self.assertEqual(page['roots'][1]['lines'], {'verified': 6, 'discovered': 18})
        self.assertEqual(page['pending_ranges'], 3)
        self.assertEqual(page['roots'][1]['file_stages'], {'discovered': 2})
        with self.assertRaises(ValueError):
            review.worklist(jobs, plan, result, ledger, 10, 1, 'wrong')
        result = review.bind_report(result, ledger, None)
        page2 = review.worklist(jobs, plan, result, ledger, 10)
        self.assertEqual(page2['actions']['repair-read'], 1)
        self.assertEqual(page2['roots'][1]['lines']['discovered'], 24)
        with self.assertRaises(ValueError):
            review.worklist(jobs, plan, result, ledger, 10, 1, page['revision'])
        for decision in ('confirm', 'unavailable'):
            part['decision'] = decision
            status = review.assess(jobs, ledger)
            q = review.worklist(jobs, plan, status, ledger, 10)
            self.assertEqual(q['actions'][decision], 1)

    def test_duplicate_downgrade(self):
        jobs = fixture(1)
        plan = review.plan(jobs)
        key = next(iter(plan['files']))
        parts = [dict(first=1, last=12, read='R1', meaning='M1')]
        page = review.worklist(jobs, plan, {'duplicate_receipts': ['M1']},
                               {'files': {key: parts}}, 1)
        self.assertEqual(page['actions'], {'supply-meaning': 1})

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'inv.json'
            path.write_text(json.dumps(fixture(3)), encoding='utf8')
            def cli(*flags):
                argv = ['review', '--inventory', str(path), *flags]
                with patch.object(sys, 'argv', argv), redirect_stdout(io.StringIO()) as buf:
                    rc = review.main()
                return rc, json.loads(buf.getvalue())
            default = cli()[1]
            self.assertIn('files', default)
            rc, data = cli('--batch-size', '1')
            self.assertEqual(rc, 0)
            self.assertNotIn('files', data)
            self.assertEqual(data['snapshot'], default['snapshot'])
            self.assertFalse(data['write_authorized'])
            self.assertEqual(data['queue']['next_offset'], 1)
            self.assertEqual(cli('--batch-size', '1', '--offset', '1')[0], 2)
            self.assertEqual(cli('--batch-size', '501')[0], 2)
            self.assertEqual(cli('--batch-size', '0')[0], 2)
            self.assertEqual(cli('--batch-size', '1', '--offset', '1',
                                 '--revision', data['queue']['revision'])[0], 0)

    def test_all_inventory_examples_drain(self):
        root = Path(__file__).resolve().parents[1]
        examples = [line for file in [*root.glob('*.md'), *(root/'references').glob('*.md')]
                    for line in file.read_text(encoding='utf8').splitlines()
                    if line.startswith('python -B scripts/inventory.py ')]
        self.assertGreaterEqual(len(examples), 4)
        self.assertTrue(all('--drain' in cmd.split() for cmd in examples))

    def test_multi_root_different_context(self):
        jobs = fixture(1) + fixture(1)
        jobs[1]['root'] = '/private/second'
        plan = review.plan(jobs)
        key = next(iter(plan['files']))
        part = dict(first=1, last=12, read='R1', meaning='M1', decision='keep',
                    reason='D1', verification='V1')
        ledger = dict(version=1, phase='report', snapshot=plan['snapshot'],
                      checks={}, files={key: [part]})
        q = review.worklist(jobs, plan, review.assess(jobs, ledger), ledger, 50)
        self.assertEqual(q['roots'][1]['pending_ranges'], 0)
        self.assertEqual(q['roots'][2]['pending_ranges'], 1)
        self.assertEqual(q['items'][0]['members'][0]['root'], 2)
