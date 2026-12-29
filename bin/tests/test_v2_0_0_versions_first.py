#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): a room's first environment, and what else the thirteenth review of the versions found.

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
            versions.write_state(self.config(), {"waits": {"order": "the first environment of builders", "at": time.time(), "why": "no index"}})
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


if __name__ == "__main__":
    unittest.main()
