#!/usr/bin/env python3
"""v19.2 (K9): the millwright and the vault work from their lists. Each letter in the `issues` mailbox (an issue, an
install's manifest, a rules edit) is one order on the millwright's list at once, closed when the letter is filed, and
its session is cleared after each. A question put to an agent that works orders is an answer order on its list,
closed when it is answered; only the agent it was put to answers it, and `--to` may name the vault by its type. A
mail or issue order is never reported done: filing its letter ends it.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_lists.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_loop as L  # noqa: E402

NOW, MIN = L.NOW, L.MIN


class Lists(L.Loop):
    def setUp(self):
        super().setUp()
        self.write_config('\n[agents.wright]\ntype = "millwright"\ndir = "millwright"\n')
        os.makedirs(os.path.join(self.root, "millwright"), exist_ok=True)
        os.makedirs(os.path.join(self.root, "mail", "issues", "handled"), exist_ok=True)
        self.up.add("wright")

    def issue(self, name, sender="builders"):
        path = os.path.join(self.root, "mail", "issues", name)
        with open(path, "w") as h:
            h.write("**From:** %s\n**To:** issues\n**Asking for:** a fix in your repo\n\nThe hook refuses a pick.\n"
                    % sender)
        return path

    def orders_of(self, stem, kind):
        return [o for o in self.board.load(self.vault).orders.values() if o["agent"] == stem and o.get("kind") == kind]


class Millwright(Lists):
    def test_an_issue_letter_is_one_order_at_once(self):
        self.issue("2026-11-30-builders-hook-refuses-a-pick.md")
        self.run_pass()
        self.run_pass(NOW + MIN)
        orders = self.orders_of("wright", "issue")
        self.assertEqual([o["letter"] for o in orders], ["issues/2026-11-30-builders-hook-refuses-a-pick.md"])
        self.assertEqual(orders[0]["status"], "open")

    def test_an_install_s_manifest_from_the_kit_is_one_too(self):
        self.issue("2026-11-30-factory-install.md", sender="factory")
        self.run_pass()
        self.assertEqual(len(self.orders_of("wright", "issue")), 1)

    def test_filed_its_order_is_done_and_the_session_cleared(self):
        path = self.issue("2026-11-30-builders-hook-refuses-a-pick.md")
        self.run_pass()
        [o] = self.orders_of("wright", "issue")
        r = self.run_board("pick", o["id"], where="millwright")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.run_pass(NOW + MIN)                                   # the pass sees it picked
        os.rename(path, os.path.join(self.root, "mail", "issues", "handled", os.path.basename(path)))
        self.run_pass(NOW + 2 * MIN)                               # filed: done
        self.assertEqual(self.orders_of("wright", "issue")[0]["status"], "done")
        self.run_pass(NOW + 3 * MIN)
        self.assertEqual(self.clears("wright"), ["/clear"])

    def test_its_run_request_names_the_issues_letter_its_order_came_from(self):
        self.issue("2026-11-30-builders-hook-refuses-a-pick.md")
        self.run_pass()
        [o] = self.orders_of("wright", "issue")
        self.run_board("pick", o["id"], where="millwright")
        r = self.run_board("run", o["id"], "--command", "ls -la", "--why", "read back the hook", "--where", "reproduced",
                           "--cwd", self.root, "--user", "root", "--changes", "nothing", "--undo", "none",
                           "--batch", "fix", where="millwright")
        self.assertEqual(r.returncode, 0, r.stderr)
        queue = os.path.join(self.root, "mail", "runs")
        [name] = [n for n in os.listdir(queue) if n.endswith(".md")]
        import fleetruns
        f = fleetruns.parse(self.config(), os.path.join(queue, name))["fields"]
        self.assertEqual((f["letter"], f["batch"], f.get("task")),
                         ("2026-11-30-builders-hook-refuses-a-pick.md", "fix", None))

    def test_done_is_refused_on_a_mail_or_issue_order(self):
        self.issue("2026-11-30-builders-hook-refuses-a-pick.md")
        self.run_pass()
        [o] = self.orders_of("wright", "issue")
        self.run_board("pick", o["id"], where="millwright")
        with self.assertRaises(self.board.Refused) as e:
            self.board.report_done(self.vault, o["id"], "abc1234", {}, "wright", NOW)
        self.assertIn("filing its letter", str(e.exception))


class Answers(Lists):
    def test_a_question_to_the_vault_is_an_answer_order_closed_when_answered(self):
        r = self.form("ask", self.wo, "--to", "keeper", "--question", "Which clock?", "--where", "the store")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.run_pass()
        [o] = self.orders_of("keeper", "question")
        qid = o["question"]
        self.assertEqual(self.board.load(self.vault).questions[qid]["asked"], "Which clock?")
        r = self.run_board("answer", qid, "The one clock.", where="vault")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.run_pass(NOW + MIN)
        self.assertEqual(self.orders_of("keeper", "question")[0]["status"], "done")
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual(self.order()["status"], "open", "the asking order freed")

    def test_to_may_name_the_vault_by_its_type(self):
        self.form("ask", self.wo, "--to", "vault", "--question", "Which clock?", "--where", "the store")
        rec = self.board.load(self.vault)
        q = rec.questions[rec.orders[self.wo]["links"][-1]["id"]]
        self.assertEqual(q["to"], "keeper")

    def test_only_the_agent_it_was_put_to_answers(self):
        self.form("ask", self.wo, "--to", "keeper", "--question", "Which clock?", "--where", "the store")
        rec = self.board.load(self.vault)
        qid = rec.orders[self.wo]["links"][-1]["id"]
        with self.assertRaises(self.board.Refused) as e:
            self.board.answer(self.vault, qid, "Mine.", "builders", NOW)
        self.assertIn("put to keeper", str(e.exception))
        self.board.answer(self.vault, qid, "The owner's.", "owner", NOW)       # the owner answers any


class VaultOrders(Lists):
    """K9, with K7's mark-built letter retired: the vault's work is on its list too. A `component: vault` chore of the
    working goal, open, with no order, is one order on the vault's list, ruled by the inspector like any other; a task
    worked out done (its last order done since the loop began) is one `built` order on the vault's list, telling it to
    mark the sections built, which its done form closes with no ruling. Neither counts in its task's state."""

    def chore(self, tid="p1-t9-builders"):
        self.board.add_task(self.vault, tid, "p1-clock1", "Mark the store", "keeper", NOW, component="vault",
                            kind="chore")
        self.board.add_requirement(self.vault, tid, "The store page says built.", "keeper", NOW)
        self.board.change(self.vault, tid, {"state": "open"}, who="keeper", now=NOW)
        return tid

    def finish_the_task(self, now=NOW):
        """Every order of p1-t2-builders (two pairs, tests then code), reported and confirmed: the task is worked out done."""
        b = self.board
        for _ in range(4):
            b.settle(self.vault, now)
            rec = b.load(self.vault)
            for oid, o in sorted(rec.orders.items()):
                if o.get("task") != "p1-t2-builders" or o["status"] not in ("open", "picked"):
                    continue
                if o["status"] == "open":
                    b.pick(self.vault, oid, who="builders", now=now)
                b.report_done(self.vault, oid, "abc1234", {r: "test_one" for r in o.get("covers") or []}, "builders",
                              now)
                b.rule(self.vault, oid, "confirm", None, "inspector", now)
        self.assertEqual(b.task_state(b.load(self.vault), "p1-t2-builders"), "done")

    def test_a_vault_chore_is_one_order_on_the_vault_s_list(self):
        tid = self.chore()
        self.run_pass()
        self.run_pass(NOW + MIN)
        orders = [o for o in self.board.load(self.vault).orders.values() if o.get("task") == tid]
        self.assertEqual([o["agent"] for o in orders], ["keeper"])
        self.assertEqual(orders[0]["covers"], ["t9-r1"])

    def test_a_task_done_is_one_built_order_closed_by_the_vault_s_done_form(self):
        self.run_pass(NOW - MIN)                                   # the loop's first run
        self.finish_the_task()
        self.run_pass(NOW + MIN)
        rec = self.board.load(self.vault)
        built = [o for o in rec.orders.values() if o.get("kind") == "built"]
        self.assertEqual([(o["agent"], o["task"]) for o in built], [("keeper", "p1-t2-builders")])
        self.assertEqual(self.board.task_state(rec, "p1-t2-builders"), "done", "the built order does not count")
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual(len([o for o in self.board.load(self.vault).orders.values() if o.get("kind") == "built"]), 1)
        b = built[0]["id"]
        self.assertEqual(self.run_board("pick", b, where="vault").returncode, 0)
        r = self.run_board("done", b, "--commit", "def5678", where="vault")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.board.load(self.vault).orders[b]["status"], "done", "no ruling")

    def test_a_task_done_before_the_loop_began_gets_none(self):
        self.finish_the_task()
        self.run_pass(NOW + 10 * MIN)                              # the first run, after the task was done
        self.assertEqual([o for o in self.board.load(self.vault).orders.values() if o.get("kind") == "built"], [])


for _cls in (Millwright, Answers, VaultOrders):                # L.Loop's own tests run in their own file
    for _name in dir(L.Loop):
        if _name.startswith("test_") and _name not in _cls.__dict__:
            setattr(_cls, _name, None)
del _cls


if __name__ == "__main__":
    unittest.main()
