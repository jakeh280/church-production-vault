#!/usr/bin/env python3
"""Make a dated backup or a single readable file from the vault.

Two formats:
  zip  (default)  wiki/, scripts/, CLAUDE.md and AGENTS.md in one zip you can
                  drop on a USB stick or cloud drive. Restore by unzipping.
  md              every wiki page joined into ONE Markdown file (templates and
                  daily logs left out) for printing, a PDF, or pasting into a chat.

inbox/ is never included: it is raw source material (PDFs, invoices, photos) that
is gitignored on purpose. Before writing anything the script runs the same secret
and PII scan as the pre-commit hook and refuses to export if it finds anything.
Pass --skip-scan only if you have already reviewed the hits yourself.

Usage:
  python3 scripts/export_bundle.py                    # zip into ../<vault>-backups/
  python3 scripts/export_bundle.py --format md        # single Markdown file
  python3 scripts/export_bundle.py --out ~/Desktop    # choose the folder
  python3 scripts/export_bundle.py --dry-run          # list what would go in

Writes only the one export file, outside the vault. Never changes vault content.
"""
import argparse, subprocess, sys, zipfile
from datetime import date
from pathlib import Path

ROOT = Path(".")
WIKI_ROOT = Path("wiki")
TEMPLATES_DIR = WIKI_ROOT / "09-Templates"
LOG_DIR = WIKI_ROOT / "10-Log"
TOP_LEVEL_FILES = ["CLAUDE.md", "AGENTS.md"]
SKIP_NAMES = {".DS_Store"}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--format", choices=["zip", "md"], default="zip", help="zip backup (default) or one Markdown file")
    p.add_argument("--out", help="folder to write into (default: ../<vault-folder>-backups)")
    p.add_argument("--dry-run", action="store_true", help="list the files, write nothing")
    p.add_argument("--skip-scan", action="store_true", help="skip the secret/PII scan (not recommended)")
    return p.parse_args(argv)


def backup_files():
    """Vault files that belong in a zip backup, sorted, relative to the vault root."""
    files = []
    for top in TOP_LEVEL_FILES:
        if Path(top).is_file():
            files.append(Path(top))
    for folder in (WIKI_ROOT, Path("scripts")):
        if not folder.is_dir():
            continue
        for f in sorted(folder.rglob("*")):
            if not f.is_file() or f.name in SKIP_NAMES or "__pycache__" in f.parts:
                continue
            files.append(f)
    return files


def reading_pages():
    """Wiki pages for the single-file export: no templates, no daily logs."""
    pages = []
    for md in sorted(WIKI_ROOT.rglob("*.md")):
        if TEMPLATES_DIR in md.parents or LOG_DIR in md.parents:
            continue
        pages.append(md)
    index = WIKI_ROOT / "index.md"
    if index in pages:
        pages.remove(index)
        pages.insert(0, index)
    return pages


def scan_is_clean():
    """Run the pre-commit scanner over the whole vault. True when nothing was flagged."""
    guard = Path("scripts/pii_guard.py")
    if not guard.is_file():
        return True
    result = subprocess.run([sys.executable, str(guard), "--all"], capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout.rstrip())
        print(result.stderr.rstrip())
    return result.returncode == 0


def default_out_dir():
    here = ROOT.resolve()
    return here.parent / f"{here.name}-backups"


def write_zip(target, files):
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, arcname=f.as_posix())


def write_markdown(target, pages):
    parts = [f"# Vault export, {date.today().isoformat()}\n"]
    for md in pages:
        text = md.read_text(encoding="utf-8").strip()
        parts.append(f"\n\n---\n\n<!-- {md.as_posix()} -->\n\n{text}\n")
    target.write_text("".join(parts), encoding="utf-8")


def main(argv=None):
    args = parse_args(argv)
    if not WIKI_ROOT.is_dir():
        print("No wiki/ folder here. Run this from the vault root.")
        return 2
    items = backup_files() if args.format == "zip" else reading_pages()
    if args.dry_run:
        for f in items:
            print(f.as_posix())
        print(f"{len(items)} files would be exported ({args.format}).")
        return 0
    if not args.skip_scan and not scan_is_clean():
        print("Export stopped: the secret/PII scan found something. Fix it or review it, then run again.")
        return 1
    out_dir = Path(args.out).expanduser() if args.out else default_out_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{ROOT.resolve().name}-{date.today().isoformat()}"
    target = out_dir / (stem + (".zip" if args.format == "zip" else ".md"))
    if args.format == "zip":
        write_zip(target, items)
    else:
        write_markdown(target, items)
    print(f"Wrote {target} ({len(items)} files, {target.stat().st_size // 1024} KB).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
