#!/usr/bin/env python3
"""Fail if any live vault page breaks a size cap. Caps set by the user 2026-09-28,
scope and exemptions ruled by him the same day.

Usage:  python3 tools/capcheck.py [--letters] [--scope]
Exit 0 = every cap met. Exit 1 = at least one broken; each is printed.
--letters ALSO checks correspondence written after the cap was set; it does not
          restrict the run to letters. Old letters are out of scope by ruling:
          "don't count or check old ones".
--scope   prints which capped pages fall outside the five tiers the ruling named,
          so the scope is visible rather than assumed.
"""
import os, sys, glob, datetime

VAULT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SESSION_START = 1500   # a CLAUDE.md, anything in _roots/
COMBINED      = 4000   # everything one agent loads at session start
LIVE_PAGE     = 2000   # a live page: registers, open questions, failure modes, method
SPEC_PAGE     = 12000  # a page in 02 Specs: read on demand, not at session start (the owner, 2026-09-28)
LETTER        = 400    # a new letter

# Exempt by ruling: history and outputs, not live pages.
EXEMPT_TOP  = {"97 Component Records", "98 Retired", "99 Archive", "Claude outputs", "survey"}
EXEMPT_PATH = set()  # survey/ is exempt whole: "the survey pages are history", the owner 2026-09-28
EXEMPT_DIR  = {".git", ".claude", "tools", "archive", "handled"}
# Tiers the ruling named explicitly. Anything capped outside these is reported by --scope.
NAMED = ("01 Method", "02 Specs", "03 Registers", "04 Open Questions", "05 Failure Modes", "_roots",
         "00 Meta")  # 00 Meta ruled in: "What Is On the Chain is a live page; it gets capped in phase 3"

# Letters older than this are out of scope. Set when the cap was ruled.
LETTER_CUTOFF = datetime.datetime(2026, 9, 28, 20, 4).timestamp()

def words(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return len(f.read().split())

def rel(p):
    return os.path.relpath(p, VAULT)

def live_pages():
    for root, dirs, files in os.walk(VAULT):
        dirs[:] = [d for d in dirs if d not in EXEMPT_DIR]
        r = os.path.relpath(root, VAULT)
        top = r.split(os.sep)[0]
        if top in EXEMPT_TOP or any(r == e or r.startswith(e + os.sep) for e in EXEMPT_PATH):
            dirs[:] = []
            continue
        for f in files:
            if f.endswith(".md"):
                yield os.path.join(root, f)

bad, outside = [], []

session = [os.path.join(VAULT, "CLAUDE.md")] + sorted(glob.glob(os.path.join(VAULT, "_roots", "*.md")))
session = [p for p in session if os.path.isfile(p)]
index = os.path.join(VAULT, "00 Meta", "Documentation Index.md")

# 1. session-start files
for p in session:
    w = words(p)
    if w > SESSION_START:
        bad.append("session-start %5d > %d  %s" % (w, SESSION_START, rel(p)))

# 2. combined per agent, vault side: the agent's root plus the style file it imports
style = os.path.join(VAULT, "_roots", "CODE_STYLE_V3.md")
style_w = words(style) if os.path.isfile(style) else 0
for p in sorted(glob.glob(os.path.join(VAULT, "_roots", "*.md"))):
    if os.path.basename(p) in ("README.md", "CODE_STYLE_V3.md"):
        continue
    w = words(p) + style_w
    if w > COMBINED:
        bad.append("combined     %5d > %d  %s + CODE_STYLE_V3.md" % (w, COMBINED, rel(p)))

# 3. every other live page
for p in sorted(live_pages()):
    if p in session or p == index:
        continue
    w = words(p)
    r = rel(p)
    is_spec = r.split(os.sep)[0] == "02 Specs"
    cap = SPEC_PAGE if is_spec else LIVE_PAGE
    if w > cap:
        bad.append("%-12s %5d > %d  %s" % ("spec" if is_spec else "live page", w, cap, r))
        if not r.startswith(NAMED):
            outside.append(r)

# 4. the Documentation Index is a link list and nothing else
if os.path.isfile(index):
    infm, n = False, 0
    for i, line in enumerate(open(index, encoding="utf-8"), 1):
        s = line.strip()
        if i == 1 and s == "---":
            infm = True; continue
        if infm:
            if s == "---": infm = False
            continue
        if not s or s.startswith("#") or s.startswith("- "):
            continue
        n += 1
        if n <= 3:
            bad.append("index prose  line %-4d               %s: %s" % (i, rel(index), s[:48]))
    if n > 3:
        bad.append("index prose  %5d more non-link lines   %s" % (n - 3, rel(index)))

# 5. new letters only
if "--letters" in sys.argv:
    corr = os.path.normpath(os.path.join(VAULT, "..", "..", "correspondence"))
    for root, dirs, files in os.walk(corr):
        for f in files:
            if not f.endswith(".md"):
                continue
            p = os.path.join(root, f)
            if os.path.getmtime(p) < LETTER_CUTOFF:
                continue
            w = words(p)
            if w > LETTER:
                bad.append("new letter   %5d > %d  %s" % (w, LETTER, os.path.relpath(p, corr)))

for b in bad:
    print(b)
print("%d file(s) over cap" % len(bad))

if "--scope" in sys.argv:
    print()
    print("capped pages outside the tiers the ruling named (%d):" % len(outside))
    for o in outside:
        print("  " + o)

sys.exit(1 if bad else 0)
