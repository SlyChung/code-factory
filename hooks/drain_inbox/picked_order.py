#!/usr/bin/env python3
"""picked_order.py <vault> <agent> -- v19.2 (K1): prints the work order the agent has picked on the board's record, if
any; prints nothing when it has none or the vault has no record. Reads the record's order files only (standard
library); never writes. The Stop hook asks it before it looks at mail."""
import json
import os
import sys


def picked(vault, agent):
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
        if isinstance(o, dict) and o.get("agent") == agent and o.get("status") == "picked":
            found.append(str(o.get("id")))
    return found[0] if found else None


if __name__ == "__main__":
    got = picked(sys.argv[1], sys.argv[2]) if len(sys.argv) == 3 else None
    if got:
        print(got)
