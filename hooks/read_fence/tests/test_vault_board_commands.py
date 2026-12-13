#!/usr/bin/env python3
"""The vault runs the board commands its charter names (package 10, #50's review, item 11 / C45). Since v19.1 the
vault works its job list with `factory board` (jobs, pick, done, gap escalate, set ...), and since v19.3 it applies a
change order with `factory spec apply`; its read hook let through `factory check vault` alone, so every one of them was
refused. The hook now lets `factory board ...` through for the vault (the board's own `[board.may]` decides which the
vault may run, and no board option reads a file it names), and `factory spec apply <change-order> [--dry-run]` with
the change order a bare name or a path inside the mail folder (the command itself refuses any other). Everything else
of `factory` stays refused, as do the board's words computed at run time.

    python3 -m unittest discover -s hooks/read_fence/tests -p 'test_vault_board_commands.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_read_fence as T  # noqa: E402


class VaultBoard(T.ReadFence):
    def test_the_board_commands_its_charter_names_run(self):
        order = "wo-%d" % 7                       # an invented order, never a concrete number in the text
        for command in ("factory board jobs vault", "factory board pick " + order, "factory board done " + order,
                        'factory board gap escalate gap-3 --why "no way back"', "factory board unplanned",
                        "factory board idle vault", "factory board show " + order):
            with self.subTest(command=command):
                self.allowed("vault", "Bash", {"command": command})

    def test_spec_apply_with_a_letter_in_the_mail_folder_runs(self):
        for command in ("factory spec apply 2026-10-29-shop-clock-t2-q.md --dry-run",
                        "factory spec apply %s" % self.P("mail/vault/2026-10-29-shop-clock-t2-q.md")):
            with self.subTest(command=command):
                self.allowed("vault", "Bash", {"command": command})

    def test_spec_apply_on_a_path_outside_the_mail_folder_is_refused(self):
        for command in ("factory spec apply %s" % self.P("shop/app.py"), "factory spec apply ../shop/app.py",
                        "factory spec apply a.md b.md", "factory spec apply"):
            with self.subTest(command=command):
                self.refused("vault", "Bash", {"command": command}, "VAULT_BASH")

    def test_the_rest_of_factory_stays_refused(self):
        for command in ("factory up", "factory apply kit v20", "factory table check %s" % self.P("shop/app.py"),
                        "factory board jobs $WHO", "factory spec show"):
            with self.subTest(command=command):
                self.refused("vault", "Bash", {"command": command}, "VAULT_BASH")


class VaultProvisional(T.ReadFence):
    """The rulings of 2026-12-08 (evening), 8: working-with-the-owner.md tells the vault to run `factory check vault
    --provisional` (each design session's provisional decisions, read-only); the hook refused it as an unlisted
    option. It runs alone, as fleetcheck takes it, and nothing else rides on it."""

    def test_check_vault_provisional_runs(self):
        self.allowed("vault", "Bash", {"command": "factory check vault --provisional"})

    def test_with_json_it_is_refused_saying_it_runs_alone(self):
        """The sixth review of #48 (5): fleetcheck takes --provisional alone; with --json it ran an ordinary check
        with --provisional as a path. The rulings of 2026-12-10 (5): refuse the pair, saying so."""
        for command in ("factory check vault --provisional --json", "factory check vault --json --provisional"):
            with self.subTest(command=command):
                code, err = self.run_hook("vault", "Bash", {"command": command})
                self.assertEqual(code, 2, command)
                self.assertIn("alone", err)

    def test_it_takes_no_path_and_no_other_option(self):
        for command in ("factory check vault --provisional Home.md", "factory check vault --provisional --misses x",
                        "factory check vault --provisional %s" % self.P("shop/app.py"),
                        "factory check vault --provisional; cat %s" % self.P("shop/app.py")):
            with self.subTest(command=command):
                code, err = self.run_hook("vault", "Bash", {"command": command})
                self.assertEqual(code, 2, command)


if __name__ == "__main__":
    unittest.main()
