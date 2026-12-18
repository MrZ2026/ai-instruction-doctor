"""Nested inline references use only the nearest in-scope skill."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import doctor_scan as scan


class NestedLinks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.skill = self.root / 'skill'
        self.refs = self.skill / 'references'
        self.folder = self.refs / 'prompts' / 'review'
        self.folder.mkdir(parents=True)
        self.raw = 'references/depth.md'
        self.text = chr(96) + self.raw + chr(96)
        self.page = self.folder / 'guide.md'
        self.page.write_text(self.text)
        (self.skill / 'SKILL.md').write_text('owner')
        (self.skill / self.raw).write_text('depth')
        self.local = self.folder / self.raw

    def resolve(self, body=None, root=None):
        root = root or self.root
        paths, denied = scan.doc_refs(root, self.page, body or self.text)
        self.assertEqual(denied, 0)
        self.assertEqual(len(paths), 1)
        return root / paths[0]

    def test_nested_and_explicit(self):
        self.assertEqual(self.resolve(), self.skill / self.raw)
        self.assertEqual(self.resolve(root=self.refs), self.local)
        link = '[doc](' + self.raw + ')'
        for body in (link, self.text + ' ' + link, chr(96) + './' + self.raw + chr(96)):
            self.assertEqual(self.resolve(body), self.local)
        self.assertEqual(scan.doc_refs(self.root, self.page, '[x](../../../../../outside.md)'), ([], 1))

    def test_nearest_skill_without_target_blocks_outer_fallback(self):
        inner = self.folder.parent
        (inner / 'SKILL.md').write_text('nested')
        self.assertEqual(self.resolve(), self.local)
        self.folder = inner / 'references' / 'deep'
        self.folder.mkdir(parents=True)
        self.page = self.folder / 'guide.md'
        self.page.write_text(self.text)
        self.assertEqual(self.resolve(), self.folder / self.raw)
        (inner / self.raw).write_text('inner')
        self.assertEqual(self.resolve(), inner / self.raw)

    def test_unchanged_page_rechecks_local_shadow(self):
        def record(previous):
            return scan.record(self.root, self.page, self.page.stat(), 'reference', True, previous)
        before = record(None)
        self.assertEqual(before['refs'], ['skill/references/depth.md'])
        self.local.parent.mkdir()
        self.local.write_text('shadow')
        after = record(before)
        self.assertEqual(after['refs'], [self.local.relative_to(self.root).as_posix()])
        self.assertEqual(before['sha256'], after['sha256'])

    def test_unsafe_or_unreadable_path_never_redirects(self):
        check = scan.checked_stat
        for blocked in (self.local, self.folder / 'SKILL.md', self.skill / self.raw):
            for error in (scan.LinkSkipped, PermissionError):
                def refuse(path):
                    if path == blocked:
                        raise error
                    return check(path)
                with patch.object(scan, 'checked_stat', refuse):
                    self.assertEqual(self.resolve(), self.local)
