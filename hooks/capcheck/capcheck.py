#!/usr/bin/env python3
"""Fail if any live vault page breaks a size cap. The caps and the exemptions come from the factory's factory.toml
([caps], [layout], [vault]), the vault's layout from the kit (factory_config.VAULT_PAGES and VAULT_FOLDERS); the vault's
pre-commit hook runs this on every commit.

Usage:  python3 capcheck.py [--letters] [--scope] [--config FACTORY_TOML]
Exit 0 = every cap met. Exit 1 = at least one broken; each is printed. Exit 2 = the settings cannot be read.
--letters ALSO checks letters in the mail folder written after caps.letter_cutoff (every letter when no
          cutoff is set); it does not restrict the run to letters.
--scope   prints which capped pages fall outside the vault's layout, so the scope is visible rather than
          assumed.

What counts:
  session-start  the vault's CLAUDE.md and every page in its roots folder        caps.session_start
  combined       each roots page plus caps.combined_extra (what one agent loads)  caps.combined
  spec page      a page in the caps.spec_tier folder: read on demand              caps.spec_page
  live page      every other page not exempt                                     caps.live_page
                 (the rows of Board/Old tags.md, a table the kit reads, are not counted)
  index          vault.index_page holds links and headings only; at most caps.index_prose_max prose lines
  letter         a new letter (with --letters); a change order is not counted   caps.letter
Exempt: top-level folders in caps.exempt_top, folders named in caps.exempt_dirs anywhere.
"""
import datetime
import glob
import os
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import factory_config  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reqform  # noqa: E402


TABLES = (os.path.join("Board", "Old tags.md"),             # v2.0.0 (K5): specreqs.OLD_TAGS
          os.path.join("Board", "Sorted.md"))               # ... (part 6, K4): sorting.PAGE


class Unreadable(Exception):
    """A page that is not a regular file of its own: a FIFO, a device, a link. Named, never followed or waited on."""


def read_text(p):
    """A page's text, read as the vault's notes are (bin/vaultnotes.read_note): never through a link, never waiting on
    a FIFO, a regular file only (the review of #3: a plain open() hung on a FIFO and followed a link out of the vault)."""
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as problem:
        raise Unreadable("cannot be read (%s)" % (problem.strerror or problem))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Unreadable("not a regular file")
        chunks = []
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
    finally:
        os.close(fd)
    return b"".join(chunks).decode("utf-8", "replace")


def words(p):
    return len(read_text(p).split())


def live_pages(vault, exempt_top, exempt_dirs):
    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in exempt_dirs]
        top = os.path.relpath(root, vault).split(os.sep)[0]
        if top in exempt_top:
            dirs[:] = []
            continue
        for f in files:
            if f.endswith(".md"):
                yield os.path.join(root, f)


def cutoff_of(value):
    """caps.letter_cutoff as an epoch, read in local time like a file's mtime; None checks every letter."""
    if not value:
        return None
    return datetime.datetime.fromisoformat(str(value)).timestamp()


