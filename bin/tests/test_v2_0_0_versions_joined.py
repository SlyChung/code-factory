#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): the versions beside what the other lines brought: the tracker's reading of secrets, and the way back.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_joined.py'
"""
import contextlib
import io
import os
import subprocess
import sys
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_versions_change import Made  # noqa: E402

import outgoing  # noqa: E402
import versions  # noqa: E402
import wayback  # noqa: E402


class Joined(Made):
    def test_what_a_session_runs_on_is_no_secret(self):
        with open(os.path.join(os.path.dirname(HERE), "factory-up")) as h:
            name = next(line for line in h if '"$ENV_AT"' in line and "put " in line).split('$name', 1)[1].split('"')[0]
        launch = os.path.join(self.root, "_tools", "launch")
        os.makedirs(launch, exist_ok=True)
        with open(os.path.join(launch, "builders" + name), "w") as h:
            h.write("/envs/ceramics\n")
        self.assertEqual(versions.session_env(self.config(), "builders"), "ceramics")
        self.assertIsNone(outgoing.refusal(self.config(), "it runs on /envs/ceramics"))

    def test_the_way_back_takes_the_list_and_its_record_back_together(self):
        self.start()
        config = self.config()
        folder, point = self.point()
        was = self.now()
        versions.change(config, None, {"libraries": {"clock": "2.0"}, "rooms": None, "space": None})
        self.assertNotEqual(self.now()["list"], was["list"])
        wayback.restore(point, folder, out=lambda line: None)
        self.assertEqual(self.now(), was)
        self.assertFalse(versions.by_hand(config), "the file says what is in use")

    def point(self):
        """A way back from here: -> (its folder, what it says)."""
        with mock.patch.object(wayback, "point_dir", lambda config: os.path.join(self.root, "point")):
            kit = os.path.join(self.root, "builders", "store")          # any repository does for one
            folder, _ = wayback.make_point(self.config(), "v9.9.9", kit, [], [], [], lambda repo: None)
            return folder, wayback.read_point(folder)

    def test_a_list_written_by_hand_since_is_never_lost(self):
        listed = os.path.join(self.root, "versions.toml")
        with open(listed) as h:
            mine = h.read()
        os.unlink(listed)
        folder, point = self.point()
        with open(listed, "w") as h:
            h.write(mine)
        wayback.restore(point, folder, out=lambda line: None)
        with open(listed) as h:
            self.assertEqual(h.read(), mine, "there was none")
        subprocess.run(["rm", "-rf", folder], check=True)
        folder, point = self.point()
        with open(listed, "a") as h:
            h.write("# mine\n")
        wayback.restore(point, folder, out=lambda line: None)
        with open(listed) as h, open(listed + ".undone") as was:
            self.assertEqual((h.read(), was.read()), (mine, mine + "# mine\n"))
        subprocess.run(["rm", "-rf", folder], check=True)
        folder, point = self.point()
        with open(listed, "a") as h:
            h.write("# another\n")
        wayback.restore(point, folder, out=lambda line: None)
        with open(listed + ".undone") as first, open(listed + ".undone-2") as second:
            self.assertEqual((first.read(), second.read()), (mine + "# mine\n", mine + "# another\n"), "one set aside is never written over")

    def test_no_way_back_while_a_change_is_made(self):
        self.start()
        with versions.only_one(self.config()), self.assertRaisesRegex(RuntimeError, "a change of version is being made"):
            self.point()
        folder, point = self.point()
        said = io.StringIO()

        def losses(point, folder):
            with versions.only_one(self.config()) as mine:
                self.assertFalse(mine, "no change ends once what is lost is read")
            return []
        with mock.patch.object(wayback, "claude_caller", lambda: None), mock.patch.object(wayback, "read_point", lambda folder: point), \
                mock.patch.object(wayback, "losses", side_effect=losses), mock.patch.object(wayback, "restore") as restore, \
                mock.patch.dict(os.environ), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(said):
            os.environ.pop("CLAUDECODE", None)
            with versions.only_one(self.config()):
                self.assertEqual(wayback.main(["--apply"]), 2)
            self.assertIn("a change of version is being made", said.getvalue())
            restore.assert_not_called()
            self.assertEqual(wayback.main(["--apply"]), 0, said.getvalue())
        restore.assert_called_once()
        self.assertIn(os.path.realpath(os.path.join(versions.folder(self.config()), "lock")), point["owner_records"], "it is one lock, before and after")

    def test_a_space_whose_newest_commit_cannot_be_read_is_not_green(self):
        self.start()
        repo = self.files("store", {"a.py": ""})
        head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        os.unlink(os.path.join(repo, ".git", "objects", head[:2], head[2:]))
        self.assertIn("git cannot read its branch main", versions.suite(self.config(), "store", self.now()["rooms"]["builders"], os.path.join(self.root, "log"), 1) or "")

    def test_a_changed_list_kept_in_the_vault_is_set_aside_outside_it(self):
        self.write_config('\n[ops]\nconda_envs_dir = "%s"\n\n[versions]\nfree_gb = 0\nfile = "%s"\n' % (
            self.envs, os.path.relpath(os.path.join(self.vault, "versions.toml"), self.root)))
        listed = versions.list_path(self.config())
        for text in ("a\n", "b\n"):
            with open(listed, "w") as h:
                h.write(text)
            if text == "a\n":
                folder, point = self.point()
        wayback.restore(point, folder, out=lambda line: None)
        with open(listed) as h, open(os.path.join(self.root, "versions.toml.undone")) as was:
            self.assertEqual((h.read(), was.read()), ("a\n", "b\n"))

    def test_a_library_of_the_project_s_own_never_comes_from_an_index_instead(self):
        self.start()                                 # cogs, which clock brings, is said to be built from the space parts
        state = versions.read_state(self.config())
        got = state["now"]["list"]
        got["libraries"]["cogs"], got["own"]["cogs"] = got["brought"].pop("cogs"), "parts"
        for rooms in (["builders"], ["builders", "readers"]):
            for room in rooms:
                got["rooms"][room] = ["clock", "cogs"]
            versions.write_state(self.config(), state)
            with self.assertRaisesRegex(versions.Red, "without cogs, the project's own"):
                versions.change(self.config(), "wo7", {"libraries": {"cogs": None}, "rooms": None, "space": None})
        got["rooms"] = {"builders": ["cogs"], "readers": ["clock"]}
        versions.write_state(self.config(), state)
        with self.assertRaisesRegex(versions.Red, "cogs cannot be taken out: another library in readers's environment brings it"):
            versions.change(self.config(), "wo7", {"libraries": {"cogs": None}, "rooms": None, "space": None})

    def test_an_environment_in_use_is_no_half_of_a_stopped_change(self):
        self.start()
        env = self.now()["rooms"]["builders"]
        state = versions.read_state(self.config())
        state["making"] = {"order": "wo7", "envs": [env], "n": 1, "at": 0}
        with mock.patch.object(versions, "used_by", lambda config, env: [(7, "clockd")]):
            versions.recover(self.config(), state)
        self.assertTrue(os.path.isdir(os.path.join(self.envs, env)))
        self.assertNotIn("making", versions.read_state(self.config()))

    def test_a_new_environment_takes_no_number_that_is_there(self):
        self.start()
        there = os.path.join(self.envs, "toyworks_builders__5")
        subprocess.run(["cp", "-a", os.path.join(self.envs, self.now()["rooms"]["builders"]), there], check=True)
        state = versions.read_state(self.config())
        got = versions.change(self.config(), None, {"libraries": {"clock": "2.0"}, "rooms": None, "space": None})
        self.assertEqual(self.now()["rooms"]["builders"], "toyworks_builders__6", (state.get("last"), got))
        self.assertTrue(os.path.isdir(there))

    def test_a_library_taken_off_earlier_is_still_the_project_s_own(self):
        self.start()
        state = versions.read_state(self.config())
        state["now"]["gone"] = ["cogs"]                     # taken out by a change before, when nothing brought it
        versions.write_state(self.config(), state)
        with self.assertRaisesRegex(versions.Red, "without cogs, the project's own"):
            versions.change(self.config(), "wo7", {"libraries": {"clock": "2.0"}, "rooms": None, "space": None})
        versions.change(self.config(), "wo8", {"libraries": {"cogs": "1.0"}, "rooms": ["builders", "readers"], "space": None})
        self.assertEqual(self.now()["gone"], [], "an index's again, by name")
        versions.go_back(self.config())
        self.assertEqual(self.now()["gone"], ["cogs"], "it goes back with its list")


class BetweenTwoTasks(unittest.TestCase):
    """A change of version, which is of no task, between the orders of two."""

    def rec(self, **version):
        orders = {"wo1": {"id": "wo1", "task": "a", "status": "held", "after": ["wo2"]},
                  "wo2": dict({"id": "wo2", "kind": "version", "status": "held", "after": ["wo3"]}, **version),
                  "wo3": {"id": "wo3", "task": "b", "status": "open"}}
        return types.SimpleNamespace(orders=orders, tasks={"a": {"front": {}}, "b": {"front": {}}}, questions={}, runs={}, goals={}, phases={})

    def test_a_task_waits_on_what_the_change_it_waits_on_does(self):
        import closing
        self.assertEqual(closing.Standing(self.rec())._waits(), {"a": {"b"}, "b": set()})
        self.assertEqual(closing.Standing(self.rec(status="withdrawn"))._waits(), {"a": set(), "b": set()})

    def test_one_given_up_blocks_nothing(self):
        import score
        rec = self.rec(status="withdrawn")
        self.assertEqual(score._edges(rec, rec.orders["wo1"]), ([], False))
        self.assertEqual(score._edges(self.rec(), rec.orders["wo1"]), (["wo2"], False))


if __name__ == "__main__":
    unittest.main()
