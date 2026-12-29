#!/usr/bin/env python3
"""v17.7 (K7): the whole channel on the toy factory, end to end, with invented names.

  1. a marked table on a spec page, committed
  2. `make` into an unsent package; the cover letter written
  3. `install` into the trade's repository; `check` exits 0, all three answers yes
  4. the fence refuses an edit of the installed file
  5. the table changes and is committed; the vault check fails until a task names the mark
  6. `make` again gives another source_digest; `install` replaces the file; `check` exits 0
  7. `check` on a kept copy of the first file still exits 0 and reports "not current"

    python3 -m unittest discover -s bin/tests -p 'test_v17_7_channel.py'
"""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v17_7_check as C  # noqa: E402
import test_v17_7_make as M  # noqa: E402

FENCE = os.path.join(M.KIT, "hooks", "write_fence", "hook.py")


class Channel(C.CheckFixture):
    def fence(self, tool_input, tool="Edit"):
        meter = os.path.join(self.root, "_tools", "usage", "meter.json")
        os.makedirs(os.path.dirname(meter), exist_ok=True)
        import time
        with open(meter, "w") as h:       # the usage gate reads 10%: writes are judged on their lanes
            json.dump({"used_percentage": 10, "resets_at": time.time() + 86400, "observed_at": time.time() - 30}, h)
        payload = {"tool_name": tool, "tool_input": tool_input, "cwd": self.repo}
        r = subprocess.run([sys.executable, FENCE, "--agent", "builders", "--config", self.toml,
                            "--tmp-dir", os.path.join(self.tmp, "tmp")], input=json.dumps(payload), capture_output=True,
                           text=True, env=dict(os.environ, HOME=self.tmp), timeout=60)
        return r.returncode, r.stderr

    def vault_check(self):
        import fleetcheck
        return [f for f in fleetcheck.check_vault(self.config()) if f["rule"] in ("spec.stale", "board.tables")]

    def test_the_whole_channel(self):
        # 1, 2: the setUp committed the marked table, made the file into an unsent package and wrote its cover letter
        first = json.load(open(self.src))
        # 3
        code, out = self.install()
        self.assertEqual(code, 0, out)
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertEqual([l.split(":")[0] + ": " + l.split(": ")[1].split(":")[0] for l in out.strip().split("\n")],
                         ["untouched: yes", "from the spec: yes", "current: yes", "installed: yes"])
        # the review of #28: the same file copied into the repository by hand is not installed, and check says so
        by_hand = os.path.join(self.repo, "src", "by-hand.json")
        shutil.copyfile(self.src, by_hand)
        code, out = self.check(by_hand)
        self.assertEqual(code, 1, out)
        self.assertIn("installed: no", out)
        os.remove(by_hand)
        kept = os.path.join(self.tmp, "kept-names.json")
        shutil.copyfile(self.dest, kept)
        # 4
        code, err = self.fence({"file_path": self.dest, "old_string": "store", "new_string": "shop"})
        self.assertEqual(code, 2, err)
        self.assertIn("[GENERATED]", err)
        code, err = self.fence({"command": "sed -i s/store/shop/ %s" % self.dest}, tool="Bash")
        self.assertEqual(code, 2, err)
        # 5
        self.assertEqual(self.vault_check(), [])
        self.commit("| store | job |  |", "| store | job | hourly |", "the store runs hourly")
        stale = self.vault_check()
        self.assertEqual([f["rule"] for f in stale], ["spec.stale"])
        self.assertIn("builders", stale[0]["found"])
        self.edit("Board/Tasks/p1-t3-builders.md", "rank:", 'tables: ["[[The Tick Clock#^names-table]]"]\nrank:')
        self.assertEqual(self.vault_check(), [], "a task that is not done names the mark")
        # 6
        second = M.PKG + "-hourly"
        code, out = self.make(M.REF, "--into", os.path.join(self.root, second))
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.root, second + ".md"), "w") as h:
            h.write("**From:** orchestrator\n**Asking for:** a work package: the tests stage\n")
        newer = json.load(open(os.path.join(self.root, second, "names.json")))
        self.assertNotEqual(newer["source_digest"], first["source_digest"])
        code, out = self.install(src=os.path.join(self.root, second, "names.json"))
        self.assertEqual(code, 0, out)
        code, out = self.check()
        self.assertEqual(code, 0, out)
        self.assertIn("current: yes", out)
        self.assertEqual(len(self.record()), 2, "the record keeps both installs")
        # 7
        code, out = self.check(kept)
        self.assertEqual(code, 0, out)
        self.assertIn("from the spec: yes", out)
        self.assertIn("current: no", out)


if __name__ == "__main__":
    unittest.main()
