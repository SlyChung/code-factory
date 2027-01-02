#!/usr/bin/env python3
"""What an install and the way back do with a repair on the installed kit (v20.5, K1; part 6 of v2.0.0, K1), on the toy factory
of test_v20_5_repair.py."""
import json
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [HERE, BIN, os.path.join(KIT, "hooks")]
import test_v20_5_repair as R  # noqa: E402
import repair  # noqa: E402

TOY = R.TOY
DIFF = R.DIFF


class Release2(R.Base):
    """A factory installed at v2.1.0, and a v2.2.0 beside it."""
    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "-b", "next")
        self.commit("v2.2.0")
        self.git("checkout", "-q", "--detach", "v2.1.0")
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.kit_cmd("forget")
        os.remove(self.P("_tools/fleet/update-window.json")) if os.path.exists(self.P("_tools/fleet/update-window.json")) else None


class Install(Release2):
    def test_over_a_repaired_and_a_hand_changed_copy_the_release_lands_clean_both_named_and_kept(self):
        self.write_diff(DIFF + "--- /dev/null\n+++ b/bin/tests/test_toy_two.py\n@@ -0,0 +1,1 @@\n+import test_toy  # noqa\n")
        p = self.applied()
        repair.report(self.config(), p["id"], "it reads 42", "wright")
        with open(os.path.join(self.kit, "bin", "tests", "test_toy.py"), "a") as h:
            h.write("# by hand\n")
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertIn("this install replaces repair %s" % p["id"], out)
        self.assertIn("this install replaces bin/tests/test_toy.py, changed with no repair on record", out)
        self.assertIn("repair %s (the toy answers 41) is not carried by v2.2.0" % p["id"], out)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=no"), "", out)
        self.assertEqual(self.toy(), TOY)
        self.assertFalse(os.path.exists(os.path.join(self.kit, "bin", "tests", "test_toy_two.py")), "a repair's own files go")
        with open(self.P("way-back/point.json")) as h:
            saved = {s["path"] for s in json.load(h)["saved"]}
        for rel in ("bin/toy.py", "bin/tests/test_toy.py", "bin/tests/test_toy_two.py"):
            self.assertIn(os.path.join(self.kit, rel), saved)

    def test_one_that_opens_a_window_takes_the_repair_off_the_record_too(self):
        self.git("checkout", "-q", "next")
        with open(os.path.join(self.kit, ".git", "info", "exclude"), "a") as h:
            h.write("__pycache__/\n")
        self.commit("v2.2.1", manifest=True, text=R.F.V2_SAME_PATH.replace('"v2.2.0"', '"v2.2.1"'))
        self.git("checkout", "-q", "--detach", "v2.1.0")
        p = self.applied()
        code, out = self.kit_cmd("v2.2.1", "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.exists(self.P("_tools/fleet/update-window.json")), out)
        self.assertIn("repair %s (the toy answers 41) is not carried by v2.2.1" % p["id"], out)
        with self.assertRaises(repair.Refused) as got:
            repair.report(self.config(), p["id"], "it answers 42", "wright")
        self.assertIn("an install replaced it", str(got.exception))
        self.assertEqual(repair.repairs(self.config()), [])

    def test_a_release_names_what_it_carries_by_the_diff_not_by_the_factory_s_own_number(self):
        import contextlib
        import fleetkit
        import io
        p = self.applied()
        record = repair.read_json(repair.record_path(self.config()), None)
        for closes, words in ((["repair-p1"], "is not carried"), ([repair.report_key(p)], "v2.2.0 carries it")):
            repair.write_json(repair.record_path(self.config()), record)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                fleetkit.repairs_replaced(self.config(), "v2.2.0", closes)
            self.assertIn(words, out.getvalue())

    def test_over_a_repair_that_cannot_be_put_back_the_install_goes_on(self):
        repair.write_json(repair.applying_path(self.config()), {"repair": "p1", "at": 1.0})
        repair.write_json(repair.not_whole_path(self.config()), {"said": "x"})
        with open(os.path.join(self.kit, "bin", "toy.py"), "w") as h:
            h.write("def ans")
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual((code, self.toy()), (0, TOY), out)
        self.assertFalse(repair.not_whole(self.config()))

    def test_the_same_release_again_keeps_what_it_replaces(self):
        self.assertEqual(self.kit_cmd("v2.2.0", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.assertIn("nothing written", self.kit_cmd("v2.2.0", "--yes")[1])
        for forget in (False, True):              # the way back of the install before is there, or taken away
            with self.subTest(forget=forget):
                if forget:
                    self.kit_cmd("forget")
                    self.assertFalse(os.path.exists(self.P("way-back")))
                with open(os.path.join(self.kit, "bin", "toy.py"), "a") as h:
                    h.write("# by hand\n")
                code, out = self.kit_cmd("v2.2.0", "--yes")
                self.assertEqual((code, self.toy()), (0, TOY), out)
                self.assertNotIn("nothing written", out)
                # beside a way back that was there, which `back.py` takes away once it is used; else in the one made now
                there = [d.path for d in os.scandir(self.P(".")) if d.name.startswith("way-back" if forget else "way-back-kit-")]
                self.assertNotEqual(there, [], out)
                self.assertEqual(subprocess.run(["grep", "-rq", "# by hand"] + there).returncode, 0, out)
                self.assertEqual(self.kit_cmd("verify")[0], 0)
                for d in os.scandir(self.P(".")):
                    if d.name.startswith("way-back-kit"):
                        shutil.rmtree(d.path)

    def test_the_way_back_takes_a_repair_made_since_off_first(self):
        import wayback
        self.write_diff(DIFF + "--- /dev/null\n+++ b/bin/tests/test_toy_two.py\n@@ -0,0 +1,1 @@\n+import test_toy  # noqa\n")
        self.applied()
        folder, said = os.path.join(self.tmp, "way-back"), []
        wayback.as_released({"kit": self.kit, "tools": self.P("_tools")}, folder, said.append)
        self.assertEqual(self.toy(), TOY)
        self.assertFalse(os.path.exists(os.path.join(self.kit, "bin", "tests", "test_toy_two.py")))
        with open(os.path.join(said[0].split(" in ")[-1], "bin", "toy.py")) as h:
            self.assertIn("return 42", h.read())

    def test_the_way_back_takes_a_file_only_staged_off_too(self):
        import wayback
        for rel, text in (("bin/note.py", "a note\n"), ("bin/toy.py", TOY + "# more\n")):
            with open(os.path.join(self.kit, rel), "w") as h:
                h.write(text)
        self.git("add", "bin/note.py")
        said = []
        wayback.as_released({"kit": self.kit, "tools": self.P("_tools")}, os.path.join(self.tmp, "way-back"), said.append)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=no"), "")
        self.assertFalse(os.path.exists(os.path.join(self.kit, "bin", "note.py")))
        with open(os.path.join(said[0].split(" in ")[-1], "bin", "note.py")) as h:
            self.assertEqual(h.read(), "a note\n")

    def test_the_way_back_takes_one_stopped_half_way_off_whole(self):
        import wayback
        self.write_diff(DIFF + "--- /dev/null\n+++ b/bin/tests/test_toy_two.py\n@@ -0,0 +1,1 @@\n+import test_toy  # noqa\n")
        p = self.applied()
        os.remove(repair.record_path(self.config()))
        repair.write_json(repair.applying_path(self.config()), {"repair": p["id"], "at": 1.0})
        wayback.as_released({"kit": self.kit, "tools": self.P("_tools")}, os.path.join(self.tmp, "way-back"), lambda line: None)
        self.assertFalse(os.path.exists(os.path.join(self.kit, "bin", "tests", "test_toy_two.py")))

    def test_a_file_the_release_brings_under_a_repair_s_name_is_the_release_s(self):
        self.write_diff(DIFF + "--- /dev/null\n+++ b/bin/tests/test_toy_two.py\n@@ -0,0 +1,1 @@\n+import test_toy  # noqa\n")
        self.applied()
        self.assertEqual(repair.added_files(self.config(), self.kit), ["bin/tests/test_toy_two.py"])
        self.git("add", "-A")
        self.git("commit", "-qm", "as a release that carries it, checked out when the install stopped")
        self.assertEqual(repair.added_files(self.config(), self.kit), [])

    def test_an_install_that_waits_for_its_yes_holds_nothing_up_and_looks_again_after(self):
        import restarts
        self.applied()
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, FAKE_CALLS=self.calls, FAKE_SUDO_FAIL=os.path.join(self.tmp, "sudo-fails"),
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        p = subprocess.Popen([sys.executable, os.path.join(self.kit, "bin", "fleet-apply"), "kit", "v2.2.0"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        out = ""
        while "Install v2.2.0?" not in out:
            got = p.stdout.read(1)
            self.assertTrue(got, out)
            out += got
        for kind in ("repairs", "restarts"):
            with restarts.worker(self.config(), kind) as free:
                self.assertTrue(free, kind)
        with open(os.path.join(self.kit, "bin", "toy.py"), "a") as h:
            h.write("# a repair more\n")
        out, _ = p.communicate("y\n", timeout=60)
        self.assertEqual(p.returncode, 2, out)
        self.assertIn("changed while you read the plan", out)
        self.assertIn("# a repair more", self.toy())


if __name__ == "__main__":
    unittest.main()
