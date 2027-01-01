#!/usr/bin/env python3
"""v2.0.0 (part 4, K3 and K4): a place is one running subagent. Every case runs the real hook as a process, on a throwaway factory, with the
input Claude Code 2.1.358 gives it (read off the real one, 2026-12-31). Standard library only."""
import concurrent.futures
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(os.path.dirname(HERE), "count.py")
sys.path[:0] = [os.path.dirname(HOOK), os.path.dirname(os.path.dirname(HOOK))]
import count  # noqa: E402
import factory_config  # noqa: E402


class Factory(unittest.TestCase):
    PLACES = ""

    def setUp(self):
        self.sb = tempfile.mkdtemp(prefix="place_count_")
        self.addCleanup(shutil.rmtree, self.sb, True)
        self.toml, self.root = os.path.join(self.sb, "factory.toml"), os.path.join(self.sb, "root")
        self.settle(self.PLACES)
        self.floor = os.path.join(self.root, "_tools", "floor")
        os.makedirs(self.floor)
        self.n = 0

    def settle(self, places="", agents=""):
        with open(self.toml, "w") as h:
            h.write('[project]\nname = "Toy"\nroot = "%s"\n\n[owner]\nname = "Owner"\n\n[layout]\nvault = "vault"\ncorrespondence = "mail"\ntools_dir = "_tools"\n\n'
                    '[places]\n%s\n[agents.vault]\ntype = "vault"\n[agents.planner]\ntype = "planner"\n[agents.inspector]\ntype = "inspector"\n'
                    '[agents.builders]\ntype = "room"\n%s\n[agents.weavers]\ntype = "room"\n[agents.dyers]\ntype = "room"\n' % (self.root, places, agents))
        self.config = factory_config.load(self.toml)

    def watcher(self, places, **more):
        with open(os.path.join(self.floor, "places.json"), "w") as h:
            json.dump(dict({"t": time.time(), "places": places, "own": {}}, **more), h)

    def hook(self, stem, event, **payload):
        folder = os.path.join(self.sb, "projects", stem)
        os.makedirs(folder, exist_ok=True)
        data = dict({"hook_event_name": event, "session_id": "s-" + stem, "transcript_path": os.path.join(folder, "s-%s.jsonl" % stem)}, **payload)
        return self.run_it(stem, data)

    def run_it(self, stem, data, cmd=()):
        r = subprocess.run(list(cmd) + [sys.executable, HOOK, "--config", self.toml, stem], input=json.dumps(data), capture_output=True, text=True, timeout=60)
        self.assertIn(r.returncode, (0, 2), r.stderr)
        return r.stderr.strip() if r.returncode == 2 else None

    def ask(self, stem, order="wo1", parent=None, tool="toolu", piece="a piece", kind="general-purpose"):
        """PreToolUse on Agent. -> None, or the refusal."""
        self.n += 1
        more = {"agent_id": parent, "agent_type": "general-purpose"} if parent else {}
        return self.hook(stem, "PreToolUse", tool_name="Agent", tool_use_id="%s_%d_%s" % (tool, self.n, stem),
                         tool_input={"description": "%s: %s" % (order, piece), "prompt": "go", "subagent_type": kind}, **more)

    def start(self, stem, agent, order="wo1", parent=None):
        """A subagent that started: asked, and allowed."""
        self.assertIsNone(self.ask(stem, order, parent))
        self.hook(stem, "SubagentStart", agent_id=agent, agent_type="general-purpose")

    def stop(self, stem, agent):
        self.assertIsNone(self.hook(stem, "SubagentStop", agent_id=agent, agent_type="general-purpose"))

    def running(self, stem=None):
        return count.load(count.read(self.config)["running"], stem)


