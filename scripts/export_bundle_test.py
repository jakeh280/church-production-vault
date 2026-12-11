#!/usr/bin/env python3
"""Tests for export_bundle.py. Run from the vault root: python3 scripts/export_bundle_test.py"""
import os, sys, tempfile, unittest, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export_bundle as eb


class ExportBundleTest(unittest.TestCase):
    def setUp(self):
        self.old = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)
        for path, text in {
            "wiki/index.md": "# Index\n",
            "wiki/01-Production/Camera.md": "# Camera\n",
            "wiki/09-Templates/_Event.md": "# Template\n",
            "wiki/10-Log/2026-01-01.md": "# Log\n",
            "inbox/invoice.txt": "private\n",
            "CLAUDE.md": "# rules\n",
        }.items():
            p = Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def test_zip_has_wiki_not_inbox(self):
        out = Path("out")
        self.assertEqual(eb.main(["--out", str(out), "--skip-scan"]), 0)
        z = zipfile.ZipFile(next(out.glob("*.zip")))
        names = z.namelist()
        self.assertIn("wiki/01-Production/Camera.md", names)
        self.assertIn("CLAUDE.md", names)
        self.assertFalse([n for n in names if n.startswith("inbox")])

    def test_markdown_skips_templates_and_logs(self):
        out = Path("out")
        self.assertEqual(eb.main(["--format", "md", "--out", str(out), "--skip-scan"]), 0)
        text = next(out.glob("*.md")).read_text()
        self.assertIn("# Camera", text)
        self.assertNotIn("# Template", text)
        self.assertNotIn("# Log", text)
        self.assertLess(text.index("# Index"), text.index("# Camera"))

    def test_dry_run_writes_nothing(self):
        out = Path("out")
        self.assertEqual(eb.main(["--dry-run", "--out", str(out)]), 0)
        self.assertFalse(out.exists())

    def test_requires_vault_root(self):
        os.chdir(self.old)
        with tempfile.TemporaryDirectory() as empty:
            os.chdir(empty)
            self.assertEqual(eb.main(["--dry-run"]), 2)


if __name__ == "__main__":
    unittest.main()
