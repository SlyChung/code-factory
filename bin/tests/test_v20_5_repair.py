#!/usr/bin/env python3
"""v20.5: the millwright may repair the installed kit, inside a window the owner opens (bin/repair.py).

A toy factory (test_fleetkit.Kit): its kit a git checkout at a tag, with one fault of its own (`bin/toy.py` answers 41,
its test wants 42) and the diff that fixes it.

  proposal   filed with its digest; its test fails before and passes after, on a throwaway copy; a diff touching a
             file no window may hold is refused, named
  window     the owner's alone; one at a time; never beside an update window or under a halt; every "never" file
  command    only the window's digest goes in; the files read back and the replaced ones kept; expired half way: the
             kept files back; undo: the release's files back
  seen       a repair in status, Health and verify; a hand change with no record named
  install    over a repaired kit and a hand-changed one: the release lands clean, both named, the way back holds them
  order      the millwright's order reaches it when the kit cannot type into its session
  charter    under its cap, every rule of the old one there or changed on purpose

    python3 -m unittest discover -s bin/tests -p 'test_v20_5_repair.py'
"""
import json
import os
import subprocess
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
        self.git("tag", "-f", "v2.1.0")
        self.git("checkout", "-q", "--detach", "v2.1.0")
        self.diff = os.path.join(self.tmp, "fix.diff")
        with open(self.diff, "w") as h:
            h.write(DIFF)
        for k in ("CLAUDECODE",):
            os.environ.pop(k, None)

    def config(self):
        import factory_config
        c = factory_config.load(self.toml)
        return c

    def proposal(self):
        return repair.file_proposal(self.config(), "the toy answers 41", self.diff, ["bin/tests/test_toy.py"],
                                    "factory repair undo, or the release", kit=self.kit)

    def opened(self, minutes=60):
        p = self.proposal()
        return p, repair.open_window(self.config(), p["id"], minutes, update_window_open=False, kit=self.kit)

    def toy(self):
        with open(os.path.join(self.kit, "bin", "toy.py")) as h:
            return h.read()


class Proposal(Base):
    def test_filed_with_its_digest_its_test_failing_before_and_passing_after(self):
        p = self.proposal()
        self.assertEqual(p["files"], ["bin/toy.py"])
        self.assertEqual(p["digest"], repair.digest_of(DIFF.encode()))
        self.assertNotEqual(p["before"]["exit"], 0)
        self.assertEqual(p["after"]["exit"], 0)
        self.assertEqual(self.toy(), TOY, "the installed kit is untouched")
        shown = "\n".join(repair.show_lines(repair.load(self.config(), p["id"])))
        for words in ("the toy answers 41", "bin/toy.py", p["digest"], "+    return 42", "failed before"):
            self.assertIn(words, shown)

    def test_a_test_that_passes_before_shows_no_fault(self):
        with open(self.diff, "w") as h:
            h.write(DIFF.replace("41", "41 ").replace("return 41 \n", "return 41\n"))
        with self.assertRaises(repair.Refused):
            repair.file_proposal(self.config(), "x", self.diff, ["bin/toy.py"], "y", kit=self.kit)

    def test_a_fix_that_needs_a_never_file_is_reported_not_made(self):
        with open(self.diff, "w") as h:
            h.write(DIFF.replace("bin/toy.py", "hooks/write_fence/hook.py"))
        with self.assertRaises(repair.Refused) as got:
            self.proposal()
        self.assertIn("hooks/write_fence/hook.py", str(got.exception))
        self.assertIn("reported, not made", str(got.exception))


class Window(Base):
    def test_opened_by_a_claude_code_caller_is_refused(self):
        p = self.proposal()
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            with self.assertRaises(repair.Refused) as got:
                repair.owner_only("open")
        self.assertIn("owner's alone", str(got.exception))
        import fleetlib
        with mock.patch.object(fleetlib, "owner_shell_refusal", lambda: "a Claude Code session is among the callers"):
            with self.assertRaises(repair.Refused):
                repair.owner_only("open")
        self.assertIsNone(repair.window(self.config()), p)

    def test_a_proposal_touching_each_never_file_is_refused_named(self):
        p = self.proposal()
        for rel in ("hooks/write_fence/hook.py", "hooks/read_fence/hook.py", "hooks/write_fence/bash_scan.py",
                    "hooks/drain_inbox/drain-inbox.sh", "agents/millwright/charter.md", "method/foundations.md",
                    "method/the-loop.md", "mail/PROTOCOL.md", "bin/repair.py", "bin/fleetkit.py", "bin/fleet-apply",
                    "install.sh", "bin/wayback.py", "bin/halt.py", "upgrades/v2.20.5.toml", "factory.toml",
                    "bin/factorycli.py"):
            with self.subTest(rel=rel):
                data = repair.read_json(repair.proposal_path(self.config(), p["id"]), {})
                data["files"] = [rel]
                repair.write_json(repair.proposal_path(self.config(), p["id"]), data)
                with self.assertRaises(repair.Refused) as got:
                    repair.open_window(self.config(), p["id"], 60, update_window_open=False, kit=self.kit)
                self.assertIn(rel, str(got.exception))

    def test_a_second_window_is_refused(self):
        p, _ = self.opened()
        with self.assertRaises(repair.Refused) as got:
            repair.open_window(self.config(), p["id"], 60, update_window_open=False, kit=self.kit)
        self.assertIn("one at a time", str(got.exception))

    def test_a_window_under_a_halt_is_refused(self):
        p = self.proposal()
        import halt
        with mock.patch.object(halt, "door", lambda config: "the factory is halted"):
            with self.assertRaises(repair.Refused) as got:
                repair.open_window(self.config(), p["id"], 60, update_window_open=False, kit=self.kit)
        self.assertIn("halt", str(got.exception))

    def test_a_window_beside_an_update_window_is_refused(self):
        p = self.proposal()
        with self.assertRaises(repair.Refused) as got:
            repair.open_window(self.config(), p["id"], 60, update_window_open=True, kit=self.kit)
        self.assertIn("update window", str(got.exception))

    def test_the_default_limit_is_sixty_minutes(self):
        _, w = self.opened(minutes=None)
        self.assertAlmostEqual(w["expires_at"] - w["opened_at"], 3600, delta=1)