class TheLine(Factory):
    """The first review of K3 and K4: a claim in line is told, kept and answered as it was promised."""

    def waits(self):
        return [(c["stem"], c["order"]) for c in count.read(self.config)["waiting"]]

    def tell(self, stem, order):
        state = count.read(self.config)
        next(c for c in state["waiting"] if (c["stem"], c["order"]) == (stem, order))["told"] = time.time()
        count.write(self.config, state)

    def test_one_refused_in_a_hold_or_while_the_watcher_is_silent_is_in_line(self):
        self.watcher(4, holding=True)
        self.assertIn("are told when one frees", self.ask("builders", "wo1"))
        os.remove(os.path.join(self.floor, "places.json"))
        self.start("weavers", "a1", "wo2")
        self.assertIn("are told when one frees", self.ask("weavers", "wo3"))
        self.assertEqual(self.waits(), [("builders", "wo1"), ("weavers", "wo3")])

    def test_a_helper_or_another_order_s_start_answers_no_claim(self):
        self.watcher(1)
        self.start("builders", "a1", "wo1")
        self.ask("builders", "wo2")
        self.start("builders", "h1", "wo1", parent="a1")
        self.assertEqual(self.waits(), [("builders", "wo2")])
        self.watcher(4)
        self.start("builders", "a2", "wo1")
        self.assertEqual(self.waits(), [("builders", "wo2")])
        self.tell("builders", "wo2")
        self.start("builders", "a3", "wo4")
        self.assertEqual([(c["order"], "told" in c) for c in count.read(self.config)["waiting"]], [("wo2", False)], "its own has not started: told again")
        self.tell("builders", "wo2")
        self.start("builders", "a4", "see to the store")
        self.assertEqual(self.waits(), [], "one that names no order is the one it was told of")

    def test_one_told_whose_place_another_took_is_told_again(self):
        self.watcher(1)
        self.start("builders", "a1", "wo1")
        self.ask("builders", "wo2")
        self.stop("builders", "a1")
        self.tell("builders", "wo2")
        self.start("builders", "a4", "wo1")
        self.ask("builders", "wo2")
        self.assertNotIn("told", count.read(self.config)["waiting"][0])

    def test_an_agent_is_an_owner_for_as_many_as_its_baseline_has_room(self):
        self.watcher(4)
        for n in range(4):
            self.start("builders", "a%d" % n, "wo1")
        for order in ("wo3", "wo4", "wo5"):
            self.assertIn("in line", self.ask("weavers", order))
        self.stop("builders", "a0")
        self.assertIn("kept for wo3", self.ask("builders", "wo9"))
        self.stop("builders", "a1")
        state = count.read(self.config)
        order = [(k[1], c["order"]) for k, c in count.in_line(state["waiting"], state["running"], self.config, None)]
        self.assertEqual(order, [(0, "wo3"), (2, "wo4"), (2, "wo5"), (2, "wo9")])
        self.watcher(4, ranks={"wo9": [0, 0]})
        self.assertIsNone(self.ask("builders", "wo9"), "its goal work goes before the weavers' punch list")

    def test_one_started_again_keeps_its_order(self):
        self.watcher(2, ranks={"wo1": [0, -7]})
        self.start("builders", "a1", "wo1")
        self.stop("builders", "a1")
        self.assertIsNone(self.hook("builders", "PreToolUse", tool_name="SendMessage", tool_use_id="m1", tool_input={"to": "a1", "message": "go on"}))
        e = count.read(self.config)["running"][0]
        self.assertEqual((e["order"], e["type"]), ("wo1", "general-purpose"))
        os.remove(count.state_path(self.config))
        self.hook("builders", "SubagentStart", agent_id="a1", agent_type="general-purpose")
        self.assertEqual([(r["agent"], r["order"]) for r in count.read(self.config)["running"]], [("a1", "wo1")])


    # the second review of K3 and K4

    def test_two_starts_of_one_order_are_two_in_line(self):
        self.watcher(1)
        self.start("weavers", "b1", "wo9")
        self.ask("builders", "wo1")
        self.ask("builders", "wo1", kind="tester")
        self.assertEqual([c["n"] for c in count.read(self.config)["waiting"]], [2])
        self.watcher(3)
        self.tell("builders", "wo1")
        self.start("builders", "a1", "wo1")
        c = count.read(self.config)["waiting"][0]
        self.assertEqual((c["n"], "told" in c), (1, False), "the second is told of the next one")
        self.start("builders", "a2", "wo1")
        self.assertEqual(self.waits(), [])
        self.watcher(1)
        for n in range(9):
            self.ask("builders", "wo1", kind="kind%d" % n)
        self.assertEqual(count.read(self.config)["waiting"][0]["n"], count.CLAIM_MOST)

    def test_the_same_start_tried_again_is_one_in_line(self):
        """The twenty-fifth review: the one left over was told of a place for a subagent nobody needs."""
        self.watcher(1)
        self.start("weavers", "b1", "wo9")
        self.ask("builders", "wo1")
        self.ask("builders", "wo1", piece="a piece, in other words")
        for n in range(2):
            self.ask("inspector", "wo3", piece="item %d" % n, kind="phase-checker")
            self.ask("inspector", "wo1", piece="wording %d" % n, kind="order-inspector")
        self.assertEqual([(c["stem"], c["n"]) for c in count.read(self.config)["waiting"]], [("builders", 1), ("inspector", 2), ("inspector", 1)],
                         "a phase's items are each their own, a report worded anew is not")
        with count.locked(self.config):
            state = count.read(self.config)
            del state["waiting"][1:]
            count.write(self.config, state, [], time.time())
        self.stop("weavers", "b1")
        self.assertIsNone(self.ask("builders", "wo1"))
        self.assertEqual(self.waits(), [])

    def test_a_place_told_of_is_kept_from_a_newcomer_with_a_higher_score_and_not_from_an_owner(self):
        self.watcher(2, ranks={"wo2": [0, -90], "wo5": [0, -5]})
        self.start("builders", "a1", "wo1")
        self.start("dyers", "c1", "wo4")
        self.ask("dyers", "wo5")
        self.tell("dyers", "wo5")
        self.watcher(3, ranks={"wo2": [0, -90], "wo5": [0, -5], "wo8": [0, -1]})
        self.assertIn("kept for wo5", self.ask("builders", "wo2"))
        self.assertIsNone(self.ask("weavers", "wo8"), "it has none of its own yet")

    def test_a_claim_ranks_as_its_order_does_now(self):
        self.watcher(1)
        self.start("builders", "a1", "wo1")
        self.start("builders", "h1", "wo1", parent="a1")
        os.remove(os.path.join(self.floor, "places.json"))
        self.assertIn("silent", self.ask("builders", "wo2"))
        self.watcher(1, ranks={"wo2": [0, -9]})
        state, st = count.read(self.config), count.watched(self.config, time.time())
        self.assertEqual(count.in_line(state["waiting"], state["running"], self.config, st)[0][0][:4], (0, 2, 0, -9))

    def test_who_waits_is_read_back_from_the_log(self):
        self.watcher(1)
        self.start("builders", "a1", "wo1")
        self.ask("weavers", "wo3")
        self.ask("dyers", "wo4")
        self.tell("weavers", "wo3")
        with open(count.state_path(self.config), "w") as h:
            h.write('{"running": [')
        got = count.read(self.config)["waiting"]
        self.assertEqual([(c["stem"], "told" in c) for c in got], [("weavers", True), ("dyers", False)])

    # the third review

    def test_a_name_is_the_agent_s_own_and_one_that_runs_is_written_to(self):
        self.watcher(9)
        for stem, agent in (("weavers", "b1"), ("builders", "a1"), ("builders", "a2")):
            self.start(stem, agent)
        self.stop("weavers", "b1")
        self.stop("builders", "a1")
        state = count.read(self.config)
        for e in state["ended"] + state["running"]:
            e["name"] = "tests"
        count.write(self.config, state)
        self.watcher(1)
        send = lambda stem: self.hook(stem, "PreToolUse", tool_name="SendMessage", tool_use_id="m1", tool_input={"to": "tests", "message": "go on"})  # noqa: E731
        self.assertIsNone(send("builders"), "a2 runs, so nothing starts")
        self.assertEqual(self.running(), 1)
        self.assertIsNone(send("dyers"), "none of its own has that name")
        self.assertIn("REFUSED", send("weavers"))

    def test_two_of_an_owner_s_starts_are_kept_a_place_each(self):
        self.settle(agents="places = 2")
        self.watcher(3)
        for n in range(3):
            self.start("weavers", "b%d" % n, "wo7")
        self.ask("builders", "wo1")
        self.ask("builders", "wo1", kind="tester")
        self.stop("weavers", "b0")
        self.stop("weavers", "b1")
        self.assertIn("kept for wo1", self.ask("weavers", "wo8"))
        self.start("builders", "a1", "wo1")
        self.start("builders", "a2", "wo1")

    def test_a_second_session_of_the_agent_s_ends_no_wait_of_the_first(self):
        self.watcher(1)
        self.start("weavers", "b1", "wo9")
        self.ask("builders", "wo2")
        self.hook("builders", "SessionEnd", session_id="another")
        self.assertEqual(self.waits(), [("builders", "wo2")])
        self.hook("builders", "SessionEnd")
        self.assertEqual(self.waits(), [])

    # the fourth review

    def test_two_that_started_in_the_other_order_have_each_its_own_place(self):
        self.watcher(4)
        for order, call in (("wo7", "c7"), ("wo8", "c8")):
            self.assertIsNone(self.hook("builders", "PreToolUse", tool_name="Agent", tool_use_id=call,
                                        tool_input={"description": order, "subagent_type": "general-purpose"}))
        where = os.path.join(self.sb, "projects", "builders", "s-builders", "subagents")
        os.makedirs(where)
        for agent, call in (("b8", "c8"), ("b7", "c7")):             # wo8's starts first, and takes the first place asked for
            with open(os.path.join(where, "agent-%s.meta.json" % agent), "w") as h:
                json.dump({"agentType": "general-purpose", "toolUseId": call}, h)
            self.hook("builders", "SubagentStart", agent_id=agent, agent_type="general-purpose")
        self.assertEqual({r["agent"]: r["order"] for r in count.read(self.config)["running"]}, {"b7": "wo7", "b8": "wo8"})
        os.remove(count.state_path(self.config))
        self.assertEqual({r["agent"]: r["order"] for r in count.read(self.config)["running"]}, {"b7": "wo7", "b8": "wo8"}, "on the log too")

    def test_a_watcher_whose_step_fails_lends_nothing(self):
        self.watcher(6, faulted=1.0)
        self.start("builders", "a1", "wo1")
        self.assertIn("the watcher failing", self.ask("builders", "wo2"))
        self.assertIsNone(self.ask("weavers", "wo3"))

    # the fifth review

    def test_one_whose_start_was_not_heard_is_found_by_its_file(self):
        self.watcher(1)
        self.assertIsNone(self.hook("builders", "PreToolUse", tool_name="Agent", tool_use_id="c7", tool_input={"description": "wo7", "subagent_type": "scout"}))
        where = os.path.join(self.sb, "projects", "builders", "s-builders", "subagents")
        os.makedirs(where)
        with open(os.path.join(where, "agent-named-b7.meta.json"), "w") as h:
            json.dump({"agentType": "scout", "toolUseId": "c7"}, h)
        with open(os.path.join(where, "agent-named-b7.jsonl"), "w"):
            pass
        state = count.read(self.config)
        state["running"][0]["since"] -= 61
        count.write(self.config, state)
        self.assertIn("REFUSED", self.ask("weavers"))
        self.assertEqual(count.read(self.config)["running"][0]["agent"], "named-b7")
        self.assertEqual([r["agent"] for r in count.from_folder(where, time.time(), 30)], ["named-b7"], "an ID may have a hyphen")

    def test_the_order_is_the_first_a_description_names(self):
        for said, want in (("wo27: the code", "wo27"), ("tests for (wo27), after wo3", "wo27"), ("p1-t3-wo27-keep-old it", "wo27"), ("two27 wo27x", None), (None, None)):
            self.assertEqual(count.named(said), want, said)

    # the seventh review

    def test_one_started_again_and_not_heard_keeps_its_place(self):
        self.watcher(1)
        self.start("builders", "a1", "wo7")
        self.stop("builders", "a1")
        self.assertIsNone(self.hook("builders", "PreToolUse", tool_name="SendMessage", tool_use_id="m1", tool_input={"to": "a1", "message": "go on"}))
        where = os.path.join(self.sb, "projects", "builders", "s-builders", "subagents")
        os.makedirs(where)
        old = time.time() - 300
        for touched, kept in ((None, "a1"), (old, None)):
            path = os.path.join(where, "agent-a1.jsonl")
            with open(path, "w"):
                pass
            if touched:
                os.utime(path, (touched, touched))
            state = count.read(self.config)
            state["running"][0].update(since=time.time() - 61, agent=None)
            count.sweep(self.config, state, time.time())
            self.assertEqual([r["agent"] for r in state["running"]], [kept] if kept else [])

    def test_one_claude_code_goes_on_with_by_itself_keeps_its_order(self):
        self.watcher(2)
        self.start("builders", "a1", "wo7")
        self.stop("builders", "a1")
        self.hook("builders", "SubagentStart", agent_id="a1", agent_type="general-purpose")
        self.assertEqual([(r["agent"], r["order"]) for r in count.read(self.config)["running"]], [("a1", "wo7")])

    def test_a_denied_order_s_subagent_goes_before_a_higher_score(self):
        self.watcher(1, ranks={"wo5": [0, 0, -5], "wo9": [0, 1, -26], "wo3": [1, 0, -40]})
        self.start("dyers", "d1", "wo1")
        for order in ("wo9", "wo3", "wo5"):
            self.ask("builders", order)
        state = count.read(self.config)
        self.assertEqual([c["order"] for _, c in count.in_line(state["waiting"], [], self.config, count.watched(self.config, time.time()))],
                         ["wo5", "wo9", "wo3"])

    # the eighth review

    def files(self, stem="builders"):
        where = os.path.join(self.sb, "projects", stem, "s-" + stem, "subagents")
        os.makedirs(where, exist_ok=True)
        return where

    def test_one_told_of_a_place_has_it_whatever_it_names(self):
        self.watcher(3, ranks={"wo2": [0, 1, -40], "wo5": [0, 1, -9]})
        self.start("dyers", "d1")
        self.start("builders", "a1", "wo4")
        self.start("weavers", "b1", "wo3")
        self.ask("builders", "wo5")
        self.ask("weavers", "wo2")
        self.stop("dyers", "d1")
        self.tell("builders", "wo5")
        self.assertIsNone(self.ask("builders", "fix the store"), "not refused for a better claim: it was told")
        self.assertEqual(self.waits(), [("weavers", "wo2")])

    def test_one_told_that_starts_another_of_its_claims_leaves_the_first_in_line(self):
        self.watcher(2)
        self.start("builders", "a1", "wo4")
        self.start("weavers", "b1", "wo3")
        self.ask("builders", "wo5")
        self.ask("builders", "wo6")
        self.stop("weavers", "b1")
        self.tell("builders", "wo5")
        self.assertIsNone(self.ask("builders", "wo6"))
        self.assertEqual([(c["order"], c.get("told")) for c in count.read(self.config)["waiting"]], [("wo5", None)])

    def test_an_older_kit_s_figure_is_none_of_this_one_s(self):
        """The thirtieth review: its places were those past the baselines, 0 mostly, and each room's own first subagent was refused."""
        with open(os.path.join(self.floor, "places.json"), "w") as h:
            json.dump({"t": time.time(), "places": 0}, h)
        self.assertIsNone(self.ask("builders"))

    def test_the_most_there_are_hold_while_the_watcher_is_silent(self):
        self.settle("most = 2\n")
        self.watcher(2, t=time.time() - 700)
        self.start("builders", "a1")
        self.start("weavers", "b1")
        self.assertIn("the factory has 2 at most", self.ask("dyers"))

    def test_one_that_starts_late_has_its_order_and_its_parent(self):
        self.watcher(3)
        self.start("builders", "a1", "wo7")
        for call, agent, more in (("c1", "a2", {}), ("c2", "h1", {"agent_id": "a1", "agent_type": "general-purpose"})):
            self.assertIsNone(self.hook("builders", "PreToolUse", tool_name="Agent", tool_use_id=call,
                                        tool_input={"description": "wo7: a piece", "subagent_type": "general-purpose"}, **more))
            state = count.read(self.config)
            state["running"][-1]["since"] -= 100
            count.write(self.config, state)
            self.ask("weavers")                   # its look round gives the place back
            self.hook("weavers", "SessionEnd")
            self.assertNotIn(call, [r["id"] for r in count.read(self.config)["running"]])
            with open(os.path.join(self.files(), "agent-%s.meta.json" % agent), "w") as h:
                json.dump({"agentType": "general-purpose", "toolUseId": call}, h)
            self.hook("builders", "SubagentStart", agent_id=agent, agent_type="general-purpose")
        want = {"a1": ("wo7", None), "a2": ("wo7", None), "h1": ("wo7", "a1")}
        self.assertEqual({r["agent"]: (r["order"], r["parent"]) for r in count.read(self.config)["running"]}, want)
        self.assertEqual(self.running(), 2)
        os.remove(count.state_path(self.config))
        self.assertEqual({r["agent"]: (r["order"], r["parent"]) for r in count.read(self.config)["running"]}, want, "read back from the log")

    def test_a_parent_that_goes_on_has_its_helpers_again(self):
        self.watcher(1)
        self.start("builders", "a1", "wo7")
        self.start("builders", "h1", "wo7", parent="a1")
        for again in ("SubagentStart", "SendMessage"):
            self.stop("builders", "a1")
            self.assertEqual(self.running(), 1)
            if again == "SendMessage":
                self.assertIsNone(self.hook("builders", "PreToolUse", tool_name=again, tool_use_id="m1", tool_input={"to": "a1", "message": "go on"}))
                self.assertEqual(self.running(), 1, "before its start is heard too")
                self.assertIsNone(self.hook("builders", "PreToolUse", tool_name=again, tool_use_id="m2", tool_input={"to": "a1", "message": "and"}))
                self.assertEqual(len(count.read(self.config)["running"]), 2, "a second message to one that starts is a letter")
            self.hook("builders", "SubagentStart", agent_id="a1", agent_type="general-purpose")
            self.assertEqual(self.running(), 1, again)

    # the ninth review

    def test_a_helper_that_writes_to_its_ended_parent_is_not_its_parent(self):
        self.watcher(2)
        self.start("builders", "a1", "wo7")
        self.start("builders", "h1", "wo7", parent="a1")
        self.stop("builders", "a1")
        self.assertIsNone(self.hook("builders", "PreToolUse", tool_name="SendMessage", tool_use_id="m1", agent_id="h1", agent_type="general-purpose",
                                    tool_input={"to": "a1", "message": "it is done"}))
        self.hook("builders", "SubagentStart", agent_id="a1", agent_type="general-purpose")
        self.assertEqual({r["agent"]: r["parent"] for r in count.read(self.config)["running"]}, {"a1": None, "h1": "a1"})
        self.assertEqual(self.running(), 1)

    def test_no_loop_of_parents_counts_as_nothing(self):
        loop = [{"stem": "builders", "agent": "a", "parent": "b"}, {"stem": "builders", "agent": "b", "parent": "a"}]
        self.assertEqual(count.load(loop), 1)
        self.assertEqual(count.load(loop + [{"stem": "builders", "agent": "c", "parent": None}]), 2)

    # the tenth review

    def message(self, stem, to):
        return self.hook(stem, "PreToolUse", tool_name="SendMessage", tool_use_id="m-" + to, tool_input={"to": to, "message": "go on"})

    def test_a_start_that_takes_no_place_takes_no_turn_in_line(self):
        self.watcher(3)
        self.start("builders", "a1", "wo1")
        self.start("builders", "h1", "wo1", parent="a1")
        self.stop("builders", "a1")
        self.start("weavers", "b1", "wo2")
        self.start("dyers", "c1", "wo3")
        self.assertIn("in line", self.ask("builders", "wo1"))
        self.assertIsNone(self.message("builders", "a1"))
        self.assertEqual((self.running(), self.waits()), (3, [("builders", "wo1")]))

    def test_one_that_goes_on_by_itself_takes_no_place_asked_for_another(self):
        self.watcher(5)
        self.start("builders", "a1", "wo1")
        self.start("builders", "h1", "wo1", parent="a1")
        self.stop("builders", "a1")
        self.assertIsNone(self.ask("builders", "wo5"))
        for agent in ("a1", "b5"):
            self.hook("builders", "SubagentStart", agent_id=agent, agent_type="general-purpose")
        self.assertEqual({r["agent"]: r["order"] for r in count.read(self.config)["running"]}, {"a1": "wo1", "h1": "wo1", "b5": "wo5"})
        self.assertEqual(self.running(), 2)

    def test_a_helper_let_start_while_the_count_could_not_be_read_is_its_parent_s(self):
        self.watcher(1)
        self.start("builders", "a1", "wo1")
        with open(os.path.join(self.files(), "agent-h1.meta.json"), "w") as h:
            json.dump({"agentType": "general-purpose", "toolUseId": "never logged", "parentAgentId": "a1"}, h)
        self.hook("builders", "SubagentStart", agent_id="h1", agent_type="general-purpose")
        self.assertEqual([(r["agent"], r["order"], r["parent"]) for r in count.read(self.config)["running"]], [("a1", "wo1", None), ("h1", "wo1", "a1")])
        self.assertEqual(self.running(), 1)

    # the eleventh review

    def test_one_with_no_transcript_to_be_found_holds_no_place_for_ever(self):
        self.watcher(1)
        for back, freed in ((29, 0), (31, 1)):
            self.start("builders", "a%d" % back)
            state = count.read(self.config)
            state["running"][0]["since"] -= back * 60
            count.write(self.config, state)
            self.assertEqual(self.ask("weavers") is None, bool(freed))
            if not freed:
                self.hook("weavers", "SessionEnd")
                self.stop("builders", "a%d" % back)

    def test_an_inspector_s_claim_for_a_report_holds_up_nothing_it_has_picked(self):
        for claims, rules, want in ((["wo27"], True, ["wo50"]), (["wo27"], False, []), ([None], True, []), (["wo50"], True, []), (["-"], True, [])):
            self.assertEqual(count.not_in_line(["wo50"], claims, rules), want, claims)

    # the twelfth review

    def test_one_told_and_refused_another_order_is_told_again(self):
        self.watcher(2)
        self.start("builders", "a1", "wo4")
        self.start("weavers", "b1", "wo3")
        self.ask("weavers", "wo1")
        self.tell("weavers", "wo1")
        self.assertIn("in line", self.ask("weavers", "wo2"))
        self.assertEqual([(c["order"], c.get("told")) for c in count.read(self.config)["waiting"]], [("wo1", None), ("wo2", None)])

    # the thirteenth review

    def test_starts_asked_for_at_once_have_the_baseline_while_the_count_cannot_be_read(self):
        self.settle(agents="places = 2")
        self.watcher(9)
        os.mkdir(os.path.join(self.floor, "subagents.lock"))
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            got = list(pool.map(lambda n: self.hook("builders", "PreToolUse", tool_name="Agent", tool_use_id="c%d" % n,
                                                    tool_input={"description": "wo1", "subagent_type": "scout"}), range(4)))
        self.assertEqual(sum(g is None for g in got), 2, got)
        with open(os.path.join(self.files(), "agent-a1.meta.json"), "w") as h:
            json.dump({"agentType": "scout", "toolUseId": "c%d" % got.index(None)}, h)
        self.assertIn("2 of its own 2 run", self.ask("builders"), "one of them has started, and is counted once")

    def test_one_silent_that_goes_on_is_counted_again(self):
        self.watcher(1)
        self.start("builders", "a1", "wo7")
        path = os.path.join(self.files(), "agent-a1.jsonl")
        with open(path, "w"):
            pass
        for by_log in (False, True):
            old = time.time() - 3600
            os.utime(path, (old, old))
            state = count.read(self.config)
            state["running"][0].update(since=old, woke=None)
            count.write(self.config, state)
            self.start("weavers", "b%d" % by_log, "wo8")
            self.stop("weavers", "b%d" % by_log)
            self.assertEqual(self.running(), 0)
            if by_log:
                os.remove(count.state_path(self.config))
            os.utime(path, (time.time() + 1, time.time() + 1))
            self.assertIn("REFUSED", self.ask("weavers"))
            self.assertEqual([(r["agent"], r["order"]) for r in count.read(self.config)["running"]], [("a1", "wo7")])
            self.hook("weavers", "SessionEnd")
        self.stop("builders", "a1")
        os.utime(path, (time.time() + 5, time.time() + 5))
        self.start("weavers", "b9")
        self.assertEqual(self.running(), 1, "it has ended")

    # the fourteenth review

    def test_with_the_count_unreadable_those_of_the_session_before_a_clear_count_too(self):
        self.watcher(9)
        self.start("builders", "a1")
        with open(os.path.join(self.files(), "agent-a1.meta.json"), "w") as h:
            json.dump({"agentType": "general-purpose"}, h)
        os.remove(os.path.join(self.floor, "subagents.lock"))
        os.mkdir(os.path.join(self.floor, "subagents.lock"))
        after = os.path.join(self.sb, "projects", "builders", "s2.jsonl")
        self.assertIn("1 of its own 1 run", self.hook("builders", "PreToolUse", tool_name="Agent", tool_use_id="c1", session_id="s2",
                                                     transcript_path=after, tool_input={"description": "wo1", "subagent_type": "scout"}))

    def test_with_nothing_to_be_written_an_agent_has_its_own_places(self):
        self.watcher(9)
        os.mkdir(os.path.join(self.floor, "subagents.lock"))
        where = self.files()
        os.chmod(where, 0o555)
        self.addCleanup(os.chmod, where, 0o755)
        self.assertIsNone(self.ask("builders"))

    def test_one_freed_as_silent_is_looked_for_until_it_ends(self):
        self.watcher(1)
        self.start("builders", "a1", "wo7")
        path, now = os.path.join(self.files(), "agent-a1.jsonl"), time.time()
        with open(path, "w"):
            pass

        def look(said, at):
            os.utime(path, (said, said))
            state = count.read(self.config)
            events = count.sweep(self.config, state, at)
            count.write(self.config, state, events, at)
            return [r["agent"] for r in state["running"]]
        self.assertEqual(look(now, now + 1860), [])
        self.assertEqual(look(now + 1900, now + 9000), [], "one line, and quiet since")
        self.assertEqual(look(now + 9100, now + 9120), ["a1"], "and it goes on")
        self.assertEqual(look(now + 9100, now + 19120), [])
        self.stop("builders", "a1")
        self.assertLess(abs(count.read(self.config)["ended"][-1]["t"] - time.time()), 60, "when it ended, not when it was freed")
        os.remove(count.state_path(self.config))
        self.assertEqual(look(now + 19130, now + 19140), [], "read back from the log: it has ended")

    # the sixteenth review

    def test_an_owner_told_of_a_place_has_it_before_another_owner(self):
        self.watcher(2, ranks={"wo2": [0, 1, -5], "wo3": [0, 1, -40]})
        self.start("builders", "a1", "wo1")
        self.start("builders", "a2", "wo4")
        self.ask("weavers", "wo2")
        self.stop("builders", "a1")
        self.tell("weavers", "wo2")
        self.assertIn("kept for wo2", self.ask("dyers", "wo3"))
        self.assertIsNone(self.ask("weavers", "wo2"))

    def test_one_that_starts_as_another_type_has_the_place_asked_for(self):
        self.watcher(3)
        self.assertIsNone(self.hook("builders", "PreToolUse", tool_name="Agent", tool_use_id="c1", tool_input={"description": "wo7"}))
        self.hook("builders", "SubagentStart", agent_id="f1", agent_type="fork")
        self.assertEqual([(r["agent"], r["order"]) for r in count.read(self.config)["running"]], [("f1", "wo7")])
        for call, order in (("c2", "wo8"), ("c3", "wo9")):
            self.assertIsNone(self.hook("builders", "PreToolUse", tool_name="Agent", tool_use_id=call, tool_input={"description": order}))
        with open(os.path.join(self.files(), "agent-f3.meta.json"), "w") as h:
            json.dump({"agentType": "fork", "toolUseId": "c3"}, h)
        self.hook("builders", "SubagentStart", agent_id="f3", agent_type="fork")
        self.assertEqual([(r["agent"], r["order"]) for r in count.read(self.config)["running"]], [("f1", "wo7"), (None, "wo8"), ("f3", "wo9")])

    # the seventeenth review

    def test_a_place_told_of_is_kept_when_the_ranks_change(self):
        self.watcher(2, ranks={"wo5": [0, 1, -9], "wo2": [0, 1, -5]})
        self.start("builders", "a1", "wo1")
        self.start("builders", "a2", "wo4")
        self.ask("weavers", "wo5")
        self.ask("weavers", "wo2")
        self.stop("builders", "a1")
        self.tell("weavers", "wo5")
        self.watcher(2, ranks={"wo5": [0, 1, -9], "wo2": [0, 1, -20], "wo3": [0, 1, -40]})
        self.assertIn("kept for wo5", self.ask("dyers", "wo3"))
        self.assertIsNone(self.ask("weavers", "wo5"))

    def test_one_that_goes_on_after_a_clear_is_looked_for_where_it_wrote(self):
        self.watcher(2)
        self.start("builders", "a1", "wo7")
        self.stop("builders", "a1")
        for event, said in (("SessionEnd", {"reason": "clear"}), ("SessionStart", {"source": "clear"}), ("SubagentStart", {"agent_id": "a1", "agent_type": "scout"})):
            self.hook("builders", event, session_id="s2", transcript_path=os.path.join(self.sb, "projects", "builders", "s2.jsonl"), **said)
        self.assertEqual([r["folder"] for r in count.read(self.config)["running"]], [self.files()])

    # the nineteenth review

    def test_must_finish_work_goes_before_an_owner_s_punch_list(self):
        """The brief's K4: wherever the place came from."""
        self.watcher(2, ranks={"wo2": [1, 1, 0], "wo3": [0, 1, -30]})
        self.start("dyers", "d1", "wo1")
        self.start("builders", "b1", "wo4")
        self.ask("weavers", "wo2")
        self.ask("dyers", "wo3")
        self.stop("builders", "b1")
        self.assertIn("kept for wo3", self.ask("weavers", "wo2"))
        self.assertIsNone(self.ask("dyers", "wo3"))

    def test_a_housekeeping_s_claim_outlives_a_clear_and_is_its_subagent_s_once_that_is_refused(self):
        """The twentieth review."""
        self.watcher(1)
        self.start("builders", "a1")
        with count.locked(self.config):
            state = count.read(self.config)
            state["waiting"] = [{"stem": "weavers", "order": None, "since": time.time(), "n": 1, "tidy": True}]
            count.write(self.config, state, [], time.time())
        for event, said in (("SessionEnd", {"reason": "clear"}), ("SessionStart", {"source": "clear"}), ("SessionStart", {"source": "startup"})):
            self.hook("weavers", event, session_id="another", **said)
        self.assertEqual(self.waits(), [("weavers", None)])
        self.assertIn("in line", self.ask("weavers", "tidy the store"))
        self.assertEqual([(c["n"], c.get("tidy")) for c in count.read(self.config)["waiting"]], [(1, None)])
        self.hook("weavers", "SessionStart", source="compact")
        self.assertEqual(self.waits(), [("weavers", None)], "the session goes on, its claim with it")

    def test_an_owner_s_start_for_no_order_waits_behind_no_borrower(self):
        """The twenty-first review."""
        self.watcher(4, ranks={"wo12": [0, 1, 0], "wo13": [0, 1, 0]})
        for n in range(4):
            self.start("builders", "a%d" % n, "wo12")
        self.assertIn("in line", self.ask("builders", "wo13"))
        self.stop("builders", "a0")
        self.assertIsNone(self.ask("weavers", "tidy the store"))

    def test_an_owner_waits_behind_no_borrower_that_may_not_have_the_place(self):
        """The twenty-eighth review."""
        self.settle("inspection = 2")
        self.watcher(4, kept={"inspector": 2}, ranks={"wo2": [0, 1, 0], "wo9": [1, 1, 0]})
        self.start("builders", "a1")
        self.start("builders", "a2")
        self.assertIn("reports wait", self.ask("builders", "wo2"))
        self.start("weavers", "b1", "wo9")
        self.assertIsNone(self.ask("dyers", "wo9"))

    def test_the_places_reports_wait_for_are_no_borrower_s(self):
        self.watcher(4, kept={"inspector": 2})
        self.start("builders", "a1")
        self.start("builders", "a2")
        self.assertIn("reports wait", self.ask("builders"))
        self.assertIsNone(self.ask("weavers"), "a place of its own")
        self.assertIsNone(self.ask("inspector"))

    def test_a_hold_lets_a_parent_s_helper_run(self):
        """Its place is lent already, and without its helper the parent could not finish."""
        self.watcher(4)
        self.start("builders", "a1", "wo1")
        self.watcher(4, holding=True)
        self.assertIsNone(self.ask("builders", "wo1", parent="a1"))
        self.hook("builders", "SubagentStart", agent_id="h1", agent_type="general-purpose")
        self.assertIn("holds", self.ask("builders", "wo1", parent="a1"), "a second one costs a place")


