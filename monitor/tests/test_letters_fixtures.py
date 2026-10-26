"""Item 7 acceptance (SPEC-awaiting §10, first box): the package's correspondence fixtures, scanned at fixtures/now.txt
with each file's time set from fixtures/mtimes.json (git keeps no mtimes), give exactly fixtures/expected.json (three
mailboxes) and fixtures/expected-all.json (every mailbox, with the vault ⇄ orchestrator loop).

The fixtures are copied into a temp dir first, translated into the toy factory's names (tests/_samples.py); the
package itself is never touched."""
import datetime
import json
import os
import shutil
import tempfile
import unittest

from _collector_support import REPO
import _samples

import letters_source  # noqa: E402  (collector/ is on sys.path via _collector_support)

PKG = os.path.join(REPO, "design", "fleet-monitor-item7-awaiting", "fixtures")

# expected.json explains each letter that is not owed in words; these are the scanner's verdicts for those words.
REASONS = (
    ("Status: no reply owed", "status_no_reply"),
    ("ask is 'nothing'", "ask_nothing"),
    ("filed in handled/", "handled"),
    ("answered:", "answered"),
    ("no ask header", "no_ask"),
    ("superseded", "superseded"),
    ("sender is a design session", "not_agent"),
)


def load(name):
    return _samples.load("fleet-monitor-item7-awaiting", "fixtures", name)


def verdict_for(reason):
    for prefix, code in REASONS:
        if reason.startswith(prefix):
            return code
    raise AssertionError("no verdict for %r" % reason)


class Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="letters-fixtures-")
        cls.root = os.path.join(cls.tmp, "correspondence")
        _samples.copy_tree(os.path.join(PKG, "correspondence"), cls.root)
        for rel, iso in load("mtimes.json").items():
            t = datetime.datetime.fromisoformat(iso).timestamp()
            os.utime(os.path.join(cls.root, *rel.split("/")), (t, t))
        with open(os.path.join(PKG, "now.txt"), encoding="utf-8") as f:
            cls.now = datetime.datetime.fromisoformat(f.read().strip())
        cls.tz = cls.now.tzinfo

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def scan(self, mailboxes):
        src = letters_source.LettersSource(self.root, self.tz, mailboxes=mailboxes, clock=self.now.timestamp)
        return src.scan()

    def test_three_mailboxes_give_expected_json(self):
        exp = load("expected.json")
        res = self.scan(exp["mailboxes"])
        self.assertEqual(res["mailboxes"], exp["mailboxes"])
        self.assertEqual(res["awaiting"], exp["awaiting"])
        self.assertEqual(res["asks"], exp["asks"])
        self.assertEqual(res["edges"], exp["edges"])
        self.assertEqual(res["loops"], [])
        for rel, reason in exp["not_owed"].items():
            self.assertEqual(res["verdicts"].get(rel), verdict_for(reason), rel)
        owed = sorted(rel for rel, v in res["verdicts"].items() if v == "owed")
        self.assertEqual(owed, sorted([
            "amelia/2026-10-09-orchestrator-design-brief-onboarding.md",
            "amelia/2026-10-09-inspector-pr-212-two-blocking-findings.md",
            "claude_alpha/2026-10-08-parcels-ocr-engine-choice.md",
            "claude_alpha/2026-10-08-parcels-ocr-fallback-order.md",
            "claude_sigma/2026-10-09-vault-schema-v13-review.md",
            "claude_sigma/2026-10-09-dragline-attachments",
        ]))
        # vault/ and orchestrator/ are read for the reply rule only: no verdict, no edge.
        self.assertFalse([rel for rel in res["verdicts"] if rel.split("/")[0] in ("vault", "orchestrator", "trove")])

    def test_every_mailbox_gives_expected_all_json(self):
        exp = load("expected-all.json")
        res = self.scan(None)
        self.assertEqual(res["mailboxes"], ["amelia", "claude_alpha", "claude_sigma", "orchestrator", "trove",
                                            "vault"])
        self.assertEqual(res["awaiting"], exp["awaiting"])
        self.assertEqual(res["loops"], exp["loops"])

    def test_awaiting_lists_amelia_first_then_oldest(self):
        res = self.scan(None)
        for agent, rows in res["awaiting"].items():
            keys = [(r["to"] != "amelia", r["since"]) for r in rows]
            self.assertEqual(keys, sorted(keys), agent)


if __name__ == "__main__":
    unittest.main()
