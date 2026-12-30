#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): a space's own code is nobody in the factory, and what else the fourteenth and sixteenth reviews of the versions
found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_after.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions_change as V  # noqa: E402

versions, NOW, Made = V.versions, V.NOW, V.Made


class ReviewFourteen(Made):
    """The fourteenth review of K2."""

    def test_a_room_that_cannot_be_built_stops_no_change_of_another(self):
        with open(versions.list_path(self.config()), "w") as h:      # readers' libraries do not install
            h.write(versions.list_text({"libraries": {"clock": "1.0", "gears": "9"}, "own": {}, "brought": {},
                                        "rooms": {"builders": ["clock"], "readers": ["gears"]}}))
        versions.env_for_start(self.config(), "builders")
        oid = self.asked("clock==2.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        for name in [n for n, s in self.SPACES.items() if s["room"] == "readers"]:
            self.files(name, {"use.py": "import gears\n"})
        oid = self.asked("gears==1.0", "--why", "9 is none")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertEqual(self.has("readers")["gears"], "1.0")

    def test_the_same_list_built_again_keeps_the_set_to_go_back_to(self):
        self.start()
        for asks in ("clock", "clock[fine]"):
            self.files("store", {"requirements.txt": asks + "\n"})
            oid = self.asked("clock==2.0", "--why", "a")
            self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertEqual(self.now()["extras"]["builders"], {"clock": ["fine"]})
        versions.go_back(self.config(), NOW)
        self.assertEqual(self.has("builders")["clock"], "1.0")

    def test_a_change_after_an_order_that_ended_is_the_planner_s(self):
        import closing
        self.start()
        tid = self.new_task("Keep the store", component="store")
        first = self.board.add_order(self.vault, tid, "builders", NOW, "planner", what="keep-it")
        oid = self.asked("clock==2.0", "--why", "a", "--after", first)
        rec = self.board.load(self.vault)
        out = closing.end_denied(rec, dict(rec.orders[first]), NOW, "denied")
        [x] = [x for kind, x in out if kind == "orders"]
        self.assertEqual((x["id"], x["status"], x["stuck_by"]), (oid, "stuck", "version"))
        self.assertIn(first, x["stuck"])

    def test_a_dry_run_builds_nothing(self):
        import fleetfresh
        begun = []
        with mock.patch.object(versions, "start_work", begun.append):
            self.assertIn("being built", fleetfresh.no_environment(self.config(), "builders", dry_run=True))
        self.assertEqual(begun, [])


class ReviewSixteen(Made):
    """The sixteenth review of K2."""

    def ran(self, code, **env):
        """What a suite that runs this Python prints, started as the kit starts one."""
        log = os.path.join(self.root, "log")
        versions._run([sys.executable, "-c", "import os, sys; sys.path.insert(0, %r); %s" % (os.path.join(HERE, ".."), code)], log,
                      env=dict(os.environ, **env))
        with open(log) as h:
            return h.read()

    def test_a_suite_is_no_agent_whose_folder_it_stands_in(self):
        said = self.ran("os.environ['FACTORY_TOML'] = %r; os.environ['CLAUDE_PROJECT_DIR'] = %r; import fleetlib; "
                        "print('exit', fleetlib.run_script('factory order', [], lambda argv, ctx: print('it', 'ran'), agents_run_it=('planner',)))" % (
                            self.config().path, os.path.join(self.root, self.config().agents["planner"]["dir"])))
        self.assertIn("nobody in the factory", said)
        self.assertNotIn("it ran", said)

    def test_a_suite_is_not_the_owner_at_the_way_back(self):
        self.assertRegex(self.ran("import wayback; print('caller:', wayback.claude_caller())"), r"caller: .*spacecode\.py")

    def test_a_library_of_a_space_that_is_gone_stops_no_other_change(self):
        self.start()
        state = versions.read_state(self.config())
        got = state["now"]["list"]
        got["libraries"]["dials"], got["own"]["dials"], got["rooms"]["attic"] = "1.0", "workshop", ["dials"]
        state["now"]["commits"]["dials"] = "0" * 40
        versions.write_state(self.config(), state)
        with open(versions.list_path(self.config()), "w") as h:
            h.write(versions.list_text(got))
        oid = self.asked("clock==2.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        oid = self.asked("dials==1.0", "--room", "builders", "--why", "b")
        [(_, said)] = versions.work(self.config(), NOW)
        self.assertIn("workshop, which is no space of this factory", said)


if __name__ == "__main__":
    unittest.main()
