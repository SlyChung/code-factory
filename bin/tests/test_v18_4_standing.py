#!/usr/bin/env python3
"""v18.4 (K1, with the addendum's A1-A3): standing approvals, started from what the owner already approved.

  A1  candidates  `factory standing candidates` reads the handled requests the owner approved himself that ran clean,
                  as his own user, with no sudo (a run by standing approval or a rerun window is never evidence), groups
                  them by shape (the same program and options, only arguments differing) and offers each shape seen
                  runs.suggest_min times or more: its fixed text, a blank where the runs differed with the values seen
                  as a list, how often it ran clean, failed and was denied, the first and last date, who filed it. A
                  shape ever denied is not offered; one that failed more than it ran clean is listed last, marked. It
                  approves nothing and leaves nothing behind.
  K1  templates   the owner approves a candidate (`factory standing approve C-n`), naming each blank's kind, a path's
                  roots, the agents it serves and its cap. A request by template names it and gives its values, no
                  block: the kit builds the block, each value checked and quoted, the folder and the user the
                  template's. It runs at the watcher's pass, in the queue's order, after: honoured; the letter says
                  "ran by standing approval". The first non-zero exit suspends the template; runs.standing = false
                  turns every one off. Templates live in <queue>/standing/, where no agent writes.
  A2  caps        each template's own cap, runs.standing_per_day when approved without a number, none at all if the
                  owner says so; Health has a line past runs.standing_watch runs in a day.
  A3  boundary    a blank has a kind: path, name or choice; there is no free-text blank. A path is resolved, links
                  followed, and judged: inside the template's roots and allowed by the read hook for that requester,
                  and for every requester never a transcript, a never-served name, an owner file, another agent's
                  handoff note or mailbox. The fixed text is judged the same way at approval. A blank the kit cannot
                  place (inside quoted text, a `sh -c` string, a query) is not approved. A template serves the agents
                  it names.

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_standing.py'
"""
import glob
import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402


class Standing(T.Console):
    def setUp(self):
        super().setUp()
        sys.path[:0] = [p for p in (T.BIN, os.path.join(T.KIT, "hooks")) if p not in sys.path]
        for key, value in self.env().items():
            if os.environ.get(key) != value:
                if key in os.environ:
                    self.addCleanup(os.environ.__setitem__, key, os.environ[key])
                else:
                    self.addCleanup(os.environ.pop, key, None)
                os.environ[key] = value
        import fleetlib
        fleetlib._CONFIG = None
        self.addCleanup(setattr, fleetlib, "_CONFIG", None)
        self.handled = self.P("correspondence/runs/handled")
        os.makedirs(self.handled, exist_ok=True)
        self.n = 0
        for name in ("a.txt", "b.txt", "c.txt"):
            open(self.P("builders/" + name), "w").close()

    def settings(self, text):
        with open(self.toml, "a") as h:
            h.write("\n[runs]\n" + text)
        import fleetlib
        fleetlib._CONFIG = None

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def ran(self, block, verdict="ran, exit 0", by="owner", sender="builders", user=None, day="2026-10-2%d"):
        """A handled request with its verdict, as the console leaves them."""
        self.n += 1
        rid = "%s-%s-clock-t2-%s-step-%d" % (day % (self.n % 9), sender, T.WO, self.n)
        with open(os.path.join(self.handled, rid + ".md"), "w") as h:
            h.write(T.request(cwd=self.P("builders"), user=user or self.user, block=block, sender=sender))
        with open(os.path.join(self.handled, rid + ".verdict.md"), "w") as h:
            h.write("**Verdict:** %s\n**When:** 2026-10-2%dT10:00:00Z\n**By:** %s\n**Fingerprint:** -\n"
                    % (verdict, self.n % 9, by))
        return rid

    def candidates(self):
        import standing
        return standing.candidates(self.config())

    def approve(self, cid="C-1", **kw):
        import standing
        return standing.approve(self.config(), cid, **kw)

    def by_template(self, template, values, sender="builders", extra="", slug="by-template"):
        lines = ["---", "task: clock-t2", "wo: %d" % T.ORDER, "from: %s" % sender, "purpose: the same look again",
                 "batch: fix", "template: %s" % template] + ["value.%s: %s" % kv for kv in values.items()]
        text = "\n".join(lines) + "\n" + extra + "---\n"
        return self.file(text, sender=sender, slug=slug)

    def parse(self, rid, path):
        import fleetruns
        with open(path, "rb") as h:
            raw = h.read()
        return fleetruns.parse_bytes(self.config(), os.path.basename(path), raw, writing=True)

    def refused(self, rid, path, *needles):
        import fleetruns
        with self.assertRaises(fleetruns.Invalid) as got:
            self.parse(rid, path)
        text = "%s %s" % (got.exception, got.exception.fix)
        for n in needles:
            self.assertIn(n, text)
        return text

    def unasked(self, now=None):
        import standing
        return dict(standing.unasked_pass(self.config(), now or time.time()))

    def handled_now(self, rid):
        return os.path.exists(os.path.join(self.handled, rid + ".md"))

    def looks(self, n=3, sender="builders"):
        for name in ("a.txt", "b.txt", "c.txt")[:n]:
            self.ran("ls %s\n" % name, sender=sender)


