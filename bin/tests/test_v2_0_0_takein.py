"""v2.0.0 (part 6, K3): a project under way taken in from an older factory's vault and board (bin/takein.py). Everything here is invented."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")]
import board  # noqa: E402
import factory_config  # noqa: E402
import specreqs  # noqa: E402
import takein  # noqa: E402

ORDER = "wo" + "-4"
SPEC = """---
type: spec
tags: [spec]
---

# The Clock

## The store commits each tick
state:: built · tasks:: [[clock-t2]] ^clock-store

The store commits once.

- When a tick has observations, the store shall make one commit. ^clock-store-r1
  example:: when a tick has three, then one commit holds them
- The store shall keep the day's file. ^clock-store-r2
- The store shall say when it is full. ^clock-store-r3

## The ledger posts each tick
state:: planned · tasks:: [[ledger-t1]] ^clock-ledger

- The ledger shall post one entry. ^clock-ledger-r1
"""


def git(at, *args):
    return subprocess.run(["git", "-C", at, "-c", "user.name=x", "-c", "user.email=x@example.invalid"] + list(args), check=True,
                          capture_output=True, text=True).stdout


def put(top, rel, text):
    path = os.path.join(top, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as h:
        h.write(text if isinstance(text, str) else json.dumps(text))


def goal(gid, phase, state="accomplished", reqs=(), more=(), **front):
    return {"id": gid, "kind": "goal", "note": "Board/Goals/%s.md" % gid, "front": dict(
        {"type": "goal", "id": gid, "state": state}, **({"phase": phase} if phase else {}), **front),
        "body": [{"text": ["", "# %s · The goal %s" % (gid, gid), ""] + list(more) + ["## Requirements", ""]},
                 {"requirements": [{"id": "%s-r%d" % (gid, n), "text": t, "lines": []} for n, t in enumerate(reqs, 1)]}]}


def task(tid, goal_, state="done", reqs=(), builds=("[[The Clock#^clock-store]]",), more=(), log=(), kind="task", **front):
    """reqs: [(its text, [the spec's IDs it names], more lines)]"""
    return {"id": tid, "kind": "task", "note": "Board/Tasks/%s/%s.md" % (goal_, tid), "front": dict(
        {"type": kind, "id": tid, "goal": "[[%s]]" % goal_, "builds": list(builds), "component": "store", "state": state, "rank": "1", "replaces": []}, **front),
        "body": [{"text": ["", "# %s · The task %s" % (tid, tid), ""] + list(more) + ["## Requirements", ""]},
                 {"requirements": [{"id": "%s-r%d" % (tid, n), "text": r[0], "lines": ["  spec:: ^" + i for i in r[1]] + list(r[2] if len(r) > 2 else ())}
                                   for n, r in enumerate(reqs, 1)]}, {"log": True}], "log": list(log)}


def worked(tid, began, ended):
    """An order of a task, done."""
    return {"id": "wo" + "-%d" % (began % 1000 + 10), "task": tid, "status": "done", "picked_at": began, "since": ended}


SIGNED = 1770100000                     # after the day goals are signed off in these tests, 2026-02-01


def conformance(nid, rows):
    return "---\ntype: conformance\ntask: \"[[%s]]\"\ntags: [conformance]\n---\n\n# %s\n\n| Requirement | Test | Result | Commit |\n| --- | --- | --- | --- |\n%s" % (
        nid, nid, "".join("| %s | %s | %s | %s |\n" % r for r in rows))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="takein-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.old, self.root = os.path.join(self.tmp, "older", "vault"), os.path.join(self.tmp, "toyworks")
        os.makedirs(self.old)
        git(self.old, "init", "-q", "-b", "main")
        put(self.old, "Board/record/board.json", {"schema": 1})
        put(self.old, "Specs/The Clock.md", SPEC.replace("commits once", "commits twice"))
        put(self.old, ".gitignore", "Conformance/\n")
        git(self.old, "add", ".")
        git(self.old, "commit", "-qm", "the first words")
        put(self.old, "Specs/The Clock.md", SPEC)
        put(self.old, "Decisions/D-0001 Ticks Are UTC.md", "---\ntype: decision\ntags: [decision]\n---\n\n# D-0001 Ticks Are UTC\n")
        put(self.old, "Glossary.md", "---\ntype: glossary\ntags: [glossary]\n---\n\n# Glossary\n\n| Term | Means |\n| --- | --- |\n| tick | a beat |\n")
        put(self.old, "Home.md", "# Home\n")
        os.makedirs(os.path.join(self.old, "Conformance"))

    def older(self, phases=(("1", "2026-01-02", "2026-02-03"), ("2", "2026-02-04", None)), goals=None, tasks=(), orders=(), more=()):
        goals = [goal("clock-g1", "1", reqs=["The system runs off one clock."], started="2026-01-02", accomplished="2026-02-01"),
                 goal("ledger-g1", "2", "working")] if goals is None else goals
        for n, opened, closed in phases:
            put(self.old, "Board/record/phases/phase-%s.json" % n, {"id": "phase-%s" % n, "number": n, "order": float(n), "opened": opened, "closed": closed})
        for g in goals:
            put(self.old, "Board/record/goals/%s.json" % g["id"], g)
        for t in tasks:
            put(self.old, "Board/record/tasks/%s/%s.json" % (t["front"]["goal"].strip("[]"), t["id"]), t)
        for o in orders:
            put(self.old, "Board/record/orders/%s.json" % o["id"], o)
        for rel, text in more:
            put(self.old, rel, text)
        git(self.old, "add", ".")
        git(self.old, "commit", "-qm", "the board")

    def config(self, spaces=""):
        os.makedirs(os.path.join(self.root, "factory"), exist_ok=True)
        toml = os.path.join(self.root, "factory", "factory.toml")
        put(self.root, "factory/factory.toml", '[project]\nname = "Toyworks"\nroot = ".."\n[owner]\nname = "Owner"\n[layout]\nvault = "vault"\n'
            '[agents.shop]\ntype = "trade"\ndir = "shop"\nenv = "-"\n' + spaces)
        config = factory_config.load(toml)
        vault = config.vault_dir
        if not os.path.isdir(vault):
            os.makedirs(vault)
            git(vault, "init", "-q", "-b", "main")
            put(vault, "Glossary.md", "---\ntype: glossary\ntags: [glossary]\n---\n\n# Glossary\n\n| Term | Means |\n| --- | --- |\n")
            git(vault, "add", ".")
            git(vault, "commit", "-qm", "begun")
            board.convert(vault, 1000.0)
        return config

    def everything_there(self):
        """Every file of the older factory with its bytes and its time, .git too."""
        out = {}
        for base, _, names in os.walk(os.path.dirname(self.old)):
            for n in names:
                p = os.path.join(base, n)
                with open(p, "rb") as h:
                    out[p] = (h.read(), os.stat(p).st_mtime_ns)
        return out

    def intake(self, **kw):
        return takein.Intake(takein.Older(self.old), **kw)

    BUILT = dict(tasks=[task("clock-t2", "clock-g1", reqs=[("When a tick has observations, one commit.", ["clock-store-r1", "clock-store-r2"]),
                                                          ("It is quick.", [])])],
                 more=[("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "tests/test_store.py::test_one", "passing", "3f2a9c1"),
                                                                            ("clock-t2-r2", "tests/test_store.py::test_quick", "passing", "3f2a9c1")]))])


class WhatComesIn(Base):
    def test_the_whole_of_it_and_nothing_written_there(self):
        self.older(**self.BUILT)
        was = self.everything_there()
        config = self.config()
        said = takein.take(config, self.old)
        self.assertEqual(self.everything_there(), was, "it only reads there")
        vault = config.vault_dir
        for page in ("Specs/The Clock.md", "Decisions/D-0001 Ticks Are UTC.md", "Glossary.md"):
            with open(os.path.join(vault, page)) as a, open(os.path.join(self.old, page)) as b:
                self.assertEqual(a.read(), b.read(), page)
        self.assertIn("the first words", git(vault, "log", "--format=%s", "--", "Specs/The Clock.md"), "with its history")
        self.assertEqual(git(vault, "status", "--porcelain"), "")
        rec = board.load(vault)
        self.assertEqual({p: (x["opened"], x["closed"]) for p, x in rec.phases.items()}, {"p1": ("2026-01-02", "2026-02-03"), "p2": (None, None)})
        self.assertEqual({g: x["front"]["state"] for g, x in rec.goals.items()}, {"p1-clock": "accomplished", "p2-ledger": "planned"})
        self.assertEqual((rec.goals["p1-clock"]["front"]["accomplished"], rec.tasks, rec.orders), ("2026-02-01", {}, {}))
        self.assertEqual(rec.find("clock-g1")[1]["id"], "p1-clock", "the older name finds it")
        self.assertEqual([r["id"] for r in board.requirements(rec.goals["p1-clock"])], ["p1-clock-r1"])
        self.assertIn("goals: 2 there: 2 renamed", said)
        got = takein.read(vault)
        self.assertEqual(got["requirements"]["clock-store-r1"]["state"], "proven")
        self.assertEqual(got["requirements"]["clock-store-r1"]["tests"], ["tests/test_store.py::test_one"])
        self.assertEqual(got["requirements"]["clock-store-r1"]["commits"], ["3f2a9c1"])
        self.assertEqual(got["requirements"]["clock-store-r3"]["state"], "not proven")
        self.assertEqual([(v["id"], v["why"]) for v in got["vault"]], [("clock-t2-r2", "it names none of the spec's")])

    def test_one_old_tag_on_two_requirements(self):
        self.older(**self.BUILT)
        config = self.config()
        takein.take(config, self.old)
        known = specreqs.known(board.load(config.vault_dir), specreqs.read(config.vault_dir))
        self.assertEqual(specreqs.old_tags(config.vault_dir, known), {"clock-t2-r1": {"clock-store-r1", "clock-store-r2"}})

    def test_the_new_vault_passes_its_own_check(self):
        import fleetcheck
        self.older(tasks=self.BUILT["tasks"] + [task("ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])],
                   more=self.BUILT["more"])
        config = self.config()
        takein.take(config, self.old)
        found = fleetcheck.check_vault(config)
        ours = [str(f) for f in found if any(w in str(f) for w in ("Specs/", "Board/", "Decisions/")) and "layout.missing" not in str(f)]
        self.assertEqual(ours, [])

    def test_a_built_section_whose_task_was_opened_again_passes_the_check(self):
        import fleetcheck
        self.older(tasks=[dict(task("clock-t2", "clock-g1", "open", [("It commits.", ["clock-store-r1"])]), log=["- 07-01 open: reopened"])], more=self.BUILT["more"], orders=[worked("clock-t2", 1, 2)])
        config = self.config()
        takein.take(config, self.old)
        self.assertEqual(takein.older_tasks(config.vault_dir)[1], {"clock-t2"})
        self.assertEqual([f["found"] for f in fleetcheck.check_vault(config) if f["rule"] == "spec.built"], [])

    def test_twice(self):
        self.older(**self.BUILT)
        config = self.config()
        first = takein.take(config, self.old)
        at = git(config.vault_dir, "rev-parse", "HEAD")
        self.assertEqual(takein.take(config, self.old), first)
        put(config.vault_dir, "Specs/The Clock.md", SPEC + "\nA word of the vault's.\n")
        self.assertEqual(takein.take(config, self.old), first)
        self.assertEqual(git(config.vault_dir, "rev-parse", "HEAD"), at)
        with open(os.path.join(config.vault_dir, "Specs/The Clock.md")) as h:
            self.assertIn("A word of the vault's", h.read())
        put(self.old, "Home.md", "# Home again\n")
        git(self.old, "commit", "-qam", "later")
        self.assertIn("has changed since", takein.take(config, self.old)[-1])

    def test_stopped_between_its_two_halves(self):
        self.older(**self.BUILT)
        config = self.config()
        with mock.patch.object(board, "write_files", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            takein.take(config, self.old)
        self.assertIsNone(takein.read(config.vault_dir))
        os.remove(os.path.join(config.vault_dir, "Specs/The Clock.md"))          # it had not got that far
        put(self.old, "Home.md", "# Home again\n")
        git(self.old, "commit", "-qam", "later")
        takein.take(config, self.old)
        self.assertEqual(git(config.vault_dir, "status", "--porcelain"), "")
        self.assertEqual(len(git(config.vault_dir, "log", "--merges", "--format=%h").split()), 1)
        self.assertEqual(len(board.load(config.vault_dir).goals), 2)

    def test_a_page_changed_by_hand_there(self):
        self.older(**self.BUILT)
        put(self.old, "Specs/The Clock.md", SPEC.replace("The store shall say when it is full.", "The store shall say when it is nearly full."))
        put(self.old, "Specs/The Bell.md", "---\ntype: spec\ntags: [spec]\n---\n\n# The Bell\n")
        os.remove(os.path.join(self.old, "Decisions/D-0001 Ticks Are UTC.md"))
        config = self.config()
        said = " / ".join(takein.take(config, self.old))
        self.assertIn("in no commit, taken as they read: Specs/The Bell.md, Specs/The Clock.md", said)
        self.assertIn("taken as committed: Decisions/D-0001", said)
        self.assertIn("nearly full", specreqs.read(config.vault_dir)["clock-store-r3"].text)
        self.assertTrue(os.path.exists(os.path.join(config.vault_dir, "Specs/The Bell.md")))

    def test_a_page_moved_by_hand(self):
        self.older(**self.BUILT)
        os.makedirs(os.path.join(self.old, "Specs", "Core"))
        os.rename(os.path.join(self.old, "Specs/The Clock.md"), os.path.join(self.old, "Specs/Core/The Clock.md"))
        put(self.old, "Specs/Core/The Clock.md", SPEC.replace("make one commit", "make two commits"))
        config = self.config()
        said = " / ".join(takein.take(config, self.old))
        self.assertFalse(os.path.exists(os.path.join(config.vault_dir, "Specs/The Clock.md")))
        self.assertTrue(os.path.exists(os.path.join(config.vault_dir, "Specs/Core/The Clock.md")))
        self.assertNotIn("deleted there", said)
        self.assertEqual([takein.read(config.vault_dir)["requirements"]["clock-store-r%d" % n]["state"] for n in (1, 2)], ["not proven", "proven"])
        spec = specreqs.read(config.vault_dir)
        self.assertNotIn(spec.before("clock-store-r1"), (None, specreqs.digest(spec["clock-store-r1"])))

    def test_a_page_deleted_is_no_page_moved(self):
        put(self.old, "Decisions/D-0005 A.md", "# D-0005 A\n\nSo. ^why\n")
        self.older()
        os.remove(os.path.join(self.old, "Decisions/D-0005 A.md"))
        put(self.old, "Decisions/D-0006 B.md", "# D-0006 B\n\nThus. ^why\n")
        older = takein.Older(self.old)
        self.assertEqual((older.gone, sorted(older.by_hand)), (["Decisions/D-0005 A.md"], ["Decisions/D-0006 B.md"]))
        self.assertIn("Decisions/D-0005 A.md", older.pages)

    def test_a_page_that_was_no_text_and_a_picture_changed(self):
        with open(os.path.join(self.old, "Specs", "The Bell.md"), "wb") as h:
            h.write(b"# The Bell \xe9\n")
        put(self.old, "Attachments/a.png", "1")
        put(self.old, "Specs/The Clock.md", SPEC + "\n![[a.png]] ![[big.pdf]] [s](../Attachments/s.pdf#page=3)\n")
        put(self.old, "Attachments/s.pdf", "s")
        put(self.old, ".gitignore", "Conformance/\nbig.pdf\n")
        put(self.old, "Attachments/big.pdf", "b")
        self.older()
        put(self.old, "Attachments/a.png", "2")
        put(self.old, "Specs/The Bell.md", "# The Bell e\n")
        older = takein.Older(self.old)
        self.assertIn("The Bell.md was changed by hand", older.wrong[0])
        self.assertEqual((older.edited, sorted(older.held), older.lost), (["Attachments/a.png"], ["Attachments/a.png", "Attachments/s.pdf"], ["Attachments/big.pdf"]))

    def test_a_file_whose_name_is_no_text(self):
        self.older()
        with open(os.path.join(os.fsencode(self.old), b"caf\xe9.pdf"), "wb") as h:
            h.write(b"x")
        git(self.old, "add", ".")
        git(self.old, "commit", "-qm", "x")
        config = self.config()
        takein.take(config, self.old)
        self.assertEqual(len(board.load(config.vault_dir).goals), 2)

    def test_stopped_before_git_had_its_list(self):
        self.older(**self.BUILT)
        config = self.config()
        with mock.patch.object(board, "write_files", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            takein.take(config, self.old)
        git(config.vault_dir, "rm", "-r", "-q", "--cached", "Specs", "Decisions")
        put(config.vault_dir, "Specs/The Clock.md", SPEC[:120])
        takein.take(config, self.old)
        self.assertEqual(git(config.vault_dir, "status", "--porcelain"), "")

    def test_a_page_by_hand_that_is_no_text(self):
        self.older()
        with open(os.path.join(self.old, "Specs", "The Bell.md"), "wb") as h:
            h.write(b"# The Bell \xe9\n")
        self.assertIn("Specs/The Bell.md was changed by hand, that is in no commit, and it is not UTF-8", " ".join(self.intake().wrong))

    def test_the_pictures_its_pages_show(self):
        import fleetcheck
        put(self.old, "Specs/The Clock.md", SPEC + "\n| a | ![[states.png\\|300]] |\n\nAnd ![x](../Attachments/a%20b.png) and ![y](<../Attachments/c (d).png>) and [[lost.pdf]], as [[Rules#^r-one]] says.\n")
        for n in ("states.png", "a b.png", "c (d).png", "other.png"):
            put(self.old, "Attachments/" + n, n)
        put(self.old, "Rules.md", "# Rules\n\nOne. ^r-one\n")
        self.older(tasks=self.BUILT["tasks"] + [task("ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])],
                   more=self.BUILT["more"])
        config = self.config()
        put(config.vault_dir, "Rules.md", "# Rules\n")
        takein.take(config, self.old)
        self.assertEqual(sorted(os.listdir(os.path.join(config.vault_dir, "Attachments"))), ["a b.png", "c (d).png", "states.png"])
        found = [f["found"] for f in fleetcheck.check_vault(config) if f["path"].startswith("Specs/") and f["rule"].startswith("link")]
        self.assertEqual(found, ["[[lost.pdf]]: no note of that title"], "a link that was broken there is broken here")
        put(config.vault_dir, "Specs/The Clock.md", SPEC + "\n[[Rules#^r-two]]\n")
        self.assertIn("[[Rules#^r-two]]: no block ^r-two on Rules.md", [f["found"] for f in fleetcheck.check_vault(config)])

    def test_what_a_page_changed_by_hand_shows_and_a_glossary_in_no_commit(self):
        os.remove(os.path.join(self.old, "Glossary.md"))
        put(self.old, "Attachments/states.png", "x")
        self.older(**self.BUILT)
        put(self.old, "Specs/The Clock.md", SPEC + "\n![[states.png]] ![[new.png]]\n")
        put(self.old, "Attachments/new.png", "x")
        put(self.old, "Glossary.md", "# Glossary\n\nA beat.\n")
        config = self.config()
        said = " / ".join(takein.take(config, self.old))
        self.assertTrue(os.path.exists(os.path.join(config.vault_dir, "Attachments", "states.png")))
        self.assertIn("in no commit there, left there: Attachments/new.png", said)
        self.assertIn("taken as they read: Glossary.md, Specs/The Clock.md", said)
        with open(os.path.join(config.vault_dir, "Glossary.md")) as h:
            self.assertIn("A beat.", h.read())

    def test_decisions_under_their_goal_and_one_the_vault_took_by_default(self):
        import fleetcheck
        put(self.old, "Decisions/clock-g1/D-0002 Beats.md", "---\ntype: decision\nby: vault\nby_default: true\nprovisional: confirmed\nconfirm_by: design\n"
            "made: 2026-01-02T10:00\nanswered: 2026-01-03T10:00\nanswered_by: design\ntags: [decision]\n---\n\n# D-0002 Beats\n")
        put(self.old, "Questions/clock-g1/How Many Beats.md", "---\ntype: question\nkind: design\ntags: [question]\n---\n\n# How Many Beats\n\n"
            "default:: one\nundo:: nothing\nsettled:: [[D-0002 Beats]]\nIt parked [[clock-t2]].\n")
        put(self.old, "Questions/Another.md", "# Another\n")
        put(self.old, "Decisions/D-0007 Dial.md", "---\ntype: decision\ntags: [decision]\n---\n\n# D-0007 Dial\n\n![[Dial.png]]\n")
        with open(os.path.join(self.old, "Questions/clock-g1/Dial.png"), "wb") as h:
            h.write(b"\x89PNG")
        self.older(**self.BUILT)
        put(self.old, "Decisions/D-0003 Bells.md", "---\ntype: decision\nby: vault\nby_default: true\nprovisional: true\nconfirm_by: design\n"
            "made: 2026-01-02T10:00\ntags: [decision]\n---\n\n# D-0003 Bells\n")
        put(self.old, "Questions/How Many Bells.md", "---\ntype: question\nkind: design\ntags: [question]\n---\n\n# How Many Bells\n\n"
            "default:: one\nundo:: nothing\nsettled:: [[D-0003 Bells]]\n")
        config = self.config()
        takein.take(config, self.old)
        self.assertTrue(os.path.exists(os.path.join(config.vault_dir, "Questions/p1-clock/How Many Beats.md")))
        self.assertFalse(os.path.exists(os.path.join(config.vault_dir, "Questions/clock-g1/How Many Beats.md")))
        self.assertFalse(os.path.exists(os.path.join(config.vault_dir, "Questions/Another.md")))
        self.assertIn("Questions/How Many Bells.md", takein.read(config.vault_dir)["by_hand"])
        self.assertEqual([f for f in fleetcheck.check_vault(config) if f["path"].startswith(("Decisions/", "Questions/")) and f["rule"] != "layout.missing"], [])

    def test_a_page_in_no_commit_that_the_new_vault_has_too(self):
        self.older()
        put(self.old, "Specs/The Bell.md", "# The Bell\n")
        config = self.config()
        put(config.vault_dir, "Specs/The Bell.md", "# Our bell\n")
        with self.assertRaisesRegex(takein.Wrong, "The Bell.md is in the new vault already"):
            takein.take(config, self.old)

    def test_no_spec_job_for_the_older_factory_s_own_commits(self):
        import changeorder
        import floor
        sys.path[:0] = [os.path.join(KIT, "monitor", "collector")]
        import work_source
        git(self.old, "commit", "-q", "--allow-empty", "-m", "spec\n\nChange-order: vault/two-a-day.md")
        self.older(**self.BUILT)
        config = self.config()
        seen = git(config.vault_dir, "rev-parse", "HEAD").strip()
        takein.take(config, self.old)
        self.assertEqual((floor.spec_jobs(config, seen), work_source.applied_change_orders(config.vault_dir)), ([], []))
        self.assertIsNone(changeorder.applied(config.vault_dir, "vault/two-a-day.md"))
        self.assertTrue(changeorder.applied(self.old, "vault/two-a-day.md"), "a vault with nothing taken in reads as before")
        put(config.vault_dir, "Specs/The Clock.md", SPEC + "\nMore.\n")
        git(config.vault_dir, "commit", "-qam", "ours")
        self.assertEqual(len(floor.spec_jobs(config, seen, now=time.time() + 1e6)), 1)

    def test_a_goal_s_own_words_and_what_is_signed_off(self):
        import closing
        import fleetcheck
        import projectversion
        put(self.old, "House Rules.md", "# House Rules\n")
        self.older(phases=(("1", "2026-01-02", None), ("2", None, None)), goals=[
            goal("clock-g1", "1", reqs=["The system follows [[House Rules]]."], accomplished="2026-02-01"),
            goal("ledger-g1", "2", "working", reqs=["It adds up."], more=["carried forward:: [[clock-t3]] - `r1` why · to [[bell-g1]]", "setup::", "- [ ] owner: the disk is bought", ""])], more=[
                ("Conformance/clock-g1.md", conformance("clock-g1", [("clock-g1-r1", "t.py::x", "passing", "abc1234")]))])
        path = os.path.join(self.old, "Board/record/goals/ledger-g1.json")
        with open(path) as h:
            item = json.load(h)
        item["body"][1]["requirements"][0]["lines"] = ["  check:: vault", "  spec:: ^clock-ledger-r1, [[The Clock#^clock-store-r1]]", "  example:: when x, then as [[Rules#^r-one]] says", "  met:: there"]
        put(self.old, "Board/record/goals/ledger-g1.json", item)
        git(self.old, "commit", "-qam", "x")
        config = self.config("[spaces.store]\nroom = \"shop\"\ntest = \"x\"\n")
        takein.take(config, self.old)
        rec = board.load(config.vault_dir)
        self.assertEqual(board.requirements(rec.goals["p2-ledger"])[0]["lines"], ["  check:: vault", "  spec:: clock-ledger-r1, [[The Clock#^clock-store-r1]]", "  example:: when x, then as [[Rules#^r-one]] says"])
        put(config.vault_dir, "Rules.md", "# Rules\n")
        import fleetcheck
        self.assertEqual([f for f in fleetcheck.check_vault(config) if "p2-ledger.md" in f["path"] + f["found"] and f["rule"] != "board.setup"], [])
        self.assertEqual(closing.of(rec).uncovered("1"), [])
        with open(os.path.join(config.vault_dir, "Board/Goals/p2-ledger.md")) as h:
            text = h.read()
        self.assertIn("setup::\n- [ ] owner: the disk is bought\n\n## Requirements\n", text)
        self.assertNotIn("carried forward", text)
        self.assertEqual([f for f in fleetcheck.check_vault(config) if f["path"].startswith("Board/Goals/p1")], [])
        one = ["p1-clock-r1"]
        for ran in ({}, {"t": {"tags": ["clock-g1-r1"], "how": "skipped"}}):       # none at all: asked for again
            takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 0 if ran else 4, "said": "", "tests": ran})
            config.version_one = one
            self.assertEqual(projectversion.needs(config, rec)[0][2], True)
        shutil.rmtree(self.root)
        config = self.config("[spaces.store]\nroom = \"shop\"\ntest = \"x\"\n")
        takein.take(config, self.old)
        takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 1, "said": "", "tests": {"t": {"tags": ["clock-g1-r1"], "how": "failed"}}})
        config.version_one = ["p1-clock-r1", "p2-ledger-r1"]
        self.assertEqual([x[1:] for x in projectversion.needs(config, rec)], [("not proven: a test of it fails here", False), ("its goal is not signed off", False)])
        out = []
        board.run(["show", "p1-clock-r1"], config, "planner", 5000.0, out=out.append)
        self.assertIn("a test of it fails here", out[0])

    def commit(self):
        git(self.old, "add", "-A")
        git(self.old, "commit", "-qm", "x")

    def page(self, name, block, state="built", says="", reqs=2):
        put(self.old, "Specs/%s.md" % name, "---\ntype: spec\ntags: [spec]\n---\n\n# %s\n\n## What it is\nstate:: %s · tasks:: [[clock-t2]] ^%s\n\nWords.\n\n%s%s" % (
            name, state, block, "".join("- The clock shall tick %d. ^%s-r%d\n" % (n, block, n) for n in range(1, reqs + 1)), says))

    def test_a_spec_arranged_anew_in_no_commit_stops_it_until_it_is_committed(self):
        line = next(l for l in SPEC.split("\n") if l.endswith("^clock-store-r1"))
        call = "The store commits once.\n\n> [!pending] %s\n> Changed, clock-store-r1, to read:\n> - The store shall make two commits.\n> Prose, to read:\n> Twice."
        pending = SPEC.replace("state:: built", "state:: pending").replace("The store commits once.", call % "[[clock-t9]]")
        store = "---\ntype: spec\ntags: [spec]\n---\n\n# The Store\n\n## The store of it\nstate:: built · tasks:: [[clock-t2]] ^clock-store\n\n%s\n" % line
        for what, committed, now, more in (
                ("a requirement taken to another page", SPEC, SPEC.replace(line + "\n", ""), {"The Store": store}), ("a new page with a section", SPEC, SPEC, {"The Store": store}),
                ("a page gone", SPEC, None, {}), ("a page renamed", SPEC, None, {"The Store": SPEC}), ("a change folded in", pending, SPEC, {}),
                ("a change given to a task that is done", pending, pending.replace("clock-t9", "clock-t2"), {}), ("a state written", SPEC, SPEC.replace("state:: built", "state:: planned"), {}),
                ("a requirement written", SPEC, SPEC.replace(line, line + "\n- It shall. ^clock-store-r9"), {}), ("a bullet spoiled", SPEC, SPEC.replace(line, line.replace("- ", "-", 1)), {}),
                ("a requirement quoted", SPEC, SPEC.replace(line, "> " + line), {}), ("a heading before a change", pending, pending.replace("> [!pending]", "## Notes\n\n> [!pending]"), {})):
            with self.subTest(what=what):
                self.setUp()
                put(self.old, "Specs/The Clock.md", committed)
                self.older(**self.BUILT)
                if now is None:
                    os.unlink(os.path.join(self.old, "Specs/The Clock.md"))
                else:
                    put(self.old, "Specs/The Clock.md", now)
                for page, text in more.items():
                    put(self.old, "Specs/%s.md" % page, text)
                self.assertIn("in no commit: put them back as committed", " ".join(self.intake().wrong))
                self.commit()
                self.assertEqual(self.intake().wrong, [])

    def test_a_task_about_a_page_that_has_another_name_now(self):
        for name, block in ("C", "overview"), ("B", "other"):
            self.page(name, block)
        self.page("D", "overview", reqs=0)
        rows = [("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "t.py::x", "passing", "abc1234")]))]
        self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("It.", ["overview-r1"])]), task("clock-t8", "ledger-g1", "planned", builds=["[[A#^overview]]"])], more=rows)
        got = self.intake()
        self.assertEqual(got.requirements["overview-r1"]["state"], "not proven")
        self.assertEqual([p["requirements"] for p in got.pile if p["id"] == "clock-t8"], [["overview-r1", "overview-r2"]])

    def test_a_requirement_that_stands_on_a_page_without_its_section(self):
        line = next(l for l in SPEC.split("\n") if l.endswith("^clock-store-r1"))
        put(self.old, "Specs/The Clock.md", SPEC.replace(line + "\n", ""))
        self.page("The Bell", "bell-rings", says=line + "\n")
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t8", "clock-g1", "planned", builds=["[[The Clock#^clock-store]]"])], more=self.BUILT["more"])
        self.assertEqual(self.intake().requirements["clock-store-r1"]["state"], "not proven")

    def test_a_task_of_a_section_so_taken_apart_goes_to_the_planner(self):
        line = next(l for l in SPEC.split("\n") if l.endswith("^clock-store-r1"))
        put(self.old, "Specs/The Clock.md", SPEC.replace(line + "\n", ""))
        self.page("The Bell", "bell-rings", state="planned", says=line + "\n")
        self.older(tasks=self.BUILT["tasks"] + [task("ledger-t8", "ledger-g1", "planned", [("More.", ["clock-store-r1"])], ["[[The Bell#^bell-rings]]"])], more=[
            ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r2", "t.py::x", "passing", "abc1234")]))])
        got = self.intake()
        self.assertIn("ledger-t8", [p["id"] for p in got.pile])
        self.assertEqual(got.requirements["clock-store-r1"]["why"], "ledger-t8 says otherwise")

    def test_a_task_about_one_of_two_sections_settles_the_change_of_neither(self):
        for name in "B", "C":
            self.page(name, "overview", "pending", "> [!pending] change order x\n> Prose, to read:\n> More.\n", reqs=0)
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t8", "ledger-g1", "planned", builds=["[[A#^overview]]"])], more=self.BUILT["more"])
        self.assertIn("A change of B, C", [p["title"] for p in self.intake().pile])

    def test_a_change_under_a_heading_of_its_own(self):
        for says in "Changed, clock-store-r1, to read:\n> - The store shall make two commits.", "Prose, to read:\n> Twice.", "Removed: clock-store-r1":
            with self.subTest(says=says):
                self.setUp()
                put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]]").replace(
                    "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t2]]\n> Changed, clock-store-r2, to read:\n> - The store shall keep two files.")
                    + "\n## Waiting\n\n> [!pending] change order y\n> %s\n" % says)
                self.older(**self.BUILT)
                got = self.intake()
                self.assertEqual(got.wrong, [])
                if says.startswith("Prose"):
                    self.assertIn(takein.UNBUILT, " ".join(p["why"] for p in got.pile if p["kind"] == "change"))
                else:
                    self.assertEqual(got.requirements["clock-store-r1"]["state"], "not proven")
                    self.assertIn("clock-store-r1", [i for p in got.pile for i in p["requirements"]])

    def test_a_change_kept_on_a_page_of_its_own(self):
        head = "---\ntype: spec\ntags: [spec]\n---\n\n# Waiting\n\n> [!pending] %s\n> %s\n"
        for name in "Waiting", "A Waiting":
            for by, says, state, pile in (
                    ("change order y", "Changed, clock-store-r1, to read:\n> - The store shall make two commits.", None, None),
                    ("change order y", "Removed: clock-store-r1", None, None), ("change order y", "Prose, to read:\n> Twice.", "proven", ["page " + name]),
                    ("change order y", "Added, as clock-new-r1:\n> - The store shall sing.", "proven", ["clock-new", "page " + name]), ("[[clock-t2]]", "Prose, to read:\n> Twice.", "proven", [])):
                with self.subTest(name=name, says=says, by=by):
                    self.setUp()
                    put(self.old, "Specs/%s.md" % name, head % (by, says))
                    self.older(**self.BUILT)
                    got = self.intake()
                    if state is None:             # no reader of the spec puts the two together
                        self.assertIn("a change of clock-store-r1 is kept on one page", " ".join(got.wrong))
                        continue
                    self.assertEqual((got.requirements["clock-store-r1"]["state"], got.spec["clock-store-r1"].page), (state, "The Clock"))
                    self.assertEqual(sorted(p["id"] for p in got.pile), pile)

    def test_a_built_change_of_another_section_builds_no_pending_one(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built", "state:: pending") + "\n## Waiting\n\n> [!pending] [[clock-t2]]\n> Added, as clock-new-r1:\n> - It shall sing.\n")
        self.older(**self.BUILT)
        got = self.intake()
        self.assertEqual([got.requirements["clock-store-r%d" % n]["state"] for n in (1, 2)], ["not proven"] * 2)
        self.assertIn("clock-store", [p["id"] for p in got.pile])

    def test_a_change_before_any_section_holds_back_a_built_one_too(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built", "state:: pending").replace("The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t2]]\n"
            "> Changed, clock-store-r1, to read:\n> - The store shall make two commits.").replace("# The Clock\n", "# The Clock\n\n> [!pending] change order y\n> Prose, to read:\n> Twice.\n", 1))
        self.older(**self.BUILT)
        got = self.intake()
        self.assertEqual(got.loose, ["The Clock"])
        self.assertEqual([got.requirements["clock-store-r%d" % n]["state"] for n in (1, 2, 3)], ["not proven"] * 3)
        self.assertEqual(sorted(i for p in got.pile for i in p["requirements"]), ["clock-store-r%d" % n for n in (1, 2, 3)])

    def test_a_requirement_in_no_section_beside_a_change_in_none(self):
        for by, state in (("change order z", "not proven"), ("[[clock-t2]]", "proven")):
            with self.subTest(by=by):
                self.setUp()
                put(self.old, "Specs/The Clock.md", SPEC + "\n## Loose\n\n- The store shall hum. ^clock-hum-r1\n\n> [!pending] %s\n> Prose, to read:\n> Loudly.\n" % by)
                self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("It.", ["clock-hum-r1"])])], more=[("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "t.py::x", "passing", "a")]))])
                got = self.intake()
                self.assertEqual(got.requirements["clock-hum-r1"]["state"], state)
                self.assertEqual([p["requirements"] for p in got.pile if p["id"] == "page The Clock"], [["clock-hum-r1"]] if state == "not proven" else [])
                self.assertEqual([v["id"] for v in got.vault if "callout of no section" in v["why"]], [] if state == "not proven" else ["The Clock"])

    def test_a_requirement_that_stands_beside_a_change_under_another_name(self):
        rows = [("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "t.py::x", "passing", "a")]))]
        change = "> [!pending] change order z\n> Prose, to read:\n> Loudly.\n"
        for page, rid, item in (("# The  Bell, Too\n\n- It shall ring. ^clock-store-r9\n\n" + change, "clock-store-r9", "page The Bell Too"),
                                ("# The  Bell, Too\n\n## Loose\nstate:: pending ^clock-loose\n\n- It shall hum. ^clock-hum-r1\n\n" + change, "clock-hum-r1", "clock-loose")):
            with self.subTest(rid=rid):
                self.setUp()
                put(self.old, "Specs/The  Bell, Too.md", "---\ntype: spec\ntags: [spec]\n---\n\n" + page)
                self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("It.", [rid])])], more=rows)
                got = self.intake()
                self.assertEqual(got.requirements[rid]["state"], "not proven")
                self.assertEqual([p["requirements"] for p in got.pile if p["id"] == item], [[rid]])

    def test_each_older_proof_is_asked_for_here(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("Web.", ["clock-store-r1"])])], more=self.BUILT["more"] + [
            ("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "web/clock.test.js", "passing", "abc1234")]))])
        takein.take(config, self.old)
        for tags, state in ((["clock-t2-r1"], "not proven"), (["clock-t2-r1", "clock-t3-r1"], "proven")):
            self.ran(config, run=self.passing(*tags))
            done = takein.read(config.vault_dir)
            self.assertEqual(done["requirements"]["clock-store-r1"]["state"], state)
            self.assertEqual([p["why"] for p in done["pile"] if p["id"] == "clock-store-r1"], [
                "it was proven there by clock-t3-r1 too, and no test that ran here carries that tag"] if state == "not proven" else [])

    def test_what_was_replaced_and_not_proven_since_is_settled_by_no_older_test(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("So.", ["clock-store-r1"])]), task("clock-t5", "clock-g1", reqs=[("Else.", ["clock-store-r3"])])], more=[
            ("Conformance/%s.md" % t, conformance(t, [(t + "-r1", "t.py::x", how, "abc1234")])) for t, how in (("clock-t2", "replaced by clock-t5-r1"), ("clock-t3", "passing"), ("clock-t5", "passing"))])
        takein.take(config, self.old)
        self.ran(config, run=self.passing("clock-t3-r1", "clock-t5-r1"))
        done = takein.read(config.vault_dir)
        self.assertEqual((done["requirements"]["clock-store-r1"]["state"], "clock-store-r1" in [p["id"] for p in done["pile"]]), ("not proven", True))

    def test_a_link_in_no_commit(self):
        self.older(**self.BUILT)
        put(self.old, "Real/Bell.md", SPEC.replace("clock-", "bell-"))
        os.symlink("../Real/Bell.md", os.path.join(self.old, "Specs/Bell.md"))
        os.symlink("../Real", os.path.join(self.old, "Decisions/Shared"))
        for p in "Decisions/D-0001 Ticks Are UTC.md", "Glossary.md":
            if os.path.exists(os.path.join(self.old, p)):
                os.unlink(os.path.join(self.old, p))
            os.symlink("/tmp", os.path.join(self.old, p))
        said = " ".join(self.intake().wrong)
        for p in "Specs/Bell.md", "Decisions/Shared", "Decisions/D-0001 Ticks Are UTC.md", "Glossary.md":
            self.assertIn(p + " is a link, in no commit", said)

    def test_the_item_of_a_task_that_builds_a_change_names_all_it_holds(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built", "state:: pending").replace("The store commits once.", "The store commits once.\n\n> [!pending] change order x\n> Prose, to read:\n> Twice."))
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t9", "ledger-g1", "planned", [("It.", ["clock-store-r3"])], builds=["[[The Clock#^clock-store]]"])], more=self.BUILT["more"])
        self.assertEqual([(p["id"], sorted(p["requirements"])) for p in self.intake().pile], [("clock-t9", ["clock-store-r%d" % n for n in (1, 2, 3)])])

    def test_a_change_in_prose_whose_requirements_unfinished_tasks_name(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built", "state:: pending").replace("The store commits once.", "The store commits once.\n\n> [!pending] change order x\n> Prose, to read:\n> Twice."))
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t8", "ledger-g1", "planned", [("It.", ["clock-store-r%d" % n for n in (1, 2, 3)])], builds=[])], more=self.BUILT["more"])
        self.assertEqual(sorted((p["kind"], p["id"]) for p in self.intake().pile), [("change", "clock-store"), ("task", "clock-t8")])

    def test_a_folder_of_the_vault_that_is_a_link(self):
        os.rename(os.path.join(self.old, "Specs"), self.old + "-specs")
        os.symlink(self.old + "-specs", os.path.join(self.old, "Specs"))
        self.older(**self.BUILT)
        self.assertIn("Specs is a link", " ".join(self.intake().wrong))

    def test_a_test_of_one_name_in_another_class_that_was_not_run(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        self.older(**self.BUILT)
        takein.take(config, self.old)
        for at, want in ((None, "not proven"), ("t.py::TestTwo::test_it", "proven")):
            run = lambda c, name, s: {"commit": "a", "exit": 0, "said": "", "ended": True, "tests": {          # noqa: E731
                "t.py::TestOne::test_it[1]": dict({"tags": ["clock-store-r1", "clock-t2-r1"], "how": "passed"}, **{"at": at} if at else {})}}
            with mock.patch.object(takein, "_tags", return_value={"clock-store-r1": ["t.py::TestOne::test_it", "t.py::TestTwo::test_it"]}):
                self.ran(config, run=run)
            self.assertEqual(takein.read(config.vault_dir)["requirements"]["clock-store-r1"]["state"], want)

    def test_a_change_in_prose_after_a_block_of_code(self):
        for head in "##", "#":
            with self.subTest(head=head):
                self.setUp()
                put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built", "state:: pending").replace("The store commits once.", "The store commits once.\n\n"
                    "> [!pending] [[clock-t9]]\n> Changed, clock-store-r3, to read:\n> - The store shall tell.\n\n```sh\n%s Build it\n```\n\n> [!pending] change order x\n> Prose, to read:\n> Twice." % head))
                self.older(**self.BUILT)
                got = self.intake()
                self.assertEqual([got.requirements["clock-store-r%d" % n]["state"] for n in (1, 2, 3)], ["not proven"] * 3)

    def test_a_page_that_is_a_link(self):
        put(self.old, "Real/Bell.md", SPEC.replace("clock-", "bell-"))
        os.symlink("../Real/Bell.md", os.path.join(self.old, "Specs/Bell.md"))
        self.older(**self.BUILT)
        os.symlink("../Real", os.path.join(self.old, "Specs/Area 8.5"))
        self.commit()
        for name in "Bell.md", "Area 8.5":
            self.assertIn("Specs/%s is a link" % name, " ".join(self.intake().wrong))

    def test_an_older_requirement_with_the_name_of_one_of_the_spec_s(self):
        self.page("Second", "clock-t2")
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("Old.", [])]), task("clock-t5", "clock-g1", reqs=[("It.", ["clock-t2-r1"])])], more=[
            ("Conformance/%s.md" % t, conformance(t, [(t + "-r1", "t.py::x", "failing", "")])) for t in ("clock-t2", "clock-t5")])
        takein.take(config, self.old)
        keys = lambda: [(p["kind"], p["id"]) for p in takein.read(config.vault_dir)["pile"] if p["id"] == "clock-t2-r1"]          # noqa: E731
        self.assertEqual(sorted(keys()), [("older requirement", "clock-t2-r1"), ("requirement", "clock-t2-r1")])
        self.ran(config, run=self.passing("clock-t5-r1"))
        self.assertIn(("older requirement", "clock-t2-r1"), keys())

    def test_what_a_built_change_took_out_is_proven_by_no_test_here(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Removed: clock-store-r2"))
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1")], more=self.BUILT["more"])
        takein.take(config, self.old)
        for _ in 1, 2:
            takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 0, "said": "", "ended": True, "tests": {"t": {"tags": ["clock-t2-r1"], "how": "passed"}}})
            done = takein.read(config.vault_dir)
            self.assertEqual([done["requirements"]["clock-store-r%d" % n]["state"] for n in (1, 2)], ["proven", "not proven"])
            self.assertEqual([(p["id"], p["why"]) for p in done["pile"] if p["kind"] == "requirement"], [("clock-store-r2", "a change that is built took it out, and its tests are still here: store: t")])
        self.ran(config, run=self.passing(left=["clock-t2-r1"]))
        self.assertIn(("clock-store-r2", "a change that is built took it out, and a test of it is still here, and was not run: store"), [(p["id"], p["why"]) for p in takein.read(config.vault_dir)["pile"]])

    def test_an_older_proof_of_a_requirement_a_finished_task_replaced(self):
        for third, want in ((None, ("not proven", ["clock-store-r1"])), ("passing", ("proven", []))):
            with self.subTest(third=third):
                self.setUp()
                one = task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"])])
                self.older(tasks=[one, task("clock-t3", "clock-g1", reqs=[("Two.", ["clock-store-r1"])], replaces=["clock-t2-r1"])], orders=[worked("clock-t2", 1, 2), worked("clock-t3", 3, 4)], more=[
                    ("Conformance/%s.md" % t, conformance(t, [(t + "-r1", "t.py::x", r, "abc1234")])) for t, r in (("clock-t2", "passing"), ("clock-t3", third)) if r])
                got = self.intake()
                self.assertEqual((got.requirements["clock-store-r1"]["state"], [p["id"] for p in got.pile]), want)
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
                takein.take(config, self.old)
                self.ran(config, run=self.passing("clock-t2-r1"))
                self.assertEqual(takein.read(config.vault_dir)["requirements"]["clock-store-r1"]["state"], "not proven", "the replaced test alone")
                self.ran(config, run=self.passing("clock-t2-r1", "clock-t3-r1"))
                self.assertEqual(takein.read(config.vault_dir)["requirements"]["clock-store-r1"]["state"], "proven")

    def ran(self, config, run):
        """The suites, as if for the first time."""
        done = takein.read(config.vault_dir)
        done.pop("suites", None)
        put(config.vault_dir, takein.BEFORE, done)
        git(config.vault_dir, "commit", "-q", "--allow-empty", "-am", "x")
        takein.suites(config, run=run)

    def passing(self, *tags, left=(), how="passed"):
        return lambda c, name, s: {"commit": "a", "exit": 0, "said": "", "ended": True, "left": {"u.py::" + t: [t] for t in left}, "tests": dict(
            {"t.py::other": {"tags": [], "how": "passed"}}, **{"t.py::" + t: {"tags": [t], "how": how} for t in tags})}

    def test_a_built_change_is_proven_here_by_a_test_of_its_new_words_alone(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n> - The store shall make two commits."))
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("Two.", ["clock-store-r1"])])], orders=[worked("clock-t2", 1, 2), worked("clock-t3", 3, 4)],
                   more=self.BUILT["more"] + [("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::two", "passing", "abc1234")]))])
        takein.take(config, self.old)
        for tags, how, want in ((("clock-t2-r1",), "passed", ("not proven", 1)), (("clock-t2-r1", "clock-t3-r1"), "passed", ("proven", 0)), (("clock-t2-r1",), "failed", ("not proven", 1))):
            with self.subTest(tags=tags, how=how):
                self.ran(config, run=self.passing(*tags, how=how))
                done = takein.read(config.vault_dir)
                self.assertEqual((done["requirements"]["clock-store-r1"]["state"], sum("clock-store-r1" in p["requirements"] for p in done["pile"])), want)

    def test_an_older_task_about_a_section_a_hand_took_to_another_page(self):
        for how in ("renamed", "split"):
            with self.subTest(how=how):
                self.setUp()
                self.older(tasks=self.BUILT["tasks"] + [task("clock-t5", "clock-g1", "planned")], more=self.BUILT["more"])
                os.unlink(os.path.join(self.old, "Specs/The Clock.md"))
                text = SPEC.replace("# The Clock", "# The Store")
                put(self.old, "Specs/The Store.md", text if how == "renamed" else "---\ntype: spec\ntags: [spec]\n---\n\n# The Store\n\n## The store\nstate:: built · tasks:: [[clock-t2]] ^clock-store\n\n"
                    "- When a tick has observations, the store shall make one commit. ^clock-store-r1\n  example:: when a tick has three, then one commit holds them\n")
                self.commit()
                got = self.intake()
                self.assertEqual(got.wrong, [])
                self.assertEqual(got.requirements["clock-store-r1"]["why"], "clock-t5 says otherwise")

    def test_a_change_in_prose_waits_until_its_own_tasks_built_it(self):
        """Whatever its state line says."""
        prose, mine = "> [!pending] change order x\n> Prose, to read:\n> The store posts a checkpoint too.", "> [!pending] [[clock-t3]]\n> Changed, clock-store-r3, to read:\n> - The store shall say so."
        theirs = "> [!pending] change order y\n> Changed, clock-store-r3, to read:\n> - The store shall say so."
        page = lambda state, *callouts: SPEC.replace("state:: built", "state:: " + state).replace("The store commits once.", "\n\n".join(("The store commits once.",) + callouts))          # noqa: E731
        both, one = {"clock-store-r1": "not proven", "clock-store-r2": "not proven"}, {"clock-store-r1": "proven", "clock-store-r2": "proven"}
        for name, committed, want in (("one of two", page("pending", prose, mine), both), ("a built state line", page("built", prose), both),
                                      ("built, beside one that is not", page("pending", prose.replace("change order x", "[[clock-t3]]"), theirs), one)):
            with self.subTest(name):
                self.setUp()
                put(self.old, "Specs/The Clock.md", committed)
                self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("So.", ["clock-store-r3"])])], more=self.BUILT["more"] + [
                    ("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::x", "passing", "abc1234")]))])
                got = self.intake()
                self.assertEqual(got.wrong, [])
                self.assertEqual({i: got.requirements[i]["state"] for i in want}, want)
                self.assertEqual({i for p in got.pile for i in p["requirements"]} & set(want), set(want) if want is both else set())

    def test_an_older_test_settles_no_later_failure_of_another_task_here(self):
        for how in ("owner run", "failing"):
            with self.subTest(how=how):
                self.setUp()
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
                self.older(tasks=self.BUILT["tasks"] + [task("clock-t4", "clock-g1", reqs=[("On the machine.", ["clock-store-r1"])])], more=self.BUILT["more"] + [
                    ("Conformance/clock-t4.md", conformance("clock-t4", [("clock-t4-r1", "", how, "")]))])
                takein.take(config, self.old)
                for tags, want in ((("clock-t2-r1",), ("not proven", 1)), (("clock-t2-r1", "clock-t4-r1"), ("proven", 0))):
                    self.ran(config, run=self.passing(*tags))
                    done = takein.read(config.vault_dir)
                    self.assertEqual((done["requirements"]["clock-store-r1"]["state"], sum("clock-store-r1" in p["requirements"] for p in done["pile"])), want)

    def test_an_older_tag_that_is_another_requirement_s_name_now_proves_nothing(self):
        for n, how in ((1, "passing"), (2, "passing"), (1, "replaced by clock-t9-r1"), (3, "passing")):          # the last one's line is off the board
            with self.subTest(n=n, how=how):
                self.setUp()
                put(self.old, "Specs/The Clock.md", SPEC + "\n## The second clock\nstate:: built · tasks:: [[clock-t2]] ^clock-t2\n\n- The clock shall tick. ^clock-t2-r%d\n" % n)
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
                self.older(tasks=self.BUILT["tasks"] if n < 3 else [], more=[("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r%d" % n, "t.py::x", how, "")]))])
                takein.take(config, self.old)
                self.ran(config, run=self.passing("clock-t2-r%d" % n))
                self.assertEqual(takein.read(config.vault_dir)["requirements"]["clock-t2-r%d" % n]["state"], "not proven")

    def test_an_unfinished_task_s_failure_is_its_own_and_goes_with_it(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t4", "clock-g1", "working", reqs=[("Too.", ["clock-store-r1"])])], more=self.BUILT["more"] + [
            ("Conformance/clock-t4.md", conformance("clock-t4", [("clock-t4-r1", "t.py::x", "failing", "")]))])
        takein.take(config, self.old)
        self.ran(config, run=self.passing("clock-t2-r1"))
        r = takein.read(config.vault_dir)["requirements"]["clock-store-r1"]
        self.assertEqual((r["state"], r["free"]["state"]), ("not proven", "proven"))
        self.ran(config, run=self.passing())
        r = takein.read(config.vault_dir)["requirements"]["clock-store-r1"]
        self.assertEqual((r["free"]["state"], r["free"]["item"]), ("not proven", "no test that ran here carries its tag"))

    def test_two_committed_pages_with_one_section_s_name(self):
        for page, line in ("A", "state:: pending"), ("B", "state:: built"):
            put(self.old, "Specs/%s.md" % page, "---\ntype: spec\ntags: [spec]\n---\n\n# %s\n\n## What it is\n%s ^overview\n\nWords.\n%s" % (
                page, line, "\n> [!pending] change order x\n> Prose, to read:\n> More words.\n" if page == "A" else ""))
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t8", "ledger-g1", "planned", builds=["[[B#^overview]]"])], more=self.BUILT["more"])
        for typo in False, True:
            if typo:
                with open(os.path.join(self.old, "Specs/A.md"), "a") as h:
                    h.write("\nMore.\n")
            self.assertEqual({(p["id"], p["title"]) for p in self.intake().pile if p["kind"] == "change"}, {("overview", "A change of A")})

    def test_a_change_waiting_in_each_of_two_sections_of_one_name(self):
        for page, says in ("A", "Changed, overview-r1, to read:\n> - The clock shall tock."), ("B", "Prose, to read:\n> More words."):
            put(self.old, "Specs/%s.md" % page, "---\ntype: spec\ntags: [spec]\n---\n\n# %s\n\n## What it is\nstate:: pending ^overview\n\nWords.\n%s\n> [!pending] change order x\n> %s\n" % (
                page, "\n- The clock shall tick. ^overview-r1\n" if page == "A" else "", says))
        self.older(**self.BUILT)
        self.assertEqual([(p["title"], p["requirements"]) for p in self.intake().pile if p["kind"] == "change"], [("A change of A, B", ["overview-r1"])])

    def test_the_words_of_a_built_change_whose_older_test_was_replaced(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n> - The store shall make two commits."))
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("Two.", ["clock-store-r1"])])], more=[
            ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "", "replaced by clock-t3-r1", "")])),
            ("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::two", "passing", "abc1234")]))])
        config = self.config()
        takein.take(config, self.old)
        spec = specreqs.read(config.vault_dir)
        self.assertEqual(spec.before("clock-store-r1"), specreqs.digest(spec["clock-store-r1"]))

    def test_the_older_words_of_a_built_change_once_the_vault_folds_it_in(self):
        said = specreqs.digest(specreqs.of_page(SPEC, "The Clock")["clock-store-r1"])
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n> - The store shall make two commits."))
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("Two.", ["clock-store-r1"])])], orders=[worked("clock-t2", 1, 2), worked("clock-t3", 3, 4)],
                   more=self.BUILT["more"] + [("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::two", "passing", "abc1234")]))])
        config = self.config()
        takein.take(config, self.old)
        self.assertEqual(specreqs.read(config.vault_dir).before("clock-store-r1"), said)

    def test_the_words_of_an_added_requirement_whose_first_test_was_replaced(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Added, as clock-store-r4:\n> - The store shall close."))
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("It closes.", ["clock-store-r4"])]), task("clock-t5", "clock-g1", reqs=[("It closes.", ["clock-store-r4"])], replaces=["clock-t3-r1"])],
                   orders=[worked("clock-t3", 1, 2), worked("clock-t5", 3, 4)], more=self.BUILT["more"] + [
                       ("Conformance/%s.md" % t, conformance(t, [(t + "-r1", "t.py::x", "passing", "abc1234")])) for t in ("clock-t3", "clock-t5")])
        config = self.config()
        takein.take(config, self.old)
        spec = specreqs.read(config.vault_dir)
        self.assertEqual(spec.before("clock-store-r4"), specreqs.digest(spec["clock-store-r4"]))

    def test_a_change_in_prose_and_of_one_requirement_together(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built", "state:: pending").replace("The store commits once.", "The store commits once.\n\n> [!pending] change order x\n"
            "> Prose, to read:\n> The store posts a checkpoint too.\n> Changed, clock-store-r1, to read:\n> - The store shall make two commits."))
        self.older(**self.BUILT)
        got = self.intake()
        self.assertEqual([got.requirements["clock-store-r%d" % n]["state"] for n in (1, 2)], ["not proven"] * 2)
        self.assertEqual([set(p["requirements"]) for p in got.pile], [{"clock-store-r1", "clock-store-r2", "clock-store-r3"}])

    def test_a_page_reworded_by_hand(self):
        self.older(**self.BUILT)
        put(self.old, "Specs/The Clock.md", SPEC.replace("make one commit", "make two commits"))
        config = self.config()
        takein.take(config, self.old)
        spec = specreqs.read(config.vault_dir)
        self.assertNotEqual(spec.before("clock-store-r1"), specreqs.digest(spec["clock-store-r1"]), "its test proved the older words")
        self.assertEqual(spec.before("clock-store-r2"), specreqs.digest(spec["clock-store-r2"]))
        got = self.intake()
        self.assertEqual((got.requirements["clock-store-r1"]["state"], got.requirements["clock-store-r2"]["state"]), ("not proven", "proven"))
        self.assertIn("changed by hand", got.pile[0]["why"])

    def test_a_vault_of_this_release(self):
        self.older(tasks=[dict(task("clock-t2", "clock-g1"), body=[{"requirements": [{"id": "clock-store-r1", "spec": True, "lines": []}]}])])
        with self.assertRaisesRegex(takein.Wrong, "v19.1 to v21"):
            takein.Older(self.old)

    def test_a_vault_that_is_not_all_there(self):
        self.older(**self.BUILT)
        shallow = os.path.join(self.tmp, "shallow")
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + self.old, shallow], check=True, capture_output=True)
        with self.assertRaisesRegex(takein.Wrong, "part of its history"):
            takein.Older(shallow)
        shutil.rmtree(os.path.join(self.old, "Conformance"))
        self.assertIn("Conformance is not there", " ".join(self.intake().wrong))

    def test_a_board_that_has_begun(self):
        self.older()
        config = self.config()
        board.run(["add", "phase", "1"], config, "owner", 1000.0, out=lambda line: None)
        takein.take(config, self.old)
        self.assertEqual(board.load(config.vault_dir).phases["p1"]["closed"], "2026-02-03")
        shutil.rmtree(self.root)
        config = self.config()
        rel, item = "Board/record/phases/p7.json", {"id": "p7", "number": "7", "opened": "2026-01-01", "closed": None}
        put(config.vault_dir, rel, item)
        with self.assertRaisesRegex(takein.Wrong, "signed already"):
            takein.take(config, self.old)

    def test_a_goal_renamed_after(self):
        self.older(goals=[goal("clock-g1", "1", reqs=["The system runs off one clock."], accomplished="2026-02-01"), goal("ledger-g1", "2", "working", reqs=["It adds up."])],
                   more=[("Conformance/ledger-g1.md", conformance("ledger-g1", [("ledger-g1-r1", "t.py::adds", "passing", "abc1234")]))])
        config = self.config()
        takein.take(config, self.old)
        board.run(["rename", "p2-ledger", "p2-books"], config, "vault", 2000.0, out=lambda line: None)
        known = specreqs.known(board.load(config.vault_dir), specreqs.read(config.vault_dir))
        self.assertEqual(specreqs.old_tags(config.vault_dir, known), {"ledger-g1-r1": {"p2-books-r1"}})
        got = takein.read(config.vault_dir)
        self.assertEqual((got["names"]["ledger-g1"], got["requirements"]["p2-books-r1"]["state"]), ("p2-books", "proven"))
        self.assertEqual(git(config.vault_dir, "status", "--porcelain"), "")

    def test_a_page_of_the_new_vault_s_own_is_not_written_over(self):
        self.older()
        config = self.config()
        put(config.vault_dir, "Glossary.md", "# Glossary\n\n| Term | Means |\n| --- | --- |\n| bell | rings |\n")
        with self.assertRaisesRegex(takein.Wrong, "Glossary.md is in the new vault already"):
            takein.take(config, self.old)
        self.assertEqual(board.load(config.vault_dir).goals, {})