class TheLimit(Factory):
    def test_a_start_takes_a_place_and_its_end_frees_it(self):
        self.watcher(1)
        self.start("builders", "a1")
        self.assertEqual(self.running(), 1)
        why = self.ask("weavers")
        self.assertIn("REFUSED: no place is free for wo1", why)
        self.assertEqual(len(why.splitlines()), 1)
        self.assertIn("Do not try again", why)
        self.stop("builders", "a1")
        self.assertEqual(self.running(), 0)
        self.assertIsNone(self.ask("weavers"))

    def test_two_rooms_that_ask_for_the_last_place_at_once(self):
        """Eight tries, each two hooks at the same moment: one has it, and never both."""
        for n in range(8):
            for name in ("subagents.json", "subagents.jsonl"):
                if os.path.exists(os.path.join(self.floor, name)):
                    os.remove(os.path.join(self.floor, name))
            self.watcher(1)
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                got = list(pool.map(lambda s: self.ask(s, tool="t%d" % n), ("builders", "weavers")))
            self.assertEqual(sum(1 for g in got if g is None), 1, got)

    def test_the_vault_s_and_the_planner_s_are_not_counted(self):
        self.watcher(1)
        self.start("builders", "a1")
        for stem in ("vault", "planner"):
            self.assertIsNone(self.ask(stem))
        self.assertEqual(self.running(), 1)

    def test_a_factory_that_counts_nothing(self):
        self.settle("most = 0")
        for _ in range(3):
            self.assertIsNone(self.ask("builders"))
        self.assertFalse(os.path.exists(count.state_path(self.config)))

    def test_nothing_starts_while_the_kit_waits_to_start_the_whole_factory_again(self):
        """v2.0.0 (part 6, K1): what started now would be cut short; what runs comes to its end."""
        self.watcher(5)
        self.start("builders", "a1", "wo1")
        at, marks = os.path.join(self.root, "_tools", "repair"), os.path.join(self.root, "_tools", "launch")
        os.makedirs(at)
        os.makedirs(marks)
        for phase, refused in (("settle", True), ("start", False)):
            with open(os.path.join(at, "restart.json"), "w") as h:
                json.dump({"phase": phase, "agents": ["builders"], "asked": "", "at": time.time()}, h)
            got = self.ask("weavers")
            self.assertEqual("starts the whole factory again" in (got or ""), refused, got)
        with open(os.path.join(at, "restart.json"), "w") as h:
            json.dump({"phase": "settle", "agents": ["builders"], "asked": "", "at": time.time()}, h)
        self.assertIsNone(self.ask("builders", "wo1", parent="a1"), "without its helper the one that runs could not finish")
        most = self.config.places["most"]
        self.settle("most = 0")
        told_again = os.path.join(at, "put-off", "weavers.json")
        if os.path.exists(told_again):
            os.remove(told_again)
        self.assertIn("starts the whole factory again", self.ask("weavers") or "", "nothing is counted")
        self.assertTrue(os.path.exists(told_again), "it is told of its work again after the restart")
        folder = os.path.join(self.sb, "projects", "weavers", "s-weavers", "subagents")
        os.makedirs(folder, exist_ok=True)
        for finished in (True, False):
            with open(os.path.join(folder, "agent-w1.meta.json"), "w") as h:
                json.dump({"finished": finished}, h)
            got = self.hook("weavers", "PreToolUse", tool_name="SendMessage", tool_use_id="m1", tool_input={"to": "w1", "message": "go on"})
            self.assertEqual("starts the whole factory again" in (got or ""), finished, "one that ended is not set to work again")
        self.assertIsNone(self.ask("builders", "wo1", parent="a1"))
        self.settle("most = %d" % most)
        with open(os.path.join(marks, "+all.owner"), "w") as h:
            h.write("%d-1-1" % time.time())
        self.assertIsNone(self.ask("dyers"), "the owner's down ended it")

    def test_a_hold_starts_nothing_and_stops_nothing(self):
        self.watcher(5)
        self.start("builders", "a1")
        self.watcher(5, holding=True)
        self.assertIn("holds", self.ask("weavers"))
        self.assertEqual(self.running(), 1)
        self.assertEqual([c["stem"] for c in count.read(self.config)["waiting"]], ["weavers"], "told when the hold lifts")


