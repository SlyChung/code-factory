#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): the versions beside what the other lines brought: the tracker's reading of secrets, and the way back.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_joined.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_versions_change import Made  # noqa: E402

import outgoing  # noqa: E402
import versions  # noqa: E402
import wayback  # noqa: E402


class ReviewTwentyEight(Made):
    def test_what_a_session_runs_on_is_no_secret(self):
        with open(os.path.join(os.path.dirname(HERE), "factory-up")) as h:
            name = next(line for line in h if '"$ENV_AT"' in line and "put " in line).split('$name', 1)[1].split('"')[0]
        launch = os.path.join(self.root, "_tools", "launch")
        os.makedirs(launch, exist_ok=True)
        with open(os.path.join(launch, "builders" + name), "w") as h:
            h.write("/envs/ceramics\n")
        self.assertEqual(versions.session_env(self.config(), "builders"), "ceramics")
        self.assertIsNone(outgoing.refusal(self.config(), "it runs on /envs/ceramics"))

    def test_the_way_back_leaves_the_record_of_the_versions(self):
        config = self.config()
        self.assertIn(os.path.realpath(versions.folder(config)), wayback.owner_folders(config))
        os.makedirs(versions.folder(config), exist_ok=True)
        with open(versions.state_path(config), "w") as h:
            h.write("{}")
        self.assertEqual(wayback.left_open({"kit": self.root, "owner_folders": wayback.owner_folders(config)}, "HEAD"), [], "no key")

    def test_a_new_environment_takes_no_number_that_is_there(self):
        self.start()
        there = os.path.join(self.envs, "toyworks_builders__5")
        subprocess.run(["cp", "-a", os.path.join(self.envs, self.now()["rooms"]["builders"]), there], check=True)
        state = versions.read_state(self.config())
        got = versions.change(self.config(), None, {"libraries": {"clock": "2.0"}, "rooms": None, "space": None})
        self.assertEqual(self.now()["rooms"]["builders"], "toyworks_builders__6", (state.get("last"), got))
        self.assertTrue(os.path.isdir(there))


if __name__ == "__main__":
    unittest.main()
