"""Item 7, letters awaiting a reply: the rules beyond the fixtures, the headers-only read, what the
collector serves (awaiting, asks, sources.letters, owed spans) and the wire-content rule: no letter body, no subject
outside amelia/, no Asking for / Decision needed text and no path in /api/snapshot, /events or any log.

Temp dirs only; the real correspondence tree is never touched."""
import contextlib
import datetime
import http.client
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from _collector_support import REPO, Clock, Http, Tree, epoch, usage_source, wait_for
import _samples

import history_store as history_store_mod  # noqa: E402  (collector/ is on sys.path via _collector_support)
import letters_source  # noqa: E402

TZ = datetime.timezone(datetime.timedelta(hours=-4))
T0 = epoch(2026, 10, 9, 12, 0, 0)          # 08:00 at -04:00
COLLECTOR_PY = os.path.join(REPO, "collector", "collector.py")
PKG = os.path.join(REPO, "samples", "fleet-monitor-item7-awaiting", "fixtures")


def letter(sender=None, ask=None, decision=None, status=None, reply=None, supersedes=None, subject="S", body="Body.",
           extra=""):
    lines = []
    if sender is not None:
        lines.append("**From:** %s" % sender)
    lines.append("**To:** someone")
    lines.append("**Subject:** %s" % subject)
    for label, v in (("Asking for", ask), ("Decision needed", decision), ("Status", status), ("In reply to", reply),
                     ("Supersedes", supersedes)):
        if v is not None:
            lines.append("**%s:** %s" % (label, v))
    return "\n".join(lines) + "\n" + extra + "\n" + body + "\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="letters-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = os.path.join(self.tmp, "correspondence")
        os.makedirs(self.root)

    def put(self, rel, text, mtime=T0):
        p = os.path.join(self.root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        os.utime(p, (mtime, mtime))
        return p

    def source(self, mailboxes=None):
        return letters_source.LettersSource(self.root, TZ, mailboxes=mailboxes)

    def scan(self, mailboxes=None):
        return self.source(mailboxes).scan()

    def verdict(self, rel, mailboxes=None):
        return self.scan(mailboxes)["verdicts"].get(rel)


class Rules(Base):
    """One case per rule of §3-5 that the fixtures do not already cover."""

    def test_sender_from_the_file_name_when_there_is_no_from(self):
        self.put("claude_alpha/2026-10-09-parcels-x.md", letter(ask="a pick"))
        self.assertEqual(self.scan()["awaiting"]["parcels"][0]["to"], "claude_alpha")

    def test_sender_cut_at_comma_or_paren_lower_cased_and_aliases(self):
        for i, (frm, who) in enumerate((("Orchestrator, for the record", "orchestrator"),
                                        ("`pipeworks` (trade)", "pipeworks"), ("vault_prior", "vault"),
                                        ("memory_trove", "trove"), ("dragline_daemon", "dragline"),
                                        ("sandpit_daemon", "sandpit"))):
            self.put("claude_alpha/2026-10-09-x-%d.md" % i, letter(frm, ask="yes or no"))
        self.assertEqual(sorted(self.scan()["awaiting"]),
                         ["dragline", "orchestrator", "pipeworks", "sandpit", "trove", "vault"])

    def test_a_sender_off_the_roster_is_skipped(self):
        self.put("amelia/2026-10-09-claude_alpha-x.md", letter("claude_alpha (design session with Amelia)", ask="a yes"))
        self.put("claude_alpha/2026-10-09-ghost-x.md", letter("ghost", ask="a yes"))
        res = self.scan()
        self.assertEqual(res["awaiting"], {})
        self.assertEqual(res["verdicts"]["amelia/2026-10-09-claude_alpha-x.md"], "not_agent")

    def test_ask_values_none_nothing_and_stripping(self):
        cases = {"a.md": ("*Nothing*, thanks", "ask_nothing"), "b.md": ("`none`", "ask_nothing"),
                 "c.md": ("  ** nothing", "ask_nothing"),
                 # v17.3 (K2): whole words, and the ask must not go on to ask: this one wants a review
                 "d.md": ("nothing-burger? no: a review", "owed"),
                 "e.md": ("a review of none of it", "owed")}
        for name, (v, _) in cases.items():
            self.put("claude_alpha/" + name, letter("vault", ask=v))
        for name, (_, want) in cases.items():
            self.assertEqual(self.verdict("claude_alpha/" + name), want, name)

    def test_v17_3_a_notice_owes_no_reply(self):
        # v17.3 (K2): the one notice test (bin/mailclosed.is_notice), shared with the watcher, the drain and the sweep
        cases = {"a.md": ("awareness, no action", "ask_nothing"), "b.md": ("No action: the release is out", "ask_nothing"),
                 "c.md": ("For the record", "ask_nothing"), "d.md": ("**FYI**", "ask_nothing"),
                 "e.md": ("for your information, nothing to do", "ask_nothing"),
                 "f.md": ("awareness; the owner's decision on the zone", "owed"), "g.md": ("FYI: a reply by Friday", "owed")}
        for name, (v, _) in cases.items():
            self.put("claude_alpha/" + name, letter("vault", ask=v))
        for name, (_, want) in cases.items():
            self.assertEqual(self.verdict("claude_alpha/" + name), want, name)

    def test_decision_needed_counts_and_one_real_ask_is_enough(self):
        self.put("claude_alpha/a.md", letter("vault", decision="which one"))
        self.put("claude_alpha/b.md", letter("vault", ask="nothing", decision="which one"))
        res = self.scan()
        self.assertEqual(res["verdicts"]["claude_alpha/a.md"], "owed")
        self.assertEqual(res["verdicts"]["claude_alpha/b.md"], "owed")

    def test_status_no_reply_owed_wins_and_status_alone_is_an_ask(self):
        self.put("claude_alpha/a.md", letter("vault", ask="a review", status="Information. No reply owed"))
        self.put("claude_alpha/b.md", letter("vault", status="Waiting on your call"))
        self.put("claude_alpha/c.md", letter("vault"))
        res = self.scan()
        self.assertEqual(res["verdicts"]["claude_alpha/a.md"], "status_no_reply")
        self.assertEqual(res["verdicts"]["claude_alpha/b.md"], "owed")
        self.assertEqual(res["verdicts"]["claude_alpha/c.md"], "no_ask")

    def test_labels_are_case_insensitive(self):
        self.put("claude_alpha/a.md", "**FROM:** vault\n**asking FOR:** a review\n")
        self.assertEqual(self.verdict("claude_alpha/a.md"), "owed")

    def test_reply_rule_prefixes(self):
        self.put("claude_alpha/2026-10-09-vault-a.md", letter("vault", ask="x"))
        self.put("claude_alpha/2026-10-09-vault-b.md", letter("vault", ask="x"))
        self.put("claude_alpha/2026-10-09-vault-c.md", letter("vault", ask="x"))
        self.put("claude_alpha/2026-10-09-vault-d.md", letter("vault", ask="x"))
        self.put("vault/handled/r1.md", letter("claude_alpha", reply="claude_alpha/handled/2026-10-09-vault-a.md"))
        self.put("vault/r2.md", letter("claude_alpha", reply="`2026-10-09-vault-b`"))
        self.put("vault/r3.md", letter("claude_alpha", reply="trove/2026-10-09-vault-c.md"))    # another mailbox
        self.put("vault/r4.md", letter("graph", reply="claude_alpha/2026-10-09-vault-d.md"))   # not from R
        v = self.scan()["verdicts"]
        self.assertEqual([v["claude_alpha/2026-10-09-vault-%s.md" % x] for x in "abcd"],
                         ["answered", "answered", "owed", "owed"])

    def test_a_reply_must_sit_in_the_senders_mailbox(self):
        self.put("claude_alpha/2026-10-09-vault-a.md", letter("vault", ask="x"))
        self.put("graph/r.md", letter("claude_alpha", reply="claude_alpha/2026-10-09-vault-a.md"))
        self.assertEqual(self.verdict("claude_alpha/2026-10-09-vault-a.md"), "owed")

    def test_for_amelia_answers_owners_letters_only(self):
        self.put("amelia/2026-10-09-vault-a.md", letter("vault", ask="x"))
        self.put("claude_alpha/2026-10-09-vault-b.md", letter("vault", ask="x"))
        self.put("vault/r.md", letter("claude_sigma, for Amelia",
                                      reply="amelia/2026-10-09-vault-a.md, claude_alpha/2026-10-09-vault-b.md"))
        v = self.scan()["verdicts"]
        self.assertEqual(v["amelia/2026-10-09-vault-a.md"], "answered")
        self.assertEqual(v["claude_alpha/2026-10-09-vault-b.md"], "owed")

    def test_supersedes_needs_the_same_sender_in_the_same_mailbox(self):
        self.put("claude_alpha/v1.md", letter("graph", ask="a path"), mtime=T0)
        self.put("claude_alpha/v2.md", letter("graph", ask="a path, again", supersedes="v1.md"), mtime=T0 + 60)
        self.put("claude_alpha/w1.md", letter("graph", ask="a path"), mtime=T0)
        self.put("claude_alpha/w2.md", letter("vault", ask="x", supersedes="w1.md"), mtime=T0 + 60)
        self.put("claude_alpha/z1.md", letter("graph", ask="a path"), mtime=T0 + 120)
        self.put("claude_alpha/z0.md", letter("graph", ask="x", supersedes="z1.md"), mtime=T0)        # not later
        v = self.scan()["verdicts"]
        self.assertEqual((v["claude_alpha/v1.md"], v["claude_alpha/v2.md"]), ("superseded", "owed"))
        self.assertEqual(v["claude_alpha/w1.md"], "owed")
        self.assertEqual(v["claude_alpha/z1.md"], "owed")

    def test_since_is_kept_when_a_letter_is_edited(self):
        p = self.put("claude_alpha/a.md", letter("vault", ask="x"), mtime=T0)
        src = self.source()
        self.assertEqual(src.scan()["awaiting"]["vault"][0]["since"], "2026-10-09T08:00:00-04:00")
        with open(p, "a") as f:
            f.write("more\n")
        os.utime(p, (T0 + 3600, T0 + 3600))
        self.assertEqual(src.scan()["awaiting"]["vault"][0]["since"], "2026-10-09T08:00:00-04:00")

    def test_moving_to_handled_or_a_reply_clears_on_the_next_scan(self):
        self.put("claude_alpha/a.md", letter("vault", ask="x"))
        self.put("claude_alpha/b.md", letter("vault", ask="x"))
        src = self.source()
        self.assertEqual(src.scan()["awaiting"]["vault"][0]["count"], 2)
        os.makedirs(os.path.join(self.root, "claude_alpha", "handled"))
        os.rename(os.path.join(self.root, "claude_alpha", "a.md"), os.path.join(self.root, "claude_alpha", "handled", "a.md"))
        self.assertEqual(src.scan()["awaiting"]["vault"][0]["count"], 1)
        self.put("vault/r.md", letter("claude_alpha", reply="b.md"))
        self.assertEqual(src.scan()["awaiting"], {})

    def test_mailboxes_frozen_everybody_new_and_symlinks(self):
        self.put("_frozen/a.md", letter("vault", ask="x"))
        self.put("everybody/a.md", letter("vault", ask="x"))
        self.put(".hidden/a.md", letter("vault", ask="x"))
        target = self.put("claude_alpha/real.md", letter("vault", ask="x"))
        os.symlink(target, os.path.join(self.root, "claude_alpha", "link.md"))
        os.symlink(os.path.join(self.root, "claude_alpha"), os.path.join(self.root, "linkbox"))
        src = self.source()
        res = src.scan()
        self.assertEqual(res["mailboxes"], ["claude_alpha"])
        self.assertEqual(res["awaiting"]["vault"], [{"to": "claude_alpha", "count": 1,
                                                     "since": "2026-10-09T08:00:00-04:00", "oldest_file": None}])
        self.assertEqual(res["skipped"], 0)
        self.put("claude_new/a.md", letter("vault", ask="x"))                         # no configuration needed
        self.assertEqual([r["to"] for r in src.scan()["awaiting"]["vault"]], ["claude_alpha", "claude_new"])

    def test_a_letter_folder_reads_its_readme(self):
        self.put("claude_alpha/2026-10-09-vault-pack/README.md", letter("vault", ask="x"))
        self.put("claude_alpha/2026-10-09-vault-pack/data.md", letter("vault", ask="never read"))
        self.put("claude_alpha/2026-10-09-vault-empty/notes.txt", "x")
        res = self.scan()
        self.assertEqual(res["verdicts"], {"claude_alpha/2026-10-09-vault-pack": "owed"})

    def test_awaiting_mailboxes_limits_judging_not_reading(self):
        self.put("trove/a.md", letter("graph", ask="x"))
        self.put("amelia/2026-10-09-graph-q.md", letter("graph", ask="x"))
        self.put("graph/r.md", letter("amelia", reply="amelia/2026-10-09-graph-q.md"))
        res = self.scan(["amelia"])
        self.assertEqual(res["mailboxes"], ["amelia"])
        self.assertEqual(res["verdicts"], {"amelia/2026-10-09-graph-q.md": "answered"})

    def test_missing_root_is_a_fixed_error(self):
        src = letters_source.LettersSource(os.path.join(self.tmp, "nope"), TZ)
        res = src.scan()
        self.assertEqual(res["awaiting"], {})
        self.assertEqual(src.status(), {"ok": False, "error": "no correspondence directory"})

    def test_loops_of_three_and_amelia_never_in_a_loop(self):
        self.put("orchestrator/2026-10-09-vault-x.md", letter("vault", ask="x"))           # vault waits on orchestrator
        self.put("inspector/2026-10-09-orchestrator-x.md", letter("orchestrator", ask="x"))
        self.put("vault/2026-10-09-inspector-x.md", letter("inspector", ask="x"))
        self.put("amelia/2026-10-09-vault-q.md", letter("vault", ask="x"))
        self.put("vault/2026-10-09-amelia-x.md", letter("amelia", ask="x"))   # amelia is not a roster agent: no edge
        self.put("graph/2026-10-09-trove-x.md", letter("trove", ask="x"))     # one way only: not a loop
        self.assertEqual(self.scan()["loops"], [["inspector", "orchestrator", "vault"]])


class HeadersOnly(Base):
    def test_stops_at_the_first_line_that_is_not_a_header(self):
        p = self.put("claude_alpha/a.md", "**From:** vault\n\n**Subject:** S\nBody line\n**Asking for:** BODY-ASK\n")
        # v17.1 (K4): Subject: is kept too (the closed-task test reads it); nothing below the first body line is
        self.assertEqual(letters_source.read_headers(p), {"from": ["vault"], "subject": ["S"]})
        self.assertEqual(self.verdict("claude_alpha/a.md"), "no_ask")

    def test_at_most_40_lines(self):
        p = self.put("claude_alpha/a.md", "**From:** vault\n" + "\n" * 38 + "**Asking for:** line 40\n")
        self.assertEqual(letters_source.read_headers(p)["asking for"], ["line 40"])
        p = self.put("claude_alpha/b.md", "**From:** vault\n" + "\n" * 39 + "**Asking for:** line 41\n")
        self.assertNotIn("asking for", letters_source.read_headers(p))

    def test_reads_at_most_one_chunk_past_the_headers(self):
        head = "**From:** vault\n**Subject:** S\n**Asking for:** a review\n"
        p = self.put("claude_alpha/a.md", head + "\n" + "BODY-CANARY " * 5000)
        got = []
        real = os.read

        def spy(fd, n):
            b = real(fd, n)
            got.append(b)
            return b
        with mock.patch.object(letters_source.os, "read", spy):
            letters_source.read_headers(p)
        total = sum(len(b) for b in got)
        self.assertLessEqual(total, len(head) + 1 + letters_source.CHUNK)
        self.assertLess(total, 1024)

    def test_never_more_than_the_byte_cap(self):
        p = self.put("claude_alpha/a.md", "**From:** vault\n" + "**Subject:** %s\n" % ("x" * 900) * 30)
        got = []
        real = os.read
        with mock.patch.object(letters_source.os, "read", lambda fd, n: got.append(real(fd, n)) or got[-1]):
            letters_source.read_headers(p)
        self.assertLessEqual(sum(len(b) for b in got), letters_source.MAX_HEADER_BYTES)

    def test_only_new_or_changed_letters_are_read_again(self):
        self.put("claude_alpha/a.md", letter("vault", ask="x"))
        self.put("claude_alpha/b.md", letter("vault", ask="x"))
        src = self.source()
        src.scan()
        calls = []
        real = letters_source.read_headers
        with mock.patch.object(letters_source, "read_headers", lambda p: calls.append(p) or real(p)):
            src.scan()
            self.assertEqual(calls, [])
            self.put("claude_alpha/c.md", letter("vault", ask="x"))
            src.scan()
            self.assertEqual(len(calls), 1)

    def test_what_is_kept_has_no_subject_ask_or_body(self):
        self.put("claude_alpha/a.md", letter("vault", ask="ASK-CANARY", subject="SUBJ-CANARY", body="BODY-CANARY"))
        src = self.source()
        src.scan()
        kept = repr([(k, v[:2], {s: getattr(v[2], s) for s in letters_source.Letter.__slots__})
                     for k, v in src._cache.items()])
        for canary in ("ASK-CANARY", "SUBJ-CANARY", "BODY-CANARY"):
            self.assertNotIn(canary, kept)


def fixture_tree(dst):
    """The sample fixtures with their mtimes, as in test_letters_fixtures."""
    _samples.copy_tree(os.path.join(PKG, "correspondence"), dst)
    for rel, iso in _samples.load("fleet-monitor-item7-awaiting", "fixtures", "mtimes.json").items():
            t = datetime.datetime.fromisoformat(iso).timestamp()
            os.utime(os.path.join(dst, *rel.split("/")), (t, t))


NOW = datetime.datetime.fromisoformat("2026-10-09T09:01:42-04:00").timestamp()


class Served(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.corr = os.path.join(self.t.root, "correspondence")
        fixture_tree(self.corr)
        self.clock = Clock(NOW)
        self.events = []
        self.store = history_store_mod.HistoryStore(":memory:", lambda ts: usage_source.UsageSource(self.t.meter).iso(ts),
                                                    clock=self.clock)
        self.addCleanup(self.store.close)
        self.app = self.t.app(clock=self.clock, mail_dir=os.path.join(self.corr, "amelia"), letters_dir=self.corr,
                              history=self.store)
        real = self.app.broadcast
        self.app.broadcast = lambda e, d: (self.events.append((e, d)), real(e, d))

    def agents(self):
        return {a["id"]: a for a in self.app.snapshot()["agents"]}

    def test_snapshot_awaiting_asks_and_sources(self):
        snap = self.app.snapshot()
        ag = {a["id"]: a for a in snap["agents"]}
        self.assertEqual(ag["orchestrator"]["awaiting"], [
            {"to": "amelia", "count": 1, "since": "2026-10-09T07:49:42-04:00",
             "oldest_id": "2026-10-09-orchestrator-design-brief-onboarding"},
            {"to": "vault", "count": 1, "since": "2026-10-09T07:40:00-04:00", "oldest_id": None}])
        self.assertEqual(ag["parcels"]["awaiting"], [{"to": "claude_alpha", "count": 2,
                                                      "since": "2026-10-08T06:02:10-04:00", "oldest_id": None}])
        self.assertNotIn("awaiting", ag["pipeworks"])
        self.assertEqual(snap["sources"]["letters"], {"ok": True, "mailboxes": 6, "letters": 20, "skipped": 0})
        asks = {m["id"]: m["asks"] for m in snap["mail"]}
        self.assertEqual(asks, {"2026-10-09-orchestrator-design-brief-onboarding": True,
                                "2026-10-09-inspector-pr-212-two-blocking-findings": True,
                                "2026-10-09-pipeworks-17-threads-skipped": False,
                                "2026-10-08-sandpit-nightly-compaction": False,
                                "2026-10-08-vault_prior-approve-index-format": False,
                                "2026-10-09-trove-no-headers": False,
                                "2026-10-08-trove-crontab-question": False})

    def test_handled_clears_the_chip_within_one_poll_and_only_that_agent_gets_an_event(self):
        self.app.poll_once()
        self.events.clear()
        amelia = os.path.join(self.corr, "amelia")
        name = "2026-10-09-inspector-pr-212-two-blocking-findings.md"
        os.rename(os.path.join(amelia, name), os.path.join(amelia, "handled", name))
        self.app.poll_mail()
        self.app.poll_once()
        agent_events = [d for e, d in self.events if e == "agent"]
        self.assertEqual([d["id"] for d in agent_events], ["inspector"])
        self.assertNotIn("awaiting", agent_events[0])
        self.assertNotIn("awaiting", self.agents()["inspector"])
        mail = [d for e, d in self.events if e == "mail"]
        self.assertTrue(mail and all(d["asks"] is False for d in mail))

    def test_a_reply_clears_it_too_and_flips_asks(self):
        self.app.poll_once()
        self.events.clear()
        with open(os.path.join(self.corr, "orchestrator", "2026-10-09-amelia-brief-ok.md"), "w") as f:
            f.write("**From:** amelia\n**In reply to:** amelia/2026-10-09-orchestrator-design-brief-onboarding.md\n")
        self.app.poll_once()
        orch = [d for e, d in self.events if e == "agent" and d["id"] == "orchestrator"]
        self.assertEqual([r["to"] for r in orch[-1]["awaiting"]], ["vault"])
        flip = [d for e, d in self.events if e == "mail"]
        self.assertEqual([(d["id"], d["asks"]) for d in flip],
                         [("2026-10-09-orchestrator-design-brief-onboarding", False)])

    def test_nothing_changed_means_no_event(self):
        self.app.poll_once()
        self.events.clear()
        self.app.poll_once()
        self.assertEqual([e for e, _ in self.events if e in ("agent", "mail")], [])

    def test_a_failing_scan_clears_awaiting_and_reports_a_fixed_error(self):
        shutil.rmtree(self.corr)
        self.app.poll_once()
        snap = self.app.snapshot()
        self.assertEqual(snap["sources"]["letters"], {"ok": False, "error": "no correspondence directory"})
        self.assertFalse([a for a in snap["agents"] if "awaiting" in a])

    def test_owed_spans_open_close_and_reach_api_history(self):
        self.app.poll_once()
        self.clock.t = NOW + 600
        name = "2026-10-09-inspector-pr-212-two-blocking-findings.md"
        amelia = os.path.join(self.corr, "amelia")
        os.rename(os.path.join(amelia, name), os.path.join(amelia, "handled", name))
        self.app.poll_once()
        doc = self.store.query(NOW - 6 * 3600, NOW + 3600, 5)
        spans = {(o["agent"], o["to"]): o for o in doc["owed"]}
        self.assertEqual(spans[("inspector", "amelia")]["since"], "2026-10-09T08:39:42-04:00")
        self.assertEqual(spans[("inspector", "amelia")]["until"], "2026-10-09T09:11:42-04:00")
        self.assertIsNone(spans[("vault", "orchestrator")]["until"])
        self.assertEqual(set(spans), {("inspector", "amelia"), ("orchestrator", "amelia"), ("orchestrator", "vault"),
                                      ("parcels", "claude_alpha"), ("vault", "claude_sigma"),
                                      ("vault", "orchestrator"), ("dragline", "claude_sigma"),
                                      ("graph", "trove")})
        for o in doc["owed"]:
            self.assertEqual(set(o), {"agent", "to", "since", "until"})

    def test_v17_3_a_notice_s_open_span_closes_at_the_next_scan(self):
        # v17.3 (K2): a letter now read as a notice is not owed: its pair's span closes at the scan's time, as an
        # answered letter's does (a letter's text changed stands for the new reading of the same letter)
        import re as _re
        self.app.poll_once()
        name = "2026-10-09-inspector-pr-212-two-blocking-findings.md"
        path = os.path.join(self.corr, "amelia", name)
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(_re.sub(r"(?m)^\*\*Decision needed:\*\*.*$", "**Asking for:** For the record", text, count=1))
        self.clock.t = NOW + 600
        self.app.poll_once()
        doc = self.store.query(NOW - 6 * 3600, NOW + 3600, 5)
        spans = {(o["agent"], o["to"]): o for o in doc["owed"]}
        self.assertEqual(spans[("inspector", "amelia")]["until"], "2026-10-09T09:11:42-04:00", "closed at that scan")

    def test_owed_spans_survive_a_restart_and_close_at_the_last_flush(self):
        path = os.path.join(self.t.root, "state", "h.sqlite3")
        iso = usage_source.UsageSource(self.t.meter).iso
        clock = Clock(NOW)
        s1 = history_store_mod.HistoryStore(path, iso, clock=clock)
        s1.record_owed({("vault", "orchestrator"): NOW - 3000, ("graph", "trove"): NOW - 600})
        s1.flush()
        s1.close()
        clock.t = NOW + 7200
        s2 = history_store_mod.HistoryStore(path, iso, clock=clock)
        self.addCleanup(s2.close)
        s2.record_owed({("vault", "orchestrator"): NOW - 3000})      # graph's letter was answered while down
        spans = {(o["agent"], o["to"]): o for o in s2.query(NOW - 3600, NOW + 7200, 5)["owed"]}
        self.assertIsNone(spans[("vault", "orchestrator")]["until"])
        self.assertEqual(spans[("graph", "trove")]["until"], iso(NOW))
        self.assertEqual(len(spans), 2)


CANARIES = ("BODY-CANARY", "SUBJ-CANARY", "ASK-CANARY", "DECISION-CANARY", "SLUG-CANARY", "PATH-CANARY")


class WireContent(unittest.TestCase):
    """what item 7 reads never reaches /api/snapshot, /events, the request log or stderr."""

    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.corr = os.path.join(self.t.root, "PATH-CANARY", "correspondence")
        for rel, text in (
                ("claude_alpha/2026-10-09-vault-SLUG-CANARY-a.md",
                 letter("vault", ask="ASK-CANARY a", subject="SUBJ-CANARY a", body="BODY-CANARY a")),
                ("orchestrator/2026-10-09-vault-SLUG-CANARY-b.md",
                 letter("vault", decision="DECISION-CANARY b", subject="SUBJ-CANARY b", body="BODY-CANARY b")),
                ("vault/2026-10-09-orchestrator-SLUG-CANARY-c.md",
                 letter("orchestrator", ask="ASK-CANARY c", subject="SUBJ-CANARY c", body="BODY-CANARY c")),
                ("claude_alpha/2026-10-09-graph-SLUG-CANARY-d/README.md",
                 letter("graph", ask="ASK-CANARY d", subject="SUBJ-CANARY d", body="BODY-CANARY d")),
                ("amelia/2026-10-09-inspector-review.md", letter("inspector", ask="a yes", subject="Amelia's subject")),
                ("trove/2026-10-09-graph-z.md", letter("graph", status="ASK-CANARY e", subject="SUBJ-CANARY e"))):
            p = os.path.join(self.corr, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(text)
            os.utime(p, (NOW - 3600, NOW - 3600))
        self.clock = Clock(NOW)

    def check(self, text, where):
        for c in CANARIES:
            self.assertNotIn(c, text, "%s carries %s" % (where, c))
        self.assertNotIn(self.corr, text, where)
        self.assertNotIn(self.t.root, text, where)

    def test_snapshot_events_and_stderr(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            app = self.t.app(clock=self.clock, mail_dir=os.path.join(self.corr, "amelia"), letters_dir=self.corr)
            h = Http(app)
            self.addCleanup(h.close)
            c = http.client.HTTPConnection("127.0.0.1", h.port, timeout=5)
            c.putrequest("GET", "/events", skip_host=True)
            c.putheader("Host", "localhost:%d" % h.port)
            c.putheader("Cookie", h.cookie)
            c.endheaders()
            r = c.getresponse()
            lines = []

            def read():
                try:
                    for raw in r.fp:
                        lines.append(raw.decode())
                except (OSError, ValueError):
                    pass
            reader = threading.Thread(target=read, daemon=True)
            reader.start()
            _, snap = h.get_json("/api/snapshot")
            text = json.dumps(snap)
            self.check(text, "/api/snapshot")
            self.assertIn("Amelia's subject", text)                  # the Mail view's own subjects stay
            ag = {a["id"]: a for a in snap["agents"]}
            self.assertEqual(set(ag["vault"]), set(ag["pipeworks"]) | {"awaiting"})
            self.assertEqual([(x["to"], x["count"]) for x in ag["vault"]["awaiting"]],
                             [("claude_alpha", 1), ("orchestrator", 1)])
            self.assertEqual(set(snap["sources"]["letters"]), {"ok", "mailboxes", "letters", "skipped"})
            # changes: a reply, a move, a new letter, a failing scan
            os.makedirs(os.path.join(self.corr, "claude_alpha", "handled"))
            os.rename(os.path.join(self.corr, "claude_alpha", "2026-10-09-vault-SLUG-CANARY-a.md"),
                      os.path.join(self.corr, "claude_alpha", "handled", "2026-10-09-vault-SLUG-CANARY-a.md"))
            with open(os.path.join(self.corr, "trove", "2026-10-09-sandpit-SLUG-CANARY-f.md"), "w") as f:
                f.write(letter("sandpit", ask="ASK-CANARY f", subject="SUBJ-CANARY f", body="BODY-CANARY f"))
            app.poll_once()
            app.letters.root = os.path.join(self.t.root, "PATH-CANARY", "gone")
            app.poll_once()

            def boom():
                raise RuntimeError("BODY-CANARY " + self.corr)
            app.letters.scan = boom
            app.poll_once()
            wait_for(lambda: sum("event: agent" in x for x in lines) >= 2, 3)
            time.sleep(0.2)
            c.close()
            stream = "".join(lines)
            self.assertIn("event: agent", stream)
            self.check(stream, "/events")
        log = err.getvalue()
        self.assertIn("letters scan failed: RuntimeError", log)
        self.check(log, "stderr (the request log and errors)")

    def test_the_real_process_prints_no_path_or_letter(self):
        hist = os.path.join(self.t.root, "state", "history.sqlite3")
        cmd = [sys.executable, COLLECTOR_PY, "--port", "0", "--config", self.t.factory_toml(), "--meter", self.t.meter,
               "--status-cmd", self.t.status, "--socket", self.t.sock, "--mail-dir", os.path.join(self.corr, "amelia"),
               "--correspondence", self.corr, "--history-db", hist, "--poll-interval", "0.2"]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=self.t.root)
        killer = threading.Timer(30, p.kill)
        killer.start()
        self.addCleanup(killer.cancel)
        self.addCleanup(lambda: p.poll() is None and p.kill())
        first = p.stdout.readline()
        self.assertRegex(first, r"letters 5 mailboxes, 6 letters;")
        login = p.stdout.readline()
        port, tok = re.fullmatch(r"open http://localhost:(\d+)/login#(\S+)\n", login).groups()
        hc = http.client.HTTPConnection("127.0.0.1", int(port), timeout=10)
        hc.request("POST", "/api/login", body=json.dumps({"token": tok}), headers={"Host": "localhost:" + port})
        resp = hc.getresponse(); resp.read()
        cookie = resp.getheader("Set-Cookie").split(";", 1)[0]
        hc.close()
        hc = http.client.HTTPConnection("127.0.0.1", int(port), timeout=10)
        hc.request("GET", "/api/snapshot", headers={"Host": "localhost:" + port, "Cookie": cookie})
        resp = hc.getresponse(); body = resp.read().decode(); hc.close()
        self.check(body, "/api/snapshot (real process)")
        time.sleep(0.6)                                                # a few polls
        p.send_signal(signal.SIGTERM)
        out = first + login + p.stdout.read()
        err = p.stderr.read()
        p.wait(timeout=15)
        p.stdout.close()
        p.stderr.close()
        self.check(out.replace(self.t.meter, "").replace(self.t.sock, "").replace(hist, ""), "stdout")
        self.check(err, "stderr")
        con = __import__("sqlite3").connect(hist)
        rows = con.execute("SELECT agent, recipient FROM owed").fetchall()
        con.close()
        # v19.3 (K10): the toy's orchestrator is retired, no agent of the roster, so it owes nothing; a letter the vault
        # owes its mailbox is still listed
        self.assertEqual(sorted(rows), [("graph", "claude_alpha"), ("graph", "trove"), ("inspector", "amelia"),
                                        ("vault", "claude_alpha"), ("vault", "orchestrator")])

    def test_owed_rows_hold_names_and_times_only(self):
        store = history_store_mod.HistoryStore(":memory:", lambda ts: str(ts), clock=self.clock)
        self.addCleanup(store.close)
        app = self.t.app(clock=self.clock, letters_dir=self.corr, history=store)
        app.poll_once()
        store.flush()
        dump = "\n".join(store.db.iterdump())
        self.check(dump, "the history database")


if __name__ == "__main__":
    unittest.main()
