"""Bounded in-memory scheduling and anonymous progress."""
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout, redirect_stderr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import inventory
import doctor_progress as progress


class Windows(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.root = self.base / 'private-root'
        self.root.mkdir()
        for name in ('AGENTS.md', 'SKILL.md'):
            (self.root / name).write_text('private-text')

    def run_cli(self, *options, code=0):
        args = ['inventory', '--format', 'json', '--root', str(self.root),
                '--max-entries', '1', '--inspect', *map(str, options)]
        with patch.object(sys, 'argv', args), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(inventory.main(), code)
        return json.loads(out.getvalue())

    def test_two_windows_same_cursor(self):
        before = list(self.base.rglob('*'))
        with patch.object(progress, 'monotonic', side_effect=[0, 1, 3, 4, 5]):
            job, = self.run_cli('--drain', '--total-seconds', 2, '--max-calls', 2)
        self.assertEqual((job['last_call'], job['rounds'], job['visited']), (2, 2, 2))
        self.assertEqual(job['status'], 'complete')
        self.assertEqual(list(self.base.rglob('*')), before)

    def test_next_root_goes_first_after_timeout(self):
        extra = self.base / 'extra'
        extra.mkdir()
        with patch.object(progress, 'monotonic', side_effect=[0, 1, 3, 4, 5, 7]):
            a, b = self.run_cli('--drain', '--total-seconds', 2, '--max-calls', 2,
                                '--root', extra, code=2)
        self.assertEqual((a['stop_reason'], b['status']), ('call-budget', 'complete'))
        self.assertEqual((a['rounds'], b['rounds']), (1, 1))

    def test_repeated_stalls_survive_windows(self):
        with patch.object(progress, 'monotonic', side_effect=[0, 1, 3, 4, 5]), patch.object(progress, 'scan'):
            job, = self.run_cli('--drain', '--total-seconds', 2, '--max-calls', 64, code=2)
        self.assertEqual(job['stop_reason'], 'stalled')
        self.assertEqual(job['rounds'], 2)

    def test_progress_no_paths(self):
        with redirect_stderr(io.StringIO()) as log:
            self.run_cli('--drain')
            self.assertEqual(log.getvalue(), '')
            with patch.object(progress, 'Timer') as timer:
                def fire(delay, fn, args):
                    fn(*args)
                    return timer.return_value
                timer.side_effect = fire
                self.run_cli('--drain', '--progress')
        events = [json.loads(line) for line in log.getvalue().splitlines()]
        self.assertNotIn('private', log.getvalue())
        self.assertNotIn('AGENTS.md', log.getvalue())
        self.assertEqual(events[1]['event'], 'slow-slice')
        self.assertEqual(events[-1]['pending'], 0)

    def test_bad_limits(self):
        for flags in [('--max-calls', 1), ('--drain', '--max-calls', 0),
                      ('--drain', '--max-calls', 65)]:
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.run_cli(*flags)
