#!/usr/bin/env python3
"""v17.9 (K5, K8): a request that names a waiting one replaces it (claude_code_dev's V17.9 brief).

  refiles   a request's number (run57) or its name; the sender's own; another sender's, no request, or itself makes
            the new request invalid, with the fix (the fence's check is fleetruns.parse_bytes, so it says so as the
            request is written; the console's auto-deny otherwise)
  replace   the new request valid and settled: the old one, still waiting, moves to <runs>/withdrawn/ with
            `withdrawn: superseded by <the new one>`: no denial, no letter, no poke; logged as auto-deny's are. Only a
            waiting one; a running, run, denied or withdrawn one is left alone. An invalid new request replaces nothing.
            Where auto-deny runs (`factory runs`, the console) and in the watcher's runs pass
  console   the new one shows "replaces run57 (withdrawn)"; `factory run run57` and `factory deny run57` refuse with "run57
            is withdrawn (superseded by run58); nothing ran", also when the replacement lands between reading and
            confirming
  K8        a request for a task its sender already has waiting requests for is allowed, with a note naming them

    python3 -m unittest discover -s bin/tests -p 'test_v17_9_replace.py'
"""
import json
import os
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_fleetruns as T  # noqa: E402

sys.path[:0] = [p for p in (T.BIN, os.path.join(os.path.dirname(T.BIN), "hooks")) if p not in sys.path]
OLD = 1000000000           # a request written long ago: settled


class Fixture(T.Console):
    def config(self):
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        import factory_config
        return factory_config.load(self.toml)

    def req(self, slug, refiles=None, sender="builders", user=None, settled=True, task="p1-t2-builders"):
        extra = "refiles: %s\n" % refiles if refiles else ""
        rid, path = self.file(T.request(cwd=self.P("builders"), user=user or self.user, extra=extra, sender=sender,
                                        task=task, **({} if task == "p1-t2-builders" else {"wo": "none"})),
                              sender=sender, slug=slug, task=task, wo=task == "p1-t2-builders")
        if settled:
            os.utime(path, (OLD, OLD))
        return rid, path

    def numbered(self):
        code, out = self.factory("runs", "--list")
        self.assertEqual(code, 0, out)
        return out

    def where(self, rid):
        import fleetruns
        return fleetruns.state_of(self.config(), rid)[0]

    def line(self, rid):
        with open(self.P("correspondence/runs/withdrawn/%s.md" % rid)) as h:
            return [l for l in h.read().splitlines() if l.startswith("withdrawn:")]

    def supersede(self):
        import fleetruns
        return fleetruns.supersede(self.config())

    def no_letter_no_poke(self):
        box = self.P("correspondence/builders")
        self.assertEqual([n for n in os.listdir(box) if n.endswith(".md")], [], "no letter")
        self.assertNotIn("send-keys", self.calls_text(), "no poke")