# ------------------------------------------------------------------ A1: candidates from the owner's own approvals
class Candidates(Standing):
    def test_three_clean_runs_of_one_shape_are_offered_with_their_values_as_a_list(self):
        self.looks(3)
        got = self.candidates()
        self.assertEqual(len(got), 1, got)
        c = got[0]
        self.assertEqual((c["id"], c["block"]), ("C-1", "ls {{b1}}"))
        self.assertEqual(c["blanks"], {"b1": ["a.txt", "b.txt", "c.txt"]})
        self.assertEqual((c["clean"], c["failed"], c["denied"]), (3, 0, 0))
        self.assertEqual(c["agents"], ["builders"])
        self.assertTrue(c["first"] <= c["last"])

    def test_two_are_not(self):
        self.looks(2)
        self.assertEqual(self.candidates(), [])

    def test_a_shape_ever_denied_is_not(self):
        self.looks(3)
        self.ran("ls c.txt\n", verdict="denied: not this one")
        self.assertEqual(self.candidates(), [])

    def test_a_standing_run_is_never_evidence(self):
        self.looks(2)
        self.ran("ls c.txt\n", by="standing approval ls-1")
        self.ran("ls c.txt\n", by="rerun window W-1")
        self.assertEqual(self.candidates(), [])

    def test_another_user_or_sudo_is_never_evidence(self):
        self.looks(2)
        self.ran("ls c.txt\n", user="someone-else")
        self.ran("sudo ls c.txt\n")
        self.assertEqual(self.candidates(), [])

    def test_one_that_failed_more_than_it_ran_clean_is_last_and_marked(self):
        self.looks(3)
        for n in range(3):
            self.ran("cat %s\n" % ("a.txt", "b.txt", "c.txt")[n])
        for n in range(4):
            self.ran("cat %s\n" % ("a.txt", "b.txt", "c.txt")[n % 3], verdict="ran, exit 1")
        got = self.candidates()
        self.assertEqual([c["block"] for c in got], ["ls {{b1}}", "cat {{b1}}"])
        self.assertFalse(got[0]["marked"])
        self.assertTrue(got[1]["marked"])

    def test_the_command_leaves_nothing_behind(self):
        self.looks(3)
        code, out = self.factory("standing", "candidates")
        self.assertEqual(code, 0, out)
        self.assertIn("C-1", out)
        self.assertIn("ls {{b1}}", out)
        self.assertEqual(glob.glob(self.P("correspondence/runs/standing/*.json")), [])


