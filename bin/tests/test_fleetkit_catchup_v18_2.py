#!/usr/bin/env python3
"""The review of #35 (item 9): placement through an install. v18's catch-up toy (test_fleetkit_catchup_v18.py), with
work orders in flight when the kit takes over: one filed in a trade's mailbox with nothing back yet (placed at
`tests out`), one whose done letter came before the typed lines (left for the orchestrator to place). Through
`factory apply kit`:

  - the plan lists both, and nothing is placed until the install runs;
  - the orders are placed before the release line: an install that cannot place them stops with factory.toml's
    kit_release unchanged, and the next run does it whole (each vault letter once).

    python3 -m unittest discover -s bin/tests -p 'test_fleetkit_catchup_v18_2.py'
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tests/test_bin.py loads this file by its path
import test_fleetkit_catchup_v18 as V18  # noqa: E402

A, C = ("wo%d" % n for n in (31, 32))
ORDER_A, ORDER_C = "p1-t2-%s-work" % A, "p1-t4-%s-work" % C      # their full names, as the install gives them


class InFlight(V18.CatchUpV18):
    def setUp(self):
        super().setUp()
        for box in ("builders", "conductor", "conductor/handled"):
            os.makedirs(self.P("correspondence/" + box), exist_ok=True)
        self.letter("builders", "2026-11-20-conductor-%s-the-store.md" % A,
                    [("From", "conductor"), ("To", "builders"), ("Asking for", "a work package: the tests stage"),
                     ("Task", "p1-t2-builders")])
        self.letter("builders", "2026-11-20-conductor-%s-the-till.md" % C,
                    [("From", "conductor"), ("To", "builders"), ("Asking for", "a work package: the tests stage"),
                     ("Task", "p1-t4-builders")])
        self.letter("conductor/handled", "2026-11-21-builders-%s-done.md" % C,
                    [("From", "builders"), ("To", "conductor"), ("Asking for", "awareness, no action")], "Tests in.\n")

    def letter(self, box, name, header, body=""):
        with open(self.P("correspondence/%s/%s" % (box, name)), "w") as h:
            h.write("".join("**%s:** %s\n" % kv for kv in header) + "\n" + body)

    def floor_record(self):
        try:
            with open(self.P("_tools/floor/orders.json")) as h:
                found = {n: o["stage"] for n, o in json.load(h)["orders"].items()}
        except (OSError, ValueError):
            return None
        record = os.path.join(self.P("vault"), "Board", "record", "orders")    # v19.1: converted, the board's record
        for name in sorted(os.listdir(record)) if os.path.isdir(record) else []:
            with open(os.path.join(record, name)) as h:
                o = json.load(h)
            found[o["id"]] = o["stage"]
        return found

    def vault_letters(self):
        box = self.P("correspondence/keeper")
        names = sorted(os.listdir(box)) if os.path.isdir(box) else []
        return [n for n in names if "-factory-upgrade-" in n]          # one per release in the walk

    def test_the_plan_lists_them_and_the_install_places_them(self):
        code, out = self.kit_cmd("v2.18.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("work orders in flight: %s at tests out" % ORDER_A, out)
        self.assertRegex(out, r"(?m)^  %s \(.*\): no stage the kit can read .*opens it on" % ORDER_C)
        self.assertEqual(self.floor_record(), {ORDER_A: "tests out", ORDER_C: "unplaced"})
        self.assertEqual(self.release(), "v2.18.0")

    def test_an_install_that_cannot_place_them_stops_before_the_release_line_and_runs_again_whole(self):
        os.makedirs(self.P("_tools"), exist_ok=True)
        with open(self.P("_tools/floor"), "w") as h:          # where the record goes, taken by a file: placing fails
            h.write("not a folder\n")
        code, out = self.kit_cmd("v2.18.0", "--yes")
        self.assertNotEqual(code, 0, out)
        self.assertIn("placing the work orders in flight failed", out)
        self.assertIn("run kit v2.18.0 again", out)
        self.assertEqual(self.release(), "v2.17.0", "the release line is not written")
        self.assertFalse(os.path.exists(self.P("_tools/fleet/applied.json")), "no install pending a read-back")
        sent = self.vault_letters()
        self.assertTrue(sent, "the walk's letters went before the stop")

        os.remove(self.P("_tools/floor"))
        code, out = self.kit_cmd("v2.18.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.release(), "v2.18.0")
        self.assertEqual(self.floor_record(), {ORDER_A: "tests out", ORDER_C: "unplaced"})
        self.assertEqual(self.vault_letters(), sent, "each vault letter once: the run continued, it did not resend")


for _name in dir(V18.CatchUpV18):     # v18's own tests run once, in their own file
    if _name.startswith("test_"):
        setattr(InFlight, _name, None)


if __name__ == "__main__":
    unittest.main()