class Replace(Fixture):
    # -------------------------------------------------------------- by number and by name
    def test_by_number(self):
        first, _ = self.req("first")
        self.numbered()
        second, _ = self.req("second", refiles="run1")
        self.assertEqual(self.supersede(), [(first, second)])
        self.assertEqual(self.where(first), "withdrawn")
        self.assertEqual(self.where(second), "waiting")
        self.numbered()
        self.assertEqual(self.line(first), ["withdrawn: superseded by run2"])
        self.no_letter_no_poke()

    def test_by_name_before_the_console_numbered_it(self):
        first, _ = self.req("first")
        second, _ = self.req("second", refiles=first)
        self.assertEqual(self.supersede(), [(first, second)])
        self.assertEqual(self.where(first), "withdrawn")
        self.no_letter_no_poke()

    def test_factory_runs_and_the_watcher_do_it(self):
        first, _ = self.req("first")
        self.req("second", refiles=first)
        code, out = self.factory("runs", "--list")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.where(first), "withdrawn")
        third_old, _ = self.req("third")
        self.req("fourth", refiles=third_old)
        import fleetwatch
        fleetwatch.runs_pass(self.config(), time.time())
        self.assertEqual(self.where(third_old), "withdrawn")

    def test_it_is_logged_as_auto_deny_is(self):
        os.makedirs(self.P("data/primary/fleet-ops"), exist_ok=True)
        open(self.P("data/primary/fleet-ops/fleet-ops.log"), "w").close()
        first, _ = self.req("first")
        self.req("second", refiles=first)
        self.factory("runs", "--list")
        with open(self.P("data/primary/fleet-ops/fleet-ops.log"), encoding="utf-8") as h:
            log = h.read()
        self.assertIn("factory withdraw (superseded)", log)

    # -------------------------------------------------------------- invalid
    def assertInvalid(self, refiles, problem, sender="builders"):
        import fleetruns
        rid, path = self.req("second", refiles=refiles, sender=sender)
        with open(path, "rb") as h:
            raw = h.read()
        with self.assertRaises(fleetruns.Invalid) as caught:
            fleetruns.parse_bytes(self.config(), os.path.basename(path), raw)
        self.assertIn(problem, str(caught.exception))
        self.assertIn("refiles", caught.exception.fix)
        return rid

    def test_another_sender_s_is_invalid(self):
        theirs, _ = self.req("theirs", sender="readers")
        self.numbered()                                   # theirs is run1
        self.assertInvalid(theirs, "not a request of builders")
        self.assertInvalid("run1", "not a request of builders")

    def test_no_request_is_invalid(self):
        self.assertInvalid("run99", "no request run99")
        self.assertInvalid("2026-10-29-builders-%s-nowhere" % T.WO, "no request")

    def test_itself_is_invalid(self):
        name = "2026-10-29-builders-%s-second" % T.WO
        self.assertInvalid(name, "itself")

    def test_the_console_auto_denies_it_and_it_replaces_nothing(self):
        theirs, _ = self.req("theirs", sender="readers")
        mine, _ = self.req("second", refiles=theirs)
        code, out = self.factory("runs", "--list")
        self.assertIn("denied automatically: %s" % mine, out)
        self.assertEqual(self.where(theirs), "waiting")

    def test_an_invalid_new_request_replaces_nothing(self):
        first, _ = self.req("first")
        self.req("second", refiles=first, user="not a user")
        self.assertEqual(self.supersede(), [])
        self.assertEqual(self.where(first), "waiting")

    # -------------------------------------------------------------- only a waiting one
    def test_a_running_one_is_left_alone(self):
        first, path = self.req("first")
        os.makedirs(self.P("correspondence/runs/running"), exist_ok=True)
        os.rename(path, self.P("correspondence/runs/running/%s.md" % first))
        self.req("second", refiles=first)
        self.assertEqual(self.supersede(), [])
        self.assertEqual(self.where(first), "running")

    def test_a_run_a_denied_and_a_withdrawn_one_are_left_alone(self):
        for how in ("run", "deny", "withdraw"):
            with self.subTest(how=how):
                first, path = self.req("first-" + how)
                if how == "run":
                    self.assertEqual(self.factory("run", first, answers="y\n")[0], 0)
                elif how == "deny":
                    self.assertEqual(self.factory("deny", first, "no")[0], 0)
                else:
                    os.rename(path, self.P("correspondence/runs/withdrawn/%s.md" % first))
                before = self.where(first)
                second, _ = self.req("second-" + how, refiles=first)
                self.assertEqual(self.supersede(), [])
                self.assertEqual(self.where(first), before)
                self.assertEqual(self.where(second), "waiting", "refiles: stays a label")

    def test_a_request_still_being_written_waits(self):
        first, _ = self.req("first")
        self.req("second", refiles=first, settled=False)
        self.assertEqual(self.supersede(), [])
        self.assertEqual(self.where(first), "waiting")

    def test_a_chain_of_three(self):
        first, _ = self.req("first")
        second, _ = self.req("second", refiles=first)
        third, _ = self.req("third", refiles=second)
        self.supersede()
        self.assertEqual([self.where(r) for r in (first, second, third)], ["withdrawn", "withdrawn", "waiting"])

    # -------------------------------------------------------------- the console
    def test_the_console_shows_one_request_and_refuses_the_old_one_by_name(self):
        first, _ = self.req("first")
        self.numbered()
        second, _ = self.req("second", refiles="run1")
        self.numbered()
        import fleetruns
        listed = fleetruns.entries(self.config())
        self.assertEqual([e["id"] for e in listed], [second])
        self.assertEqual(listed[0]["replaces"], "replaces run1 (withdrawn)")
        self.assertIn("It replaces run1 (withdrawn).", listed[0]["lines"])
        for args in (("run", "run1"), ("deny", "run1", "no"), ("run", first)):
            with self.subTest(args=args):
                code, out = self.factory(*args, answers="y\n")
                self.assertEqual(code, 2, out)
                self.assertIn("is withdrawn (superseded by run2); nothing ran", out)

    def test_a_replacement_between_reading_and_confirming_refuses_the_run(self):
        first, path = self.req("first")
        self.numbered()
        import fleetruns
        import fleetlib
        config = self.config()
        req = fleetruns.parse(config, path)
        shown_print = fleetruns.fingerprint(req["raw"])
        self.req("second", refiles="run1")
        fleetruns.supersede(config)                # the owner reads run1; meanwhile the watcher replaces it
        with self.assertRaises(fleetlib.Refused) as caught:
            fleetruns.execute(config, req, path, shown_print)
        self.assertIn("run1 is withdrawn (superseded by run2); nothing ran", str(caught.exception))
        self.assertNotIn("sudo", self.calls_text())