class ParentsAndHelpers(Factory):
    def test_a_parent_and_two_helpers_with_one_place(self):
        self.watcher(1)
        self.start("builders", "a1")
        self.start("builders", "h1", parent="a1")            # on its parent's place, which waits for it
        self.assertEqual(self.running(), 1)
        why = self.ask("builders", parent="a1")
        self.assertIn("REFUSED: no place is free for another helper", why)
        self.assertEqual(count.read(self.config)["waiting"], [], "a subagent cannot be told: it is not in line")
        self.stop("builders", "h1")
        self.start("builders", "h2", parent="a1")
        self.stop("builders", "h2")
        self.stop("builders", "a1")
        self.assertEqual(self.running(), 0)

    def test_two_helpers_cost_two_and_their_parent_nothing(self):
        self.watcher(2)
        self.start("builders", "a1")
        self.start("builders", "h1", parent="a1")
        self.start("builders", "h2", parent="a1")
        self.assertEqual(self.running(), 2)

    def test_a_helper_s_order_is_its_parent_s(self):
        self.watcher(2)
        self.start("builders", "a1", order="wo7")
        self.start("builders", "h1", order="read the log", parent="a1")
        self.assertEqual([r["order"] for r in count.read(self.config)["running"]], ["wo7", "wo7"])

    def test_a_helper_left_when_its_parent_ends_holds_a_place(self):
        self.watcher(3)
        self.start("builders", "a1")
        self.start("builders", "h1", parent="a1")
        self.stop("builders", "a1")
        self.assertEqual(self.running(), 1)


