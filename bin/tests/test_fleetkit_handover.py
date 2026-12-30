#!/usr/bin/env python3
"""v16 (K1): an older installer never judges a newer release's manifest. `factory apply kit vN` runs from the kit
checkout as it stands, so before v16 the release a factory was on validated the manifests of the releases it installed:
a manifest using a check or placeholder new in its own release was refused ("check must be one of"). Now, when the
running code is not the target release's, the run hands over to the target's own installer, exported from its tag,
before anything else is judged; the checkout moves only once that code's checks pass and the owner says yes.

A toy kit with three tags: v1 and v2 are this kit's code; v3's installer also knows a check, `toy_check`, that v3's
manifest uses and v2's code does not know.

    python3 -m unittest discover -s bin/tests -p 'test_fleetkit_handover.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # tests/test_bin.py loads this file by its path
import test_fleetkit as T  # noqa: E402

V3_MANIFEST = """release = "v2.3.0"

[[change]]
what = "a check only v2.3.0's installer knows"
agents = "type:trade"
path = "{dir}/CLAUDE.md"
check = "toy_check"
expect = "x"
"""


class Handover(T.Kit):
    def setUp(self):
        super().setUp()
        self.commit("v2.2.0")
        fleetkit = os.path.join(self.kit, "bin", "fleetkit.py")
        with open(fleetkit) as h:
            text = h.read()
        text = text.replace('CHECKS = ("first_line",', 'CHECKS = ("toy_check", "first_line",', 1)
        text = text.replace('    if change["check"] == "exists":\n        return None',
                            '    if change["check"] in ("exists", "toy_check"):\n        return None', 1)
        self.assertIn("toy_check", text)
        with open(fleetkit, "w") as h:
            h.write(text)
        self.commit("v2.3.0", manifest=True, text=V3_MANIFEST)
        self.git("checkout", "-q", "--detach", "v2.2.0")
        self.do_the_changes()

    def head(self):
        return self.git("rev-parse", "HEAD").strip()

    def tag(self, release):
        return self.git("rev-parse", "%s^{commit}" % release).strip()

    def test_the_middle_tag_s_installer_runs_the_newest_s_and_accepts_its_check(self):
        code, out = self.kit_cmd("v2.3.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("v2.3.0's own installer", out)
        self.assertNotIn("check must be one of", out)
        self.assertEqual(self.head(), self.tag("v2.3.0"))
        self.assertEqual(self.release(), "v2.3.0")

    def test_without_the_hand_over_v2_s_code_refuses_v3_s_manifest(self):
        code, out = self.kit_cmd("v2.3.0", "--yes", env_extra={"FACTORY_KIT_HANDOVER": "v2.3.0",
                                                           "FACTORY_KIT_CHECKOUT": self.kit})
        self.assertEqual(code, 2, out)
        self.assertIn("check must be one of", out, "the fault the hand-over fixes: v2.2.0's code judging v2.3.0's manifest")
        self.assertEqual(self.head(), self.tag("v2.2.0"))

    def test_a_refusal_by_the_target_s_code_leaves_the_checkout_where_it_was(self):
        os.makedirs(self.P("_tools/fleet"), exist_ok=True)
        with open(self.P("_tools/fleet/update-window.json"), "w") as h:
            h.write('{"release": "v2.1.0", "agent": "wright", "paths": [], "expires_at": 0}')
        code, out = self.kit_cmd("v2.3.0", "--yes")
        self.assertEqual(code, 2, out)
        self.assertIn("v2.3.0's own installer", out)
        self.assertIn("an update window is already open", out)
        self.assertEqual(self.head(), self.tag("v2.2.0"))
        self.assertEqual(self.release(), "v2.0.0")

    def test_not_yes_leaves_the_checkout_where_it_was(self):
        code, out = self.kit_cmd("v2.3.0", stdin="n\n")
        self.assertEqual(code, 2, out)
        self.assertIn("v2.3.0's own installer", out)
        self.assertEqual(self.head(), self.tag("v2.2.0"))

    def test_the_target_s_own_code_does_not_hand_over(self):
        self.git("checkout", "-q", "--detach", "v2.3.0")             # a checkout already at the target, as the v16 entry asks
        code, out = self.kit_cmd("v2.3.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertNotIn("own installer", out)
        self.assertEqual(self.head(), self.tag("v2.3.0"))

    def test_a_downgrade_runs_the_target_s_code_too(self):
        self.git("checkout", "-q", "--detach", "v2.3.0")
        self.assertEqual(self.kit_cmd("v2.3.0", "--yes")[0], 0)
        self.assertEqual(self.kit_cmd("forget")[0], 0)        # V20 (K5): the owner takes the way back away
        code, out = self.kit_cmd("v2.2.0", "--yes", "--downgrade")
        self.assertEqual(code, 0, out)
        self.assertIn("v2.2.0's own installer", out)
        self.assertEqual(self.head(), self.tag("v2.2.0"))
        self.assertEqual(self.release(), "v2.2.0")

    def test_the_run_log_says_it_handed_over(self):
        self.assertEqual(self.kit_cmd("v2.3.0", "--yes")[0], 0)
        with open(self.P("data/primary/fleet-ops/fleet-ops.log")) as h:
            log = h.read()
        self.assertIn("handed over to v2.3.0", log)


if __name__ == "__main__":
    unittest.main()
