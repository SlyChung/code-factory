"""The read-only mail source: parsing, change detection, the visible set, privacy and the POST states. Temp dirs only;
the real correspondence tree is never touched."""
import contextlib
import http.client
import io
import json
import os
import threading
import time
import unittest

import sys

from _collector_support import REPO, Clock, Http, Tree, collector, epoch, usage_source, wait_for

sys.path.insert(0, os.path.join(REPO, "tools"))

import mail_source  # noqa: E402  (collector/ is on sys.path via _collector_support)

TZ, _ = usage_source.display_tz()

LETTER = """# Relabel finished

**From:** pipeworks
**To:** amelia
**Date:** 2026-10-08
**Subject:** Relabel finished: SUBJ-CANARY-1
**Asking for:** a decision on the **archive naming** convention before we proceed further today

Body text BODY-CANARY-1 with `code`.
"""
MTIME = epoch(2026, 10, 9, 17, 45, 10)      # 13:45:10 in the toy zone (UTC-4, summer time)


class MailBase(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.mail = os.path.join(self.t.root, "correspondence", "amelia")
        self.handled = os.path.join(self.mail, "handled")
        os.makedirs(self.handled)
        os.makedirs(os.path.join(self.t.root, "vault"))
        with open(os.path.join(self.t.root, "vault", "canary.md"), "w") as h:
            h.write("**From:** vault\n**Subject:** VAULT-CANARY\n")

    def put(self, name, text=LETTER, mtime=MTIME, handled=False):
        p = os.path.join(self.handled if handled else self.mail, name)
        with open(p, "w") as h:
            h.write(text)
        os.utime(p, (mtime, mtime))
        return p

    def src(self, **kw):
        return mail_source.MailSource(self.mail, TZ, **kw)


class Parsing(MailBase):
    def test_unhandled_and_handled_letters(self):
        self.put("2026-10-08-relabel.md")
        self.put("old-one.md", mtime=MTIME - 86400, handled=True)
        s = self.src()
        s.refresh()
        by = {m["id"]: m for m in s.messages()}
        self.assertEqual(set(by), {"2026-10-08-relabel", "old-one"})
        m = by["2026-10-08-relabel"]
        self.assertEqual((m["from"], m["from_name"], m["from_kind"], m["from_model"]), ("pipeworks", "pipeworks", "trade", None))
        self.assertEqual(m["subject"], "Relabel finished: SUBJ-CANARY-1")
        self.assertEqual(m["tag"], "a decision on the archive naming")
        self.assertEqual(m["received_at"], "2026-10-08T13:45:10-04:00")      # the Date line + the mtime's time of day
        self.assertEqual((m["handled"], m["handled_at"]), (False, None))
        self.assertEqual(m["body_md"], LETTER)
        self.assertEqual(set(m), {"id", "from", "from_name", "from_kind", "from_model", "subject", "tag", "kind", "received_at",
                                  "handled", "handled_at", "body_md", "body_truncated"})
        h = by["old-one"]
        self.assertEqual((h["handled"], h["handled_at"]), (True, "2026-10-08T13:45:10-04:00"))
        self.assertEqual(s.status(), {"ok": True, "capped": False, "unhandled": 1, "handled": 1})

    def test_received_at_falls_back_to_the_mtime(self):
        for name, date in (("a.md", ""), ("b.md", "**Date:** 2026-13-45\n"), ("c.md", "**Date:** soon\n")):
            self.put(name, "**From:** vault\n" + date + "**Subject:** s\n")
        s = self.src()
        s.refresh()
        self.assertEqual({m["received_at"] for m in s.messages()}, {"2026-10-09T13:45:10-04:00"})

    def test_headers_only_from_the_first_15_lines_and_unknown_senders(self):
        self.put("late.md", "\n" * 20 + "**From:** pipeworks\n**Subject:** hidden\n")
        self.put("who.md", "**From:** someone-else (guest)\n**Subject:** S\n")
        self.put("sub.md", "**From:** `orchestrator`\n**Subject:** [link](http://x) _em_\n**Asking for:**\n")
        s = self.src()
        s.refresh()
        by = {m["id"]: m for m in s.messages()}
        self.assertEqual((by["late"]["from"], by["late"]["subject"], by["late"]["from_kind"]), ("", "(no subject)", None))
        self.assertEqual((by["who"]["from_kind"], by["who"]["from_model"], by["who"]["tag"]), (None, None, ""))
        self.assertEqual((by["sub"]["from"], by["sub"]["from_kind"], by["sub"]["subject"]), ("orchestrator", "core", "link em"))

    def test_bounds(self):
        self.put("long.md", "**From:** " + "f" * 200 + "\n**Subject:** " + "s" * 500 + "\n**Asking for:** " + "word " * 30 + "\n")
        s = self.src()
        s.refresh()
        m = s.messages()[0]
        self.assertEqual((len(m["from"]), len(m["subject"])), (64, 200))
        self.assertLessEqual(len(m["tag"]), 40)
        self.assertTrue(m["tag"].startswith("word word"))

    def test_ignored_and_truncated_files(self):
        outside = os.path.join(self.t.root, "outside.md")
        with open(outside, "w") as h:
            h.write("**From:** vault\n**Subject:** OUTSIDE-CANARY\n")
        os.symlink(outside, os.path.join(self.mail, "link.md"))
        os.symlink(outside, os.path.join(self.handled, "link2.md"))
        self.put(".hidden.md")
        self.put("bad name.md")
        self.put("note.txt")
        self.put("README.md")
        self.put("readme.md")
        self.put("sibling-ok.md")
        os.mkdir(os.path.join(self.mail, "dir.md"))
        os.makedirs(os.path.join(self.mail, "other"))
        self.put("other/deep.md".replace("/", "_"), handled=False)
        with open(os.path.join(self.mail, "other", "deep.md"), "w") as h:
            h.write("**From:** vault\n**Subject:** DEEP-CANARY\n")
        self.put("big.md", "**From:** vault\n**Subject:** big\n" + "x" * (mail_source.MAX_READ + 5000))
        s = self.src()
        s.refresh()
        ids = {m["id"] for m in s.messages()}
        self.assertEqual(ids, {"sibling-ok", "big", "other_deep"})
        big = s.get("big")["body_md"]
        self.assertTrue(big.endswith("\n\n[truncated]"))
        self.assertEqual(len(big), mail_source.MAX_READ + len(mail_source.TRUNCATED))
        dump = json.dumps(s.messages())
        for canary in ("VAULT-CANARY", "OUTSIDE-CANARY", "DEEP-CANARY"):
            self.assertNotIn(canary, dump)

    def test_handled_directory_that_is_a_symlink_is_not_followed(self):
        os.rmdir(self.handled)
        elsewhere = os.path.join(self.t.root, "elsewhere")
        os.mkdir(elsewhere)
        with open(os.path.join(elsewhere, "x.md"), "w") as h:
            h.write("**From:** vault\n**Subject:** ELSEWHERE-CANARY\n")
        os.symlink(elsewhere, self.handled)
        s = self.src()
        s.refresh()
        self.assertEqual(s.messages(), [])

    def test_missing_directory(self):
        s = mail_source.MailSource(os.path.join(self.t.root, "nope"), TZ)
        self.assertEqual(s.refresh(), [])
        self.assertEqual(s.status(), {"ok": False, "error": "no mail directory"})


class FrontMatter(MailBase):
    """v15.2 (K5): a letter written with YAML front matter in place of the protocol's header block shows its sender,
    subject and ask, so the owner never sees a blank letter from no one."""

    def test_a_front_matter_letter_shows_who_and_what(self):
        self.put("2026-11-05-millwright-install-report.md",
                 "---\nfrom: millwright\nto: amelia\nsubject: \"v15 installed\"\ndate: 2026-11-05\n"
                 "asking for: awareness, no action\n---\n\nThe report.\n")
        src = self.src()
        src.refresh()
        m = src.messages()[0]
        self.assertEqual((m["from"], m["subject"], m["tag"]), ("millwright", "v15 installed", "awareness, no action"))

    def test_the_protocol_s_block_still_wins_and_a_bare_letter_stays_blank(self):
        self.put("2026-11-05-vault-a.md", "**From:** vault\n**Subject:** S\n\n---\nfrom: other\n---\n")
        self.put("2026-11-05-vault-b.md", "Just text.\n")
        src = self.src()
        src.refresh()
        got = {m["id"]: (m["from"], m["subject"]) for m in src.messages()}
        self.assertEqual(got, {"2026-11-05-vault-a": ("vault", "S"), "2026-11-05-vault-b": ("", "(no subject)")})


class Changes(MailBase):
    def test_initial_load_is_silent_new_and_moved_files_are_one_event_each(self):
        self.put("one.md")
        s = self.src()
        self.assertEqual(s.refresh(), [])                       # the initial load: no event storm
        self.assertEqual(s.refresh(), [])                       # nothing changed
        self.put("two.md", LETTER.replace("SUBJ-CANARY-1", "SUBJ-2"))
        ev = s.refresh()
        self.assertEqual([m["id"] for m in ev], ["two"])
        self.assertEqual(s.refresh(), [])
        os.rename(os.path.join(self.mail, "one.md"), os.path.join(self.handled, "one.md"))
        ev = s.refresh()
        self.assertEqual([(m["id"], m["handled"]) for m in ev], [("one", True)])
        self.assertIsNotNone(ev[0]["handled_at"])
        self.assertEqual(s.status(), {"ok": True, "capped": False, "unhandled": 1, "handled": 1})
        os.unlink(os.path.join(self.mail, "two.md"))            # a vanished file: absent, no event
        self.assertEqual(s.refresh(), [])
        self.assertEqual([m["id"] for m in s.messages()], ["one"])

    def test_only_changed_files_are_reread(self):
        a = self.put("a.md")
        self.put("b.md")
        s = self.src()
        s.refresh()
        reads = []
        real = mail_source.read_capped
        mail_source.read_capped = lambda p: (reads.append(os.path.basename(p)), real(p))[1]
        self.addCleanup(setattr, mail_source, "read_capped", real)
        s.refresh()
        self.assertEqual(reads, [])
        with open(a, "a") as h:
            h.write("more\n")
        self.assertEqual([m["id"] for m in s.refresh()], ["a"])
        self.assertEqual(reads, ["a.md"])

    def test_all_unhandled_and_the_newest_100_handled(self):
        for i in range(105):
            self.put("h%03d.md" % i, mtime=MTIME + i, handled=True)
        for i in range(3):
            self.put("u%d.md" % i, mtime=MTIME - 10 * 86400 - i)
        s = self.src()
        s.refresh()
        msgs = s.messages()
        self.assertEqual(len(msgs), 103)
        handled = [m["id"] for m in msgs if m["handled"]]
        self.assertEqual(len(handled), 100)
        self.assertEqual(set(handled), {"h%03d" % i for i in range(5, 105)})        # the 5 oldest are left out
        self.assertEqual(sum(1 for m in msgs if not m["handled"]), 3)
        self.assertEqual(s.status(), {"ok": True, "capped": True, "unhandled": 3, "handled": 105})
        self.assertEqual(handled, sorted(handled, reverse=True))                       # newest first
        self.assertFalse(s.has("h000"))                                                # outside the visible set: not held
        self.assertIsNone(s.get("h000"))
        self.assertEqual(s.held(), 103)


SMALL = "**From:** vault\n**Subject:** s\n"


class VisibleOnly(MailBase):
    """Bodies are held only for the visible set; everything else is metadata (counts exact, get() is None)."""

    def test_5_unhandled_105_handled_hold_only_100_handled_bodies(self):
        for i in range(105):
            self.put("h%03d.md" % i, mtime=MTIME + i, handled=True)
        for i in range(5):
            self.put("u%d.md" % i, mtime=MTIME - 10 * 86400 - i)
        s = self.src()
        s.refresh()
        self.assertEqual(s.held(), 105)
        self.assertEqual(s.status(), {"ok": True, "capped": True, "unhandled": 5, "handled": 105})
        self.assertIsNone(s.get("h000"))
        self.assertEqual(s.get("h104")["id"], "h104")
        self.assertEqual(s.get("u0")["id"], "u0")

    def test_oldest_handled_is_404_and_newest_is_200_over_http(self):
        self.t.write_meter()
        for i in range(105):
            self.put("h%03d.md" % i, mtime=MTIME + i, handled=True)
        for i in range(5):
            self.put("u%d.md" % i, mtime=MTIME - 10 * 86400 - i)
        app = self.t.app(clock=Clock(), mail_dir=self.mail)
        http = Http(app)
        self.addCleanup(http.close)
        self.assertEqual(http.get_json("/api/mail/h000")[0], 404)
        self.assertEqual(http.get_json("/api/mail/h004")[0], 404)
        self.assertEqual(http.get_json("/api/mail/h005")[0], 200)
        self.assertEqual(http.get_json("/api/mail/h104")[0], 200)
        _, snap = http.get_json("/api/snapshot")
        self.assertEqual(snap["sources"]["mail"]["handled"], 105)
        self.assertEqual(len(snap["mail"]), 105)

    def test_small_cap_3_plus_2(self):
        for i in range(6):
            self.put("u%d.md" % i, SMALL, mtime=MTIME + i)
        for i in range(5):
            self.put("h%d.md" % i, SMALL, mtime=MTIME + i, handled=True)
        s = self.src(max_unhandled=3, max_handled=2)
        s.refresh()
        self.assertEqual(s.held(), 5)
        self.assertEqual(s.status(), {"ok": True, "capped": True, "unhandled": 6, "handled": 5})
        self.assertEqual({m["id"] for m in s.messages()}, {"u3", "u4", "u5", "h3", "h4"})
        for gone in ("u0", "u2", "h0", "h2"):
            self.assertIsNone(s.get(gone))
        for kept in ("u3", "u5", "h3", "h4"):
            self.assertIsNotNone(s.get(kept))

    def test_a_letter_pushed_out_is_dropped(self):
        for i in range(3):
            self.put("u%d.md" % i, SMALL, mtime=MTIME + i)
        s = self.src(max_unhandled=3, max_handled=2)
        s.refresh()
        self.assertIsNotNone(s.get("u0"))
        self.put("u9.md", SMALL, mtime=MTIME + 9)
        self.assertEqual([m["id"] for m in s.refresh()], ["u9"])
        self.assertIsNone(s.get("u0"))
        self.assertEqual(s.held(), 3)
        self.assertEqual(s.status(), {"ok": True, "capped": True, "unhandled": 4, "handled": 0})

    def test_deletion_brings_a_letter_back_without_an_event_storm(self):
        for i in range(5):
            self.put("u%d.md" % i, SMALL, mtime=MTIME + i)
        s = self.src(max_unhandled=3, max_handled=2)
        s.refresh()
        self.assertIsNone(s.get("u1"))
        os.unlink(os.path.join(self.mail, "u4.md"))
        self.assertEqual(s.refresh(), [])                    # u1 re-enters: read again, but no event
        self.assertEqual(s.get("u1")["body_md"], SMALL)
        self.assertIsNone(s.get("u0"))
        self.assertEqual(s.held(), 3)
        self.assertEqual(s.status(), {"ok": True, "capped": True, "unhandled": 4, "handled": 0})
        self.assertEqual(s.refresh(), [])

    def test_a_reentering_letter_is_read_again_with_the_256k_cap(self):
        self.put("u0.md", SMALL + "x" * (300 * 1024), mtime=MTIME)
        for i in range(1, 4):
            self.put("u%d.md" % i, SMALL, mtime=MTIME + i)
        s = self.src(max_unhandled=3, max_handled=1)
        s.refresh()
        self.assertIsNone(s.get("u0"))
        os.unlink(os.path.join(self.mail, "u3.md"))
        s.refresh()
        body = s.get("u0")["body_md"]
        self.assertTrue(body.endswith(mail_source.TRUNCATED))
        self.assertLessEqual(len(body.encode()), mail_source.MAX_READ + len(mail_source.TRUNCATED))

    def test_a_vanished_letter_is_dropped_and_counts_follow(self):
        self.put("a.md")
        self.put("b.md", mtime=MTIME + 1, handled=True)
        s = self.src()
        s.refresh()
        os.unlink(os.path.join(self.handled, "b.md"))
        s.refresh()
        self.assertEqual(s.held(), 1)
        self.assertIsNone(s.get("b"))
        self.assertEqual(s.status(), {"ok": True, "capped": False, "unhandled": 1, "handled": 0})

    def test_memory_bound_over_5000_letters(self):
        for i in range(2500):
            self.put("u%04d.md" % i, "**From:** vault\n", mtime=MTIME + i)
            self.put("h%04d.md" % i, "**From:** vault\n", mtime=MTIME + i, handled=True)
        s = self.src(max_unhandled=7, max_handled=5)
        s.refresh()
        self.assertEqual(s.held(), 12)
        self.assertEqual(len(s._visible), 12)
        self.assertEqual(s.status(), {"ok": True, "capped": True, "unhandled": 2500, "handled": 2500})
        self.assertEqual({m["id"] for m in s.messages() if not m["handled"]}, {"u%04d" % i for i in range(2493, 2500)})
        for r in range(3):          # later scans: new arrivals push older ones out; the bound holds throughout
            self.put("u9%03d.md" % r, "**From:** vault\n", mtime=MTIME + 5000 + r)
            self.assertEqual([m["id"] for m in s.refresh()], ["u9%03d" % r])
            self.assertEqual(s.held(), 12)
        self.assertEqual(s.status()["unhandled"], 2503)

    def test_transient_fresh_reads_stay_bounded_during_a_scan(self):
        for i in range(400):
            self.put("u%03d.md" % i, "**From:** vault\n", mtime=MTIME + i)
        s = self.src(max_unhandled=3, max_handled=2)
        real = mail_source.build_message
        live = []

        def watch(*a, **k):
            live.append(s.held())
            return real(*a, **k)
        mail_source.build_message = watch
        self.addCleanup(setattr, mail_source, "build_message", real)
        s.refresh()
        self.assertEqual(max(live), 0)           # nothing is held until the scan has chosen the visible set
        self.assertEqual(s.held(), 3)


class Served(MailBase):
    def setUp(self):
        super().setUp()
        self.t.write_meter()
        self.put("2026-10-08-relabel.md")
        self.app = self.t.app(clock=Clock(), mail_dir=self.mail)
        self.http = Http(self.app)
        self.addCleanup(self.http.close)

    def test_snapshot_carries_the_mail(self):
        _, snap = self.http.get_json("/api/snapshot")
        self.assertEqual([m["id"] for m in snap["mail"]], ["2026-10-08-relabel"])
        self.assertEqual(snap["mail"][0]["from_kind"], "trade")
        self.assertEqual(snap["sources"]["mail"], {"ok": True, "capped": False, "unhandled": 1, "handled": 0})

    def test_sse_carries_new_and_moved_letters(self):
        c = http.client.HTTPConnection("127.0.0.1", self.http.port, timeout=5)
        c.putrequest("GET", "/events", skip_host=True)
        c.putheader("Host", "localhost:%d" % self.http.port)
        c.putheader("Cookie", self.http.cookie)
        c.endheaders()
        r = c.getresponse()
        self.addCleanup(c.close)

        def next_mail():
            name = None
            for _ in range(60):
                line = r.fp.readline().decode().rstrip("\n")
                if line.startswith("event: "):
                    name = line[7:]
                elif line.startswith("data: ") and name == "mail":
                    return json.loads(line[6:])
            self.fail("no mail event")
        self.put("new-one.md")
        self.app.poll_mail()
        m = next_mail()
        self.assertEqual((m["id"], m["handled"]), ("new-one", False))
        os.rename(os.path.join(self.mail, "new-one.md"), os.path.join(self.handled, "new-one.md"))
        self.app.poll_mail()
        m = next_mail()
        self.assertEqual((m["id"], m["handled"]), ("new-one", True))

    def test_post_states(self):
        url = "/api/mail/%s/handled"
        st, _, body = self.http.request("POST", url % "2026-10-08-relabel", body=b'{"handled": true}')
        self.assertEqual((st, json.loads(body)), (403, {"error": "handled POST is disabled"}))
        app = self.t.app(clock=Clock(), mail_dir=self.mail, handled_enabled=True)
        h = Http(app)
        self.addCleanup(h.close)
        before = sorted(os.listdir(self.mail))
        # v15.2 (K4): the move is built (HandledMove below); an unknown id still changes nothing
        st, _, body = h.request("POST", url % "nope", body=b'{"handled": true}')
        self.assertEqual((st, json.loads(body)), (404, {"error": "unknown message id"}))
        self.assertEqual(sorted(os.listdir(self.mail)), before)
        self.assertEqual(h.get_json("/api/snapshot")[1]["mail"][0]["handled"], False)

    def test_serving_writes_nothing(self):
        def listing():
            out = {}
            for d, dirs, files in os.walk(self.t.root):
                for f in files + dirs:
                    st = os.lstat(os.path.join(d, f))
                    out[os.path.join(d, f)] = (st.st_size, st.st_mtime_ns)
            return out
        self.http.get_json("/api/snapshot")      # the fake status command's own run counter appears in the temp root here
        before = listing()
        self.http.get_json("/api/snapshot")
        self.http.request("GET", "/api/data-stack")
        self.http.request("POST", "/api/mail/x/handled", body=b"{}")
        self.app.poll_mail()
        self.app.poll_once()
        self.assertEqual(listing(), before)


class HandledMove(MailBase):
    """v15.2 (K4): POST /api/mail/{id}/handled moves the owner's letter, and its package folder, to his handled/,
    exactly as the mailroom's handled() does: only a letter at his mailbox's root, never over one already there."""

    def setUp(self):
        super().setUp()
        self.t.write_meter()
        self.put("2026-10-08-relabel.md")
        self.app = self.t.app(clock=Clock(), mail_dir=self.mail, handled_enabled=True)
        self.h = Http(self.app)
        self.addCleanup(self.h.close)

    def post(self, mid, body=b'{"handled": true}'):
        st, _, raw = self.h.request("POST", "/api/mail/%s/handled" % mid, body=body)
        return st, json.loads(raw)

    def test_the_letter_moves_and_the_page_hears_it(self):
        st, msg = self.post("2026-10-08-relabel")
        self.assertEqual((st, msg["id"], msg["handled"]), (200, "2026-10-08-relabel", True))
        self.assertEqual(sorted(os.listdir(self.handled)), ["2026-10-08-relabel.md"])
        self.assertNotIn("2026-10-08-relabel.md", os.listdir(self.mail))
        self.assertEqual(self.h.get_json("/api/snapshot")[1]["mail"][0]["handled"], True)

    def test_its_package_folder_moves_with_it(self):
        pkg = os.path.join(self.mail, "2026-10-08-relabel")
        os.makedirs(pkg)
        with open(os.path.join(pkg, "diff.patch"), "w") as h:
            h.write("x\n")
        self.assertEqual(self.post("2026-10-08-relabel")[0], 200)
        self.assertTrue(os.path.isfile(os.path.join(self.handled, "2026-10-08-relabel", "diff.patch")))
        self.assertFalse(os.path.exists(pkg))

    def test_a_second_press_answers_already_handled(self):
        self.assertEqual(self.post("2026-10-08-relabel")[0], 200)
        self.assertEqual(self.post("2026-10-08-relabel"), (409, {"error": "already handled"}))

    def test_nothing_is_moved_over_a_letter_already_in_handled(self):
        self.put("2026-10-08-relabel.md", handled=True)
        self.app.poll_mail()
        self.assertEqual(self.post("2026-10-08-relabel"), (409, {"error": "already handled"}))
        self.assertIn("2026-10-08-relabel.md", os.listdir(self.mail))

    def test_nothing_outside_the_owner_s_mailbox(self):
        outside = os.path.join(self.t.root, "vault", "canary.md")
        os.symlink(outside, os.path.join(self.mail, "2026-10-09-link.md"))
        self.app.poll_mail()
        for mid in ("..", "../vault/canary", "2026-10-09-link", "handled", ".hidden"):
            with self.subTest(mid=mid):
                st = self.h.request("POST", "/api/mail/%s/handled" % mid.replace("/", "%2F"), body=b'{"handled": true}')[0]
                self.assertIn(st, (404, 405))
        self.assertTrue(os.path.isfile(outside))
        self.assertEqual(os.listdir(self.handled), [])

    def test_un_handling_is_refused(self):
        st, body = self.post("2026-10-08-relabel", b'{"handled": false}')
        self.assertEqual(st, 400)
        self.assertIn("stays handled", body["error"])
        self.assertIn("2026-10-08-relabel.md", os.listdir(self.mail))

    def test_the_setting_off_answers_today_s_403(self):
        app = self.t.app(clock=Clock(), mail_dir=self.mail, handled_enabled=False)
        h = Http(app)
        self.addCleanup(h.close)
        st, _, body = h.request("POST", "/api/mail/2026-10-08-relabel/handled", body=b'{"handled": true}')
        self.assertEqual((st, json.loads(body)), (403, {"error": "handled POST is disabled"}))

    def test_monitor_handled_is_on_by_default(self):
        import collector
        args = collector.argparse.Namespace(enable_handled=False)
        self.assertTrue(collector.handled_of(args, {}))
        self.assertFalse(collector.handled_of(args, {"handled": False}))
        self.assertTrue(collector.handled_of(collector.argparse.Namespace(enable_handled=True), {"handled": False}))


class Privacy(MailBase):
    def test_nothing_about_a_letter_reaches_stderr(self):
        self.t.write_meter()
        self.put("a.md", LETTER)
        unreadable = self.put("b.md", LETTER.replace("SUBJ-CANARY-1", "SUBJ-CANARY-B"))
        app = self.t.app(clock=Clock(), mail_dir=self.mail, handled_enabled=True)
        h = Http(app)
        self.addCleanup(h.close)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            h.get_json("/api/snapshot")
            h.request("POST", "/api/mail/a/handled", body=b"{}")
            h.request("GET", "/static/%s" % "x")
            os.chmod(unreadable, 0)                                    # unreadable: skipped quietly
            os.utime(unreadable, (MTIME + 5, MTIME + 5))
            app.poll_mail()

            def boom():
                raise RuntimeError("SUBJ-CANARY-1 BODY-CANARY-1 pipeworks")
            app.mail.refresh = boom                                    # an exception that quotes a letter
            t = threading.Thread(target=app.mail_loop, args=(0.01,), daemon=True)
            t.start()
            time.sleep(0.15)
            app.stop.set()
            t.join(2)
        out = err.getvalue()
        self.assertIn("mail poll failed: RuntimeError", out)
        for word in ("CANARY", "Relabel", "pipeworks", "archive naming"):
            self.assertNotIn(word, out)
        os.chmod(unreadable, 0o600)

    def test_default_mail_dir_comes_from_the_settings(self):
        ap = collector.build_parser().parse_args([])
        self.assertIsNone(ap.mail_dir)
        self.assertEqual(collector.mail_source.NAME_RE.pattern, "[A-Za-z0-9._-]+\\.md")


def letter(body_bytes_total=None, body="", extra=""):
    head = "**From:** pipeworks\n**Date:** 2026-10-08\n**Subject:** S\n"
    if body_bytes_total is not None:
        body = "x" * (body_bytes_total - len(head.encode()))
    return head + extra + body


class Bodies(MailBase):
    def test_8k_boundary(self):
        self.put("exact.md", letter(8192))
        self.put("over.md", letter(8193))
        s = self.src()
        s.refresh()
        by = {m["id"]: m for m in s.messages()}
        self.assertEqual(len(by["exact"]["body_md"].encode()), 8192)
        self.assertEqual(by["exact"]["body_md"], letter(8192))
        self.assertIs(by["exact"]["body_truncated"], False)
        self.assertIs(by["over"]["body_truncated"], True)
        self.assertTrue(by["over"]["body_md"].endswith("\n\n[truncated: full text on demand]"))
        self.assertLessEqual(len(by["over"]["body_md"].encode()), 8192 + len(mail_source.BODY_NOTE.encode()))
        self.assertEqual(s.get("over")["body_md"], letter(8193))                      # the full text is still held
        self.assertIs(s.get("over")["body_truncated"], False)

    def test_cut_on_a_line_boundary_and_never_inside_a_character(self):
        lines = "".join(("L%03d " % i) + "y" * 95 + "\n" for i in range(200))           # 100-char lines, 20 000 bytes
        text, cut = mail_source.truncate_body(lines)
        self.assertTrue(cut)
        head = text[:-len(mail_source.BODY_NOTE)]
        self.assertEqual({len(x) for x in head.split("\n")}, {100})                    # no partial line
        two, cut2 = mail_source.truncate_body("é" * 5000)                              # 2-byte characters, no newline
        self.assertEqual(two[:-len(mail_source.BODY_NOTE)], "é" * 4096)
        three, _ = mail_source.truncate_body("€" * 4000)                               # 3-byte characters
        h3 = three[:-len(mail_source.BODY_NOTE)]
        self.assertEqual(h3, "€" * 2730)
        self.assertNotIn("�", three)
        four, _ = mail_source.truncate_body("😀" * 3000)
        self.assertEqual(four[:-len(mail_source.BODY_NOTE)], "😀" * 2048)
        self.assertEqual(mail_source.truncate_body("short"), ("short", False))

    def test_unhandled_cap_and_capped_flag(self):
        for i in range(205):
            self.put("u%03d.md" % i, "**From:** pipeworks\n**Subject:** s\n", mtime=MTIME + i)
        s = self.src()
        s.refresh()
        msgs = s.messages()
        self.assertEqual(len(msgs), 200)
        self.assertEqual({m["id"] for m in msgs}, {"u%03d" % i for i in range(5, 205)})   # the newest 200
        self.assertEqual(msgs[0]["id"], "u204")
        self.assertEqual(s.status(), {"ok": True, "capped": True, "unhandled": 205, "handled": 0})


class BodiesServed(MailBase):
    def setUp(self):
        super().setUp()
        self.t.write_meter()
        self.big = "**From:** pipeworks\n**Date:** 2026-10-08\n**Subject:** Big BIGSUBJ\n\n" + "".join(
            "line %05d BODYCANARY\n" % i for i in range(1500))
        self.put("big-one.md", self.big)
        self.put("small.md", "**From:** vault\n**Subject:** tiny\n")
        with open(os.path.join(self.t.root, "vault", "canary.md"), "w") as h:
            h.write("**From:** vault\n**Subject:** SIBLING-CANARY\n")
        self.app = self.t.app(clock=Clock(), mail_dir=self.mail)
        self.http = Http(self.app)
        self.addCleanup(self.http.close)

    def test_snapshot_truncates_and_the_endpoint_serves_the_full_message(self):
        _, snap = self.http.get_json("/api/snapshot")
        by = {m["id"]: m for m in snap["mail"]}
        self.assertIs(by["big-one"]["body_truncated"], True)
        self.assertLessEqual(len(by["big-one"]["body_md"].encode()), 8192 + 64)
        self.assertIs(by["small"]["body_truncated"], False)
        st, full = self.http.get_json("/api/mail/big-one")
        self.assertEqual(st, 200)
        self.assertEqual(full["body_md"], self.big)
        self.assertIs(full["body_truncated"], False)
        self.assertEqual(full["subject"], "Big BIGSUBJ")
        self.assertEqual(self.http.get_json("/api/mail/small")[1]["id"], "small")

    def test_endpoint_404s_and_serves_nothing_outside_the_cache(self):
        for p in ("/api/mail/nope", "/api/mail/", "/api/mail/..%2f..%2fvault%2fcanary", "/api/mail/..%2fvault%2fcanary.md",
                  "/api/mail/../vault/canary", "/api/mail/canary", "/api/mail/a%20b", "/api/mail/%2e%2e", "/api/mail/big-one/x",
                  "/api/mail/big-one%00", "/api/mail/BIG-ONE", "/api/mail/big-one.md"):
            st, _, body = self.http.request("GET", p)
            self.assertEqual(st, 404, p)
            self.assertNotIn(b"SIBLING-CANARY", body)
        self.assertEqual(self.http.request("GET", "/api/mail/big-one", host="evil.example")[0], 421)
        self.assertEqual(self.http.request("POST", "/api/mail/big-one", body=b"{}")[0], 405)
        self.assertEqual(self.http.request("PUT", "/api/mail/big-one", body=b"{}")[0], 405)
        # a GET of a known id opens no file at all (it answers from the table), and an unknown id none either
        from unittest import mock
        with mock.patch("os.open", side_effect=AssertionError("opened")):
            self.assertEqual(self.http.request("GET", "/api/mail/big-one")[0], 200)
            self.assertEqual(self.http.request("GET", "/api/mail/canary")[0], 404)

    def test_mail_event_is_truncated_too(self):
        sub = self.app.subscribe()
        self.put("later.md", self.big.replace("BIGSUBJ", "LATER"))
        self.app.poll_mail()
        ev = [d for e, d in [sub.q.get_nowait() for _ in range(sub.q.qsize())] if e == "mail"]
        self.assertEqual(len(ev), 1)
        self.assertEqual((ev[0]["id"], ev[0]["body_truncated"]), ("later", True))
        self.assertLessEqual(len(ev[0]["body_md"].encode()), 8192 + 64)


class RequestLog(MailBase):
    def test_log_lines_carry_method_and_status_only(self):
        self.t.write_meter()
        self.put("CANARYSTEM.md")
        app = self.t.app(clock=Clock(), mail_dir=self.mail, handled_enabled=True)
        h = Http(app)
        self.addCleanup(h.close)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            h.request("POST", "/api/mail/CANARYSTEM/handled", body=b"{}")
            h.request("GET", "/api/mail/CANARYSTEM")
            h.request("GET", "/static/CANARY")
            h.request("GET", "/nope-CANARY?q=CANARY", headers={"X-Canary": "CANARY"})
            h.request("GET", "/static/..%2fCANARY")
            h.request("GET", "/api/snapshot", host="CANARY.example")
            c = http.client.HTTPConnection("127.0.0.1", h.port, timeout=5)
            c.putrequest("GET", "/events?x=CANARY", skip_host=True)
            c.putheader("Host", "localhost:%d" % h.port)
            c.putheader("Cookie", h.cookie)
            c.endheaders()
            c.getresponse()
            c.close()
        out = err.getvalue()
        self.assertNotIn("CANARY", out)
        lines = [x for x in out.split("\n") if x]
        self.assertIn("POST 400", lines)        # v15.2: the move is built; an empty body is refused
        self.assertIn("GET 200", lines)
        self.assertIn("GET 404", lines)
        self.assertIn("GET 421", lines)
        for x in lines:
            self.assertRegex(x, r"^[A-Z-]+ \d{3}$")

    def test_the_sample_server_logs_the_same_way(self):
        import serve_sample  # tools/
        srv = serve_sample.make_server(0, 1000, 1000)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                for p in ("/static/CANARY", "/api/snapshot", "/nope-CANARY"):
                    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=5)
                    c.request("GET", p)
                    c.getresponse().read()
                    c.close()
        finally:
            srv.shutdown()
            srv.server_close()
        self.assertNotIn("CANARY", err.getvalue())
        self.assertIn("GET 404", err.getvalue())


if __name__ == "__main__":
    unittest.main()
