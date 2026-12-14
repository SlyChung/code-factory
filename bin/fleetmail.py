#!/usr/bin/env python3
"""fleetmail.py -- `factory mail sweep` (v17.1, K4): the owner's command that files finished letters.

    factory mail sweep [--apply] [--days N]
    factory mail sweep --old-names [--apply]

v17.3 (K4): with --old-names it moves, instead, each letter at the top of a folder that is an agent's old name (its
aliases, the millwright's stem) into the top of the mailbox to use, same file name, never over a letter already there;
each move one record line, rule `old-name`, {t, mailbox, letter, rule, from}. The letter then waits as any letter does
(the watcher's first-run cutoff spares it). A dry run unless --apply.

Moves, in each mailbox, the letters at its top that are finished into its handled/: one about a closed task (the board
says done or accomplished: bin/mailclosed.py, the test the drain hook and the monitor use), and a notice (it asks
for nothing) older than --days (7). A dry run unless --apply. Each move is one line of
<tools_dir>/fleet/mail-sweeps.jsonl: {t, mailbox, letter, rule}, never a body, so a move can be found and undone.

It never moves a letter about an open task, anything in the owner's mailbox, `issues` (the millwright's: its letters
are the kit's defects, v17.4), the run queue, the broadcast folder or a retired mailbox, a package folder (a folder
named like a letter, or holding a README.md) or the cover letter beside it, or onto a letter already filed under the
same name. Anything else at a mailbox's top that is not
a letter (a `.pytest_cache/`, a stray file) is reported and left as it is.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import mailclosed  # noqa: E402

USAGE = ("usage: factory mail sweep [--apply] [--days N] | factory mail sweep --old-names [--apply]   (a dry run unless "
         "--apply; --days: notices older than N, 7; --old-names: deliver what sits in an old name's folder)")
DAYS = 7
ISSUES = "issues"


def lib():
    import fleetlib
    return fleetlib


def mailboxes(config):
    """The mailboxes the sweep reads: every folder at the mail folder's top but the owner's, issues, the run queue, the
    broadcast folder, the retired mailboxes and any hidden one. Sorted."""
    skip = {config.owner_mailbox, ISSUES, config.layout["runs"], config.layout["broadcast"], config.layout["frozen"],
            config.layout["handled"]}
    try:
        names = sorted(os.listdir(config.correspondence))
    except OSError:
        return []
    return [n for n in names if not n.startswith(".") and n not in skip
            and os.path.isdir(os.path.join(config.correspondence, n))
            and not os.path.islink(os.path.join(config.correspondence, n))]


def strays(folder, handled):
    """What sits at a mailbox's top that is neither a letter, its handled/, nor a package folder."""
    out = []
    try:
        entries = sorted(os.scandir(folder), key=lambda e: e.name)
    except OSError:
        return out
    for e in entries:
        if e.name == handled:
            continue
        if e.is_dir(follow_symlinks=False):
            if not e.name.startswith(".") and (os.path.isfile(os.path.join(e.path, "README.md"))
                                               or mailclosed.is_package(e.name)):
                continue                                            # a package folder: by its name (the protocol's)
            out.append(e.name + "/")
        elif not (e.name.endswith(".md") and e.is_file(follow_symlinks=False)) or e.name.startswith("."):
            out.append(e.name)
    return out


def record_path(config):
    return os.path.join(config.at_root(config.layout["tools_dir"]), "fleet", "mail-sweeps.jsonl")


RETIRED_SWEEP = "factory mail sweep --old-names --apply"


def retired_waiting(config):
    """The first-day faults brief (K8): each retired agent's letters at the top of its mailbox, which nothing reads;
    `factory mail sweep --old-names --apply` files them to the vault. -> [(stem, type, mailbox, count)]."""
    out = []
    for stem, a in sorted((getattr(config, "retired", None) or {}).items()):
        box = a.get("mailbox") or stem
        folder = os.path.join(config.correspondence, box)
        try:
            names = os.listdir(folder)
        except OSError:
            names = []
        n = sum(1 for name in names if name.endswith(".md") and not name.startswith(".")
                and os.path.isfile(os.path.join(folder, name)) and not os.path.islink(os.path.join(folder, name)))
        out.append((stem, a.get("type"), box, n))
    return out


def letters_words(n):
    return "%d letter%s" % (n, "" if n == 1 else "s")


