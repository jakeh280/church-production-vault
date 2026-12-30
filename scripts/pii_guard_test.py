#!/usr/bin/env python3
"""Tests for pii_guard.py. Run from the vault root: python3 scripts/pii_guard_test.py"""
import os, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pii_guard as pg

SECRET = "password: hunter2\n"  # pii-guard-ok


def git(*args):
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                    "-c", "core.hooksPath=/dev/null", *args], check=True, capture_output=True)


class PiiGuardTest(unittest.TestCase):
    def setUp(self):
        self.old = os.getcwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)
        git("init")

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def staged_hits(self):
        return [p.name for p in pg.staged_files() if pg.scan_file(p)]

    def test_name_with_accents_is_scanned(self):
        Path("Café setup.md").write_text(SECRET, encoding="utf-8")
        git("add", ".")
        self.assertEqual(self.staged_hits(), ["Café setup.md"])

    def test_renamed_file_is_scanned(self):
        body = "".join(f"line {n}\n" for n in range(50))
        Path("old.md").write_text(body)
        git("add", "."); git("commit", "-m", "start")
        git("mv", "old.md", "new.md")
        Path("new.md").write_text(body + SECRET)
        git("add", ".")
        self.assertEqual(self.staged_hits(), ["new.md"])

    def test_secret_after_a_harmless_match_on_the_same_line(self):
        page = Path("page.md")
        page.write_text("password: stored, token: abc123xyz\n")  # pii-guard-ok
        self.assertEqual(len(pg.scan_file(page)), 1)
        page.write_text("password: stored, token: rotated\n")
        self.assertEqual(pg.scan_file(page), [])

    def test_binary_is_separated_from_text(self):
        Path("invoice.pdf").write_bytes(b"%PDF\x00\x01")
        git("add", ".")
        self.assertEqual([p.name for p in pg.staged_binary_files()], ["invoice.pdf"])
        self.assertEqual(pg.staged_files(), [])


if __name__ == "__main__":
    unittest.main()
