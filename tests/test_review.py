import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve()
        self.doc = self.root / 'AGENTS.md'
        self.doc.write_text('one\ntwo\nthree\n', encoding='utf8')
        self.jobs = self.inventory()
        self.plan = review.plan(self.jobs)
        self.key = next(iter(self.plan['files']))
        self.proof = dict(first=1, last=3, read='R1', meaning='M1', decision='keep',
                          reason='D1', verification='T1')
        self.ledger = dict(version=1, phase='migration', snapshot=self.plan['snapshot'],
                           checks={k: {'result': 'pass', 'evidence': f'C{i}'}
                                   for i, k in enumerate(self.plan['checks'], 1)},
                           files={self.key: [self.proof]})

    def inventory(self):
        raw = subprocess.check_output([sys.executable, '-B', str(SCRIPTS / 'inventory.py'),
                                       '--root', str(self.root), '--inspect', '--format', 'json'],
                                      timeout=20)
        return json.loads(raw)

    def status(self):
        return review.assess(self.jobs, self.ledger)

    def test_plan_is_not_review(self):
        self.assertEqual(len(self.plan['checks']), 36)
        self.ledger['files'] = {}
        self.assertEqual(self.status()['status'], 'incomplete')
        self.assertEqual(self.status()['pending'][self.key][0]['first'], 1)

    def test_all_phases(self):
        self.assertEqual(self.status()['status'], 'awaiting-report')
        for field, expected in [('verification', 'diagnosed'), ('reason', 'understood'),
                                ('meaning', 'read'), ('read', 'discovered')]:
            self.proof.pop(field)
            if field == 'reason':
                self.proof.pop('decision')
            self.assertEqual(self.status()['pending'][self.key][0]['stage'], expected)

    def test_overlap_and_missing_lines(self):
        self.proof['last'] = 1
        self.ledger['files'][self.key].append(dict(self.proof, first=3, last=3))
        self.assertEqual(self.status()['pending'][self.key][0]['first'], 2)
        self.proof['last'] = 3
        with self.assertRaises(ValueError):
            self.status()

    def test_missing_or_failed_contract(self):
        del self.ledger['checks']['P01']
        self.assertIn('P01', self.status()['missing_checks'])
        self.ledger['checks']['P01'] = {'result': 'fail', 'evidence': 'T1'}
        self.assertEqual(self.status()['status'], 'blocked')

    def test_incomplete_scope_not_complete(self):
        self.jobs[0]['status'] = 'partial'
        self.jobs[0]['gaps'] = [{'path': 'private', 'status': 'inaccessible'}]
        self.ledger['snapshot'] = review.plan(self.jobs)['snapshot']
        self.assertEqual(self.status()['status'], 'incomplete')

    def test_changed_body_invalidates_receipts(self):
        self.doc.write_text('ONE\ntwo\nthree\n', encoding='utf8')
        self.jobs = self.inventory()
        with self.assertRaises(ValueError):
            self.status()

    def test_pending_decision_and_unapproved_exemption(self):
        self.proof['decision'] = 'confirm'
        self.assertNotEqual(self.status()['status'], 'complete')
        self.ledger['checks']['P01'] = {'result': 'na', 'evidence': 'T1'}
        with self.assertRaises(ValueError):
            self.status()

    def test_frozen_source(self):
        prior = SCRIPTS.parent / 'references'
        for name in ('original-prompt.txt', 'acceptance.md'):
            with self.subTest(name=name):
                ref = self.root / 'references'
                ref.mkdir(exist_ok=True)
                for file in ('original-prompt.txt', 'acceptance.md'):
                    (ref / file).write_bytes((prior / file).read_bytes())
                with (ref / name).open('a', encoding='utf8') as stream:
                    stream.write('changed')
                with self.assertRaises(ValueError):
                    review.contract(self.root)

    def test_reject_unexpected_and_duplicate(self):
        self.ledger['extra'] = 'cannot inject text'
        with self.assertRaises(ValueError):
            self.status()
        with self.assertRaises(ValueError):
            review.unique([('a', 1), ('a', 2)])

    def test_evidence_requires_snapshot_and_local_report_entries(self):
        p = self.root / 'evidence.md'
        header = 'snapshot ' + self.plan['snapshot'] + '\n'
        p.write_text(header + '[R1] reviewed lines 1-3\n', encoding='utf8')
        result = review.bind_report(self.status(), self.ledger, p)
        self.assertEqual(result['status'], 'incomplete')
        self.assertIn('D1', result['unlinked_receipts'])
        p.write_text(header + self.entries(), encoding='utf8')
        self.assertEqual(review.bind_report(self.status(), self.ledger, p)['status'], 'structure-complete')
        p.write_text(header.replace('snapshot', 'stale'), encoding='utf8')
        with self.assertRaises(ValueError):
            review.bind_report(self.status(), self.ledger, p)

    def entries(self):
        lines = [f"[{v['evidence']}] {code}/pass | test-suite | observed case {code} passed"
                 for code, v in self.ledger['checks'].items()]
        for field in ('read', 'meaning', 'reason', 'verification'):
            ref = self.proof[field]
            stage = 'reason/keep' if field == 'reason' else field
            lines.append(f"[{ref}] {self.key}/1-3/{stage} | source lines 1-3 | verified {field} against source")
        return '\n'.join(lines) + '\n'

    def bound(self, entries):
        p = self.root / 'proof.md'
        p.write_text('snapshot ' + self.plan['snapshot'] + '\n' + entries, encoding='utf8')
        return review.bind_report(self.status(), self.ledger, p)

    def test_reused_single_receipt_and_empty_body(self):
        for item in self.ledger['checks'].values():
            item['evidence'] = 'A1'
        for field in ('read', 'meaning', 'reason', 'verification'):
            self.proof[field] = 'A1'
        self.assertEqual(self.bound('[A1] x')['status'], 'incomplete')

    def test_swapped_target_or_verdict_or_placeholder(self):
        for old, new in [('A01/pass', 'A02/pass'), ('1-3/read', '1-4/read'),
                         ('reason/keep', 'reason/rewrite'), ('observed case A01 passed', 'x'),
                         ('observed case A01 passed', 'observed case A02 passed')]:
            with self.subTest(change=old):
                self.assertEqual(self.bound(self.entries().replace(old, new))['status'], 'incomplete')

    def test_owner_body_change_or_headings_only(self):
        from unittest.mock import patch
        orig = review.read_bytes

        def altered(path, *args):
            data = orig(path, *args)
            if path.name != 'SKILL.md':
                return data
            if strip:
                return b'\n'.join(l for l in data.splitlines() if l.startswith(b'#'))
            return data.replace('## Core principles'.encode(), '## Core principles\nChanged rule'.encode())
        with patch.object(review, 'read_bytes', side_effect=altered):
            strip = False
            self.assertNotEqual(self.plan['snapshot'], review.plan(self.jobs)['snapshot'])
            strip = True
            with self.assertRaises(ValueError):
                review.contract()

    def test_metadata_only_requires_manual_receipt(self):
        part = dict(self.proof, last=1)
        with self.assertRaises(ValueError):
            review.coverage(dict(basis='manual', lines=None), [part])
        part['manual_source'] = 'S7'
        self.assertEqual(review.coverage(dict(basis='manual', lines=None), [part])[0], 'verified')

    def test_report_only_waivers_never_apply_to_migration(self):
        self.ledger['checks']['E02'] = {'result': 'na', 'evidence': 'N1'}
        with self.assertRaises(ValueError):
            self.status()
        self.ledger['phase'] = 'report'
        self.assertEqual(self.status()['exempt'], ['E02'])
