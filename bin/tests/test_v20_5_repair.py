#!/usr/bin/env python3
"""v20.5, v2.0.0 (part 6, K1): the millwright's repair of the installed kit, from its filing to the release that replaces it
(bin/repair.py).

A toy factory (test_fleetkit.Kit): its kit a git checkout at a tag, with one fault of its own (`bin/toy.py` answers 41,
its test wants 42) and the diff that fixes it.

  filed      with its digest; its test fails before and passes after, on a throwaway copy
  read       only a repair a second reader found nothing wrong with is applied
  carried    the files read back and the replaced ones kept; a test or a restart that fails puts them back; undo
  seen       a repair in status, Health and verify; a hand change with no record named; one past 14 days told
  install    over a repaired kit and a hand-changed one: the release lands clean, both named, the way back holds them
  charter    under its cap, every rule of the old one there or changed on purpose

What no repair may touch, the tries, the restarts and the timer's look are test_v2_0_0_millwright.py's.

    python3 -m unittest discover -s bin/tests -p 'test_v20_5_repair.py'
"""
import json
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
import test_fleetkit as F  # noqa: E402
import repair  # noqa: E402

TOY = "def answer():\n    return 41\n"
TOY_TEST = ("import os\nimport sys\nimport unittest\n\nsys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath("
            "__file__)), '..'))\nimport toy  # noqa: E402\n\n\nclass Toy(unittest.TestCase):\n    def test_answer(self):\n"
            "        self.assertEqual(toy.answer(), 42)\n")
DIFF = ("--- a/bin/toy.py\n+++ b/bin/toy.py\n@@ -1,2 +1,2 @@\n def answer():\n-    return 41\n+    return 42\n")


class Base(F.Kit):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.kit, "bin", "tests"), exist_ok=True)
        with open(os.path.join(self.kit, "bin", "toy.py"), "w") as h:
            h.write(TOY)
        with open(os.path.join(self.kit, "bin", "tests", "test_toy.py"), "w") as h:
            h.write(TOY_TEST)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "the toy's fault")
        self.git("tag", "-f", "v1")
        self.git("checkout", "-q", "--detach", "v1")
        self.diff = os.path.join(self.tmp, "fix.diff")
        with open(self.diff, "w") as h:
            h.write(DIFF)
        for k in ("CLAUDECODE",):
            os.environ.pop(k, None)

    def config(self):
        import factory_config
        c = factory_config.load(self.toml)
        return c

    def proposal(self, tests=("bin/tests/test_toy.py",), fault="the toy answers 41", by="wright"):
        return repair.file_proposal(self.config(), fault, self.diff, list(tests), by=by, kit=self.kit)

    def read(self, **kw):
        """A repair a second reader found nothing wrong with."""
        p = self.proposal(**kw)
        repair.second_read(self.config(), p["id"])
        return p

    def carry(self, pid, **kw):
        kw.setdefault("suites", lambda cwd, base: (0, "total 1 passed"))
        return repair.carry(self.config(), pid, kit=self.kit, **kw)

    def applied(self, **kw):
        p = self.read(**kw)
        self.carry(p["id"])
        self.assertEqual(self.state(p["id"]), "applied")
        return p

    def state(self, pid):
        return repair.load(self.config(), pid)["state"]

    def letters(self, box):
        try:
            return sorted(n for n in os.listdir(self.P("correspondence/" + box)) if n.endswith(".md"))
        except OSError:
            return []

    def letter(self, box, part):
        """The text of the one letter of this mailbox whose name holds `part`."""
        names = [n for n in self.letters(box) if part in n]
        self.assertEqual(len(names), 1, self.letters(box))
        with open(self.P("correspondence/%s/%s" % (box, names[0]))) as h:
            return h.read()

    def write_diff(self, text):
        with open(self.diff, "w") as h:
            h.write(text)

    def toy(self):
        with open(os.path.join(self.kit, "bin", "toy.py")) as h:
            return h.read()


