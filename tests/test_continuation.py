"""End-to-end inventory continuation and conservative link resolution."""
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import inventory
import doctor_progress as progress
from doctor_scan import doc_refs, fresh, scan
import review


class Continuation(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.root = self.base / 'project'
        self.root.mkdir()
        (self.root / 'SKILL.md').write_text('[guide](guide.md)')
        (self.root / 'guide.md').write_text('body')
        for i in range(8):
            (self.root / str(i)).mkdir()
        self.args = SimpleNamespace(seconds=10, total_seconds=30,
                                    max_entries=1, inspect=True, drain=True)

    def cli(self, *more, code=0):
        args = ['inventory', '--root', str(self.root), '--format', 'json',
                '--inspect', '--max-entries', '1', *map(str, more)]
        with patch.object(sys, 'argv', args), redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(inventory.main(), code)
        return json.loads(buf.getvalue())

    def test_no_new_files_is_progress(self):
        before = list(self.base.rglob('*'))
        job = self.cli('--drain')[0]
        self.assertGreater(job['rounds'], 10)
        self.assertEqual(job['pending_count'], 0)
        self.assertEqual(job['summary']['files'], 2)
        self.assertEqual(job['next_action'], 'review-content')
        self.assertEqual(job['semantic_review'], 'unverified')
        self.assertFalse(job['write_authorized'])
        self.assertEqual(before, list(self.base.rglob('*')))

    def test_one_timeout_retries(self):
        calls = []
        def first_timeout(*args, **kwargs):
            calls.append(1)
            if len(calls) > 1:
                return scan(*args, **kwargs)
        with patch.object(progress, 'scan', first_timeout):
            self.assertEqual(self.cli('--drain')[0]['status'], 'complete')

    def test_stall_does_not_block_other_root(self):
        other = self.base / 'other'
        other.mkdir()
        def stuck(job, *args, **kwargs):
            if job['root'] != str(self.root):
                return scan(job, *args, **kwargs)
        with patch.object(progress, 'scan', stuck):
            a, b = self.cli('--root', other, '--drain', code=2)
        self.assertEqual((a['rounds'], a['next_action']), (2, 'split-root'))
        self.assertEqual(b['status'], 'complete')

    def test_explicit_resume(self):
        state = self.base / 'state.json'
        first = self.cli('--state', state, code=2)[0]
        self.assertEqual(first['stop_reason'], 'single-slice')
        resumed = self.cli('--resume', state, '--drain')[0]
        self.assertEqual(resumed['files'], self.cli('--drain')[0]['files'])

    def test_call_budget(self):
        with patch.object(progress, 'monotonic', side_effect=[0, 1, 3]):
            job = self.cli('--drain', '--total-seconds', 2, code=2)[0]
        self.assertEqual(job['stop_reason'], 'call-budget')
        self.assertEqual(job['rounds'], 1)
        self.assertGreater(job['pending_count'], 0)

    def test_revocation(self):
        jobs = [fresh(self.root), fresh(self.root)]
        revoked = iter([False, True])
        result = progress.advance(jobs, self.args, None, self.fail, lambda: next(revoked))
        self.assertEqual([row['next_action'] for row in result], ['stop', 'stop'])
        self.assertEqual(jobs[1]['visited'], 0)

    def test_partial_does_not_stop_other_root(self):
        a, b = self.cli('--drain', '--root', self.base / 'absent', code=2)
        self.assertEqual(a['status'], 'complete')
        self.assertEqual(b['next_action'], 'resolve-gaps')

    def test_link_precedence_and_cache(self):
        folder = self.root / 'references'
        folder.mkdir()
        page = folder / 'source.md'
        raw = 'references/a.md'
        literal = chr(96) + raw + chr(96)
        page.write_text(literal)
        target = self.root / raw
        target.write_text('target')
        old = self.cli('--drain')[0]
        self.assertEqual(doc_refs(self.root, page, literal), ([raw], 0))
        nested = 'references/' + raw
        for syntax in ('[a](' + raw + ')', literal + ' [a](' + raw + ')',
                       chr(96) + './' + raw + chr(96)):
            self.assertEqual(doc_refs(self.root, page, syntax), ([nested], 0))
        (folder / 'references').mkdir()
        (self.root / nested).write_text('near')
        job = scan(fresh(self.root), True, 200, 20, old['files'])
        row = next(i for i in job['files'] if i['path']=='references/source.md')
        self.assertEqual(row['refs'], [nested])

    def test_missing_fallback_is_gap(self):
        folder = self.root / 'references'
        folder.mkdir()
        (folder / 'source.md').write_text(chr(96) + 'references/missing.md' + chr(96))
        self.assertEqual(self.cli('--drain', code=2)[0]['status'], 'partial')

    def test_success_exit_is_not_acceptance(self):
        with patch.object(sys, 'argv', ['review']), redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(review.main(), 0)
        result = json.loads(buf.getvalue())
        self.assertEqual(len(result['checks']), 36)
        self.assertEqual(result['next_action'], 'inventory')
        self.assertFalse(result['write_authorized'])
        self.assertEqual(review.next_action(dict(status='plan')), 'review-content')
        self.assertEqual(review.next_action(dict(status='plan', incomplete_roots=[1])), 'resolve-roots')
        self.assertEqual(review.next_action(dict(status='structure-complete')), 'verify-independently')

    def test_transient_io_timeout(self):
        import doctor_scan
        original = doctor_scan.listing
        seen = []
        def slow(path):
            seen.append(path)
            if len(seen) == 1:
                raise TimeoutError
            return original(path)
        with patch.object(doctor_scan, 'listing', slow):
            self.assertEqual(self.cli('--drain')[0]['status'], 'complete')
        self.assertEqual(seen[:2], [self.root, self.root])

    def test_permanent_timeout_and_denial(self):
        for error, count, reason in [(TimeoutError, 2, 'read-timeout'),
                                     (PermissionError, 1, 'inaccessible')]:
            with patch('doctor_scan.listing', side_effect=error) as call:
                job = self.cli('--drain', code=2)[0]
            self.assertEqual(call.call_count, count)
            self.assertEqual(job['gaps'][0]['status'], reason)
            self.assertEqual(job['status'], 'partial')