class Command(Base):
    def test_a_diff_whose_digest_is_not_the_window_s_is_refused(self):
        p, w = self.opened()
        w["digest"] = "0" * 16
        repair.write_json(repair.window_path(self.config()), w)
        with self.assertRaises(repair.Refused) as got:
            repair.apply(self.config(), p["id"], kit=self.kit)
        self.assertIn("digest", str(got.exception))
        self.assertEqual(self.toy(), TOY)

    def test_a_diff_changed_after_it_was_filed_is_refused(self):
        p, _ = self.opened()
        with open(repair.proposal_path(self.config(), p["id"], "diff"), "a") as h:
            h.write(" \n")
        with self.assertRaises(repair.Refused):
            repair.apply(self.config(), p["id"], kit=self.kit)
        self.assertEqual(self.toy(), TOY)

    def test_with_no_window_or_an_expired_one_nothing_goes_in(self):
        p = self.proposal()
        with self.assertRaises(repair.Refused):
            repair.apply(self.config(), p["id"], kit=self.kit)
        p2, w = self.opened()
        w["expires_at"] = time.time() - 1
        repair.write_json(repair.window_path(self.config()), w)
        with self.assertRaises(repair.Refused):
            repair.apply(self.config(), p2["id"], kit=self.kit)
        self.assertEqual(self.toy(), TOY)

    def test_applied_the_files_read_back_and_the_kept_files_are_there(self):
        p, _ = self.opened()
        lines = repair.apply(self.config(), p["id"], kit=self.kit)
        self.assertIn("return 42", self.toy())
        self.assertIn("passed", lines[1])
        kept = repair.read_json(os.path.join(repair.kept_dir(self.config(), p["id"]), "kept.json"), [])
        with open(os.path.join(repair.kept_dir(self.config(), p["id"]), "files", kept[0]["copy"])) as h:
            self.assertEqual(h.read(), TOY)
        path, said = repair.report(self.config(), p["id"], "the toy answers 42 on the real factory", "wright")
        self.assertIn(os.path.join("issues", "waiting"), path)
        with open(path) as h:
            letter = h.read()
        for words in ("**Asking for:** a fix in the kit", p["digest"], "+    return 42", "answers 42 on the real"):
            self.assertIn(words, letter)
        self.assertIsNone(repair.window(self.config()), "the report closes the window")
        self.assertIn("restart", said[1])
        for part in ("the watcher", "the monitor", "MCP server"):          # v2.0.0 (part 5): each runs bin/'s code
            self.assertIn(part, repair.restart_lines(["bin/rulings.py"])[0])

    def test_expired_half_way_the_kept_files_are_back(self):
        p, w = self.opened()
        repair.keep(self.config(), p["id"], p["files"], self.kit)
        w["state"] = "applying"
        w["expires_at"] = time.time() - 1
        repair.write_json(repair.window_path(self.config()), w)
        with open(os.path.join(self.kit, "bin", "toy.py"), "w") as h:
            h.write("def answer():\n    return 4")             # half written
        lines = repair.sweep(self.config(), kit=self.kit)
        self.assertEqual(self.toy(), TOY)
        self.assertIn("put back", " ".join(lines))
        self.assertIsNone(repair.window(self.config()))

    def test_undo_puts_the_release_s_files_back(self):
        p, _ = self.opened()
        repair.apply(self.config(), p["id"], kit=self.kit)
        repair.undo(self.config(), p["id"], kit=self.kit)
        self.assertEqual(self.toy(), TOY)
        self.assertEqual(repair.repairs(self.config()), [])