class Filed(Base):
    def test_filed_with_its_digest_its_test_failing_before_and_passing_after(self):
        p = self.proposal()
        self.assertEqual(p["files"], ["bin/toy.py"])
        self.assertEqual(p["causes"], ["bin/toy.py:answer"])
        self.assertEqual(p["digest"], repair.digest_of(DIFF.encode()))
        self.assertNotEqual(p["before"]["exit"], 0)
        self.assertEqual(p["after"]["exit"], 0)
        self.assertEqual(self.toy(), TOY, "the installed kit is untouched")
        shown = "\n".join(repair.show_lines(repair.load(self.config(), p["id"])))
        for words in ("the toy answers 41", "bin/toy.py", p["digest"], "+    return 42", "failed before"):
            self.assertIn(words, shown)

    def test_what_is_no_test_file_shows_no_fault(self):
        with self.assertRaises(repair.Refused):
            self.proposal(tests=["bin/toy.py"])

    def test_a_diff_that_does_not_apply_or_changes_nothing_is_refused(self):
        for text in (DIFF.replace("return 41", "return 40"), "", "words\n"):
            with self.subTest(diff=text[:20]):
                self.write_diff(text)
                with self.assertRaises(repair.Refused):
                    self.proposal()
        self.assertEqual(repair.filed(self.config()), [])

    def test_a_diff_that_hides_a_part_from_its_reader_is_refused(self):
        for more in ("diff --git a/bin/toy.py b/bin/toy.py\nold mode 100644\nnew mode 100755\n",
                     "diff --git a/bin/toy.py b/hooks/x.py\nsimilarity index 100%\nrename from bin/toy.py\nrename to hooks/x.py\n",
                     "diff --git a/l b/l\nnew file mode 120000\nindex 0000000..1111111\n--- /dev/null\n+++ b/l\n"
                     "@@ -0,0 +1 @@\n+/etc\n"):
            with self.subTest(more=more.splitlines()[1]):
                self.write_diff(DIFF + more)
                with self.assertRaises(repair.Refused):
                    self.proposal()

    def test_the_diff_reads_a_changed_line_that_looks_like_a_header(self):
        text = "--- a/x.sql\n+++ b/x.sql\n@@ -1,2 +1,1 @@\n--- a comment\n kept\n"
        self.assertEqual(repair.parse(text), [("x.sql", "x.sql", [(1, 1, "-", "-- a comment")])])


class Read(Base):
    def test_nothing_is_applied_before_a_second_reader_found_nothing(self):
        p = self.proposal()
        with self.assertRaises(repair.Refused):
            self.carry(p["id"])
        repair.second_read(self.config(), p["id"], "bin/toy.py:2: it hides the cause")
        with self.assertRaises(repair.Refused):
            self.carry(p["id"])
        with self.assertRaises(repair.Refused):
            repair.second_read(self.config(), p["id"])
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "refused"))

    def test_a_diff_changed_after_it_was_read_is_refused(self):
        p = self.read()
        with open(repair.proposal_path(self.config(), p["id"], "diff"), "a") as h:
            h.write("\n")
        with self.assertRaises(repair.Refused) as got:
            self.carry(p["id"])
        self.assertIn("not the one filed", str(got.exception))
        self.assertEqual(self.toy(), TOY)


