#!/usr/bin/env python3
"""The review of #40, item 9: what one figures poll costs on a factory-sized sample. Not a test (its numbers are the
machine's): it builds a toy factory in a temp folder with thousands of letters, a 3 MB poke log and a read log, starts
the real collector with [mcp] on, waits for figures.json and prints each source's seconds (`took`) over a few polls.

    python3 tests/figures_cost.py [--letters 4000] [--poke-mb 3] [--polls 3]

from monitor/. Every value is invented; nothing outside the temp folder is read or written.
"""
import argparse
import glob
import json
import os
import random
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _collector_support as support  # noqa: E402
import _samples  # noqa: E402

COLLECTOR_PY = os.path.join(support.REPO, "collector", "collector.py")
BOXES = [stem for stem, _, _ in _samples.TOY_ROSTER] + [_samples.TOY_OWNER] + list(_samples.TOY_SESSIONS)
T0 = support.epoch(2026, 10, 1)


def build(t, letters, poke_mb):
    rng = random.Random(7)
    corr = os.path.join(t.root, "correspondence")
    names = []
    for i in range(letters):
        box, sender = rng.choice(BOXES), rng.choice(BOXES)
        handled = rng.random() < 0.9
        when = T0 + i * 600
        stamp = time.strftime("%Y-%m-%d", time.gmtime(when))
        name = "%s-%s-letter-%05d.md" % (stamp, sender, i)
        folder = os.path.join(corr, box, "handled") if handled else os.path.join(corr, box)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name)
        with open(path, "w", encoding="utf-8") as h:
            h.write("**From:** %s\n**To:** %s\n**Date:** %s\n**Subject:** Letter %d\n**Asking for:** a reply\n\n%s\n"
                    % (sender, box, time.strftime("%Y-%m-%d %H:%M", time.gmtime(when)), i, "Body line.\n" * 20))
        os.utime(path, (when, when))
        names.append((box, name, when))
    for box in BOXES:
        os.makedirs(os.path.join(corr, box, "handled"), exist_ok=True)
    os.makedirs(os.path.join(t.root, "vault", "Board", "Tasks"), exist_ok=True)
    watch = os.path.join(t.root, "_tools", "watch")
    os.makedirs(watch, exist_ok=True)
    with open(os.path.join(watch, "pokes.jsonl"), "w") as h:
        size, n = 0, 0
        while size < poke_mb * 1024 * 1024:
            box, name, when = names[n % len(names)]
            line = json.dumps({"kind": "poke", "agent": box, "letter": name, "t": when + 60 + n}) + "\n"
            h.write(line)
            size, n = size + len(line), n + 1
    with open(os.path.join(watch, "reads.jsonl"), "w") as h:
        for box, name, when in names:
            h.write(json.dumps({"agent": box, "letter": name,
                                "first_read": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when + 300))}) + "\n")
    return corr


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--letters", type=int, default=4000)
    ap.add_argument("--poke-mb", type=float, default=3.0)
    ap.add_argument("--polls", type=int, default=3)
    args = ap.parse_args(argv)
    t = support.Tree()
    p = None
    try:
        t.write_meter()
        corr = build(t, args.letters, args.poke_mb)
        toml = t.factory_toml(extra="\n[mcp]\nenabled = true\n")
        hist = os.path.join(t.root, "state", "history.sqlite3")
        cmd = [sys.executable, COLLECTOR_PY, "--port", "0", "--config", toml, "--meter", t.meter, "--status-cmd",
               t.status, "--socket", t.sock, "--correspondence", corr, "--history-db", hist, "--poll-interval", "2"]
        p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, cwd=t.root)
        seen, deadline = [], time.time() + 60 + 30 * args.polls
        while len(seen) < args.polls and time.time() < deadline and p.poll() is None:
            for path in glob.glob(os.path.join(t.root, "**", "figures.json"), recursive=True):
                try:
                    with open(path) as h:
                        doc = json.load(h)
                except (OSError, ValueError):
                    continue
                if doc.get("taken") not in [d["taken"] for d in seen]:
                    seen.append(doc)
            time.sleep(0.2)
        size = os.path.getsize(os.path.join(t.root, "_tools", "watch", "pokes.jsonl"))
        print("sample: %d letters in %d mailboxes, poke log %.1f MB" % (args.letters, len(BOXES), size / 2 ** 20))
        if not seen:
            print("no figures written; the collector said:")
            p.send_signal(signal.SIGTERM)
            print(p.communicate(timeout=15)[1][-2000:])
            return 1
        for i, doc in enumerate(seen):
            took = doc.get("took") or {}
            print("poll %d: all %.3f s  (%s)" % (i + 1, took.get("all", -1), ", ".join(
                "%s %.3f" % kv for kv in sorted(took.items(), key=lambda kv: -kv[1]) if kv[0] != "all")))
        return 0
    finally:
        if p is not None and p.poll() is None:
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(timeout=15)
            except subprocess.TimeoutExpired:
                p.kill()
        t.close()


if __name__ == "__main__":
    sys.exit(main())
