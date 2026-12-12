"""v19.7: the release's CHANGELOG entry says what the code does, and its manifest.

The entry's "Rules no hook enforces yet" says how far the console holds a run's exit status (R1413, R1659), and the
entry's counts are the signed table's. Each type's upgrade note says what it will meet. upgrades/v19.7.toml names
agents by type only; on a fresh factory every change expands for every agent of the type that installs it, and a
factory made at the release already holds it all (every read-back passes), as the v19.4 release test walks its own.

    python3 tests/run_detached.py python3 -m unittest discover -s tests -p 'test_v19_7_release.py'
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"


def entry():
    text = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    return text.split("\n## v19.7\n", 1)[1].split("\n## v19.6\n", 1)[0] if "\n## v19.7\n" in text else ""


def manifest():
    with open(REPO / "upgrades" / "v19.7.toml", "rb") as h:
        return tomllib.load(h)


def part(heading):
    """The entry's section under `### heading`, as one line."""
    body = entry().split("\n### %s\n" % heading, 1)
    return " ".join(body[1].split("\n### ", 1)[0].split()) if len(body) == 2 else ""


class TheEntry(unittest.TestCase):
    def test_a_run_s_exit_status_is_said_to_be_held_only_for_a_literal_one_on_the_last_line(self):
        """The enforcement review, finding 1: R1413 and R1659 left the words as signed, and the console refuses only
        a literal `$?` (or `${?}`) on a block's last line; the entry says so and names a stronger check for later."""
        rest = part("Rules no hook enforces yet")
        for needle in ("R1413", "R1659", "`$?`", "`${?}`", "last line", "`rc=$?`", "`echo \"exit=$rc\"`",
                       "`bin/fleetruns.py`", "For a later brief:"):
            with self.subTest(needle=needle):
                self.assertIn(needle, rest)
        sys.path.insert(0, str(BIN))
        import fleetruns
        self.assertIsNotNone(fleetruns.EXIT_REPORT_RE.search('echo "exit=$?"'))
        self.assertIsNotNone(fleetruns.EXIT_REPORT_RE.search('echo "${?}"'))
        self.assertIsNone(fleetruns.EXIT_REPORT_RE.search('echo "exit=$rc"'), "the entry says this passes")


def step2():
    sys.path.insert(0, str(REPO / "tests"))
    import test_v19_7_step2
    return test_v19_7_step2


# A test that reads a definition's `tools:` line or a type's settings: it checks what holds the rule, statically.
STATIC = {"test_a_read_only_subagent_has_no_tool_that_writes", "test_review_and_triage_cannot_write",
          "test_each_type_s_settings_allow_its_own_subagents_only"}


class TheEntrysWords(unittest.TestCase):
    """The enforcement review, finding 6: three wordings, each now the table's and the code's."""

    def test_the_rules_held_by_their_words_alone_are_counted_from_the_table(self):
        S = step2()
        rows = S.signed_table_read()["rows"]
        alone = {k: sum(1 for r in rows if r["proposal"] == k and r["held"].startswith("prose only"))
                 for k in ("keep", "label")}
        kept = sum(1 for r in rows if r["proposal"] in ("keep", "label"))
        rest = part("Rules no hook enforces yet")
        self.assertIn("**{:,} kept rules and {:,} labels are held by their words alone** ({:,} of the {:,} kept rows"
                      .format(alone["keep"], alone["label"], alone["keep"] + alone["label"], kept), rest)

    def test_the_rows_whose_test_is_static_are_named(self):
        S = step2()
        static = sorted(r for r, shown in S.SHOWN.items() if {name for _, name in shown} <= STATIC)
        said = part("What changed, by charter and page").split("Rows by file:", 1)[1].split(" | ", 1)[0]
        self.assertIn("save for %d rows whose test is static" % (len(static) + 1), said)
        for rid in ["R0221"] + static:
            with self.subTest(row=rid):
                self.assertIn(rid, said)
        self.assertIn("R0221's subagent half", said)

    def test_the_vault_s_reader_loses_two_lines_and_its_mail_clerk_one(self):
        S = step2()
        t = S.signed_table_read()
        lost = {f: sorted(r["id"] for r in t["rows"] if r["file"] == f and S.applied_row(r, t)
                          and r["proposal"] == "to code")
                for f in ("agents/vault/reader.md", "agents/vault/mail-clerk.md")}
        self.assertEqual(lost, {"agents/vault/reader.md": ["R0566", "R0567"], "agents/vault/mail-clerk.md": ["R0558"]})
        vault = part("What each agent will notice").split("- **Vault:**", 1)[1].split(" - ", 1)[0]
        self.assertIn("Its reader loses two lines (R0566, R0567) and its mail clerk one (R0558)", vault)
        self.assertNotIn("a line each", vault)