class Lending(Factory):
    def test_an_unused_place_is_anyone_s(self):
        self.watcher(3)
        for n in range(3):
            self.start("builders", "a%d" % n)
        self.assertEqual(self.running("builders"), 3)
        self.assertIn("REFUSED", self.ask("builders"))

    def test_the_owner_has_the_very_next_one(self):
        """builders borrowed both of the others' places. weavers asks for its own back: the next place to free is its, though dyers waits
        since before and builders asks in between. Nothing running is stopped."""
        self.settle("inspection = 1")
        self.watcher(3)
        for n in range(3):
            self.start("builders", "a%d" % n)
        self.assertIn("in line", self.ask("builders", "wo2"))
        self.assertIn("in line", self.ask("weavers", "wo3"))
        self.assertEqual(self.running("builders"), 3)
        self.stop("builders", "a0")
        self.assertIn("kept for wo3", self.ask("builders", "wo2"))
        self.assertIsNone(self.ask("weavers", "wo3"))
        self.assertEqual([c["order"] for c in count.read(self.config)["waiting"]], ["wo2"])

    def test_inspection_never_waits_behind_a_borrower(self):
        self.watcher(2, ranks={"wo5": [1, 1, 0], "wo6": [1, 1, 0]})
        self.start("builders", "a1")
        self.start("builders", "a2")
        self.assertIn("in line", self.ask("dyers", "wo5"))
        self.assertIn("in line", self.ask("inspector", "wo1"))
        self.stop("builders", "a1")
        self.assertIn("kept for", self.ask("builders", "wo6"))
        self.assertIn("kept for wo1", self.ask("dyers", "wo5"), "an owner too, and its order is on the punch list")
        self.assertIsNone(self.ask("inspector", "wo1"))
        self.stop("builders", "a2")
        self.assertIsNone(self.ask("dyers", "wo5"))

    def test_goal_work_goes_before_the_punch_list_then_the_higher_score(self):
        self.settle("room = 1\ninspection = 1", agents="places = 1")
        ranks = {"wo2": [1, -90], "wo3": [0, -10], "wo4": [0, -40]}
        self.watcher(3, ranks=ranks)
        for stem in ("builders", "weavers", "dyers"):
            self.start(stem, "own-" + stem)
        for stem, order in (("builders", "wo2"), ("weavers", "wo3"), ("dyers", "wo4")):
            self.assertIn("in line", self.ask(stem, order))
        self.watcher(4, ranks=ranks)
        self.assertIn("kept for wo4", self.ask("builders", "wo2"))
        self.assertIn("kept for wo4", self.ask("weavers", "wo3"))
        self.assertIsNone(self.ask("dyers", "wo4"))
        self.watcher(5, ranks=ranks)
        self.assertIn("kept for wo3", self.ask("builders", "wo2"))
        self.assertIsNone(self.ask("weavers", "wo3"))

    def test_a_claim_told_and_not_taken_up_keeps_nobody_out(self):
        self.watcher(1)
        self.start("builders", "a1")
        self.assertIn("in line", self.ask("weavers", "wo3"))
        self.stop("builders", "a1")
        self.assertIn("kept for wo3", self.ask("builders", "wo2"))
        state = count.read(self.config)
        state["waiting"][0]["told"] = time.time() - 301
        count.write(self.config, state)
        self.assertIsNone(self.ask("builders", "wo2"))


