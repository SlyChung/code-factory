#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the seventeenth and eighteenth reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_end.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions as V  # noqa: E402
import test_v2_0_0_versions_first as First  # noqa: E402

versions, NOW, Made = V.versions, V.NOW, V.Made


class ReviewSeventeen(Made):
    """The seventeenth review of K2."""

    def test_the_room_built_meanwhile_starts_though_another_cannot_be(self):
        First.ReviewThirteen.wrong(self)
        versions.env_for_start(self.config(), "builders")
        self.assertIsNone(versions.first(self.config(), "builders"))       # it waited while another process built it
        with self.assertRaisesRegex(versions.Red, "readers"):
            versions.first(self.config(), "readers")

    def test_a_build_named_with_a_version_is_that_build(self):
        for has, asked, want in (("2.1.0+cpu", "2.1.0+cu121", False), ("2.1.0+cu121", "2.1+CU121", True), ("2.1.0", "2.1.0+cu121", False),
                                 ("2.1.0+cu121", "2.1.0", True), ("2.1", "2.1.0", True), ("2.2", "2.1", False), ("1+a.b", "1.0+a-b", True)):
            with self.subTest(has=has, asked=asked):
                self.assertIs(versions.is_it(has, asked), want)

    def test_an_environment_of_before_in_the_link_s_place_is_named(self):
        self.start()
        env = self.now()["rooms"]["readers"]
        link = versions.prefix(self.config(), env.rpartition("__")[0])
        os.remove(link)
        os.makedirs(link)
        self.assertEqual([line.split(" ")[0] for rule, line in versions.check(self.config()) if rule == "version.link"], [link])

    def test_an_agent_builds_no_environment_itself(self):
        with mock.patch.object(versions, "env_for_start", self.fail), mock.patch.dict(os.environ, CLAUDECODE="1"):
            self.assertEqual(versions.main(["env", "builders"]), versions.lib().EXIT_REFUSED)


class ReviewEighteen(Made):
    """The eighteenth review of K2."""

    def test_what_another_room_waits_for_keeps_no_room_from_starting(self):
        change = versions.change

        def full(config, order, what, *rest, only=None, **more):
            if only != "builders":
                raise versions.Waits("no room on the disk for readers")
            return change(config, order, what, *rest, only=only, **more)
        with mock.patch.object(versions, "change", full):
            self.assertTrue(os.path.isdir(versions.env_for_start(self.config(), "builders")))
            self.assertIsNone(versions.first(self.config(), "builders"))
            with self.assertRaisesRegex(versions.Waits, "no room on the disk"):
                versions.first(self.config(), "readers")

    def test_an_environment_that_cannot_be_made_is_no_fault_of_the_versions(self):
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        open(os.path.join(self.kept, "broken"), "w").close()
        [(_, said)] = versions.work(self.config(), NOW)
        self.assertRegex(said, "^waits: no environment could be made")
        os.remove(os.path.join(self.kept, "broken"))
        self.assertEqual(versions.work(self.config(), NOW + 1), [(oid, "done")])

    def test_conda_s_brackets_are_no_parts(self):
        parts = {}
        files = {"environment.yml": "dependencies:\n  - clock[version='>=1.2,<3']\n  - pip:\n    - gears[fast]==1\n"}
        versions.declared(files.get, "3.11", parts)
        self.assertEqual(parts, {"gears": {"fast"}})

    def test_an_order_picked_again_forgets_the_environment_of_before(self):
        self.start()
        tid = self.new_task("Keep the store", component="store")
        oid = self.board.add_order(self.vault, tid, "builders", NOW, "planner", what="keep-it")
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "builders", NOW, "toy_builders__1")
        self.board._order_change(self.vault, oid, "builders", NOW, "put down", lambda rec, o: o.update(status="open"))
        self.board.pick(self.vault, oid, "builders", NOW)
        self.assertNotIn("env", self.order(oid))


if __name__ == "__main__":
    unittest.main()
