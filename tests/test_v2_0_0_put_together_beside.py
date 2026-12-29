"""v2.0.0 (part 6, K2): an older factory on the machine a new one is put together on. What it runs in, and the rest of its tests:
test_v2_0_0_put_together.py."""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_put_together as P  # noqa: E402
T, tree = P.T, P.tree


class Beside(P.Made):
    def test_an_older_factory_beside_it_is_untouched_and_out_of_reach(self):
        root = self.older()
        before = tree(root)
        self.ok(self.put())
        while not self.state().get("ended"):
            self.step()
            self.assertFalse([s for s in self.state()["steps"].values() if s.get("wrong")], self.state()["steps"])
        self.assertEqual(tree(root), before)
        with open(self.tmux) as h:
            self.assertEqual(json.load(h), ["old-shop", "toyworks-millwright"])
        with open(self.log) as h:
            self.assertNotIn("old-", h.read().replace("old-project", ""), "no tmux command named its session")
        with open(self.tabs) as h:
            self.assertIn("* * * * * true # code-factory lookout: older", h.read().splitlines())
        with open(os.path.join(self.lib, "factories.json")) as h:
            registry = json.load(h)["factories"]
        self.assertEqual(registry["older"]["release"], "v8")
        shop = os.path.join(self.root, "shop")
        for tool, inp in (("Read", {"file_path": os.path.join(root, "shop", "till.py")}), ("Bash", {"command": "ls %s/mail" % root})):
            r = subprocess.run([sys.executable, os.path.join(self.lib, "dispatch.py")], input=json.dumps(
                {"tool_name": tool, "tool_input": inp, "cwd": shop}), capture_output=True, text=True, env=dict(self.env, CLAUDE_PROJECT_DIR=shop))
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("REACH", r.stderr)
        # a link out of a room is found by the check, and the step does not pass
        os.symlink(os.path.join(root, "shop"), os.path.join(shop, "store", "lib"))
        r = self.factory("check", "reach")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("lib", r.stdout)


if __name__ == "__main__":
    unittest.main()
