#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): a room's first environment, and what else the thirteenth to fifteenth reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_first.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions as V  # noqa: E402

versions, NOW, Made = V.versions, V.NOW, V.Made


class ReviewThirteen(Made):
    """The thirteenth review of K2."""

    def wrong(self):
        """readers' libraries do not install together."""
        with open(versions.list_path(self.config()), "w") as h:
            h.write(versions.list_text({"libraries": {"clock": "1.0", "gears": "9"}, "own": {}, "brought": {},
                                        "rooms": {"builders": ["clock"], "readers": ["gears"]}}))

    def test_one_room_that_cannot_be_built_keeps_no_other_from_starting(self):
        self.wrong()
        at = versions.env_for_start(self.config(), "builders")
        self.assertTrue(os.path.isfile(os.path.join(at, "bin", "python")))
        with self.assertRaisesRegex(versions.Red, "readers"):
            versions.env_for_start(self.config(), "readers")
        [(_, said)] = versions.work(self.config(), NOW)
        self.assertIn("readers", said)
        self.assertEqual(self.has("builders")["clock"], "1.0")

    def test_what_failed_is_not_built_again_at_every_pass(self):
        begun = []
        with mock.patch.dict(os.environ, FACTORY_START_WAIT="0"), mock.patch.object(versions, "start_work", begun.append):
            with self.assertRaises(versions.Building):
                versions.env_for_start(self.config(), "builders")
            os.makedirs(versions.folder(self.config()), exist_ok=True)
            import time
            versions.write_state(self.config(), {"waits": {"order": "the first environment of builders", "at": time.time(), "why": "no index", "lack": ["builders", "readers"]}})
            with self.assertRaisesRegex(versions.Waits, "no index"):
                versions.env_for_start(self.config(), "builders")
        self.assertEqual(len(begun), 1)

    def test_an_environment_s_own_python_is_nobody_in_the_factory(self):
        self.start()
        env = versions.read_state(self.config())["now"]["rooms"]["builders"]
        at, said = versions.prefix(self.config(), env), os.path.join(self.root, "said")
        for top, _, _ in os.walk(at):
            os.chmod(top, 0o755)
        [site] = [top for top, _, _ in os.walk(at) if top.endswith("site-packages")]
        with open(os.path.join(site, "more.pth"), "w") as h:
            h.write("import os; open(%r, 'w').write(open('/proc/%%d/cmdline' %% os.getppid()).read())\n" % said)
        versions.installed(self.config(), env)
        with open(said) as h:
            self.assertIn("spacecode.py", h.read())

    def test_the_link_of_a_room_that_is_gone_is_not_made_again(self):
        self.start()
        toml = os.path.join(self.root, "factory.toml")
        with open(toml) as h:
            text = h.read()
        with open(toml, "w") as h:
            h.write(text.replace("[agents.readers]\n", '[agents.readers]\nenv = "their_own"\n'))
        turn = lambda: versions.versions_pass(self.config(), NOW, start=lambda c: None, running=lambda s: False)  # noqa: E731
        turn()
        self.assertEqual(turn(), [])


class ReviewFourteen(Made):
    """The fourteenth review of K2."""

    def test_a_room_that_cannot_be_built_stops_no_change_of_another(self):
        ReviewThirteen.wrong(self)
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


class ReviewFifteen(Made):
    """The fifteenth review of K2."""

    def test_a_room_s_first_is_built_beside_a_change_that_waits(self):
        versions.env_for_start(self.config(), "builders")
        state = versions.read_state(self.config())
        for part in ("rooms", "commits"):
            state["now"][part].pop("readers", None)
        state["waits"] = {"order": "wo1-version", "at": NOW, "why": "no room on the disk", "lack": []}
        versions.write_state(self.config(), state)
        self.assertFalse(versions.has_its_own(self.config(), "readers"))
        begun = []
        with mock.patch.object(versions, "start_work", begun.append):
            self.assertIsNone(versions.begin(self.config(), NOW + 1))      # nobody tried for this room yet
        self.assertEqual(len(begun), 1)
        oid, change = self.asked("clock==2.0", "--why", "a"), versions.change

        def full(config, order, what, *rest, **more):
            if what:
                raise versions.Waits("no room on the disk")
            return change(config, order, what, *rest, **more)
        with mock.patch.object(versions, "change", full):
            self.assertEqual(versions.work(self.config(), NOW), [(oid, "waits: no room on the disk")])
        self.assertTrue(versions.has_its_own(self.config(), "readers"))
        with mock.patch.object(versions, "start_work", begun.append):
            self.assertIn("no room", versions.begin(self.config(), NOW + 1))

    def test_nothing_is_begun_in_a_halt(self):
        import halt
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        with mock.patch.object(halt, "door", lambda config: "halted"):
            self.assertEqual(versions.work(self.config(), NOW), [])
        self.assertEqual(self.order(oid)["status"], "open")

    def test_an_agent_makes_no_change_itself(self):
        import contextlib
        import io
        said = io.StringIO()
        with mock.patch.object(versions, "work", self.fail), contextlib.redirect_stderr(said):
            with mock.patch.dict(os.environ, CLAUDECODE="1"):
                self.assertEqual(versions.main(["work"]), versions.lib().EXIT_REFUSED)
            with mock.patch.object(versions.lib(), "owner_shell_refusal", lambda: "a session is among its callers"):
                self.assertEqual(versions.main(["work"]), versions.lib().EXIT_REFUSED)
        self.assertIn("a session is among its callers", said.getvalue())

    def test_the_inspector_s_tests_read_no_library_of_the_user_s_own(self):
        import inspections
        self.start()
        tid = self.new_task("Keep the store", component="store")
        oid = self.board.add_order(self.vault, tid, "builders", NOW, "planner", what="keep-it")
        rec = self.board.load(self.vault)
        o = dict(rec.orders[oid], env="toy_builders__1", status="picked")
        self.assertRegex(str(inspections.work_brief(self.config(), rec, o)), "tests with PYTHONNOUSERSITE=1 /")


if __name__ == "__main__":
    unittest.main()
