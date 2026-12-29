#!/usr/bin/env python3
"""v17.10 (K3): a sequence is run in one go.

  sequence  requests joined by after: are a sequence, whatever their batch: the console shows it as one row, in order
            ("SEQUENCE run1 → run2 → run3"), its members under it; its preview is every member's file in the order they
            will run, and "Run all N" runs them so. A sequence wholly inside one goal batch stays in that batch, whose
            "Run all N" runs in dependency order, the queue's order where nothing says otherwise
  stop      at the first that fails, is refused or is not confirmed; the closing line says what ran, what failed and
            what is now held. One with an invalid or running member cannot be run whole
  off it    `factory run <id> --chain` runs a request with everything it is after, in order, and `factory run --batch
            <name>` a batch, each shown and confirmed as `factory run` shows and confirms one

    python3 -m unittest discover -s bin/tests -p 'test_v17_10_sequence.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_v17_10_after as A  # noqa: E402
T = A.T


class Fixture(A.Fixture):
    def breq(self, slug, batch="fix", **kw):
        """A request in a batch (the template's request names batch: fix; this rewrites it)."""
        rid, path = self.req(slug, **kw)
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(text.replace("batch: fix\n", "batch: %s\n" % batch))
        os.utime(path, (A.OLD, A.OLD))
        return rid, path

    def console(self):
        import fleetconsole
        import fleetruns
        st = fleetconsole.State(owner=self.user)
        fleetconsole.update(st, fleetruns.entries(self.config()), [])
        return st

    def ran_order(self):
        handled = self.P("correspondence/runs/handled")
        got = []
        for n in os.listdir(handled):
            if n.endswith(".verdict.md"):
                with open(os.path.join(handled, n)) as h:
                    when = next(l for l in h.read().splitlines() if l.startswith("**When:**"))
                got.append((os.path.getmtime(os.path.join(handled, n)), n[:-len(".verdict.md")]))
        return [rid for _, rid in sorted(got)]

    def run_all(self, st, row_id):
        import fleetconsole
        st.selected = row_id
        fleetconsole.open_preview(st)
        labels = fleetconsole.buttons(st)
        st.focus = len(labels) - 1
        action = fleetconsole.press(st, "enter")
        return labels, action, fleetconsole.run_batch(self.config(), st, action, lambda q: True)


class Sequence(Fixture):
    def test_three_steps_across_two_agents_and_two_batches(self):
        a, _ = self.breq("a-step", batch="p1-clock3-open")
        b, _ = self.breq("b-step", batch="p1-clock3-close", sender="readers", after=a)
        c, _ = self.breq("c-step", after=b)
        self.numbered()
        import fleetconsole
        st = self.console()
        rows = fleetconsole.rows(st)
        seq = [r for r in rows if r["kind"] == "batch" and r.get("sequence")]
        self.assertEqual(len(seq), 1, rows)
        self.assertEqual([m["id"] for m in seq[0]["members"]], [a, b, c])
        text = "".join(s for s, _ in fleetconsole.batch_spans(1, seq[0]))
        tags = [fleetconsole.tag(m) for m in seq[0]["members"]]       # numbered by name: a run1, c run2, b run3
        self.assertIn("SEQUENCE %s → %s → %s" % tuple(tags), text)
        self.assertEqual(tags, ["run1", "run3", "run2"], "the run order, not the numbers' order")
        self.assertFalse([r for r in rows if r["kind"] == "batch" and not r.get("sequence")], "its members left their batches")
        st.selected = seq[0]["id"]
        fleetconsole.open_preview(st)
        joined = "\n".join(st.preview["lines"])
        self.assertLess(joined.index(a), joined.index(b))
        self.assertLess(joined.index(b), joined.index(c))
        labels, action, message = self.run_all(self.console(), seq[0]["id"])
        self.assertEqual(labels, ["Back", "Run all 3"])
        self.assertEqual(self.ran_order(), [a, b, c])
        self.assertIn("ran 3 of 3", message)

    def test_a_batch_runs_in_dependency_order(self):
        second, _ = self.breq("a-second", batch="p1-clock3-open")
        first, _ = self.breq("b-first", batch="p1-clock3-open")
        with open(self.P("correspondence/runs/%s.md" % second)) as h:
            text = h.read()
        with open(self.P("correspondence/runs/%s.md" % second), "w") as h:
            h.write(text.replace("batch: p1-clock3-open\n", "batch: p1-clock3-open\nafter: %s\n" % first))
        os.utime(self.P("correspondence/runs/%s.md" % second), (A.OLD, A.OLD))
        import fleetconsole
        st = self.console()
        rows = fleetconsole.rows(st)
        batch = [r for r in rows if r["kind"] == "batch"]
        self.assertEqual(len(batch), 1, "a sequence wholly inside one batch stays in it")
        self.assertEqual([m["id"] for m in batch[0]["members"]], [first, second])
        self.run_all(st, batch[0]["id"])
        self.assertEqual(self.ran_order(), [first, second])

    def test_a_batch_with_no_after_runs_as_before(self):
        x, _ = self.breq("a-x", batch="p1-clock3-open")
        y, _ = self.breq("b-y", batch="p1-clock3-open")
        import fleetconsole
        st = self.console()
        batch = [r for r in fleetconsole.rows(st) if r["kind"] == "batch"][0]
        self.assertEqual([m["id"] for m in batch["members"]], [x, y])
        self.run_all(st, batch["id"])
        self.assertEqual(self.ran_order(), [x, y])

    def test_the_stop_at_exit_1_and_the_closing_line(self):
        a, _ = self.breq("a-step", block="exit 1\n")
        b, _ = self.breq("b-step", sender="readers", after=a)
        self.numbered()
        import fleetconsole
        st = self.console()
        seq = [r for r in fleetconsole.rows(st) if r.get("sequence")][0]
        labels, action, message = self.run_all(st, seq["id"])
        self.assertIn("ran 1 of 2", message)
        self.assertIn("stopped at %s (exit 1)" % a, message)
        self.assertIn("now held: run2", message)

    def test_an_invalid_or_running_member_cannot_be_run_whole(self):
        a, _ = self.breq("a-step")
        b, _ = self.breq("b-step", after=a, user="not a user")
        import fleetconsole
        st = self.console()
        seq = [r for r in fleetconsole.rows(st) if r.get("sequence")][0]
        st.selected = seq["id"]
        fleetconsole.open_preview(st)
        self.assertEqual(fleetconsole.buttons(st), ["Back"])


class OffTheConsole(Fixture):
    def test_chain(self):
        a, _ = self.breq("a-step")
        b, _ = self.breq("b-step", sender="readers", after=a)
        c, _ = self.breq("c-step", after=b)
        self.numbered()
        code, out = self.factory("run", c, "--chain", answers="y\ny\ny\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.ran_order(), [a, b, c])
        self.assertEqual(out.count("Run it?"), 3, "each shown and confirmed as factory run does")

    def test_batch(self):
        second, _ = self.breq("a-second", batch="p1-clock3-open")
        first, _ = self.breq("b-first", batch="p1-clock3-open")
        path = self.P("correspondence/runs/%s.md" % second)
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(text.replace("batch: p1-clock3-open\n", "batch: p1-clock3-open\nafter: %s\n" % first))
        code, out = self.factory("run", "--batch", "p1-clock3-open", answers="y\ny\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.ran_order(), [first, second])

    def test_a_no_stops_it(self):
        a, _ = self.breq("a-step")
        b, _ = self.breq("b-step", after=a)
        self.numbered()
        code, out = self.factory("run", "run2", "--chain", answers="y\nn\n")
        self.assertEqual(self.ran_order(), [a])
        self.assertIn("stopped at %s: not run: the request stays in the queue" % b, out)


if __name__ == "__main__":
    unittest.main()
