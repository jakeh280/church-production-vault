"""Shared helpers for the maintenance scripts. Not a script itself.

Pure Python, no dependencies. The scripts import it as a sibling module, so
they keep working when run from the vault root as `python3 scripts/<name>.py`.
"""

import re
from datetime import date, timedelta
from pathlib import Path

WIKI_ROOT = Path("wiki")
BASES_DIR = WIKI_ROOT / "08-Bases"
TEMPLATES_DIR = WIKI_ROOT / "09-Templates"
LOG_DIR = WIKI_ROOT / "10-Log"

# Pages whose type makes source: and verified: mandatory.
OPERATIONAL_TYPES = {"procedure", "gear", "gear-asset", "reference"}

WIKILINK_RE = re.compile(r'!?\[\[([^\]]+)\]\]')
# Inline code spans like `[[Example]]` are examples, not links.
INLINE_CODE_RE = re.compile(r'`[^`]*`')


def split_frontmatter(text):
    """Return (frontmatter, body).

    frontmatter is the text between the --- markers ('' when there is none);
    body is everything after the closing --- line.
    """
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            nl = text.find("\n", end + 1)
            body_start = nl + 1 if nl != -1 else end + 4
            return text[4:end + 1], text[body_start:]
    return "", text


def fm_value(fm, key):
    """Extract a scalar frontmatter value by key, or None."""
    m = re.search(rf'^{re.escape(key)}:\s*(.+?)\s*$', fm, re.MULTILINE)
    if m:
        return m.group(1).strip().strip('"').strip("'")
    return None


def parse_date(s):
    """Parse a leading YYYY-MM-DD, return a date or None."""
    if not s:
        return None
    m = re.match(r'(\d{4}-\d{2}-\d{2})', s)
    if m:
        try:
            return date.fromisoformat(m.group(1))
        except ValueError:
            pass
    return None


def months_ago(n, today=None):
    """Approximate date n months before today (n * 30 days, close enough for a lint nudge)."""
    return (today or date.today()) - timedelta(days=n * 30)


def parse_aliases(fm):
    """Extract alias strings from frontmatter: `aliases: [a, b]` or a `- a` list."""
    aliases = []
    block_m = re.search(r'^aliases:\s*\[([^\]]*)\]', fm, re.MULTILINE)
    if block_m:
        for part in block_m.group(1).split(","):
            s = part.strip().strip('"').strip("'")
            if s:
                aliases.append(s)
    for block in re.findall(r'^aliases:\s*$((?:\n[ \t]*-[^\n]+)+)', fm, re.MULTILINE):
        for item in re.findall(r'-\s*(.+)', block):
            s = item.strip().strip('"').strip("'")
            if s:
                aliases.append(s)
    return aliases


def collect_known_names():
    """Return the lower-cased set of names a [[wikilink]] can resolve to."""
    known = set()
    for md in WIKI_ROOT.rglob("*.md"):
        known.add(md.stem.lower())
        fm, _ = split_frontmatter(md.read_text(encoding="utf-8"))
        for alias in parse_aliases(fm):
            known.add(alias.lower())
    if BASES_DIR.exists():
        for base in BASES_DIR.glob("*.base"):
            known.add(base.stem.lower())
    # Canvas files are valid link targets too (e.g. [[Production-System-Overview]]).
    for canvas in WIKI_ROOT.rglob("*.canvas"):
        known.add(canvas.stem.lower())
    return known


def link_target(raw):
    """From [[raw]] content, extract the page name (before # or |).

    Obsidian requires the alias pipe to be escaped as ``\\|`` inside a Markdown
    table cell (an unescaped ``|`` would close the cell). Normalize that back to
    a plain pipe first, so a table-escaped aliased link like ``[[Page\\|Alias]]``
    resolves exactly as ``[[Page|Alias]]`` would in body prose, otherwise the
    split leaves a trailing backslash on the target and reports a false positive.
    """
    raw = raw.replace("\\|", "|")
    return raw.split("#")[0].split("|")[0].strip()
