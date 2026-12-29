#!/usr/bin/env python3
"""v15.3 (K1): `factory apply kit vN` keeps a record of every install, <tools_dir>/fleet/installs.jsonl: one line per
install, appended only once `kit verify` reads the install back, so a failed or half-done install never shows as
installed. When the file is missing, the first run writes one line from kit_release and applied.json, marked
backfilled. `factory status` prints the installed release and its day from it.

    python3 -m unittest discover -s bin/tests -p 'test_fleetkit_installs.py'
"""
import datetime
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tests/test_bin.py loads this file by its path
import test_fleetkit as T  # noqa: E402

RECORD = "_tools/fleet/installs.jsonl"


class Installs(T.Kit):
    def lines(self):
        try:
            with open(self.P(RECORD)) as h:
                return [json.loads(l) for l in h if l.strip()]
        except FileNotFoundError:
            return []

    def tag_commit(self, release):
        return self.git("rev-parse", "%s^{commit}" % release).strip()[:12]

    def point_releases(self):
        """A factory at v15; the kit has v15.1, v15.2 and v15.3 since, and v16. None has a manifest."""
        for r in ("v2.15.0", "v2.15.1", "v2.15.2", "v2.15.3", "v2.16.0"):
            self.commit(r)
        self.at_release("v2.15.0")

    def note(self, rel, text):
        path = self.P("vault/Decisions/" + rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(text)

    def status(self):
        with open(os.path.join(self.fakes, "tmux"), "w") as h:
            h.write("#!/bin/sh\nexit 1\n")
        os.chmod(os.path.join(self.fakes, "tmux"), 0o755)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        r = subprocess.run([os.path.join(self.kit, "bin", "factory"), "status"], capture_output=True, text=True, env=env,
                           stdin=subprocess.DEVNULL, timeout=60)
        return r.stdout + r.stderr

    # ------------------------------------------------------------------ one line per install, after the read-back
    def test_a_catch_up_across_three_point_releases_writes_one_line(self):
        self.point_releases()
        before = len(self.lines())
        code, out = self.kit_cmd("v2.16.0", "--yes")
        self.assertEqual(code, 0, out)
        got = self.lines()
        self.assertEqual(len(got), max(before, 1) + 1, got)
        last = got[-1]
        self.assertEqual((last["from"], last["release"], last["releases"]), ("v2.15.0", "v2.16.0", ["v2.15.1", "v2.15.2", "v2.15.3", "v2.16.0"]))
        self.assertEqual(last["commit"], self.tag_commit("v2.16.0"))
        self.assertFalse(last.get("backfilled"), last)
        self.assertFalse(last.get("downgrade"), last)
        self.assertRegex(last["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertRegex(last["day"], r"^\d{4}-\d\d-\d\d$")

    def test_an_install_stopped_before_verify_writes_no_line(self):
        code, out = self.kit_cmd("v2.1.0", "--yes")                    # v1 has a manifest: a window opens
        self.assertEqual(code, 0, out)
        self.assertEqual([l["release"] for l in self.lines() if not l.get("backfilled")], [], "no line until verify")
        self.do_the_changes()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        installs = [l for l in self.lines() if not l.get("backfilled")]
        self.assertEqual([(l["from"], l["release"], l["releases"]) for l in installs], [("v2.0.0", "v2.1.0", ["v2.1.0"])])
        code, out = self.kit_cmd("verify")                        # no window, nothing pending: no second line
        self.assertEqual(code, 0, out)
        self.assertEqual(len([l for l in self.lines() if not l.get("backfilled")]), 1)

    def test_a_failed_verify_writes_no_line_and_the_next_good_one_does(self):
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        code, out = self.kit_cmd("verify")                        # the millwright did nothing: the read-back fails
        self.assertNotEqual(code, 0, out)
        self.assertEqual([l for l in self.lines() if not l.get("backfilled")], [])
        self.do_the_changes()
        code, out = self.kit_cmd("verify")                        # the window is closed; the install is still pending
        self.assertEqual(code, 0, out)
        self.assertEqual([l["release"] for l in self.lines() if not l.get("backfilled")], ["v2.1.0"])

    def test_a_failed_install_writes_no_line(self):
        self.do_the_changes()
        open(os.path.join(self.tmp, "sudo-fails"), "w").close()
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertNotEqual(code, 0, out)
        self.assertEqual([l for l in self.lines() if not l.get("backfilled")], [])

    def test_a_downgrade_is_a_line(self):
        self.commit("v2.2.0")
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("v2.2.0", "--yes")[0], 0)
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.assertEqual(self.kit_cmd("forget")[0], 0)        # V20 (K5): the owner takes the way back away
        code, out = self.kit_cmd("v2.1.0", "--yes", "--downgrade")
        self.assertEqual(code, 0, out)
        last = self.lines()[-1]
        self.assertEqual((last["from"], last["release"], last["releases"], last["downgrade"]), ("v2.2.0", "v2.1.0", ["v2.1.0"], True))

    # ------------------------------------------------------------------ the backfill
    def test_the_backfill_marks_its_line_and_takes_the_day_from_the_vault_s_note(self):
        self.point_releases()
        self.at_release("v2.16.0")
        os.makedirs(self.P("_tools/fleet"), exist_ok=True)
        with open(self.P("_tools/fleet/applied.json"), "w") as h:
            json.dump({"release": "v2.16.0", "releases": ["v2.15.1", "v2.15.2", "v2.15.3", "v2.16.0"]}, h)
        self.note("Before phases/D-0042 Factory v2.16.0.md", "# Factory v2.16.0\n\n2026-10-01 factory: v2.16.0 | a toy release | "
                                                          "kind: not mail (kit) | status: in force\n")
        code, out = self.kit_cmd("verify")      # nothing is installed in the toy, so its read-back fails: the backfill
        got = self.lines()                      # does not wait on one
        self.assertEqual(len(got), 1, out)
        self.assertEqual((got[0]["release"], got[0]["releases"], got[0]["backfilled"], got[0]["day"], got[0]["from"]),
                         ("v2.16.0", ["v2.15.1", "v2.15.2", "v2.15.3", "v2.16.0"], True, "2026-10-01", None))
        self.assertEqual(got[0]["dated"], "note")
        code, out = self.kit_cmd("verify")
        self.assertEqual(len(self.lines()), 1, "the backfill runs once")

    def test_the_backfill_with_no_note_is_dated_now(self):
        self.at_release("v2.1.0")
        code, out = self.kit_cmd("verify")
        got = self.lines()
        self.assertEqual(len(got), 1, out)
        self.assertEqual((got[0]["release"], got[0]["releases"], got[0]["backfilled"], got[0]["dated"]),
                         ("v2.1.0", ["v2.1.0"], True, "now"))
        # the review of #22, item 6: the factory's day (the settings' zone, UTC here), never the machine's local date
        self.assertEqual(got[0]["day"], datetime.datetime.now(datetime.timezone.utc).date().isoformat())

    def test_the_first_install_backfills_the_release_it_starts_from(self):
        self.point_releases()
        self.assertEqual(self.kit_cmd("v2.16.0", "--yes")[0], 0)
        got = self.lines()
        self.assertEqual([(l["release"], bool(l.get("backfilled"))) for l in got], [("v2.15.0", True), ("v2.16.0", False)])

    # ------------------------------------------------------------------ factory status
    def test_factory_status_prints_the_installed_release_and_its_day(self):
        self.point_releases()
        self.assertEqual(self.kit_cmd("v2.16.0", "--yes")[0], 0)
        out = self.status()
        day = self.lines()[-1]["day"]
        self.assertIn("installed v2.16.0 on %s" % day, out)
        self.assertIn("kit v2.16.0 · latest v2.16.0 · 0 behind", out)

    def test_a_pending_install_shows_the_release_before_it(self):
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)        # a window open: v1 is not installed yet
        out = self.status()
        self.assertIn("installed v2.0.0 on", out)
        self.assertIn("kit v2.0.0 · latest v2.1.0 · 1 behind", out)


if __name__ == "__main__":
    unittest.main()