# ------------------------------------------------------------------ K1: approved, filed by template, run at the pass
class Templates(Standing):
    def test_approved_it_lives_where_no_agent_writes_and_a_pass_leaves_it(self):
        self.looks(3)
        t = self.approve(name="look")
        path = self.P("correspondence/runs/standing/look.json")
        self.assertTrue(os.path.isfile(path))
        self.assertEqual((t["cap"], t["agents"], t["blanks"]["b1"]["kind"]), (10, ["builders"], "choice"))

    def test_a_request_by_template_runs_at_the_pass_and_says_so(self):
        self.looks(3)
        self.approve(name="look")
        rid, path = self.by_template("look", {"b1": "b.txt"})
        req = self.parse(rid, path)
        self.assertEqual(req["block"], "ls b.txt")
        self.assertEqual((req["fields"]["cwd"], req["fields"]["user"]), (self.P("builders"), self.user))
        got = self.unasked()
        self.assertIn(rid, got)
        self.assertTrue(self.handled_now(rid))
        with open(os.path.join(self.handled, rid + ".verdict.md")) as h:
            verdict = h.read()
        self.assertIn("ran, exit 0", verdict)
        self.assertIn("standing approval look", verdict)
        letter = [n for n in self.mailbox("builders") if "by-template" in n][-1]
        with open(self.P("correspondence/builders/" + letter)) as h:
            self.assertIn("ran by standing approval look", h.read())

    def test_a_value_outside_the_list_is_refused_with_the_allowed_values(self):
        self.looks(3)
        self.approve(name="look")
        rid, path = self.by_template("look", {"b1": "d.txt"})
        self.refused(rid, path, "d.txt", "a.txt, b.txt, c.txt")

    def test_a_quote_or_a_semicolon_is_refused(self):
        self.looks(3)
        self.approve(name="look")
        for bad in ("a.txt;rm", "a'txt", 'a"txt', "a.txt rm"):
            rid, path = self.by_template("look", {"b1": bad}, slug="bad-%d" % len(bad))
            self.refused(rid, path, "b1")

    def test_a_request_that_sets_the_folder_or_the_user_is_refused(self):
        self.looks(3)
        self.approve(name="look")
        for extra in ("cwd: /tmp\n", "user: root\n"):
            rid, path = self.by_template("look", {"b1": "a.txt"}, extra=extra, slug="sets-%d" % len(extra))
            self.refused(rid, path, "template")

    def test_a_template_with_sudo_or_another_user_cannot_be_approved(self):
        import standing
        with self.assertRaises(standing.Refused):
            standing.approve_shape(self.config(), {"block": "ls {{b1}}", "cwd": self.P("builders"), "user": "someone-else",
                                                   "blanks": {"b1": ["a.txt"]}, "agents": ["builders"]}, name="x")
        with self.assertRaises(standing.Refused):
            standing.approve_shape(self.config(), {"block": "sudo ls {{b1}}", "cwd": self.P("builders"),
                                                   "user": self.user, "blanks": {"b1": ["a.txt"]},
                                                   "agents": ["builders"]}, name="y")

    def test_a_failure_suspends_it(self):
        self.looks(3)
        self.approve(name="look")
        os.remove(self.P("builders/c.txt"))
        bad, _ = self.by_template("look", {"b1": "c.txt"}, slug="first")
        self.unasked()
        with open(os.path.join(self.handled, bad + ".verdict.md")) as h:
            self.assertNotIn("exit 0", h.read())
        import standing
        self.assertTrue(standing.template(self.config(), "look")["suspended"])
        later, _ = self.by_template("look", {"b1": "a.txt"}, slug="second")
        self.assertEqual(self.unasked(), {})
        self.assertFalse(self.handled_now(later))

    def test_the_off_switch(self):
        self.looks(3)
        self.approve(name="look")
        self.settings("standing = false\n")
        rid, _ = self.by_template("look", {"b1": "a.txt"})
        self.assertEqual(self.unasked(), {})
        self.assertFalse(self.handled_now(rid))

    def test_after_is_honoured(self):
        self.looks(3)
        self.approve(name="look")
        first, _ = self.file(T.request(cwd=self.P("builders"), user=self.user, block="echo other\n"), slug="other")
        rid, _ = self.by_template("look", {"b1": "a.txt"}, extra="after: %s\n" % first)
        self.assertEqual(self.unasked(), {})
        self.assertFalse(self.handled_now(rid))

    def test_list_suspend_resume_remove(self):
        self.looks(3)
        self.approve(name="look")
        code, out = self.factory("standing", "list")
        self.assertIn("look", out)
        self.assertEqual(self.factory("standing", "suspend", "look")[0], 0)
        import standing
        self.assertTrue(standing.template(self.config(), "look")["suspended"])
        self.assertEqual(self.factory("standing", "resume", "look")[0], 0)
        self.assertFalse(standing.template(self.config(), "look")["suspended"])
        self.assertEqual(self.factory("standing", "remove", "look")[0], 0)
        self.assertIsNone(standing.template(self.config(), "look"))

    def test_the_console_offers_to_add_the_value(self):
        self.looks(3)
        self.approve(name="look")
        open(self.P("builders/d.txt"), "w").close()
        rid, _ = self.file(T.request(cwd=self.P("builders"), user=self.user, block="ls d.txt\n"), slug="plain")
        code, out = self.factory("run", rid, answers="y\ny\n")
        self.assertEqual(code, 0, out)
        self.assertIn("Add d.txt to the values of standing approval look (b1)?", out)
        import standing
        self.assertIn("d.txt", standing.template(self.config(), "look")["blanks"]["b1"]["values"])

    def test_a_list_grows_by_approval(self):
        import standing
        self.looks(3)
        self.approve(name="look")
        open(self.P("builders/d.txt"), "w").close()
        rid, path = self.file(T.request(cwd=self.P("builders"), user=self.user, block="ls d.txt\n"), slug="plain")
        req = self.parse(rid, path)
        self.assertEqual(standing.near_fit(self.config(), req), ("look", "b1", "d.txt"))
        standing.add_value(self.config(), "look", "b1", "d.txt")
        self.assertIn("d.txt", standing.template(self.config(), "look")["blanks"]["b1"]["values"])


