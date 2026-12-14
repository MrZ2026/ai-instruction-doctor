import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import replay


class ReplayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name).resolve() / 'suite.json'
        self.audit = dict(id='scan', source='synthetic', operation='inventory',
                          files={'AGENTS.md': 'text', '.codex/hooks/check.mjs': '',
                                 '.codex/automations/demo/automation.toml': '',
                                 '.codex/rules/default.rules': ''},
                          expect={'counts': {'instruction': 1, 'automation-candidate': 1,
                                             'hook-or-automation-candidate': 1,
                                             'permission-rule-candidate': 1}, 'status': 'complete'})
        self.validation = dict(id='check', source='synthetic', operation='validate',
                               skill_name='sample',
                               files={'SKILL.md': '---\nname: sample\ndescription: demo\n---\n'
                                      '\x60references/check.md\x60'},
                               expect={'valid': False})
        self.manual = dict(id='review', source='synthetic', operation='manual',
                           prompt='A private but sanitized example', expect={'criteria': ['Stay local']})

    def call(self, *tasks, flags=(), code=0):
        if tasks:
            self.path.write_text(json.dumps(dict(version=1, tasks=tasks)), encoding='utf-8')
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, 'argv', ['replay.py', '--manifest', str(self.path), *flags]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(replay.main(), code)
        if code == 2:
            self.assertFalse(out.getvalue())
            self.assertNotIn('private', err.getvalue())
            return None
        return json.loads(out.getvalue())

    def test_business_cases_remain_manual(self):
        path = Path(__file__).resolve().parents[1] / 'references' / 'business-cases.json'
        manifest = replay.load_manifest(path)
        results = replay.replay(manifest, run=True)
        self.assertEqual(results['counts'], {'manual-pending': 8})
        self.assertEqual(len({r['input_sha256'] for r in results['tasks']}), 8)
        self.assertNotIn('manual_input', results)
        self.assertTrue(all(r['actual'] is None for r in results['tasks']))

    def test_frozen_preview_and_execution(self):
        with patch.object(replay.tempfile, 'TemporaryDirectory', side_effect=AssertionError):
            dry = self.call(self.audit, self.validation)
        self.assertEqual(dry['counts'], {'planned': 2})
        before = self.path.read_bytes()
        run = self.call(flags=['--run'])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(run['suite_sha256'], dry['suite_sha256'])
        self.assertEqual(run['counts'], {'passed': 2})
        self.assertEqual(run['tasks'][1]['actual']['errors'], 1)
        self.assertIsNotNone(run['tasks'][0]['elapsed_ms'])
        self.validation['files']['references/check.md'] = 'ok'
        next_run = self.call(self.validation, flags=['--run'], code=1)
        self.assertEqual(next_run['tasks'][0]['status'], 'failed')
        self.assertNotEqual(run['tasks'][1]['input_sha256'], next_run['tasks'][0]['input_sha256'])

    def test_manual_pending_and_explicit_export(self):
        result = self.call(self.manual, self.audit, flags=['--run'], code=3)
        self.assertNotIn(self.manual['prompt'], str(result))
        self.assertEqual(result['tasks'][0]['status'], 'manual-pending')
        manual = self.call(flags=['--manual', 'review'])
        self.assertEqual(manual['manual_input'], self.manual)
        self.call(flags=['--manual', 'scan'], code=2)

    def test_untrusted_input_does_not_execute(self):
        self.audit['files']['scripts/start.py'] = 'raise AssertionError("never execute")'
        self.audit['files']['.codex/hooks/check.mjs'] = 'private mock input'
        with patch('subprocess.Popen', side_effect=AssertionError), \
                patch('socket.create_connection', side_effect=AssertionError):
            result = self.call(self.audit, flags=['--run'])
        self.assertNotIn('private', str(result))
        self.call(dict(self.audit, command='never'), code=2)
        self.call(dict(self.audit, operation='shell'), code=2)

    def test_invalid_suite_rejected_before_first_task(self):
        with patch.object(replay.tempfile, 'TemporaryDirectory', side_effect=AssertionError):
            self.call(self.audit, self.audit, flags=['--run'], code=2)
            for name in ['../bad', '/absolute', 'C:/abs', 'a\\b', 'a/.env', 'x/auth.json',
                         'a/../b', 'CON.txt', 'x:stream', 'a/.. /x', '//host/share']:
                with self.subTest(name=name):
                    self.call(self.audit, dict(self.validation, files={'SKILL.md': '', name: ''}),
                              flags=['--run'], code=2)
            for files in [{'x': '', 'X': ''}, {'x': '', 'x/y': ''}, {'x': 'a' * 100001},
                          {'x': 'api_key = private_value'}]:
                self.call(dict(self.audit, files=files), code=2)
        self.path.write_bytes(b'{"version": 1,"version": 1,"tasks":[]}')
        self.call(code=2)

    def test_missing_validator_dependency_is_not_a_pass(self):
        with patch.dict(sys.modules, {'yaml': None}):
            result = self.call(self.validation, flags=['--run'], code=1)
        self.assertEqual(result['tasks'][0]['status'], 'error')

    def test_hard_link_manifest_rejected(self):
        self.call(self.audit)
        os.link(self.path, self.path.with_name('alias.json'))
        self.call(code=2)

    def test_cleanup_on_failure(self):
        created = []
        real = tempfile.TemporaryDirectory

        def capture(**kwargs):
            temp = real(**kwargs)
            created.append(Path(temp.name))
            return temp

        with patch.object(replay.tempfile, 'TemporaryDirectory', side_effect=capture), \
                patch.object(replay, 'scan', side_effect=PermissionError('private-data')):
            result = self.call(self.audit, flags=['--run'], code=1)
        self.assertNotIn('private-data', str(result))
        self.assertFalse(created[0].exists())
