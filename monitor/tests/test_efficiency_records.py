"""What the factory already records, read for the Efficiency screen (v15, K3 and K4): collector/efficiency_records.py.

  Board     a task's states over the vault's git history: its done day, done not accepted (proposed done -> open),
            parked and resumed (held -> claimed); a vault chore's claimed-to-done span
  Proven    a requirement counts once, on its task's done day, to the agent whose task it was: passing (or since replaced,
            proven when its task was done); an owner run row once it passes; a vault chore's check:: vault to the vault
  Mistakes  tests rejected (the inspector's letter), done not accepted (the board), run failed and run denied (the
            queue's verdicts), corrections (Supersedes, or a correction or withdrawal in the name), reverts (git log of a
            crew repository); a trade's tests rejected to its test-maker, done not accepted to its implementation; design
            sessions' corrections and the kit's `review:` fixes on a row of their own
  Rework    a task's first rework event: the first tests rejected, done not accepted, or resume after parking
  Active    a trade's task from the work package it received to the report it sent; the inspector's from the inspection
            to its answer; the vault's chore from claimed to done
  Privacy   counts, names and IDs only: no subject, path or body in what is returned
"""
import datetime
import os
import shutil
import subprocess
import tempfile
import unittest

from _collector_support import REPO  # noqa: F401  (puts collector/ on sys.path)
import _samples

import efficiency_records as R

DAY = 86400
T0 = datetime.datetime(2026, 11, 2, tzinfo=datetime.timezone.utc).timestamp()   # day 0, 00:00 UTC
UTC = datetime.timezone.utc


def day(n):
    return datetime.datetime.fromtimestamp(T0 + n * DAY, UTC).date().isoformat()


TASK = """---
type: {kind}
id: {id}
goal: "[[clock-g1]]"
component: {component}
rank: 1
state: {state}
tags: [task]
---

# {id} · CANARY title of {id}

## Requirements

- One. ^{id}-r1
"""

CONF = """---
type: conformance
task: "[[{id}]]"
accepted: abc1234
tags: [conformance]
---

# {id}

| Requirement | Test | Result | Commit |
| --- | --- | --- | --- |
{rows}
"""


