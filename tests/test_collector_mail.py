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

from _collector_support import Clock, Http, Tree, collector, epoch, usage_source, wait_for

import mail_source  # noqa: E402  (collector/ is on sys.path via _collector_support)

TZ, _ = usage_source.display_tz()

LETTER = """# Relabel finished

**From:** pipelines
**To:** owner
**Date:** 2026-10-08
**Subject:** Relabel finished: SUBJ-CANARY-1
**Asking for:** a decision on the **archive naming** convention before we proceed further today

Body text BODY-CANARY-1 with `code`.
"""
MTIME = epoch(2026, 10, 9, 17, 45, 10)      # 13:45:10 CEST


class MailBase(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.mail = os.path.join(self.t.root, "correspondence", "owner")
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
        self.assertEqual((m["from"], m["from_name"], m["from_kind"], m["from_model"]), ("pipelines", "pipelines", "trade", None))
        self.assertEqual(m["subject"], "Relabel finished: SUBJ-CANARY-1")
        self.assertEqual(m["tag"], "a decision on the archive naming")
        self.assertEqual(m["received_at"], "2026-10-08T13:45:10-04:00")      # the Date line + the mtime's time of day
        self.assertEqual((m["handled"], m["handled_at"]), (False, None))
        self.assertEqual(m["body_md"], LETTER)
        self.assertEqual(set(m), {"id", "from", "from_name", "from_kind", "from_model", "subject", "tag", "received_at",
                                  "handled", "handled_at", "body_md"})
        h = by["old-one"]
        self.assertEqual((h["handled"], h["handled_at"]), (True, "2026-10-08T13:45:10-04:00"))
        self.assertEqual(s.status(), {"ok": True, "unhandled": 1, "handled": 1})

    def test_received_at_falls_back_to_the_mtime(self):
        for name, date in (("a.md", ""), ("b.md", "**Date:** 2026-13-45\n"), ("c.md", "**Date:** soon\n")):
            self.put(name, "**From:** vault\n" + date + "**Subject:** s\n")
        s = self.src()
        s.refresh()
        self.assertEqual({m["received_at"] for m in s.messages()}, {"2026-10-09T13:45:10-04:00"})

    def test_headers_only_from_the_first_15_lines_and_unknown_senders(self):
        self.put("late.md", "\n" * 20 + "**From:** pipelines\n**Subject:** hidden\n")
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
        big = [m for m in s.messages() if m["id"] == "big"][0]["body_md"]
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
        self.assertEqual(s.status(), {"ok": True, "unhandled": 1, "handled": 1})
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
        self.assertEqual(s.status(), {"ok": True, "unhandled": 3, "handled": 105})
        self.assertEqual(handled, sorted(handled, reverse=True))                       # newest first
        self.assertTrue(s.has("h000"))                                                 # known, though not in the snapshot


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
        self.assertEqual(snap["sources"]["mail"], {"ok": True, "unhandled": 1, "handled": 0})

    def test_sse_carries_new_and_moved_letters(self):
        c = http.client.HTTPConnection("127.0.0.1", self.http.port, timeout=5)
        c.putrequest("GET", "/events", skip_host=True)
        c.putheader("Host", "localhost:%d" % self.http.port)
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
        st, _, body = h.request("POST", url % "2026-10-08-relabel", body=b'{"handled": true}')
        self.assertEqual((st, json.loads(body)), (501, {"error": "handled move not implemented"}))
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
        self.http.get_json("/api/snapshot")      # the fake eliot's own run counter appears in the temp root here
        before = listing()
        self.http.get_json("/api/snapshot")
        self.http.request("GET", "/api/data-stack")
        self.http.request("POST", "/api/mail/x/handled", body=b"{}")
        self.app.poll_mail()
        self.app.poll_once()
        self.assertEqual(listing(), before)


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
                raise RuntimeError("SUBJ-CANARY-1 BODY-CANARY-1 pipelines")
            app.mail.refresh = boom                                    # an exception that quotes a letter
            t = threading.Thread(target=app.mail_loop, args=(0.01,), daemon=True)
            t.start()
            time.sleep(0.15)
            app.stop.set()
            t.join(2)
        out = err.getvalue()
        self.assertIn("mail poll failed: RuntimeError", out)
        for word in ("CANARY", "Relabel", "pipelines", "archive naming"):
            self.assertNotIn(word, out)
        os.chmod(unreadable, 0o600)

    def test_default_mail_dir_is_owner_under_the_eliot_root(self):
        ap = collector.build_parser().parse_args([])
        self.assertIsNone(ap.mail_dir)
        self.assertEqual(collector.mail_source.NAME_RE.pattern, "[A-Za-z0-9._-]+\\.md")


if __name__ == "__main__":
    unittest.main()
