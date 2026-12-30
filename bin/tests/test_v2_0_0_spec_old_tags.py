#!/usr/bin/env python3
"""v2.0.0 (part 1, K5): the tests from before this factory, by the tags they carry (Board/Old tags.md).

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_old_tags.py'
"""
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_spec_tests as S  # noqa: E402

CHANGED, NOW, R1, R2, TASK, page, test = S.CHANGED, S.NOW, S.R1, S.R2, S.TASK, S.page, S.test


class OldTags(S.Spec):
    """K5: tests from before this factory."""

    def setUp(self):
        super().setUp()
        self.old = page(test("p1-t2-r1"), test("p1-t2-r2", "assert clock() == 2", "two"))
        self.commit({"tests/test_old.py": self.old})

    def listed(self, *pairs):
        with open(os.path.join(self.vault, "Board", "Old tags.md"), "w") as h:
            h.write("---\ntype: old-tags\ntags: [board]\n---\n\n# Old tags\n\n| Old tag | Requirement |\n| --- | --- |\n" + "".join(
                "| %s | %s |\n" % p for p in pairs))

    def check(self):
        import fleetcheck
        return ["%s: %s" % got for got in fleetcheck.check_tags(self.config())], [
            f["found"] for f in fleetcheck.check_vault(self.config()) if f["rule"] == "board.old-tags"]

    def test_a_test_with_an_old_tag_on_the_list_counts_and_one_not_on_it_is_named(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r1", R2))
        self.assertEqual(self.check(), ([
            "tests.tag: alpha: tests/test_old.py::test_two is tagged p1-t2-r2, which is in neither the spec, nor a task, nor the old tags"], []))
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R1))
        self.assertEqual(self.check(), ([], []))
        self.assertIn("tests tagged p1-t2-r1, p1-t2-r2 count for ^%s" % R1,
                      "\n".join(self.ins.brief(self.config(), self.order(one=page(test(R1))))))

    def test_it_changes_only_when_the_spec_changes_what_it_proves(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.spec(state="pending", callout=CHANGED)
        other, two = self.another(R1), test("p1-t2-r2", "assert clock() == 2", "two")
        oid = self.order(other, old=page(test(R1, "assert clock() == 3"), test(R2, "assert clock() == 4", "two")))
        self.not_ruled(oid, self.answer(oid), "test_two (%s) is changed" % R2)
        self.git("checkout", "-q", "HEAD~1")
        self.confirmed(other, old=page(test(R1, "assert clock() == 3"), two))

    def changed_in_place(self, may):
        """The spec changes R1 where it stands; an order that covers it rewrites its older test."""
        self.spec(words={R1: "The clock shall commit twice."})
        self.board.unmeet(self.vault, NOW)
        oid = self.order(old=page(test(R1, "assert clock() == 3"), test("p1-t2-r2", "assert clock() == 2", "two")), covers=(R1,))
        self.assertIn("frozen tests it may change: %s" % ("those of ^%s" % R1 if may else "none"), "\n".join(self.ins.brief(self.config(), oid)))
        if may:
            self.filed(oid, self.answer(oid))

    def test_one_the_spec_changed_in_place_since_the_list_named_it(self):
        """The fifty-first review: the words when the list took it up are in the vault's history."""
        def kept(what):
            for args in (["add", "-A"], ["-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", what]):
                subprocess.run(["git", "-C", self.vault] + args, check=True, capture_output=True)
        subprocess.run(["git", "init", "-q", self.vault], check=True)
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        kept("the list")
        self.changed_in_place(True)

    def test_one_the_spec_changed_in_place_since_it_was_said_met(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.changed_in_place(True)

    def test_one_said_met_on_an_earlier_task_may_change_on_the_next(self):
        """The fifty-second review."""
        import specreqs
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.spec(words={R1: "The clock shall commit twice."})
        other = self.another(R1)
        oid = self.order(other, covers=(R1,), old=page(test(R1, "assert clock() == 3"), test("p1-t2-r2", "assert clock() == 2", "two")))
        self.assertEqual(specreqs.may_change(self.rec(), specreqs.read(self.vault), self.o(oid)), {R1: "changed"})
        self.filed(oid, self.answer(oid))

    def test_a_claim_the_inspector_denied_says_nothing_of_the_older_tests(self):
        """The fifty-third review: the words of the list's day still count."""
        import closing
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        (_, item), = closing.not_met(self.rec(), {"kind": "met", "task": TASK, "covers": [R1]}, [R1], [])
        r, = [x for x in self.board.requirements(item) if x["id"] == R1]
        self.assertFalse({"says", "said_at", "was", "was_at"} & set(r))

    def test_what_was_checked_in_another_repository_says_nothing_of_this_one_s(self):
        import specreqs
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.spec(words={R1: "The clock shall commit twice."})
        other = self.another(R1)
        rec, spec = self.rec(), specreqs.read(self.vault)
        rec.tasks[other]["front"]["component"] = "beta"
        rec.orders["x"] = {"id": "wo%d" % 900, "kind": "met", "task": other, "status": "done", "checked_on": {R1: specreqs.digest(spec[R1])}, "said_at": NOW + 9}
        rec.orders["y"] = {"id": "wo%d" % 901, "kind": "tests", "task": TASK, "status": "picked", "covers": [R1]}
        self.assertEqual(specreqs.may_change(rec, spec, rec.orders["y"]), {R1: "changed"})
        rec.orders["y"]["task"] = other
        self.assertEqual(specreqs.may_change(rec, spec, rec.orders["y"]), {})

    def test_an_edit_of_the_task_keeps_what_one_was_said_met_on(self):
        import specreqs
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.board.met(self.vault, R1, "x:1", "planner", NOW)
        self.spec(words={R1: "The clock shall commit twice."})
        self.board.unmeet(self.vault, NOW)
        r = self.run_board("edit", TASK, "- " + R2, "- %s\n  run:: owner · it needs root" % R2, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        entry, = [x for x in self.board.requirements(self.rec().tasks[TASK]) if x["id"] == R1]
        self.assertTrue({"was", "was_at", "past"} <= set(entry))
        self.assertFalse({"says", "said_at"} & set(entry))
        self.assertNotIn(specreqs.proved_on(self.rec(), entry, {}), (None, specreqs.digest(specreqs.read(self.vault)[R1])))

    def test_one_the_kit_cannot_tell_of_stays_as_it_is(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.changed_in_place(False)

    def test_the_same_words_for_an_old_tag_and_a_new_one_refuse_the_list(self):
        self.listed(("p1-t2-r1", R1), ("t1302-r1", R2))
        tags, vault = self.check()
        self.assertEqual(len(vault), 1)
        self.assertIn("t1302-r1 is a requirement's own name now, and here an old tag for %s" % R2, vault[0])
        self.assertIn("tests.old: Board/Old tags.md:11: t1302-r1 is a requirement's own name now", tags[0])
        self.assertEqual(len(tags), 3, "and no old tag counts until it is put right")

    def test_a_row_that_names_nothing_known_is_named_and_the_others_count(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", "clock-commits-r8"))
        self.assertEqual(self.check()[1], ["p1-t2-r2 is said to prove clock-commits-r8, which is in neither the spec nor a task"])

    def test_a_tag_no_test_could_carry_refuses_the_list(self):
        self.listed(("REQ-12", R1), ("p1-t2-r1", R1))
        got = self.check()
        self.assertEqual(len(got[1]), 1, got)
        self.assertIn("REQ-12 is no tag testing/factory_req.py takes", got[1][0])

    def test_the_tests_of_one_the_spec_dropped_are_retired_by_their_old_tag(self):
        self.listed(("p1-t2-r1", R1), ("p1-t2-r2", R2))
        self.confirmed(covers=(R1, R2), new=page(test(R2, name="new")))
        self.spec(R2)
        other = self.another()
        self.lists(other, R1)
        self.confirmed(other, old=page(test("p1-t2-r2", "assert clock() == 2", "two")))

    def test_no_new_requirement_takes_an_old_tag_s_name(self):
        self.listed(("t1302-r3", R1), ("t1302-r4", R1))
        r = self.run_board("add", "requirement", TASK, "The log is rotated.", where="planner")
        self.assertIn("t1302-r5 added", r.stdout)


if __name__ == "__main__":
    unittest.main()