def git(cwd, *args, when=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@example.invalid")
    if when is not None:
        stamp = "@%d +0000" % int(when)
        env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
    subprocess.run(["git", "-C", cwd] + list(args), check=True, capture_output=True, env=env)


class Toy(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="eff-records-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.vault = self.P("vault")
        self.mail = self.P("mail")
        self.store = self.P("builders", "store")
        self.kit = self.P("kit")
        for d in (self.vault, self.store, self.kit):
            os.makedirs(d)
            git(d, "init", "-q")
        self.states = {"clock-t1": "open", "clock-t2": "open", "clock-t3": "open"}
        self.kinds = {"clock-t1": ("task", "store"), "clock-t2": ("task", "store"), "clock-t3": ("chore", "vault")}
        self.board(0)
        for n, changes in ((2, {"clock-t1": "claimed", "clock-t3": "claimed"}), (3, {"clock-t1": "proposed done"}),
                           (4, {"clock-t1": "open"}), (5, {"clock-t1": "held"}), (6, {"clock-t1": "claimed"}),
                           (7, {"clock-t1": "proposed done", "clock-t3": "done"}), (8, {"clock-t1": "done", "clock-t2": "claimed"}),
                           (9, {"clock-t2": "done"})):
            self.states.update(changes)
            self.board(n + 0.5)
        self.write("vault/Conformance/clock-t1.md", CONF.format(id="clock-t1", rows="\n".join([
            "| clock-t1-r1 | t.py::a | passing | 1 |", "| clock-t1-r2 | t.py::b | replaced by clock-t2-r1 | 1 |",
            "| clock-t1-r3 | t.py::c | owner run | |"])))
        self.write("vault/Conformance/clock-t2.md", CONF.format(id="clock-t2", rows="| clock-t2-r1 | t.py::d | passing | 2 |"))
        self.write("vault/Conformance/clock-t3.md", CONF.format(id="clock-t3", rows="| clock-t3-r1 | factory check vault | passing | 3 |"))
        # letters
        self.letter("builders", 2 + 10 / 24, "orchestrator", "clock-t1-work-order", "a work package")
        self.letter("orchestrator", 3 + 9 / 24, "builders", "clock-t1-tests-ready", "a reply")
        self.letter("inspector", 3 + 10 / 24, "orchestrator", "clock-t1-tests", "an inspection")
        self.letter("orchestrator", 3 + 11 / 24, "inspector", "clock-t1-tests-rejected", "a reply")
        self.letter("vault", 5, "builders", "clock-t1-store-question", "a decision", extra="**Supersedes:** vault/x.md\n")
        self.letter("vault", 6, "claude_sigma", "correction-to-the-ledger-spec", "a vault update")
        self.letter("vault", 6.5, "orchestrator", "clock-t2-withdrawal", "awareness, no action")
        # run requests and their verdicts
        for rid, verdict, n in (("2026-11-05-builders-clock-t1-install", "ran, exit 2", 5),
                                ("2026-11-05-builders-clock-t1-load-test", "denied: not today", 5),
                                ("2026-11-06-builders-clock-t2-env", "ran, exit 0", 6)):
            self.write("mail/runs/handled/%s.md" % rid, "---\ntask: clock-t1\nfrom: builders\npurpose: CANARY\n---\n")
            self.write("mail/runs/handled/%s.verdict.md" % rid,
                       "**Verdict:** %s\n**When:** %sT12:00:00Z\n**By:** amelia\n" % (verdict, day(n)))
        # a revert in the crew repository, review fixes in the kit
        for i, msg in enumerate(("store: one commit per tick", 'Revert "store: one commit per tick"', "store: again")):
            self.write("builders/store/f%d.txt" % i, msg)
            git(self.store, "add", "-A")
            git(self.store, "commit", "-q", "-m", msg, when=T0 + (7 + i * 0.1) * DAY)
        for i, msg in enumerate(("v15 K1: x", "review: the fit's guard", "review: a test name", "Merge pull request #9")):
            self.write("kit/k%d.txt" % i, msg)
            git(self.kit, "add", "-A")
            git(self.kit, "commit", "-q", "-m", msg, when=T0 + 8 * DAY + i * 60)
        self.roster = {"vault": "vault", "orchestrator": "orchestrator", "inspector": "inspector", "builders": "trade"}
        self.rec = R.read(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                          owner="amelia", crew={self.store: "builders"}, kit=self.kit, tz=UTC)

    def P(self, *parts):
        return os.path.join(self.root, *parts)

    def write(self, rel, text, when=None):
        path = self.P(*rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(text)
        if when is not None:
            os.utime(path, (when, when))

    def board(self, n):
        for tid, state in self.states.items():
            kind, comp = self.kinds[tid]
            self.write("vault/Board/Tasks/%s.md" % tid, TASK.format(kind=kind, id=tid, component=comp, state=state))
        git(self.vault, "add", "-A")
        git(self.vault, "commit", "-q", "-m", "board", when=T0 + n * DAY)

    def letter(self, box, n, sender, slug, ask, extra=""):
        name = "%s-%s-%s.md" % (day(int(n)), sender, slug)
        self.write("mail/%s/%s" % (box, name), "**From:** %s\n**To:** %s\n**Subject:** CANARY subject\n**Asking for:** %s\n%s\nCANARY body\n"
                   % (sender, box, ask, extra), when=T0 + n * DAY)


class Board(Toy):
    def test_a_task_s_states_over_the_vault_s_history(self):
        h = self.rec["history"]["clock-t1"]
        self.assertEqual([s for _, s in h], ["open", "claimed", "proposed done", "open", "held", "claimed", "proposed done", "done"])
        self.assertEqual(self.rec["done"]["clock-t1"], day(8))

    def test_a_vault_chore_is_the_vault_s_active_task_from_claimed_to_done(self):
        self.assertEqual(self.rec["active"]["vault"], [(T0 + 2.5 * DAY, T0 + 7.5 * DAY, "clock-t3")])


class Proven(Toy):
    def test_each_requirement_once_on_its_task_s_done_day_to_its_agent(self):
        got = sorted((p["day"], p["task"], p["agent"], p["n"]) for p in self.rec["proven"])
        self.assertEqual(got, [(day(7), "clock-t3", "vault", 1), (day(8), "clock-t1", "builders", 2),
                               (day(9), "clock-t2", "builders", 1)])

    def test_an_owner_run_row_counts_once_it_passes(self):
        self.write("vault/Conformance/clock-t1.md", CONF.format(id="clock-t1", rows="\n".join([
            "| clock-t1-r1 | t.py::a | passing | 1 |", "| clock-t1-r2 | t.py::b | replaced by clock-t2-r1 | 1 |",
            "| clock-t1-r3 | t.py::c | passing | 9 |"])))
        rec = R.read(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                     owner="amelia", crew={self.store: "builders"}, kit=self.kit, tz=UTC)
        self.assertEqual([p["n"] for p in rec["proven"] if p["task"] == "clock-t1"], [3])

    def test_tasks_done_per_agent(self):
        self.assertEqual(sorted((d["day"], d["task"], d["agent"]) for d in self.rec["tasks_done"]),
                         [(day(7), "clock-t3", "vault"), (day(8), "clock-t1", "builders"), (day(9), "clock-t2", "builders")])


class Mistakes(Toy):
    def kinds_of(self, agent):
        return sorted((m["kind"], m["sub"]) for m in self.rec["mistakes"] if m["agent"] == agent)

    def test_each_kind_against_the_agent_that_made_it(self):
        self.assertEqual(self.kinds_of("builders"), [
            ("correction", ""), ("done not accepted", "implementation"), ("revert", ""), ("run denied", ""),
            ("run failed", ""), ("tests rejected", "test-maker")])
        self.assertEqual(self.kinds_of("orchestrator"), [("correction", "")], "a withdrawal in the name")

    def test_design_sessions_have_their_own_row(self):
        self.assertEqual(self.kinds_of("design"), [("correction", ""), ("review fix", ""), ("review fix", "")])

    def test_each_mistake_names_its_task_where_there_is_one(self):
        by = {(m["kind"], m["agent"]): m for m in self.rec["mistakes"]}
        self.assertEqual(by[("tests rejected", "builders")]["task"], "clock-t1")
        self.assertEqual(by[("done not accepted", "builders")]["task"], "clock-t1")
        self.assertEqual(by[("done not accepted", "builders")]["t"], T0 + 4.5 * DAY)


class Rework(Toy):
    def test_a_task_s_first_rework_event(self):
        self.assertEqual(self.rec["rework_from"], {"clock-t1": T0 + (3 + 11 / 24) * DAY})


class Active(Toy):
    def test_a_trade_s_task_from_its_work_package_to_its_report(self):
        self.assertEqual(self.rec["active"]["builders"], [(T0 + (2 + 10 / 24) * DAY, T0 + (3 + 9 / 24) * DAY, "clock-t1")])
        self.assertEqual(R.task_at(self.rec["active"], "builders", T0 + 3 * DAY), "clock-t1")
        self.assertIsNone(R.task_at(self.rec["active"], "builders", T0 + 4 * DAY), "overhead between tasks")

    def test_the_orchestrator_s_from_its_claim_to_proposed_done(self):
        # v15 re-review: the orchestrator's active task runs from the task's claim to its report of it proposed done,
        # from the board's history (clock-t1: claimed day 2, proposed done day 3; again day 6 to day 7)
        spans = [s for s in self.rec["active"]["orchestrator"] if s[2] == "clock-t1"]
        self.assertEqual(spans, [(T0 + 2.5 * DAY, T0 + 3.5 * DAY, "clock-t1"), (T0 + 6.5 * DAY, T0 + 7.5 * DAY, "clock-t1")])
        self.assertEqual([s[2] for s in self.rec["active"]["orchestrator"] if s[2] != "clock-t1"], ["clock-t2"],
                         "a vault chore is the vault's, not the orchestrator's")

    def test_the_inspector_s_from_the_inspection_to_its_answer(self):
        self.assertEqual(self.rec["active"]["inspector"], [(T0 + (3 + 10 / 24) * DAY, T0 + (3 + 11 / 24) * DAY, "clock-t1")])



class ActiveEndsAtDone(Toy):
    """v17.6 (K6): a row's task is the one the agent holds when the call is made; never a finished task. A trade's span
    ran from its work package to its next letter about the task, so a trade that wrote none kept the task for weeks
    and the ledger filed later work (11-15's subagent rows) under it. Every span now ends, at the latest, when its task
    is done; a work package after that opens none."""

    def setUp(self):
        super().setUp()
        # clock-t2: claimed day 8.5, done day 9.5; its work package day 8.6, and builders never writes about it again
        self.letter("builders", 8.6, "orchestrator", "clock-t2-work-order", "a work package")
        # a late work package for clock-t1, which is done on day 8.5
        self.letter("builders", 10, "orchestrator", "clock-t1-late-order", "a work package")
        self.rec = R.read(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                          owner="amelia", crew={self.store: "builders"}, kit=self.kit, tz=UTC)

    def test_a_trade_s_span_ends_when_its_task_is_done(self):
        spans = [s for s in self.rec["active"]["builders"] if s[2] == "clock-t2"]
        self.assertEqual(spans, [(T0 + 8.6 * DAY, T0 + 9.5 * DAY, "clock-t2")])
        self.assertEqual(R.task_at(self.rec["active"], "builders", T0 + 9 * DAY), "clock-t2")
        self.assertIsNone(R.task_at(self.rec["active"], "builders", T0 + 30 * DAY), "weeks later: no finished task")

    def test_a_work_package_after_its_task_is_done_opens_nothing(self):
        self.assertEqual([s for s in self.rec["active"]["builders"] if s[0] >= T0 + 10 * DAY], [])

    def test_the_orchestrator_s_open_span_ends_at_done(self):
        spans = [s for s in self.rec["active"]["orchestrator"] if s[2] == "clock-t2"]
        self.assertEqual(spans, [(T0 + 8.5 * DAY, T0 + 9.5 * DAY, "clock-t2")])

    def test_no_span_of_any_agent_runs_past_its_task_s_done(self):
        done_at = {tid: next(t for t, st in h if st == "done") for tid, h in self.rec["history"].items()
                   if any(st == "done" for _, st in h)}
        for agent, spans in self.rec["active"].items():
            for t0, t1, tid in spans:
                if tid in done_at:
                    with self.subTest(agent=agent, task=tid):
                        self.assertIsNotNone(t1)
                        self.assertLessEqual(t1, done_at[tid])

    def test_a_subagent_s_row_takes_its_parent_s_current_task(self):
        import efficiency_source
        src = efficiency_source.EfficiencySource.__new__(efficiency_source.EfficiencySource)
        src.records = self.rec
        self.assertEqual(src.task_of("builders", "test-maker", T0 + 9 * DAY), "clock-t2")
        self.assertIsNone(src.task_of("builders", "test-maker", T0 + 30 * DAY))
        self.assertIsNone(src.task_of("builders", "", T0 + 0.5 * DAY), "a fresh session before any work package: none")

GOAL = """---
type: goal
id: clock-g1
state: {state}
tags: [goal]
---

# clock-g1 · CANARY goal title

## Requirements

- The clock ticks. ^clock-g1-r1
{reviewed}"""

CONF4 = """---
type: conformance
task: "[[clock-t4]]"
accepted: {accepted}
tags: [conformance]
---

# clock-t4

| Requirement | Test | Result | Commit |
| --- | --- | --- | --- |
{rows}"""


class NotesHistory(unittest.TestCase):
    """v15 review (K8): requirements, goals, tests accepted and merges rerun from the vault's history, as each stood."""

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="eff-notes-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.vault = os.path.join(self.root, "vault")
        os.makedirs(self.vault)
        git(self.vault, "init", "-q")
        steps = [
            (0, {"task": "open", "goal": "planned"}),
            (1, {"goal": "working", "conf": ("abc1234", "")}),
            (2, {"conf": ("abc1234", "| clock-t4-r1 | t.py::a | pending | abc1234 |")}),
            (3, {"conf": ("abc1234", "| clock-t4-r1 | t.py::a | passing | def5678 |")}),
            (4, {"conf": ("abc1234", "| clock-t4-r1 | t.py::a | replaced by clock-t5-r1 | def5678 |"), "goal": "ready for review"}),
            (5, {"goal": "accomplished", "reviewed": "reviewed:: 2026-11-07\n"}),
        ]
        cur = {"reviewed": ""}
        for n, ch in steps:
            cur.update(ch)
            self.write("Board/Tasks/clock-t4.md", TASK.format(kind="task", id="clock-t4", component="store", state="open"))
            self.write("Board/Goals/clock-g1.md", GOAL.format(state=cur["goal"], reviewed=cur["reviewed"]))
            if "conf" in cur:
                self.write("Conformance/clock-t4.md", CONF4.format(accepted=cur["conf"][0], rows=cur["conf"][1]))
            git(self.vault, "add", "-A")
            git(self.vault, "commit", "-q", "-m", "vault", when=T0 + n * DAY + 3600)
        self.h = R.notes_history(self.vault)

    def write(self, rel, text):
        path = os.path.join(self.vault, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def at(self, n):
        return T0 + n * DAY + 3600

    def test_a_requirement_accepted_pending_passing_replaced(self):
        self.assertEqual(self.h["requirements"]["clock-t4-r1"],
                         [(self.at(0), "written"), (self.at(1), "tests accepted"), (self.at(2), "pending"), (self.at(3), "passing"),
                          (self.at(4), "replaced")])
        self.assertEqual(self.h["requirements"]["clock-g1-r1"], [(self.at(0), "written")], "a goal's own requirement")

    def test_a_goal_s_states_and_its_review(self):
        self.assertEqual(self.h["goals"]["clock-g1"], [(self.at(0), "planned"), (self.at(1), "working"),
                                                       (self.at(4), "ready for review"), (self.at(5), "accomplished")])
        self.assertEqual(self.h["reviewed"], [(self.at(5), "clock-g1")])

    def test_tests_accepted_and_the_commits_rows_were_rerun_at(self):
        self.assertEqual(self.h["accepted"], [(self.at(1), "clock-t4")])
        self.assertEqual(self.h["reruns"], [(self.at(3), "def5678")], "the accepted commit is no rerun; one commit once")

    def test_a_note_not_yet_committed_counts_at_its_time(self):
        self.write("Conformance/clock-t4.md", CONF4.format(accepted="abc1234", rows="| clock-t4-r1 | t.py::a | failing | 9999999 |"))
        later = T0 + 6 * DAY
        os.utime(os.path.join(self.vault, "Conformance", "clock-t4.md"), (later, later))
        h = R.notes_history(self.vault)
        self.assertEqual(h["requirements"]["clock-t4-r1"][-1], (later, "failing"))

    def test_counts_names_and_ids_only(self):
        text = repr(self.h)
        for needle in ("CANARY", self.root, "t.py"):
            self.assertNotIn(needle, text)


class DesignGaps(Toy):
    """v17.1 (K1): each question note's gap, timed by its first commit to the vault (else its file's time), for the
    base measures gaps.<found>.<kind>.<goal>. Board IDs, found:, kind: and times only: never a title."""

    def note(self, goal, title, found, kind, backfilled=False):
        self.write("vault/Questions/%s/%s.md" % (goal, title), "---\ntype: question\nfound: %s\nkind: %s\n%s---\n\n# %s\n"
                   % (found, kind, "backfilled: true\n" if backfilled else "", title))

    def test_each_gap_on_its_first_commit_s_time(self):
        self.note("clock-g1", "CANARY a silent spec", "build", "silent")
        self.note("clock-g1", "CANARY two sections", "review", "contradiction")
        git(self.vault, "add", "-A")
        git(self.vault, "commit", "-q", "-m", "questions", when=T0 + 3 * DAY)
        self.note("clock-g1", "CANARY filed later", "build", "ruling", backfilled=True)
        os.utime(self.P("vault", "Questions", "clock-g1", "CANARY filed later.md"), (T0 + 5 * DAY, T0 + 5 * DAY))
        git(self.vault, "mv", "Questions/clock-g1/CANARY a silent spec.md", "Questions/clock-g1/CANARY renamed.md")
        git(self.vault, "commit", "-q", "-m", "rename", when=T0 + 4 * DAY)
        rec = R.read(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                     owner="amelia", crew={self.store: "builders"}, kit=self.kit, tz=UTC)
        self.assertEqual(sorted(rec["gaps"]), [
            (T0 + 3 * DAY, "clock-g1", "build", "silent", False),
            (T0 + 3 * DAY, "clock-g1", "review", "contradiction", False),
            (T0 + 5 * DAY, "clock-g1", "build", "ruling", True)], "a move keeps its first commit's time")
        self.assertNotIn("CANARY", repr(rec["gaps"]))


class LetterSize(Toy):
    def test_a_letter_s_words_from_its_size_and_its_work_order(self):
        slug = "clock-t2-%s-12-the-store" % _samples.TOY_WO_PREFIX.lower()   # the factory's own prefix, as Health reads it
        self.letter("builders", 6, "orchestrator", slug, "a work package: the tests stage")
        rec = R.read(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"), roster=self.roster,
                     owner="amelia", crew={self.store: "builders"}, kit=self.kit, tz=UTC)
        L = [x for x in rec["letters"] if x["wo"]]
        self.assertEqual([x["wo"] for x in L], ["12"])
        path = os.path.join(self.mail, "builders", "%s-orchestrator-%s.md" % (day(6), slug))
        self.assertAlmostEqual(L[0]["words"], os.path.getsize(path) / 6.3)
        self.assertTrue(all("words" in x for x in rec["letters"]))
        for k in ("requirements", "goals", "reviewed", "accepted", "reruns"):
            self.assertIn(k, rec)


class Privacy(Toy):
    def test_counts_names_and_ids_only(self):
        text = repr(self.rec)
        for needle in ("CANARY", self.root, "one commit per tick", "the fit's guard"):
            self.assertNotIn(needle, text)


if __name__ == "__main__":
    unittest.main()
