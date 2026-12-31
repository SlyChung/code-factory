#!/usr/bin/env python3
"""v19.4 (K4): a merge is an order, through the watcher's own turn().

The merge trigger records the repository and the commit, and nothing else: one file for each repository in the kit's
merges folder (theloop.merges_dir), written whole. It never fails git and never waits, and it types nothing. The kit
makes a merge order on the inspector's list, as it makes a mail order: one for each repository, naming the newest
commit; a merge before the order is picked moves its commit. The inspector records the commit it checked
(`factory board checked <wo> <commit>`) and the kit closes the order; the next one there starts from it. A merge order
is never reported done and never ruled on.

    python3 -m unittest discover -s bin/tests -p 'test_v19_4_merges.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN
CONFIG = ('\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n'
          '\n[board.may]\ntrade = ["pick", "done", "stuck", "ask", "run", "wait", "idle"]\n'
          'inspector = ["rule", "pick", "checked", "stuck", "idle"]\n')


class Merges(Wd.Watched):
    SPACES = {"store": {"room": "builders", "dir": "builders"}, "shelf": {"room": "readers", "dir": "readers"}}

    def setUp(self):
        super().setUp()
        self.write_config(CONFIG)
        self.repos = {}
        for stem in ("builders", "readers"):
            path = os.path.join(self.root, stem)
            self.assertEqual(subprocess.run(["git", "init", "-q", "-b", "main", path], capture_output=True).returncode, 0)
            self.repos[stem] = path
        import fleetkit
        import theloop
        config = self.config()
        with open(os.path.join(KIT, "hooks", "merge_trigger", "hook.sh.in")) as h:
            text = fleetkit.trigger_text(config, h.read(), fleetkit.crew_repositories(config))
        self.hooks = os.path.join(self.root, "githooks")
        os.makedirs(self.hooks)
        for name in ("post-commit", "post-merge"):
            with open(os.path.join(self.hooks, name), "w") as h:
                h.write(text)
            os.chmod(os.path.join(self.hooks, name), 0o755)
        for path in self.repos.values():
            subprocess.run(["git", "-C", path, "config", "core.hooksPath", self.hooks], check=True)
        self.records = theloop.merges_dir(config)
        os.makedirs(self.records, exist_ok=True)

    def commit(self, stem, message="a change"):
        r = subprocess.run(["git", "-C", self.repos[stem], "-c", "user.name=Trade", "-c",
                            "user.email=trade@example.invalid", "commit", "-q", "--allow-empty", "-m", message],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.head(stem), r

    def head(self, stem):
        return subprocess.run(["git", "-C", self.repos[stem], "rev-parse", "HEAD"], capture_output=True,
                              text=True).stdout.strip()

    def merge_orders(self, status=None):
        rec = self.board.load(self.vault)
        return sorted((o for o in rec.orders.values() if o.get("kind") == "merge"
                       and (status is None or o["status"] in status)), key=lambda o: o["id"])

    def inspector(self, *args):
        return self.run_board(*args, where="inspector")


class TheHook(Merges):
    def test_it_records_the_repository_and_the_commit_and_nothing_else(self):
        sha, r = self.commit("builders")
        self.assertEqual((r.stdout, r.stderr), ("", ""))
        names = [n for n in os.listdir(self.records) if not n.startswith(".")]
        self.assertEqual(len(names), 1, names)
        with open(os.path.join(self.records, names[0])) as h:
            self.assertEqual(h.read(), "%s %s\n" % (sha, self.repos["builders"]))

    def test_a_merge_types_nothing(self):
        self.turn(NOW)
        self.commit("builders")
        self.assertEqual([k for k in self.typed_keys() if "merge" in k[1].lower()], [])

    def test_it_exits_0_with_the_kit_s_record_unwritable(self):
        os.rmdir(self.records)
        with open(self.records, "w") as h:            # a file where the folder was: nothing can be written in it
            h.write("")
        sha, r = self.commit("builders")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stderr, "", "the hook says nothing to git")
        self.assertEqual(self.head("builders"), sha)
        self.assertEqual(self.typed_keys(), [])

    def test_another_branch_records_nothing(self):
        self.commit("builders")
        subprocess.run(["git", "-C", self.repos["builders"], "switch", "-q", "-c", "feature"], check=True)
        for n in os.listdir(self.records):
            os.remove(os.path.join(self.records, n))
        self.commit("builders")
        self.assertEqual(os.listdir(self.records), [])


class TheOrder(Merges):
    def test_a_merge_while_the_inspector_works_an_order_types_nothing(self):
        self.commit("builders")
        self.turn(NOW)
        (o,) = self.merge_orders()
        self.assertEqual(self.inspector("pick", o["id"]).returncode, 0)
        self.lane("inspector", state="working", last_call=NOW + MIN)
        before = self.typed_to("inspector")
        self.commit("builders")
        self.commit("readers")
        self.turn(NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.typed_to("inspector"), before, "nothing typed into its session while it works")
        self.assertEqual([x["repo"] for x in self.merge_orders()], [self.repos["builders"], self.repos["readers"]])

    def test_the_inspector_is_told_of_a_merge_order_as_of_any_other(self):
        self.turn(NOW)
        r = self.inspector("idle", "inspector")        # v19.2: told once it listens, of whatever is on its list
        self.assertEqual(r.returncode, 0, r.stderr)
        sha, _ = self.commit("builders")
        for k in range(1, 5):
            self.turn(NOW + k * MIN)
        (o,) = self.merge_orders()
        told = [k for k in self.typed_to("inspector") if o["id"] in k]
        self.assertEqual(len(told), 1, (self.typed_to("inspector"), self.results))
        self.assertIn(self.repos["builders"], told[0])
        lines = self.inspector("jobs", "inspector").stdout
        self.assertIn(o["id"], lines)
        self.assertIn(sha[:12], lines)

    def test_three_merges_in_one_repository_make_one_order_at_the_newest_commit(self):
        for k in range(3):
            self.commit("builders", "change %d" % k)
        self.turn(NOW)
        self.commit("builders", "change 3")
        self.turn(NOW + MIN)
        newest, _ = self.commit("builders", "change 4")
        self.turn(NOW + 2 * MIN)
        (o,) = self.merge_orders()
        self.assertEqual((o["repo"], o["commit"], o["status"], o["agent"]),
                         (self.repos["builders"], newest, "open", "inspector"))
        self.assertIsNone(o.get("from"), "nothing checked there yet")

    def test_a_merge_in_a_second_repository_makes_a_second(self):
        self.commit("builders")
        self.turn(NOW)
        sha, _ = self.commit("readers")
        self.turn(NOW + MIN)
        orders = self.merge_orders()
        self.assertEqual([(o["repo"], o["status"]) for o in orders],
                         [(self.repos["builders"], "open"), (self.repos["readers"], "open")])
        self.assertEqual(orders[1]["commit"], sha)

    def test_the_order_closes_on_the_recorded_commit(self):
        sha, _ = self.commit("builders")
        self.turn(NOW)
        (o,) = self.merge_orders()
        self.assertEqual(self.inspector("pick", o["id"]).returncode, 0)
        later, _ = self.commit("builders")               # a merge after the pick: the picked order keeps its commit
        self.turn(NOW + MIN)
        self.assertEqual(self.merge_orders()[0]["commit"], sha)
        r = self.inspector("checked", o["id"], later)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(sha, r.stderr)
        r = self.inspector("checked", o["id"], sha)
        self.assertEqual(r.returncode, 0, r.stderr)
        done = self.board.load(self.vault).orders[o["id"]]
        self.assertEqual((done["status"], done["checked"]), ("done", sha))
        self.turn(NOW + 2 * MIN)
        new = self.merge_orders(status=("open",))
        self.assertEqual([(x["commit"], x["from"]) for x in new], [(later, sha)], "the next starts from it")

    def test_a_commit_already_checked_makes_no_order(self):
        sha, _ = self.commit("builders")
        self.turn(NOW)
        (o,) = self.merge_orders()
        self.inspector("pick", o["id"])
        self.assertEqual(self.inspector("checked", o["id"], sha).returncode, 0)
        for k in range(1, 4):
            self.turn(NOW + k * MIN)
        self.assertEqual([x["id"] for x in self.merge_orders()], [o["id"]])

    def test_it_is_never_reported_done_or_ruled_on(self):
        sha, _ = self.commit("builders")
        self.turn(NOW)
        (o,) = self.merge_orders()
        self.inspector("pick", o["id"])
        r = self.inspector("done", o["id"], "--commit", sha[:12], "--test", "t2-r1=test_one")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("checked", r.stderr)
        r = self.inspector("rule", o["id"], "confirm")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(self.board.load(self.vault).orders[o["id"]]["status"], "picked")

    def test_only_the_inspector_records_a_check(self):
        sha, _ = self.commit("builders")
        self.turn(NOW)
        (o,) = self.merge_orders()
        self.inspector("pick", o["id"])
        r = self.run_board("checked", o["id"], sha, where="builders")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(self.board.load(self.vault).orders[o["id"]]["status"], "picked")

    def test_a_record_for_no_crew_repository_makes_no_order(self):
        for name, text in (("forged", "%s %s\n" % ("a" * 40, os.path.join(self.root, "vault"))),
                           ("garbled", "not a commit\n"), ("empty", "")):
            with open(os.path.join(self.records, name), "w") as h:
                h.write(text)
        self.turn(NOW)
        self.assertEqual(self.merge_orders(), [])



class Review46(Merges):
    """The review of #46: a verdict a trade's session waits for ranks above an open merge order on the inspector's list
    (finding 6, the owner's ruling); a merge order picked after the pass read the record is skipped, not raised
    (finding 8)."""

    def test_a_verdict_ranks_above_an_open_merge_order(self):
        self.turn(NOW)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.commit("builders")
        self.turn(NOW + MIN)
        lines = self.inspector("jobs", "inspector").stdout.strip().splitlines()
        self.assertEqual(len(lines), 2, lines)
        self.assertIn(self.wo, lines[0])
        self.assertIn("merge of", lines[1])

    def test_a_picked_merge_order_still_ranks_first(self):
        self.commit("builders")
        self.turn(NOW)
        (o,) = self.merge_orders()
        self.assertEqual(self.inspector("pick", o["id"]).returncode, 0)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        lines = self.inspector("jobs", "inspector").stdout.strip().splitlines()
        self.assertIn(o["id"], lines[0])

    def test_a_merge_order_picked_after_the_pass_read_the_record_is_left_alone(self):
        import theloop
        a, _ = self.commit("builders")
        self.turn(NOW)
        (o,) = self.merge_orders()
        stale = self.board.load(self.vault)                 # the pass's read, before the inspector picks
        self.assertEqual(self.inspector("pick", o["id"]).returncode, 0)
        self.commit("builders")
        self.assertEqual(theloop.merge_orders(self.config(), stale, NOW + MIN), [])
        self.assertEqual(self.board.load(self.vault).orders[o["id"]]["commit"], a)
        self.turn(NOW + 2 * MIN)                            # the passes after it still run
        self.assertEqual(self.board.load(self.vault).orders[o["id"]]["status"], "picked")


class Review46b(Merges):
    """The second review of #46 (1): the order the loop types is the top of the list, in rank, not the lowest number;
    and the inspector's line says to rule on a reported order first."""

    def told_with_both(self):
        self.lane("inspector", "working", last_call=NOW)
        self.commit("builders")
        self.turn(NOW)                                         # the merge order, numbered first (inspector busy)
        (m,) = self.merge_orders()
        number = self.converted(7, "builders", "code done")   # a code order reported done, numbered after it
        self.lane("inspector", "idle", last_call=NOW + MIN)
        for t in (2, 8, 14, 20):
            self.turn(NOW + t * MIN)
        return m, number, " ".join(self.typed_to("inspector"))

    def test_a_waiting_verdict_is_told_before_a_lower_numbered_merge(self):
        m, number, told = self.told_with_both()
        self.assertIn(number, self.inspector("jobs", "inspector").stdout.strip().splitlines()[0])
        self.assertNotIn("%s is open" % m["id"], told)
        self.assertIn("%s is reported" % number, told)

    def test_a_merge_order_open_past_stall_hours_is_named_on_health(self):
        import floor
        self.lane("inspector", "working", last_call=NOW)
        self.commit("builders")
        self.turn(NOW)
        (m,) = self.merge_orders()
        later = NOW + self.config().floor["stall_hours"] * 3600 + MIN
        self.lane("inspector", "working", last_call=later)
        self.turn(later)
        said = [f["what"] for f in floor.findings(self.config()) if m["id"] in str(f.get("what"))]
        self.assertEqual(len(said), 1, floor.findings(self.config()))
        self.assertIn("merge", said[0])
        self.assertEqual(self.inspector("pick", m["id"]).returncode, 0)
        self.turn(later + MIN)
        floor.clear_findings(self.config(), later + MIN)    # the end of the floor's pass (the fixture's floor is off)
        self.assertEqual([f for f in floor.findings(self.config()) if m["id"] in str(f.get("what"))], [])

    def test_the_inspector_s_lines_say_rule_first(self):
        import theloop
        self.assertIn("rule on it first", theloop.START_INSPECTOR_LINE)
        self.assertIn("rule on it first", theloop.OPEN_INSPECTOR_LINE)


if __name__ == "__main__":
    unittest.main()
