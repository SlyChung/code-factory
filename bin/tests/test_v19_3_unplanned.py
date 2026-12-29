#!/usr/bin/env python3
"""v19.3 (K3): the unplanned board. One view, by `factory board unplanned` (anyone's) and by the factory MCP server's
`unplanned` tool: every open gap with its level (scope, goal, task, order: a work order), its phase, what is missing,
its kind (the gap hunt's kinds), what it holds up, who has it and since when. Who has it is worked out: the planner for
a work-order gap (a task with no orders), the vault for a gap that needs words in the spec, the owner for one the vault
escalated (`gap escalate <gap>`). A kit check adds rows of its own, computed and never stored: a requirement of a
planned task that no order covers, an order that covers no requirement, a requirement reported done with no test. A
gap closes by the change that fills it (`gap close <gap> --by <change order or board change>`), which it keeps.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_unplanned.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_commands as C  # noqa: E402
import test_v19_1_status as S  # noqa: E402

board = S.board
NOW = S.NOW
HOUR = 3600


def add_gap(vault, *args, who="keeper", now=NOW):
    return board.gap(vault, ["add"] + list(args), who=who, now=now)


class Rows(S.Status):
    def rows(self, **kw):
        import unplanned
        return unplanned.view(board.load(self.vault), board.log_entries(self.vault), **kw)

    def gap_rows(self, **kw):
        return [r for r in self.rows(**kw) if r["gap"] != "kit"]


class Levels(Rows):
    def test_each_level_is_taken_and_shown_with_who_has_it(self):
        for level in ("scope", "goal", "task", "order"):
            add_gap(self.vault, "1", level, "the %s has a hole" % level, "--holds", "p1-t2-builders", "--kind", "silent")
        got = {r["level"]: r for r in self.gap_rows()}
        self.assertEqual(sorted(got), ["goal", "order", "scope", "task"])
        self.assertEqual({l: got[l]["who"] for l in got},
                         {"scope": "vault", "goal": "vault", "task": "vault", "order": "planner"})
        for l, r in got.items():
            self.assertEqual((r["phase"], r["kind"], r["holds"], r["since"]), ("1", "silent", ["p1-t2-builders"], NOW))
            self.assertEqual(r["missing"], "the %s has a hole" % l)

    def test_a_level_not_one_of_the_four_is_refused_by_name(self):
        with self.assertRaises(board.Refused) as e:
            add_gap(self.vault, "1", "spec", "the store's format")
        self.assertIn("scope, goal, task, order", str(e.exception))
        self.assertEqual(board.load(self.vault).gaps, {})

    def test_the_kind_is_one_of_the_gap_hunt_s_and_other_when_unsaid(self):
        add_gap(self.vault, "1", "task", "two requirements cannot both hold", "--kind", "contradiction")
        add_gap(self.vault, "1", "task", "nothing says which clock")
        self.assertEqual(sorted(r["kind"] for r in self.gap_rows()), ["contradiction", "other"])
        with self.assertRaises(board.Refused) as e:
            add_gap(self.vault, "1", "task", "a hole", "--kind", "vague")
        self.assertIn("silent, contradiction", str(e.exception))

    def test_an_escalated_gap_is_the_owner_s_from_its_escalation(self):
        gid = add_gap(self.vault, "1", "goal", "no way back from the store's format", "--holds", "p1-clock1")
        board.gap(self.vault, ["escalate", gid, "--why", "the format cannot be undone"], who="keeper", now=NOW + HOUR)
        (r,) = self.gap_rows()
        self.assertEqual((r["who"], r["since"]), ("owner", NOW + HOUR))
        with self.assertRaises(board.Refused):
            board.gap(self.vault, ["escalate", gid, "--why", "again"], who="keeper", now=NOW + HOUR)      # once

    def test_a_work_order_gap_is_not_the_vault_s_to_escalate(self):
        gid = add_gap(self.vault, "1", "order", "p1-t2-builders has no work orders", "--holds", "p1-t2-builders")
        with self.assertRaises(board.Refused) as e:
            board.gap(self.vault, ["escalate", gid, "--why", "x"], who="keeper", now=NOW)
        self.assertIn("planner", str(e.exception))

    def test_only_open_gaps_show_unless_closed_ones_are_asked_for(self):
        a = add_gap(self.vault, "1", "task", "a hole")
        add_gap(self.vault, "1", "task", "another hole")
        board.gap(self.vault, ["close", a, "--by", "p1-t2-builders"], who="keeper", now=NOW)
        self.assertEqual([r["gap"] for r in self.gap_rows()], ["p1-gap2"])
        self.assertEqual([r["gap"] for r in self.gap_rows(closed=True)], [a])


class Closing(Rows):
    def test_a_gap_closed_by_a_change_order_names_it(self):
        gid = add_gap(self.vault, "1", "task", "nothing says which clock", "--holds", "p1-t2-builders")
        co = "co-%d" % 3
        board.gap(self.vault, ["close", gid, "--by", co], who="keeper", now=NOW + HOUR)
        g = board.load(self.vault).gaps[gid]
        self.assertEqual((g["closed"], g["closed_by"]), (NOW + HOUR, co))
        (r,) = self.gap_rows(closed=True)
        self.assertEqual(r["closed_by"], co)
        import unplanned
        self.assertIn("closed by %s" % co, unplanned.lines([r])[0])

    def test_a_close_says_how_it_closed(self):
        gid = add_gap(self.vault, "1", "task", "a hole")
        with self.assertRaises(board.Refused) as e:
            board.gap(self.vault, ["close", gid], who="keeper", now=NOW)
        self.assertIn("--by", str(e.exception))
        self.assertIsNone(board.load(self.vault).gaps[gid]["closed"])

    def test_a_closed_gap_closes_once(self):
        gid = add_gap(self.vault, "1", "task", "a hole")
        board.gap(self.vault, ["close", gid, "--by", "p1-t2-builders"], who="keeper", now=NOW)
        with self.assertRaises(board.Refused):
            board.gap(self.vault, ["close", gid, "--by", "p1-t2-builders"], who="keeper", now=NOW)


class Coverage(Rows):
    def kit_rows(self):
        return [(r["rule"], r["missing"].split(":")[0].split()[0], r["who"]) for r in self.rows() if r["gap"] == "kit"]

    def test_a_requirement_of_a_planned_task_no_order_covers(self):
        self.order(covers=["t2-r1", "t2-r2"])
        self.assertEqual(self.kit_rows(), [("uncovered", "t2-r3", "planner")])

    def test_an_order_that_covers_no_requirement(self):
        self.order(covers=["t2-r1", "t2-r2", "t2-r3"])
        b = self.order()
        self.assertEqual(self.kit_rows(), [("covers nothing", b, "planner")])

    def test_a_requirement_reported_done_with_no_test(self):
        a = board.add_order(self.vault, "p1-t2-builders", "builders", now=NOW, who="planner",
                            covers=["t2-r1", "t2-r2", "t2-r3"], extra={"kind": "code"})
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        self.assertEqual(self.kit_rows(), [])
        board.report_done(self.vault, a, "abc1234", {"t2-r1": "test_one_commit"}, who="builders", now=NOW + HOUR)
        self.assertEqual(self.kit_rows(), [("untested", "t2-r2", "planner"), ("untested", "t2-r3", "planner")])
        r = [r for r in self.rows() if r["gap"] == "kit"][0]
        self.assertEqual((r["since"], r["holds"], r["level"], r["kind"]), (NOW + HOUR, ["p1-t2-builders"], "order", "coverage"))

    def test_a_task_with_no_orders_or_a_done_task_adds_no_row(self):
        self.assertEqual(self.kit_rows(), [])                 # no orders: a work-order gap, the planner's to file
        board.change(self.vault, "p1-t1301-builders", {"state": "done"}, who="owner", now=NOW)
        board.add_order(self.vault, "p1-t1301-builders", "builders", now=NOW, who="planner")
        rec = board.load(self.vault)
        import unplanned
        self.assertEqual([r for r in unplanned.coverage_rows(rec) if "p1-t1301-builders" in r["holds"]], [],
                         "a task the record keeps done adds no row")

    def test_the_kit_s_rows_are_never_stored(self):
        self.order()
        self.rows()
        self.assertEqual(board.load(self.vault).gaps, {})


class Command(C.Board):
    def test_anyone_reads_the_board(self):
        r = self.run_board("gap", "add", "1", "task", "nothing says which clock", "--holds", "p1-t2-builders", "--kind",
                           "silent")
        self.assertEqual(r.returncode, 0, r.stderr)
        for where in ("builders", "planner", "vault"):
            r = self.run_board("unplanned", where=where)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("gap1 · task · phase 1 · silent · the vault's since", r.stdout)
            self.assertIn("holds p1-t2-builders · nothing says which clock", r.stdout)

    def test_the_vault_escalates_and_closes(self):
        self.run_board("gap", "add", "1", "goal", "no way back", "--holds", "p1-clock1")
        r = self.run_board("gap", "escalate", "gap1", "--why", "no way back")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("the owner's since", self.run_board("unplanned", where="builders").stdout)
        r = self.run_board("gap", "close", "gap1", "--by", "co-%d" % 3)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_board("unplanned", "--closed", where="builders")
        self.assertIn("closed by co-3", r.stdout)

    def test_only_the_vault_escalates(self):
        self.write_config('\n[board.may]\ntrade = ["gap", "pick", "idle"]\n')
        self.run_board("gap", "add", "1", "goal", "no way back", "--holds", "p1-clock1")
        r = self.run_board("gap", "escalate", "gap1", "--why", "x", where="builders")
        self.assertEqual(r.returncode, 2)
        self.assertIn("the vault's", r.stderr)
        self.assertIsNone(self.board.load(self.vault).find("gap1")[1].get("escalated"))


class DataTool(C.Board):
    def test_the_mcp_server_reads_the_same_rows(self):
        self.run_board("gap", "add", "1", "task", "nothing says which clock", "--holds", "p1-t2-builders")
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "factory_mcp"))
        import design_tools
        got = design_tools.unplanned(self.config())
        self.assertEqual(got["total"], 1)
        self.assertEqual((got["rows"][0]["gap"], got["rows"][0]["who"], got["rows"][0]["level"]),
                         ("p1-t2-gap1", "vault", "task"))
        with open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "factory_mcp", "server.py")) as h:
            text = h.read()
        self.assertIn("def unplanned(project: str", text, "the server's tool")
        self.assertIn("design_tools.unplanned", text)


class Escalated(C.Board):
    """The review of #45 (spec 6): an escalated gap waits on the owner, so it reaches the owner: in the design tool
    `questions`, and as one Health line until it is settled."""
    def escalate(self):
        self.run_board("gap", "add", "1", "goal", "no way back from a bad tick", "--holds", "p1-clock1")
        r = self.run_board("gap", "escalate", "gap1", "--why", "a bad tick cannot be taken back")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_design_tool_questions_lists_it(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "factory_mcp"))
        import design_tools
        self.assertEqual(design_tools.questions(self.config(), "claude_design").get("escalated", []), [])
        self.escalate()
        got = design_tools.questions(self.config(), "claude_design")
        self.assertEqual([(g["gap"], g["holds"], g["missing"]) for g in got["escalated"]],
                         [("p1-gap1", ["p1-clock1"], "no way back from a bad tick")])
        self.assertEqual(got["escalated_total"], 1)

    def test_health_names_it_until_it_is_settled(self):
        import floor
        self.escalate()
        floor.escalated_gaps(self.config(), NOW)
        got = [f for f in floor.findings(self.config()) if (f.get("cause") or {}).get("kind") == "escalated"]
        self.assertEqual(len(got), 1)
        self.assertIn("gap1", got[0]["what"])
        self.assertIn("p1-clock1", got[0]["what"])
        r = self.run_board("gap", "close", "gap1", "--by", "co-%d" % 3)
        self.assertEqual(r.returncode, 0, r.stderr)
        floor.escalated_gaps(self.config(), NOW + 60)
        floor.clear_findings(self.config(), NOW + 60)
        self.assertEqual([f for f in floor.findings(self.config()) if (f.get("cause") or {}).get("kind") == "escalated"],
                         [])


class Review47b(C.Board):
    """The second review of #47, the owner's ruling: `gap escalate` takes a reason (`--why`), recorded on the gap and
    shown as "why it came"; one with no reason is refused. A housekeeping security finding gives its own."""

    def test_an_escalation_without_a_reason_is_refused(self):
        self.run_board("gap", "add", "1", "goal", "no way back", "--holds", "p1-clock1")
        r = self.run_board("gap", "escalate", "gap1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--why", r.stderr)
        self.assertIsNone(self.board.load(self.vault).find("gap1")[1].get("escalated"))
        r = self.run_board("gap", "escalate", "gap1", "--why", "  ")
        self.assertEqual(r.returncode, 2)

    def test_the_reason_is_recorded_and_shown(self):
        self.run_board("gap", "add", "1", "goal", "no way back", "--holds", "p1-clock1")
        r = self.run_board("gap", "escalate", "gap1", "--why", "the store's  format cannot be undone")
        self.assertEqual(r.returncode, 0, r.stderr)
        g = self.board.load(self.vault).find("gap1")[1]
        self.assertEqual(g.get("escalated_why"), "the store's format cannot be undone")
        self.assertIn("why: the store's format cannot be undone", self.run_board("unplanned", where="vault").stdout)


if __name__ == "__main__":
    unittest.main()
