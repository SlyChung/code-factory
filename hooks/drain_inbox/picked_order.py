#!/usr/bin/env python3
"""picked_order.py <vault> <agent> [<mail folder>] -- v19.2 (K1): prints the work order the agent has picked on the board's
record, if any (a merge order with `merge` and its commit after its id); prints nothing when it has none or the vault has no record. Reads the record's order files only
(standard library); never writes. The Stop hook asks it before it looks at mail.

The fifth review of #44: a mail or issue order whose letter has left the top of its mailbox is finished (filing the
letter ends it; the kit closes it on its next pass, theloop.closing), so it is not printed."""
import json
import os
import sys


def filed(o, mail):
    letter = o.get("letter")
    if not mail or o.get("kind") not in ("mail", "issue") or not isinstance(letter, str) or not letter:
        return False
    return not os.path.exists(os.path.join(mail, letter))


def picked(vault, agent, mail=None):
    top = os.path.join(vault, "Board", "record", "orders")
    if not os.path.isfile(os.path.join(vault, "Board", "record", "board.json")) or not os.path.isdir(top):
        return None
    found = []
    for name in sorted(os.listdir(top)):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(top, name), encoding="utf-8") as h:
                o = json.load(h)
        except (OSError, ValueError):
            continue
        if isinstance(o, dict) and o.get("agent") == agent and o.get("status") == "picked" \
                and not filed(o, mail):
            found.append(o)
    return found[0] if found else None


def line(o):
    """`<id>`, or `<id> merge <commit>` for a merge order, whose ending is `factory board checked` (the review of #46),
    or `<id> phase` for a phase's check (v22.3), which `factory board check end` ends."""
    commit = o.get("commit")
    if o.get("kind") == "merge" and isinstance(commit, str) and commit.isalnum():
        return "%s merge %s" % (o.get("id"), commit)
    if o.get("kind") == "phase":
        return "%s phase" % o.get("id")
    return str(o.get("id"))


if __name__ == "__main__":
    got = picked(*sys.argv[1:4]) if len(sys.argv) in (3, 4) else None
    if got:
        print(line(got))
