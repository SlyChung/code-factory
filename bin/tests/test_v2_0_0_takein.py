"""v2.0.0 (part 6, K3): a project under way taken in from an older factory's vault and board (bin/takein.py). Everything here is invented."""
import contextlib
import io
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
        self.older(**self.BUILT)
        put(self.old, "Decisions/D-0003 Bells.md", "---\ntype: decision\nby: vault\nby_default: true\nprovisional: true\nconfirm_by: design\n"
            "made: 2026-01-02T10:00\ntags: [decision]\n---\n\n# D-0003 Bells\n")
        put(self.old, "Questions/How Many Bells.md", "---\ntype: question\nkind: design\ntags: [question]\n---\n\n# How Many Bells\n\n"
            "default:: one\nundo:: nothing\nsettled:: [[D-0003 Bells]]\n")
        config = self.config()
        takein.take(config, self.old)
        self.assertTrue(os.path.exists(os.path.join(config.vault_dir, "Questions/clock-g1/How Many Beats.md")))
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
        item["body"][1]["requirements"][0]["lines"] = ["  check:: vault"]
        put(self.old, "Board/record/goals/ledger-g1.json", item)
        git(self.old, "commit", "-qam", "x")
        config = self.config("[spaces.store]\nroom = \"shop\"\ntest = \"x\"\n")
        takein.take(config, self.old)
        rec = board.load(config.vault_dir)
        self.assertEqual(board.requirements(rec.goals["p2-ledger"])[0]["lines"], ["  check:: vault"])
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

    def test_a_section_half_built(self):
        put(self.old, "Specs/The Clock.md", SPEC.replace("tasks:: [[ledger-t1]] ^clock-ledger", "tasks:: [[ledger-t1]], [[ledger-t2]] ^clock-ledger"))
        plan = ["[[The Clock#^clock-ledger]]"]
        got, pile = self.pile(tasks=[task("ledger-t1", "ledger-g1", reqs=[("It posts.", ["clock-ledger-r1"])], builds=plan), task("ledger-t2", "ledger-g1", "planned", [("More.", [])], plan)])
        self.assertEqual((pile, [v for v in got.vault if "still reads planned" in v["why"]]), ({}, []))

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
        g["body"][1]["requirements"] += [{"raw": ""}, {"raw": "setup::"}, {"raw": "- owner: the key is made"}, {"raw": "Some prose."}]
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
        changed = {r: s.how for r, s in got.spec.items() if s.how}
        self.assertEqual(changed, {"clock-store-r1": "changed", "clock-store-r2": "removed"})
        self.assertEqual({got.requirements[r]["state"] for r in changed}, {"not proven"})
        self.assertEqual(pile["clock-store"]["requirements"], ["clock-store-r1", "clock-store-r2"])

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


