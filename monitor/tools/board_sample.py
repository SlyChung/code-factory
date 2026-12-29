#!/usr/bin/env python3
"""The board sample's two documents, as the collector would serve them (v11).

Copies samples/fleet-monitor-board/ into a temp dir, runs the real board source (collector/board_source.py) over it at
the sample's moment (Fri 30 Oct 2026 12:00, UTC-4) with the toy factory's settings, and returns GET /api/board and GET
/api/roadmap, and the board of a variant whose phase is ready for review. With --write it saves them as sample-board.json,
sample-roadmap.json and sample-board-signoff.json beside the sample, which the page's
tests and tools/serve_sample.py read; tests/test_board_source.py checks the saved files are what this builds.

    python3 tools/board_sample.py [--write]
"""
import copy
import datetime
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.realpath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(REPO, "collector"))
sys.path.insert(0, os.path.join(REPO, "tests"))

import _samples  # noqa: E402
import board_source  # noqa: E402
import factory_site  # noqa: E402
import letters_source  # noqa: E402

TZ = datetime.timezone(datetime.timedelta(hours=-4))
NOON = datetime.datetime(2026, 10, 30, 12, 0, tzinfo=TZ).timestamp()
SAMPLE = os.path.join(_samples.SAMPLES, "fleet-monitor-board")
CREW = {"store": "pipeworks", "clock": "pipeworks", "ledger": "parcels"}
FILES = ("sample-board.json", "sample-roadmap.json", "sample-board-signoff.json", "sample-design.json")


def ready_for_review(root):
    """The sign-off variant (review of #2, item 7): the phase's tasks done, the phase ready for review, the inspector's
    note for the goal's own requirement, and the vault's letter to the owner asking for the sign-off."""
    import re
    vault = os.path.join(root, "vault")
    tasks = os.path.join(vault, "Board", "Tasks")
    for name in os.listdir(tasks):
        path = os.path.join(tasks, name)
        with open(path) as h:
            text = h.read()
        if 'goal: "[[p1-clock2]]"' in text:
            with open(path, "w") as h:
                h.write(re.sub(r"(?m)^state: .*$", "state: done", text))
    goal = os.path.join(vault, "Board", "Goals", "p1-clock2.md")
    with open(goal) as h:
        text = h.read()
    with open(goal, "w") as h:
        h.write(text.replace("state: working", "state: ready for review"))
    with open(os.path.join(vault, "Conformance", "p1-clock2.md"), "w") as h:
        h.write('---\ntype: conformance\ntask: "[[p1-clock2]]"\naccepted: 0b1c2d3\ntags: [conformance]\n---\n\n# p1-clock2\n\n'
                "| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n"
                "| p1-clock2-r1 | tests/test_system.py::test_no_job_outside_the_clock | passing | 0b1c2d3 |\n")
    with open(os.path.join(root, "correspondence", "amelia", "2026-10-29-vault-p1-clock2-ready-for-sign-off.md"), "w") as h:
        h.write("**From:** vault\n**To:** amelia\n**Date:** 2026-10-29\n**Subject:** p1-clock2 is ready for your sign-off\n"
                "**Asking for:** a decision: sign the phase off\n\nAn invented letter for the toy factory's board sample.\n")


GAPS = (   # v17.2 (K3): invented gap notes for the Design sample: (goal, title, found, kind, day, settled, links)
    ("p1-clock1", "Which clock does the store read", "build", "silent", "2026-09-08", True, ""),
    ("p1-clock1", "Two answers for a missed tick", "build", "contradiction", "2026-09-12", True, ""),
    ("p1-clock1", "The tick event nobody raises", "build", "interface", "2026-09-15", True, ""),
    ("p1-clock1", "When a tick arrives late", "build", "silent", "2026-09-19", True, ""),
    ("p1-clock1", "The clock's zone", "review", "silent", "2026-08-28", True, ""),
    ("p1-clock2", "What the store keeps of a tick", "review", "silent", "2026-10-01", True, ""),
    ("p1-clock2", "The ledger's lag", "review", "untestable", "2026-10-02", True, ""),
    ("p1-clock2", "A commit that fails halfway", "build", "silent", "2026-10-20", False, "[[p1-t5-builders]]"),
    ("p1-clock2", "The ledger key", "build", "prerequisite", "2026-10-27", False, "[[p1-t9-builders]]"),
    ("p1-clock3", "Balancing across a month's end", "review", "silent", "2026-10-28", False, ""))


