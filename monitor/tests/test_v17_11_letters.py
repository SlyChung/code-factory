"""v17.11 (K4): run requests are not letters in the wrong format.

  walk     the letters walk skips the run queue (layout.runs, its handled/ too) and the frozen folder (OPEN.md Q26, the
           owner 11-21), as mailboxes_now does; a frozen letter still marks its day a freeze. The broadcast folder stays
           counted: every agent reads it
  kinds    each wrong-format row names the header it found: YAML front matter, no header, or another block
  past     the counts are read from the files, so the next recompute corrects an earlier day
"""
import json
import unittest

import test_health_source as T

RUN = "---\ntask: clock-t2\nfrom: pipeworks\npurpose: reindex\n---\n\n```sh\necho hi\n```\n"
FRONT = "---\nfrom: orchestrator\nsubject: x\n---\n\nBody\n"


class Walk(T.Base):
    def queue(self, day="2026-10-11", n=5):
        for i in range(n):
            self.put("runs/%s-pipeworks-clock-t2-step-%d.md" % (day, i), RUN)

    def test_a_run_queue_of_five_and_two_front_matter_letters_count_two(self):
        self.queue()
        self.put("runs/handled/2026-10-11-pipeworks-clock-t2-old.md", RUN)
        self.put("vault/2026-10-11-orchestrator-clock-t2-claim.md", FRONT)
        self.put("amelia/2026-10-11-orchestrator-install-done.md", FRONT)
        src = self.source()
        src.compute()
        day = {r["d"]: r for r in src.doc["days"]}["2026-10-11"]
        self.assertEqual(day["badFormat"], 2)
        self.assertEqual(sorted(r["to"] for r in src.doc["formatLetters"]), ["amelia", "vault"])
        self.assertNotIn("runs", json.dumps(src.doc["formatLetters"]))

    def test_the_frozen_folder_is_skipped_and_the_broadcast_folder_still_counted(self):
        # OPEN.md Q26, the owner 11-21: skip the frozen folder too; every agent reads the broadcast folder
        self.put("_frozen/2026-10-11-orchestrator-old-news.md", FRONT)
        self.put("everybody/2026-10-11-orchestrator-to-all.md", FRONT)
        src = self.source()
        src.compute()
        self.assertEqual([r["to"] for r in src.doc["formatLetters"]], ["everybody"])
        day = {r["d"]: r for r in src.doc["days"]}["2026-10-11"]
        self.assertEqual((day["files"], day["badFormat"], day["frz"]), (1, 1, True))

    def test_a_recompute_corrects_an_earlier_day(self):
        self.queue(day="2026-10-09")
        self.put("vault/2026-10-09-orchestrator-clock-t2-claim.md", FRONT)
        self.assertEqual(self.days()["2026-10-09"]["badFormat"], 1)


class Kinds(T.Base):
    def test_each_row_names_the_header_it_found(self):
        self.put("vault/2026-10-11-orchestrator-a-front.md", FRONT)
        self.put("vault/2026-10-11-pipeworks-a-note.md", "Just a line of text.\n")
        self.put("vault/2026-10-11-parcels-a-plain-block.md", "From: parcels\nAsking for: a reply\n\nBody\n")
        src = self.source()
        src.compute()
        self.assertEqual({r["sender"]: r["found"] for r in src.doc["formatLetters"]},
                         {"orchestrator": "YAML front matter", "pipeworks": "no header", "parcels": "another block"})


if __name__ == "__main__":
    unittest.main()
