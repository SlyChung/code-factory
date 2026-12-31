#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): the environments of before, and what the later reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_kept.py'
"""
import os
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions_change as V  # noqa: E402

versions, NOW, git, Made = V.versions, V.NOW, V.git, V.Made


class Kept(Made):
    """The environments of before, and what stays as it was."""

    def test_a_process_still_on_the_environment_of_before(self):
        self.start()
        config = self.config()
        old = config.env_name("builders")
        for n, v in enumerate(("2.0", "1.0"), 2):
            self.asked("clock==" + v, "--why", "a")
            if n == 3:
                p = subprocess.Popen([versions.python(config, old), "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
                self.addCleanup(p.wait)
                self.addCleanup(p.stdin.close)
                time.sleep(0.3)
            versions.work(self.config(), NOW)
        tidied = versions.tidy(self.config())
        self.assertEqual(tidied, [config.naming["env_prefix"] + "readers__1"], "builders' is in use, and __2 is the set before")
        self.assertTrue(os.path.isdir(versions.prefix(config, old)))
        p.stdin.close()
        p.wait()
        self.assertEqual(versions.tidy(self.config(), kept=[old]), [], "a session was started on it")
        self.assertEqual(versions.tidy(self.config()), [old])

    def test_going_back_is_the_whole_product(self):
        self.start()
        self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertEqual(versions.go_back(self.config(), NOW), ["builders", "readers"])
        self.assertEqual([self.has(r)["clock"] for r in ("builders", "readers")], ["1.0", "1.0"])
        self.assertEqual(versions.read_list(versions.list_path(self.config()))["libraries"], {"clock": "1.0"})

    def test_what_a_library_brings_moves_only_when_it_must(self):
        self.start()
        self.asked("gears==1.0", "--room", "builders", "--why", "a")
        versions.work(self.config(), NOW)
        oid = self.asked("clock==3.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        for room, more in (("builders", {"gears": "1.0"}), ("readers", {})):
            self.assertEqual(self.has(room), dict({"clock": "3.0", "cogs": "2.0"}, **more))
        self.assertEqual(versions.read_list(versions.list_path(self.config()))["brought"], {"cogs": "2.0"})


class ReviewThree(Made):
    """The third review of K2."""

    def test_who_has_no_environment_of_the_kit_s_asks_for_nothing(self):
        path = os.path.join(self.root, "factory.toml")
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(text.replace("[agents.readers]\n", '[agents.readers]\nenv = "their_own"\n'))
        self.assertIn("readers is no room with an environment", self.ask("gears==1.0", "--why", "a", where="readers").stderr)

    def test_what_an_environment_is_made_with_is_no_library_of_the_list(self):
        self.assertIn("setuptools is what every environment is made with", self.ask("setuptools==70.0", "--room", "builders", "--why", "a").stderr)

    def test_a_loop_through_a_change_replaced_before(self):
        self.start()
        first = self.asked("clock==9", "--why", "a")
        tid = self.new_task("Keep the store", component="store")
        between = self.board.add_order(self.vault, tid, "builders", NOW, "planner", after=[first], what="keep-the-store")
        versions.work(self.config(), NOW)
        self.asked("clock==9", "--why", "b")
        versions.work(self.config(), NOW)
        self.assertIn("would wait on itself", self.ask("clock==2.0", "--why", "a", "--after", between).stderr)

    def test_a_library_off_the_list_stays_at_its_version_where_another_brings_it(self):
        self.start()
        self.asked("cogs==1.0", "--room", "readers", "--why", "a")
        versions.work(self.config(), NOW)
        self.asked("cogs==none", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertEqual([self.has(r)["cogs"] for r in ("builders", "readers")], ["1.0", "1.0"])

    def test_what_a_room_that_is_gone_had_goes(self):
        self.start()
        config = self.config()
        link = versions.prefix(config, config.naming["env_prefix"] + "readers")
        path = os.path.join(self.root, "factory.toml")
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(text.replace("[agents.readers]\n", '[agents.readers]\nenv = "their_own"\n'))
        for v in ("2.0", "1.0"):
            self.asked("clock==" + v, "--why", "a")
            versions.work(self.config(), NOW)
        self.assertEqual(sorted(e for e in versions.tidy(self.config()) if "readers" in e), [os.path.basename(link), os.path.basename(link) + "__1"])
        self.assertFalse(os.path.lexists(link))

    def test_a_halt_stops_the_next_change(self):
        self.start()
        first, second = self.asked("clock==2.0", "--why", "a"), self.asked("gears==1.0", "--room", "readers", "--why", "b")
        import halt
        was = halt.door
        self.addCleanup(setattr, halt, "door", was)
        halt.door = lambda config: "halted" if self.order(first)["status"] == "done" else None
        self.assertEqual(versions.work(self.config(), NOW), [(first, "done")])
        self.assertEqual(self.order(second)["status"], "open")

    def test_a_python_declared_to_its_last_number(self):
        ours = self.config().naming["python"]
        self.files("store", {"environment.yml": "dependencies:\n  - python=%s.14\n" % ours})
        self.assertEqual(versions.check(self.config()), [])
        self.files("store", {"environment.yml": "dependencies:\n  - python=2.7.18\n"})
        self.assertEqual([r for r, _ in versions.check(self.config())], ["version.declared"])


if __name__ == "__main__":
    unittest.main()
