"""v17.1 (K5): Reply from the dashboard. POST /api/mail/{id}/reply {"body", "asking", "handled"} writes a protocol letter
into the sender's mailbox with the kit's one writer (bin/letterfile.py, which the owner's rulings go through too): From the owner, In reply to <owner mailbox>/<name>, Subject Re: <subject>. It then pokes the recipient
(bin/fleetagent.poke, injected here) and, when asked (the box's default), files the original. One POST does all three;
a failure says which step, and the original is never filed without its reply written.

Who may send: the Handled switch (monitor.handled), and a logged-in device: the server's own screen or a paired one.
Never a GET. The body is capped (monitor.reply_max_chars, 8,000) and never logged: the log line is a count.
"""
import contextlib
import io
import json
import os
import unittest

from _collector_support import Clock, Http, epoch

from test_collector_mail import LETTER, MailBase

NOW = epoch(2026, 10, 9, 18, 30)          # 14:30 in the toy zone (UTC-4)


class Reply(MailBase):
    def setUp(self):
        super().setUp()
        self.t.write_meter()
        self.put("2026-10-08-relabel.md")                 # from pipeworks, "Relabel finished: SUBJ-CANARY-1"
        self.box = os.path.join(self.t.root, "correspondence", "pipeworks")
        os.makedirs(os.path.join(self.box, "handled"))
        self.pokes = []
        self.app = self.make()
        self.h = Http(self.app)
        self.addCleanup(self.h.close)

    def make(self, **kw):
        kw.setdefault("handled_enabled", True)
        kw.setdefault("reply_poke", lambda stem, path: self.pokes.append((stem, path)) or "poked " + stem)
        return self.t.app(clock=Clock(NOW), mail_dir=self.mail, **kw)

    def post(self, body, mid="2026-10-08-relabel", h=None, **kw):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        st, _, out = (h or self.h).request("POST", "/api/mail/%s/reply" % mid, body=raw, **kw)
        return st, json.loads(out) if out else None

    def written(self):
        return sorted(n for n in os.listdir(self.box) if n.endswith(".md"))

    def test_the_letter_its_name_and_headers(self):
        st, doc = self.post({"body": "Use the dated names.\nThanks.", "asking": "a reply"})
        self.assertEqual(st, 200, doc)
        name = "2026-10-09-amelia-re-relabel-finished-subj-canary-1.md"
        self.assertEqual(self.written(), [name])
        self.assertEqual(doc["written"], "pipeworks/" + name)
        with open(os.path.join(self.box, name)) as h:
            text = h.read()
        self.assertEqual(text.split("\n\n", 1)[0].split("\n"), [
            "**From:** amelia", "**To:** pipeworks", "**Date:** 2026-10-09 14:30 -04:00",
            "**Subject:** Re: Relabel finished: SUBJ-CANARY-1", "**Asking for:** a reply",
            "**In reply to:** amelia/2026-10-08-relabel.md"])
        self.assertEqual(text.split("\n\n", 1)[1], "Use the dated names.\nThanks.\n")

    def test_asking_for_defaults_to_awareness_and_must_be_an_opening(self):
        self.assertEqual(self.post({"body": "Noted."})[0], 200)
        with open(os.path.join(self.box, self.written()[0])) as h:
            self.assertIn("**Asking for:** awareness, no action\n", h.read())
        st, doc = self.post({"body": "x", "asking": "a work package"})
        self.assertEqual(st, 400)
        self.assertIn("awareness, no action", doc["error"])

    def test_the_poke_then_the_original_filed(self):
        st, doc = self.post({"body": "Go ahead.", "asking": "a decision", "handled": True})
        self.assertEqual(st, 200)
        self.assertEqual(self.pokes, [("pipeworks", os.path.join(self.box, self.written()[0]))])
        self.assertEqual((doc["poke"], doc["handled"]), ("poked pipeworks", "moved"))
        self.assertEqual(os.listdir(self.handled), ["2026-10-08-relabel.md"])

    def test_not_ticked_the_original_stays(self):
        st, doc = self.post({"body": "Go ahead.", "handled": False})
        self.assertEqual((st, doc["handled"]), (200, "left"))
        self.assertIn("2026-10-08-relabel.md", os.listdir(self.mail))

    def test_a_sender_outside_the_factory_is_not_answered_by_letter(self):
        # v2.0.0 (part 5, K5): an old design session's mailbox is read by nothing
        h = Http(self.make(mailboxes=lambda: {"amelia", "issues"}))
        self.addCleanup(h.close)
        st, doc = self.post({"body": "Go ahead.", "handled": True}, h=h)
        self.assertEqual((st, doc["step"]), (409, "write"))
        self.assertIn("reads no mail", doc["error"])
        self.assertEqual(self.written(), [])
        self.assertIn("2026-10-08-relabel.md", os.listdir(self.mail))

    def test_a_failed_write_files_nothing(self):
        os.rename(self.box, self.box + "-gone")
        st, doc = self.post({"body": "Go ahead.", "handled": True})
        self.assertEqual((st, doc["step"]), (409, "write"))
        self.assertIn("2026-10-08-relabel.md", os.listdir(self.mail), "never filed without its reply")
        self.assertEqual(self.pokes, [])

    def test_a_failed_poke_is_reported_and_the_reply_stands(self):
        def boom(stem, path):
            raise OSError("no tmux")
        h = Http(self.make(reply_poke=boom))
        self.addCleanup(h.close)
        st, doc = self.post({"body": "Go ahead."}, h=h)
        self.assertEqual(st, 200)
        self.assertEqual((doc["poke"], doc["failed"]), ("failed: OSError", "poke"))
        self.assertEqual(len(self.written()), 1)
        self.assertEqual(doc["handled"], "moved", "the reply is written: the original may be filed")

    def test_the_cap_and_an_empty_body(self):
        h = Http(self.make(reply_max_chars=20))
        self.addCleanup(h.close)
        st, doc = self.post({"body": "x" * 21}, h=h)
        self.assertEqual(st, 413)
        self.assertIn("20", doc["error"])
        self.assertEqual(self.post({"body": "   "}, h=h)[0], 400)
        self.assertEqual(self.written(), [])

    def test_the_switch_off_and_the_page_told(self):
        h = Http(self.make(handled_enabled=False))
        self.addCleanup(h.close)
        self.assertEqual(self.post({"body": "x"}, h=h)[0], 403)
        self.assertEqual(h.get_json("/api/snapshot")[1]["reply"]["enabled"], False)
        snap = self.h.get_json("/api/snapshot")[1]["reply"]
        self.assertEqual(snap, {"enabled": True, "max_chars": 8000, "openings": [
            "a fix in your repo", "a decision", "awareness, no action", "a reply", "a vault update"],
            "default": "awareness, no action"})

    def test_an_unpaired_request_is_refused_and_never_a_get(self):
        st, _ = self.post({"body": "x"}, auth=False)
        self.assertEqual(st, 401)
        app = self.make(public_host="factory.example.invalid")
        h = Http(app)
        self.addCleanup(h.close)
        st, _, _ = h.request("POST", "/api/mail/2026-10-08-relabel/reply", host="factory.example.invalid", auth=False,
                             body=b'{"body": "x"}', headers={"X-Forwarded-Proto": "https"})
        self.assertEqual(st, 401)
        self.assertEqual(self.h.request("GET", "/api/mail/2026-10-08-relabel/reply")[0], 404)
        self.assertEqual(self.post({"body": "x"}, headers={"Origin": "https://evil.example.invalid"})[0], 403)
        self.assertEqual(self.written(), [])

    def test_the_body_is_never_logged(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.post({"body": "BODY-CANARY " * 3, "asking": "a reply"})
        out = err.getvalue()
        self.assertNotIn("CANARY", out)
        self.assertIn("reply 36 chars", out)

    def test_an_unknown_letter(self):
        self.assertEqual(self.post({"body": "x"}, mid="2026-10-08-nothing")[0], 404)

    def test_one_writer(self):
        # the owner's rulings and this route both file through bin/letterfile.write; neither keeps a copy
        here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        with open(os.path.join(here, "bin", "rulings.py")) as h:
            room = h.read()
        with open(os.path.join(here, "monitor", "collector", "collector.py")) as h:
            coll = h.read()
        self.assertIn("letterfile.write(", room)
        self.assertIn("letterfile().write(", coll)
        self.assertNotIn('open("x"', room)
        self.assertNotIn('.open("x"', room)


if __name__ == "__main__":
    unittest.main()
