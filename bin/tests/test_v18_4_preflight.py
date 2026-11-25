#!/usr/bin/env python3
"""v18.4 (K3): a preflight when a request is filed, and a run environment that is written down.

  resolve   each command of the block resolves: on the runner's own PATH, or as an absolute path that exists and can
            be run; the refusal names the command and says to give its full path
  folder    cwd: exists (as before); a reinstall's check: resolves the same way
  passes    a construct the scanner cannot follow (a command named at run time) is filed, for the owner to read
  services  a user-service command (systemctl --user, journalctl --user) run as a user whose runtime folder exists gets
            that folder and its bus address, and nothing else is added
  page      mail/README.md, beside the request template, says what the run environment holds, word for word what execute sets

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_preflight.py'
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402

KIT = T.KIT


class Preflight(T.Console):
    def setUp(self):
        super().setUp()
        sys.path[:0] = [p for p in (T.BIN, os.path.join(KIT, "hooks")) if p not in sys.path]
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)

    def parse(self, block, extra=""):
        import factory_config
        import fleetruns
        text = T.request(cwd=self.P("builders"), user=self.user, block=block, extra=extra)
        name = "2026-10-29-builders-clock-t2-%s-a-run.md" % T.WO
        return fleetruns.parse_bytes(factory_config.load(self.toml), name, text.encode(), writing=True)

    def refused(self, block, extra=""):
        import fleetruns
        with self.assertRaises(fleetruns.Invalid) as got:
            self.parse(block, extra)
        return str(got.exception), got.exception.fix

    def test_a_bare_command_not_on_the_runner_s_path_is_refused_with_the_fix(self):
        problem, fix = self.refused("cd /tmp\nfrobnicate-xyz --go\n")
        self.assertIn("frobnicate-xyz", problem)
        self.assertIn("full path", fix)

    def test_the_same_by_its_full_path_passes(self):
        tool = self.P("builders/frobnicate-xyz")
        with open(tool, "w") as h:
            h.write("#!/bin/sh\n")
        os.chmod(tool, 0o755)
        self.parse("%s --go\n" % tool)

    def test_a_full_path_that_does_not_exist_is_refused(self):
        problem, _ = self.refused("/opt/nowhere/frobnicate-xyz --go\n")
        self.assertIn("frobnicate-xyz", problem)

    def test_builtins_functions_and_commands_on_the_path_pass(self):
        self.parse("cd /tmp\nexport A=1\nshow() { ls; }\nshow\nfor f in a b; do echo $f; done\ntrue\n")

    def test_a_missing_folder_is_refused(self):
        import factory_config
        import fleetruns
        text = T.request(cwd=self.P("nowhere"), user=self.user)
        with self.assertRaises(fleetruns.Invalid):
            fleetruns.parse_bytes(factory_config.load(self.toml), "2026-10-29-builders-clock-t2-%s-a-run.md" % T.WO,
                                  text.encode(), writing=True)

    def test_a_check_that_does_not_resolve_is_refused(self):
        problem, fix = self.refused("ls\n", extra="kind: reinstall\ncheck: nosuchcheck-xyz --list\n")
        self.assertIn("nosuchcheck-xyz", problem)
        self.assertIn("check:", problem)

    def test_a_construct_the_scanner_cannot_follow_is_filed(self):
        self.parse('"$TOOL" run\n')

    def test_the_console_s_own_reading_is_unchanged(self):
        import factory_config
        import fleetruns
        text = T.request(cwd=self.P("builders"), user=self.user, block="frobnicate-xyz --go\n")
        fleetruns.parse_bytes(factory_config.load(self.toml), "2026-10-29-builders-clock-t2-%s-a-run.md" % T.WO,
                              text.encode())          # a request already waiting is untouched: the console reads it

    def test_a_user_service_command_gets_the_runtime_folder_and_bus_and_nothing_else(self):
        import fleetruns
        runtime = os.path.join(self.tmp, "run-user")
        os.makedirs(os.path.join(runtime, str(os.getuid())))
        base = fleetruns.run_environment("ls\n", self.user, runtime_root=runtime)
        self.assertEqual(sorted(base), sorted(fleetruns.RUN_ENV))
        env = fleetruns.run_environment("systemctl --user restart the-service\n", self.user, runtime_root=runtime)
        mine = os.path.join(runtime, str(os.getuid()))
        self.assertEqual(env["XDG_RUNTIME_DIR"], mine)
        self.assertEqual(env["DBUS_SESSION_BUS_ADDRESS"], "unix:path=%s/bus" % mine)
        self.assertEqual(set(env) - set(base), {"XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS"})
        none = fleetruns.run_environment("journalctl --user -u x\n", self.user, runtime_root=os.path.join(self.tmp, "no"))
        self.assertEqual(sorted(none), sorted(base), "no runtime folder: nothing added")

    def test_the_page_names_the_same_variables_as_execute(self):
        import fleetruns
        with open(os.path.join(KIT, "mail", "README.md")) as h:      # where the run request's template is described
            text = h.read()
        line = [l for l in text.splitlines() if l.startswith("The block runs with ")]
        self.assertEqual(len(line), 1, "one place says what the run environment holds")
        named = re.findall(r"`([A-Z_]+)`", line[0])
        self.assertEqual(named, list(fleetruns.RUN_ENV) + list(fleetruns.USER_SERVICE_ENV))
        self.assertIn("`%s`" % fleetruns.RUN_PATH, line[0])


if __name__ == "__main__":
    unittest.main()
