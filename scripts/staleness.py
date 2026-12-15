#!/usr/bin/env python3
"""Flag wiki pages that are overdue for re-verification.

Two buckets:
  A) Operational pages (type: procedure, gear, gear-asset, reference) with a
     BLANK or ABSENT verified: field → "never verified".
  B) Any wiki page with a verified: date older than N months (default 6).

Prints each flagged page as:
  path  (verified: DATE | blank)
sorted oldest-first (blank entries last within their bucket).

Usage:
  python3 scripts/staleness.py             # check; exits 1 if any flagged
  python3 scripts/staleness.py --months 3  # tighten the staleness window

Check-only (no --apply). Excludes inbox/, .git/, .obsidian/, scripts/.
"""
import sys, argparse
from datetime import date

from vault_common import (
    OPERATIONAL_TYPES, TEMPLATES_DIR, WIKI_ROOT,
    fm_value, months_ago, parse_date, split_frontmatter,
)

# Page templates carry operational types by design but describe nothing real.
# They are shapes to copy, so they never enter the re-verification queue.


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--months", type=int, default=6, help="Staleness threshold in months (default: 6)")
    return p.parse_args()


def main():
    args = parse_args()
    today = date.today()
    cutoff = months_ago(args.months, today)

    never_verified = []   # (path, page_type), bucket A
    stale = []            # (path, verified_date), bucket B

    for md in sorted(WIKI_ROOT.rglob("*.md")):
        if TEMPLATES_DIR in md.parents:
            continue
        text = md.read_text(encoding="utf-8")
        fm, _ = split_frontmatter(text)
        if not fm:
            continue

        page_type = fm_value(fm, "type") or ""
        verified_raw = fm_value(fm, "verified")

        # live_doc pages are excluded from verification entirely
        live_doc = fm_value(fm, "live_doc")
        if live_doc and live_doc.lower() in ("true", "yes"):
            continue

        verified_date = parse_date(verified_raw)

        # Bucket A: operational with no verification date
        if page_type.lower() in OPERATIONAL_TYPES and not verified_date:
            never_verified.append((str(md), page_type))

        # Bucket B: any page with a verified date that's too old
        if verified_date and verified_date < cutoff:
            stale.append((str(md), verified_date))

    # Sort bucket B oldest-first
    stale.sort(key=lambda x: x[1])

    flagged = len(never_verified) + len(stale)

    if never_verified:
        print(f"\n=== Bucket A: Operational pages never verified ({len(never_verified)}) ===")
        for path, ptype in sorted(never_verified):
            print(f"  {path}  (type: {ptype}, verified: blank)")

    if stale:
        print(f"\n=== Bucket B: Verified > {args.months} months ago ({len(stale)}) ===")
        for path, vdate in stale:
            print(f"  {path}  (verified: {vdate})")

    if not flagged:
        print(f"No staleness issues found (threshold: {args.months} months).")

    print(f"\nTotal flagged: {flagged}")
    sys.exit(1 if flagged else 0)


if __name__ == "__main__":
    main()
