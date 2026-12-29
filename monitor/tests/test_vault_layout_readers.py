"""v15.2 (K2): the monitor reads the vault laid out as method/vault-layout.md says, and the flat layout during the move.

  Same      the board sample regrouped (a folder per goal in Board/Tasks/, Conformance/ and Decisions/) reads exactly
            as the flat one: the board source's goals, tasks, conformance and upgrades; Health's upgrades and vault
            chores; the efficiency records' tasks and conformance rows
  Moved     a `git mv` into a goal's folder is not a new note: a task's states over the vault's history and a
            requirement's history run on through the move, and the base measures count a requirement once
  Record    the conformance notes' history is read from Conformance/'s own repository, which the vault's ignores
"""
import datetime
import os
import re
import shutil
import tempfile
import unittest

import _samples
from _collector_support import REPO  # noqa: F401  (collector/ on sys.path)
from test_efficiency_records import DAY, T0, TASK, UTC, git

import base_measures
import board_source
import efficiency_records as R
import health_source

SAMPLE = os.path.join(_samples.SAMPLES, "fleet-monitor-board", "vault")
GOAL_RE = re.compile(r'^goal:\s*"\[\[([^\]]+)\]\]"', re.M)


def regroup(vault):
    """The sample vault moved into the grouped layout, by the notes' own goals."""
    goal_of = {}
    for name in sorted(os.listdir(os.path.join(vault, "Board", "Tasks"))):
        with open(os.path.join(vault, "Board", "Tasks", name)) as h:
            goal_of[name[:-3]] = GOAL_RE.search(h.read()).group(1)
        os.makedirs(os.path.join(vault, "Board", "Tasks", goal_of[name[:-3]]), exist_ok=True)
        os.rename(os.path.join(vault, "Board", "Tasks", name), os.path.join(vault, "Board", "Tasks", goal_of[name[:-3]], name))
    for name in sorted(os.listdir(os.path.join(vault, "Conformance"))):
        gid = goal_of.get(name[:-3], name[:-3])
        os.makedirs(os.path.join(vault, "Conformance", gid), exist_ok=True)
        os.rename(os.path.join(vault, "Conformance", name), os.path.join(vault, "Conformance", gid, name))
    for name in sorted(os.listdir(os.path.join(vault, "Decisions"))):
        os.makedirs(os.path.join(vault, "Decisions", "p1-clock1"), exist_ok=True)
        os.rename(os.path.join(vault, "Decisions", name), os.path.join(vault, "Decisions", "p1-clock1", name))
    return goal_of