class NoneIsLost(Factory):
    def test_a_killed_session(self):
        """The hook runs under a process named claude, which is killed: the next question frees its places."""
        self.watcher(1)
        fake = os.path.join(self.sb, "claude")
        with open(fake, "w") as h:
            h.write("#!/bin/bash\n\"$@\"\necho asked\nread x\n")
        os.chmod(fake, 0o755)
        data = {"hook_event_name": "PreToolUse", "session_id": "s-builders", "transcript_path": os.path.join(self.sb, "x.jsonl"), "tool_name": "Agent",
                "tool_use_id": "t1", "tool_input": {"description": "wo1: a piece"}}
        given = os.path.join(self.sb, "in.json")
        with open(given, "w") as h:
            json.dump(data, h)
        p = subprocess.Popen(["bash", fake, "bash", "-c", '"$0" "$1" --config "$2" builders < "$3"', sys.executable, HOOK, self.toml, given],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.stdin.close)
        self.assertEqual(p.stdout.readline().strip(), "asked")
        self.assertIn("REFUSED", self.ask("weavers"))
        p.kill()
        p.wait()
        self.assertIsNone(self.ask("weavers"))

    def test_a_start_that_failed_or_was_denied_gives_its_place_back_at_once(self):
        """The thirty-third review: the same call made right was refused for a minute."""
        self.watcher(1)
        self.start("builders", "a1")
        self.stop("builders", "a1")
        for event in ("PostToolUseFailure", "PermissionDenied"):
            for tool, given in (("Agent", {"description": "wo1", "subagent_type": "no-such"}), ("SendMessage", {"to": "a1", "message": "go on"})):
                self.assertIsNone(self.hook("builders", "PreToolUse", tool_name=tool, tool_use_id="c1", tool_input=given))
                self.hook("builders", event, tool_name=tool, tool_use_id="another")
                self.assertEqual(self.running(), 1)
                self.hook("builders", event, tool_name=tool, tool_use_id="c1")
                self.assertEqual(self.running(), 0, event + tool)
        self.start("builders", "a2")
        self.hook("builders", "PostToolUseFailure", tool_name="Agent", tool_use_id="toolu_%d_builders" % self.n)
        self.assertEqual(self.running(), 1, "one that started ends by its own word")

    def test_a_process_is_found_without_proc(self):
        """The thirty-second review: on a Mac every session looked the same, and a second one in a room's folder ended the first one's subagents."""
        fake = os.path.join(self.sb, "claude")
        with open(fake, "w") as h:
            h.write("#!/bin/bash\nread x\n")
        p = subprocess.Popen(["bash", fake], stdin=subprocess.PIPE)
        self.addCleanup(p.stdin.close)
        look = lambda pid, **more: count._process(pid, proc=self.sb, **more)                                                # noqa: E731
        got = look(p.pid)
        self.assertEqual((got[0], got[1]), (os.getpid(), ["bash", fake]))
        self.assertEqual(got[2], look(p.pid)[2])
        self.assertIs(look(p.pid, ps="/no/such/ps"), False, "nothing tells")
        p.kill()
        p.wait()
        self.assertIsNone(look(p.pid))

    def test_a_session_that_ended_or_was_cleared(self):
        self.watcher(1)
        self.start("builders", "a1")
        self.hook("builders", "SessionEnd", reason="prompt_input_exit")
        self.assertEqual(self.running(), 0)
        self.start("builders", "a2")
        self.hook("builders", "SessionStart", source="compact")
        self.assertEqual(self.running(), 1, "a compaction ends nothing")
        self.assertIn("in line", self.ask("builders", "wo3"))
        self.hook("builders", "SessionEnd", reason="clear")
        self.hook("builders", "SessionStart", source="clear", session_id="another")
        self.assertEqual((self.running(), count.read(self.config)["waiting"]), (1, []), "its background subagent runs on after a /clear")
        self.hook("builders", "SessionStart", source="compact", session_id="another")
        self.assertEqual(self.running(), 1, "the new session's compaction ends nothing either")
        self.assertIn("REFUSED", self.ask("weavers"))
        self.hook("builders", "SubagentStop", session_id="another", agent_id="a2")
        self.hook("weavers", "SessionEnd")
        self.assertEqual(self.running(), 0)
        self.start("builders", "a4")
        self.hook("builders", "SessionStart", source="startup", session_id="a third")
        self.assertEqual(self.running(), 0)

    def folder(self, stem, agent, **meta):
        where = os.path.join(self.sb, "projects", stem, "s-" + stem, "subagents")
        os.makedirs(where, exist_ok=True)
        with open(os.path.join(where, "agent-%s.jsonl" % agent), "w") as h:
            h.write("{}\n")
        with open(os.path.join(where, "agent-%s.meta.json" % agent), "w") as h:
            json.dump(meta, h)
        return os.path.join(where, "agent-%s" % agent)

    def test_a_subagent_that_never_reports_its_end(self):
        self.watcher(1)
        self.start("builders", "a1")
        self.folder("builders", "a1", agentType="general-purpose")
        self.assertIn("REFUSED", self.ask("weavers"))
        self.folder("builders", "a1", finished=True)          # Claude Code's own mark
        self.assertIsNone(self.ask("weavers"))

    def test_one_whose_transcript_has_been_silent_holds_no_place(self):
        self.watcher(1)
        self.start("builders", "a1")
        base = self.folder("builders", "a1")
        state = count.read(self.config)
        state["running"][0]["since"] -= 3600
        count.write(self.config, state)
        self.assertIn("REFUSED", self.ask("weavers"))
        os.utime(base + ".jsonl", (time.time() - 1900, time.time() - 1900))
        self.assertIsNone(self.ask("weavers"))

    def test_a_letter_to_one_freed_as_silent_reaches_it_until_it_has_ended(self):
        """The twenty-sixth review."""
        self.watcher(1)
        self.start("builders", "a1", "wo7")
        base = self.folder("builders", "a1")
        os.utime(base + ".jsonl", (time.time() - 1900, time.time() - 1900))
        state = count.read(self.config)
        state["running"][0]["since"] -= 3600
        count.write(self.config, state)
        self.start("weavers", "b1", "wo8")
        send = lambda: self.hook("builders", "PreToolUse", tool_name="SendMessage", tool_use_id="m1", tool_input={"to": "a1", "message": "go on"})     # noqa: E731
        self.assertIsNone(send())
        self.assertEqual(count.read(self.config)["waiting"], [])
        state = count.read(self.config)
        state["ended"][-1]["entry"]["process"] = [1, "another"]
        count.write(self.config, state)
        self.assertIn("REFUSED", send(), "its session went, and it with it (the twenty-seventh review)")
        self.folder("builders", "a1", finished=True)
        os.utime(base + ".jsonl", (time.time() - 1900, time.time() - 1900))
        self.assertIn("REFUSED", send(), "it is started again")

    def test_a_silent_parent_whose_helper_runs_keeps_its_place(self):
        self.watcher(1)
        self.start("builders", "a1")
        self.start("builders", "h1", parent="a1")
        state = count.read(self.config)
        for r in state["running"]:
            r["since"] -= 3600
        count.write(self.config, state)
        for agent, ago in (("a1", 1900), ("h1", 10)):
            base = self.folder("builders", agent)
            os.utime(base + ".jsonl", (time.time() - ago, time.time() - ago))
        self.assertIn("REFUSED", self.ask("weavers"))
        self.assertEqual({r["agent"] for r in count.read(self.config)["running"]}, {"a1", "h1"})

    def test_a_parent_whose_helper_has_just_ended_is_not_silent(self):
        self.watcher(1)
        self.start("builders", "a1")
        self.start("builders", "h1", parent="a1")
        state = count.read(self.config)
        for r in state["running"]:
            r["since"] -= 3600
        count.write(self.config, state)
        os.utime(self.folder("builders", "a1") + ".jsonl", (time.time() - 1900, time.time() - 1900))
        self.stop("builders", "h1")
        self.assertEqual([r["agent"] for r in count.read(self.config)["running"]], ["a1"])
        self.assertIn("REFUSED", self.ask("weavers"))

    def test_a_start_another_hook_refused_gives_its_place_back(self):
        self.watcher(1)
        self.assertIsNone(self.ask("builders"))
        self.assertIn("REFUSED", self.ask("weavers"))
        state = count.read(self.config)
        state["running"][0]["since"] -= 61
        count.write(self.config, state)
        self.assertIsNone(self.ask("weavers"))

    def test_one_started_again_by_a_message_asks_again(self):
        self.watcher(1)
        self.start("builders", "a1")
        self.stop("builders", "a1")
        self.start("weavers", "b1")
        send = lambda to: self.hook("builders", "PreToolUse", tool_name="SendMessage", tool_use_id="m1", tool_input={"to": to, "message": "go on"})  # noqa: E731
        self.assertIsNone(send("inspector"), "a letter to a session starts nothing")
        self.assertIn("REFUSED", send("a1"))
        state = count.read(self.config)
        state["ended"][0]["name"] = "wo1-tests"
        count.write(self.config, state)
        self.assertIn("REFUSED", send("wo1-tests"), "by the name it was given")
        self.stop("weavers", "b1")
        self.assertIsNone(send("a1"))
        self.hook("builders", "SubagentStart", agent_id="a1", agent_type="general-purpose")
        self.assertEqual(self.running("builders"), 1)


