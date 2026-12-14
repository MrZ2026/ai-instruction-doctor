import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import inventory
import doctor_scan


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / "project"
        self.root.mkdir()
        self.state = self.home / 'scan.json'

    def put(self, name, text="demo"):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def cli(self, *args, code=0):
        argv = ['inventory.py', '--root', str(self.root), '--format', 'json', *map(str, args)]
        output = io.StringIO()
        with patch.object(sys, 'argv', argv), contextlib.redirect_stdout(output):
            result = inventory.main()
        if code is not None:
            self.assertEqual(result, code)
        return json.loads(output.getvalue())[0]

    def test_categories(self):
        files = ['.codex/hooks/a.mjs', '.codex/hooks/b.cjs', '.codex/rules/default.rules',
                 '.codex/prompts/brief.md', '.codex/automations/demo/automation.toml',
                 '.agents/skills/tool/agents/openai.yaml', 'SKILL.md',
                 'references/more.md', 'CLAUDE.local.md', '.cursor/rules/project.mdc']
        for name in files:
            self.put(name)
        self.assertEqual(set(files), {r['path'] for r in inventory.scan_root(self.root)})

    def test_unavailable_distinct_from_empty(self):
        self.assertEqual(self.cli()['status'], 'complete')
        self.root.rmdir()
        self.assertEqual(self.cli(code=2)['status'], 'partial')

    def test_access_denied(self):
        with patch('os.scandir', side_effect=PermissionError("private detail")):
            data = self.cli(code=2)
        self.assertNotIn('private detail', str(data))
        self.assertEqual(data['gaps'][0]['status'], 'inaccessible')

    def test_private_content_never_stored(self):
        self.put('.codex/config.toml', 'model = "SENSITIVE_MARKER"')
        self.put('.env', 'SENSITIVE_MARKER')
        self.put('.codex/auth.json', 'SENSITIVE_MARKER')
        self.put('AGENTS.md', 'SENSITIVE_MARKER')
        data = self.cli('--inspect', '--state', self.state)
        self.assertEqual(len(data['files']), 2)
        self.assertNotIn('SENSITIVE_MARKER', str(data) + self.state.read_text(encoding='utf-8'))
        config = next(r for r in data['files'] if r['path'].endswith('config.toml'))
        self.assertNotIn('sha256', config)

    def test_metadata_only_by_default(self):
        self.put('AGENTS.md')
        data = self.cli()
        self.assertNotIn('sha256', data['files'][0])
        self.assertEqual(list(self.home.iterdir()), [self.root])

    def test_resume_converges_and_keeps_roots_isolated(self):
        for name in ['AGENTS.md', 'a/CLAUDE.md', 'b/SKILL.md', 'b/references/test.md']:
            self.put(name)
        data = self.cli('--state', self.state, '--max-entries', 2, code=2)
        self.assertEqual(data['status'], 'paused')
        for _ in range(10):
            data = self.cli('--resume', self.state, '--max-entries', 2, code=None)
            if data['status'] == 'complete':
                break
        self.assertEqual(data['status'], 'complete')
        self.assertEqual(data['files'], self.cli()['files'])

    def test_incremental_dependency_same_size(self):
        self.put('SKILL.md', 'See [start](references/start.md)')
        self.put('references/start.md', '[more](more.md)')
        target = self.put('references/more.md', 'abc')
        self.cli('--inspect', '--state', self.state)
        before = target.stat()
        target.write_text('def', encoding='utf-8')
        os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
        data = self.cli('--inspect', '--compare', self.state)
        self.assertEqual(data['changes']['modified'], ['references/more.md'])
        self.assertEqual(set(data['changes']['affected']), {'SKILL.md', 'references/start.md'})

    def test_untrusted_state(self):
        self.put('AGENTS.md')
        self.put('SKILL.md')
        self.cli('--state', self.state, '--max-entries', 1, code=2)
        prior = self.state.read_text(encoding='utf-8')
        self.state.write_text(prior.replace(str(self.root.name), 'outside'), encoding='utf-8')
        self.assertRejected('--resume', self.state)

    def assertRejected(self, *args):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.cli(*args)

    def test_no_overwrite(self):
        self.state.write_text('existing', encoding='utf-8')
        self.assertRejected('--state', self.state)
        self.assertEqual(self.state.read_text(encoding='utf-8'), 'existing')
        self.assertRejected('--state', self.root / 'out.json')

    def test_partial_no_false_removed(self):
        self.put('AGENTS.md')
        self.cli('--state', self.state)
        self.put('a/CLAUDE.md')
        data = self.cli('--compare', self.state, '--max-entries', 1, code=2)
        self.assertIsNone(data['changes']['removed'])

    def test_windows_junction_or_posix_link(self):
        target = self.home / 'external'
        target.mkdir()
        (target / 'AGENTS.md').touch()
        link = self.root / 'external'
        if os.name == 'nt':
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
        else:
            link.symlink_to(target, target_is_directory=True)
        data = self.cli(code=2)
        self.assertEqual(data['files'], [])
        self.assertEqual(data['gaps'][0]['status'], 'link-skipped')
        self.root = link
        self.assertEqual(self.cli(code=2)['files'], [])

    def test_session_bound_evidence(self):
        self.put('AGENTS.md')
        rec = self.cli('--inspect')['files'][0]
        event = dict(root=str(self.root), path='AGENTS.md', session='this-run',
                     sha256=rec['sha256'], utc='2025-01-01T00:00:00Z', id='15')
        path = self.home / 'events.jsonl'
        flags = ('--inspect', '--evidence', path, '--session', 'this-run')
        for events, expected in [
            (['menu'], 'found-candidate'), (['injected'], 'loaded-confirmed'),
            (['disabled'], 'not-loaded-confirmed'), (['manual-read', 'disabled'], 'unknown')
        ]:
            path.write_text('\n'.join(json.dumps(dict(event, event=v)) for v in events),
                            encoding='utf8')
            self.assertEqual(self.cli(*flags)['summary']['loading'], {expected: 1})
        self.assertRejected(*flags, '--session', 'other')
        self.put('AGENTS.md', 'new')
        self.assertRejected(*flags)

    def test_compare_added_removed_and_cache(self):
        self.put('SKILL.md', '[start](guide.md)')
        self.put('guide.md', '[back](SKILL.md)')
        old = self.put('CLAUDE.md')
        self.cli('--inspect', '--state', self.state)
        old.unlink()
        self.put('GEMINI.md')
        with patch('doctor_scan.targets', wraps=doctor_scan.targets) as parse:
            data = self.cli('--inspect', '--compare', self.state)
        self.assertEqual(parse.call_count, 1)
        self.assertEqual(data['changes']['added'], ['GEMINI.md'])
        self.assertEqual(data['changes']['removed'], ['CLAUDE.md'])

    def test_missing_reference_is_gap_and_resume_finishes(self):
        self.put('SKILL.md', '[guide](guide.md)')
        data = self.cli('--inspect', '--state', self.state, '--max-entries', 1, code=2)
        self.assertEqual(data['status'], 'paused')
        data = self.cli('--inspect', '--resume', self.state, '--max-entries', 1, code=2)
        self.assertEqual(data['status'], 'partial')
        self.assertEqual(data['gaps'][0]['path'], 'guide.md')

    def test_different_scope_rejected(self):
        self.put('AGENTS.md')
        self.cli('--state', self.state)
        self.assertRejected('--inspect', '--compare', self.state)
        self.assertRejected('--root', self.home / 'other', '--compare', self.state)

    def test_links_blocked(self):
        self.put('SKILL.md', '[outside](../other.md)')
        data = self.cli('--inspect', code=2)
        self.assertEqual(data['gaps'][0]['status'], 'references-blocked-or-limited')
        self.assertEqual(data['summary']['files'], 1)

    def test_references_respect_exclusions(self):
        self.put('SKILL.md', '[one](.codex/sessions/private.md) [two](node_modules/secret.md)')
        self.put('.codex/sessions/private.md', 'not for this audit')
        self.put('node_modules/secret.md')
        self.put('.clinerules/config.json')
        data = self.cli('--inspect', code=2)
        self.assertEqual([r['path'] for r in data['files']], ['SKILL.md'])
        self.assertEqual(data['files'][0]['refs'], [])

    def test_private_reference_without_another_gap(self):
        self.put('AGENTS.md', '[one](.codex/sessions/private.md)')
        self.put('.codex/sessions/private.md')
        data = self.cli('--inspect', code=2)
        self.assertEqual(data['summary']['inspected'], 1)

    def test_duplicate_roots_and_empty_root(self):
        result = self.cli('--root', self.root)
        self.assertEqual(result['summary']['files'], 0)

    def test_changed_directory_during_resume(self):
        self.put('AGENTS.md')
        self.put('SKILL.md')
        self.cli('--state', self.state, '--max-entries', 1, code=2)
        self.put('CLAUDE.md')
        os.utime(self.root, (1700000000, 1700000000))
        data = self.cli('--resume', self.state, code=2)
        self.assertEqual(data['gaps'][0]['status'], 'directory-changed-rescan')

    def test_no_silent_content_truncation(self):
        self.put('AGENTS.md', 'a' * 1500001)
        data = self.cli('--inspect', code=2)
        self.assertEqual(data['gaps'][0]['status'], 'size-limit')
