---
title: Maintenance Scripts
type: meta
tags: [meta, reference]
updated: 2026-12-15
status: active
source: template, distilled from CLAUDE.md
---
# Maintenance Scripts

Deterministic helpers in `scripts/` that enforce the house rules. Run them from the vault root. They are pure Python with no dependencies and no LLM involved, which is the point: a cheap automated pass can just run them and report, and a human can trust the output without re-reading every page.

**Fixers** default to read-only **check** mode (exit 1 when fixes are pending), add `--apply` to write, then review `git diff`. **Reporters and guards** are read-only: they surface state (`pii_guard` also blocks commits) but never edit content.

---

## Fixers (`--apply` to write)

| Script | What it checks and fixes | Check | Apply |
|--------|--------------------------|-------|-------|
| `reflow.py` | Hard-wrapped prose paragraphs → joins each into one continuous line (leaves tables, lists, code, and two-space hard breaks alone; reflows callout bodies too) | `python3 scripts/reflow.py` | `python3 scripts/reflow.py --apply` |
| `fm_fix.py` | Frontmatter values with `[[wikilinks]]` or `colon: space` that break Obsidian's YAML parser → quotes them | `python3 scripts/fm_fix.py` | `python3 scripts/fm_fix.py --apply` |

---

## Reporters & guards (read-only)

| Script | What it reports | Run |
|--------|-----------------|-----|
| `link_check.py` | Unresolved `[[wikilinks]]` in page **bodies**, alias-aware, base-aware, `inbox/` excluded, with close-match suggestions. Exits 1 if any are found. | `python3 scripts/link_check.py` |
| `staleness.py` | Operational pages never verified (blank `verified:`) or verified more than N months ago (`--months N`, default 6). Exits 1 if any. | `python3 scripts/staleness.py` |
| `health.py` | Flat JSON of vault health metrics, page count, source and verified coverage, open questions, unresolved links, orphans. Always exits 0. Add `--record` to append the day's metrics to `wiki/00-Meta/health-history.jsonl` (idempotent per day) and print the trend delta. | `python3 scripts/health.py [--record]` |
| `bring_up.py` | The tickler: scans page bodies for actionable keywords (due, balance, renew, expire, EOL, warranty, deadline) on a line carrying a parseable date, and buckets them OVERDUE / ≤30 days / ≤horizon. Read-only, exits 0. | `python3 scripts/bring_up.py [--days N]` |
| `pii_guard.py` | Secret and PII scanner for the pre-commit gate, flags credential **values**, SSNs, keys, tokens, and salary figures. Descriptive prose like "passwords stripped" is ignored; suppress a false positive on a line with `pii-guard-ok`. `--all` scans the whole vault; `--install-hook` wires up the pre-commit hook. Exit 1 blocks the commit. | `python3 scripts/pii_guard.py` |
| `export_bundle.py` | Writes a dated backup zip of `wiki/`, `scripts/`, `CLAUDE.md` and `AGENTS.md` (or, with `--format md`, one printable Markdown file of every wiki page) to a folder outside the vault. Runs the `pii_guard` scan first and refuses to export if it finds anything. `inbox/` is never included. `--dry-run` lists the files. | `python3 scripts/export_bundle.py [--format md] [--out DIR]` |

`link_check.py`, `health.py`, `staleness.py` and `bring_up.py` share their frontmatter, date and wikilink parsing through `scripts/vault_common.py`. It is a plain sibling module, not a script, so there is still nothing to install.

---

## The pre-commit guard

`scripts/git-hooks/pre-commit` is tracked in the repo, but git hooks are local config and are **not** cloned. Wire it up once per machine:

```bash
python3 scripts/pii_guard.py --install-hook
```

It does two things on every commit: scans staged text for secret-shaped values, and **blocks any staged binary outright**. That second rule matters more than it looks, `pii_guard` is a text scanner and cannot see inside a PDF, PNG, or spreadsheet, so a binary would sail past the secret check entirely. Binaries belong in `inbox/` (gitignored) or in their native system.