class Same(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="layout-readers-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.flat = os.path.join(self.root, "flat")
        self.grouped = os.path.join(self.root, "grouped")
        shutil.copytree(SAMPLE, self.flat)
        shutil.copytree(SAMPLE, self.grouped)
        self.goal_of = regroup(self.grouped)

    def test_the_board_source_reads_both_alike(self):
        a, b = board_source.read_vault(self.flat), board_source.read_vault(self.grouped)
        for key in ("goals", "tasks", "conformance", "upgrades"):
            with self.subTest(key=key):
                self.assertEqual(a[key], b[key])
                self.assertTrue(a[key])
        self.assertEqual(b["problems"], a["problems"])

    def test_health_reads_both_alike(self):
        self.assertEqual(health_source.read_upgrades(self.grouped, "Decisions")[0],
                         health_source.read_upgrades(self.flat, "Decisions")[0])
        self.assertEqual(health_source.vault_chores(self.grouped), health_source.vault_chores(self.flat))

    def test_the_efficiency_records_read_both_alike(self):
        a, b = R.read_tasks(self.flat), R.read_tasks(self.grouped)
        self.assertEqual({k: (v["type"], v["state"]) for k, v in a.items()},
                         {k: (v["type"], v["state"]) for k, v in b.items()})
        self.assertEqual(R.read_conformance(self.flat), R.read_conformance(self.grouped))
        self.assertTrue(R.read_conformance(self.grouped))

    def test_a_note_twice_is_read_once(self):
        tid = sorted(self.goal_of)[0]
        shutil.copy(os.path.join(self.grouped, "Board", "Tasks", self.goal_of[tid], tid + ".md"),
                    os.path.join(self.grouped, "Board", "Tasks", tid + ".md"))
        self.assertEqual(set(R.read_tasks(self.grouped)), set(R.read_tasks(self.flat)))


class Moved(unittest.TestCase):
    """A task's history and a requirement's, through a `git mv` into its goal's folder."""

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="layout-moved-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.vault = os.path.join(self.root, "vault")
        os.makedirs(self.vault)
        git(self.vault, "init", "-q")

    def task(self, rel, state, n):
        path = os.path.join(self.vault, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(TASK.format(kind="task", id="p1-t1-builders", component="store", state=state))
        git(self.vault, "add", "-A")
        git(self.vault, "commit", "-q", "-m", "board", when=T0 + n * DAY)

    def test_a_task_s_states_and_requirement_survive_the_move(self):
        self.task("Board/Tasks/p1-t1-builders.md", "open", 0)
        self.task("Board/Tasks/p1-t1-builders.md", "claimed", 1)
        os.makedirs(os.path.join(self.vault, "Board", "Tasks", "p1-clock1"))
        git(self.vault, "mv", "Board/Tasks/p1-t1-builders.md", "Board/Tasks/p1-clock1/p1-t1-builders.md")
        git(self.vault, "commit", "-q", "-m", "filed", when=T0 + 2 * DAY)
        self.task("Board/Tasks/p1-clock1/p1-t1-builders.md", "proposed done", 3)
        self.task("Board/Tasks/p1-clock1/p1-t1-builders.md", "done", 4)
        self.assertEqual(R.board_history(self.vault)["p1-t1-builders"],
                         [(T0, "open"), (T0 + DAY, "claimed"), (T0 + 3 * DAY, "proposed done"), (T0 + 4 * DAY, "done")])
        h = R.notes_history(self.vault)
        self.assertEqual(h["requirements"]["t1-r1"], [(T0, "written")], "written once, not again at the move")
        days = base_measures.days({"requirements": h["requirements"]}, UTC, today=datetime.date.fromtimestamp(T0 + 4 * DAY).isoformat())
        self.assertEqual(sum(d.get("requirements.written", 0) for d in days.values()), 1)
        self.assertTrue(all(d.get("requirements.state.written", 0) <= 1 for d in days.values()))

    def test_the_conformance_record_s_history_is_read_from_its_own_repository(self):
        self.task("Board/Tasks/p1-clock1/p1-t1-builders.md", "claimed", 0)
        conf = os.path.join(self.vault, "Conformance")
        os.makedirs(os.path.join(conf, "p1-clock1"))
        with open(os.path.join(self.vault, ".gitignore"), "w") as h:
            h.write("Conformance/\n")
        git(conf, "init", "-q")
        for n, (acc, row) in enumerate((("abc1234", ""), ("abc1234", "| t1-r1 | t.py::a | passing | def5678 |")), 1):
            with open(os.path.join(conf, "p1-clock1", "p1-t1-builders.md"), "w") as h:
                h.write('---\ntype: conformance\ntask: "[[p1-t1-builders]]"\naccepted: %s\ntags: [conformance]\n---\n\n'
                        "# p1-t1-builders\n\n| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n%s\n" % (acc, row))
            os.utime(os.path.join(conf, "p1-clock1", "p1-t1-builders.md"), (T0 + n * DAY, T0 + n * DAY))
            git(conf, "add", "-A")
            git(conf, "commit", "-q", "-m", "record", when=T0 + n * DAY)
        h = R.notes_history(self.vault)
        self.assertEqual(h["requirements"]["t1-r1"], [(T0, "written"), (T0 + DAY, "tests accepted"),
                                                            (T0 + 2 * DAY, "passing")])
        self.assertEqual(h["accepted"], [(T0 + DAY, "p1-t1-builders")])


if __name__ == "__main__":
    unittest.main()