# ------------------------------------------------------------------ A2: the cap is the template's own
class Caps(Standing):
    def run_times(self, n):
        for i in range(n):
            self.by_template("look", {"b1": "a.txt"}, slug="run-%02d" % i)
        return len(self.unasked())

    def test_approved_without_a_number_the_default_cap(self):
        self.looks(3)
        self.approve(name="look")
        self.assertEqual(self.run_times(11), 10)

    def test_with_no_cap_an_eleventh_runs(self):
        self.looks(3)
        self.approve(name="look", cap=None)
        self.assertEqual(self.run_times(11), 11)

    def test_the_health_line_past_the_watch(self):
        import standing
        self.looks(3)
        self.approve(name="look", cap=None)
        self.settings("standing_watch = 3\n")
        self.run_times(4)
        lines = standing.health(self.config(), time.time())
        self.assertTrue(any("look" in l and "4 runs today" in l for l in lines), lines)


# ------------------------------------------------------------------ A3: a standing run shows an agent nothing its hooks refuse
class Boundary(Standing):
    def path_template(self, roots):
        """A template whose one blank is a path inside roots, approved from three clean runs of `cat`."""
        for name in ("a.txt", "b.txt", "c.txt"):
            self.ran("cat %s\n" % name)
        return self.approve(name="peek", kinds={"b1": "path"}, roots={"b1": roots})

    def test_another_agent_s_overlay_is_refused(self):
        self.path_template([self.root])
        overlay = os.path.join(self.config().roots, "readers.md")
        os.makedirs(os.path.dirname(overlay), exist_ok=True)
        open(overlay, "w").close()
        rid, path = self.by_template("peek", {"b1": overlay})
        self.refused(rid, path, "overlay")

    def test_a_link_that_reaches_one_is_refused(self):
        self.path_template([self.root])
        overlay = os.path.join(self.config().roots, "readers.md")
        os.makedirs(os.path.dirname(overlay), exist_ok=True)
        open(overlay, "w").close()
        os.symlink(overlay, self.P("builders/innocent.md"))
        rid, path = self.by_template("peek", {"b1": self.P("builders/innocent.md")})
        self.refused(rid, path, "overlay")

    def test_a_secret_name_is_refused(self):
        self.path_template([self.root])
        open(self.P("builders/app.env"), "w").close()
        rid, path = self.by_template("peek", {"b1": self.P("builders/app.env")})
        self.refused(rid, path, "never served")

    def test_a_transcript_is_refused(self):
        self.path_template([self.tmp])
        t = os.path.join(self.tmp, ".claude", "projects", "x", "session.jsonl")
        os.makedirs(os.path.dirname(t))
        open(t, "w").close()
        rid, path = self.by_template("peek", {"b1": t})
        self.refused(rid, path, "transcript")

    def test_another_agent_s_mailbox_is_refused(self):
        self.path_template([self.root])
        box = self.P("correspondence/readers")
        os.makedirs(box, exist_ok=True)
        open(os.path.join(box, "2026-10-29-orchestrator-clock-t2-a-note.md"), "w").close()
        rid, path = self.by_template("peek", {"b1": os.path.join(box, "2026-10-29-orchestrator-clock-t2-a-note.md")})
        self.refused(rid, path, "mailbox")

    def test_a_path_outside_the_roots_is_refused(self):
        self.path_template([self.P("builders")])
        os.makedirs(self.P("elsewhere"))
        open(self.P("elsewhere/x.txt"), "w").close()
        rid, path = self.by_template("peek", {"b1": self.P("elsewhere/x.txt")})
        self.refused(rid, path, "roots")

    def test_a_path_inside_passes(self):
        self.path_template([self.P("builders")])
        rid, path = self.by_template("peek", {"b1": self.P("builders/b.txt")})
        self.assertEqual(self.parse(rid, path)["block"], "cat %s" % self.P("builders/b.txt"))

    def test_the_vault_is_refused_a_trade_s_repository(self):
        import standing
        why = standing.boundary(self.config(), "vault", self.P("builders/a.txt"), self.P("builders"))
        self.assertIn("crew", why)

    def test_a_name_with_a_slash_or_a_leading_dash(self):
        import standing
        for bad in ("a/b", "-rf", "..", "a..b"):
            self.assertIsNotNone(standing.bad_name(bad), bad)
        self.assertIsNone(standing.bad_name("clock-service.v2"))

    def test_a_name_blank_with_a_slash_cannot_be_approved(self):
        import standing
        for name in ("x/a", "x/b", "x/c"):
            self.ran("git tag %s\n" % name)
        with self.assertRaises(standing.Refused):
            self.approve(name="tag", kinds={"b1": "name"})

    def test_a_blank_inside_sh_c_cannot_be_approved(self):
        import standing
        for n in range(1, 4):
            self.ran("sh -c 'echo a%d'\n" % n)
        with self.assertRaises(standing.Refused) as got:
            self.approve(name="shell")
        self.assertIn("cannot place", str(got.exception))

    def test_fixed_text_naming_an_overlay_cannot_be_approved(self):
        import standing
        overlay = os.path.join(self.config().roots, "readers.md")
        os.makedirs(os.path.dirname(overlay), exist_ok=True)
        open(overlay, "w").close()
        for name in ("a.txt", "b.txt", "c.txt"):
            self.ran("diff %s %s\n" % (overlay, name))
        with self.assertRaises(standing.Refused):
            self.approve(name="peek-overlay")

    def test_an_agent_the_template_does_not_name_is_refused(self):
        self.looks(3)
        self.approve(name="look")
        rid, path = self.by_template("look", {"b1": "a.txt"}, sender="readers")
        self.refused(rid, path, "readers")


