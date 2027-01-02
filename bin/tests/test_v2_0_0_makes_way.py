#!/usr/bin/env python3
"""The kit's work on a repair makes way for the owner: an install, and an undo of theirs (part 6 of v2.0.0, K1)."""
import os
import shutil
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [HERE, BIN, os.path.join(KIT, "hooks")]
import test_v20_5_repair as R  # noqa: E402
import test_v2_0_0_repair_install as I  # noqa: E402
import repair  # noqa: E402


class Suites(I.Release2):
    def suites_that_run(self):
        """A worker of the kit's in a repair's suites. -> a function that says why they ended."""
        import subprocess
        copy = repair.throwaway(self.kit)
        self.addCleanup(shutil.rmtree, os.path.dirname(copy), ignore_errors=True)
        with open(os.path.join(copy, "run_tests.py"), "w") as h:
            h.write("import time\ntime.sleep(300)\n")
        work = ("import sys; sys.path[:0] = [%r, %r]; import factory_config, repair, restarts; c = factory_config.load()\n"
                "with restarts.worker(c, 'repairs'):\n    try:\n        repair.run_suites(%r, 'HEAD', stop=lambda: repair.held(c))\n"
                "    except repair.Waits as why:\n        print(why)\n" % (BIN, os.path.join(KIT, "hooks"), copy))
        worker = subprocess.Popen([sys.executable, "-c", work], env=dict(os.environ, FACTORY_TOML=self.toml), stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: worker.poll() is None and worker.terminate())
        while not repair.testing(self.config()):
            time.sleep(0.1)
        return lambda: worker.communicate(timeout=60)[0].strip()

    def test_an_install_refuses_while_the_kit_is_at_work_on_a_repair(self):
        import restarts
        repair.write_json(repair.applying_path(self.config()), {"repair": "p1", "at": 1.0})
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("stopped half way", out)
        os.remove(repair.applying_path(self.config()))
        with restarts.worker(self.config()) as got:
            self.assertTrue(got)
            code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("applying a repair", out)
        with restarts.worker(self.config(), "restarts") as got:
            self.assertTrue(got)
            code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("starting something again", out)
        with restarts.worker(self.config(), "together") as got:
            self.assertTrue(got)
            code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("a step of putting the factory together", out)

    def test_an_install_ends_a_repair_s_suites_that_run(self):
        p, why = self.read(), self.suites_that_run()
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual((why(), code), ("an install waits for it", 0), out)
        self.assertEqual(self.state(p["id"]), "read")



class Undo(R.Base):
    def test_a_repair_s_own_test_ends_too(self):
        p = self.read()
        with mock.patch.object(repair, "STOP_LOOK", 0.1), mock.patch.object(repair, "held", side_effect=[None] + ["an undo waits for it"] * 9), \
                mock.patch.object(repair, "as_its_suite_does", lambda test: ("", [sys.executable, "-c", "import time; time.sleep(60)"])):
            self.assertEqual(self.carry(p["id"]), ["%s waits: an undo waits for it" % p["id"]])
        self.assertEqual(self.state(p["id"]), "read")

    suites_that_run = Suites.suites_that_run

    def test_the_owner_s_undo_ends_a_repair_s_suites_that_run(self):
        p, why = self.applied(), self.suites_that_run()
        with mock.patch("fleetlib.config", self.config), mock.patch.object(repair, "owner_only", lambda what: None, create=True), \
                mock.patch.object(repair, "undo", lambda c, pid, after=None: ["took %s out" % pid]), mock.patch("builtins.print") as said, \
                mock.patch("fleetlib.owner_shell_refusal", lambda *a, **k: None):
            repair.body(["undo", p["id"]], None)
        self.assertEqual(why(), "an undo waits for it")
        said.assert_called_with("took %s out" % p["id"])

    def test_one_said_not_to_mend_its_fault_goes_first(self):
        p = self.applied()
        self.assertIsNone(repair.held(self.config()))
        repair.save(self.config(), dict(repair.load(self.config(), p["id"]), state="undo"))
        self.assertEqual(repair.held(self.config()), "%s is taken out first" % p["id"])


if __name__ == "__main__":
    unittest.main()