class TheNames(Base):
    def test_phases_between_two(self):
        wrong = []
        self.assertEqual(takein.phase_names(["0.5", "8", "8.5", "9", "10", "0", "8.2"], wrong),
                         {"0": "0", "0.5": "0b", "8": "8", "8.2": "8b", "8.5": "8c", "9": "9", "10": "10"})
        self.assertEqual(wrong, [])

    def test_goals_that_would_begin_alike(self):
        names = takein.goal_names({"clock-g1": "3", "clock-g2": "3", "clock-g10": "3", "clock-store-g1": "3", "clock-g4": "4", "t2-g1": "4", "g7": "4"}, [])
        self.assertEqual(len(set(names.values())), 7)
        self.assertEqual((names["clock-g4"], names["t2-g1"], names["g7"]), ("p4-clock", "p4-t-2", "p4-goal"))
        for a in names.values():
            self.assertTrue(takein.naming.GOAL_RE.fullmatch(a), a)
            for b in names.values():
                self.assertFalse(a != b and (b + "-").startswith(a + "-"), (a, b))

    def test_on_the_board(self):
        self.older(phases=(("0.5", "2026-01-01", "2026-01-09"), ("8", None, None), ("8.5", None, None)),
                   goals=[goal("clock-g1", "0.5"), goal("bell-g1", "8.5", "planned", after=["[[clock-g1]]"]), goal("ledger-g1", None, "planned")])
        self.assertIn("ledger-g1 says no phase", " ".join(self.intake().wrong))
        config = self.config()
        with self.assertRaisesRegex(takein.Wrong, "says no phase"):
            takein.take(config, self.old)
        takein.take(config, self.old, {"ledger-g1": "8"})
        rec = board.load(config.vault_dir)
        self.assertEqual(sorted(rec.goals), ["p0b-clock", "p8-ledger", "p8b-bell"])
        self.assertEqual(rec.goals["p8b-bell"]["front"]["after"], ["[[p0b-clock]]"])


