#!/usr/bin/env python3
"""v19.2 (K2): a run request is one form. `factory board run <wo>` takes the exact command, why, where it stopped, and
the fields the owner's console needs (cwd, user, changes, undo, batch); the kit writes the request into the run queue
in the console's own format, checked as the write fence checks a request, and the order is held on it. The loop
resolves the link from the console's verdict (run, denied, refused) or the requester's withdrawal, and the order is
freed on the pass after. A form missing a field, or a request the console would refuse, writes nothing.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_run_form.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_loop as L  # noqa: E402

NOW, MIN = L.NOW, L.MIN


class RunForm(L.Loop):
    def whole(self, **change):
        fields = {"--command": "make install", "--why": "the clock needs its service installed",
                  "--where": "the code is built, the service is not installed", "--cwd": self.root, "--user": "root",
                  "--changes": "installs the clock's service", "--undo": "make uninstall", "--batch": "p1-clock1-open"}
        fields.update(change)
        args = []
        for k, v in fields.items():
            if v is not None:
                args += [k, v]
        return args

    def queue(self):
        folder = os.path.join(self.root, "mail", "runs")
        return sorted(n for n in os.listdir(folder) if n.endswith(".md"))

    def test_each_field_missing_is_refused_by_name_and_nothing_is_written(self):
        for field in ("--command", "--why", "--where", "--cwd", "--user", "--changes", "--undo", "--batch"):
            r = self.form("run", self.wo, *self.whole(**{field: None}))
            self.assertEqual(r.returncode, 2, field)
            self.assertIn(field, r.stderr)
        self.assertEqual(self.queue(), [])
        self.assertEqual(self.order()["status"], "picked")

    def test_the_form_whole_writes_the_request_the_console_reads_and_holds_the_order(self):
        r = self.form("run", self.wo, *self.whole())
        self.assertEqual(r.returncode, 0, r.stderr)
        [name] = self.queue()
        import fleetruns
        req = fleetruns.parse(self.config(), os.path.join(self.root, "mail", "runs", name))
        f = req["fields"]
        self.assertEqual((f["task"], f["wo"], f["from"], f["purpose"], f["cwd"], f["user"], f["batch"]),
                         ("p1-t2-builders", str(self.board.order_number(self.wo)), "builders", "the clock needs its service installed",
                          self.root, "root", "p1-clock1-open"))
        self.assertEqual(req["block"].strip(), "make install")
        o = self.order()
        self.assertEqual((o["status"], o["where"]), ("held", "the code is built, the service is not installed"))
        self.assertEqual((o["links"][-1]["kind"], o["links"][-1]["id"]), ("run", name[:-3]))
        self.assertIn(name[:-3], r.stdout)

    def test_a_request_the_console_would_refuse_writes_nothing(self):
        r = self.form("run", self.wo, *self.whole(**{"--cwd": os.path.join(self.root, "no-such-folder")}))
        self.assertEqual(r.returncode, 2)
        self.assertIn("cwd", r.stderr)
        r = self.form("run", self.wo, *self.whole(**{"--batch": "someday"}))
        self.assertEqual(r.returncode, 2)
        self.assertIn("batch", r.stderr)
        self.assertEqual(self.queue(), [])
        self.assertEqual(self.order()["status"], "picked")

    def test_refiles_replaces_a_waiting_request_of_yours(self):
        self.form("run", self.wo, *self.whole())
        [first] = self.queue()
        self.board.settle(self.vault, NOW)
        self.form("pick", self.other)
        r = self.form("run", self.other, *self.whole(**{"--why": "the service, as the owner asked", "--refiles":
                                                         first[:-3]}))
        self.assertEqual(r.returncode, 0, r.stderr)
        import fleetruns
        second = [n for n in self.queue() if n != first]
        self.assertEqual(len(second), 1, self.queue())
        f = fleetruns.parse(self.config(), os.path.join(self.root, "mail", "runs", second[0]))["fields"]
        self.assertEqual(f["refiles"], first[:-3])

    def test_an_order_not_picked_by_the_caller_writes_nothing(self):
        r = self.form("run", self.other, *self.whole())
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.queue(), [])

    def test_the_console_s_verdict_resolves_it_and_the_order_is_freed_on_the_pass_after(self):
        self.form("run", self.wo, *self.whole())
        [name] = self.queue()
        self.run_pass()
        self.assertEqual(self.order()["status"], "held", "waiting in the queue")
        import fleetruns
        fleetruns.close(self.config(), name[:-3], "ran, exit 0", None)
        self.run_pass(NOW + MIN)                                   # resolves the run from the verdict
        self.assertEqual(self.board.load(self.vault).runs[name[:-3]]["result"], "ran, exit 0")
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual(self.order()["status"], "open")      # back on its list; told only if idle (the review of #44)

    def test_a_denial_or_a_withdrawal_resolves_it_too(self):
        self.form("run", self.wo, *self.whole())
        [name] = self.queue()
        import fleetruns
        fleetruns.close(self.config(), name[:-3], "denied: run it as the service's user", None)
        self.run_pass()
        self.assertEqual(self.board.load(self.vault).runs[name[:-3]]["result"], "denied: run it as the service's user")


class TheConsoleWritesNoLetter(RunForm):
    """The fourth review of #44, finding 7: the console wrote the requester a result letter and poked it at once, for
    a request the form filed too, though the board carries the result (resolve_runs) and the loop tells the agent.
    For a request the form filed, the console writes a list-working agent no letter and types it nothing."""

    def setUp(self):
        super().setUp()
        import fleetagent
        self.poked = []
        old = fleetagent.poke
        self.addCleanup(lambda: setattr(fleetagent, "poke", old))
        fleetagent.poke = lambda config, stem, *a, **k: self.poked.append(stem) or "poked %s" % stem

    def letters(self, stem="builders"):
        folder = os.path.join(self.root, "mail", stem)
        return sorted(n for n in os.listdir(folder) if n.endswith(".md")) if os.path.isdir(folder) else []

    def test_a_verdict_on_a_form_filed_request_writes_the_requester_nothing(self):
        self.form("run", self.wo, *self.whole())
        [name] = self.queue()
        before = self.letters()
        import fleetruns
        printed = fleetruns.deny(self.config(), name[:-3], os.path.join(self.root, "mail", "runs", name),
                                 "run it as the service's user")
        self.assertEqual(self.letters(), before, printed)
        self.assertEqual(self.poked, [])
        self.assertTrue(any("board" in line for line in printed), printed)
        self.run_pass()
        self.assertEqual(self.board.load(self.vault).runs[name[:-3]]["result"], "denied: run it as the service's user")

    def test_a_request_not_filed_by_the_form_still_has_its_letter(self):
        self.form("run", self.wo, *self.whole())
        [name] = self.queue()
        src = os.path.join(self.root, "mail", "runs", name)
        hand = name.replace(".md", "-by-hand.md")
        with open(src) as h, open(os.path.join(self.root, "mail", "runs", hand), "w") as out:
            out.write(h.read())
        before = self.letters()
        import fleetruns
        fleetruns.deny(self.config(), hand[:-3], os.path.join(self.root, "mail", "runs", hand), "not now")
        self.assertEqual(len(self.letters()), len(before) + 1)
        self.assertEqual(self.poked, ["builders"])

    def test_the_agent_named_to_notify_still_gets_its_letter_and_is_typed_nothing(self):
        """The review of #45: with `notify:` a list-working agent, the console wrote it nothing either, though the
        board carries no result for it. It gets the letter, a mail order on its list; nothing is typed to it."""
        self.form("run", self.wo, *self.whole(**{"--notify": "inspector"}))
        [name] = self.queue()
        import fleetruns
        printed = fleetruns.deny(self.config(), name[:-3], os.path.join(self.root, "mail", "runs", name), "not now")
        self.assertEqual(len(self.letters("inspector")), 1, printed)
        self.assertEqual(self.poked, [])


if __name__ == "__main__":
    unittest.main()