class WhenItCannotBeRead(Factory):
    def test_the_watcher_down(self):
        self.watcher(9, t=time.time() - 700)
        self.assertIsNone(self.ask("builders"))
        why = self.ask("builders")
        self.assertIn("the watcher silent", why)
        self.assertIn("in line", why)
        self.assertIsNone(self.ask("weavers"), "each its baseline")
        self.assertIsNone(self.ask("inspector"))
        self.assertIsNone(self.ask("inspector"))
        self.assertIn("REFUSED", self.ask("inspector"))

    def test_a_broken_state_is_read_back_from_the_log(self):
        self.watcher(2)
        self.start("builders", "a1")
        self.start("builders", "a2")
        self.stop("builders", "a2")
        with open(count.state_path(self.config), "w") as h:
            h.write('{"running": [')
        self.assertIsNone(self.ask("weavers"))
        self.assertIn("REFUSED", self.ask("dyers"))
        self.assertEqual(self.running(), 2)

    def test_neither_can_be_read(self):
        """A room has its baseline and no more, by its own session's folder."""
        self.watcher(9)
        self.start("builders", "a1")
        os.remove(count.state_path(self.config))
        os.remove(count.log_path(self.config))
        os.mkdir(count.state_path(self.config))
        os.mkdir(count.log_path(self.config))
        self.assertIsNone(self.ask("weavers"))
        where = os.path.join(self.sb, "projects", "builders", "s-builders", "subagents")
        os.makedirs(where)
        with open(os.path.join(where, "agent-a1.meta.json"), "w") as h:
            json.dump({"agentType": "general-purpose"}, h)
        why = self.ask("builders")
        self.assertIn("cannot be read", why)
        self.assertIn("1 of its own 1 run", why)
        self.assertIsNone(self.ask("builders", parent="a1"), "its first helper runs on its place")
        with open(os.path.join(where, "agent-a2.meta.json"), "w") as h:
            json.dump({"agentType": "general-purpose", "finished": True, "name": "wo1-tests"}, h)
        send = lambda to: self.hook("builders", "PreToolUse", tool_name="SendMessage", tool_use_id="m1", tool_input={"to": to, "message": "go on"})  # noqa: E731
        for to in ("a2", "wo1-tests"):
            self.assertIn("REFUSED", send(to), "it would start again")
        for to in ("a1", "inspector"):
            self.assertIsNone(send(to), "a letter")
        old = time.time() - 25 * 3600
        for name in os.listdir(where):            # the helper let start above never came, a minute ago
            if name.startswith("place-"):
                os.utime(os.path.join(where, name), (old, old))
        with open(os.path.join(where, "agent-a1.jsonl"), "w"):
            pass
        os.utime(os.path.join(where, "agent-a1.jsonl"), (old, old))
        self.assertIsNone(self.ask("builders"), "one killed with its session a day ago holds nothing")
        os.utime(os.path.join(where, "agent-a1.jsonl"))
        self.watcher(9, holding=True)
        self.assertIn("holds at its pace line", self.ask("weavers"))
        self.assertIsNone(self.ask("builders", parent="a1"), "its first helper, in a hold too")

    def test_a_hook_that_fails_starts_nothing_and_lets_everything_end(self):
        with open(self.toml, "a") as h:
            h.write("[broken\n")
        for event, code in (("PreToolUse", 2), ("SubagentStop", 1), ("SessionEnd", 1)):
            r = subprocess.run([sys.executable, HOOK, "--config", self.toml, "builders"], capture_output=True, text=True,
                               input=json.dumps({"hook_event_name": event, "tool_name": "Agent", "tool_input": {}}))
            self.assertEqual(r.returncode, code, event + r.stderr)


    def test_a_count_that_hangs_ends_itself(self):
        """The twenty-ninth review: a Mac has no `timeout`."""
        with open(HOOK) as h:
            text = h.read()
        self.assertEqual(text.count("signal.alarm(8)"), 1)
        code = "import sys; sys.argv = sys.argv[1:]; exec(compile(open(sys.argv[0]).read().replace('signal.alarm(8)', 'signal.alarm(1)'), sys.argv[0], 'exec'), {'__name__': '__main__', '__file__': sys.argv[0]})"
        p = subprocess.Popen([sys.executable, "-c", code, HOOK, "--config", self.toml, "builders"], stdin=subprocess.PIPE)
        self.addCleanup(p.stdin.close)
        self.assertEqual(p.wait(timeout=20), -signal.SIGALRM)

    def test_no_event_is_in_the_settings_twice(self):
        """The thirty-fifth review: JSON keeps the last of two, and the record of what is denied went with the first."""
        def once(pairs):
            self.assertEqual(len({k for k, _ in pairs}), len(pairs), [k for k, _ in pairs])
            return dict(pairs)
        agents = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HOOK))), "agents")
        for kind in sorted(os.listdir(agents)):
            path = os.path.join(agents, kind, "settings.template.json")
            if os.path.exists(path):
                with open(path) as h:
                    json.load(h, object_pairs_hook=once)

    def test_the_settings_refuse_where_the_hook_does_not_run(self):
        """Claude Code lets a call go on when its hook times out or exits with anything but 2."""
        for kind in ("room", "inspector"):
            with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HOOK))), "agents", kind, "settings.template.json")) as h:
                line = next(e for e in json.load(h)["hooks"]["PreToolUse"] if "Agent" in e["matcher"])["hooks"][0]["command"]
            for python, code in (("true", 0), ("/no/such/python", 2), ("false", 2)):
                r = subprocess.run(line.replace("{{python}}", python), shell=True, capture_output=True, text=True)
                self.assertEqual(r.returncode, code, r.stderr)
                self.assertEqual("REFUSED: the count of the places did not run" in r.stderr, bool(code))


class Settings(Factory):
    def test_the_old_limit_is_refused_and_named(self):
        with open(self.toml, "a") as h:
            h.write("\n[board]\nextra_places_max = 0\n")
        with self.assertRaisesRegex(factory_config.ConfigError, "places.most"):
            factory_config.load(self.toml)

    def test_the_baselines(self):
        self.assertEqual([self.config.baseline(s) for s in ("builders", "inspector", "vault")], [1, 2, 0])
        self.settle("room = 2", agents="places = 5")
        self.assertEqual([self.config.baseline(s) for s in ("builders", "weavers", "inspector")], [5, 2, 2])

    def test_what_is_no_number_of_places(self):
        for text, agents in (("room = 0", ""), ("most = -1", ""), ('inspection = "2"', ""), ("", "places = 0")):
            with self.subTest(text or agents), self.assertRaises(factory_config.ConfigError):
                self.settle(text, agents)


if __name__ == "__main__":
    unittest.main()
