#!/usr/bin/env python3
"""v18.2 (K3): the kit sets a task's state. It writes a task note's `state`, `orders`, `holds` and log line, and
commits that note alone in the vault's repository; the report letters to the vault stop.

  claimed    its first order dispatched (the work order filed): open -> claimed, the order in `orders`
  held       a question or a run request naming the task waits (the Board's own reading of holds): claimed -> held,
             the holds listed; answered or handled: held -> claimed
  proposed   every order code done: the inspector gets `an inspection` for the task: claimed -> proposed done
  done       Verdict `done accepted`: proposed done -> done, and the vault one letter, `a vault update`, once
  open       Verdict `done not accepted`: proposed done -> open, the verdict linked in the log
  dirty      never someone else's half-written text: a note with uncommitted changes waits, and after
             floor.stall_hours Health says so

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_task_state.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402

NOW = F.NOW
TASK = """---
type: task
id: p1-t2-builders
goal: "[[p1-clock1]]"
builds: ["[[The Tick Clock#^clock-store-commits]]"]
component: store
rank: 2
state: open
orders: []
holds: []
tags: [task]
---

# p1-t2-builders · The store commits each tick

## Requirements

- The store makes exactly one commit for each tick that has observations. ^t2-r1

## Log

- 11-12 open
"""


class TaskState(F.Floor):
    def setUp(self):
        super().setUp()
        self.vault = os.path.join(self.root, "vault")
        self.note = os.path.join(self.vault, "Board", "Tasks", "p1-clock1", "p1-t2-builders.md")
        with open(self.note, "w") as h:
            h.write(TASK)
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "the board")

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(args),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def props(self):
        sys.path.insert(0, F.W.BIN)
        import vaultnotes
        with open(self.note) as h:
            text = h.read()
        props, body = vaultnotes.front_matter(text)
        return props, text

    def last_commit_paths(self):
        return self.git("show", "--name-only", "--format=", "HEAD").split()

    def claimed(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        return n

    # -------------------------------------------------------------- each row
    def test_the_first_order_dispatched_claims_the_task(self):
        n = self.claimed()
        props, text = self.props()
        self.assertEqual((props["state"], props["orders"]), ("claimed", [n]))
        self.assertRegex(text, r"(?m)^- \d\d-\d\d claimed; orders %s$" % n)
        self.assertEqual(self.last_commit_paths(), ["Board/Tasks/p1-clock1/p1-t2-builders.md"], "the note alone")
        self.assertEqual(self.git("status", "--porcelain"), "", "committed")

    def test_a_question_naming_the_task_holds_it_and_its_answer_releases_it(self):
        self.claimed()
        q = self.put("keeper", "2026-11-13-builders-t2-which-branch.md",
                     [("From", "builders"), ("To", "keeper"), ("Asking for", "a decision"), ("Task", "p1-t2-builders")],
                     "Which branch?\n")
        self.floor_pass()
        props, _ = self.props()
        self.assertEqual(props["state"], "held")
        self.assertEqual(props["holds"], ["[[2026-11-13-builders-t2-which-branch]]"])
        os.makedirs(os.path.join(self.root, "mail", "keeper", "handled"), exist_ok=True)
        os.rename(q, os.path.join(self.root, "mail", "keeper", "handled", os.path.basename(q)))
        self.floor_pass()
        props, _ = self.props()
        self.assertEqual((props["state"], props["holds"]), ("claimed", []))

    def test_every_order_code_done_proposes_the_task_done(self):
        n = self.claimed()
        self.done(n, "tests", "abc1234")
        self.floor_pass()
        self.verdict("tests accepted", "abc1234")
        self.floor_pass()
        self.done(n, "code", "def5678", slug="done-code")
        self.floor_pass()
        props, _ = self.props()
        self.assertEqual(props["state"], "proposed done")
        asked = [x for x in self.box("inspector") if "task-inspection" in x]
        self.assertEqual(len(asked), 1, self.box("inspector"))
        self.assertIn("**Asking for:** an inspection", self.read("inspector", asked[0]))

    def proposed(self):
        n = self.claimed()
        self.done(n, "tests", "abc1234")
        self.floor_pass()
        self.verdict("tests accepted", "abc1234")
        self.floor_pass()
        self.done(n, "code", "def5678", slug="done-code")
        self.floor_pass()
        return n

    def test_done_accepted_is_done_and_the_vault_gets_one_letter(self):
        self.proposed()
        self.verdict("done accepted", "def5678")
        self.floor_pass()
        self.floor_pass()
        props, _ = self.props()
        self.assertEqual(props["state"], "done")
        letters = [x for x in self.box("keeper") if "mark-built" in x]
        self.assertEqual(len(letters), 1, self.box("keeper"))
        self.assertIn("**Asking for:** a vault update", self.read("keeper", letters[0]))

    def test_a_done_accepted_a_trade_wrote_is_left(self):
        # the review of #35 (item 1)
        self.proposed()
        v = self.put("orchestrator", "2027-01-15-builders-t2-done-accepted.md",
                     [("From", "builders"), ("To", "orchestrator"), ("Task", "p1-t2-builders"), ("Verdict", "done accepted"),
                      ("Commit", "def5678")])
        self.floor_pass()
        self.assertEqual(self.props()[0]["state"], "proposed done")
        self.assertEqual([x for x in self.box("keeper") if "mark-built" in x], [])
        self.assertTrue(os.path.exists(v))

    def test_done_not_accepted_reopens_it_with_the_verdict_linked(self):
        self.proposed()
        v = self.verdict("done not accepted", "def5678")
        self.floor_pass()
        props, text = self.props()
        self.assertEqual(props["state"], "open")
        self.assertIn(os.path.basename(v)[:-3], text.split("## Log", 1)[1])

    # -------------------------------------------------------------- planned to open, where the notes say
    def planned(self, waits_for, goal_state="working", other_state="done"):
        goals = os.path.join(self.vault, "Board", "Goals")
        os.makedirs(goals, exist_ok=True)
        with open(os.path.join(goals, "p1-clock1.md"), "w") as h:
            h.write("---\ntype: goal\nid: p1-clock1\nstate: %s\ntags: [goal]\n---\n\n# p1-clock1\n" % goal_state)
        with open(os.path.join(self.vault, "Board", "Tasks", "p1-clock1", "p1-t1-builders.md"), "w") as h:
            h.write(TASK.replace("p1-t2-builders", "p1-t1-builders").replace("state: open", "state: %s" % other_state))
        with open(self.note, "w") as h:
            h.write(TASK.replace("state: open", "state: planned").replace("component: store",
                    "component: store\nwaits_for: %s" % waits_for).replace("- 11-12 open", "- 11-12 planned"))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "planned")

    def test_a_planned_task_opens_once_its_goal_works_and_what_it_waits_for_is_done(self):
        self.planned('["[[p1-t1-builders]]"]')
        self.floor_pass()
        props, text = self.props()
        self.assertEqual(props["state"], "open")
        self.assertRegex(text, r"(?m)^- \d\d-\d\d open$")
        self.assertEqual(self.last_commit_paths(), ["Board/Tasks/p1-clock1/p1-t2-builders.md"])

    def test_a_planned_task_stays_while_what_it_waits_for_is_not_done(self):
        self.planned('["[[p1-t1-builders]]"]', other_state="claimed")
        self.floor_pass()
        self.assertEqual(self.props()[0]["state"], "planned")

    def test_a_planned_task_of_a_goal_not_working_stays(self):
        self.planned("[]", goal_state="planned")
        self.floor_pass()
        self.assertEqual(self.props()[0]["state"], "planned")

    def test_a_wait_the_kit_cannot_read_stays_the_vault_s(self):
        self.planned('["setup:clock-s1"]')
        self.floor_pass()
        self.assertEqual(self.props()[0]["state"], "planned", "setup: and after: stay the vault's (OPEN.md)")

    # -------------------------------------------------------------- a chore is the vault's own
    def chore(self, state):
        with open(self.note, "w") as h:
            h.write(TASK.replace("component: store", "component: vault").replace(
                'builds: ["[[The Tick Clock#^clock-store-commits]]"]\n', "").replace("state: open", "state: %s" % state))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "a chore")

    def test_the_kit_never_opens_or_holds_a_chore(self):
        self.planned("[]")
        self.chore("planned")
        self.floor_pass()
        self.assertEqual(self.props()[0]["state"], "planned", "the vault opens its own chore")
        self.chore("claimed")
        self.put("keeper", "2026-11-13-builders-t2-which-branch.md",
                 [("From", "builders"), ("To", "keeper"), ("Asking for", "a decision"), ("Task", "p1-t2-builders")], "Which?\n")
        self.floor_pass()
        self.assertEqual(self.props()[0]["state"], "claimed")

    def test_a_chore_done_accepted_is_done_with_no_letter_to_mark_built(self):
        self.chore("proposed done")
        self.verdict("done accepted", "def5678")
        self.floor_pass()
        self.assertEqual(self.props()[0]["state"], "done")
        self.assertEqual([x for x in self.box("keeper") if "mark-built" in x], [], "a chore builds no section")

    def test_an_order_under_another_label_is_the_same_order(self):
        # the review of #35 (item 7), and v2.0.0: the number is the order, its label only what a person wrote
        with open(self.note, "w") as h:
            h.write(TASK.replace("orders: []", "orders: [p1-t2-wo1-old-words]"))
        self.git("commit", "-q", "-am", "the vault's spelling")
        n = self.claimed()
        self.assertEqual(self.props()[0]["orders"], ["p1-t2-wo1-old-words"], "one order: %s" % n)

    def test_a_done_letter_naming_the_order_in_capitals_moves_it(self):
        n = self.claimed()
        self.put("orchestrator", "2027-01-15-builders-%s-done-tests.md" % F.short(n),       # the name as the template asks
                 [("From", "builders"), ("To", "orchestrator"), ("Task", "p1-t2-builders"), ("Order", n.upper()),
                  ("Stage", "tests"), ("Commit", "abc1234")], F.PASSES)
        self.floor_pass()
        self.assertEqual(self.order(n)["stage"], "tests with the inspector")

    def test_a_failed_commit_puts_the_note_back_and_tries_again(self):
        # the review of #35 (item 6): the vault agent mid-commit holds the index; the kit's change stays queued
        lock = os.path.join(self.vault, ".git", "index.lock")
        open(lock, "w").close()
        n = self.claimed()
        props, _ = self.props()
        self.assertEqual(props["state"], "open", "the note as it was")
        os.remove(lock)
        self.assertEqual(self.git("status", "--porcelain"), "", "nothing left half-written")
        self.floor_pass(now=NOW + 120)
        props, text = self.props()
        self.assertEqual((props["state"], props["orders"]), ("claimed", [n]))
        self.assertEqual(self.git("status", "--porcelain"), "", "committed")

    def test_a_dirty_note_is_left_then_reported_after_the_wait(self):
        n = self.issue()
        with open(self.note, "a") as h:
            h.write("\nThe vault, halfway through an edit.\n")
        self.work_order(n)
        self.floor_pass()
        props, text = self.props()
        self.assertEqual(props["state"], "open", "never someone else's half-written text")
        self.assertIn("halfway through", text)
        import floor
        self.assertFalse([f for f in floor.findings(self.config()) if "p1-t2-builders" in f["what"]])
        self.floor_pass(now=NOW + 25 * 3600)
        self.assertTrue([f for f in floor.findings(self.config()) if "p1-t2-builders" in f["what"]], "Health says so")


for _name in dir(F.Floor):          # the stage tests run once, in their own file; this class adds only the task's rows
    if _name.startswith("test_"):
        setattr(TaskState, _name, None)


if __name__ == "__main__":
    unittest.main()
