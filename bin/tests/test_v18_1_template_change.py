#!/usr/bin/env python3
"""The review of #34 (item 1): an install across a settings template change. The handed-over installer is the target
release's code, but the kit's checkout still stands at the old release until the install checks it out: what the
install writes must come from the target's templates, and nothing is written to a settings file or its record until
the checkout and the root parts have succeeded.

The v18.1 rehearsal's toy (its kit one tree tagged at each release) gains one more release, v18.1, whose
orchestrator template carries a new key and whose manifest checks for it; the checkout stays at v17.

v19.3 (K1): the orchestrator's table is read as retired, so the template that changes is the inspector's (R.HALF, the
agent whose settings the rehearsal half-writes): the same mechanics on a live type.

    python3 -m unittest discover -s bin/tests -p 'test_v18_1_template_change.py'
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetkit_catchup_v18_1 as R  # noqa: E402

PROBE = ("x_kit_probe", "the new release")
MANIFEST = '''release = "v2.18.1"
closes = []

[[change]]
what = "the inspector's settings carry the new release's key"
agents = "type:inspector"
path = "{dir}/.claude/settings.json"
check = "settings_value"
key = "%s"
expect = '"%s"'
''' % PROBE


class TemplateChange(R.FirstFactory):
    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "main")                          # the tip, v18
        path = os.path.join(self.kit, "agents", "inspector", "settings.template.json")
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(text.replace('"autoCompactWindow": "{{context}}",',
                                 '"autoCompactWindow": "{{context}}",\n  "%s": "%s",' % PROBE, 1))
        import shutil
        for top, dirs, _ in os.walk(self.kit):                     # bytecode the toy's runs left: never in a release
            for d in [d for d in dirs if d == "__pycache__"]:
                shutil.rmtree(os.path.join(top, d))
        self.commit("v2.18.1", manifest=True, text=MANIFEST)
        self.git("checkout", "-q", "--detach", "v2.17.0")               # where the factory's checkout stands

    def snapshot(self):
        out = {}
        for stem in R.V18.TYPES:
            d = self.P("vault" if stem == "keeper" else stem)
            for path in (os.path.join(d, ".claude", "settings.json"), self.P("_tools/fleet/settings/%s.json" % stem)):
                try:
                    with open(path) as h:
                        out[path] = h.read()
                except FileNotFoundError:
                    out[path] = None
        return out

    def test_the_install_writes_what_the_target_release_gives(self):
        code, out = self.kit_cmd("v2.18.1", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.assertEqual(self.settings(R.HALF).get(PROBE[0]), PROBE[1], "the target's template, not the old checkout's")
        self.assertEqual(self.settings(R.HALF), self.desired(R.HALF))
        self.assertEqual([p for p in self.window_paths() if p.endswith("settings.json")], [], "the window lists no settings")
        self.assertNotIn("edited by hand", out)
        self.assertNotIn("Go on", out)
        self.do_the_window()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in out.splitlines() if "FAIL" in l) or out[-2000:])

    def test_a_failed_checkout_changes_no_settings_file_or_record(self):
        before = self.snapshot()
        open(os.path.join(self.kit, ".git", "index.lock"), "w").close()      # git checkout cannot take the index
        self.addCleanup(lambda: os.path.exists(os.path.join(self.kit, ".git", "index.lock")) and
                        os.remove(os.path.join(self.kit, ".git", "index.lock")))
        code, out = self.kit_cmd("v2.18.1", "--yes")
        self.assertNotEqual(code, 0, out[-2000:])
        self.assertNotIn("edited by hand", out)
        self.assertIn("git checkout v2.18.1 failed", out, "it stops at the checkout, not before")
        self.assertEqual(self.snapshot(), before, "the install stopped before its writes")

    def test_failed_root_parts_change_no_settings_file_or_record(self):
        before = self.snapshot()
        open(os.path.join(self.tmp, "sudo-fails"), "w").close()
        code, out = self.kit_cmd("v2.18.1", "--yes")
        self.assertNotEqual(code, 0, out[-2000:])
        self.assertNotIn("edited by hand", out)
        self.assertNotIn("settings %s: written" % R.HALF, out, "it stops at a root part, before the settings")
        self.assertEqual(self.snapshot(), before, "the install stopped before its writes")

    def test_a_check_the_kit_s_own_settings_would_fail_is_the_kit_s_defect(self):
        # a release whose manifest asks of the inspector's settings what its own template does not give
        self.git("checkout", "-q", "main")
        self.commit("v2.18.2", manifest=True, text=MANIFEST.replace("v2.18.1", "v2.18.2").replace(PROBE[1], "not what it gives"))
        self.git("checkout", "-q", "--detach", "v2.17.0")
        before = self.snapshot()
        for args in (("v2.18.2", "--yes"), ("v2.18.2",)):
            code, out = self.kit_cmd(*args, stdin="y\n")
            self.assertEqual(code, 2, out[-2000:])
            self.assertIn("report it to the kit", out)
            self.assertNotIn("edited by hand", out)
            self.assertNotIn("Go on", out, "never the owner's to answer")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.release(), "v2.17.0")


for _name in dir(R.FirstFactory):          # the rehearsal's own tests run once, in their own file
    if _name.startswith("test_"):
        setattr(TemplateChange, _name, None)


if __name__ == "__main__":
    unittest.main()
