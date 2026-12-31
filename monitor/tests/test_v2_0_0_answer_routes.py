"""v2.0.0 (part 5, K3): the owner answers on the dashboard. GET /api/answers lists what waits for him; POST /api/answers
{"kind", "id", "answer"} writes one answer as `factory board answer` writes it (bin/owneranswers.py), under a mail reply's
checks: the Handled switch, a signed-in device, the same origin, a capped body that is never logged. What was settled
meanwhile is refused in the words of what stands. No route runs a command.
"""
import contextlib
import io
import json
import os
import sys
import unittest

from _collector_support import Clock, Http, Tree, epoch

import collector

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for part in ("bin", "hooks"):
    if os.path.join(KIT, part) not in sys.path:
        sys.path.insert(0, os.path.join(KIT, part))
import board  # noqa: E402
import factory_config  # noqa: E402

NOW = epoch(2026, 10, 9, 18, 30)
TOML = """[project]
name = "Toyworks"
root = "%s"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[agents.keeper]
type = "vault"
dir = "vault"

[agents.builders]
type = "trade"
dir = "builders"
"""
NOTE = """---
type: question
tags: [question]
---

# Which clock rings

default:: the tick clock
"""


class Answers(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.root = os.path.join(self.t.root, "toyworks")
        for d in ("mail/keeper/handled", "mail/owner/handled", "vault/Questions/p1-clock1", "builders", "_tools/watch"):
            os.makedirs(os.path.join(self.root, d))
        path = os.path.join(self.root, "factory.toml")
        with open(path, "w") as h:
            h.write(TOML % self.root)
        self.config = factory_config.load(path)
        self.vault = self.config.vault_dir
        board.convert(self.vault, now=NOW)
        with board.locked(self.vault):
            rec = board.load(self.vault)
            board._save_many(self.vault, rec, [("questions", {
                "id": "q1", "asked": "Which clock does the store read?", "by": "builders", "to": "owner", "where": "the first read",
                "default": "the tick clock", "choices": ["the tick clock", "the wall clock"], "answer": None, "orders": [],
                "at": NOW - 60})], "builders", NOW - 60, "ask", {})
        self.log = os.path.join(self.t.root, "actions.jsonl")
        self.pokes = []
        self.h = self.serve()

    def serve(self, **kw):
        kw.setdefault("handled_enabled", True)
        kw.setdefault("answers", collector.Answers(self.config))
        self.shut = False
        if kw["answers"] is not None:
            kw["answers"].gate_is_shut = lambda: self.shut
        h = Http(self.t.app(clock=Clock(NOW), actions_log=self.log,
                            reply_poke=lambda stem, path: self.pokes.append((stem, path)) or "poked " + stem, **kw))
        self.addCleanup(h.close)
        return h

    def post(self, body=None, h=None, **kw):
        body = {"kind": "question", "id": "q1", "answer": "the tick clock"} if body is None else body
        raw = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        st, _, out = (h or self.h).request("POST", "/api/answers", body=raw, **kw)
        return st, json.loads(out) if out else None

    def answer(self):
        return board.load(self.vault).questions["q1"]["answer"]

    def test_what_waits(self):
        st, doc = self.h.get_json("/api/answers")
        self.assertEqual((st, doc["enabled"], doc["max_chars"], doc["now"]), (200, True, 8000, NOW))
        self.assertEqual([(i["kind"], i["id"], i["default"], i["choices"]) for i in doc["items"]],
                         [("question", "q1", "the tick clock", ["the tick clock", "the wall clock"])])

    def test_a_document_held_since_the_monitor_started_is_let_in_here(self):
        import desk
        sys.path.insert(0, os.path.join(KIT, "bin", "tests"))
        import trackers
        with open(self.config.path, "a") as h:                # the tracker is set while the monitor runs
            h.write(trackers.SETTINGS.format(port=1, more="", find="") + trackers.INBOX)
        with desk.record(self.config) as got:
            got["deliveries"]["d1"] = {"ref": "T-1", "id": "T-1", "state": "held", "title": "A door", "by": None, "digest": "ab" * 32, "mark": "abababab",
                                       "held": NOW, "at": NOW}
        _, doc = self.h.get_json("/api/answers")
        row = doc["items"][0]
        self.assertEqual((row["kind"], row["id"], row["mark"]), ("delivery", "d1", "abababab"))
        said = {"kind": "delivery", "id": "d1", "answer": row["choices"][0], "since": NOW - 1}
        self.assertEqual(self.post(said)[0], 409, "it was changed since he read it")
        self.assertEqual(self.post(dict(said, since=row["since"]))[0], 200)
        self.assertEqual(desk.read(self.config)["deliveries"]["d1"]["state"], "accepted")

    def test_his_answer_is_on_the_record_as_his(self):
        st, doc = self.post()
        self.assertEqual((st, doc["answered"]), (200, "the tick clock"))
        q = board.load(self.vault).questions["q1"]
        self.assertEqual((q["answer"], q["answered_by"], q["answered_at"]), ("the tick clock", "owner", NOW))
        self.assertEqual(self.h.get_json("/api/answers")[1]["items"], [])

    def test_answered_twice_in_two_windows(self):
        other = self.serve()
        self.assertEqual(self.post()[0], 200)
        st, doc = self.post({"kind": "question", "id": "q1", "answer": "the wall clock"}, h=other)
        self.assertEqual(st, 409)
        self.assertIn("settled already, by owner: the tick clock", doc["error"])
        self.assertEqual(self.answer(), "the tick clock")

    def test_one_withdrawn_meanwhile(self):
        board.answer(self.vault, "q1", "withdrawn: its order was withdrawn", "kit", NOW)
        st, doc = self.post()
        self.assertEqual(st, 409)
        self.assertIn("withdrawn", doc["error"])

    def test_a_session_signed_out_half_way(self):
        # the page is open and the question on it; the server starts again, and with it every cookie is worthless
        self.assertEqual(self.h.get_json("/api/answers")[0], 200)
        again = self.serve()
        st, _ = self.post(h=again, headers={"Cookie": self.h.cookie})
        self.assertEqual(st, 401)
        self.assertIsNone(self.answer(), "nothing is written")
        self.assertEqual(again.request("GET", "/api/answers", auth=False)[0], 401)

    def test_a_public_door_without_a_device_and_another_origin(self):
        h = self.serve(public_host="factory.example.invalid")
        st, _, _ = h.request("POST", "/api/answers", host="factory.example.invalid", auth=False, headers={"X-Forwarded-Proto": "https"},
                             body=b'{"kind": "question", "id": "q1", "answer": "x"}')
        self.assertEqual(st, 401)
        self.assertEqual(self.post(headers={"Origin": "https://evil.example.invalid"})[0], 403)
        self.assertIsNone(self.answer())

    def test_the_switch_and_a_monitor_with_no_factory(self):
        off = self.serve(handled_enabled=False)
        self.assertEqual(self.post(h=off)[0], 403)
        self.assertFalse(off.get_json("/api/answers")[1]["enabled"])
        self.assertEqual(self.post(h=self.serve(answers=None))[0], 503)
        self.assertIsNone(self.answer())

    def test_the_body(self):
        for body in (b"", b"x", b"[]", {"kind": "question", "id": "q1"}, {"kind": "question", "id": "q1", "answer": 1}, {"kind": "question", "id": "q1", "answer": "x", "since": "now"},
                     {"kind": "question", "id": "q1", "answer": "x", "run": "true"}, {"kind": "question", "id": "q1", "answer": " "}):
            with self.subTest(body=body):
                self.assertEqual(self.post(body)[0], 400)
        self.assertEqual(self.post({"kind": "question", "id": "q1", "answer": "x" * 8001})[0], 413)
        self.assertEqual(self.post({"kind": "question", "id": "q1", "answer": "x" * 90000})[0], 413)
        self.assertEqual(self.post({"kind": "run", "id": "run4", "answer": "run it"})[0], 409, "a run request is never answered here")
        self.assertIsNone(self.answer())

    def test_no_word_of_it_is_logged(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.post({"kind": "question", "id": "q1", "answer": "ANSWER-CANARY"})
        self.assertIn("answer 13 chars", err.getvalue())
        with open(self.log) as h:
            said = h.read()
        self.assertEqual(json.loads(said)["action"], "answer question")
        self.assertNotIn("CANARY", err.getvalue() + said)

    def test_a_question_note_is_one_letter_to_the_vault_and_a_poke(self):
        with open(os.path.join(self.vault, "Questions", "p1-clock1", "Which clock rings.md"), "w") as h:
            h.write(NOTE)
        st, doc = self.post({"kind": "vault", "id": "Which clock rings", "answer": "The tick clock."})
        self.assertEqual(st, 200, doc)
        path = os.path.join(self.root, "mail", doc["file"])
        self.assertTrue(os.path.exists(path))
        self.assertEqual((self.pokes, doc["poke"]), ([("keeper", path)], "poked keeper"))

    def test_nothing_is_typed_while_the_usage_gate_is_shut(self):
        with open(os.path.join(self.vault, "Questions", "p1-clock1", "Which clock rings.md"), "w") as h:
            h.write(NOTE)
        self.assertTrue(collector.Answers(self.config).gate_is_shut(), "a meter it cannot read is shut")
        self.shut = True
        st, doc = self.post({"kind": "vault", "id": "Which clock rings", "answer": "The tick clock."})
        self.assertEqual((st, self.pokes), (200, []))
        self.assertIn("poke owed: the usage gate is shut", doc["poke"])

    def test_an_agent_made_since_the_start_has_a_mailbox_to_reply_to(self):
        own = collector.mailboxes_of(self.config)
        self.assertNotIn("readers", own())
        with open(self.config.path, "a") as h:
            h.write('\n[agents.readers]\ntype = "trade"\ndir = "readers"\n')
        os.makedirs(os.path.join(self.root, "readers"), exist_ok=True)
        self.assertIn("readers", own())
        with open(self.config.path, "a") as h:
            h.write("\nnot toml")
        self.assertIn("builders", own(), "a file that does not read leaves the ones it started with")

    def test_a_vault_named_anew_in_the_settings_waits_for_the_next_start(self):
        answers = collector.Answers(self.config)
        with open(self.config.path) as h:
            text = h.read()
        for key, own in (("vault_dir", self.config.vault_dir), ("correspondence", self.config.correspondence)):
            with self.subTest(key=key):
                name = os.path.basename(own)
                self.assertIn('"%s"' % name, text)
                os.makedirs(own + "2", exist_ok=True)
                with open(self.config.path, "w") as h:
                    h.write(text.replace('"%s"' % name, '"%s2"' % name))
                self.assertEqual(getattr(answers._config, key), own)

    def test_a_monitor_on_another_vault_or_mail_folder_answers_nothing(self):
        import types
        config = types.SimpleNamespace(vault_dir="/f/vault", correspondence="/f/mail", path="/f/factory.toml")
        def of(vault=None, mail=None):
            return collector.answers_of(types.SimpleNamespace(vault=vault, correspondence=mail), config)
        self.assertIsNone(of(vault="/copy/vault"))
        self.assertIsNone(of(mail="/copy/mail"))
        self.assertIsNotNone(of())
        self.assertIsNotNone(of("/f/vault/", "/f/mail"))

    def test_a_board_that_cannot_be_read(self):
        class Broken:
            max_chars = 8000

            def waiting(self):
                raise OSError("gone")
        st, doc = self.serve(answers=Broken()).get_json("/api/answers")
        self.assertEqual((st, doc["error"]), (503, "the questions could not be read (OSError)"))


if __name__ == "__main__":
    unittest.main()