class TheAmendment(unittest.TestCase):
    """Amendment 1 (docs/build/v19.7/amendment-1.md, signed 2026-12-11): the entry's counts follow it, counted from
    the table and the step 2 test's lists."""

    def test_the_counts_follow_amendment_1(self):
        S = step2()
        t = S.signed_table_read()
        moved = sum(1 for r in t["rows"] if S.applied_row(r, t) and r["proposal"] == "to code")
        off = [r for r in t["rows"] if S.bold_off(r) and r["id"] not in S.STOPPED]
        changed = part("What changed, by charter and page")
        self.assertEqual((moved, len(off), len(S.STOPPED)), (48, 308, 8))
        self.assertIn("| **All 51 files** | **1,522** | **51** | **%d** |" % moved, changed)
        self.assertIn("| `method/housekeeping.md` | 14 | 2 | 0 | 0 | 0 | R0912 (amendment 1: R) |", changed)
        self.assertIn("%d of 49 rules moved to code" % moved, changed)
        self.assertIn("%d have the `**` marks taken off" % len(off), changed)
        self.assertIn("The %d by file:" % len(off), changed)
        self.assertIn("working-with-the-owner %d." % sum(1 for r in off if r["file"] == "method/working-with-the-owner.md"),
                      changed)
        self.assertIn("### Amendment 1, signed 2026-12-11", entry())
        rulings = part("The owner's rulings of 2026-12-11 on the rows step 2 stopped")
        self.assertIn("%d label rows" % len(S.STOPPED), rulings)
        named = set(re.findall(r"R\d{4}", rulings)) | {"R%04d" % n for a, b in re.findall(r"R(\d{4})-R(\d{4})", rulings)
                                                         for n in range(int(a), int(b) + 1)}
        self.assertLessEqual(set(S.STOPPED), named)
        self.assertNotIn("stays bold", rulings)


# The enforcement review, finding 4: what each type's upgrade note and the CHANGELOG's "What each agent will notice" must
# say. C2 and C18: an import that does not resolve is a letter to `issues` (the millwright's stays the owner's: `issues`
# is its own mailbox, C2). C76 with C12: no letter is edited or deleted, the agent's own included. C75: the millwright's
# two letters to the owner. C77, C39 and A3 (through method/vault-workers.md too): the vault.
IMPORT = r"does not resolve, is a letter to `issues`"
LETTERS = r"no letter is edited or deleted, (?:your|its) own included"
NOTICE = {
    "inspector": (IMPORT, LETTERS),
    "planner": (IMPORT, LETTERS),
    "trade": (IMPORT, LETTERS),
    "millwright": (LETTERS, r"two letters to the owner, the install report and the morning summary of `issues`"),
    "vault": (IMPORT, LETTERS, r"retiring a broadcast or a mailbox is the owner's",
              r"a design session sends (?:you|it) its gaps(?:,)? and (?:you|it) files? them",
              r"no subagent re-checks what (?:it|you) wrote or ruled \((?:its|your) charter and `method/vault-workers\.md`"),
}


class TheNotes(unittest.TestCase):
    def test_each_type_s_upgrade_note_says_what_it_will_meet(self):
        what = {c["agents"][len("type:"):]: c["what"] for c in manifest()["change"] if c["path"] == "{dir}/CLAUDE.md"}
        self.assertEqual(sorted(what), sorted(NOTICE))
        for kind, clauses in NOTICE.items():
            for clause in clauses:
                with self.subTest(type=kind, clause=clause):
                    self.assertRegex(what[kind], clause)

    def test_what_each_agent_will_notice_says_the_same(self):
        notice = part("What each agent will notice")
        for kind, clauses in NOTICE.items():
            line = re.search(r"- \*\*%s:\*\* (.*?)(?= - \*\*|$)" % kind.capitalize(), notice)
            self.assertIsNotNone(line, kind)
            for clause in clauses:
                with self.subTest(type=kind, clause=clause):
                    self.assertRegex(line.group(1), clause)
        self.assertNotRegex(re.search(r"- \*\*Millwright:\*\* (.*?)(?= - \*\*|$)", notice).group(1), IMPORT)


MERGE = "Merge with a merge commit, never a squash: the guard needs `fc8fca9` reachable from `main`."


