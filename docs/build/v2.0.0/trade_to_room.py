#!/usr/bin/env python3
"""trade_to_room.py -- v2.0.0 (part 4, K1): the agent type `trade` becomes `room`, everywhere the kit says it.

    python3 docs/build/v2.0.0/trade_to_room.py          from the checkout's root; says what it changed

A branch cut before this change runs it on itself, commits, and only then merges `v2-dev`: both sides then say the same words. Running it
again changes nothing. What is history is left as it was said: docs/build/ (but factory.toml.md), CHANGELOG.md,
and the fixtures and tests that quote older releases.
"""
import os
import re
import subprocess

LEFT = re.compile(r"(docs/build/(?!factory\.toml\.md$)|CHANGELOG\.md$|bin/tests/fixtures/v|tests/fixtures/v1\d_1_bold\.json$|tests/fixtures/v2_0_0_trade_bold\.json$|tests/test_(v19_7_table|v19_7_step2|v2_0_0_room_rules|upgrades|v19_7_release|v19_changelog|v19_4_release|v19_1_release|v19_2_pages)\.py$|monitor/static/fonts/)")
FIRST = (("a trade, for its own room", "a room, for itself"), ("a trade for its own room", "a room for itself"),
         ("a trade for its room", "a room for itself"), ("a trade asks for its own room", "a room asks for itself"),
         ("its space is in a trade's room", "its space is in a room"))
KEEP = re.compile(r"trademark|trade-?offs?\b", re.I)


def new(text):
    for was, now in FIRST:
        text = text.replace(was, now)
    kept = KEEP.findall(text)
    text = KEEP.sub("\0", text)
    text = text.replace("trade", "room").replace("Trade", "Room").replace("TRADE", "ROOM")
    return re.sub("\0", lambda _: kept.pop(0), text)


def main():
    files = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, check=True).stdout.split("\0")
    changed = 0
    for path in filter(None, files):
        if LEFT.match(path) or os.path.islink(path) or not os.path.isfile(path):
            continue
        with open(path, "rb") as h:
            raw = h.read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if new(text) != text:
            with open(path, "wb") as h:
                h.write(new(text).encode("utf-8"))
            changed += 1
        if new(path) != path:
            os.makedirs(os.path.dirname(new(path)), exist_ok=True)
            subprocess.run(["git", "mv", path, new(path)], check=True)
    print("%d files changed" % changed)


if __name__ == "__main__":
    main()
