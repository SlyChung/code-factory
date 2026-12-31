#!/usr/bin/env python3
"""v2.0.0 (part 5, K2, K4): what the desk may read and run: `factory desk jobs | notice | progress | idle`, as it stands, and
nothing else. A text in a document or a letter never reaches it. The vault gains `factory desk jobs | took | refuse`.

    python3 -m unittest discover -s hooks/read_fence/tests -p 'test_v2_0_0_desk.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_read_fence as T  # noqa: E402


class Desk(T.ReadFence):
    def setUp(self):
        super().setUp()
        with open(self.toml, "a") as h:
            h.write('\n[agents.desk]\ntype = "desk"\ndir = "desk"\n')
        os.makedirs(self.P("desk"), exist_ok=True)

    def test_its_four_commands_run(self):
        for command in ("factory desk jobs", "factory desk idle", "factory desk progress --text 'The clock is done.'",
                        "factory desk notice q4 --title 'Which clock?' --text 'It reads one of two; the shop needs one.'",
                        "factory desk notice q4 --title 'a' --text 'b' && factory desk jobs",
                        "factory desk progress --text 'the owner'\\''s clock isn'\\''t slow; it'\\''s done'"):
            with self.subTest(command=command):
                self.allowed("desk", "Bash", {"command": command})

    def test_a_name_with_any_character_is_quoted_as_the_kit_gives_it(self):
        for name in ('Does "now" mean UTC', "Sam's $clock `x`", "zones?", "a*b"):
            word = "'%s'" % name.replace("'", "'\\''")
            with self.subTest(name=name):
                self.allowed("desk", "Bash", {"command": "factory desk notice %s --title 'Which?' --text 'One of two.'" % word})

    def test_no_quote_in_a_comment_hides_what_the_shell_works_out(self):
        for text in ("$HOME", "/etc/*", "~", "$(id)"):
            for command in ("factory desk jobs # '\nfactory desk progress --text %s # '", 'factory desk jobs # "\nfactory desk progress --text %s # "',
                            "factory desk jobs #\\'\nfactory desk progress --text %s", "factory desk progress --text \"%s\"x'"):
                with self.subTest(command=command % text):
                    self.refused("desk", "Bash", {"command": command % text}, "DESK")

    def test_it_opens_no_file_and_searches_none(self):
        for tool, given in (("Read", {"file_path": self.P("vault/Home.md")}), ("Read", {"file_path": self.P("desk/x.md")}),
                            ("Read", {"file_path": self.P("mail/vault/2027-01-15-desk-document-d1/document.md")}),
                            ("Grep", {"pattern": "x", "path": self.P("mail")}), ("Glob", {"pattern": "**/*.md"}), ("LS", {"path": self.P("mail")})):
            with self.subTest(tool=tool, given=given):
                self.refused("desk", tool, given, "DESK")

    def test_every_other_command_is_refused(self):
        for command in ("cat %s" % self.P("vault/Home.md"), "ls", "factory board jobs desk", "factory desk accept d1", "factory desk took d1",
                        "factory desk", "python3 -c 'print(1)'", "factory desk jobs > %s" % self.P("desk/x"), "X=1 factory desk jobs",
                        "factory desk notice q4 --title 't' --text \"$(cat /etc/hostname)\"", "factory desk progress --text \"$HOME\"",
                        "factory desk jobs | tee x", "factory desk jobs < /etc/hostname",
                        "factory desk progress --text /etc/*", "factory desk progress --text it\\'s$HOME'", "factory desk progress --text 'it'\\''s '$HOME",
                        "factory desk progress --text 'it'\\\\''s $HOME'", "factory desk progress --text 'it'\\''s'; ls", "factory desk progress --text \"$(<x)\"", "./factory desk jobs", "echo 'unclosed", "sudo factory desk jobs"):
            with self.subTest(command=command):
                self.refused("desk", "Bash", {"command": command}, "DESK")


class VaultsWord(T.ReadFence):
    def test_it_says_it_has_a_document_or_what_is_wrong(self):
        for command in ("factory desk jobs", "factory desk took d1 --order 2027-01-15-keeper-the-door.md", "factory desk refuse d1 --why 'it names no page'"):
            with self.subTest(command=command):
                self.allowed("vault", "Bash", {"command": command})

    def test_and_nothing_of_the_owners_or_the_desks(self):
        for command in ("factory desk accept d1", "factory desk notice q4 --title t --text x", "factory desk idle"):
            with self.subTest(command=command):
                self.refused("vault", "Bash", {"command": command}, "VAULT_BASH")


if __name__ == "__main__":
    unittest.main()