class Carried(Base):
    def test_applied_the_files_read_back_and_the_kept_files_are_there(self):
        p, ran, started = self.read(), [], []
        self.carry(p["id"], suites=lambda cwd, base: ran.append(base) or (0, "total 9 passed"), after=started.append)
        self.assertIn("return 42", self.toy())
        self.assertEqual((len(ran), started), (1, [["bin/toy.py"]]))
        kept = repair.read_json(os.path.join(repair.kept_dir(self.config(), p["id"]), "kept.json"), [])
        with open(os.path.join(repair.kept_dir(self.config(), p["id"]), "files", kept[0]["copy"])) as h:
            self.assertEqual(h.read(), TOY)
        self.assertFalse(os.path.exists(repair.applying_path(self.config())))
        self.assertIn("factory repair report %s" % p["id"], self.letter("issues", "applied"))

    def test_the_suites_of_what_it_touches_must_pass(self):
        p = self.read()
        self.carry(p["id"], suites=lambda cwd, base: (1, "total 1 failed"))
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "refused"))
        self.assertIn("total 1 failed", self.letter("issues", "refused"))

    def test_what_does_not_come_up_after_it_puts_the_files_back(self):
        p, calls = self.read(), []
        self.carry(p["id"], after=lambda files: calls.append(self.toy()) or (
            "the watcher did not come up again" if len(calls) == 1 else None))
        self.assertEqual((self.toy(), self.state(p["id"]), repair.repairs(self.config())), (TOY, "undone", []))
        self.assertEqual(len(calls), 2, "started again on the files put back")
        self.assertIn("the watcher did not come up again", self.letter("issues", "put-back"))

    def test_under_a_halt_or_in_an_install_it_waits(self):
        import fleetkit
        import halt
        p = self.read()
        with mock.patch.object(halt, "door", lambda c: "the factory is halted; nothing"):
            self.assertIn("waits", self.carry(p["id"])[0])
        with mock.patch.object(fleetkit, "open_window", lambda c: ("v9", "wright", set(), time.time() + 60)):
            self.assertIn("waits", self.carry(p["id"])[0])
        self.assertEqual((self.toy(), self.state(p["id"])), (TOY, "read"))
        self.carry(p["id"])
        self.assertEqual(self.state(p["id"]), "applied")

    def test_reported_to_issues_and_to_kit_development(self):
        import kitreport
        p = self.applied()
        with self.assertRaises(repair.Refused):
            repair.report(self.config(), p["id"], "", "wright")
        path, _ = repair.report(self.config(), p["id"], "it answers 42", "wright")
        self.assertIn(os.path.join("issues", "waiting"), path)
        with open(path) as h:
            letter = h.read()
        for words in ("**Asking for:** a fix in the kit", p["digest"], "+    return 42", "it answers 42", "bin/toy.py:2"):
            self.assertIn(words, letter)
        self.assertEqual([r["key"] for r in kitreport.due(self.config())], ["repair-%s-v0" % p["digest"]],
                         "p1 is every factory's first")
        self.assertIn("`%s` (`closes`)" % repair.report_key(p), letter)
        again = repair.read_json(repair.proposal_path(self.config(), p["id"]), None)
        again.pop("seen")
        repair.save(self.config(), again)
        with mock.patch.object(repair, "release_of", lambda c: "v2"):       # not carried, and filed again
            repair.report(self.config(), p["id"], "it answers 42", "wright")
        self.assertEqual(len(kitreport.kept(self.config())), 2)

    def test_a_repair_that_did_not_mend_it_goes_back(self):
        p = self.applied()
        repair.report(self.config(), p["id"], "it still answers 41", "wright", not_fixed=True)
        self.assertEqual(self.state(p["id"]), "undo")
        repair.undo(self.config(), p["id"], kit=self.kit)
        self.assertEqual((self.toy(), repair.repairs(self.config())), (TOY, []))

    def test_undo_takes_a_file_the_repair_added_away(self):
        self.write_diff(DIFF + "--- /dev/null\n+++ b/bin/tests/test_toy_two.py\n@@ -0,0 +1,1 @@\n+import test_toy  # noqa\n")
        p = self.applied()
        new = os.path.join(self.kit, "bin", "tests", "test_toy_two.py")
        self.assertTrue(os.path.exists(new))
        repair.undo(self.config(), p["id"], kit=self.kit)
        self.assertFalse(os.path.exists(new))
        self.assertEqual(self.git("status", "--porcelain", "bin"), "")


