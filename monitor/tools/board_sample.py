#!/usr/bin/env python3
"""The board sample's two documents, as the collector would serve them (v11).

Copies samples/fleet-monitor-board/ into a temp dir, runs the real board source (collector/board_source.py) over it at
the sample's moment (Fri 30 Oct 2026 12:00, UTC-4) with the toy factory's settings, and returns GET /api/board and GET
/api/roadmap. With --write it saves them as sample-board.json and sample-roadmap.json beside the sample, which the page's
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
FILES = ("sample-board.json", "sample-roadmap.json")


def build():
    """-> (board, roadmap) for the sample."""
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
    board, roadmap = build()
    if "--write" in argv:
        for name, doc in zip(FILES, (board, roadmap)):
            with open(os.path.join(SAMPLE, name), "w") as h:
                h.write(dump(doc))
        print("wrote %s" % ", ".join(FILES))
    else:
        sys.stdout.write(dump({"board": board, "roadmap": roadmap}))


if __name__ == "__main__":
    main(sys.argv[1:])
