#!/usr/bin/env python3
"""The board sample's two documents, as the collector would serve them (v11).

Copies samples/fleet-monitor-board/ into a temp dir, runs the real board source (collector/board_source.py) over it at
the sample's moment (Fri 30 Oct 2026 12:00, UTC-4) with the toy factory's settings, and returns GET /api/board and GET
/api/roadmap, and the board of a variant whose phase is ready for review. With --write it saves them as sample-board.json,
sample-roadmap.json and sample-board-signoff.json beside the sample, which the page's
tests and tools/serve_sample.py read; tests/test_board_source.py checks the saved files are what this builds.

    python3 tools/board_sample.py [--write]
"""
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
FILES = ("sample-board.json", "sample-roadmap.json", "sample-board-signoff.json")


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
        if 'goal: "[[clock-g2]]"' in text:
            with open(path, "w") as h:
                h.write(re.sub(r"(?m)^state: .*$", "state: done", text))
    goal = os.path.join(vault, "Board", "Goals", "clock-g2.md")
    with open(goal) as h:
        text = h.read()
    with open(goal, "w") as h:
        h.write(text.replace("state: working", "state: ready for review"))
    with open(os.path.join(vault, "Conformance", "clock-g2.md"), "w") as h:
        h.write('---\ntype: conformance\ntask: "[[clock-g2]]"\naccepted: 0b1c2d3\ntags: [conformance]\n---\n\n# clock-g2\n\n'
                "| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n"
                "| clock-g2-r1 | tests/test_system.py::test_no_job_outside_the_clock | passing | 0b1c2d3 |\n")
    with open(os.path.join(root, "correspondence", "amelia", "2026-10-29-vault-clock-g2-ready-for-sign-off.md"), "w") as h:
        h.write("**From:** vault\n**To:** amelia\n**Date:** 2026-10-29\n**Subject:** clock-g2 is ready for your sign-off\n"
                "**Asking for:** a decision: sign the phase off\n\nAn invented letter for the toy factory's board sample.\n")


def build():
    """-> (board, roadmap, the board of the sign-off variant) for the sample."""
    board, roadmap = build_one()
    signoff, _ = build_one(ready_for_review)
    return board, roadmap, signoff


def build_one(change=None):
    """-> (board, roadmap) for the sample, after change(root) when given."""
    previous = factory_site.SITE
    factory_site.use(_samples.toy_site())
    root = os.path.realpath(tempfile.mkdtemp(prefix="board-sample-"))
    try:
        for part in ("vault", "correspondence"):
            shutil.copytree(os.path.join(SAMPLE, part), os.path.join(root, part))
        for top, _, files in os.walk(os.path.join(root, "correspondence", "runs")):
            for f in files:
                path = os.path.join(top, f)
                with open(path) as h:
                    text = h.read()
                with open(path, "w") as h:
                    h.write(text.replace("@ROOT@", root))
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
        (c1, board), (c2, roadmap) = src.board_doc(), src.roadmap_doc()
        assert c1 == c2 == 200, (board, roadmap)
        return board, roadmap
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
        sys.stdout.write(dump(dict(zip(("board", "roadmap", "signoff"), docs))))


if __name__ == "__main__":
    main(sys.argv[1:])