def with_gaps(root):
    """The sample with GAPS filed as question notes (dated by their files' times), p1-clock2's and p1-clock3's reviews."""
    import datetime
    for goal, title, found, kind, day, settled, links in GAPS:
        folder = os.path.join(root, "vault", "Questions", goal)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, title + ".md")
        with open(path, "w") as h:
            h.write("---\ntype: question\nfound: %s\nkind: %s\ntags: [question]\n---\n\n# %s\n\nInvented. %s\n%s"
                    % (found, kind, title, links, "\nsettled:: [[D-0002 Ticks Are UTC]]\n" if settled else ""))
        t = datetime.datetime.fromisoformat(day + "T12:00:00").replace(tzinfo=TZ).timestamp()
        os.utime(path, (t, t))
    os.makedirs(os.path.join(root, "vault", "Design"), exist_ok=True)
    for goal, text in (("p1-clock2", "# p1-clock2 readiness review\n\n- [x] [[The Ledger#^ledger-post]] ready\n\n## Gap hunt\n\n"
                        "Steps 1 to 8. Found: silent 1 \u00b7 untestable 1.\n\n## Misses\n"),
                       ("p1-clock3", "# p1-clock3 readiness review\n\n- [ ] [[The Ledger#^ledger-balance]] the month's end\n")):
        with open(os.path.join(root, "vault", "Design", goal + " readiness review.md"), "w") as h:
            h.write(text)


def build():
    """-> (board, roadmap, the board of the sign-off variant, the Design document of the gaps variant) for the sample."""
    board, roadmap, _ = build_one()
    signoff, _, _ = build_one(ready_for_review)
    _, _, design = build_one(with_gaps)
    return board, roadmap, signoff, design


def build_one(change=None):
    """-> (board, roadmap, design) for the sample, after change(root) when given."""
    previous = factory_site.SITE
    root = os.path.realpath(tempfile.mkdtemp(prefix="board-sample-"))
    toy = copy.copy(_samples.toy_site())
    toy.floor = os.path.join(root, "floor")      # the review of #35 (item 10): each order's stage, from a SYNTHETIC record
    factory_site.use(toy)
    try:
        for part in ("vault", "correspondence", "floor"):
            shutil.copytree(os.path.join(SAMPLE, part), os.path.join(root, part))
        for top, _, files in os.walk(os.path.join(root, "correspondence", "runs")):
            for f in files:
                path = os.path.join(top, f)
                with open(path) as h:
                    text = h.read()
                with open(path, "w") as h:
                    h.write(text.replace("@ROOT@", root))
                # v17.11 (K7): a fixed time from the file's dated name (the request at 09:00, its verdict at 10:00), so
                # the documents built from it do not depend on when the files were copied
                day = datetime.datetime.strptime(f[:10], "%Y-%m-%d").replace(hour=10 if f.endswith(".verdict.md") else 9, tzinfo=TZ)
                os.utime(path, (day.timestamp(), day.timestamp()))
        if change is not None:
            change(root)
        toml = os.path.join(root, "factory.toml")
        with open(toml, "w") as h:
            h.write(_samples.toy_factory_toml(root))
        config = factory_site.load_config(toml)
        clock = lambda: NOON  # noqa: E731
        src = board_source.BoardSource(os.path.join(root, "vault"), TZ, queue=os.path.join(root, "correspondence", "runs"),
                                       config=config, crew=CREW, clock=clock, cache_seconds=0)
        letters = letters_source.LettersSource(os.path.join(root, "correspondence"), TZ, clock=clock)
        src.inputs = lambda: (letters.scan()["verdicts"], [], [])
        (c1, board), (c2, roadmap), (c3, design) = src.board_doc(), src.roadmap_doc(), src.design_doc()
        assert c1 == c2 == c3 == 200, (board, roadmap)
        return board, roadmap, design
    finally:
        shutil.rmtree(root, ignore_errors=True)
        factory_site.use(previous)


def dump(doc):
    return json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=True) + "\n"


def main(argv):
    docs = build()
    if "--write" in argv:
        for name, doc in zip(FILES, docs):
            with open(os.path.join(SAMPLE, name), "w") as h:
                h.write(dump(doc))
        print("wrote %s" % ", ".join(FILES))
    else:
        sys.stdout.write(dump(dict(zip(("board", "roadmap", "signoff", "design"), docs))))


if __name__ == "__main__":
    main(sys.argv[1:])
