#!/usr/bin/env python3
"""v20.1 (K5): v20's upgrading list names the tags as they stand. `v19.5` and `v19.6` were first made on another commit
and are moved; the list names the commits, gives the owner's commands, and says the factory's own checkout needs
`git fetch --tags --force`, because a plain fetch rejects a moved tag and keeps the old one.

    python3 -m unittest tests.test_v20_1_release
"""
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def section(text, start, stop):
    i = text.index(start)
    j = text.index(stop, i + len(start))
    return text[i:j]


class TheTagsInStepThree(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as h:
            text = h.read()
        v20 = section(text, "\n## v20\n", "\n## v19.7\n")
        upgrading = v20[v20.index("### Upgrading, for a factory on v18 or on v19.0"):]
        self.step3 = " ".join(section(upgrading, "3. **Read the plan.**", "\n4. ").split())

    def test_the_moved_tags_and_their_commits(self):
        for tag, commit in (("v19.5", "0b1c99d"), ("v19.6", "028e20f"), ("v19.7", "0778d3f"), ("v20", "6f2b1e4")):
            with self.subTest(tag=tag):
                self.assertIn("`%s` on `%s`" % (tag, commit), self.step3)
        self.assertIn("5c726d2", self.step3)             # where the two moved tags first stood
        self.assertNotIn("made once", self.step3)

    def test_the_owners_commands(self):
        for command in ("git tag -f v19.5 0b1c99d", "git tag -f v19.6 028e20f", "git tag -f v19.7 0778d3f",
                        "git push --force origin refs/tags/v19.5 refs/tags/v19.6 refs/tags/v19.7 refs/tags/v20"):
            with self.subTest(command=command):
                self.assertIn(command, self.step3)

    def test_the_factory_checkout_fetches_with_force(self):
        self.assertIn("git -C <kit> fetch --tags --force", self.step3)
        self.assertIn("would clobber existing tag", self.step3)       # what a plain fetch says, and keeps the old tag



class CIsAllowedSkips(unittest.TestCase):
    """v20.1 (K6): each of CI's allowed-skip patterns for the history tests and the MCP log names the classes that skip
    there, and no other: no halt test, no v19.7 guard (test_v19_7_release), no test of CI's own MCP step and no class of
    those files that never skips can become skippable."""

    # one real id per class that skips in a shallow checkout with no mcp (a run of the six files, 2026-12-13)
    SKIP = (
        "test_v19_7_step2.AKeptRowKeepsItsWords.test_keep_rows_keep_their_words (row='R0818', file='method/failure-modes.md')",
        "test_v19_7_step2.TheBase.test_the_base_came_in_by_a_merge",
        "test_v19_7_step2.TheRulingsOf20261211.test_a_fragment_row_s_whole_sentence_is_gone_with_what_named_only_it",
        "test_v19_7_step2.TheSignedTable.test_the_amendment_s_commit_holds_what_the_owner_signed",
        "setUpClass (test_v19_7_table.EveryHeldSentenceHasARow)",
        "test_v19_7_table.RulesTheSecondReviewNamed.test_three_held_rule_sentences_have_rows_of_their_own (file='agents/inspector/charter.md', line=58)",
        "test_v19_7_table.RulesTheThirdReviewNamed.test_no_two_quotes_of_one_file_overlap",
        "test_v19_7_table.ToCodeOnlyWhereTheCodeHoldsIt.test_no_to_code_row_rests_on_command_text_alone",
        "test_v19_7_table.WordsAndCaps.test_a_file_over_its_cap_has_a_cap_row",
        "test_v20_mcp_log.NoAccessLog.test_a_request_to_the_secret_path_and_one_to_a_wrong_path_write_no_path",
        "test_v20_mcp_log.NothingElseWritesTheSecret.test_a_port_already_taken",
        "test_v19_1_release.TheCharters.test_the_vault_keeps_every_rule_it_had_and_gains_one_line",
        # review 1's finding 8: red on 69fa687's tests job, its skip not named (CI run 49168771386)
        "test_v20_1_release.EachNamedCommitIsItsReleasesMerge.test_each_is_a_merge_of_its_release",
    )

    def setUp(self):
        import re
        with open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8") as h:
            self.patterns = re.findall(r'--allow-skip "([^"=]+)=', h.read())
        self.assertTrue(self.patterns)

    def allowed(self, test_id):
        import fnmatch
        return [p for p in self.patterns if fnmatch.fnmatchcase(test_id, p)]

    def guarded(self):
        """-> ids no pattern may match: every class of the guard files, and every class of the three files above
        that does not skip, as `module.Class.test_x` and as its setUpClass."""
        import ast
        import glob
        skipping = {i.split(" (")[1].rstrip(")") if i.startswith("setUpClass") else i.split(" (")[0].rsplit(".", 1)[0]
                    for i in self.SKIP}
        files = [os.path.join(ROOT, "tests", n) for n in ("test_v19_7_release.py", "test_v19_7_step2.py",
                                                          "test_v19_7_table.py", "test_v20_mcp_log.py",
                                                          "test_v20_ci_mcp_log.py")]
        files += glob.glob(os.path.join(ROOT, "tests", "*halt*.py"))
        out = []
        for path in files:
            module = os.path.basename(path)[:-3]
            with open(path, encoding="utf-8") as h:
                tree = ast.parse(h.read())
            for node in tree.body:
                if isinstance(node, ast.ClassDef) and "%s.%s" % (module, node.name) not in skipping:
                    out += ["%s.%s.test_x" % (module, node.name), "setUpClass (%s.%s)" % (module, node.name)]
        out += ["test_v19_7_step2.ANewClass.test_x", "test_v19_7_table.ANewClass.test_x",
                "test_v20_mcp_log.ANewClass.test_x", "test_v20_ci_mcp_log.Any.test_x"]
        return out

    def test_every_skip_seen_is_allowed(self):
        for test_id in self.SKIP:
            with self.subTest(id=test_id):
                self.assertTrue(self.allowed(test_id))

    def test_the_history_job_runs_the_release_merges_and_is_red_on_a_skip(self):
        """Allowed to skip in the shallow tests job only because the history job, with every commit, runs it."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("ci_steps", os.path.join(ROOT, "tests", "test_ci_without_secret.py"))
        ci = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ci)
        run = ci.job_run("history", "v20.1 checks that each release commit step 3 names is that release's merge")
        self.assertIn("-p test_v20_1_release.py -k EachNamedCommitIsItsReleasesMerge", run)
        self.assertIn('! grep -q "skipped"', run)

    def test_no_guard_and_no_class_that_never_skips_is_allowed(self):
        guarded = self.guarded()
        self.assertGreater(len(guarded), 20)
        for test_id in guarded:
            with self.subTest(id=test_id):
                self.assertEqual(self.allowed(test_id), [])


class TheEntry(unittest.TestCase):
    """v20.1's release text: each item, its figures, nothing to set, no agent's file changed, no `upgrades/` entry."""

    def setUp(self):
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as h:
            self.text = h.read()
        self.entry = " ".join(section(self.text, "\n## v20.1\n", "\n## v20\n").split())

    def test_the_row_and_no_manifest(self):
        rows = [l for l in self.text.splitlines() if l.startswith("| v20.1 |")]
        self.assertEqual(len(rows), 1)
        self.assertIn("| kit | proposed |", rows[0])
        self.assertFalse(os.path.exists(os.path.join(ROOT, "upgrades", "v20.1.toml")))

    def test_what_it_says(self):
        for words in ("No agent's file changed, and no `upgrades/` entry", "(K1)", "(K2)", "(K3)",
                      "(K4", "(K5)", "(K6)", "33,002", "2,880", "1,169 and 1,711", "stat 1,954", "596 to 609",
                      "344 to 347", "kit 3,361 and bin 2,409", "### Defaults one edit can undo",
                      # the second review (finding 2): what is no longer so, said as it is
                      "in two cases only", "What it does not refuse", "the resume command refuses an agent's session",
                      "rename that folder", "the install refuses before its plan", "### The second review"):
            with self.subTest(words=words):
                self.assertIn(words, self.entry)

    def test_no_figure_left_to_fill(self):
        for marker in ("TOTALS_AFTER", "LONGEST_AFTER", "TOTAL_AFTER", "DAY_CLASSES_AFTER"):
            with self.subTest(marker=marker):
                self.assertNotIn(marker, self.entry)



TAGGED = (("v19.5", "0b1c99d"), ("v19.6", "028e20f"), ("v19.7", "0778d3f"), ("v20", "6f2b1e4"))


def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True)


class EachNamedCommitIsItsReleasesMerge(unittest.TestCase):
    """Review 1 of v20.1 (finding 8): each commit step 3 names is, in git, a merge on main's line whose CHANGELOG, and
    its merged side's, open with that release. Skipped in a shallow clone, which holds none of them."""

    def setUp(self):
        if git("rev-parse", "--is-shallow-repository").stdout.strip() != "false":
            self.skipTest("a shallow clone: the named commits are not in it")

    def test_each_is_a_merge_of_its_release(self):
        for tag, commit in TAGGED:
            with self.subTest(tag=tag):
                parents = git("rev-list", "--parents", "-n", "1", commit).stdout.split()
                self.assertGreaterEqual(len(parents), 3, "%s is no merge" % commit)
                self.assertEqual(git("merge-base", "--is-ancestor", commit, "HEAD").returncode, 0, commit)
                for side in (commit, commit + "^2"):
                    head = git("show", "%s:CHANGELOG.md" % side).stdout
                    first = next(line for line in head.splitlines() if line.startswith("| v"))
                    self.assertEqual(first.split("|")[1].strip(), tag, side)


if __name__ == "__main__":
    unittest.main()