class FenceNote(Fixture):
    """K8: the fence allows a second request for a task and names its sender's waiting ones."""

    def fence(self, name, content):
        hook = os.path.join(T.KIT, "hooks", "write_fence", "hook.py")
        meter = self.P("_tools/usage/meter.json")
        os.makedirs(os.path.dirname(meter), exist_ok=True)
        with open(meter, "w") as h:
            json.dump({"used_percentage": 10, "resets_at": time.time() + 86400, "observed_at": time.time() - 30}, h)
        payload = {"tool_name": "Write", "tool_input": {"file_path": self.P("correspondence/runs/" + name),
                                                        "content": content}, "cwd": self.P("builders")}
        r = subprocess.run([sys.executable, hook, "--agent", "builders", "--config", self.toml, "--tmp-dir",
                            os.path.join(self.tmp, "tmp")], input=json.dumps(payload), capture_output=True, text=True,
                           env=dict(os.environ, HOME=self.tmp), timeout=60)
        return r.returncode, r.stdout, r.stderr

    def note(self, out):
        if not out.strip():
            return ""
        return json.loads(out)["hookSpecificOutput"]["additionalContext"]

    NEW = "2026-10-30-builders-%s-again.md" % T.WO

    def test_the_fence_refuses_another_sender_s_refiles(self):
        theirs, _ = self.req("theirs", sender="readers")
        code, out, err = self.fence(self.NEW, T.request(cwd=self.P("builders"), user=self.user,
                                                         extra="refiles: %s\n" % theirs))
        self.assertEqual(code, 2, out + err)
        self.assertIn("not a request of builders", err)

    def test_one_waiting(self):
        first, _ = self.req("first")
        self.numbered()
        code, out, err = self.fence(self.NEW, T.request(cwd=self.P("builders"), user=self.user))
        self.assertEqual(code, 0, err)
        note = self.note(out)
        self.assertIn("run1 %s" % first, note)
        self.assertIn("if this replaces one, add `refiles:`", note)

    def test_two_waiting(self):
        first, _ = self.req("first")
        second, _ = self.req("second")
        code, out, err = self.fence(self.NEW, T.request(cwd=self.P("builders"), user=self.user))
        self.assertEqual(code, 0, err)
        note = self.note(out)
        self.assertIn(first, note)
        self.assertIn(second, note)

    def test_none_for_another_task_or_another_sender(self):
        self.req("other-task", task="p1-t3-builders")
        self.req("theirs", sender="readers")
        code, out, err = self.fence(self.NEW, T.request(cwd=self.P("builders"), user=self.user))
        self.assertEqual(code, 0, err)
        self.assertEqual(self.note(out), "")


if __name__ == "__main__":
    unittest.main()


class Charters(unittest.TestCase):
    """K5 (8): each charter that files run requests, and the template, say it in one sentence; the mv withdrawal stays
    for a request no longer needed at all."""

    def flat(self, *parts):
        return " ".join(open(os.path.join(T.KIT, *parts)).read().replace("**", "").replace("`", "").split())

    def test_each_charter_s_sentence_and_its_count(self):
        # v19.2 (K2): the run form's --refiles; the orchestrator is told nothing (the order is held on the request)
        # v2.0.0 (part 4, K1): the room's sentence is in its skill for a run request, where the inspector's detail is too
        for kind, line in (("inspector", "--refiles replaces a waiting one"),
                           ("millwright", "--refiles replaces a waiting one")):
            with self.subTest(charter=kind):
                text = self.flat("agents", kind, "charter.md")
                self.assertIn(line, text)
                self.assertLess(len(open(os.path.join(T.KIT, "agents", kind, "charter.md")).read().split()), 1500)
        room = self.flat("agents", "room", "skills", "file-a-run-request", "SKILL.md")
        self.assertIn("--refiles", room)
        self.assertIn("One you no longer need: mv it into the queue's withdrawn/", room)

    def test_the_template_and_the_page(self):
        import board                       # v19.2 (K7): the template is retired; the form takes the field
        self.assertIn("--refiles", board.RUN_FORM_OPTIONAL)
        page = self.flat("method", "how-the-factory-works.md")
        self.assertIn("the kit withdraws the old one", page)
