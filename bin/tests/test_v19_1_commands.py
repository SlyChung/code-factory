#!/usr/bin/env python3
"""v19.1 (K3): one way in. Every change is one `factory board` command; reading is one too. Who may run which is a table
in factory.toml by agent type (`[board.may]`), today's roles by default: the vault writes goals, tasks and requirements,
the orchestrator writes orders, the inspector rules; the kit moves status; the owner signs phases and frees a stuck
order. An agent runs it in its own session (CLAUDECODE set); the caller is the agent whose folder it runs in.

    python3 -m unittest discover -s bin/tests -p 'test_v19_1_commands.py'
"""
import os
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shapes  # noqa: E402
import test_fleetwatch as W  # noqa: E402
import test_v19_1_record as R  # noqa: E402
import session as S  # noqa: E402
import answers  # noqa: E402
import names as naming  # noqa: E402

FACTORY = os.path.join(os.path.dirname(HERE), "factory")


class Board(W.Watch):
    @shapes.built_once("root")
    def setUp(self):
        super().setUp()
        import shutil
        shutil.rmtree(os.path.join(self.root, "vault"))
        R.toy_vault(self.root)
        self.vault = os.path.join(self.root, "vault")
        import board
        self.board = board
        board.convert(self.vault, now=W.NOW)

    def run_board(self, *args, where="vault", session=True, cd=None):
        """v20.3 (K3): an agent's command runs in its session, a stand-in CLI started in its folder (session.py); cd:
        where its shell stands, which decides nothing."""
        if session and args[:1] == ("rule",) and "--answer" not in args:
            args = answers.args(self.board, self.vault, self.root, args)     # v22.2 (K1): filed as the inspector files it
        env = dict(os.environ, FACTORY_TOML=self.toml)
        env.pop("CLAUDECODE", None)
        env.pop("CLAUDE_PROJECT_DIR", None)
        if session:
            env["CLAUDECODE"] = "1"
            return S.factory(["board"] + list(args), os.path.join(self.root, where), env,
                             cd=os.path.join(self.root, cd) if cd else None)
        return subprocess.run([sys.executable, FACTORY, "board"] + list(args), capture_output=True, text=True, env=env, cwd=os.path.join(self.root, where))

    def new_task(self, *title, goal="p1-clock1", owner="builders", component=None):
        """`factory board add task` by the planner, in a space of the owner's room. -> the name the kit gave it."""
        component = component or {"builders": "store", "readers": "shelf"}.get(owner)
        if component and (component not in self.spaces or self.spaces[component]["room"] != owner):
            self.space(component, owner)
        r = self.run_board("add", "task", goal, *(title or ("a piece",)), "--owner", owner,
                           *(["--component", component] if component else []), where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()[0]

    def owned_by(self, stem, task="p1-t2-builders"):
        """The task, given to that agent, whose room its space is in from then on. -> its name now."""
        name = self.board.known(self.vault).get("tasks", task)
        if not name.endswith("-" + stem):
            component = self.board.load(self.vault).tasks[name]["front"].get("component")
            if component in self.spaces:
                self.space(component, stem)
            self.board.run(["set", name, "owner=" + stem], self.config(), "owner", W.NOW, out=lambda *a: None)
            name = self.board.known(self.vault).get("tasks", task)
        return name

    def add_order(self, *more, task="p1-t2-builders", stem="readers", what="store-the-piece"):
        """`factory board add order` by the planner. For an agent beside the task's own, which
        the command refuses, the order is written as the command writes one: what these tests ask of it is the loop's."""
        name = self.board.known(self.vault).get("tasks", task)
        if naming.owner(name) == stem:
            return self.run_board("add", "order", name, what, *more, where="planner")
        given = dict(zip(more[::2], more[1::2]))
        made = self.board.issue_order(self.config(), name, stem, time.time(), "planner", what=what, text=given.get("--text"),
                                      covers=[c for c in given.get("--covers", "").split(",") if c],
                                      after=[a for a in given.get("--after", "").split(",") if a])
        return subprocess.CompletedProcess([], 0, made + " added by planner\n", "")

    def front(self, task="p1-t2-builders"):
        return self.board.load(self.vault).tasks[task]["front"]


class Settings(Board):
    def test_the_defaults(self):
        c = self.config()
        self.assertEqual((c.board["held_limit_hours"], c.board["denial_note_words"]), (24, 150))
        # v19.3 (K1, K4): the planner adds goals, tasks, requirements and orders; the vault keeps set, edit, priority, gap
        self.assertEqual(c.board["may"]["vault"][:4], ["set", "edit", "priority", "gap"])
        self.assertEqual(c.board["may"]["planner"][:3], ["add goal", "rename", "add task"])
        self.assertIn("add order", c.board["may"]["planner"])
        self.assertNotIn("add requirement", c.board["may"]["vault"])
        self.assertNotIn("orchestrator", c.board["may"])
        self.assertEqual(c.board["may"]["inspector"][0], "rule")       # v19.2: the forms besides (test_v19_2_may)

    def test_a_table_naming_no_type_or_no_command_is_refused(self):
        import factory_config
        # v19.3 (K1): the planner is a type now; a row naming no type at all is still refused
        for extra, words in (('\n[board.may]\nforeman = ["add order"]\n', "foreman"),
                             ('\n[board.may]\nvault = ["rewrite"]\n', "rewrite"),
                             ('\n[board]\nheld_limit_hours = 0\n', "held_limit_hours")):
            self.write_config(extra)
            with self.assertRaises(factory_config.ConfigError) as e:
                self.config()
            self.assertIn(words, str(e.exception))


class WhoMayRun(Board):
    def test_the_vault_sets_a_task_s_field_in_its_session(self):
        r = self.run_board("set", "p1-t2-builders", "rank=3")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.front()["rank"], "3")
        self.assertIn("by keeper", r.stdout)

    def test_the_wrong_type_is_refused_by_name(self):
        # v19.3 (K1): the planner where the orchestrator was; it may `set`, so a command it may not run is `priority`
        r = self.run_board("priority", "p1-t2-builders", "3", where="planner")
        self.assertEqual(r.returncode, 2)
        self.assertIn("`priority` is not the planner's (board.may): the planner may run add goal", r.stderr)
        self.assertEqual(self.front()["rank"], "2")
        r = self.run_board("sign", "1", "open", where="builders")
        self.assertIn("`sign` is not the trade's", r.stderr)

    def test_reading_is_anyone_s(self):
        for where in ("builders", "planner", "vault"):          # v19.3 (K1): the planner where the orchestrator was
            r = self.run_board("show", "p1-t2-builders", where=where)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("p1-t2-builders", r.stdout)
            self.assertIn("rank 2", r.stdout)

    def test_a_session_that_is_none_of_the_agents_is_refused(self):
        os.makedirs(os.path.join(self.root, "elsewhere"))
        r = self.run_board("set", "p1-t2-builders", "rank=3", where="elsewhere")
        self.assertEqual(r.returncode, 2)
        self.assertIn("none of this factory's agents", r.stderr)

    def test_the_owner_in_their_own_shell_runs_any(self):
        r = self.run_board("set", "p1-t2-builders", "rank=4", where=".", session=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("by owner", r.stdout)


class Values(Board):
    def test_a_bad_value_is_refused_with_its_fix(self):
        r = self.run_board("set", "p1-t2-builders", "rank=soon")
        self.assertEqual(r.returncode, 2)
        self.assertIn("rank: a whole number", r.stderr)
        r = self.run_board("set", "p1-t2-builders", "waits_for=[[[p1-t9-builders]]]")
        self.assertIn("p1-t9-builders is no task of the board", r.stderr)
        r = self.run_board("set", "p1-t2-builders", "rank")
        self.assertIn("field=value", r.stderr)

    def test_a_list_value(self):
        r = self.run_board("set", "p1-t1301-builders", 'waits_for=["[[p1-t2-builders]]"]')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.front("p1-t1301-builders")["waits_for"], ["[[p1-t2-builders]]"])

    def test_the_planner_adds_an_order_and_a_requirement(self):
        # v19.3 (K1, K4): the planner adds orders where the orchestrator did, and requirements where the vault did
        r = self.add_order("--covers", "t2-r1", stem="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        oid = r.stdout.split()[0]
        self.assertEqual(self.board.load(self.vault).orders[oid]["covers"], ["t2-r1"])
        r = self.run_board("add", "requirement", "p1-t2-builders", "The store keeps every tick's observations.")
        self.assertEqual(r.returncode, 2, "the vault no longer runs `add requirement`")
        r = self.run_board("add", "requirement", "p1-t2-builders", "The store keeps every tick's observations.",
                           where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split()[0], "t2-r4")
        note = open(os.path.join(self.vault, "Board/Tasks/p1-clock1/p1-t2-builders.md")).read()
        self.assertIn("- The store keeps every tick's observations. ^t2-r4", note)


class TheFloorAndTheGate(Board):
    def test_an_order_added_by_command_is_one_the_floor_moves(self):
        r = self.add_order(stem="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        oid = r.stdout.split()[0]
        import floor
        o = floor.orders(self.config())[oid]
        self.assertEqual((o["stage"], o["trade"], o["task"]), ("issued", "builders", "p1-t2-builders"))
        self.assertEqual(self.board.load(self.vault).orders[oid]["status"], "open")

    def test_an_order_for_no_trade_is_refused(self):
        r = self.run_board("add", "order", "p1-t2-builders", "store-the-piece", "--agent", "keeper", where="planner")
        self.assertEqual(r.returncode, 2)
        self.assertIn("is of a task of its own", r.stderr)

    def test_the_vault_opens_a_goal_only_where_the_kit_would(self):
        """READY, which the fence judged on the note, is the command's in a converted vault; v19.3 (K9): by the kit's
        own rule, the readiness check retired (phase 1 has no record here, so nothing opens)."""
        self.board.change(self.vault, "p1-clock1", {"state": "planned"}, who="kit", now=W.NOW,
                          _derived=True)              # v19.2 (K8): a goal's state is set only as the kit works it out
        r = self.run_board("set", "p1-clock1", "state=working")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("p1-clock1 does not open: phase 1 is no phase of the board", r.stderr)
        self.assertEqual(self.board.load(self.vault).goals["p1-clock1"]["front"]["state"], "planned")


class EditALine(Board):
    """The vault's body lines (`setup::` ticks, `reviewed::`, `carried forward::`, prose, a requirement's sentence) by
    `factory board edit <id> "<line>" "<new line>"`: one line found once; the log stays the kit's; a requirement keeps
    its block ID; the generated line is the kit's."""

    def goal_text(self):
        return open(os.path.join(self.vault, "Board/Goals/p1-clock1.md")).read()

    def test_the_vault_ticks_and_unticks_an_owner_s_step(self):
        r = self.run_board("edit", "p1-clock1", "  - owner: install the fence key · fence-key · done 2026-11-20",
                           "  - owner: install the fence key · fence-key")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("  - owner: install the fence key · fence-key\n", self.goal_text())
        self.assertNotIn("done 2026-11-20", self.goal_text())
        import vaultnotes
        setup, _ = vaultnotes.parse_setup(vaultnotes.front_matter(self.goal_text())[1])
        self.assertEqual([i.get("done") for i in setup if i.get("part") == "owner"], [None])

    def test_a_line_not_found_once_is_refused(self):
        r = self.run_board("edit", "p1-clock1", "  - no such line", "x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not found", r.stderr)
        r = self.run_board("edit", "p1-t2-builders", "", "x")
        self.assertIn("found", r.stderr)

    def test_the_log_and_the_generated_line_are_the_kit_s(self):
        r = self.run_board("edit", "p1-t2-builders", "- 10-30 held on the owner", "- 10-30 nothing")
        self.assertEqual(r.returncode, 2)
        self.assertIn("the log is the kit's", r.stderr)
        r = self.run_board("edit", "p1-t2-builders", self.board.GENERATED, "")
        self.assertEqual(r.returncode, 2)

    def test_a_requirement_keeps_its_block_id(self):
        r = self.run_board("edit", "p1-t2-builders", "- The store makes no commit on a tick with no observations. ^t2-r2",
                           "- The store makes no commit on an empty tick. ^t2-r2")
        self.assertEqual(r.returncode, 0, r.stderr)
        reqs = {q["id"]: q["text"] for q in self.board.requirements(self.board.load(self.vault).tasks["p1-t2-builders"])}
        self.assertEqual(reqs["t2-r2"], "The store makes no commit on an empty tick.")
        r = self.run_board("edit", "p1-t2-builders", "- The store makes no commit on an empty tick. ^t2-r2",
                           "- The store makes no commit on an empty tick. ^t2-r9")
        self.assertEqual(r.returncode, 2)
        self.assertIn("block ID", r.stderr)

    def test_edit_is_the_vault_s_and_the_planner_s(self):
        # v19.3 (K4): the planner may `edit` as well; a trade still may not
        r = self.run_board("edit", "p1-clock1", "reviewed:: 2026-10-19", "reviewed:: 2026-10-20", where="builders")
        self.assertEqual(r.returncode, 2)
        self.assertIn("`edit` is not the trade's", r.stderr)
        r = self.run_board("edit", "p1-clock1", "reviewed:: 2026-10-19", "reviewed:: 2026-10-20", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