Genuine exception, used deliberately and rarely: `git commit --no-verify`.

---

## Conventions for adding scripts

Check by default. Idempotent and conservative, never delete content, never invent facts. Reversible, with git as the backstop. Keep them dependency-free so they run on a fresh machine with nothing installed but Python 3.

## Model tiers & escalation contract

<!-- moved from CLAUDE.md 2026-10-11 so the always-loaded file stays short -->

If you run maintenance on a cheap/fast model and real work on a strong one, this contract defines what each tier may do **alone** versus what it **must escalate**. A small model that ignores this either overreaches and corrupts the vault, or stalls.

**The cheap tier MAY, unattended:**
- Run any `scripts/` check and apply the *mechanical* `--apply` fixes (reflow, frontmatter quoting)
- Emit the health report and post a daily digest from the logs
- Triage `inbox/` intake: classify a drop and screen it for sensitivity, and on *any* doubt, escalate; never ingest a borderline-sensitive file alone
- Append log bullets; add a missing [[index]] row for a page that already exists; fix a dead link
- Answer a question **whose facts already sit on a page**, with citations

**The cheap tier MUST escalate before:**
- Writing or changing any **fact** on a page, or creating a non-stub content page
- Any **cross-link / SSOT decision**, which page owns a fact, collapsing a duplication
- Judging **sensitivity** of anything non-obvious (the purge-vs-archive call)
- **Verification**: a model never sets `verified:`; that field records that a *human* checked reality
- Structural changes: moves, renames, reorganization, schema edits

Rule of thumb: **the cheap tier moves bytes and reports state; it does not decide truth.** Truth, new facts, ownership, sensitivity, structure, is the strong tier's job, and verification is the human's.

---

## Git: version control

**This section applies only once the vault is a git repo.** Many vaults start life as a plain downloaded folder with no git at all, and that is a perfectly valid way to run one: the `wiki/10-Log/` files still carry the narrative, and nothing here is required for ingest, query, or lint to work. Check for a `.git` directory before assuming; if there isn't one, skip the commit steps rather than running `git init` on your own initiative. Offer it instead, and explain the tradeoff below.

Where git *is* set up, it is the structural change history and the log files are the semantic narrative. Both travel together when the vault moves to another machine.

> [!warning] The confidentiality boundary, read before adding a remote
> A **private** GitHub repo is not "nowhere". It lives on a third party's servers, and git history is permanent. Two hard rules keep the boundary clean:
> - **`inbox/` is gitignored and never synced.** Raw source drops, vendor invoice PDFs, manuals, routing images, stay local, or in their native system. Only the *distilled* `wiki/` pages are versioned. A wiki page's `source: inbox/...` field is historical provenance, not a live file link, so it stays valid even though the file isn't in the repo.
> - **No binaries in the repo.** `pii_guard` is a *text* scanner and cannot see inside a PDF, PNG, or XLSX, so binaries bypass the secret check entirely. The pre-commit hook **blocks any staged binary outright.** Keep binaries in `inbox/` or their native system.
>
> If you sync this vault to a remote, **make it private.** Nothing about a production vault belongs in a public repo.

**Bring-up on any machine, and the moment git is first set up:** run `python3 scripts/pii_guard.py --install-hook` once. The hook script is tracked in `scripts/git-hooks/` so it travels with the repo; that command wires it up via `core.hooksPath`, which is local config and is *not* cloned, hence the one-time step. Without it, the binary/secret pre-commit gate is silently absent.

**Commit after every substantive session**: any ingest, any page created or updated, any lint fix, any schema change, any inbox lifecycle action. A session that only reads or answers questions does not need a commit.

- Stage only `wiki/`, `scripts/`, and `CLAUDE.md`, never `.obsidian/` (per-machine UI state) and never `inbox/` (gitignored)
- Write the message as a short imperative summary: `ingest: Sunday runbook, linked to Service-Flow` or `lint: resolve 3 SSOT collisions`
- One commit per session, or per logical ingest if the session covers several
- Never amend already-committed history

---