def deliver_old_names(config, apply=False):
    """v17.3 (K4): the letters at the top of each old name's folder, moved into the mailbox to use. -> the lines."""
    lines = ["factory mail sweep --old-names: %s; letters in a folder that is an agent's old name"
             % ("moving them" if apply else "a dry run, nothing is moved (add --apply)")]
    records, moved = [], 0
    for old, box in sorted(config.old_names().items()):
        folder = os.path.join(config.correspondence, old)
        if os.path.islink(folder) or not os.path.isdir(folder):
            continue
        for name, path in mailclosed.letters(folder):
            dest = os.path.join(config.correspondence, box, name)
            if os.path.lexists(dest):
                lines.append("  %s -> %s: left: %s/ already holds %s" % (old, box, box, name))
                continue
            lines.append("  %s -> %s: %s" % (old, box, name))
            if apply:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                try:
                    os.link(path, dest)                 # never over one: link fails if the name is taken
                except FileExistsError:
                    lines.append("  %s -> %s: left: %s/ already holds %s" % (old, box, box, name))
                    continue
                os.remove(path)
                records.append({"t": int(time.time()), "mailbox": box, "letter": name, "rule": "old-name", "from": old})
            moved += 1
    write_records(config, records)
    lines.append("Nothing to move." if not moved else "%d letter%s %s." % (
        moved, "" if moved == 1 else "s", "moved" if apply else "to move: read them, then factory mail sweep --old-names --apply"))
    return lines


def write_records(config, records):
    if records:
        path = record_path(config)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as h:
            for r in records:
                h.write(json.dumps(r, sort_keys=True) + "\n")


def sweep(config, apply=False, days=DAYS, now=None, old_names=False):
    """-> the lines to print. Moves only with apply. old_names: v17.3 (K4), the old names' letters instead."""
    if old_names:
        return deliver_old_names(config, apply)
    now = time.time() if now is None else now
    brd = mailclosed.board(config.vault_dir)
    prefix = config.mail.get("wo_prefix", "WO")
    handled = config.layout["handled"]
    lines = ["factory mail sweep: %s; letters about a closed task, and notices older than %g days"
             % ("moving them" if apply else "a dry run, nothing is moved (add --apply)", days)]
    moved, boxes, records = 0, set(), []
    for box in mailboxes(config):
        folder = os.path.join(config.correspondence, box)
        for name, path in mailclosed.letters(folder):
            if mailclosed.has_package(folder, name):
                continue                      # a cover letter stays beside its package (the review of #22, item 4)
            got = mailclosed.finished(path, brd, prefix, days * 86400.0, now)
            if not got:
                continue
            rule, why = got
            dest = os.path.join(folder, handled, name)
            if os.path.lexists(dest):
                lines.append("  %s: left: %s/ already holds %s" % (box, handled, name))
                continue
            lines.append("  %s: %s  %s" % (box, name, ("about a closed task: " if rule == "closed task" else "a notice: ") + why))
            if apply:
                os.makedirs(os.path.join(folder, handled), exist_ok=True)
                if os.path.lexists(dest):
                    continue
                os.rename(path, dest)
                records.append({"t": int(time.time()), "mailbox": box, "letter": name, "rule": rule})
            moved += 1
            boxes.add(box)
        for stray in strays(folder, handled):
            lines.append("  %s: not a letter, left as it is: %s" % (box, stray))
    write_records(config, records)
    if not moved:
        lines.append("Nothing to move.")
    else:
        lines.append("%d letter%s %s in %d mailbox%s." % (moved, "" if moved == 1 else "s",
                                                          "moved" if apply else "to move", len(boxes),
                                                          "" if len(boxes) == 1 else "es")
                     + ("" if apply else " Read them, then: factory mail sweep --apply"))
    return lines


def parse(argv):
    """-> (apply, days, old_names) from `sweep ...`; refuses anything else."""
    if argv[:1] != ["sweep"]:
        lib().refuse(USAGE)
    apply, days, old, rest = False, DAYS, False, list(argv[1:])
    while rest:
        a = rest.pop(0)
        if a == "--apply":
            apply = True
        elif a == "--old-names":
            old = True
        elif a == "--days" and rest:
            try:
                days = float(rest.pop(0))
            except ValueError:
                lib().refuse(USAGE)
            if days < 0:
                lib().refuse(USAGE)
        else:
            lib().refuse(USAGE)
    return apply, days, old


def mail_body(argv, ctx):
    apply, days, old = parse(argv)
    for line in sweep(lib().config(), apply=apply, days=days, old_names=old):
        print(line)