class Seen(Base):
    def test_a_repair_shows_in_status_health_and_verify(self):
        self.assertEqual(self.kit_cmd("v1", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        p = self.applied()
        lines = repair.status_lines(self.config(), kit=self.kit)
        self.assertTrue(any(ln.startswith("repair %s on v1: bin/toy.py" % p["id"]) and p["digest"] in ln for ln in lines), lines)
        repair.health(self.config(), kit=self.kit)
        import floor
        found = [f["what"] for f in floor.findings(self.config()) if (f.get("cause") or {}).get("kind") == "repair"]
        self.assertTrue(any("repair %s" % p["id"] in f for f in found), found)
        code, out = self.kit_cmd("verify")
        self.assertIn("repair %s on v1: bin/toy.py" % p["id"], out)

    def test_a_hand_changed_file_with_no_record_is_named(self):
        with open(os.path.join(self.kit, "bin", "toy.py"), "a") as h:
            h.write("# by hand\n")
        lines = repair.status_lines(self.config(), kit=self.kit)
        self.assertIn("changed with no repair on record: bin/toy.py", lines)
        repair.health(self.config(), kit=self.kit)
        import floor
        self.assertTrue(any("bin/toy.py differs from its release" in f["what"] for f in floor.findings(self.config())))

    def test_one_older_than_fourteen_days_is_told_to_the_owner_once(self):
        p = self.applied()
        later = time.time() + 15 * 86400
        self.assertEqual(repair.health(self.config(), later - 2 * 86400, kit=self.kit), [])
        old = repair.health(self.config(), later, kit=self.kit)
        self.assertEqual(old, [p["id"]])
        repair.tell_old(self.config(), old, later)
        self.assertIn(p["id"], self.letter("owner", "old-repairs"))
        self.assertEqual(repair.health(self.config(), later, kit=self.kit), [])


class Install(Base):
    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "-b", "next")
        self.commit("v2")
        self.git("checkout", "-q", "--detach", "v1")
        self.assertEqual(self.kit_cmd("v1", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.kit_cmd("forget")
        os.remove(self.P("_tools/fleet/update-window.json")) if os.path.exists(self.P("_tools/fleet/update-window.json")) else None

    def test_over_a_repaired_and_a_hand_changed_copy_the_release_lands_clean_both_named_and_kept(self):
        self.write_diff(DIFF + "--- /dev/null\n+++ b/bin/tests/test_toy_two.py\n@@ -0,0 +1,1 @@\n+import test_toy  # noqa\n")
        p = self.applied()
        repair.report(self.config(), p["id"], "it reads 42", "wright")
        with open(os.path.join(self.kit, "bin", "tests", "test_toy.py"), "a") as h:
            h.write("# by hand\n")
        code, out = self.kit_cmd("v2", "--yes")
        self.assertIn("this install replaces repair %s" % p["id"], out)
        self.assertIn("this install replaces bin/tests/test_toy.py, changed with no repair on record", out)
        self.assertIn("repair %s (the toy answers 41) is not carried by v2" % p["id"], out)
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
        self.commit("v2.1", manifest=True, text=F.V2_SAME_PATH.replace('"v2"', '"v2.1"'))
        self.git("checkout", "-q", "--detach", "v1")
        p = self.applied()
        code, out = self.kit_cmd("v2.1", "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.exists(self.P("_tools/fleet/update-window.json")), out)
        self.assertIn("repair %s (the toy answers 41) is not carried by v2.1" % p["id"], out)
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
        for closes, words in ((["repair-p1"], "is not carried"), ([repair.report_key(p)], "v2 carries it")):
            repair.write_json(repair.record_path(self.config()), record)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                fleetkit.repairs_replaced(self.config(), "v2", closes)
            self.assertIn(words, out.getvalue())

    def test_over_a_repair_that_cannot_be_put_back_the_install_goes_on(self):
        repair.write_json(repair.applying_path(self.config()), {"repair": "p1", "at": 1.0})
        repair.write_json(repair.not_whole_path(self.config()), {"said": "x"})
        with open(os.path.join(self.kit, "bin", "toy.py"), "w") as h:
            h.write("def ans")
        code, out = self.kit_cmd("v2", "--yes")
        self.assertEqual((code, self.toy()), (0, TOY), out)
        self.assertFalse(repair.not_whole(self.config()))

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

    def test_an_install_refuses_while_the_kit_is_at_work_on_a_repair(self):
        import restarts
        repair.write_json(repair.applying_path(self.config()), {"repair": "p1", "at": 1.0})
        code, out = self.kit_cmd("v2", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("applying a repair", out)
        os.remove(repair.applying_path(self.config()))
        with restarts.worker(self.config()) as got:
            self.assertTrue(got)
            code, out = self.kit_cmd("v2", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("applying a repair", out)
        with restarts.worker(self.config(), "restarts") as got:
            self.assertTrue(got)
            code, out = self.kit_cmd("v2", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("starting something again", out)

    def test_an_install_ends_a_repair_s_suites_that_run(self):
        import subprocess
        p = self.read()
        copy = repair.throwaway(self.kit)
        self.addCleanup(shutil.rmtree, os.path.dirname(copy), ignore_errors=True)
        with open(os.path.join(copy, "run_tests.py"), "w") as h:
            h.write("import time\ntime.sleep(300)\n")
        work = ("import sys; sys.path[:0] = [%r, %r]; import factory_config, repair, restarts; c = factory_config.load()\n"
                "with restarts.worker(c, 'repairs'):\n    try:\n        repair.run_suites(%r, 'HEAD', stop=lambda: repair.held(c))\n"
                "    except repair.Waits as why:\n        print(why)\n" % (BIN, os.path.join(KIT, "hooks"), copy))
        worker = subprocess.Popen([sys.executable, "-c", work], env=dict(os.environ, FACTORY_TOML=self.toml), stdout=subprocess.PIPE, text=True)
        while not repair.testing(self.config()):
            time.sleep(0.1)
        code, out = self.kit_cmd("v2", "--yes")
        said, _ = worker.communicate(timeout=60)
        self.assertEqual((said.strip(), code), ("an install waits for it", 0), out)
        self.assertEqual(self.state(p["id"]), "read")

    def test_an_install_that_waits_for_its_yes_holds_nothing_up_and_looks_again_after(self):
        import restarts
        import subprocess
        self.applied()
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env.update(FACTORY_TOML=self.toml, FAKE_CALLS=self.calls, FAKE_SUDO_FAIL=os.path.join(self.tmp, "sudo-fails"),
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        p = subprocess.Popen([sys.executable, os.path.join(self.kit, "bin", "fleet-apply"), "kit", "v2"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        out = ""
        while "Install v2?" not in out:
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


class Charter(unittest.TestCase):
    PATH = os.path.join(KIT, "agents", "millwright", "charter.md")

    def text(self):
        with open(self.PATH, encoding="utf-8") as h:
            return h.read()

    def test_under_its_cap(self):
        self.assertLess(len(self.text().split()), 1500)

    def test_five_jobs_and_the_repair_rules(self):
        t = " ".join(self.text().split())
        for words in ("five jobs", "mend it and start again what is down", "You wait for nobody, inside the kit's limits",
                      "Send the subagent `repair-reader` the repair's number, nothing else", "factory repair restart",
                      "The kit tries one fault twice", "is reported, not made"):
            self.assertIn(words, t)
        for words in ("repair window", "factory repair apply", "blessed"):
            self.assertNotIn(words, t)

    def test_every_rule_of_the_old_one_is_still_there_or_changed_on_purpose(self):
        t = " ".join(self.text().split())
        kept = ("Apply the manifest, and nothing else.", "Change one thing at a time and read it back",
                "Before you report, run `factory window check`", "Never route around a refusal",
                "Reproduce it first.", "Read the logs and the code; change nothing to find out.",
                "Find the cause, not the symptom.", "never touches GitHub",
                "Write the vault's content.", "Put anything personal or secret in a report",
                "You never edit your own rules", "would any agent behave differently after this edit?")
        for words in kept:
            self.assertIn(words, t)
        changed = {"You never author a change to the kit,": "You never author a change to the kit by hand",
                   "Propose a fix if you see one; **never make it.**": "What it refuses is reported, not made",
                   "Edit the kit, or push to its repository.": "Edit the kit by hand, or push to its repository."}
        for old, new in changed.items():
            self.assertNotIn(old, t)
            self.assertIn(new.replace("**", ""), t.replace("**", ""))


if __name__ == "__main__":
    unittest.main()
