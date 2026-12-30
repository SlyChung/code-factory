#!/usr/bin/env python3
"""v17.9, part B (claude_code_dev's V17.9 brief): run requests.

  K6  the withdrawn folder exists: `factory apply kit` makes <runs>/withdrawn/, the console (`factory runs`) and the
      watcher make it when it is missing, so no agent ever has to; `factory kit verify` reports it missing
  K7  a verdict's letter asks for what it needs, in the protocol's own stem: a run with a task, "tell the orchestrator
      the hold has cleared"; a denial or a refusal, "a corrected request with refiles:, or a letter saying it is no
      longer needed"; the millwright's run, "a reply to the letter the job came from". None is a notice, so the
      watcher's mail pass delivers an owed poke and its notice batch never holds one

    python3 -m unittest discover -s bin/tests -p 'test_v17_9_runs.py'
"""
import os
import shutil
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_fleetkit as K  # noqa: E402
import test_fleetruns as T  # noqa: E402

sys.path[:0] = [p for p in (T.BIN, os.path.join(os.path.dirname(T.BIN), "hooks")) if p not in sys.path]


def header(path):
    with open(path) as h:
        text = h.read()
    return {k.strip("* "): v.strip() for k, _, v in (l.partition(":**") for l in text.splitlines() if l.startswith("**"))}, text


# ---------------------------------------------------------------- K6

class TheFolderAtApply(K.Kit):
    def test_apply_makes_it_in_a_factory_that_never_had_it(self):
        self.assertFalse(os.path.exists(self.P("correspondence/runs/withdrawn")))
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isdir(self.P("correspondence/runs/withdrawn")), out)

    def test_verify_reports_it_missing(self):
        self.assertEqual(self.kit_cmd("v2.1.0", "--yes")[0], 0)
        self.do_the_changes()
        shutil.rmtree(self.P("correspondence/runs/withdrawn"))
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL the run-request queue has no withdrawn/", out)
        self.assertFalse(os.path.exists(self.P("correspondence/runs/withdrawn")), "verify only reads")


class TheFolderAtTheConsole(T.Console):
    def gone(self):
        shutil.rmtree(self.P("correspondence/runs/withdrawn"))
        self.assertFalse(os.path.exists(self.P("correspondence/runs/withdrawn")))

    def test_init_still_makes_it(self):
        self.assertTrue(os.path.isdir(self.P("correspondence/runs/withdrawn")))

    def test_factory_runs_makes_it(self):
        self.gone()
        code, out = self.factory("runs", "--list")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isdir(self.P("correspondence/runs/withdrawn")))

    def test_the_watcher_makes_it(self):
        self.gone()
        import fleetwatch
        import factory_config
        config = factory_config.load(self.toml)
        fleetwatch.runs_pass(config, 0.0)
        self.assertTrue(os.path.isdir(self.P("correspondence/runs/withdrawn")))

    def test_an_agent_s_withdrawal_needs_no_mkdir(self):
        # the fence's lane is `mv <request> <runs>/withdrawn/`; with the folder made by the kit, the move alone works
        self.gone()
        self.factory("runs", "--list")
        rid, path = self.file(T.request(cwd=self.P("builders"), user=self.user))
        os.rename(path, self.P("correspondence/runs/withdrawn/%s.md" % rid))
        code, out = self.factory("runs", "list", "--state", "withdrawn")
        self.assertIn(rid, out)


# ---------------------------------------------------------------- K7

class TheVerdictAsks(T.Console):
    def letter(self, stem="builders"):
        box = self.P("correspondence/" + stem)
        names = sorted(n for n in os.listdir(box) if n.endswith(".md") and "-owner-" in n)
        self.assertTrue(names, "a result letter in %s" % stem)
        return header(os.path.join(box, names[-1]))

    def notice(self, ask):
        import mailclosed
        return mailclosed.is_notice(ask)

    def test_a_run_with_a_task_asks_to_tell_the_orchestrator(self):
        rid, _ = self.file(T.request(cwd=self.P("builders"), user=self.user))
        code, out = self.factory("run", rid, answers="y\n")
        self.assertEqual(code, 0, out)
        fields, text = self.letter()
        self.assertEqual(fields["Asking for"], "a reply to the orchestrator: the hold has cleared")   # #30's follow-up 2
        self.assertFalse(self.notice(fields["Asking for"]))
        self.assertIn("Tell the orchestrator the hold has cleared.", text)

    def test_a_denial_asks_for_a_corrected_request_or_a_letter(self):
        rid, _ = self.file(T.request(cwd=self.P("builders"), user=self.user))
        code, out = self.factory("deny", rid, "use the shared cache instead")
        self.assertEqual(code, 0, out)
        fields, text = self.letter()
        self.assertEqual(fields["Asking for"], "a reply by a corrected request with `refiles:`, or a letter to the "
                                               "orchestrator that it is no longer needed")      # #30's follow-up 2
        self.assertFalse(self.notice(fields["Asking for"]))
        self.assertNotIn("the hold has cleared", text, "a denial clears no hold")
        self.assertIn("refiles:", text.split("\n\n", 1)[1])

    def test_auto_deny_asks_the_same_way(self):
        import fleetruns
        import factory_config
        rid, path = self.file(T.request(cwd=self.P("builders"), user="not a user"))
        os.utime(path, (1, 1))
        config = factory_config.load(self.toml)
        from unittest import mock
        with mock.patch.dict(os.environ, self.env()):
            self.assertEqual([r for r, _ in fleetruns.auto_deny(config)], [rid])
        fields, _ = self.letter()
        self.assertTrue(fields["Asking for"].startswith("a reply by a corrected request with `refiles:`"), fields)

    def test_the_millwright_s_run_asks_for_a_reply_to_its_letter(self):
        import fleetruns
        import factory_config
        config = factory_config.load(self.toml)
        os.makedirs(self.P("correspondence/issues"), exist_ok=True)
        fleetruns.file_result(config, ("2026-10-29-wright-fix-the-drain", "builders", None, None), "ran, exit 0")
        fields, _ = self.letter()
        self.assertEqual(fields["Asking for"], "a reply to the letter the job came from")
        self.assertFalse(self.notice(fields["Asking for"]))

    def test_the_mail_pass_delivers_an_owed_denial_and_the_batch_never_holds_it(self):
        rid, _ = self.file(T.request(cwd=self.P("builders"), user=self.user))
        self.assertEqual(self.factory("deny", rid, "not now")[0], 0)
        import fleetwatch
        import factory_config
        config = factory_config.load(self.toml)
        name = os.path.basename(self.letter()[1] and sorted(
            n for n in os.listdir(self.P("correspondence/builders")) if "-owner-" in n)[-1])
        letters = [w[0] if isinstance(w, tuple) else w for w in fleetwatch.waiting(config, "builders")]
        notices = [w[0] if isinstance(w, tuple) else w for w in fleetwatch.waiting(config, "builders", notices=True)]
        self.assertTrue(any(name in str(x) for x in letters), letters)
        self.assertFalse(any(name in str(x) for x in notices), notices)


if __name__ == "__main__":
    unittest.main()
