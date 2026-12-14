import os
import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from inventory import scan_root
from doctor_scan import fresh, scan

class InventoryTests(unittest.TestCase):
    def test_finds_instruction_and_skill_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# rules", encoding="utf-8")
            skill = root / ".agents" / "skills" / "demo"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: demo\ndescription: demo\n---\n", encoding="utf-8")
            names = {Path(x["path"]).name for x in scan_root(root)}
            self.assertIn("AGENTS.md", names)
            self.assertIn("SKILL.md", names)

    def test_sorted_cursor_counts_excluded_files_and_preserves_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for name in ('SKILL.md', 'lib.js', '.env', 'AGENTS.md', 'plain.md'):
                (root / name).write_text('[note](plain.md)', encoding='utf-8')
            whole = scan(fresh(root), True, 100, 30)
            resumed = scan(fresh(root), True, 1, 30)
            self.assertEqual(resumed['excluded'], 1)
            self.assertEqual(resumed['pending'][0][:2], ['.', 1])
            for _ in range(5):
                scan(resumed, True, 1, 30)
            self.assertEqual(resumed['status'], 'complete')
            self.assertEqual(resumed['visited'], 5)
            self.assertEqual(resumed['files'], whole['files'])
            self.assertEqual(len(resumed['files']), 3)
            self.assertTrue(all('sha256' in row for row in resumed['files']))

    def test_replaced_queued_directory_is_not_followed_on_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            root = parent / 'root'
            queued = root / 'sub'
            queued.mkdir(parents=True)
            outside = parent / 'outside'
            outside.mkdir()
            (outside / 'SKILL.md').touch()
            job = scan(fresh(root), True, 1, 30)
            self.assertEqual(job['pending'], [['sub', 0, None]])
            queued.rmdir()
            if os.name == 'nt':
                import _winapi
                _winapi.CreateJunction(str(outside), str(queued))
            else:
                queued.symlink_to(outside, target_is_directory=True)
            scan(job, True, 100, 30)
            self.assertEqual(job['files'], [])
            self.assertEqual(job['gaps'], [{'path': 'sub', 'status': 'link-skipped'}])

    def test_skips_dependency_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dep = root / "node_modules" / "pkg"
            dep.mkdir(parents=True)
            (dep / "AGENTS.md").write_text("# ignored", encoding="utf-8")
            self.assertEqual(scan_root(root), [])

if __name__ == "__main__":
    unittest.main()