def check(config, letters=False, records=None):
    """-> (broken lines, capped pages outside the vault's layout). With records, a list, each broken page is also added
    to it as (its path in the vault, the line), for `factory check vault` (v12)."""
    caps = config.caps
    vault = config.vault_dir
    roots = config.roots
    roots_name = config.layout["roots_dir"]
    rel = lambda p: os.path.relpath(p, vault)  # noqa: E731
    bad, outside = [], []

    def broke(path, line):
        bad.append(line)
        if records is not None:
            records.append((rel(path), line))

    def counted(path, label=None):
        """-> the page's words, or None after naming it unreadable."""
        try:
            return words(path)
        except Unreadable as why:
            broke(path, "unreadable   %s: %s" % (label or rel(path), why))
            return None

    session = [os.path.join(vault, "CLAUDE.md")] + sorted(glob.glob(os.path.join(roots, "*.md")))
    session = [p for p in session if os.path.lexists(p)]
    index_page = config.vault.get("index_page")
    index = os.path.join(vault, index_page) if index_page else None
    tops = {f.split("/")[0] for f in factory_config.VAULT_FOLDERS} | {roots_name}
    in_layout = lambda r: r.split(os.sep)[0] in tops or r in factory_config.VAULT_PAGES  # noqa: E731

    # 1. session-start files
    for p in session:
        w = counted(p)
        if w is not None and w > caps["session_start"]:
            broke(p, "session-start %5d > %d  %s" % (w, caps["session_start"], rel(p)))

    # 2. combined per agent, vault side: each roots page plus the pages every agent also imports
    extras = [os.path.join(vault, e) for e in caps["combined_extra"]]
    extra_w = sum(counted(e) or 0 for e in extras if os.path.lexists(e))
    skip = {"README.md"} | {os.path.basename(e) for e in extras}
    for p in sorted(glob.glob(os.path.join(roots, "*.md"))):
        if os.path.basename(p) in skip:
            continue
        w = counted(p)
        if w is None:
            continue
        w += extra_w
        if w > caps["combined"]:
            broke(p, "combined     %5d > %d  %s + %s" % (w, caps["combined"], rel(p), ", ".join(caps["combined_extra"]) or "nothing"))

    # 3. every other live page
    for p in sorted(live_pages(vault, set(caps["exempt_top"]), set(caps["exempt_dirs"]))):
        if p in session or p == index:
            continue
        w = counted(p)
        if w is None:
            continue
        r = rel(p)
        if r in TABLES:                        # a table of the kit's, a row a pair: only what is written around it counts
            w = sum(len(l.split()) for l in read_text(p).split("\n") if not l.lstrip().startswith("|"))
        is_spec = bool(caps["spec_tier"]) and r.split(os.sep)[0] == caps["spec_tier"]
        cap = caps["spec_page"] if is_spec else caps["live_page"]
        if w > cap:
            broke(p, "%-12s %5d > %d  %s" % ("spec" if is_spec else "live page", w, cap, r))
            if not in_layout(r):
                outside.append(r)

    # 4. the index is a link list and nothing else
    index_lines = None
    if index and os.path.lexists(index):
        try:
            index_lines = read_text(index).splitlines()
        except Unreadable as why:
            broke(index, "unreadable   %s: %s" % (rel(index), why))
    if index_lines is not None:
        limit = caps["index_prose_max"]
        infm, n = False, 0
        for i, line in enumerate(index_lines, 1):
            s = line.strip()
            if i == 1 and s == "---":
                infm = True
                continue
            if infm:
                if s == "---":
                    infm = False
                continue
            if not s or s.startswith("#") or s.startswith("- "):
                continue
            n += 1
            if n <= limit:
                broke(index, "index prose  line %-4d               %s: %s" % (i, rel(index), s[:48]))
        if n > limit:
            broke(index, "index prose  %5d more non-link lines   %s" % (n - limit, rel(index)))

    # 5. new letters only
    if letters:
        corr = config.correspondence
        cutoff = cutoff_of(caps["letter_cutoff"])
        for root, dirs, files in os.walk(corr):
            for f in files:
                if not f.endswith(".md"):
                    continue
                p = os.path.join(root, f)
                if cutoff is not None and os.lstat(p).st_mtime < cutoff:
                    continue
                w = counted(p, os.path.relpath(p, corr))
                if w is not None and w > caps["letter"] and not reqform.is_change_order(read_text(p)):
                    # v19.3 (K6): a change order may run past a letter's cap (method/change-orders.md)
                    bad.append("new letter   %5d > %d  %s" % (w, caps["letter"], os.path.relpath(p, corr)))
    return bad, outside


def main(argv):
    config_path = None
    if "--config" in argv:
        i = argv.index("--config")
        config_path = argv[i + 1] if i + 1 < len(argv) else ""
    try:
        config = factory_config.load(config_path)
        bad, outside = check(config, "--letters" in argv)
    except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
        print("capcheck: cannot read the factory's settings: %s" % problem)
        return 2
    for b in bad:
        print(b)
    print("%d file(s) over cap" % len(bad))
    if "--scope" in argv:
        print()
        print("capped pages outside the vault's layout (%d):" % len(outside))
        for o in outside:
            print("  " + o)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