class TheSecondReview(unittest.TestCase):
    """Package 18 (the second review of step 2, rulings of 2026-12-11 on pull request 50): the release text."""

    def test_the_entry_s_first_line_says_merge_never_squash(self):
        """E4: after a squash fc8fca9 is not reachable from main, the history tests skip, and CI's history job is red."""
        self.assertEqual(entry().lstrip("\n").split("\n", 1)[0], MERGE)

    def test_two_rules_no_hook_enforces_are_said(self):
        """E5: the fence reads a Bash command by its text, so a program the vault or a scribe runs writes past it; and
        a run request written by Bash is checked only when the console reads it. The kept words carry both."""
        rest = part("Rules no hook enforces yet")
        for needle in ("A program the vault or a scribe runs can write past the write fence",
                       "the board's record file", "a second letter to the owner",
                       "A run request written by Bash is unchecked until the console reads it"):
            with self.subTest(needle=needle):
                self.assertIn(needle, rest)

    def test_the_scribe_s_note_names_the_mail_folder(self):
        """E7: R0583's bullet held the task-note fields and the mail folder; the fence holds both."""
        what = {c["path"]: c["what"] for c in manifest()["change"]}
        self.assertIn("the task-note line and the mail folder", what["{dir}/.claude/agents/scribe.md"])
        vault = part("What each agent will notice").split("- **Vault:**", 1)[1].split(" - ", 1)[0]
        self.assertIn("its scribe loses the task-note line and the mail folder", vault)

    def test_the_method_pages_bullet_names_each_cut_in_a_method_page(self):
        """E7: R0953 was left out of the list of sentences the code holds."""
        S = step2()
        ids = {r["id"]: r for r in S.signed_table_read()["rows"]}
        cut = sorted(rid for rid in S.TAILS if ids[rid]["file"].startswith("method/"))
        self.assertIn("R0953", cut)
        bullet = part("What each agent will notice").split("- Every type reads the corrected method pages:", 1)
        self.assertEqual(len(bullet), 2)
        bullet = bullet[1].split(" - ", 1)[0]
        for rid in cut:
            with self.subTest(row=rid):
                self.assertIn(rid, bullet)

    def test_each_whole_sentence_cut_names_the_tests_that_hold_it(self):
        """E7: one line per sentence cut whole, naming each test SHOWN gives its rows (R1139 and R1140 are one)."""
        S = step2()
        rulings = part("The owner's rulings of 2026-12-11 on the rows step 2 stopped")
        followers = {o: rid for rid, rest in S.SAME_SENTENCE.items() for o in rest}
        for rid in sorted(S.TAILS):
            if rid in followers:
                continue
            rows = [rid] + list(S.SAME_SENTENCE.get(rid, ()))
            line = re.search(r" - %s(?:,|:) (.*?)(?= - |$)" % " and ".join(rows), rulings)
            with self.subTest(row=rid):
                self.assertIsNotNone(line, rid)
                for path, name in sorted({s for r in rows for s in S.SHOWN[r]}):
                    self.assertIn(name, line.group(1))
                    self.assertIn("`%s`" % path, line.group(1))


class TheWalk(unittest.TestCase):
    def test_a_fresh_factory_already_holds_what_v19_7_installs(self):
        m = manifest()
        self.assertEqual((m["release"], m["closes"]), ("v19.7", []))
        for c in m["change"]:
            self.assertRegex(c["agents"], r"^type:(inspector|millwright|planner|trade|vault)$")
            if c["check"] == "same_as":
                self.assertTrue((REPO / c["expect"]).is_file(), c["expect"])
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="upgrades-v19-7-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        root = os.path.join(tmp, "Toyworks")
        os.makedirs(os.path.join(root, "shop"))
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(HOME=tmp, TZ="UTC")

        def run(*args):
            r = subprocess.run([str(BIN / "factory")] + list(args), cwd=root, env=env, capture_output=True, text=True,
                               timeout=120, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        run("init", "--yes")
        toml = os.path.join(root, "factory", "factory.toml")
        with open(toml, "a") as h:
            h.write('\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n')
        run("init", "--yes")
        env["FACTORY_TOML"] = toml
        run("new", "trade", "shop", "--dir", "shop", "--apply")
        sys.path[:0] = [str(BIN), str(REPO / "hooks")]
        import factory_config
        import fleetkit
        config = factory_config.load(toml)
        kinds = {config.agents[s]["type"] for s in config.agents}
        self.assertLessEqual({c["agents"][len("type:"):] for c in m["change"]}, kinds, "every type the file names")
        changes = fleetkit.expand(config, m)
        got = sorted((c["agent"], c["path"], c["what"]) for c in changes)
        want = sorted((stem, os.path.normpath(fleetkit.fill(c["path"], fleetkit.placeholders(config, stem))), c["what"])
                      for c in m["change"] for stem in config.agents
                      if config.agents[stem]["type"] == c["agents"][len("type:"):])
        self.assertEqual(got, want, "each change, once for every agent of its type")
        for change in changes:
            with self.subTest(agent=change["agent"], what=change["what"]):
                self.assertIsNone(fleetkit.read_back(change))


if __name__ == "__main__":
    unittest.main()
