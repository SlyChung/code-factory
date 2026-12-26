#!/usr/bin/env python3
"""Tests for the inbox drain (the Stop hook). Standard library only.

Every case builds a throwaway factory: a copy of the kit's hooks, a factory.toml naming a temporary root, a
mail folder and a usage meter. The hook copy runs as a process, exactly as Claude Code runs it, so nothing
real is read or written. The usage gate's clock is fixed (FACTORY_GATE_NOW).

Usage: python3 -m unittest discover -s hooks/drain_inbox/tests   (or through tests/test_hooks.py)
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest

HOOKS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOW = 1_800_000_000
FUT = NOW + 86400
AGENT = "builders"


def reading(used, resets=FUT, observed=NOW - 30):
    return {"used_percentage": used, "resets_at": resets, "observed_at": observed}


class Factory:
    """A sandbox: kit copy at <sb>/kit, project root at <sb>/root, config at <sb>/factory.toml."""

    def __init__(self, sb, meter, threshold=None, gate_module=True, mail=True, extra_toml=""):
        self.sb = tempfile.mkdtemp(dir=sb)
        self.kit = os.path.join(self.sb, "kit")
        shutil.copytree(HOOKS, os.path.join(self.kit, "hooks"), ignore=shutil.ignore_patterns("tests", "__pycache__"))
        os.makedirs(os.path.join(self.kit, "bin"))
        for mod in ("mailclosed.py", "vaultnotes.py"):          # v17.1 (K4): the closed-task test the drain shares
            shutil.copy(os.path.join(os.path.dirname(HOOKS), "bin", mod), os.path.join(self.kit, "bin", mod))
        if not gate_module:
            os.remove(os.path.join(self.kit, "hooks", "usage_gate", "meter_status.py"))
        self.root = os.path.join(self.sb, "root")
        self.inbox = os.path.join(self.root, "mail", AGENT)
        os.makedirs(os.path.join(self.inbox, "handled"))
        os.makedirs(os.path.join(self.root, "mail", "all"))
        if mail:
            self.letter("2026-10-05-other-hello.md", "**From:** other\n**To:** builders\n**Subject:** hello\n")
        self.meter = os.path.join(self.root, "tools", "usage", "meter.json")
        os.makedirs(os.path.dirname(self.meter))
        if meter is not None:
            self.set_meter(meter)
        gate = "" if threshold is None else "threshold = %s\n" % threshold
        self.toml = os.path.join(self.sb, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(
                '[project]\nname = "Toy"\nroot = "%s"\n\n[owner]\nname = "Owner"\n\n'
                '[layout]\nvault = "docs/vault"\ncorrespondence = "mail"\nbroadcast = "all"\ntools_dir = "tools"\n\n'
                '[vault]\nrules_page = "rules.md"\n\n[gate]\n%s\n'
                '[agents.builders]\ntype = "trade"\n\n[agents.orchestrator]\ntype = "orchestrator"\n%s'
                % (self.root, gate, extra_toml))

    def letter(self, name, text, folder=None):
        path = os.path.join(folder or self.inbox, name)
        with open(path, "w") as h:
            h.write(text)
        return path

    def set_meter(self, meter):
        with open(self.meter, "w") as h:
            h.write(meter if isinstance(meter, str) else json.dumps(meter))

    def run(self, session="s1", agent=AGENT, now=NOW, toml=None, flag=False):
        """flag: the file is named by --config, as the settings templates do, and FACTORY_TOML is unset."""
        env = dict(os.environ, FACTORY_TOML=toml or self.toml, XDG_STATE_HOME=os.path.join(self.sb, "state"), HOME=self.sb)
        env.pop("FACTORY_GATE_NOW", None)
        if flag:
            env.pop("FACTORY_TOML")
        if now is not None:
            env["FACTORY_GATE_NOW"] = str(now)
        argv = ["bash", os.path.join(self.kit, "hooks", "drain_inbox", "drain-inbox.sh")]
        argv += (["--config", toml or self.toml] if flag else []) + ([agent] if agent else [])
        r = subprocess.run(argv, input=json.dumps({"session_id": session}), capture_output=True, text=True, env=env, timeout=60)
        return r.returncode, r.stderr

    def snapshot(self):
        """Every path under the mail folder, with its content: the drain must never change it."""
        out = {}
        for d, _, files in os.walk(os.path.join(self.root, "mail")):
            for f in files:
                p = os.path.join(d, f)
                out[p] = open(p).read()
        return out


class DrainCase(unittest.TestCase):
    def setUp(self):
        self.sb = tempfile.mkdtemp(prefix="drain_")
        self.addCleanup(shutil.rmtree, self.sb, True)

    def factory(self, meter=reading(10), **kw):
        return Factory(self.sb, meter, **kw)


class TestMail(DrainCase):
    def test_unread_mail_blocks_the_stop_and_quotes_headers(self):
        f = self.factory()
        code, err = f.run()
        self.assertEqual(code, 2, err)
        self.assertIn("UNREAD CORRESPONDENCE", err)
        self.assertIn("== Mail addressed to you (1) ==", err)
        self.assertIn("**Subject:** hello", err)

    def test_a_letter_named_with_its_task_is_listed_by_name(self):
        f = self.factory()
        f.letter("2026-10-29-boss-clock-t2-lock-timeout.md", "**From:** boss\n**Subject:** lock\n**Asking for:** a reply\n")
        code, err = f.run()
        self.assertEqual(code, 2, err)
        self.assertIn("2026-10-29-boss-clock-t2-lock-timeout.md", err)
        self.assertIn("== Mail addressed to you (2) ==", err)

    def test_the_rules_lines_come_from_the_settings(self):
        f = self.factory(extra_toml="\n[caps]\nletter = 250\n")
        code, err = f.run()
        self.assertIn("250 words maximum", err)
        self.assertIn("in the vault rules.md", err)
        self.assertIn("all/ are edited in place", err)
        self.assertIn(os.path.join(f.kit, "method", "how-the-factory-works.md"), err)

    def test_config_names_the_file_without_the_environment(self):
        f = self.factory()
        code, err = f.run(flag=True)
        self.assertEqual(code, 2, err)
        self.assertIn("UNREAD CORRESPONDENCE", err)
        code, err = f.run(flag=True, session="s2", toml=os.path.join(self.sb, "missing.toml"))
        self.assertEqual(code, 1, err)
        self.assertIn("could not be read", err)

    def test_a_second_stop_in_the_same_session_does_not_resurface(self):
        f = self.factory()
        self.assertEqual(f.run()[0], 2)
        code, err = f.run()
        self.assertEqual(code, 0, err)
        self.assertNotIn("UNREAD", err)

    def test_a_new_session_is_told_again(self):
        f = self.factory()
        f.run(session="s1")
        self.assertEqual(f.run(session="s2")[0], 2)

    def test_no_mail_is_silent(self):
        code, err = self.factory(mail=False).run()
        self.assertEqual((code, err.strip()), (0, ""))

    def test_handled_mail_is_not_outstanding(self):
        f = self.factory(mail=False)
        f.letter("2026-10-01-other-old.md", "**From:** other\n", folder=os.path.join(f.inbox, "handled"))
        self.assertEqual(f.run()[0], 0)

    def test_header_lines_setting_limits_the_quote(self):
        f = self.factory(mail=False, extra_toml="\n[drain]\nheader_lines = 2\n")
        f.letter("2026-10-05-other-x.md", "**From:** other\n**To:** builders\n**Subject:** third line\n")
        code, err = f.run()
        self.assertIn("**To:** builders", err)
        self.assertNotIn("third line", err)

    def test_max_listed_caps_the_quote(self):
        f = self.factory(mail=False, extra_toml="\n[drain]\nmax_listed = 2\n")
        for i in range(4):
            f.letter("2026-10-0%d-other-n%d.md" % (i + 1, i), "**From:** other\n**Subject:** n%d\n" % i)
        code, err = f.run()
        self.assertEqual(code, 2)
        self.assertIn("... and 2 more", err)
        self.assertNotIn("**Subject:** n3", err)

    def test_the_session_ceiling_lets_the_stop_through(self):
        f = self.factory(mail=False, extra_toml="\n[drain]\nmax_surfaced = 2\n")
        for i in range(3):
            f.letter("2026-10-0%d-other-c%d.md" % (i + 1, i), "**From:** other\n")
        self.assertEqual(f.run()[0], 2)
        f.letter("2026-10-09-other-late.md", "**From:** other\n")
        code, err = f.run()
        self.assertEqual(code, 0, err)
        self.assertIn("ceiling of 2", err)

    def test_recent_broadcast_surfaces_and_an_old_one_does_not(self):
        f = self.factory(mail=False)
        bcast = os.path.join(f.root, "mail", "all")
        f.letter("2026-10-05-vault-new.md", "**From:** vault\n**Subject:** fresh\n", folder=bcast)
        old = f.letter("2026-01-01-vault-old.md", "**From:** vault\n**Subject:** stale\n", folder=bcast)
        week_ago = time.time() - 30 * 86400
        os.utime(old, (week_ago, week_ago))
        code, err = f.run()
        self.assertEqual(code, 2)
        self.assertIn("fresh", err)
        self.assertNotIn("stale", err)

    def test_the_drain_never_writes_to_the_mail_folder(self):
        f = self.factory()
        before = f.snapshot()
        f.run()
        f.run()
        self.assertEqual(f.snapshot(), before)


class TestResurface(DrainCase):
    """v16.8 (K1): a letter still outstanding drain.resurface_minutes (30) after it was last surfaced in this session is
    surfaced again; not before. Each surfacing is a line of the session's ledger, with its time, so max_surfaced still
    caps them: no loop."""

    def seen(self, f, session="s1"):
        import glob
        found = glob.glob(os.path.join(f.sb, "state", "**", "*.%s.seen" % session), recursive=True)
        self.assertEqual(len(found), 1, found)
        return found[0]

    def age(self, f, minutes):
        """Every mail line of the ledger, as surfaced `minutes` ago."""
        path = self.seen(f)
        with open(path) as h:
            lines = h.read().splitlines()
        when = int(time.time()) - minutes * 60
        with open(path, "w") as h:
            for line in lines:
                h.write((line.split(" ")[0] + " %d" % when if line.startswith("mail:") else line) + "\n")

    def test_a_letter_still_waiting_is_surfaced_again_after_30_minutes_and_not_before(self):
        f = self.factory()
        self.assertEqual(f.run()[0], 2)
        self.age(f, 29)
        code, err = f.run()
        self.assertEqual(code, 0, err)
        self.age(f, 31)
        code, err = f.run()
        self.assertEqual(code, 2, err)
        self.assertIn("2026-10-05-other-hello.md", err)
        self.assertEqual(f.run()[0], 0, "and then not again for another 30 minutes")

    def test_a_handled_letter_is_not_surfaced_again(self):
        f = self.factory()
        f.run()
        os.rename(os.path.join(f.inbox, "2026-10-05-other-hello.md"),
                  os.path.join(f.inbox, "handled", "2026-10-05-other-hello.md"))
        self.age(f, 31)
        self.assertEqual(f.run()[0], 0)

    def test_the_setting(self):
        f = self.factory(extra_toml="\n[drain]\nresurface_minutes = 10\n")
        f.run()
        self.age(f, 9)
        self.assertEqual(f.run()[0], 0)
        self.age(f, 11)
        self.assertEqual(f.run()[0], 2)

    def test_the_ceiling_still_holds(self):
        f = self.factory(extra_toml="\n[drain]\nmax_surfaced = 2\n")
        f.run()
        for _ in range(3):
            self.age(f, 31)
            code, err = f.run()
        self.assertEqual(code, 0, err)
        self.assertIn("ceiling of 2", err)


TASK = """---
type: task
id: {id}
goal: "[[clock-g1]]"
component: store
rank: 1
state: {state}
replaces: []
orders: [{orders}]
tags: [task]
---