class TheOwnerSeesThem(Standing):
    """K1.7: the console and the Board list each template, how often it ran and its last result."""

    def test_runs_list_and_the_console(self):
        self.looks(3)
        self.approve(name="look")
        self.by_template("look", {"b1": "a.txt"})
        self.unasked()
        code, out = self.factory("runs", "--list")
        self.assertIn("standing look", out)
        self.assertIn("today 1", out)
        self.assertIn("last exit 0", out)
        import fleetconsole
        st = fleetconsole.State(owner=self.user)
        fleetconsole.poll(self.config(), st)
        text = "\n".join("".join(s for s, _ in l["spans"]) for l in fleetconsole.render_spans(st, 200, 40))
        self.assertIn("standing look", text)


class Pages(unittest.TestCase):
    """A3.8: what no hook can see is a page's: the trade's page carries the rule; the mail folder's README the form."""

    def words(self, *path):
        with open(os.path.join(T.KIT, *path)) as h:
            text = h.read()
        return len(text.split()), " ".join(text.replace("**", "").split())

    def test_the_trade_s_rule(self):
        n, text = self.words("agents", "trade", "implementation.md")
        self.assertLess(n, 1500)
        self.assertIn("A request by standing approval is never used to read what your own hooks refuse you.", text)

    def test_the_form(self):
        _, text = self.words("mail", "README.md")
        for needle in ("template: <name>", "value.<blank>: <value>", "file the request the ordinary way instead"):
            self.assertIn(needle, text)


class Defaults(unittest.TestCase):
    def test_the_settings(self):
        sys.path.insert(0, os.path.join(T.KIT, "hooks"))
        import factory_config
        d = factory_config.DEFAULTS["runs"]
        self.assertEqual((d["standing"], d["standing_per_day"], d["standing_watch"], d["suggest_min"]),
                         (True, 10, 30, 3))


if __name__ == "__main__":
    unittest.main()