class Seen(Base):
    def test_a_repair_shows_in_status_health_and_verify(self):
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        p, _ = self.opened()
        repair.apply(self.config(), p["id"], kit=self.kit)
        lines = repair.status_lines(self.config(), kit=self.kit)
        self.assertTrue(any(l.startswith("repair %s on v2.1.0: bin/toy.py" % p["id"]) and p["digest"] in l for l in lines),
                        lines)
        repair.health(self.config(), kit=self.kit)
        import floor
        found = [f["what"] for f in floor.findings(self.config()) if (f.get("cause") or {}).get("kind") == "repair"]
        self.assertTrue(any("repair %s" % p["id"] in f for f in found), found)
        code, out = self.kit_cmd("verify")
        self.assertIn("repair %s on v2.1.0: bin/toy.py" % p["id"], out)

    def test_a_hand_changed_file_with_no_record_is_named(self):
        with open(os.path.join(self.kit, "bin", "toy.py"), "a") as h:
            h.write("# by hand\n")
        lines = repair.status_lines(self.config(), kit=self.kit)
        self.assertIn("changed with no repair on record: bin/toy.py", lines)
        repair.health(self.config(), kit=self.kit)
        import floor
        self.assertTrue(any("bin/toy.py differs from its release" in f["what"] for f in floor.findings(self.config())))


class Install(Base):
    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "-b", "next")
        self.commit("v2.2.0")
        self.git("checkout", "-q", "--detach", "v2.1.0")

    def test_over_a_repaired_and_a_hand_changed_copy_the_release_lands_clean_both_named_and_kept(self):
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        self.assertEqual(self.kit_cmd("verify")[0], 0)
        self.kit_cmd("forget")
        p, _ = self.opened()
        repair.apply(self.config(), p["id"], kit=self.kit)
        repair.report(self.config(), p["id"], "it reads 42", "wright")
        with open(os.path.join(self.kit, "bin", "tests", "test_toy.py"), "a") as h:
            h.write("# by hand\n")
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertIn("this install replaces repair %s" % p["id"], out)
        self.assertIn("this install replaces bin/tests/test_toy.py, changed with no repair on record", out)
        self.assertIn("repair %s (the toy answers 41) is not carried by v2.2.0" % p["id"], out)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=no"), "", out)
        self.assertEqual(self.toy(), TOY)
        with open(self.P("way-back/point.json")) as h:
            saved = {s["path"] for s in json.load(h)["saved"]}
        self.assertIn(os.path.join(self.kit, "bin", "toy.py"), saved)
        self.assertIn(os.path.join(self.kit, "bin", "tests", "test_toy.py"), saved)

    def test_an_install_refuses_while_a_repair_window_is_open(self):
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        self.kit_cmd("verify")
        self.kit_cmd("forget")
        self.opened()
        code, out = self.kit_cmd("v2.2.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("a repair window is open", out)


class Order(Base):
    def window(self):
        p, w = self.opened()
        return p, w

    def test_the_order_reaches_the_millwright_when_the_kit_cannot_type(self):
        p, w = self.window()
        did = []
        idle = {"state": "idle", "subs_running": 0, "last_call": 1.0}
        lines = repair.give_order(self.config(), w, p, sessions={self.config().session("wright")},
                                  poke=lambda: "poke owed to wright (unread: no input box on the pane)",
                                  up=lambda: did.append("up") or "started", down=lambda: did.append("down"), lane=idle)
        self.assertEqual(did, ["down", "up"], lines)
        letters = os.listdir(self.P("correspondence/issues"))
        self.assertTrue(any("repair" in n for n in letters), letters)
        prompt = repair.order_text(w, p)
        for words in ("factory repair apply %s" % p["id"], w["digest"], "Never edit a kit file by hand"):
            self.assertIn(words, prompt)

    def test_a_session_not_running_is_started_with_its_order(self):
        p, w = self.window()
        did = []
        repair.give_order(self.config(), w, p, sessions=set(), up=lambda: did.append("up") or "started")
        self.assertEqual(did, ["up"])

    def test_a_poke_that_goes_in_is_enough(self):
        p, w = self.window()
        did = []
        repair.give_order(self.config(), w, p, sessions={self.config().session("wright")},
                          poke=lambda: "poked x", up=lambda: did.append("up"), down=lambda: did.append("down"))
        self.assertEqual(did, [])


class Charter(unittest.TestCase):
    PATH = os.path.join(KIT, "agents", "millwright", "charter.md")

    def text(self):
        with open(self.PATH, encoding="utf-8") as h:
            return h.read()

    def test_under_its_cap(self):
        self.assertLess(len(self.text().split()), 1500)

    def test_five_jobs_and_the_repair_rules(self):
        t = " ".join(self.text().split())
        for words in ("five jobs", "repair inside the owner's window", "Propose before any fix",
                      "factory repair apply", "Never ask for a window to be widened",
                      "never made outside a repair window", "is reported, not made"):
            self.assertIn(words, t)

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
        changed = {"You never author a change to the kit,": "You never author a change to the kit outside a repair "
                   "window", "Propose a fix if you see one; **never make it.**": "never made outside a repair window",
                   "Edit the kit, or push to its repository.": "Edit the kit by hand, or push to its repository."}
        for old, new in changed.items():
            self.assertNotIn(old, t)
            self.assertIn(new.replace("**", ""), t.replace("**", ""))


if __name__ == "__main__":
    unittest.main()
