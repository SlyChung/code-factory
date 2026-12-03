#!/usr/bin/env python3
"""v17.1 (K4): `factory mail sweep`, the owner's command: moves the letters at each mailbox's top that are about a closed
task (mailclosed.py, the test the drain and the monitor use), and the notices older than --days (7), into that
mailbox's handled/. A dry run unless --apply. One record line per move in <tools_dir>/fleet/mail-sweeps.jsonl
(mailbox, letter, rule, time; never a body). It never moves a letter about an open task, anything in the owner's
mailbox or in issues (the millwright's: v17.4), or a package folder; it reports a non-letter at a mailbox's top and
leaves it. On the toy vault: clock-t2 done (job-7), clock-t3 open.

    python3 -m unittest discover -s bin/tests -p 'test_fleetmail_sweep.py'
"""
import json
import os
import subprocess
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetcheck as T  # noqa: E402

import fleetmail  # noqa: E402

DAY = 86400.0
EXTRA = '\n[agents.orchestrator]\ntype = "orchestrator"\n\n[agents.wright]\ntype = "millwright"\n\n[mail]\nwo_prefix = "job"\n'


class Sweep(T.Vault):
    def setUp(self):
        super().setUp()
        self.settings(EXTRA)
        self.mail = os.path.join(self.root, "mail")
        for box in ("builders", "orchestrator", "issues", "claude_design"):
            os.makedirs(os.path.join(self.mail, box, "handled"), exist_ok=True)
        self.closed = self.put("builders", "2026-11-01-orchestrator-clock-t2-wo-%d-tests-stage.md" % 7, "a fix in your repo")
        self.open = self.put("builders", "2026-11-02-orchestrator-clock-t3-code-stage.md", "a fix in your repo")
        self.notice = self.put("orchestrator", "2026-11-01-vault-a-broadcast.md", "awareness, no action", age=8)
        self.fresh = self.put("orchestrator", "2026-11-12-vault-today.md", "awareness, no action", age=2)
        self.design = self.put("claude_design", "2026-11-01-vault-clock-t2-ruled.md", "a reply")
        self.owners = self.put("owner", "2026-11-01-vault-clock-t2-signed-off.md", "a decision")
        self.issue = self.put("issues", "2026-11-01-builders-clock-t2-a-defect.md", "a fix in the kit")
        pkg = os.path.join(self.mail, "builders", "2026-11-01-orchestrator-clock-t2-package")
        os.makedirs(pkg)
        with open(os.path.join(pkg, "README.md"), "w") as h:
            h.write("**From:** orchestrator\n**Task:** clock-t2\n**Asking for:** a fix in your repo\n")
        os.makedirs(os.path.join(self.mail, "builders", ".pytest_cache", "v"))
        with open(os.path.join(self.mail, "builders", "stray.txt"), "w") as h:
            h.write("x\n")

    def put(self, box, name, ask, age=0.0):
        path = os.path.join(self.mail, box, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write("**From:** x\n**To:** %s\n**Subject:** s\n**Asking for:** %s\n\nCANARY body\n" % (box, ask))
        t = time.time() - age * DAY
        os.utime(path, (t, t))
        return path

    def record(self):
        path = os.path.join(self.root, "_tools", "fleet", "mail-sweeps.jsonl")
        if not os.path.exists(path):
            return []
        with open(path) as h:
            return [json.loads(l) for l in h if l.strip()]

    def moved(self, path):
        return os.path.exists(os.path.join(os.path.dirname(path), "handled", os.path.basename(path))) and not os.path.exists(path)

    def test_a_dry_run_lists_and_moves_nothing(self):
        out = "\n".join(fleetmail.sweep(self.config(), apply=False))
        self.assertIn("a dry run", out)
        self.assertIn("2026-11-01-orchestrator-clock-t2-wo-%d-tests-stage.md  about a closed task: clock-t2 done" % 7, out)
        self.assertIn("2026-11-01-vault-a-broadcast.md  a notice: awareness, no action", out)
        self.assertIn("2026-11-01-vault-clock-t2-ruled.md", out, "a design session's mailbox is swept too")
        for path in (self.closed, self.notice, self.design):
            self.assertTrue(os.path.exists(path), path)
        self.assertEqual(self.record(), [])
        self.assertIn("3 letters to move in 3 mailboxes", out)

    def test_apply_moves_them_and_records_each(self):
        before = time.time()
        out = "\n".join(fleetmail.sweep(self.config(), apply=True))
        for path in (self.closed, self.notice, self.design):
            self.assertTrue(self.moved(path), path)
        rec = self.record()
        self.assertEqual(sorted((r["mailbox"], r["letter"], r["rule"]) for r in rec), [
            ("builders", "2026-11-01-orchestrator-clock-t2-wo-%d-tests-stage.md" % 7, "closed task"),
            ("claude_design", "2026-11-01-vault-clock-t2-ruled.md", "closed task"),
            ("orchestrator", "2026-11-01-vault-a-broadcast.md", "notice")])
        for r in rec:
            self.assertEqual(sorted(r), ["letter", "mailbox", "rule", "t"])
            self.assertGreaterEqual(r["t"], int(before))
        self.assertNotIn("CANARY", json.dumps(rec))
        self.assertIn("3 letters moved in 3 mailboxes", out)
        self.assertEqual(fleetmail.sweep(self.config(), apply=True)[-1], "Nothing to move.", "a second sweep: nothing")

    def test_what_it_never_moves(self):
        fleetmail.sweep(self.config(), apply=True)
        for path in (self.open, self.fresh, self.owners, self.issue):
            self.assertTrue(os.path.exists(path), "%s stays: an open task, a notice under 7 days, the owner's, issues" % path)
        self.assertTrue(os.path.isfile(os.path.join(self.mail, "builders", "2026-11-01-orchestrator-clock-t2-package",
                                                    "README.md")), "a package folder is never moved")

    def test_a_non_letter_is_reported_and_left(self):
        out = "\n".join(fleetmail.sweep(self.config(), apply=True))
        self.assertIn("builders: not a letter, left as it is: .pytest_cache/", out)
        self.assertIn("builders: not a letter, left as it is: stray.txt", out)
        self.assertNotIn("2026-11-01-orchestrator-clock-t2-package", out, "a package folder is no stray")
        self.assertTrue(os.path.isdir(os.path.join(self.mail, "builders", ".pytest_cache", "v")))

    def test_a_package_is_known_by_its_name_and_keeps_its_cover_letter(self):
        # the review of #22, item 4: the protocol's package is a folder named like a letter, its cover letter of the same
        # name beside it; no README needed. It is no stray, and its cover letter stays even about a closed task
        pkg = os.path.join(self.mail, "builders", "2026-11-03-orchestrator-clock-t2-wo-%d-package" % 7)
        os.makedirs(pkg)
        with open(os.path.join(pkg, "spec.md"), "w") as h:
            h.write("the package's own file\n")
        cover = self.put("builders", "2026-11-03-orchestrator-clock-t2-wo-%d-package.md" % 7, "a fix in your repo")
        out = "\n".join(fleetmail.sweep(self.config(), apply=True))
        self.assertNotIn("not a letter, left as it is: 2026-11-03-orchestrator-clock-t2-wo-%d-package/" % 7, out)
        self.assertTrue(os.path.exists(cover), "the cover letter stays beside its folder")
        self.assertTrue(os.path.isdir(pkg))
        self.assertTrue(self.moved(self.closed), "a closed task's plain letter still goes")

    def test_v17_7_a_package_holding_a_generated_file_is_a_package_like_any(self):
        # v17.7 (K3): the order carries names.json in its package; the sweep knows it as a package and moves nothing
        pkg = os.path.join(self.mail, "builders", "2026-11-03-orchestrator-clock-t2-names")
        os.makedirs(pkg)
        with open(os.path.join(pkg, "names.json"), "w") as h:
            h.write('{"table": []}\n')
        cover = self.put("builders", "2026-11-03-orchestrator-clock-t2-names.md", "a work package: the tests stage")
        out = "\n".join(fleetmail.sweep(self.config(), apply=True))
        self.assertNotIn("names.json", out)
        self.assertNotIn("not a letter, left as it is: 2026-11-03-orchestrator-clock-t2-names/", out)
        self.assertTrue(os.path.isfile(os.path.join(pkg, "names.json")))
        self.assertTrue(os.path.exists(cover))

    def test_the_days(self):
        out = "\n".join(fleetmail.sweep(self.config(), apply=False, days=1))
        self.assertIn("2026-11-12-vault-today.md  a notice", out)

    def test_never_over_a_letter_already_filed(self):
        with open(os.path.join(self.mail, "builders", "handled", os.path.basename(self.closed)), "w") as h:
            h.write("an older copy\n")
        out = "\n".join(fleetmail.sweep(self.config(), apply=True))
        self.assertTrue(os.path.exists(self.closed))
        self.assertIn("left: handled/ already holds 2026-11-01-orchestrator-clock-t2-wo-%d-tests-stage.md" % 7, out)
        self.assertNotIn(os.path.basename(self.closed), [r["letter"] for r in self.record()])

    def test_the_command(self):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        env["FACTORY_TOML"] = self.toml
        factory = os.path.join(T.KIT, "bin", "factory")
        r = subprocess.run([factory, "mail", "sweep"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("a dry run", r.stdout)
        self.assertTrue(os.path.exists(self.closed))
        r = subprocess.run([factory, "mail", "sweep", "--apply", "--days", "3"], capture_output=True, text=True, env=env,
                           timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.moved(self.closed))
        self.assertTrue(self.moved(self.fresh) is False)
        for bad in (["mail"], ["mail", "sweep", "--days"], ["mail", "sweep", "--days", "-1"], ["mail", "sweep", "--now"]):
            r = subprocess.run([factory] + bad, capture_output=True, text=True, env=env, timeout=60)
            self.assertEqual(r.returncode, 2, (bad, r.stdout, r.stderr))
        env["CLAUDECODE"] = "1"
        r = subprocess.run([factory, "mail", "sweep", "--apply"], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 2, "an agent's session never runs the owner's command")


class OldNames(Sweep):
    """v17.3 (K4): `factory mail sweep --old-names` moves each letter at an old name's top (an agent's aliases, the
    millwright's stem) into the current mailbox's top, same file name, never over one there; a record line each, rule
    `old-name`; a dry run unless --apply. The watcher's first-run cutoff spares what it moved.

    v19.3 (K1): the aliased agent was the orchestrator, whose table the kit now reads as retired (it is sent nothing);
    the same old name is the inspector's here (assessor), an agent letters still reach."""

    def setUp(self):
        super().setUp()
        self.settings(EXTRA.replace('[agents.orchestrator]\ntype = "orchestrator"\n',
                                    '[agents.assessor]\ntype = "inspector"\naliases = ["conductor"]\n'))
        self.there = self.put("assessor", "2026-11-12-vault-today.md", "awareness, no action", age=2)
        self.a = self.put("conductor", "2026-11-03-builders-a-spec-point.md", "a decision", age=3)
        self.b = self.put("conductor", "2026-11-04-builders-another.md", "a reply", age=2)
        self.taken = self.put("conductor", "2026-11-12-vault-today.md", "a reply")          # assessor/ has one
        self.fault = self.put("wright", "2026-11-05-builders-a-fault.md", "a fix in the kit")

    def test_a_dry_run_lists_and_moves_nothing(self):
        out = "\n".join(fleetmail.sweep(self.config(), old_names=True))
        self.assertIn("a dry run", out)
        self.assertIn("conductor -> assessor: 2026-11-03-builders-a-spec-point.md", out)
        self.assertIn("wright -> issues: 2026-11-05-builders-a-fault.md", out)
        self.assertTrue(os.path.exists(self.a))
        self.assertEqual(self.record(), [])

    def test_apply_moves_each_to_the_current_mailbox_s_top_never_over_one(self):
        out = "\n".join(fleetmail.sweep(self.config(), apply=True, old_names=True))
        for path, box in ((self.a, "assessor"), (self.b, "assessor"), (self.fault, "issues")):
            with self.subTest(letter=os.path.basename(path)):
                self.assertFalse(os.path.exists(path))
                self.assertTrue(os.path.isfile(os.path.join(self.mail, box, os.path.basename(path))))
        self.assertTrue(os.path.exists(self.taken), "never over a letter of the same name")
        self.assertIn("left: assessor/ already holds 2026-11-12-vault-today.md", out)
        with open(os.path.join(self.mail, "assessor", "2026-11-12-vault-today.md")) as h:
            self.assertIn("awareness, no action", h.read(), "the one there is untouched")
        got = sorted((r["mailbox"], r["letter"], r["rule"], r["from"]) for r in self.record())
        self.assertEqual(got, [("assessor", "2026-11-03-builders-a-spec-point.md", "old-name", "conductor"),
                               ("assessor", "2026-11-04-builders-another.md", "old-name", "conductor"),
                               ("issues", "2026-11-05-builders-a-fault.md", "old-name", "wright")])

    def test_the_command_line(self):
        with self.assertRaises(fleetmail.lib().Refused):
            fleetmail.parse(["sweep", "--old-names", "--days", "x"])
        self.assertEqual(fleetmail.parse(["sweep", "--old-names", "--apply"]), (True, fleetmail.DAYS, True))
        self.assertEqual(fleetmail.parse(["sweep"]), (False, fleetmail.DAYS, False))

    def test_a_moved_letter_is_poked_about_once_despite_the_first_run_cutoff(self):
        import fleetwatch
        fleetmail.sweep(self.config(), apply=True, old_names=True)
        os.makedirs(os.path.join(self.root, "_tools", "watch"), exist_ok=True)
        with open(os.path.join(self.root, "_tools", "watch", "started.json"), "w") as h:
            json.dump({"t": time.time()}, h)                       # the watcher started after these were written
        poked = []
        now = time.time()
        for i in range(2):
            fleetwatch.mail_pass(self.config(), now + i * 60, lanes={"assessor": {"last_call": now - 3600}},
                                 poke=lambda s, line: poked.append((s, line)), running=lambda s: s == "assessor",
                                 gate_shut=lambda: False, reads=set(), read_times={}, auth_check=lambda: None)
        self.assertEqual(len(poked), 1, poked)
        self.assertEqual(poked[0][0], "assessor")
        self.assertIn("a-spec-point", poked[0][1])


if __name__ == "__main__":
    unittest.main()