class WhatIsSorted(Base):
    def pile(self, **kw):
        self.older(**kw)
        got = self.intake()
        self.assertEqual(got.wrong, [])
        return got, {p["id"]: p for p in got.pile}

    def test_which_go_to_the_planner(self):
        plan = ["[[The Clock#^clock-ledger]]"]
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [
            task("ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], plan),
            task("ledger-t2", "ledger-g1", "planned", [("It mends.", ["clock-store-r1"])]),
            task("ledger-t3", "ledger-g1", "open", [("Tidy.", [])], (), kind="chore"),
            task("ledger-t4", "ledger-g1", "claimed", [("It posts.", ["clock-ledger-r1"])], plan),
            task("ledger-t5", "ledger-g1", "planned", [("Otherwise.", [])], plan, replaces=["clock-t2-r1"]),
            task("ledger-t6", "ledger-g1", "planned", [("Lost.", [])], ["[[No Page#^nowhere]]"])],
            orders=[{"id": ORDER, "task": "ledger-t4", "status": "open", "picked_at": 1}, {"id": ORDER[:-1] + "1", "task": "ledger-t1", "status": "new"}], more=self.BUILT["more"])
        self.assertEqual(sorted(pile), ["ledger-t2", "ledger-t3", "ledger-t4", "ledger-t5", "ledger-t6"])
        self.assertIn("already built", pile["ledger-t2"]["why"])
        self.assertIn("had begun", pile["ledger-t4"]["why"])
        self.assertEqual(pile["ledger-t5"]["requirements"], ["clock-store-r1", "clock-store-r2"])
        self.assertEqual(got.fate["tasks", "ledger-t1"], "stays")
        for rid in ("clock-store-r1", "clock-store-r2"):
            self.assertEqual(got.requirements[rid]["state"], "not proven", "whatever the old record says")
        self.assertEqual(got.requirements["clock-store-r1"]["open"], ["ledger-t2", "ledger-t5"])
        self.assertEqual(got.counts["tasks"], {"there": 7, "stays": 2, "to the planner": 5})

    def test_a_plan_whose_words_name_what_is_built(self):
        plan, own = ["[[The Clock#^clock-ledger]]"], [("It posts.", ["clock-ledger-r1"])]
        for n, (named, more) in enumerate((
                (["clock-store-r1"], {"more": ["[[The Clock#^clock-store-r1]] drops a tick when the disk is slow: mend that on the way."]}),
                (["clock-store-r1"], {"log": ["it seems that clock-store-r1 fails"]}),
                (["clock-store-r1"], {"reqs": own + [("It changes ^clock-store-r1 too.", ["clock-ledger-r1"])]}),
                (["clock-store-r1", "clock-store-r2"], {"more": ["What clock-t2-r1 does is slow."]}),
                (["clock-store-r1", "clock-store-r2", "clock-store-r3"], {"more": ["Mend [[The Clock#^clock-store]] on the way."]}),
                (["clock-store-r1", "clock-store-r2", "clock-store-r3"], {"more": ["Mend what [[clock-t2]] left: it loses a tick."]}),
                (["clock-store-r1"], {"more": ["For [[The Clock#^clock-store-r1]]."]}),
                (["clock-store-r1"], {"more": ["_clock-store-r1_ is slow."]}),
                (["p1-clock-r1"], {"more": ["clock-g1-r1 drops a tick when the disk is slow."]}),
                ([], {"more": ["clock-t3-r1 is slow."]}),
                (["clock-store-r1", "clock-store-r2", "clock-store-r3"], {"more": ["clock-t4 loses a tick."]}),
                (["clock-store-r1", "clock-store-r2", "clock-store-r3"], {"more": ["^clock-store drops a tick."]}),
                (["clock-store-r1", "clock-store-r2", "clock-store-r3"], {"replaces": ["clock-t4-r1"]}),
                (["clock-store-r1", "clock-store-r2", "clock-store-r3", "p1-clock-r1"], {"more": ["Mend what [[clock-g1]] left."]}),
                (None, {"more": ["After [[clock-t2]] and clock-t3.", "- depends on:: [[clock-t2]]", "Once [[clock-t2]] is done."]}),
                (None, {"more": ["It needs [[The Clock#^clock-ledger-r1]] alone."]}))):
            with self.subTest(n=n):
                got, pile = self.pile(goals=[goal("clock-g1", "1", reqs=["One clock."], started="2026-01-02", accomplished="2026-02-01"), goal("ledger-g1", "2", "working")], tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", "done", [("Tidy.", [])], ()), task("clock-t4", "clock-g1", "done", [("Quick.", [])]), task("ledger-t1", "ledger-g1", "planned", more.pop("reqs", own), plan, **more)], more=self.BUILT["more"])
                self.assertEqual(sorted(pile), [] if named is None else ["ledger-t1"])
                if named is not None:
                    self.assertEqual(sorted(pile["ledger-t1"]["requirements"]), ["clock-ledger-r1"] + named)
                    for rid in named:
                        self.assertEqual(got.requirements[rid]["open"], ["ledger-t1"])

    def test_a_plan_that_speaks_of_what_was_carried_or_merged_or_in_an_order_or_a_table(self):
        led, all_of = ["[[The Clock#^clock-ledger]]"], ["clock-store-r1", "clock-store-r2", "clock-store-r3"]
        goals = [goal("clock-g1", "1", started="2026-01-02", accomplished="2026-02-01"), goal("ledger-g1", "2", "working"),
                 goal("tail-g1", "2", "working", more=["- carried forward:: [[clock-t6]]"])]
        done = [task("clock-t2", "clock-g1", "done", [("It commits.", ["clock-store-r1"])]), task("clock-t6", "clock-g1", "done", [("It says.", ["clock-store-r3"])]),
                task("clock-t5", "clock-g1", "planned", [("It keeps.", ["clock-store-r2"])], log=["02-05 merged into [[clock-t2]]"])]
        done += [task("clock-t9", "clock-g1", "done", [("It rings.", [])], ["[[The Clock#^clock-bell]]"]), task("clock-t7", "clock-g1", "done", [("Codes.", [])], (), tables=["[[The Clock#^clock-codes]]"]),
                 task("clock-t8", "clock-g1", "done", [("It commits.", ["clock-store-r1"])], ["[[The Clock#^clock-store]]", "[[The Clock#^clock-strike]]"])]
        at_work = worked("clock-t6", 5, 6)
        asked = ("Board/record/gaps/gap-3.json", {"id": "gap-3", "text": "How?", "closed": 1, "holds": ["tail-g1"]}), ("Board/record/questions/q-0002.json", {"id": "q-0002", "asked": "Full?", "orders": [at_work["id"]]}), ("Board/record/questions/q-0001.json", {"id": "q-0001", "asked": "Is clock-store-r2 wrong?", "orders": []})
        table = SPEC.replace("## The ledger", "## It strikes\nstate:: built · tasks:: [[clock-t8]] ^clock-strike\n\n- The bell shall strike. ^clock-strike-r1\n\n## It rings\nstate:: built · tasks:: [[clock-t9]] ^clock-bell\n\ngenerates:: bells.json ^bell-codes\n\n## The ledger").replace("The store commits once.", "| a | b |\n| - | - |\n| 1 | 2 |\n\ngenerates:: codes.json ^clock-codes")
        for words, orders, front, named in (
                (["Mend what tail-g1 left."], (), {}, all_of[2:]),
                (["clock-t2 loses a tick."], (), {}, all_of[:2]), (["Mend what clock-t5 left."], (), {}, all_of[:2]),
                (["Mend [[The Clock#^clock-bell]]: it rings twice."], (), {}, []), ((), (), {"tables": ["[[The Clock#^bell-codes]]"]}, []),
                (["Mend what %s left." % at_work["id"].upper()], [at_work], {}, all_of[2:]), (["Clock-t6 is slow, and Clock-Store-R1."], (), {}, all_of[::2]),
                (["clock-t6--the page--is slow."], (), {}, all_of[2:]), (["-the clock-t6-era loss, and -clock-store-r1- too"], (), {}, all_of[::2]),
                (["Mend what gap-3 says."], (), {}, all_of[2:]),
                (["clock-t7 left a code out."], (), {}, all_of), (["Mend what clock-t8 left."], (), {}, all_of[:1] + ["clock-strike-r1"]),
                (["Mend what %s left." % at_work["id"]], [at_work], {}, all_of[2:]), (["After %s." % at_work["id"], "What q-0002 says."], [at_work], {}, all_of[2:]),
                ((), [{"id": ORDER, "task": "ledger-t1", "status": "new", "text": "Mend clock-store-r1 too."}], {}, all_of[:1]),
                ((), [{"id": ORDER, "task": "ledger-t1", "status": "new", "stuck": {"why": "clock-store-r1 makes two commits"}}], {}, all_of[:1]),
                ((), [{"id": ORDER, "task": "ledger-t1", "status": "new", "links": [{"kind": "question", "id": "q-0001"}]}], {}, all_of[1:2]),
                ((), (), {"tables": ["[[The Clock#^clock-codes]]"]}, all_of),
                ((), [dict(task="ledger-t1", id=ORDER, status="withdrawn", picked_at=1, notes=["clock-store-r1 makes two"], links=[{"kind": "question", "id": "q-0001"}])], {}, all_of[:2])):
            with self.subTest(words=words, front=front):
                got, pile = self.pile(goals=goals, tasks=done + [task("ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], led, more=words, **front)],
                                      orders=orders, more=[("Specs/The Clock.md", table), *asked])
                self.assertEqual(sorted(pile["ledger-t1"]["requirements"]), ["clock-ledger-r1"] + named)

    def test_an_open_gap_or_question_and_a_provisional_decision_about_what_is_built(self):
        decided = "---\ntype: decision\nby: vault\nby_default: true\nprovisional: %s\nconfirm_by: design\nmade: 2026-01-02T10:00\ntags: [decision]\n---\n\n# %s\n"
        asked = "---\ntype: question\nkind: design\ntags: [question]\n---\n\n# %s\n\ndefault:: one\nundo:: nothing\nsettled:: [[%s]]\nparked:: [[clock-t2]]\n"
        gaps = [("Board/record/gaps/%s.json" % i, dict(y, id=i)) for i, y in (("gap-1", {"text": "It loses a tick.", "holds": ["clock-t2"]}),
                ("gap-2", {"text": "clock-store-r1 is slow.", "holds": [], "closed": 5}), ("gap-4", {"text": "No table.", "holds": ["ledger-t1"]}))]
        got, pile = self.pile(tasks=[task("clock-t2", "clock-g1", "done", [("It commits.", ["clock-store-r1"])]), task(
            "ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])], more=gaps + [
            ("Board/record/questions/q-1.json", {"id": "q-1", "asked": "Is clock-store-r2 right?", "answer": None, "orders": []}),
            ("Decisions/D-0003 Bells, Two.md", decided % ("true", "D-0003 Bells, Two")), ("Questions/Later/How.md", asked % ("How", "D-0003 Bells, Two")),
            ("Decisions/clock-g1/D-0005 Full.md", decided % ("true", "D-0005 Full")), ("Questions/Later/Full.md", (asked % ("Full", "D-0005 Full")).replace("parked:: [[clock-t2]]\n", "")),
            ("Decisions/D-0006 Gone.md", decided % ("overturned", "D-0006 Gone")), ("Questions/Later/Gone.md", asked % ("Gone", "D-0006 Gone")),
            ("Decisions/D-0004 Sure.md", decided % ("confirmed", "D-0004 Sure")), ("Questions/Later/Why.md", asked % ("Why", "D-0004 Sure"))])
        self.assertEqual({(x["kind"], i): x["requirements"] for i, x in pile.items() if x["kind"] != "requirement"}, {("gap", "gap-1"): ["clock-store-r1"], ("question", "q-1"): ["clock-store-r2"],
                                                                                       ("decision", "D-0003 Bells Two"): ["clock-store-r1"], ("decision", "D-0005 Full"): ["clock-store-r1", "p1-clock-r1"], ("decision", "D-0006 Gone"): ["clock-store-r1"]})
        self.assertEqual([(x["id"], x["why"].split(",")[0]) for x in got.pile if x.get("overturned")], [("D-0006 Gone", "it was overturned")])
        self.assertEqual(got.requirements["clock-store-r1"]["open"], ["gap-1", "D-0003 Bells Two", "D-0005 Full", "D-0006 Gone"])
        self.assertEqual([got.fate["gaps", "gap-%d" % n] for n in (1, 2, 4)], ["to the planner", "stays", "stays"])
        done = got.told()
        takein.set_aside(done, {"gap gap-1", "decision D-0003 Bells Two", "decision D-0005 Full", "decision D-0006 Gone"})
        self.assertNotIn("otherwise", done["requirements"]["clock-store-r1"]["why"] or "")

    def test_one_opened_again_after_its_orders_ended_is_not_done(self):
        for state, log, done in (("open", ["- 07-01 open: reopened"], False), ("open", ["- 06-01 open", "- 06-02 claimed", "- 07-01 open"], False), ("open", ["- 07-01 done not accepted: [[x]]"], False),
                                 ("open", ["- 06-01 open"], True), ("claimed", ["- 06-01 open", "- 06-02 claimed"], True),
                                 ("claimed", ["- 07-01 open: reopened", "- 07-02 claimed; handed to the orchestrator"], False), ("held", ["- 07-01 open: reopened", "- 07-02 claimed", "- 07-03 held on q-1"], False),
                                 ("claimed", ["- 06-01 open", "- 06-09 done", "- 07-02 claimed"], False), ("open", ["- 06-01 open", "- 06-02 claimed", "- 06-09 done (x)"], False),
                                 ("proposed done", ["- 06-02 claimed", "- 07-01 open: overturned", "- 07-02 claimed", "- 07-03 proposed done: x"], False), ("proposed done", ["- 06-01 open", "- 06-02 claimed", "- 06-03 proposed done"], True), ("done", ["- 07-01 open: reopened"], True)):
            with self.subTest(state=state, log=log):
                got, pile = self.pile(tasks=[dict(task("clock-t2", "clock-g1", state, [("It commits.", ["clock-store-r1"])]), log=log)], more=self.BUILT["more"], orders=[worked("clock-t2", 1, 2)])
                self.assertEqual("clock-t2" not in pile, done)
                self.assertEqual(got.requirements["clock-store-r1"].get("open") or [], [] if done else ["clock-t2"])

    def test_the_goal_that_took_a_carried_task_stands_for_it_too(self):
        for line, after in ((" · to [[ledger-g1]]", None), ("", ["[[clock-g1]]"])):
            giver = goal("clock-g1", "1", started="2026-01-02", accomplished="2026-02-01", more=["- carried forward:: [[clock-t2]] - `r1` late" + line])
            taker = goal("ledger-g1", "2", started="2026-02-02", accomplished="2026-03-01")
            taker["front"].update({"after": after} if after else {})
            with self.subTest(line=line):
                got, pile = self.pile(goals=[giver, taker, goal("bell-g1", "3", "working")], tasks=self.BUILT["tasks"] + [task("bell-t1", "bell-g1", "planned", [("Mend what ledger-g1 has.", [])], ())], more=self.BUILT["more"])
                self.assertIn("clock-store-r1", pile["bell-t1"]["requirements"])
                self.assertEqual(got.requirements["clock-store-r1"]["state"], "not proven")

    def test_a_gap_that_holds_what_is_built_by_its_id(self):
        tasks = [task("clock-t2", "clock-g1", "done", [("It commits.", ["clock-store-r1"])]), task("ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])]
        for held, also in (("clock-store-r1", []), ("clock-t2-r1", []), ("clock-store", []), ("clock-store-r1", ["ledger-t1"])):
            with self.subTest(held=held, also=also):
                got, pile = self.pile(tasks=tasks, more=[("Board/record/gaps/gap-1.json", {"id": "gap-1", "missing": "the day ends early", "holds": [held] + also})])
                self.assertIn("clock-store-r1", pile["gap-1"]["requirements"])
                self.assertEqual(got.requirements["clock-store-r1"]["state"], "not proven")
                self.assertEqual("ledger-t1" in pile, bool(also))

    def test_a_failure_and_a_change_that_something_open_only_speaks_of_stay_on_the_list(self):
        page = SPEC.replace("state:: built", "state:: pending", 1).replace("- The store shall keep", "> [!pending] change order x\n> Changed, clock-store-r1, to read:\n> - The store shall make two commits.\n\n- The store shall keep")
        board_of = dict(tasks=[task("clock-t2", "clock-g1", "done", [("It commits.", ["clock-store-r1"]), ("It keeps.", ["clock-store-r2"])]), task(
            "ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])],
            more=[("Specs/The Clock.md", page), ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "a", "passing", "abc"), ("clock-t2-r2", "b", "failing", "abc")]))])
        _, before = self.pile(**board_of)
        self.assertEqual(sorted(x["kind"] for x in before.values()), ["change", "requirement"])
        board_of["more"].append(("Board/record/questions/q-1.json", {"id": "q-1", "asked": "Is ^clock-store too slow?", "answer": None, "orders": []}))
        got, after = self.pile(**board_of)
        self.assertEqual({i: x for i, x in after.items() if i != "q-1"}, before)
        self.assertEqual(got.requirements["clock-store-r1"]["open"], ["q-1"])

    def test_a_failure_is_on_the_list_once_no_task_is_for_it_though_a_question_speaks_of_it(self):
        got, pile = self.pile(tasks=[task("clock-t2", "clock-g1", "done", [("It commits.", ["clock-store-r1"])]), task(
            "ledger-t2", "ledger-g1", "planned", [("It mends.", ["clock-store-r1"])])], more=[
            ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "a", "failing", "abc")])),
            ("Board/record/questions/q-1.json", {"id": "q-1", "asked": "Is clock-store-r1 slow?", "answer": None, "orders": []})])
        self.assertEqual(sorted(pile), ["ledger-t2", "q-1"])
        done = json.loads(json.dumps(got.told()))
        was = json.dumps(done, sort_keys=True)
        r, on = done["requirements"]["clock-store-r1"], lambda: [x["id"] for x in done["pile"] if x["kind"] == "requirement"]
        for closed, state, there in (({"question q-1"}, "ledger-t2, q-1 says otherwise", []), ({"task ledger-t2"}, "ledger-t2, q-1 says otherwise", ["clock-store-r1"]),
                                     ({"task ledger-t2", "question q-1"}, "clock-t2-r1 was failing", ["clock-store-r1"]), ({"task ledger-t2"}, "ledger-t2, q-1 says otherwise", ["clock-store-r1"])):
            takein.set_aside(done, closed)
            self.assertEqual((r["why"], on()), (state, there))
        takein.set_aside(done, ())
        self.assertEqual(json.dumps(done, sort_keys=True), was)

    def test_an_order_of_no_task_and_a_goal_under_way_about_what_is_built(self):
        letter = {"task": None, "kind": "mail", "letter": "crew/2026-01-05-inspector-clock-store-r1-loses-a-tick.md"}
        goals = [goal("clock-g1", "1", started="2026-01-02", accomplished="2026-02-01"), goal("ledger-g1", "2", "working", ["clock-store-r2 loses the last day: it is mended."], ["- carried forward:: [[clock-t2]]"]),
                 goal("bell-g1", "1", "working", more=["clock-store-r2 rings."]), goal("plain-g1", "2", "working", ["It posts."])] + [goal("%s-g1" % n, "2", "working", ["It posts."]) for n in ("line", "title")]
        goals[-2]["body"][1]["requirements"][0]["lines"] = ["  spec:: ^clock-store-r1", "  example:: clock-store-r2 loses a tick, then the day is whole"]
        goals[-1]["body"][0]["text"][1] = "# title-g1 · Mend the tick that clock-store-r2 loses"
        others = [{"id": "wo" + "-33", "task": "clock-g1", "status": "open", "text": "Mend it."}, {"id": "wo" + "-34", "task": "clock-t9", "status": "open", "text": "clock-store-r1 is slow."}]
        got, pile = self.pile(goals=goals, tasks=self.BUILT["tasks"], more=self.BUILT["more"], orders=[dict(letter, id="wo" + "-%d" % n, status=s) for n, s in ((31, "open"), (32, "done"))] + others)
        self.assertEqual({(x["kind"], i): x["requirements"] for i, x in pile.items()}, {
            ("order", "wo" + "-31"): ["clock-store-r1"], ("goal", "ledger-g1"): ["clock-store-r2"], ("goal", "bell-g1"): ["clock-store-r2"],
            ("goal", "line-g1"): ["clock-store-r2"], ("goal", "title-g1"): ["clock-store-r2"], ("order", "wo" + "-33"): ["clock-store-r1", "clock-store-r2", "clock-store-r3"], ("order", "wo" + "-34"): ["clock-store-r1"]})
        self.assertIn("its phase was closed and it was not signed off; ", pile["bell-g1"]["why"])
        self.assertEqual(got.requirements["clock-store-r1"]["state"], "not proven")

    def test_a_plan_that_stays_is_no_task_that_is_for_a_requirement_on_the_list(self):
        led = ["[[The Clock#^clock-ledger]]"]
        page = SPEC.replace("^clock-ledger-r1", "^clock-ledger-r1\n- The ledger shall say so. ^clock-ledger-r2")
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [task("ledger-t4", "ledger-g1", "claimed", [("It says.", ["clock-ledger-r2"])], led), task(
            "ledger-t1", "ledger-g1", "planned", [("It says so.", ["clock-ledger-r2"])], led)], more=self.BUILT["more"] + [("Specs/The Clock.md", page), (
                "Board/record/questions/q-1.json", {"id": "q-1", "asked": "Is clock-store-r1 and clock-ledger-r2 slow?", "answer": None, "orders": []})])
        self.assertEqual(got.fate["tasks", "ledger-t1"], "stays")
        self.assertEqual(got.asked["clock-ledger-r2"], ["ledger-t4"])

    def test_a_plan_of_a_section_worked_on_by_its_table_alone(self):
        table = SPEC.replace("- The ledger shall", "generates:: codes.json ^ledger-codes\n\n- The ledger shall")
        _, pile = self.pile(tasks=[task("clock-t7", "clock-g1", "done", [("Codes.", [])], (), tables=["[[The Clock#^ledger-codes]]"]), task(
            "ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])], more=[("Specs/The Clock.md", table)])
        self.assertIn("worked on already", pile["ledger-t1"]["why"])

    def test_a_plan_whose_words_name_a_section_built_in_part_or_a_goal_under_way(self):
        led = ["[[The Clock#^clock-ledger]]"]
        for words in ("[[The Clock#^clock-ledger]] posts twice.", "Mend what ledger-g1 has."):
            with self.subTest(words):
                got, pile = self.pile(tasks=[task("ledger-t1", "ledger-g1", "done", [("It posts.", ["clock-ledger-r1"])], led), task(
                    "ledger-t2", "ledger-g1", "planned", [("More.", [])], led), task("other-t1", "ledger-g1", "planned", [("Other.", [])], (), more=[words])],
                    more=[("Specs/The Clock.md", SPEC.replace("[[ledger-t1]]", "[[ledger-t1]], [[ledger-t2]]"))])
                self.assertEqual(pile["other-t1"]["requirements"], ["clock-ledger-r1"])

    def test_a_task_that_names_a_built_section_and_no_requirement(self):
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [task("ledger-t2", "ledger-g1", "planned", [("It mends.", [])])], more=self.BUILT["more"])
        self.assertEqual(pile["ledger-t2"]["requirements"], ["clock-store-r1", "clock-store-r2", "clock-store-r3"])

    def test_a_carried_task(self):
        line = "carried forward:: [[clock-t3]] - `r1` the bell is late · to [[ledger-g1]]"
        got, pile = self.pile(goals=[goal("clock-g1", "1", more=[line]), goal("ledger-g1", "2", "working")],
                              tasks=[task("clock-t3", "clock-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])])
        self.assertIn("carried from clock-g1", pile["clock-t3"]["why"])

    def test_a_done_task_with_a_requirement_carried_on(self):
        for how, which, n in (("owner run", "`r1` ", ["clock-t2"]), ("passing", "`r1` ", []), ("owner run", "", ["clock-t2"])):
            line = "carried forward:: [[clock-t2]] - %sthe owner runs it · to [[ledger-g1]]" % which
            self.setUp()
            got, pile = self.pile(goals=[goal("clock-g1", "1", more=[line]), goal("ledger-g1", "2", "working")], tasks=self.BUILT["tasks"], more=[
                ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "", how, "")]))])
            self.assertEqual(list(pile), n)
            self.assertEqual(got.requirements["clock-store-r1"].get("open", []), n)

    def test_work_that_had_begun(self):
        plan, two = ["[[The Clock#^clock-ledger]]"], [{"id": "wo-%d" % 2, "task": "clock-t2", "status": "done", "picked_at": 1}]
        for order, n in (({"status": "open"}, []), ({"status": "open", "rulings": [{"verdict": "deny"}]}, ["ledger-t1"]), ({"status": "withdrawn"}, ["ledger-t1"]),
                         ({"status": "held", "after": ["wo-%d" % 2]}, []), ({"status": "held", "links": [{"kind": "question", "id": "q1"}]}, ["ledger-t1"])):
            with self.subTest(order=order):
                self.setUp()
                _, pile = self.pile(tasks=self.BUILT["tasks"] + [task("ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], plan)],
                                    orders=two + [dict(order, id=ORDER, task="ledger-t1")], more=self.BUILT["more"])
                self.assertEqual(list(pile), n)

    def test_a_section_built_and_not_marked_yet(self):
        plan = ["[[The Clock#^clock-ledger]]"]
        got, pile = self.pile(tasks=[task("ledger-t1", "ledger-g1", reqs=[("It posts.", ["clock-ledger-r1"])], builds=plan), task("ledger-t2", "ledger-g1", "planned", [("It mends.", [])], plan)])
        self.assertIn("already built", pile["ledger-t2"]["why"])
        self.assertEqual([(v["id"], v["task"]) for v in got.vault if "still reads planned" in v["why"]], [("clock-ledger", "ledger-t1")])

    def test_a_line_written_by_hand_and_a_result_of_nothing(self):
        t = task("clock-t2", "clock-g1")
        t["body"][1]["requirements"] = [{"raw": ""}, {"raw": "- One thing.  ^clock-t2-r1 "}, {"raw": "  spec:: ^clock-store-r1"}, {"id": "clock-t2-r2", "text": "Two.", "lines": []}]
        got, _ = self.pile(tasks=[t], more=[("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "t.py::x", "passing", "abc1234"), ("clock-t2-r9", "", "failing", "")]))])
        self.assertEqual((got.requirements["clock-store-r1"]["state"], got.tags), ("proven", [("clock-t2-r1", "clock-store-r1")]))
        self.assertEqual([v["id"] for v in got.vault], ["clock-t2-r2", "clock-t2-r9"])

    def test_a_task_about_two_sections(self):
        got, _ = self.pile(tasks=self.BUILT["tasks"] + [task("ledger-t2", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], [
            "[[The Clock#^clock-ledger]]", "[[The Clock#^clock-store]]"])], more=self.BUILT["more"])
        self.assertEqual(got.requirements["clock-store-r1"]["open"], ["ledger-t2"])

    def test_a_section_half_built(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("tasks:: [[ledger-t1]] ^clock-ledger", "tasks:: [[ledger-t1]], [[ledger-t2]] ^clock-ledger"))
        plan = ["[[The Clock#^clock-ledger]]"]
        got, pile = self.pile(tasks=[task("ledger-t1", "ledger-g1", reqs=[("It posts.", ["clock-ledger-r1"])], builds=plan), task("ledger-t2", "ledger-g1", "planned", [("More.", [])], plan)])
        self.assertEqual((list(pile), [v for v in got.vault if "still reads planned" in v["why"]]), (["ledger-t2"], []), "ledger-t1 worked on it, and has no result of it")

    def test_a_requirement_that_names_two(self):
        g = goal("clock-g1", "1", reqs=["One clock."])
        g["body"][1]["requirements"][0]["lines"] = ["  spec:: ^clock-store-r3"]
        got, _ = self.pile(goals=[g, goal("ledger-g1", "2", "working")], tasks=[task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1", "clock-gone-r1"])])], more=[
            ("Conformance/clock-g1.md", conformance("clock-g1", [("clock-g1-r1", "t.py::x", "passing", "abc1234")]))])
        self.assertEqual([(v["id"], v["why"]) for v in got.vault], [("clock-t2-r1", "it names clock-gone-r1 too, which is on no page of the spec")])
        self.assertEqual({got.requirements[r]["state"] for r in ("clock-store-r3", "p1-clock-r1")}, {"proven"})
        self.assertEqual(got.tags, [("clock-g1-r1", "p1-clock-r1"), ("clock-g1-r1", "clock-store-r3")])

    def test_a_goal_s_steps_below_its_requirements(self):
        g = goal("ledger-g1", "2", "working", reqs=["It adds up."])
        g["body"][1]["requirements"] += [{"raw": ""}, {"raw": "setup::"}, {"raw": "- owner: the key is made"}, {"raw": "Some prose."}, {"raw": "reviewed:: 2026-02-01"}]
        self.assertEqual(takein.prose_of(g), ["setup::", "- owner: the key is made", "Some prose."])

    def test_what_a_done_task_left(self):
        got, pile = self.pile(tasks=[task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"]), ("Two.", [])])], more=[
            ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "", "owner run", ""), ("clock-t2-r2", "t.py::x", "failing", "")]))])
        self.assertEqual({i: p["requirements"] for i, p in pile.items()}, {"clock-store-r1": ["clock-store-r1"], "clock-t2-r2": []})
        self.assertIn("it was failing", got.vault[0]["why"])

    def test_a_task_that_says_so_itself_with_no_order(self):
        plan = ["[[The Clock#^clock-ledger]]"]
        _, pile = self.pile(tasks=[task("ledger-t%d" % n, "ledger-g1", state, [("It posts.", ["clock-ledger-r1"])], plan) for n, state in ((1, "planned"), (2, "proposed done"))])
        self.assertEqual(list(pile), ["ledger-t2"])

    def test_a_change_that_is_prose(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built", "state:: pending").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] change order two-a-day\n> The store posts a checkpoint too."))
        got, pile = self.pile(**self.BUILT)
        self.assertEqual(pile["clock-store"]["requirements"], ["clock-store-r1", "clock-store-r2", "clock-store-r3"])
        self.assertEqual(got.requirements["clock-store-r1"]["why"], "a change of the spec waits to be built")
        self.setUp()
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built", "state:: pending"))
        _, pile = self.pile(tasks=self.BUILT["tasks"] + [task("ledger-t2", "ledger-g1", "planned", [("It posts.", [])])], more=self.BUILT["more"])
        self.assertEqual(list(pile), ["ledger-t2"], "a task is about it")

    def test_a_task_merged_into_another(self):
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [
            task("ledger-t2", "ledger-g1", "planned", [("It mends.", ["clock-store-r1"])], log=["02-05 merged into [[ledger-t3]]"]),
            task("ledger-t3", "ledger-g1", "planned", [("It mends more.", ["clock-store-r2"])])], more=self.BUILT["more"])
        self.assertEqual(list(pile), ["ledger-t3"], "one of them, for what both ask")
        self.assertEqual(sorted(pile["ledger-t3"]["requirements"]), ["clock-store-r1", "clock-store-r2"])
        self.assertEqual(got.fate["tasks", "ledger-t2"], "stays")

    def test_what_a_merged_task_builds_comes_with_it(self):
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [
            task("ledger-t2", "ledger-g1", "planned", [("It mends.", [])], log=["02-05 merged into [[ledger-t3]]"]),
            task("ledger-t3", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])], more=self.BUILT["more"])
        self.assertIn("a section already built", pile["ledger-t3"]["why"])
        self.assertEqual(got.requirements["clock-store-r1"]["state"], "not proven")

    def test_one_whose_orders_are_over_and_it_is_not(self):
        for more in ({"aside": {"by": "clock-t9"}}, {"gained": ["clock-t2-r2"]}):
            with self.subTest(more=more):
                t = dict(self.BUILT["tasks"][0], **more)
                t["front"] = dict(t["front"], state="open")
                got, pile = self.pile(tasks=[t], orders=[{"id": ORDER, "task": "clock-t2", "status": "done"}], more=self.BUILT["more"])
                self.assertIn("clock-t2", pile)
                self.assertEqual(got.requirements["clock-store-r1"]["state"], "not proven")

    def test_a_punch_list_and_a_requirement_of_a_built_section(self):
        plan = ["[[The Clock#^clock-ledger]]"]
        _, pile = self.pile(tasks=[dict(task("ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], plan), list={"on": "punch"}),
                                   task("ledger-t2", "ledger-g1", "planned", [("It is full.", ["clock-store-r3"])], plan)])
        self.assertIn("punch list", pile["ledger-t1"]["why"])
        self.assertIn("a requirement of a section already built", pile["ledger-t2"]["why"])

    def test_what_a_merged_task_proved(self):
        got, _ = self.pile(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", "planned", [("It says.", ["clock-store-r3"])], log=["02-05 merged into [[clock-t2]]"])],
                           more=self.BUILT["more"] + [("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::x", "passing", "abc1234")]))])
        self.assertEqual(got.requirements["clock-store-r3"]["state"], "proven")

    def test_one_that_only_speaks_of_a_merge(self):
        _, pile = self.pile(tasks=self.BUILT["tasks"] + [task("ledger-t2", "ledger-g1", "planned", [("It mends.", ["clock-store-r1"])],
                                                              log=["02-05 unlike ledger-t9, not merged into [[clock-t2]]: another fault"])], more=self.BUILT["more"])
        self.assertIn("ledger-t2", pile)

    def test_a_change_of_the_spec_that_waits(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("The store commits once.", "The store commits once.\n\n> [!pending] change order twice-a-tick\n> "
                                                         "Changed, clock-store-r1, to read:\n> - When a tick has observations, the store shall make two commits.\n> Removed: clock-store-r2"))
        got, pile = self.pile(**self.BUILT)
        self.assertIn("clock-t2, on its line, is finished: one may have built it", pile["clock-store"]["why"])
        changed = {r: s.how for r, s in got.spec.items() if s.how}
        self.assertEqual(changed, {"clock-store-r1": "changed", "clock-store-r2": "removed"})
        self.assertEqual({got.requirements[r]["state"] for r in changed}, {"not proven"})
        self.assertEqual(pile["clock-store"]["requirements"], ["clock-store-r1", "clock-store-r2"])

    def test_a_change_of_one_requirement_is_none_of_its_neighbour(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n> - When a tick has observations, the "
            "store shall make two commits."))
        got, _ = self.pile(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", state="ready", reqs=[("Two.", ["clock-store-r1", "clock-store-r2"])])], more=self.BUILT["more"])
        one, two = (got.requirements["clock-store-r%d" % n]["free"] for n in (1, 2))
        self.assertEqual((one["state"], one["changed"]), ("not proven", takein.UNBUILT))
        self.assertEqual((two["state"], two.get("changed")), ("proven", None))

    def test_a_change_in_prose_is_of_the_neighbour_too_that_no_task_names(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] change order two-a-day\n> The store posts a checkpoint too."))
        third = task("clock-t3", "clock-g1", state="ready", reqs=[("Two.", ["clock-store-r1"])])
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [third], more=self.BUILT["more"])          # it builds that section
        for n in (1, 2):
            r = got.requirements["clock-store-r%d" % n]
            self.assertEqual((r["state"], r["why"], r["free"]["changed"], r["free"]["item"]), ("not proven", "clock-t3 says otherwise", takein.UNBUILT, takein.UNBUILT))
        self.assertNotIn("clock-store", pile)
        third["front"]["builds"] = []
        shutil.rmtree(os.path.join(self.old, "Board", "record", "tasks"))
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [third], more=self.BUILT["more"])
        self.assertEqual(got.requirements["clock-store-r1"]["free"]["changed"], takein.UNBUILT)
        self.assertEqual((got.requirements["clock-store-r2"]["state"], got.requirements["clock-store-r2"]["why"]), ("not proven", takein.UNBUILT))
        self.assertNotIn("clock-store-r1", pile["clock-store"]["requirements"])
        self.assertIn("clock-store-r2", pile["clock-store"]["requirements"])

    def test_an_intake_that_goes_on_with_the_commit_it_joined_reads_no_later_words(self):
        self.older(**self.BUILT)
        first = takein.head(self.old)
        put(self.old, "Specs/The Clock.md", SPEC.replace("one commit", "two commits"))
        git(self.old, "commit", "-qam", "reworded")
        put(self.old, "Specs/New.md", "# New\n")
        config = self.config()
        with mock.patch.object(takein, "_joined", side_effect=[first] + [None] * 9):
            said = takein.take(config, self.old)
        done = takein.read(config.vault_dir)
        self.assertEqual((done["from"]["commit"], done["by_hand"], done["gone"], done["lost"]), (first, [], [], []))
        self.assertIn("the older vault has changed since: what came later is not here", said)
        self.assertEqual(done["requirements"]["clock-store-r1"]["state"], "proven")
        self.assertNotIn("later", done)

    def test_nor_what_was_proven_there_after_that_commit(self):
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", "ready", reqs=[("More.", [])], builds=())], more=self.BUILT["more"])
        first, note = takein.head(self.old), os.path.join(self.old, "Conformance", "clock-t2.md")
        put(self.old, "Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::x", "passing", "abc1234")]))
        os.utime(os.path.join(self.old, "Conformance", "clock-t3.md"), (time.time() + 60,) * 2)
        put(self.old, "Home.md", "# Later\n")
        git(self.old, "add", ".")
        git(self.old, "commit", "-qm", "later")
        os.utime(note, (time.time() + 60,) * 2)
        config = self.config()
        with mock.patch.object(takein, "_joined", side_effect=[first] + [None] * 9):
            said = takein.take(config, self.old)
        done = takein.read(config.vault_dir)
        self.assertEqual((done["later"], done["requirements"]["clock-store-r1"]["state"]), (["clock-t3"], "proven"), "the inspector writes the row after the ruling")
        self.assertIn("proven there after the commit that is taken in, so not read: Conformance/clock-t3", said)

    def test_what_was_written_later_of_a_merged_task_and_of_one_still_to_do(self):
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", "ready", reqs=[("More.", [])], builds=()),
                                                task("clock-t4", "clock-g1", "ready", reqs=[("Says.", ["clock-store-r3"])], log=["02-05 merged into [[clock-t2]]"])], more=self.BUILT["more"])
        first = takein.head(self.old)
        put(self.old, "Home.md", "# Later\n")
        git(self.old, "add", ".")
        git(self.old, "commit", "-qm", "later")
        for name, text in (("clock-t3", "---\ntype: conformance\ntask: clock-t3\n---\nnot begun\n"), ("clock-t4", conformance("clock-t4", [("clock-t4-r1", "t.py::x", "passing", "abc1234")]))):
            put(self.old, "Conformance/%s.md" % name, text)
            os.utime(os.path.join(self.old, "Conformance", name + ".md"), (time.time() + 60,) * 2)
        got = takein.Intake(takein.Older(self.old, first))
        self.assertEqual((got.wrong, got.older.later, got.requirements["clock-store-r3"]["state"]), ([], ["clock-t3"], "proven"), "half written, and of no work taken in")
        put(self.old, "Conformance/clock-t2.md", "---\ntype: conformance\ntask: clock-t2\n---\nnothing\n")
        os.utime(os.path.join(self.old, "Conformance", "clock-t2.md"), (time.time() + 60,) * 2)
        self.assertIn("Conformance/clock-t2.md cannot be read", " ".join(takein.Intake(takein.Older(self.old, first)).wrong))

    def test_a_task_merged_into_a_finished_one_or_dropped_is_done_for_the_page_that_names_it(self):
        self.older(tasks=self.BUILT["tasks"] + [
            task("clock-t3", "clock-g1", "planned", log=["02-05 merged into [[clock-t2]]"]), dict(task("clock-t4", "clock-g1"), left={"how": "dropped", "why": "x"}),
            task("clock-t7", "clock-g1", "planned", log=["02-05 merged into [[clock-t4]]"]), task("clock-t5", "clock-g1", "planned"), dict(task("clock-t6", "clock-g1", "planned"), left={"how": "merged", "to": "clock-t5"})], more=self.BUILT["more"])
        config = self.config()
        takein.take(config, self.old)
        self.assertEqual(takein.older_tasks(config.vault_dir), ({"clock-t2", "clock-t3", "clock-t4", "clock-t7"}, {"clock-t5", "clock-t6"}))

    def test_a_task_merged_into_one_still_to_do_built_nothing_and_one_merged_into_a_finished_one_did(self):
        plan = ["[[The Clock#^clock-ledger]]"]
        for state, other in (("done", "planned"), ("planned", "done")):
            with self.subTest(other=other):
                got, _ = self.pile(tasks=[task("ledger-t1", "ledger-g1", state, [], plan, log=["02-04 merged into [[ledger-t2]]"]),
                                          task("ledger-t2", "ledger-g1", other, [], plan if other == "planned" else ())])
                self.assertEqual(["still reads planned" in v["why"] for v in got.vault], [] if other == "planned" else [True])

    def test_a_dropped_task_reads_done_and_built_nothing(self):
        plan, left = ["[[The Clock#^clock-ledger]]"], {"how": "dropped", "why": "x"}
        got, _ = self.pile(tasks=[task("ledger-t1", "ledger-g1", "planned", [], plan, log=["02-04 merged into [[ledger-t2]]"]), dict(task("ledger-t2", "ledger-g1"), left=left)])
        self.assertEqual([v["why"] for v in got.vault if "still reads planned" in v["why"]], [])

    def test_a_section_waits_for_what_a_task_on_its_line_was_merged_into(self):
        plan, spec = ["[[The Clock#^clock-ledger]]"], SPEC.replace("tasks:: [[ledger-t1]]", "tasks:: [[ledger-t1]], [[ledger-t2]]")
        self.assertNotEqual(spec, SPEC)
        for state in ("planned", "done"):
            with self.subTest(state=state):
                put(self.old, "Specs/The Clock.md", spec + "\n%s\n" % state)
                got, _ = self.pile(tasks=[task("ledger-t1", "ledger-g1", "done", [], plan), dict(task("ledger-t2", "ledger-g1", "done"), left={"how": "merged", "to": "ledger-t5"}),
                                          task("ledger-t5", "ledger-g1", state)])
                self.assertEqual(["still reads planned" in v["why"] for v in got.vault], [] if state == "planned" else [True])

    def test_a_dropped_task_owes_the_vault_nothing(self):
        tasks = [dict(task(t, "clock-g1", reqs=[("The page reads.", [], lines)], builds=()), left={"how": "dropped", "why": "x"}) for t, lines in (
            ("clock-t6", ["  check:: vault"]), ("clock-t7", []))]
        got, pile = self.pile(tasks=tasks, more=[("Conformance/clock-t7.md", conformance("clock-t7", [("clock-t7-r1", "", "failing", "")]))])
        self.assertEqual(([v["id"] for v in got.vault], list(pile)), (["clock-t7-r1"], []))

    def test_a_dropped_task_s_failure_and_what_was_carried_from_it_say_nothing_against_what_another_proved(self):
        for row, lines in ((("clock-t9-r1", "", "failing", ""), []), (("clock-t9-r1", "", "pending", ""), ["carried forward:: [[clock-t9]] - `r1` late"])):
            with self.subTest(row=row):
                shutil.rmtree(os.path.join(self.old, "Conformance"))
                got, pile = self.pile(goals=[goal("clock-g1", "1", started="2026-01-02", accomplished="2026-02-01"), goal("ledger-g1", "2", "working", more=lines)],
                                      tasks=self.BUILT["tasks"] + [dict(task("clock-t9", "clock-g1", reqs=[("It commits.", ["clock-store-r1"])], builds=()), left={"how": "dropped", "why": "x"})],
                                      more=self.BUILT["more"] + [("Conformance/clock-t9.md", conformance("clock-t9", [row]))])
                self.assertEqual((got.requirements["clock-store-r1"]["state"], list(pile)), ("proven", []))

    def test_a_dropped_task_s_failure_is_known_where_nothing_else_proved_it(self):
        got, pile = self.pile(tasks=[dict(task("clock-t9", "clock-g1", reqs=[("It commits.", ["clock-store-r1"])]), left={"how": "dropped", "why": "x"})],
                              more=[("Conformance/clock-t9.md", conformance("clock-t9", [("clock-t9-r1", "t.py::x", "failing", "")]))])
        self.assertEqual((got.requirements["clock-store-r1"]["why"], list(pile)), ("clock-t9-r1 was failing", ["clock-store-r1"]))

    def test_what_was_carried_from_a_task_merged_into_a_finished_one(self):
        line = "carried forward:: [[clock-t4]] - `r1` the owner runs it · to [[ledger-g1]]"
        got, pile = self.pile(goals=[goal("clock-g1", "1", more=[line]), goal("ledger-g1", "2", "working")], more=self.BUILT["more"], tasks=self.BUILT["tasks"] + [
            task("clock-t4", "clock-g1", reqs=[("It says so.", ["clock-store-r3"])], log=["02-05 merged into [[clock-t2]]"])])
        self.assertEqual((list(pile), pile["clock-t4"]["requirements"], got.fate["tasks", "clock-t4"]), (["clock-t4"], ["clock-store-r3"], "to the planner"))

    def test_a_proof_in_the_note_of_a_task_merged_into_the_one_that_built_a_change(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n> - When a tick has observations, the store shall make two commits."))
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1"), task("clock-t4", "clock-g1", reqs=[("Two.", ["clock-store-r1"])], log=["02-05 merged into [[clock-t3]]"])],
                              orders=[worked("clock-t3", 1, 9), worked("clock-t4", 2, 3)], more=self.BUILT["more"] + [("Conformance/clock-t4.md", conformance("clock-t4", [("clock-t4-r1", "t.py::two", "passing", "abc1234")]))])
        self.assertEqual((got.requirements["clock-store-r1"]["state"], list(pile)), ("not proven", ["clock-store"]), "which words it proved is not told by the times")

    def test_what_was_carried_from_one_and_proven_by_another(self):
        line = "carried forward:: [[clock-t4]] - `r1` the owner runs it"
        for more, old in ((["02-05 merged into [[ledger-t5]]"], ()), ([], ()), (["02-05 merged into [[ledger-t5]]"], ("pending",)), ([], ("owner run",))):
            with self.subTest(more=more, old=old):
                got, pile = self.pile(goals=[goal("clock-g1", "1", more=[line], accomplished="2026-02-01"), goal("ledger-g1", "2", "working")], orders=[
                    worked("clock-t4", 1, 2), worked("ledger-t5", SIGNED, SIGNED + 5)], tasks=self.BUILT["tasks"] + [
                    task("clock-t4", "clock-g1", reqs=[("It says so.", ["clock-store-r3"])], log=more), task("ledger-t5", "ledger-g1", reqs=[("It says so.", ["clock-store-r3"])])],
                    more=self.BUILT["more"] + [("Conformance/ledger-t5.md", conformance("ledger-t5", [("ledger-t5-r1", "t.py::x", "passing", "abc1234")]))] + [
                        ("Conformance/clock-t4.md", conformance("clock-t4", [("clock-t4-r1", "", r, "")])) for r in old])
                self.assertEqual((got.requirements["clock-store-r3"]["state"], list(pile)), ("proven", []))

    def test_an_old_failure_of_words_that_a_built_change_replaced(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n> - When a tick has observations, the store shall make two commits.\n"
            "> Removed: clock-store-r2"))
        old = task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"]), ("Keeps.", ["clock-store-r2"])])
        got, pile = self.pile(tasks=[old, task("clock-t3", "clock-g1", reqs=[("Two.", ["clock-store-r1"])])], orders=[worked("clock-t2", 1, 2), worked("clock-t3", 3, 4)], more=[
            ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "", "owner run", ""), ("clock-t2-r2", "t.py::y", "failing", "")])),
            ("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::two", "passing", "abc1234")]))])
        self.assertEqual((got.requirements["clock-store-r1"]["state"], got.requirements["clock-store-r2"]["why"], list(pile)), ("proven", "a change that is built took it out", []))

    def test_a_change_in_prose_of_a_section_reworded_by_hand_too(self):
        text = SPEC.replace("state:: built", "state:: pending").replace("The store commits once.", "The store commits once.\n\n> [!pending] change order two-a-day\n> The store posts a checkpoint too.")
        put(self.old, "Specs/The Clock.md", text)
        self.older(**self.BUILT)
        put(self.old, "Specs/The Clock.md", text.replace("keep the day's file", "keep the day's two files"))
        got = self.intake()
        self.assertEqual(got.wrong, [])
        self.assertEqual({i: got.requirements[i]["why"] for i in ("clock-store-r1", "clock-store-r2")}, {"clock-store-r1": takein.UNBUILT, "clock-store-r2": "its words were changed by hand, in no commit"})
        self.assertEqual([(set(p["requirements"]), takein.UNBUILT in p["why"], "by hand" in p["why"]) for p in got.pile], [({"clock-store-r1", "clock-store-r2", "clock-store-r3"}, True, True)])

    def test_what_was_carried_on_is_still_asked_for_where_only_an_older_task_proved_it(self):
        line = "carried forward:: [[clock-t4]] - `r1` the bell is late · to [[ledger-g1]]"
        two = task("clock-t2", "ledger-g1", reqs=[("One.", ["clock-store-r1", "clock-store-r2"])])
        for row in ((), ("failing",)):
            for orders in ([], [worked("clock-t2", 1, 2), worked("clock-t4", 3, 4)], [worked("clock-t4", 3, 4), worked("clock-t2", 5, 6)]):          # before it, and before it was sent on
                with self.subTest(row=row, orders=orders):
                    self.setUp()
                    _, pile = self.pile(goals=[goal("clock-g1", "1", more=[line], accomplished="2026-02-01"), goal("ledger-g1", "2", "working")], orders=orders, more=self.BUILT["more"] + [
                        ("Conformance/clock-t4.md", conformance("clock-t4", [("clock-t4-r1", "", r, "")])) for r in row], tasks=[two, task("clock-t4", "clock-g1", reqs=[("Under load too.", ["clock-store-r1"])])])
                    self.assertEqual(list(pile), ["clock-t4"])

    def test_what_was_carried_on_is_settled_by_no_task_that_goes_on(self):
        line = "carried forward:: [[clock-t4]] - `r1` the bell is late · to [[ledger-g1]]"
        for done in False, True:
            with self.subTest(done=done):
                self.setUp()
                _, pile = self.pile(goals=[goal("clock-g1", "1", more=[line], accomplished="2026-02-01"), goal("ledger-g1", "2", "working")], orders=[
                    worked("clock-t4", 3, 4), dict(worked("ledger-t5", 1900000000, 1900000009), **{} if done else {"status": "working"})], more=self.BUILT["more"] + [
                        ("Conformance/ledger-t5.md", conformance("ledger-t5", [("ledger-t5-r1", "t.py::x", "passing", "abc1234")]))], tasks=self.BUILT["tasks"] + [
                            task("clock-t4", "clock-g1", reqs=[("Too.", ["clock-store-r1"])]), task("ledger-t5", "ledger-g1", "done" if done else "working", [("It.", ["clock-store-r1"])])])
                self.assertEqual(sorted(pile), [] if done else ["clock-t4", "ledger-t5"])

    def test_an_old_failure_proven_by_the_first_of_two_it_was_merged_into(self):
        got, pile = self.pile(orders=[worked("clock-t4", 1, 2), worked("clock-t5", 3, 4)], tasks=self.BUILT["tasks"] + [task(t, "clock-g1", reqs=[("It says so.", ["clock-store-r3"])], log=["02-05 merged into [[%s]]" % to] if to else ()) for t, to in (
            ("clock-t4", "clock-t5"), ("clock-t5", "clock-t6"), ("clock-t6", None))], more=self.BUILT["more"] + [
                ("Conformance/%s.md" % t, conformance(t, [(t + "-r1", "t.py::x", r, "")])) for t, r in (("clock-t4", "pending"), ("clock-t5", "passing"))])
        self.assertEqual((got.requirements["clock-store-r3"]["state"], list(pile)), ("proven", []))

    def test_what_fails_there_is_settled_by_no_proof_however_late(self):
        """The inspector writes each row again at every merge: when a test began to fail, its task's orders do not say."""
        got, pile = self.pile(orders=[worked("clock-t4", 1, 2), worked("clock-t5", 3, 4)], tasks=self.BUILT["tasks"] + [task(t, "clock-g1", reqs=[("So.", ["clock-store-r3"])]) for t in ("clock-t4", "clock-t5")],
                              more=self.BUILT["more"] + [("Conformance/%s.md" % t, conformance(t, [(t + "-r1", "t.py::x", r, "")])) for t, r in (("clock-t4", "failing"), ("clock-t5", "passing"))])
        self.assertEqual((got.requirements["clock-store-r3"]["state"], list(pile), got.requirements["clock-store-r3"]["owed"]), ("not proven", ["clock-store-r3"], ["clock-t4-r1"]))

    def test_an_order_written_after_its_task_was_done(self):
        got, pile = self.pile(orders=[worked("clock-t2", 1, 2), dict(worked("clock-t2", 5, 9), id="o-2", status="open", picked_at=None)], **self.BUILT)
        self.assertEqual((list(pile), got.requirements["clock-store-r1"]["state"]), (["clock-t2"], "not proven"))

    def test_an_unfinished_order_of_a_task_merged_into_a_finished_one(self):
        got, pile = self.pile(orders=[dict(worked("clock-t4", 1, 2), status="picked")], tasks=self.BUILT["tasks"] + [
            task("clock-t4", "clock-g1", reqs=[("So.", ["clock-store-r1"])], log=["02-05 merged into [[clock-t2]]"])], more=self.BUILT["more"])
        self.assertEqual((list(pile), got.requirements["clock-store-r1"]["state"]), (["clock-t4"], "not proven"))

    def test_a_later_task_with_no_result_beside_an_older_proof(self):
        tasks = self.BUILT["tasks"] + [task("clock-t5", "clock-g1", reqs=[("So.", ["clock-store-r1"])])]
        for n, want in (5, ("not proven", ["clock-store-r1"], ["clock-t5-r1"])), (1, ("proven", [], None)):
            with self.subTest(n=n):
                self.setUp()
                got, pile = self.pile(tasks=tasks, orders=[worked("clock-t2", 3, 4), worked("clock-t5", n, n + 1)], more=self.BUILT["more"])
                r = got.requirements["clock-store-r1"]
                self.assertEqual((r["state"], list(pile), r.get("owed")), want)

    def test_a_task_about_what_a_goal_s_own_test_proved(self):
        spec = dict(goal("clock-g1", "1", reqs=["It posts."], accomplished="2026-02-01"))
        spec["body"][1]["requirements"][0]["lines"] = ["  spec:: ^clock-ledger-r1"]
        got, pile = self.pile(goals=[spec, goal("ledger-g1", "2", "working")], tasks=[task("ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])],
                              more=[("Conformance/clock-g1.md", conformance("clock-g1", [("clock-g1-r1", "t.py::x", "passing", "abc1234")]))])
        self.assertEqual((list(pile), got.requirements["clock-ledger-r1"]["state"]), (["ledger-t1"], "not proven"))

    def test_a_silent_task_that_was_replaced_since(self):
        got, pile = self.pile(orders=[worked("clock-t2", 1, 2), worked("clock-t3", 3, 4), worked("clock-t5", 5, 6)], tasks=self.BUILT["tasks"] + [
            task("clock-t3", "clock-g1", reqs=[("So.", ["clock-store-r1"])]), task("clock-t5", "clock-g1", reqs=[("Else.", ["clock-store-r3"])], replaces=["clock-t3-r1"])], more=self.BUILT["more"] + [
                ("Conformance/clock-t5.md", conformance("clock-t5", [("clock-t5-r1", "t.py::x", "passing", "abc1234")]))])
        self.assertEqual((list(pile), got.requirements["clock-store-r1"]["state"]), (["clock-store-r1"], "not proven"))

    def test_a_result_in_the_note_of_another_task(self):
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [task("clock-t5", "clock-g1", reqs=[("Else.", ["clock-store-r3"])])], more=self.BUILT["more"] + [
            ("Conformance/clock-t5.md", conformance("clock-t5", [("clock-t5-r1", "t.py::x", "passing", "abc1234"), ("clock-t2-r1", "t.py::y", "failing", "abc1234")]))])
        self.assertEqual((list(pile), got.requirements["clock-store-r1"]["why"]), (["clock-store-r1", "clock-store-r2"], "clock-t2-r1 was failing"))

    def test_a_change_in_prose_of_a_section_with_no_requirement_and_a_task_that_builds_it(self):
        put(self.old, "Specs/The Bell.md", "---\ntype: spec\ntags: [spec]\n---\n\n# The Bell\n\n## It rings\nstate:: pending ^clock-bells\n\n> [!pending] change order x\n> Prose, to read:\n> Twice.\n")
        _, pile = self.pile(tasks=self.BUILT["tasks"] + [task("clock-t9", "ledger-g1", "planned", [("A bug.", [])], ["[[The Bell#^clock-bells]]"])], more=self.BUILT["more"])
        self.assertEqual(sorted(pile), ["clock-bells", "clock-t9"])

    def test_an_unfinished_task_of_a_section_half_proven(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("tasks:: [[ledger-t1]] ^clock-ledger", "tasks:: [[ledger-t1]], [[ledger-t2]] ^clock-ledger"))
        plan = ["[[The Clock#^clock-ledger]]"]
        got, pile = self.pile(tasks=[task("ledger-t1", "ledger-g1", reqs=[("It posts.", ["clock-ledger-r1"])], builds=plan), task("ledger-t2", "ledger-g1", "planned", [("It posts twice: mend it.", [])], plan)],
                              more=[("Conformance/ledger-t1.md", conformance("ledger-t1", [("ledger-t1-r1", "t.py::x", "passing", "abc1234")]))])
        self.assertEqual((list(pile), pile["ledger-t2"]["requirements"] if pile else None, got.requirements["clock-ledger-r1"]["state"]), (["ledger-t2"], ["clock-ledger-r1"], "not proven"))

    def test_an_unfinished_task_that_names_something_else_too(self):
        plan = ["[[The Clock#^clock-ledger]]"]
        for reqs, builds in (([("It.", ["clock-gone-r1"])], plan), ([("Mend it.", [])], [])):
            with self.subTest(builds=builds):
                self.setUp()
                put(self.old, "Specs/The Clock.md", SPEC.replace("tasks:: [[ledger-t1]] ^clock-ledger", "tasks:: [[ledger-t1]], [[ledger-t2]] ^clock-ledger"))
                got, pile = self.pile(tasks=[task("ledger-t1", "ledger-g1", reqs=[("It posts.", ["clock-ledger-r1"])], builds=plan), task("ledger-t2", "ledger-g1", "planned", reqs, builds)],
                                      more=[("Conformance/ledger-t1.md", conformance("ledger-t1", [("ledger-t1-r1", "t.py::x", "passing", "abc1234")]))])
                self.assertEqual((pile["ledger-t2"]["requirements"] if pile else None, got.requirements["clock-ledger-r1"]["state"]), (["clock-ledger-r1"], "not proven"))

    def test_an_unfinished_task_that_replaces_a_goal_s_own(self):
        was = goal("clock-g1", "1", reqs=["It says so."], accomplished="2026-02-01")
        was["body"][1]["requirements"][0]["lines"] = ["  spec:: ^clock-store-r3"]
        got, pile = self.pile(goals=[was, goal("ledger-g1", "2", "working")], tasks=self.BUILT["tasks"] + [task("ledger-t5", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"], replaces=["clock-g1-r1"])],
                              more=self.BUILT["more"] + [("Conformance/clock-g1.md", conformance("clock-g1", [("clock-g1-r1", "t.py::x", "passing", "abc1234")]))])
        self.assertEqual(pile["ledger-t5"]["requirements"], ["clock-ledger-r1", "clock-store-r3", "p1-clock-r1"])
        self.assertEqual([got.requirements[i]["state"] for i in ("clock-store-r3", "p1-clock-r1")], ["not proven"] * 2)

    def test_an_unfinished_task_that_replaces_a_goal_s_own_that_names_none_of_the_spec_s(self):
        got, pile = self.pile(goals=[goal("clock-g1", "1", reqs=["It says so."], accomplished="2026-02-01"), goal("ledger-g1", "2", "working")], tasks=[
            task("ledger-t5", "ledger-g1", "planned", [("It posts.", [])], ["[[The Clock#^clock-ledger]]"], replaces=["clock-g1-r1"])], more=[
                ("Conformance/clock-g1.md", conformance("clock-g1", [("clock-g1-r1", "t.py::x", "passing", "abc1234")]))])
        self.assertEqual((pile["ledger-t5"]["requirements"], got.requirements["p1-clock-r1"]["state"]), (["p1-clock-r1"], "not proven"))

    def test_two_notes_of_one_task_and_two_rows_of_one_requirement(self):
        row = lambda how: ("clock-t2-r1", "t.py::x", how, "abc1234")          # noqa: E731
        self.older(tasks=self.BUILT["tasks"], more=[("Conformance/clock-t2.md", conformance("clock-t2", [row("passing")]))])
        for where, rows, said in (("clock-g1/clock-t2.md", [row("passing")], ""), ("clock-g1/clock-t2.md", [row("failing")], "say two things"), ("a/b/clock-t2.md", [row("failing")], ""),
                                  ("clock-t2.md", [row("failing"), row("passing")], "two rows of clock-t2-r1"), ("clock-t2.md", [row("passing"), row("passing")], "")):
            with self.subTest(where=where, said=said):
                path = os.path.join(self.old, "Conformance", where)
                put(self.old, "Conformance/" + where, conformance("clock-t2", rows))
                wrong = self.intake().wrong
                self.assertTrue(said in " ".join(wrong) if said else not wrong, wrong)
                if os.sep in where:
                    os.unlink(path)

    def test_a_row_that_says_replaced_settles_what_the_other_proved(self):
        note = lambda t, *rows: ("Conformance/%s.md" % t, conformance(t, [(r, "t.py::x", how, "abc1234") for r, how in rows]))          # noqa: E731
        five = lambda *ids: task("clock-t5", "clock-g1", reqs=[("So.", list(ids))])          # noqa: E731
        gone, six = ("clock-t2-r1", "replaced by clock-t5-r1"), task("clock-t6", "clock-g1", reqs=[("So.", ["clock-store-r1", "clock-store-r2"])])
        for what, tasks, notes, want in (
                ("one of two", [five("clock-store-r1")], [note("clock-t2", gone), note("clock-t5", ("clock-t5-r1", "passing"))], ["clock-store-r2"]),
                ("both", [five("clock-store-r1", "clock-store-r2")], [note("clock-t2", gone), note("clock-t5", ("clock-t5-r1", "passing"))], []),
                ("both, by the next", [five("clock-store-r1"), six], [note("clock-t2", gone), note("clock-t5", ("clock-t5-r1", "replaced by clock-t6-r1")), note("clock-t6", ("clock-t6-r1", "passing"))], []),
                ("in the other's note", [five("clock-store-r3")], [note("clock-t2", ("clock-t2-r1", "passing")), note("clock-t5", gone, ("clock-t5-r1", "passing"))], ["clock-store-r1", "clock-store-r2"])):
            with self.subTest(what=what):
                self.setUp()
                got, pile = self.pile(tasks=self.BUILT["tasks"] + tasks, more=notes)
                self.assertEqual(sorted(pile), want)
                self.assertEqual([i for i in ("clock-store-r1", "clock-store-r2") if got.requirements[i]["state"] != "proven"], want)

    def test_a_pending_result_in_a_later_task_s_note_is_settled_by_no_older_proof(self):
        got, pile = self.pile(orders=[worked("clock-t2", 1, 2), worked("clock-t3", 3, 4), worked("clock-t5", 5, 6)], tasks=self.BUILT["tasks"] + [
            task("clock-t3", "clock-g1", reqs=[("So.", ["clock-store-r1"])]), task("clock-t5", "clock-g1", reqs=[("Else.", ["clock-store-r3"])])], more=self.BUILT["more"] + [
                ("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::x", "passing", "abc1234")])),
                ("Conformance/clock-t5.md", conformance("clock-t5", [("clock-t5-r1", "t.py::x", "passing", "abc1234"), ("clock-t2-r1", "t.py::x", "pending", "abc1234")]))])
        self.assertEqual((got.requirements["clock-store-r1"]["state"], "clock-store-r1" in pile), ("not proven", True))

    def test_a_result_in_another_s_note_settles_nothing_and_is_settled_by_none(self):
        tasks = self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("So.", ["clock-store-r1"])]), task("clock-t5", "clock-g1", reqs=[("Else.", ["clock-store-r3"])])]
        orders = [worked("clock-t2", 1, 2), worked("clock-t3", 3, 4), worked("clock-t5", 5, 6)]
        for own, other in (("pending", "pending"), ("pending", "owner run"), ("replaced by clock-t3-r1", "replaced by clock-t5-r1"), (None, "passing")):
            with self.subTest(own=own, other=other):
                self.setUp()
                got, pile = self.pile(tasks=tasks, orders=orders if own else orders[1:] + [worked("clock-t2", 7, 8)], more=[("Conformance/%s.md" % t, conformance(t, [(r, "t.py::x", how, "abc1234") for r, how in rows])) for t, rows in (
                    ("clock-t2", [("clock-t2-r1", own)] if own else []), ("clock-t3", [("clock-t3-r1", "passing")]), ("clock-t5", [("clock-t5-r1", "passing"), ("clock-t2-r1", other)]))])
                self.assertEqual((got.requirements["clock-store-r1"]["state"], "clock-store-r1" in pile), ("not proven", True))

    def test_what_replaced_it_fails_and_its_neighbour_passes(self):
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [task("clock-t5", "clock-g1", reqs=[("So.", ["clock-store-r1", "clock-store-r2"]), ("Else.", ["clock-store-r3"])])], more=[
            ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "", "replaced by clock-t5-r2", "")])),
            ("Conformance/clock-t5.md", conformance("clock-t5", [("clock-t5-r1", "t.py::x", "passing", "abc1234"), ("clock-t5-r2", "t.py::y", "failing", "abc1234")]))])
        self.assertEqual(sorted(pile), ["clock-store-r1", "clock-store-r2", "clock-store-r3"])

    def test_an_unfinished_task_about_what_another_worked_on_and_did_not_prove(self):
        plan = ["[[The Clock#^clock-ledger]]"]
        for how in "failing", "owner run", None:
            for reqs in [("More.", ["clock-ledger-r1"])], [("More.", [])]:
                with self.subTest(how=how, reqs=reqs):
                    self.setUp()
                    put(self.old, "Specs/The Clock.md", SPEC.replace("tasks:: [[ledger-t1]] ^clock-ledger", "tasks:: [[ledger-t1]], [[ledger-t2]] ^clock-ledger"))
                    got, pile = self.pile(tasks=[task("ledger-t1", "ledger-g1", reqs=[("It posts.", ["clock-ledger-r1"])], builds=plan), task("ledger-t2", "ledger-g1", "planned", reqs, plan)],
                                          more=[("Conformance/ledger-t1.md", conformance("ledger-t1", [("ledger-t1-r1", "t.py::x", how, "abc1234")]))] if how else [])
                    self.assertEqual((list(pile), pile["ledger-t2"]["requirements"], pile["ledger-t2"]["why"]), (["ledger-t2"], ["clock-ledger-r1"], "it asks for something worked on already"))
                    self.assertEqual(got.requirements["clock-ledger-r1"]["open"], ["ledger-t2"])

    def test_an_unfinished_task_of_a_section_that_a_finished_one_worked_on_and_does_not_say_what(self):
        plan = ["[[The Clock#^clock-ledger]]"]
        put(self.old, "Specs/The Clock.md", SPEC.replace("tasks:: [[ledger-t1]] ^clock-ledger", "tasks:: [[ledger-t1]], [[ledger-t2]] ^clock-ledger"))
        got, pile = self.pile(tasks=[task("ledger-t1", "ledger-g1", reqs=[("It posts.", [])], builds=plan), task("ledger-t2", "ledger-g1", "planned", [("More.", ["clock-ledger-r1"])], plan)])
        self.assertEqual((pile["ledger-t2"]["requirements"], got.requirements["clock-ledger-r1"]["open"]), (["clock-ledger-r1"], ["ledger-t2"]))

    def test_an_unfinished_task_beside_a_finished_one_that_names_something_else(self):
        plan = ["[[The Clock#^clock-ledger]]"]
        bell = ["[[The Bell#^clock-bell]]"]
        for done, todo, builds in (("clock-store-r1", ["clock-ledger-r1"], plan), ("clock-ledger-r9", ["clock-ledger-r1"], plan), (None, ["clock-bell-r1", "clock-ledger-r1"], bell)):
            with self.subTest(done=done):
                self.setUp()
                put(self.old, "Specs/The Bell.md", "---\ntype: spec\ntags: [spec]\n---\n\n# The Bell\n\n## It rings\nstate:: planned ^clock-bell\n\n- It shall ring. ^clock-bell-r1\n")
                put(self.old, "Specs/The Clock.md", SPEC.replace("tasks:: [[ledger-t1]] ^clock-ledger", "tasks:: [[ledger-t1]], [[ledger-t3]] ^clock-ledger"))
                got, pile = self.pile(tasks=[task("ledger-t1", "ledger-g1", reqs=[("It posts.", [done] if done else [])], builds=plan), task("ledger-t2", "ledger-g1", "planned", [("More.", todo)], builds),
                                             task("ledger-t3", "ledger-g1", "planned", [("Else.", [])], bell)])
                self.assertIn("ledger-t2", got.requirements["clock-ledger-r1"].get("open") or [])

    def test_a_note_put_away_proves_nothing(self):
        note = conformance("clock-t2", [("clock-t2-r1", "t.py::x", "passing", "abc1234")])
        got, pile = self.pile(tasks=self.BUILT["tasks"], more=[("Conformance/archive/2026/clock-t2.md", note)])
        self.assertEqual(got.requirements["clock-store-r1"]["state"], "not proven")

    def test_a_finished_task_with_no_result(self):
        got, pile = self.pile(tasks=self.BUILT["tasks"])
        self.assertEqual(sorted(pile), ["clock-store-r1", "clock-store-r2"])
        self.assertEqual(pile["clock-store-r1"]["why"], "clock-t2-r1, done there, has no result of it")

    def test_an_older_proof_settles_no_later_failure_of_a_task_merged_into_it(self):
        for orders, want in (([worked("clock-t5", 1, 2), worked("clock-t4", 3, 4)], ("not proven", ["clock-store-r3"])), ([worked("clock-t5", 1, 9), worked("clock-t4", 3, 4)], ("not proven", ["clock-store-r3"])), ([worked("clock-t5", 5, 6), worked("clock-t4", 3, 4)], ("proven", [])), ([], ("not proven", ["clock-store-r3"])),
                             ([worked("clock-t5", 1, 2), worked("clock-t4", 3, 4), dict(worked("clock-t5", 7, 9), status="withdrawn", picked_at=None)], ("not proven", ["clock-store-r3"])),
                             ([worked("clock-t5", 1, 2), worked("clock-t4", 3, 4), dict(worked("clock-t4", 7, 9), status="open", picked_at=None)], ("not proven", ["clock-t4"])),
                             ([worked("clock-t5", 5, 6), worked("clock-t4", 3, 4), dict(worked("clock-t4", 7, 10), kind="built")], ("proven", [])),
                             ([worked("clock-t5", 5, 6), worked("clock-t4", 3, 4), dict(worked("clock-t4", 7, 10), kind="built", status="open")], ("proven", []))):
            for log in (["02-05 merged into [[clock-t5]]"],) + (((),) if orders and "kind" in orders[-1] else ()):
                with self.subTest(orders=orders, log=log):
                    self.setUp()
                    got, pile = self.pile(orders=orders, tasks=self.BUILT["tasks"] + [
                        task(t, "clock-g1", reqs=[("It says so.", ["clock-store-r3"])], log=log if t == "clock-t4" else ()) for t in ("clock-t4", "clock-t5")], more=self.BUILT["more"] + [
                            ("Conformance/%s.md" % t, conformance(t, [(t + "-r1", "t.py::x", r, "")])) for t, r in (("clock-t4", "pending"), ("clock-t5", "passing"))])
                    self.assertEqual((got.requirements["clock-store-r3"]["state"], list(pile)), want)

    def test_whose_proof_is_of_a_built_change_s_new_words(self):
        """The callout's clock-t3 was merged into clock-t9, which built it."""
        nothing = ("not proven", ["clock-store"])
        for log, orders, want in (((), [worked("clock-t5", 1, 2), worked("clock-t9", 3, 4)], nothing), ((), [], nothing), ((), [worked("clock-t5", 5, 6), worked("clock-t9", 3, 4)], ("proven", [])),
                                  ((), [worked("clock-t5", 4, 5), worked("clock-t9", 3, 9)], nothing), (["02-05 merged into [[clock-t9]]"], [worked("clock-t5", 1, 2), worked("clock-t9", 3, 4)], nothing),
                                  (["02-05 merged into [[clock-t9]]"], [], nothing), (["02-05 merged into [[clock-t9]]"], [worked("clock-t5", 4, 5), worked("clock-t9", 3, 9)], nothing)):
            with self.subTest(log=log, orders=orders):
                self.setUp()
                put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace("The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n"
                    "> - The store shall make two commits."))
                got, pile = self.pile(orders=orders, more=self.BUILT["more"] + [("Conformance/clock-t5.md", conformance("clock-t5", [("clock-t5-r1", "t.py::x", "passing", "abc1234")]))], tasks=self.BUILT["tasks"] + [
                    task("clock-t3", "clock-g1", "planned", log=["02-05 merged into [[clock-t9]]"]), task("clock-t5", "clock-g1", reqs=[("Once.", ["clock-store-r1"])], log=log), task("clock-t9", "clock-g1")])
                self.assertEqual((got.requirements["clock-store-r1"]["state"], list(pile)), want)

    def test_a_change_s_builder_that_was_merged_on_and_on(self):
        for third, eighth, fifth, want in (("passing", "failing", None, ("not proven", ["clock-store-r1"])), (None, "passing", None, ("not proven", ["clock-store"])), ("passing", "passing", "failing", ("not proven", ["clock-store-r1"])),
                                           ("passing", None, "failing", ("not proven", ["clock-store-r1"]))):
            with self.subTest(third=third, eighth=eighth, fifth=fifth):
                self.setUp()
                put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace("The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n"
                    "> - The store shall make two commits."))
                got, pile = self.pile(orders=[worked(*x) for x in (("clock-t3", 1, 2), ("clock-t5", 3, 4), ("clock-t8", 5, 6), ("clock-t9", 7, 8))], more=self.BUILT["more"] + [
                    ("Conformance/%s.md" % t, conformance(t, [(t + "-r1", "t.py::x", r, "abc1234")])) for t, r in (("clock-t3", third), ("clock-t5", fifth), ("clock-t8", eighth)) if r], tasks=self.BUILT["tasks"] + [
                    task(t, "clock-g1", reqs=[("Two.", ["clock-store-r1"])], log=["02-05 merged into [[%s]]" % to] if to else ()) for t, to in (
                        ("clock-t3", "clock-t8"), ("clock-t5", None), ("clock-t8", "clock-t9"), ("clock-t9", None))])
                self.assertEqual((got.requirements["clock-store-r1"]["state"], list(pile)), want)

    def test_an_older_proof_of_a_task_that_a_change_s_builder_was_merged_into(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace("The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n"
            "> - The store shall make two commits."))
        for n, orders in enumerate(([("clock-t3", 3, 4), ("clock-t9", 1, 2)], [("clock-t3", 1, 2), ("clock-t9", 10, 20), ("clock-t5", 0, 3)], [("clock-t3", 7, 20), ("clock-t9", 3, 4)])):
            with self.subTest(orders=orders):
                shutil.rmtree(os.path.join(self.old, "Conformance"))
                put(self.old, "Home.md", "# Home %d\n" % n)
                proved = orders[-1][0]
                got, _ = self.pile(orders=[worked(*x) for x in orders], more=self.BUILT["more"] + [("Conformance/%s.md" % proved, conformance(proved, [(proved + "-r1", "t.py::x", "passing", "abc1234")]))],
                                   tasks=self.BUILT["tasks"] + [task(t, "clock-g1", reqs=[("Once.", ["clock-store-r1"])], log=() if t == "clock-t9" else ["02-05 merged into [[clock-t9]]"]) for t in (
                                       "clock-t3", "clock-t5", "clock-t9")])
                self.assertEqual(got.requirements["clock-store-r1"]["state"], "not proven")

    def test_a_proof_from_while_a_change_was_still_being_built(self):
        """clock-t9 went on with it, from 3 to 10; and two merged into each other, with no order, which nobody can date."""
        into = ["02-05 merged into [[clock-t9]]"]
        for third, sixth, ninth, orders in (("done", False, (), [dict(worked("clock-t3", 1, 2), status="withdrawn"), worked("clock-t9", 3, 10), worked("clock-t5", 4, 5)]),
                                            ("planned", True, (), [worked("clock-t6", 1, 2), worked("clock-t9", 3, 10), worked("clock-t5", 4, 5)]),
                                            ("done", False, ["02-05 merged into [[clock-t3]]"], [])):
            for how in ("passing", "failing"):
                with self.subTest(orders=orders, how=how):
                    self.setUp()
                    put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace("The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]%s\n> Changed, clock-store-r1, to read:\n"
                        "> - The store shall make two commits." % (", [[clock-t6]]" if sixth else "")))
                    got, pile = self.pile(orders=orders, more=self.BUILT["more"] + [("Conformance/clock-t5.md", conformance("clock-t5", [("clock-t5-r1", "t.py::x", how, "abc1234")]))], tasks=self.BUILT["tasks"] + [
                        task("clock-t3", "clock-g1", third, log=into), task("clock-t5", "clock-g1", reqs=[("Once.", ["clock-store-r1"])]), task("clock-t6", "clock-g1"), task("clock-t9", "clock-g1", log=ninth)])
                    self.assertEqual((got.requirements["clock-store-r1"]["state"], list(pile)), ("not proven", ["clock-store"]))

    def test_two_built_changes_of_one_requirement_the_last_one_s_words_are_its(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace("The store commits once.", "The store commits once.\n\n" + "\n\n".join(
            "> [!pending] [[%s]]\n> Changed, clock-store-r1, to read:\n> - The store shall make %s commits." % x for x in (("clock-t3", "two"), ("clock-t5", "three")))))
        got, _ = self.pile(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("Two.", ["clock-store-r1"])]), task("clock-t5", "clock-g1")],
                           more=self.BUILT["more"] + [("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::x", "passing", "abc1234")]))])
        self.assertEqual(got.requirements["clock-store-r1"].get("why"), "clock-t5 built a change of it, and nothing proves the new words")

    def test_a_requirement_a_built_change_added_and_what_a_later_task_says_of_it(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace("The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Added, as clock-store-r4:\n"
            "> - The store shall close."))
        tasks = self.BUILT["tasks"] + [task(t, "clock-g1", reqs=[("It closes.", ["clock-store-r4"])]) for t in ("clock-t3", "clock-t5")]
        for third, fifth, want in (("passing", "failing", ("not proven", ["clock-store-r4"])), (None, "passing", ("proven", []))):
            with self.subTest(fifth=fifth):
                shutil.rmtree(os.path.join(self.old, "Conformance"))
                put(self.old, "Home.md", "# Home, %s\n" % fifth)
                got, pile = self.pile(tasks=tasks, orders=[worked("clock-t3", 1, 2), worked("clock-t5", 3, 4)], more=self.BUILT["more"] + [("Conformance/%s.md" % t, conformance(t, [(t + "-r1", "t.py::x", r, "abc1234")])) for t, r in (
                    ("clock-t3", third), ("clock-t5", fifth)) if r])
                self.assertEqual((got.requirements["clock-store-r4"]["state"], list(pile)), want)

    def test_two_built_changes_of_one_section_are_each_proven_by_their_own_tasks(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace("The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n"
            "> - The store shall make two commits.\n\n> [!pending] [[clock-t5]]\n> Changed, clock-store-r2, to read:\n> - The store shall keep two files."))
        got, pile = self.pile(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("Two.", ["clock-store-r1"]), ("Keeps.", ["clock-store-r2"])]), task("clock-t5", "clock-g1")],
                              more=self.BUILT["more"] + [("Conformance/clock-t3.md", conformance("clock-t3", [(r, "t.py::x", "passing", "abc1234") for r in ("clock-t3-r1", "clock-t3-r2")]))])
        self.assertEqual([got.requirements["clock-store-r%d" % n].get("why") for n in (1, 2)], [None, "clock-t5 built a change of it, and nothing proves the new words"])
        self.assertEqual([p["requirements"] for p in pile.values()], [["clock-store-r2"]])

    def test_an_item_gives_each_reason_of_its_requirements(self):
        text = SPEC.replace("state:: built", "state:: pending").replace("The store commits once.", "The store commits once.\n\n> [!pending] change order two-a-day\n"
            "> Changed, clock-store-r2, to read:\n> - The store shall keep two files.")
        put(self.old, "Specs/The Clock.md", text)
        self.older(**self.BUILT)
        put(self.old, "Specs/The Clock.md", text.replace("make one commit", "make two commits"))
        got = self.intake()
        self.assertEqual([(takein.UNBUILT in p["why"], "by hand" in p["why"]) for p in got.pile], [(True, True)])

    def test_what_a_dropped_task_had_proven_is_kept_whenever_its_note_was_written(self):
        self.older(tasks=[dict(t, left={"how": "dropped", "why": "x"}) for t in self.BUILT["tasks"]], more=self.BUILT["more"])
        first = takein.head(self.old)
        put(self.old, "Home.md", "# Later\n")
        git(self.old, "commit", "-qam", "later")
        os.utime(os.path.join(self.old, "Conformance", "clock-t2.md"), (time.time() + 60,) * 2)
        self.assertEqual(takein.Intake(takein.Older(self.old, first)).requirements["clock-store-r1"]["state"], "proven")

    def test_a_dropped_task_changed_no_page(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Removed: clock-store-r2"))
        got, _ = self.pile(tasks=self.BUILT["tasks"] + [dict(task("clock-t3", "clock-g1"), left={"how": "dropped", "why": "x"})], more=self.BUILT["more"])
        self.assertEqual([v["why"] for v in got.vault if "in a callout" in v["why"]], [])

    def test_a_change_that_is_built_and_not_folded_in_yet(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("state:: built · tasks:: [[clock-t2]]", "state:: pending · tasks:: [[clock-t2]], [[clock-t3]]").replace(
            "The store commits once.", "The store commits once.\n\n> [!pending] [[clock-t3]]\n> Changed, clock-store-r1, to read:\n> - When a tick has observations, the "
            "store shall make two commits.\n> Removed: clock-store-r2"))
        third = task("clock-t3", "clock-g1", reqs=[("Two.", ["clock-store-r1"])])
        for state, result, want in (("done", "passing", "proven"), ("done", None, "nothing proves the new words"), ("planned", None, "says otherwise")):
            with self.subTest(state=state, result=result):
                shutil.rmtree(os.path.join(self.old, "Conformance"))
                os.makedirs(os.path.join(self.old, "Conformance"))
                put(self.old, "Home.md", "# Home of %s %s\n" % (state, result))
                more = [("Conformance/clock-t3.md", conformance("clock-t3", [("clock-t3-r1", "t.py::x", result, "abc1234")] if result else []))]
                got, pile = self.pile(tasks=self.BUILT["tasks"] + [dict(third, front=dict(third["front"], state=state))], more=self.BUILT["more"] + more)
                r = got.requirements["clock-store-r1"]
                self.assertIn(want, r.get("why") or r["state"])
                self.assertEqual((r.get("free") or {}).get("changed"), takein.UNBUILT if state == "planned" else None, "beside the task about it too")
                self.assertEqual(list(pile), {"proven": [], "says otherwise": ["clock-t3", "clock-store"]}.get(want, ["clock-store"]))
                self.assertEqual([v["task"] for v in got.vault if "in a callout" in v["why"]], ["clock-t3"] if state == "done" else [])
                self.assertNotIn("waits", got.requirements["clock-store-r2"] if state == "done" else {})

    def test_what_a_goal_signed_off_left_planned(self):
        t = task("ledger-t1", "ledger-g1", "planned", [("It posts.", ["clock-ledger-r1"])], ["[[The Clock#^clock-ledger]]"])
        _, pile = self.pile(goals=[goal("clock-g1", "1"), goal("ledger-g1", "2")], tasks=[t])
        self.assertIn("its goal was signed off without it", pile["ledger-t1"]["why"])

    def test_a_replaced_requirement_and_one_dropped(self):
        got, _ = self.pile(tasks=[task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"])]), task("clock-t5", "clock-g1", reqs=[("Two.", ["clock-store-r1"]), ("Three.", ["clock-gone-r1"])]),
                                  task("clock-t6", "clock-g1", reqs=[("The page reads.", [], ["  check:: vault"])], builds=(), kind="chore")],
                           more=[("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "", "replaced by clock-t5-r1", "")])),
                                 ("Conformance/clock-t6.md", conformance("clock-t6", [("clock-t6-r1", "", "failing", "")])),
                                 ("Conformance/clock-t5.md", conformance("clock-t5", [("clock-t5-r1", "t.py::two", "passing", "abc1234")]))])
        self.assertEqual(got.tags, [("clock-t5-r1", "clock-store-r1")])
        self.assertEqual(got.requirements["clock-store-r1"]["state"], "proven")
        self.assertEqual([(v["id"], v["why"]) for v in got.vault], [("clock-t5-r2", "it names clock-gone-r1, which is on no page of the spec"),
                                                                  ("clock-t6-r1", "the vault's own check proves it, and it was failing")])
        self.assertEqual(got.counts["requirements"], {"there": 5, "stays": 1, "as a record": 2, "to the vault": 2})

    def test_a_goal_left_open_in_a_closed_phase(self):
        _, pile = self.pile(goals=[goal("clock-g1", "1", "working")])
        self.assertEqual(pile["clock-g1"]["kind"], "goal")

    def test_a_thousand_tasks(self):
        tasks = [task("clock-t%d" % n, "clock-g1", "done" if n % 4 else "held", [("One %d." % n, ["clock-store-r%d" % (n % 3 + 1)])]) for n in range(2, 1002)]
        orders = [{"id": "wo-%d" % n, "task": "clock-t%d" % (n % 1000 + 2), "status": "done"} for n in range(1, 3000)]
        self.older(tasks=tasks, orders=orders)
        config, began = self.config(), time.monotonic()
        takein.take(config, self.old)
        self.assertLess(time.monotonic() - began, 12)
        got = takein.read(config.vault_dir)
        self.assertEqual(got["counts"]["tasks"]["there"], 1000)
        self.assertEqual(got["counts"]["orders"], {"there": 2999, "stays": 2999})

    def test_what_is_in_none_stops_it(self):
        self.older(more=[("Board/record/tasks/clock-g1/clock-t9.json", "{")])
        self.assertIn("clock-t9.json cannot be read", " ".join(self.intake().wrong))
        config = self.config()
        at = git(config.vault_dir, "rev-parse", "HEAD")
        with self.assertRaises(takein.Wrong):
            takein.take(config, self.old)
        self.assertEqual(git(config.vault_dir, "rev-parse", "HEAD"), at)

    def test_no_vault_of_a_factory_s(self):
        with self.assertRaisesRegex(takein.Wrong, "no board record"):
            git(self.old, "add", ".")
            git(self.old, "rm", "-q", "--cached", "Board/record/board.json")
            git(self.old, "commit", "-qm", "x")
            takein.Older(self.old)
        with self.assertRaisesRegex(takein.Wrong, "is no vault"):
            takein.Older(self.tmp)


class ReadFromTheNewBoard(Base):
    def said(self, config, *argv):
        out = []
        board.run(list(argv), config, "planner", 5000.0, out=out.append)
        return "\n".join(out)

    def test_what_stayed(self):
        self.older(orders=[{"id": ORDER, "task": "clock-t2", "agent": "store", "status": "done"}], **self.BUILT)
        config = self.config()
        takein.take(config, self.old)
        shutil.rmtree(self.old)
        self.assertIn("tasks: 1 there: 1 stays", self.said(config, "before"))
        got = self.said(config, "before", "clock-t2")
        self.assertIn("The task clock-t2", got)
        self.assertIn("order %s: store, done" % ORDER, got)
        self.assertIn("here it is p1-clock", self.said(config, "before", "clock-g1"))
        self.assertIn('"status": "done"', self.said(config, "before", ORDER))
        self.assertEqual(self.said(config, "before", "Home"), "# Home")
        with self.assertRaisesRegex(board.Refused, "had no nothing"):
            self.said(config, "before", "nothing")

    def test_a_requirement_no_task_lists(self):
        self.older(**self.BUILT)
        config = self.config()
        takein.take(config, self.old)
        got = self.said(config, "show", "clock-store-r1")
        self.assertIn("clock-store-r1 · proven", got)
        self.assertIn("tests: tests/test_store.py::test_one", got)
        self.assertIn("clock-ledger-r1 · not proven: no test", self.said(config, "show", "clock-ledger-r1"))

    def test_one_whose_words_the_spec_changed_since(self):
        self.older(**self.BUILT)
        config = self.config()
        takein.take(config, self.old)
        put(config.vault_dir, "Specs/The Clock.md", SPEC.replace("make one commit", "make two commits"))
        self.assertIn("clock-store-r1 · not proven since the spec changed it", self.said(config, "show", "clock-store-r1"))
        self.assertIn("clock-store-r2", self.said(config, "show", "clock-store-r2"))

    def test_a_page_by_its_title_and_no_agent_s_own(self):
        self.older(more=[("Components/Rules Of Sale.md", "One."), ("A/Twice.md", "x"), ("B/Twice.md", "y"), ("_roots/ledger.md", "its own"), ("key.txt", "z")])
        config = self.config()
        takein.take(config, self.old)
        self.assertEqual(self.said(config, "before", "Rules Of Sale"), "One.")
        self.assertIn("A/Twice.md\nB/Twice.md", self.said(config, "before", "Twice"))
        for name in ("_roots/ledger.md", "ledger", "key.txt"):
            with self.assertRaisesRegex(board.Refused, "had no"):
                self.said(config, "before", name)

    def test_a_factory_with_nothing_taken_in(self):
        self.assertEqual(self.said(self.config(), "before"), "no project was taken in")


if __name__ == "__main__":
    unittest.main()