class TheSuites(Base):
    TESTS = ("import pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_one():\n    pass\n@pytest.mark.req('clock-store-r3')\ndef test_full():\n    assert %s\n"
             "def test_untagged():\n    assert %s\n")

    def repo(self, at, files):
        os.makedirs(at)
        git(at, "init", "-q", "-b", "main")
        for rel, text in files.items():
            put(at, rel, text)
        git(at, "add", ".")
        git(at, "commit", "-qm", "x")
        return at

    def ran(self, full="True", untagged="True", command="%s -m pytest -q" % sys.executable, tasks=(), body=None):
        self.older(tasks=self.BUILT["tasks"] + list(tasks), more=self.BUILT["more"])
        repo = os.path.join(self.root, "shop", "store")
        os.makedirs(repo)
        git(repo, "init", "-q", "-b", "main")
        put(repo, "test_store.py", body or self.TESTS % (full, untagged))
        put(repo, "pytest.ini", "[pytest]\nmarkers =\n    req: x\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "x")
        config = self.config('[spaces.store]\nroom = "shop"\n' + ("test = '%s'\n" % command if command else ""))
        takein.take(config, self.old)
        said = takein.suites(config)
        got = takein.read(config.vault_dir)
        self.assertEqual(git(config.vault_dir, "status", "--porcelain"), "")
        return config, said, got

    @classmethod
    def setUpClass(cls):
        try:
            import pytest  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("pytest is not importable")

    def test_what_passes_with_a_proving_tag_is_proven_here(self):
        config, said, got = self.ran()
        self.assertEqual({r: x["state"] for r, x in got["requirements"].items()}, {
            "clock-store-r1": "proven", "clock-store-r2": "proven", "clock-store-r3": "proven", "clock-ledger-r1": "not proven", "p1-clock-r1": "not proven"})
        self.assertEqual(got["requirements"]["clock-store-r3"]["here"], ["store: test_store.py::test_full"])
        self.assertIn("store: 3 passed, 0 failed", said[0])
        self.assertEqual(got["pile"], [])
        with mock.patch.object(takein, "run_suite", side_effect=AssertionError("once")):
            self.assertEqual(takein.suites(config), said)

    def test_two_spaces_one_of_which_does_not_run(self):
        self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"]), ("Two.", ["clock-store-r2"])])], more=[
            ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r%d" % n, "t.py::x", "passing", "abc1234") for n in (1, 2)]))])
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n[spaces.ledger]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        ran = {"store": {"commit": "a", "exit": 0, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "passed"}}},
               "ledger": {"commit": "b", "exit": 2, "said": "no", "tests": {}}}
        takein.suites(config, run=lambda c, name, s: ran[name])
        self.assertEqual([(p["id"], p["requirements"]) for p in takein.read(config.vault_dir)["pile"]], [("suite of ledger", ["clock-store-r2"])])

    def test_one_of_its_tests_passed_and_the_run_broke_off(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        with mock.patch.object(takein, "_tags", lambda c, only=None: {"clock-t2-r1": ["t.py::a", "t.py::b"]}):
            takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": None, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "passed"}}})
        got = takein.read(config.vault_dir)
        self.assertEqual(got["requirements"]["clock-store-r1"]["why"], "not every test of it was run")
        self.assertEqual([p["requirements"] for p in got["pile"]], [["clock-store-r1", "clock-store-r2"]])

    def test_a_test_the_command_leaves_out_and_a_command_with_an_exit_of_its_own(self):
        body = ("import pytest\n@pytest.mark.req('clock-t2-r1')\n@pytest.mark.parametrize('n', [1, 2])\ndef test_one(n): pass\ndef test_untagged(): assert 0\n%s"
                "class TestTwo:\n    @pytest.mark.slow\n    @pytest.mark.req('clock-t2-r1')\n    def test_two(self): pass\n")
        py = "%s -m pytest -q" % sys.executable
        for command, proven in (("%s; exit 2" % py, True), ("%s -x" % py, False), ("%s -m 'not slow'" % py, False)):
            with self.subTest(command=command):
                self.setUp()
                _, _, got = self.ran(command=command.replace("'", '"'), body=body % "")
                self.assertEqual(got["requirements"]["clock-store-r1"]["state"], "proven" if proven else "not proven")
                self.assertEqual("clock-store-r1" in [r for p in got["pile"] if p["kind"] == "suite" for r in p["requirements"]], not proven)
                self.assertTrue(takein.told(got["suites"]["store"]))

    def test_a_root_above_the_space_and_a_test_written_in_another_file(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q tests"\n' % sys.executable)
        at = self.repo(os.path.join(self.root, "shop", "store"), {
            "tests/test_a.py": "import pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_x(): pass\n",
            "tests/cases.py": "import pytest\nclass StoreCases:\n    @pytest.mark.req('clock-t2-r1')\n    def test_y(self): pass\n",
            "tests/test_disk.py": "from cases import StoreCases\nclass TestDisk(StoreCases): pass\n"})
        put(os.path.dirname(at), "pytest.ini", "[pytest]\nmarkers =\n    req: x\n")
        takein.take(config, self.old)
        takein.suites(config)
        got = takein.read(config.vault_dir)
        self.assertEqual(sorted(got["suites"]["store"]["tests"]), ["tests/test_a.py::test_x", "tests/test_disk.py::TestDisk::test_y"])
        self.assertEqual((got["requirements"]["clock-store-r1"]["state"], got["pile"]), ("proven", []))

    def test_one_stopped_at_its_limit_with_some_done(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": None, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "passed"}}})
        self.assertIn("stopped at its time limit, 1 tests done", takein.read(config.vault_dir)["pile"][0]["why"])

    def test_a_test_in_two_files_and_a_test_that_starts_pytest(self):
        """A worker's file has the tags, the controller's none; a pytest that a test starts is no part of the suite."""
        self.older()
        config, store = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n'), os.path.join(self.root, "shop", "store")
        rows = [(1, "", "a", [], "failed"), (2, "/x", "a", ["b"], "passed"), (3, "", "a", ["a"], "failed"), (3, "", "c", [], "passed")]
        lines = "".join("echo '%s' >> $FACTORY_OUTCOMES.%d; " % (json.dumps({"root": store + at, "test": "t.py::" + t, "tags": tags, "how": how}), n)
                        for n, at, t, tags, how in rows) + "echo '{\"root\": ' >> $FACTORY_OUTCOMES.3"
        self.repo(store, {"x": "x"})
        config.spaces["store"]["test"] = lines
        got = takein.run_suite(config, "store", config.spaces["store"])
        self.assertEqual(got["tests"], {"t.py::a": {"tags": ["a"], "how": "failed"}, "t.py::c": {"tags": [], "how": "passed"}, "x/t.py::a": {"tags": ["b"], "how": "passed"}})
        inner = os.path.join(self.root, "shop", "inner")
        self.repo(inner, {"test_outer.py": "import os, subprocess, sys\nENV = dict(os.environ)\ndef test_outer(tmp_path):\n    p = tmp_path / 'test_in.py'\n    p.write_text('def test_bad(): assert False')\n"
            "    r = subprocess.run([sys.executable, '-m', 'pytest', str(p)], env=ENV)\n"
            "    assert r.returncode == 1\n"})
        got = takein.run_suite(config, "store", dict(config.spaces["store"], dir=inner, test="%s -m pytest -q test_outer.py" % sys.executable))
        self.assertEqual(got["tests"], {"test_outer.py::test_outer": {"tags": [], "how": "passed"}})

    def test_what_fails_joins_the_planner_s_list(self):
        _, said, got = self.ran("False", "False")
        self.assertEqual(got["requirements"]["clock-store-r3"]["why"], "a test of it fails here")
        self.assertEqual([(p["id"], p["kind"]) for p in got["pile"]], [("suite of store", "suite"), ("clock-store-r3", "requirement")])

    def test_a_task_that_says_otherwise_keeps_it_not_proven(self):
        _, _, got = self.ran(tasks=[task("ledger-t2", "ledger-g1", "planned", [("It mends.", ["clock-store-r1"])])])
        self.assertEqual((got["requirements"]["clock-store-r1"]["state"], got["requirements"]["clock-store-r1"]["open"]), ("not proven", ["ledger-t2"]))
        self.assertTrue(got["requirements"]["clock-store-r1"]["here"])

    def test_a_suite_that_does_not_run_is_one_thing_to_sort(self):
        _, said, got = self.ran(body="import nothing_of_that_name\n")
        self.assertEqual([p["id"] for p in got["pile"]], ["suite of store"])
        self.assertIn("did not run", got["pile"][0]["why"])
        self.assertEqual(got["requirements"]["clock-store-r1"]["state"], "not proven")

    def test_a_command_with_a_path_of_its_own_and_one_that_fails_past_its_tests(self):
        _, said, got = self.ran(command="PYTHONPATH=src:lib %s -m pytest -q; exit 7" % sys.executable)
        self.assertIn("store: 3 passed, 0 failed", said[0])
        self.assertEqual([p["id"] for p in got["pile"]], ["suite of store"])
        self.assertIn("ends with exit 7", got["pile"][0]["why"])

    def test_no_space_at_all(self):
        self.older(**self.BUILT)
        config = self.config()
        takein.take(config, self.old)
        self.assertIn("0 of", takein.suites(config)[0])

    def test_a_run_that_crashed_past_a_failure_and_a_test_that_waits_for_the_owner(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        with mock.patch.object(takein, "_tags", lambda c, only=None: {"clock-t2-r1": ["t.py::a", "t.py::b"]}):
            takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 139, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "failed"}}})
        self.assertIn("ends with exit 139", takein.read(config.vault_dir)["pile"][0]["why"])
        shutil.rmtree(self.root)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        with mock.patch.object(takein, "_tags", lambda c, only=None: {"clock-t2-r1": ["t"]}):
            takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 0, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "skipped"}}})
        self.assertEqual({(p["kind"], p["why"]) for p in takein.read(config.vault_dir)["pile"]}, {("requirement", "a test of it waits for the owner's run, or is skipped")})

    def test_one_held_is_run_once_it_is_mended(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        said = takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": None, "said": "", "tests": {}, "held": "its folder is on wip"})
        self.assertIn("mended, `factory step suites` runs it", said[0])
        self.assertEqual(takein.read(config.vault_dir)["requirements"]["clock-store-r1"]["state"], "not proven")
        takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 0, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "passed"}}})
        got = takein.read(config.vault_dir)
        self.assertEqual((got["requirements"]["clock-store-r1"]["state"], got["pile"]), ("proven", []))

    def test_a_folder_that_is_not_its_branch_as_committed(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "touch ran"\n')
        at = self.repo(os.path.join(self.root, "shop", "store"), {"x": "x"})
        put(at, "CLAUDE.md", "Our own.\n")
        git(at, "add", "CLAUDE.md")
        git(at, "commit", "-qm", "its page")
        store = config.spaces["store"]
        put(at, "CLAUDE.md", "@/kit/rules.md\n\nOur own.\n")
        put(at, ".claude/x.py", "")
        put(at, ".claude/settings.json", "{}")
        git(at, "add", "-f", ".claude/settings.json")
        git(at, "commit", "-qm", "its settings", "--", ".claude/settings.json")
        put(at, ".claude/settings.json", "{1}")
        put(at, "notes.txt", "")
        self.assertIsNone(takein.not_its_branch(store), "the kit's own line on top")
        git(at, "mv", "CLAUDE.md", "AGENTS.md")
        put(at, "AGENTS.md", "Our own.\n")
        os.symlink("AGENTS.md", os.path.join(at, "CLAUDE.md"))
        git(at, "add", "CLAUDE.md", "AGENTS.md")
        git(at, "commit", "-qm", "a link")
        put(at, "AGENTS.md", "@/kit/rules.md\n\nOur own.\n")
        self.assertIsNone(takein.not_its_branch(store))
        put(at, "test_new.py", "")
        self.assertIn("code in no commit: test_new.py", takein.not_its_branch(store))
        put(at, "AGENTS.md", "Another's.\n")
        self.assertIn("changes in no commit: AGENTS.md", takein.not_its_branch(store))
        put(at, "x", "y")
        self.assertIn("changes in no commit", takein.run_suite(config, "store", store)["held"])
        git(at, "checkout", "-qb", "wip")
        self.assertIn("is on wip, not on its branch main", takein.run_suite(config, "store", config.spaces["store"])["held"])
        self.assertFalse(os.path.exists(os.path.join(at, "ran")))
        takein.take(config, self.old)
        takein.suites(config)
        self.assertIn("was not run: its folder is on wip", takein.read(config.vault_dir)["pile"][0]["why"])

    def test_what_a_stopped_run_had_done(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q"\n' % sys.executable)
        self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": "import time\ndef test_a(): pass\ndef test_b(): time.sleep(600)\n"})
        got = takein.run_suite(config, "store", config.spaces["store"], seconds=5)
        self.assertEqual((got["exit"], got["tests"]), (None, {"test_x.py::test_a": {"tags": [], "how": "passed"}}))

    def test_a_command_with_options_and_plugins_of_its_own(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "PYTEST_ADDOPTS=-q PYTEST_PLUGINS=mine PYTHONPATH=. %s -m pytest"\n' % sys.executable)
        self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": "def test_a(there): assert there\n",
                                                             "mine.py": "import pytest\n@pytest.fixture\ndef there(): return 1\n"})
        self.assertEqual(list(takein.run_suite(config, "store", config.spaces["store"])["tests"]), ["test_x.py::test_a"])

    def test_a_path_set_where_the_kit_cannot_reach(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "sh run.sh"\n')
        at = self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": "def test_a(): pass\n", "run.sh": "PYTHONPATH=src %s -m pytest -q\n" % sys.executable})
        self.assertEqual(list(takein.run_suite(config, "store", config.spaces["store"])["tests"]), ["test_x.py::test_a"])
        put(at, "run.sh", "PYTHONNOUSERSITE=1 PYTHONPATH=src %s -m pytest -q\n" % sys.executable)
        git(at, "commit", "-qam", "x")
        got = takein.run_suite(config, "store", config.spaces["store"])
        self.assertEqual((got["tests"], got["exit"], got["blind"]), ({}, 0, True))

    def test_what_a_suite_leaves_running_and_the_plugins_of_its_own_tests(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "sleep 600 & echo $! > pid; PYTEST_PLUGINS=mine PYTHONPATH=. %s -m pytest -q"\n' % sys.executable)
        at = self.repo(os.path.join(self.root, "shop", "store"), {
            "mine.py": "import pytest\n@pytest.fixture\ndef there(): return 1\n",
            "test_x.py": "import subprocess, sys\ndef test_a(tmp_path):\n    p = tmp_path / 'test_in.py'\n    p.write_text('def test_in(there): pass')\n"
                         "    assert subprocess.run([sys.executable, '-m', 'pytest', str(p)]).returncode == 0\n"})
        self.assertEqual(takein.run_suite(config, "store", config.spaces["store"])["tests"]["test_x.py::test_a"]["how"], "passed")
        with open(os.path.join(at, "pid")) as h:
            pid = h.read().strip()
        with contextlib.suppress(FileNotFoundError), open("/proc/%s/stat" % pid) as h:
            self.assertEqual(h.read().split()[2], "Z", "it is over")

    def test_a_suite_that_breaks_off_is_one_thing(self):
        for code, tagged, n in ((139, [], 1), (1, ["clock-t2-r2"], 1), (1, [], 2)):
            with self.subTest(code=code, tagged=tagged):
                shutil.rmtree(self.root, ignore_errors=True)
                if not os.path.exists(os.path.join(self.old, "Board/record/tasks")):
                    self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"]), ("Two.", ["clock-store-r2"])])], more=[
                        ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r%d" % i, "t.py::x", "passing", "abc1234") for i in (1, 2)]))])
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
                takein.take(config, self.old)
                with mock.patch.object(takein, "_tags", lambda c, only=None: {t: ["t.py::a"] for t in tagged}):
                    takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": code, "said": "", "tests": {
                        "t": {"tags": ["clock-t2-r1"], "how": "passed"}, "u": {"tags": [], "how": "failed"}}})
                pile = takein.read(config.vault_dir)["pile"]
                self.assertEqual(len(pile), n, pile)
                self.assertEqual(pile[-1]["requirements"], ["clock-store-r2"])

    def test_a_room_s_environment_is_made_its_own_as_factory_up_does(self):
        conda = os.path.join(self.tmp, "conda")
        put(conda, "etc/profile.d/conda.sh", 'conda() { [ "$1" = activate ] && export ROOM_ENV="$2"; }\n')
        put(conda, "bin/conda", "#!/bin/sh\necho %s\n" % conda)
        os.chmod(os.path.join(conda, "bin", "conda"), 0o755)
        with mock.patch.dict(os.environ, PATH=os.path.join(conda, "bin") + os.pathsep + os.environ["PATH"]):
            said = takein.activation("shop-env")
        self.assertEqual(subprocess.run(["bash", "-c", takein.command("echo $ROOM_ENV", said)], capture_output=True, text=True).stdout, "shop-env\n")
        self.assertEqual(takein.activation(None), "")

    def test_a_halt_ends_the_one_that_runs(self):
        import restarts
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "sleep 600"\n')
        self.repo(os.path.join(self.root, "shop", "store"), {"x": "x"})
        began = time.monotonic()
        with mock.patch.object(takein, "LOOK", 0.2), mock.patch.object(restarts, "no_start", lambda c: "the factory is halted"):
            with self.assertRaisesRegex(takein.Wrong, "store was stopped"):
                takein.run_suite(config, "store", config.spaces["store"])
        self.assertLess(time.monotonic() - began, 20)

    def test_a_halt_ends_them(self):
        import restarts
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n[spaces.ledger]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        ran = []
        with mock.patch.object(restarts, "no_start", lambda c: "the factory is halted" if ran else None), self.assertRaisesRegex(takein.Wrong, "halted.*from store"):
            takein.suites(config, run=lambda c, name, s: ran.append(name) or {"commit": "a", "exit": 0, "said": "", "tests": {}})
        self.assertEqual((ran, list(takein.read(config.vault_dir)["suites"])), (["ledger"], ["ledger"]))

    def test_what_the_vault_s_check_proved_and_what_was_failing(self):
        for passes in (False, True):
            with self.subTest(passes=passes):
                shutil.rmtree(self.root, ignore_errors=True)
                if not passes:
                    self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"]), ("Two.", ["clock-store-r2"], ["  check:: vault"])])], more=[
                        ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "t.py::x", "failing", "abc1234"), ("clock-t2-r2", "", "passing", "abc1234")]))])
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
                takein.take(config, self.old)
                self.assertEqual([p["id"] for p in takein.read(config.vault_dir)["pile"]], ["clock-store-r1"])
                takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 0, "said": "", "tests": {
                    "t": {"tags": ["clock-t2-r1"] if passes else [], "how": "passed"}}})
                got = takein.read(config.vault_dir)
                self.assertEqual(got["requirements"]["clock-store-r2"]["state"], "proven")
                self.assertEqual([p["id"] for p in got["pile"]], [] if passes else ["clock-store-r1"])

    def test_no_test_command(self):
        _, said, got = self.ran(command=None)
        self.assertIn("no test command", said[0])
        self.assertEqual([p["id"] for p in got["pile"]], ["suite of store"])

    def test_one_that_does_not_end(self):
        self.older()
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "sleep 600 & sleep 600"\n')
        self.repo(os.path.join(self.root, "shop", "store"), {"x": "x"})
        began = time.monotonic()
        got = takein.run_suite(config, "store", config.spaces["store"], seconds=1)
        self.assertLess(time.monotonic() - began, 20)
        self.assertIsNone(got["exit"])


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
