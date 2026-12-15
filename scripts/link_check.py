#!/usr/bin/env python3
"""Check for unresolved wikilinks in wiki page bodies.

Scans every wiki page BODY (frontmatter excluded) for [[wikilinks]] and
![[embeds]]. A link target resolves if it matches (case-insensitively):
  - the basename (no .md) of any wiki page, OR
  - any alias listed in a page's frontmatter aliases: list, OR
  - the basename of any .base file in wiki/08-Bases/.

Unresolved targets are printed with file path, line number, and a suggestion
via difflib when a close match exists among known names.

Usage:
  python3 scripts/link_check.py          # check only; exits 1 if unresolved found
  python3 scripts/link_check.py --help

Check-only (no --apply). Excludes inbox/, .git/, .obsidian/, scripts/, 09-Templates/, and the
append-only 10-Log/ folder (historical record, see LOG_DIR note below).
"""
import sys, difflib

from vault_common import (
    INLINE_CODE_RE, LOG_DIR, TEMPLATES_DIR, WIKI_ROOT, WIKILINK_RE,
    collect_known_names, link_target, split_frontmatter,
)

# Append-only daily logs are a historical record: they legitimately reference pages
# that were later renamed, deleted, or are still planned. Those are not broken links
# to fix, so logs still contribute to the known-name set (links TO a log resolve),
# but we don't *report* unresolved links found inside them.
# Page templates legitimately contain placeholder links like [[Owning-Gear-Page]].
# They are shapes to copy, not real pages, so we do not report links found in them.

def main():
    known = collect_known_names()
    known_list = sorted(known)  # stable list for difflib

    unresolved = []  # list of (path, lineno, target, suggestions)

    for md in sorted(WIKI_ROOT.rglob("*.md")):
        if LOG_DIR in md.parents:
            continue  # append-only logs, historical record, not a fix queue
        if TEMPLATES_DIR in md.parents:
            continue  # templates hold placeholder links, not real ones
        text = md.read_text(encoding="utf-8")
        fm, body = split_frontmatter(text)
        # Lines before the body: the frontmatter plus its two --- markers.
        fm_lines = fm.count("\n") + 2 if fm else 0

        in_fence = False
        for lineno_body, line in enumerate(body.splitlines(), start=1):
            lineno = fm_lines + lineno_body
            stripped = line.lstrip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            scan_line = INLINE_CODE_RE.sub("", line)
            for m in WIKILINK_RE.finditer(scan_line):
                raw = m.group(1)
                target = link_target(raw)
                if not target:
                    continue
                if target.lower() in known:
                    continue
                # Unresolved: look for close matches
                suggestions = difflib.get_close_matches(
                    target.lower(), known_list, n=2, cutoff=0.6
                )
                unresolved.append((str(md), lineno, target, suggestions))

    if unresolved:
        print(f"Unresolved wikilinks: {len(unresolved)}")
        for path, lineno, target, suggestions in unresolved:
            print(f"  {path}:{lineno}  [[{target}]]")
            for s in suggestions:
                print(f"      → did you mean [[{s}]]?")
    else:
        print("All wikilinks resolved.")

    sys.exit(1 if unresolved else 0)


if __name__ == "__main__":
    main()
