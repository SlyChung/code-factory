#!/usr/bin/env python3
"""v18.4 (K4): the first of a kind runs alone. Requests from one sender whose blocks differ only in a few words, with
no after: between them, are shown as "N alike: run one first"; running them all stops at the first failure, as now.
The room's page says to file the first alone and the rest after: it; implementation.md says a change to a live
schedule or service is a script, tested with a dry run, that the request calls.

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_alike.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetconsole as C  # noqa: E402

KIT = os.path.dirname(C.BIN)


def entry(rid, block, sender="builders", after=()):
    e = C.entry(rid, sender=sender)
    e["block"] = block
    e["after_ids"] = list(after)
    return e


def mover(n):
    return "systemctl --user disable old-job-%d.timer\nsystemctl --user enable --now new-job-%d.timer\n" % (n, n)


class Alike(C.Machine):
    def hint(self):
        text = "\n".join("".join(s for s, _ in l["spans"]) for l in self.fc.render_spans(self.st, 200, 40))
        return [l for l in text.splitlines() if "alike" in l]

    def test_five_like_requests_give_the_hint(self):
        self.load(*[entry("2026-11-02-builders-t%d-move-%d" % (n, n), mover(n)) for n in range(1, 6)])
        got = self.hint()
        self.assertEqual(len(got), 1, got)
        self.assertIn("5 alike", got[0])
        self.assertIn("run one first", got[0])

    def test_four_unlike_ones_do_not(self):
        blocks = ["pip install pkg==1.0\n", "ls -la /srv\n", "git tag v1.2\nGIT_ALLOW=1 git push --tags\n",
                  "systemctl --user restart the-service\n"]
        self.load(*[entry("2026-11-02-builders-t%d-x" % n, b) for n, b in enumerate(blocks, 1)])
        self.assertEqual(self.hint(), [])

    def test_like_requests_ordered_by_after_are_no_hint(self):
        ids = ["2026-11-02-builders-t%d-move-%d" % (n, n) for n in range(1, 4)]
        self.load(*[entry(i, mover(n), after=ids[:n - 1][-1:]) for n, i in enumerate(ids, 1)])
        self.assertEqual(self.hint(), [])

    def test_alike_from_two_senders_is_no_hint(self):
        self.load(entry("2026-11-02-builders-t1-move-1", mover(1)),
                  entry("2026-11-02-readers-t2-move-2", mover(2), sender="readers"))
        self.assertEqual(self.hint(), [])


class Pages(unittest.TestCase):
    def words(self, *path):
        with open(os.path.join(KIT, *path)) as h:
            text = h.read()
        return len(text.split()), " ".join(text.replace("**", "").split())

    def test_the_room_s_rule(self):
        n, text = self.words("agents", "room", "charter.md")
        self.assertLess(n, 1500)
        # v19.2; v2.0.0 (part 4, K1): in the room's skill for a run request
        text = self.words("agents", "room", "skills", "file-a-run-request", "SKILL.md")[1]
        self.assertIn("Several of one shape: file the first alone and the rest `--after` it.", text)

    def test_the_implementation_sentence(self):
        n, text = self.words("agents", "room", "implementation.md")
        self.assertLess(n, 1500)
        self.assertIn("A change to a live schedule or service is a script, tested with a dry run, that the request "
                      "calls.", text)


if __name__ == "__main__":
    unittest.main()
