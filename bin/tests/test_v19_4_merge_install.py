#!/usr/bin/env python3
"""v19.4 (K4), the install: merges made before `factory apply kit v19.4` (the old hook typed them into the inspector's
session) are covered by one merge order for each repository, and none covers a commit the inspector already checked.

The commit the inspector last checked in a repository is the newest commit of its conformance record (a row's Commit,
a note's `accepted:`) on that repository's tracked branch. The install records it as the repository's baseline
(theloop.merges_dir/.baseline.json) and records the branch's head as the hook would; the loop's next pass makes one merge
order from the baseline to the head, or none when the head is the baseline. A repository with nothing checked gets one
order from nothing.

    python3 -m unittest discover -s bin/tests -p 'test_v19_4_merge_install.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_4_merges as M  # noqa: E402

NOW = M.NOW


class Install(M.Merges):
    def setUp(self):
        super().setUp()
        for path in self.repos.values():         # the merges before the install: the old hook, no record
            subprocess.run(["git", "-C", path, "config", "--unset", "core.hooksPath"], check=True)

    def conformance(self, name, rows=(), accepted=None):
        folder = os.path.join(self.vault, "Conformance")
        os.makedirs(folder, exist_ok=True)
        head = "---\ntype: conformance\ntask: p1-t2-builders\n%s---\n\n" % ("accepted: %s\n" % accepted if accepted else "")
        table = "| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n" + "".join(
            "| t2-r%d | tests/test_one.py::test_%d | passing | %s |\n" % (i, i, c) for i, c in enumerate(rows, 1))
        with open(os.path.join(folder, name), "w") as h:
            h.write(head + table)

    def install(self):
        import mergeinstall
        config = self.config()
        found = mergeinstall.found(config)
        lines = mergeinstall.plan_lines(found)
        mergeinstall.apply(config, found)
        self.turn(NOW)
        return lines

    def test_merges_since_the_last_checked_are_one_order(self):
        checked, _ = self.commit("builders")
        self.commit("builders")
        newest, _ = self.commit("builders")
        self.conformance("p1-t2-builders.md", rows=[checked[:7]])
        self.install()
        (o,) = [o for o in self.merge_orders() if o["repo"] == self.repos["builders"]]
        self.assertEqual((o["commit"], o["from"], o["status"]), (newest, checked, "open"))

    def test_a_head_already_checked_makes_no_order(self):
        self.commit("builders")
        head, _ = self.commit("builders")
        self.conformance("p1-t2-builders.md", rows=[head[:7]], accepted=head[:7])
        self.install()
        self.assertEqual([o for o in self.merge_orders() if o["repo"] == self.repos["builders"]], [])

    def test_the_newest_checked_wins_and_another_repository_s_commit_is_not_one(self):
        a, _ = self.commit("builders")
        b, _ = self.commit("builders")
        c, _ = self.commit("builders")
        other, _ = self.commit("readers", "a reader's change")
        self.conformance("p1-t2-builders.md", rows=[a[:7], other[:7]])
        self.conformance("p1-t3-builders.md", accepted=b)
        self.install()
        got = {o["repo"]: (o["commit"], o["from"]) for o in self.merge_orders()}
        self.assertEqual(got[self.repos["builders"]], (c, b))
        self.assertNotIn(self.repos["readers"], got, "the readers' head is checked")

    def test_a_repository_with_nothing_checked_gets_one_order_from_nothing(self):
        head, _ = self.commit("readers")
        self.install()
        (o,) = [o for o in self.merge_orders() if o["repo"] == self.repos["readers"]]
        self.assertEqual((o["commit"], o["from"]), (head, None))

    def test_a_repository_with_no_commit_gets_none(self):
        self.install()
        self.assertEqual(self.merge_orders(), [])

    def test_the_plan_says_each_repository(self):
        checked, _ = self.commit("builders")
        newest, _ = self.commit("builders")
        self.conformance("p1-t2-builders.md", rows=[checked[:7]])
        head, _ = self.commit("readers", "a reader's change")     # its own sha: empty commits in one second match
        import mergeinstall
        lines = mergeinstall.plan_lines(mergeinstall.found(self.config()))
        self.assertIn("merge orders: %s: one, %s..%s (checked there last, from the conformance record)"
                      % (self.repos["builders"], checked[:12], newest[:12]), lines)
        self.assertIn("merge orders: %s: one, to %s (nothing checked there on record)"
                      % (self.repos["readers"], head[:12]), lines)

    def test_run_twice_it_makes_no_second(self):
        self.commit("readers")
        self.install()
        self.install()
        self.assertEqual(len(self.merge_orders()), 1)

    def test_the_order_closed_the_next_starts_from_its_commit_not_the_baseline(self):
        checked, _ = self.commit("builders")
        newest, _ = self.commit("builders")
        self.conformance("p1-t2-builders.md", rows=[checked[:7]])
        self.install()
        (o,) = self.merge_orders()
        self.inspector("pick", o["id"])
        self.inspector("checked", o["id"], newest)
        subprocess.run(["git", "-C", self.repos["builders"], "config", "core.hooksPath", self.hooks], check=True)
        later, _ = self.commit("builders")
        self.turn(NOW + 10 * M.MIN)
        (o2,) = self.merge_orders(status=("open",))
        self.assertEqual((o2["commit"], o2["from"]), (later, newest))


if __name__ == "__main__":
    unittest.main()