# {id} · A task

## Requirements

- It works. ^{id}-r1
"""


class TestFinished(DrainCase):
    """v17.1 (K4): at every stop, the letters at the top of the inbox about a closed task (mailclosed.py: the board says
    done) and the notices older than drain.notice_days (1) are listed under "finished, file these", one line each. Not
    once per session: they are safe to file, so repeating them costs nothing. They are not quoted as new mail."""

    def board(self, f):
        tasks = os.path.join(f.root, "docs", "vault", "Board", "Tasks")
        os.makedirs(tasks)
        for tid, state, orders in (("clock-t2", "done", "job-7"), ("clock-t3", "open", "")):
            with open(os.path.join(tasks, tid + ".md"), "w") as h:
                h.write(TASK.format(id=tid, state=state, orders=orders))

    def old(self, path, days):
        t = time.time() - days * 86400
        os.utime(path, (t, t))

    def factory(self, **kw):
        kw.setdefault("extra_toml", '\n[mail]\nwo_prefix = "job"\n')
        f = super().factory(mail=False, **kw)
        self.board(f)
        return f

    def test_a_closed_task_s_letters_at_every_stop_one_line_each(self):
        f = self.factory()
        f.letter("2026-11-01-orchestrator-clock-t2-wo-%d-tests-stage.md" % 7, "**From:** orchestrator\n**Asking for:** a fix in your repo\n")
        f.letter("2026-11-02-orchestrator-held.md", "**From:** orchestrator\n**Subject:** JOB-7 held\n**Asking for:** a reply\n")
        f.letter("2026-11-03-orchestrator-clock-t3-code-stage.md", "**From:** orchestrator\n**Asking for:** a fix in your repo\n")
        for session in ("s1", "s1", "s1"):
            code, err = f.run(session=session)
            self.assertEqual(code, 2, err)
            self.assertIn("finished, file these (2)", err.lower())
            self.assertIn("2026-11-01-orchestrator-clock-t2-wo-%d-tests-stage.md · about a closed task: clock-t2 done" % 7, err)
            self.assertIn("2026-11-02-orchestrator-held.md · about a closed task: job-7 (clock-t2) done", err)
        self.assertNotIn("--- %s" % os.path.join(f.inbox, "2026-11-01-orchestrator-clock-t2-wo-%d-tests-stage.md" % 7), err,
                         "not quoted as mail")
        self.assertNotIn("clock-t3-code-stage.md ·", err, "an open task's letter is not finished")

    def test_a_notice_once_it_is_older_than_a_day(self):
        f = self.factory()
        old = f.letter("2026-11-01-vault-broadcast.md", "**From:** vault\n**Asking for:** awareness, no action\n")
        self.old(old, 1.5)
        new = f.letter("2026-11-03-vault-today.md", "**From:** vault\n**Asking for:** nothing now\n")
        self.old(new, 0.5)
        code, err = f.run()
        self.assertEqual(code, 2, err)
        self.assertIn("2026-11-01-vault-broadcast.md · a notice: awareness, no action", err)
        self.assertNotIn("2026-11-03-vault-today.md ·", err)
        self.assertIn("--- %s" % new, err, "a new notice is mail like any other")

    def test_two_headings_a_closed_task_s_letters_unread_or_not_a_notice_read_first(self):
        # the review of #22, item 2: a notice is read, then filed; only a closed task's letters are filed unread or not
        f = self.factory()
        f.letter("2026-11-01-orchestrator-clock-t2-done.md", "**From:** orchestrator\n**Asking for:** a reply\n")
        old = f.letter("2026-11-01-vault-broadcast.md", "**From:** vault\n**Asking for:** awareness, no action\n")
        self.old(old, 1.5)
        code, err = f.run()
        self.assertEqual(code, 2, err)
        closed = err.split("About a closed task: move each to handled/, unread or not (1)", 1)
        self.assertEqual(len(closed), 2, err)
        part, notices = closed[1].split("Notices: read each, then move it to handled/ (1)", 1)
        self.assertIn("2026-11-01-orchestrator-clock-t2-done.md · about a closed task", part)
        self.assertNotIn("broadcast", part)
        self.assertIn("2026-11-01-vault-broadcast.md · a notice: awareness, no action", notices)
        self.assertNotIn("unread or not", notices, "a notice is never filed unread")

    def test_v17_7_a_package_holding_a_generated_file_is_delivered_by_its_cover_letter(self):
        # v17.7 (K3): the drain lists the root: the cover letter is the delivery; the file inside is part of the package
        f = self.factory()
        cover = f.letter("2026-11-01-orchestrator-clock-t2-names.md",
                         "**From:** orchestrator\n**Asking for:** a work package: the tests stage\n")
        os.makedirs(cover[:-3])
        f.letter("names.json", '{"table": []}\n', folder=cover[:-3])
        code, err = f.run()
        self.assertEqual(code, 2, err)
        self.assertIn("2026-11-01-orchestrator-clock-t2-names.md", err)
        self.assertNotIn("names.json", err)

    def test_a_cover_letter_beside_its_package_is_not_listed(self):
        # the review of #22, item 4: filed, it would leave its package folder looking undelivered
        f = self.factory()
        cover = f.letter("2026-11-01-orchestrator-clock-t2-package.md", "**From:** orchestrator\n**Asking for:** a reply\n")
        os.makedirs(cover[:-3])
        code, err = f.run()
        self.assertNotIn("clock-t2-package.md ·", err)

    def test_the_setting(self):
        f = self.factory(extra_toml='\n[mail]\nwo_prefix = "job"\n\n[drain]\nnotice_days = 3\n')
        old = f.letter("2026-11-01-vault-broadcast.md", "**From:** vault\n**Asking for:** awareness, no action\n")
        self.old(old, 2)
        code, err = f.run()
        self.assertNotIn("finished, file these", err.lower())
        self.old(old, 4)
        code, err = f.run(session="s2")
        self.assertIn("2026-11-01-vault-broadcast.md · a notice", err)

    def test_nothing_left_but_finished_letters_still_blocks_and_never_touches_the_mail(self):
        f = self.factory()
        f.letter("2026-11-01-orchestrator-clock-t2-done.md", "**From:** orchestrator\n**Asking for:** a reply\n")
        before = f.snapshot()
        code, err = f.run()
        self.assertEqual(code, 2, err)
        self.assertIn("move each to handled/", err)
        self.assertEqual(f.snapshot(), before)

    def test_its_own_letter_and_an_unreadable_vault(self):
        f = self.factory()
        f.letter("2026-11-01-builders-clock-t2-my-report.md", "**From:** builders\n**Asking for:** a reply\n")
        self.assertEqual(f.run()[0], 0, "a letter it filed itself is not its mail")
        shutil.rmtree(os.path.join(f.root, "docs", "vault"))
        f.letter("2026-11-01-orchestrator-clock-t2-done.md", "**From:** orchestrator\n**Asking for:** a reply\n")
        code, err = f.run(session="s2")
        self.assertEqual(code, 2, err)
        self.assertNotIn("finished, file these", err.lower(), "no board, nothing closed: it is mail like any other")


class TestNudge(DrainCase):
    """v14, K3: no agent but the vault writes to the owner. One that files in the owner's mailbox today is nudged toward
    the vault, once per letter; the letter stays as it is (method/working-with-the-owner.md)."""

    def owner_letter(self, f, sender, day=None):
        import datetime
        day = day or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        box = os.path.join(f.root, "mail", "owner")
        os.makedirs(os.path.join(box, "handled"), exist_ok=True)
        return f.letter("%s-%s-a-question.md" % (day, sender), "**From:** %s\n**To:** owner\n**Asking for:** a reply\n" % sender,
                        folder=box)

    def test_a_trade_that_writes_to_the_owner_is_nudged_once(self):
        f = self.factory(mail=False)
        path = self.owner_letter(f, AGENT)
        code, err = f.run()
        self.assertEqual(code, 2, err)
        self.assertIn(os.path.basename(path), err)
        self.assertIn("No agent but the vault writes to the owner", err)
        self.assertIn("the vault", err)
        self.assertEqual(f.run()[0], 0)
        self.assertTrue(os.path.isfile(path), "the letter stays where it was filed")

    def test_with_mail_it_is_one_continuation(self):
        f = self.factory()
        self.owner_letter(f, AGENT)
        code, err = f.run()
        self.assertEqual(code, 2)
        self.assertIn("hello", err)
        self.assertIn("No agent but the vault writes to the owner", err)

    def test_the_vault_is_not_nudged(self):
        f = self.factory(mail=False, extra_toml='\n[agents.keeper]\ntype = "vault"\n')
        os.makedirs(os.path.join(f.root, "mail", "keeper", "handled"))
        self.owner_letter(f, "keeper")
        self.assertEqual(f.run(agent="keeper")[0], 0)

    def test_another_day_s_letter_or_another_sender_s_is_not_nudged(self):
        f = self.factory(mail=False)
        self.owner_letter(f, AGENT, day="2026-01-02")
        self.owner_letter(f, "orchestrator")
        self.assertEqual(f.run()[0], 0)


class TestMillwright(DrainCase):
    """v14, K2: the millwright is a standing session; its inbox is the factory's issues mailbox, where its own reports
    are filed too, and those are not mail to it."""

    def test_its_inbox_is_issues_and_its_own_reports_are_not_unread(self):
        f = self.factory(mail=False, extra_toml='\n[agents.wright]\ntype = "millwright"\n')
        issues = os.path.join(f.root, "mail", "issues")
        os.makedirs(os.path.join(issues, "handled"))
        f.letter("2026-11-03-wright-the-fence-refuses-x.md", "**From:** wright\n**Asking for:** a fix in the kit\n", folder=issues)
        self.assertEqual(f.run(agent="wright")[0], 0, "its own report is not mail to it")
        f.letter("2026-11-03-builders-a-stale-line.md", "**From:** builders\n**Asking for:** a rules edit\n", folder=issues)
        code, err = f.run(agent="wright", session="s2")
        self.assertEqual(code, 2, err)
        self.assertIn("a-stale-line", err)
        self.assertNotIn("the-fence-refuses-x", err)
        self.assertNotIn("NO INBOX", err)


    def test_v17_4_a_letter_at_the_top_is_surfaced_and_one_waiting_on_the_kit_is_not(self):
        """v17.4 (K2, K3): the drain nudges the millwright for letters at the top of issues, as any agent; a letter in
        issues/waiting/ (diagnosed and reported, waiting on a release) is not mail to it. The install report it writes to
        the owner stays outside the owner-mailbox nudge (NUDGE 0), as before."""
        f = self.factory(mail=False, extra_toml='\n[agents.wright]\ntype = "millwright"\n')
        issues = os.path.join(f.root, "mail", "issues")
        os.makedirs(os.path.join(issues, "handled"))
        os.makedirs(os.path.join(issues, "waiting"))
        f.letter("2026-11-03-builders-the-fence-refuses-x.md", "**From:** builders\n**Asking for:** a fix in the kit\n",
                 folder=os.path.join(issues, "waiting"))
        self.assertEqual(f.run(agent="wright")[0], 0, "a letter waiting on the kit is not mail")
        f.letter("2026-11-04-readers-a-stale-line.md", "**From:** readers\n**Asking for:** a rules edit\n", folder=issues)
        code, err = f.run(agent="wright", session="s2")
        self.assertEqual(code, 2, err)
        self.assertIn("a-stale-line", err)
        self.assertNotIn("the-fence-refuses-x", err)
        import sys
        sys.path[:0] = [HOOKS, os.path.join(HOOKS, "drain_inbox")]
        import factory_config
        import drain_settings
        self.assertEqual(drain_settings.settings(factory_config.load(f.toml), "wright")["NUDGE"], 0)


class TestFormat(DrainCase):
    """v15.2 (K5): an agent that filed a letter today not in the protocol's header block (YAML front matter, or none)
    is shown the template path, once per letter; the letter stays as it is. Every agent, the vault and the millwright
    included."""

    def setUp(self):
        super().setUp()
        import datetime
        self.today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    def wright(self):
        f = self.factory(mail=False, extra_toml='\n[agents.wright]\ntype = "millwright"\n')
        os.makedirs(os.path.join(f.root, "mail", "issues", "handled"))
        os.makedirs(os.path.join(f.root, "mail", "owner", "handled"))
        return f

    def test_a_front_matter_letter_brings_the_template_path_once(self):
        f = self.wright()
        path = f.letter("%s-wright-install-report.md" % self.today, "---\nfrom: wright\nto: owner\nsubject: x\n---\n\nBody\n",
                        folder=os.path.join(f.root, "mail", "owner"))
        before = f.snapshot()
        code, err = f.run(agent="wright")
        self.assertEqual(code, 2, err)
        self.assertIn(os.path.basename(path), err)
        self.assertIn("not in the protocol's header block", err)
        self.assertIn(os.path.join(f.kit, "mail", "templates"), err)
        self.assertEqual(f.run(agent="wright")[0], 0, "once per letter")
        self.assertEqual(f.snapshot(), before, "the letter stays as it is")

    def test_a_run_request_is_no_letter(self):
        # v21.11: `factory board run` writes it, with front matter; the stop was held for it, as unread mail
        f = self.wright()
        for folder in ("runs", "runs/handled"):
            os.makedirs(os.path.join(f.root, "mail", folder), exist_ok=True)
            f.letter("%s-wright-%s-a-request.md" % (self.today, folder.replace("/", "-")), "---\ntask: t1\n---\n",
                     folder=os.path.join(f.root, "mail", folder))
        self.assertEqual(f.run(agent="wright"), (0, ""))

    def test_a_letter_in_the_protocol_s_block_brings_nothing(self):
        f = self.wright()
        f.letter("%s-wright-install-report.md" % self.today, "**From:** wright\n**To:** owner\n**Asking for:** awareness\n",
                 folder=os.path.join(f.root, "mail", "owner"))
        self.assertEqual(f.run(agent="wright")[0], 0)

    def test_another_day_s_or_another_sender_s_brings_nothing(self):
        f = self.wright()
        f.letter("2026-01-02-wright-old.md", "---\nfrom: wright\n---\n", folder=os.path.join(f.root, "mail", "owner"))
        f.letter("%s-builders-x.md" % self.today, "---\nfrom: builders\n---\n", folder=os.path.join(f.root, "mail", "owner"))
        self.assertEqual(f.run(agent="wright")[0], 0)


class TestMissing(DrainCase):
    def test_no_inbox_is_loud(self):
        code, err = self.factory().run(agent="nobody")
        self.assertEqual(code, 2)
        self.assertIn("NO INBOX", err)

    def test_a_retired_mailbox_lets_the_stop_through(self):
        f = self.factory()
        os.makedirs(os.path.join(f.root, "mail", "_frozen", "gone"))
        code, err = f.run(agent="gone")
        self.assertEqual(code, 0)
        self.assertIn("is retired", err)

    def test_no_agent_argument_lets_the_stop_through(self):
        code, err = self.factory().run(agent=None)
        self.assertEqual(code, 0)
        self.assertIn("no agent name", err)

    def test_unreadable_settings_report_and_do_not_block(self):
        f = self.factory()
        with open(f.toml, "w") as h:
            h.write("[project\nbroken")
        code, err = f.run()
        self.assertEqual(code, 1, err)
        self.assertIn("could not be read", err)
        self.assertNotIn("UNREAD", err)

    def test_a_missing_factory_toml_reports_and_does_not_block(self):
        f = self.factory()
        code, err = f.run(toml=os.path.join(f.sb, "absent.toml"))
        self.assertEqual(code, 1, err)


class TestGate(DrainCase):
    """While the usage gate is shut, the drain holds the mail and lets the turn end."""

    def test_gated_with_mail_ends_the_turn_with_one_line(self):
        f = self.factory(reading(95))
        code, err = f.run()
        self.assertEqual(code, 0)
        self.assertEqual(err.strip(), "Factory stopped at 95%: mail held until it resumes.")

    def test_held_mail_is_not_marked_seen_and_surfaces_when_the_gate_opens(self):
        f = self.factory(reading(95))
        f.run()
        code, err = f.run()
        self.assertEqual(code, 0)
        self.assertNotIn("UNREAD", err)
        f.set_meter(reading(40, observed=NOW))
        code, err = f.run()
        self.assertEqual(code, 2)
        self.assertIn("hello", err)

    def test_boundaries_and_the_clock(self):
        cases = [
            ("at the threshold", reading(87), 0),
            ("just below", reading(86.9), 2),
            ("window reset exactly now", reading(95, resets=NOW), 2),
            ("one second before the reset", reading(95, resets=NOW + 1), 0),
            ("stale reading at the threshold", reading(95, observed=NOW - 3 * 86400), 0),
            ("stale reading below", reading(50, observed=NOW - 3 * 86400), 2),
        ]
        for label, meter, want in cases:
            with self.subTest(label):
                self.assertEqual(self.factory(meter).run()[0], want)

    def test_the_threshold_setting(self):
        self.assertEqual(self.factory(reading(60), threshold=50).run()[0], 0)
        self.assertEqual(self.factory(reading(95), threshold=97).run()[0], 2)

    def test_an_unreadable_meter_does_not_stand_down(self):
        cases = [("missing", None), ("garbage", "\x00nope{"), ("empty", ""), ("array", "[]"),
                 ("text used", reading("5")), ("over 100", reading(150))]
        for label, meter in cases:
            with self.subTest(label):
                code, err = self.factory(meter).run()
                self.assertEqual(code, 2)
                self.assertIn("UNREAD CORRESPONDENCE", err)

    def test_no_meter_status_installed_does_not_stand_down(self):
        code, err = self.factory(reading(95), gate_module=False).run()
        self.assertEqual(code, 2)
        self.assertIn("UNREAD CORRESPONDENCE", err)

    def test_gated_with_no_mail(self):
        self.assertEqual(self.factory(reading(95), mail=False).run()[0], 0)


if __name__ == "__main__":
    unittest.main()
