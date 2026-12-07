"""v19.1 (Release): the CHANGELOG's entry, the vault's one new line (from a cut of description, every rule kept), the
orchestrator's number by board command, the board's method page (not read at start), `[board]` in factory.toml.md,
and the manifest by agent type.

    python3 -m unittest discover -s tests -p 'test_v19_1_release.py'
"""
import os
import re
import subprocess
import sys
import tomllib
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "bin"), os.path.join(REPO, "hooks")]


def read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as h:
        return h.read()


def flat(text):
    return " ".join(text.split())


def entry():
    text = read("CHANGELOG.md")
    start = text.index("\n## v19.1\n")
    return text[start:text.index("\n## ", start + 5)]


def bold(text):
    return {flat(b) for b in re.findall(r"\*\*(.+?)\*\*", text, re.S)}


class TheEntry(unittest.TestCase):
    def test_the_row_and_the_sections(self):
        self.assertRegex(read("CHANGELOG.md"), r"(?m)^\| v19\.1 \| at the tag \| The board is one record ")
        for name in ("What changed", '"Nobody sets a task\'s state" waits for v19.2', "Defaults one edit can undo",
                     "What no hook enforces", "What each agent will notice", "Upgrading from v19"):
            self.assertIn("\n### %s" % name, entry())

    def test_every_default_one_edit_can_undo(self):
        text = flat(entry())
        for key in ("board.held_limit_hours = 24", "board.denial_note_words = 150", "[board.may]"):
            self.assertIn(key, text)

    def test_the_owner_s_call_on_task_state(self):
        text = flat(entry())
        self.assertIn("Only a task with at least one order is compared;", text)
        self.assertIn("a count that opens", text)
        self.assertIn("The worked-out state takes over in v19.2.", text)

    def test_the_upgrading_list_in_order(self):
        text = flat(entry()[entry().index("### Upgrading from v19"):])
        at = [text.find(w) for w in ("factory down", "factory apply kit v19.1", "factory verify", "factory up",
                                     "factory-monitor.sh")]
        self.assertNotIn(-1, at)
        self.assertEqual(at, sorted(at))


class TheCharters(unittest.TestCase):
    def test_the_vault_keeps_every_rule_it_had_and_gains_one_line(self):
        try:
            old = subprocess.run(["git", "-C", REPO, "show", "v19:agents/vault/charter.md"], capture_output=True,
                                 text=True, check=True).stdout
        except subprocess.CalledProcessError:
            self.skipTest("no v19 tag in this checkout (CI fetches none)")
        new = read("agents/vault/charter.md")
        import test_v19_2_pages as V19_2        # v19.2 lists what it replaced, with reasons
        self.assertEqual({b for b in bold(old) - bold(new) if not V19_2.removed_by_v19_2("agents/vault/charter.md", b)},
                         set(), "every rule kept, word for word")
        # v19.3 (K8): the planner writes the board; the vault still changes it only with `factory board`
        self.assertIn("**The board is the kit's record:** the planner writes its goals, tasks and requirements", flat(new))
        self.assertIn("rank them with `factory board`.", flat(new))

    def test_the_vault_s_cut_and_its_cap(self):
        new = read("agents/vault/charter.md")
        self.assertNotIn("where it cannot read the notes", flat(new))
        self.assertLess(len(new.split()), 1500)

    def test_the_orchestrator_takes_its_number_by_board_command(self):
        text = read("agents/planner/charter.md")       # v19.3 (K1): the planner writes the orders now
        self.assertIn("`factory board add order", text)
        self.assertNotIn("factory order new", text)
        self.assertLess(len(text.split()), 1500)
        self.assertNotIn("factory order new", read("bin/letters/rejected-twice.md"))   # v19.2: the kit's own letter


class TheMethodPage(unittest.TestCase):
    def test_it_names_every_move_and_every_command(self):
        import board
        import factory_config
        text = read("method/board.md")
        self.assertLess(len(text.split()), 2000)
        for (frm, to), _ in board.MOVES.items():
            self.assertRegex(text, r"\| %s \| %s \|" % (frm, to))
        for name in factory_config.BOARD_COMMANDS + ("jobs", "show"):
            self.assertIn("`%s" % name.split()[0], text, name)

    def test_it_is_not_read_at_start(self):
        for kind in ("vault", "planner", "inspector", "trade", "millwright"):       # v19.3: the planner
            governs = read("agents/%s/charter.md" % kind)
            head = governs[governs.find("## What governs"):]
            head = head[:head.find("\n## ", 5)]
            self.assertNotIn("method/board.md", head, kind)

    def test_the_settings_page_and_the_manifest(self):
        page = read("docs/build/factory.toml.md")
        for key in ("`held_limit_hours`", "`denial_note_words`", "`may`"):
            self.assertIn(key, page[page.index("## `[board]`"):])
        manifest = tomllib.loads(read("upgrades/v19.1.toml"))
        self.assertEqual(manifest["release"], "v19.1")
        self.assertEqual(sorted(c["agents"] for c in manifest["change"]), ["type:orchestrator", "type:vault"])


if __name__ == "__main__":
    unittest.main()
