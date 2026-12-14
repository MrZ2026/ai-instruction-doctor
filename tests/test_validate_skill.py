import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_skill import validate

class ValidatorTests(unittest.TestCase):
    def test_accepts_valid_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo-skill"
            root.mkdir()
            (root / "references").mkdir()
            (root / "references" / "guide.md").write_text("# guide", encoding="utf-8")
            (root / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: A demo skill.\n---\nSee [guide](references/guide.md).\n",
                encoding="utf-8"
            )
            self.assertEqual(validate(root), [])

    def test_rejects_missing_frontmatter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "SKILL.md").write_text("# no frontmatter", encoding="utf-8")
            self.assertTrue(validate(root))


class RegressionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "demo-skill"
        self.root.mkdir()

    def write(self, description="Demo", body="", extra=""):
        (self.root / "SKILL.md").write_text(
            f"---\nname: demo-skill\ndescription: {description}\n{extra}---\n{body}\n",
            encoding="utf-8",
        )

    def test_yaml_scalar_and_boundaries(self):
        for text in ('""', "'   '", "null", "[]", "x\n  " + "a" * 1024, "!!python/object:x {}"):
            with self.subTest(text=text[:10]):
                self.write(text)
                self.assertTrue(validate(self.root))
        self.write(">\n  First line\n  Next line")
        self.assertEqual(validate(self.root), [])
        self.write("x" * 1024)
        self.assertEqual(validate(self.root), [])

    def test_duplicate_frontmatter_field(self):
        self.write(extra="name: demo-skill\n")
        self.assertTrue(validate(self.root))

    def test_no_yaml_dependency_is_reported(self):
        from unittest.mock import patch
        self.write()
        with patch.dict(sys.modules, {"yaml": None}):
            self.assertTrue(any("PyYAML" in err for err in validate(self.root)))

    def test_inline_reference_and_fenced_examples(self):
        self.write(body="\x60references/missing.md\x60")
        self.assertTrue(validate(self.root))
        self.write(body="\x60\x60\x60md\n[example](missing.md)\n\x60\x60\x60\n~~~\n\x60scripts/missing.py\x60\n~~~")
        self.assertEqual(validate(self.root), [])

    def test_escaped_and_absolute_paths(self):
        for link in ("../missing.md", "%2e%2e%2foutside.md", "/tmp/demo", "C:/demo", "file:///c:/demo"):
            with self.subTest(link=link):
                self.write(body=f"[demo]({link})")
                self.assertTrue(validate(self.root))

    def test_reparse_point(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        self.write(body="[guide](references/guide.md)")
        folder = self.root / "references"
        folder.mkdir()
        (folder / "guide.md").touch()
        previous = Path.lstat
        with patch.object(Path, "lstat", lambda p: SimpleNamespace(st_file_attributes=1024)
                          if p == folder else previous(p)):
            self.assertTrue(validate(self.root))

    def test_advisory_length(self):
        self.write(body="a\n" * 501)
        self.assertEqual(validate(self.root), [])

    def test_discovery(self):
        from doctor_links import targets
        body = (
            "[a](references/guide.md#topic) [b](<assets/hello world.png>)\n"
            "[c](https://example.com) [d](#topic) [e](C:/file) [f](/absolute.md)\n"
            "\x60references/guide.md\x60 \x60scripts\\scan.py\x60 [g](../other.md)\n"
            "[h](references/foo%20bar.md \"title\")\n"
            "[ref]: references/next.md#heading\n"
        )
        self.assertEqual(set(targets(body)), {"references/guide.md", "assets/hello world.png",
                         "scripts/scan.py", "../other.md", "references/foo bar.md", "references/next.md"})


if __name__ == "__main__":
    unittest.main()
