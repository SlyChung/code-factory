"""v20.3 (K4): the read hook never fails on a folder it cannot fix.

In the inspector's own session a `cd` to a folder the command text does not fix (`cd "$R" && git status`, `cd -`,
`popd`) ended in a TypeError, shown as a failed hook: it failed closed, so nothing got through, but the inspector was
told the hook broke. It now refuses with the rule's own line, saying the command runs in a folder the text does not
fix and that a literal path is the way through, as the vault's judge does. A sweep of `cd` forms through every reader
ends in no failed hook.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v19_4_inspector as I  # noqa: E402

FAILED = "the read hook itself failed"
REPORTED = ('cd "$R" && git status', "cd - && git status", "popd && git log --oneline -3")
SWEEP = ('cd "$R"', 'cd "$R" && ls', 'cd "$R"; cat notes.md', "cd $(pwd) && ls", "cd `pwd` && ls", "cd -",
         "cd - && ls", "popd", "popd && ls", 'pushd "$R" && ls', 'cd ~"$U" && ls', "cd ${R:-/tmp} && ls",
         'cd "$R" && git log --oneline -3', 'cd "$R" && factory board show x', "cd && ls", "cd ~ && ls",
         'cd "$R" || exit 1; ls', '(cd "$R" && ls)', 'cd "$R" && cd sub && ls')
READERS = ("inspector", "vault", "shop", "planner", "millwright")


class UnfixedFolder(I.Inspector):
    def test_the_reported_commands_refuse_with_the_rule_s_line(self):
        for command in REPORTED:
            with self.subTest(command=command):
                err = self.refused("inspector", "Bash", {"command": command}, "INSPECTOR_OWN")
                self.assertNotIn(FAILED, err)
                self.assertIn("does not fix", err)
                self.assertIn("literal path", err)

    def test_a_sweep_of_cd_forms_through_every_reader_never_fails_the_hook(self):
        for agent in READERS:
            for command in SWEEP:
                with self.subTest(agent=agent, command=command):
                    code, err = self.run_hook(agent, "Bash", {"command": command})
                    self.assertIn(code, (0, 2), err)
                    self.assertNotIn(FAILED, err)

    def test_an_assignment_after_an_unfixed_cd_is_refused_even_on_factory_or_ls(self):
        """The review of #53: `factory` and `ls` after an unfixed `cd` skipped the values check; refused, fail closed."""
        shop = self.P("shop")
        for command in ('cd "$R" && GIT_DIR=%s/.git factory board show x' % shop, 'cd - && GIT_DIR=%s/.git ls' % shop,
                        'cd "$R" && X=y factory board jobs inspector'):
            with self.subTest(command=command):
                self.refused("inspector", "Bash", {"command": command}, "INSPECTOR_OWN")
        self.allowed("inspector", "Bash", {"command": 'cd "$R" && factory board jobs inspector'})

    def test_a_literal_path_is_the_way_through(self):
        self.allowed("inspector", "Bash", {"command": "cd %s && git status" % self.P("factory/inspector")})


if __name__ == "__main__":
    unittest.main()
