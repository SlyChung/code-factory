#!/usr/bin/env python3
"""v16.8 (K7): a time on every letter (claude_code_dev's V16.8-BRIEF). The kit's own letters carry the time with its
zone in the factory's time zone (project.timezone): `**Date:** 2026-11-12 22:25 -05:00`. The name keeps its date-only
prefix, the same day as the Date line.

  stamp      fleetlib.letter_date(config, now) -> (day, "day HH:MM ±HH:MM"), in project.timezone
  factory    fleetagent.file_letter (the owner's letters: `factory letter`, releases, upkeep)

    python3 -m unittest discover -s bin/tests -p 'test_letter_time.py'
"""
import datetime
import os
import re
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path[:0] = [BIN, os.path.join(os.path.dirname(BIN), "hooks")]

CONFIG = """[project]
name = "Toyworks"
root = "{root}"
timezone = "{tz}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[agents.keeper]
type = "vault"
dir = "vault"

[agents.orchestrator]
type = "orchestrator"
dir = "orchestrator"

[agents.builders]
type = "trade"
dir = "builders"
"""

# 2026-11-13 03:25 UTC: the evening before in a zone five hours behind, the small hours in one an hour ahead
NOW = datetime.datetime(2026, 11, 13, 3, 25, tzinfo=datetime.timezone.utc).timestamp()
DATE = re.compile(r"^\*\*Date:\*\* (\d{4}-\d\d-\d\d) \d\d:\d\d [+-]\d\d:\d\d$", re.M)


class LetterTime(unittest.TestCase):
    def config(self, tz):
        root = os.path.realpath(tempfile.mkdtemp(prefix="letter-time-"))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        for d in ("vault", "orchestrator", "builders", "mail/builders"):
            os.makedirs(os.path.join(root, d), exist_ok=True)
        path = os.path.join(root, "factory.toml")
        with open(path, "w") as h:
            h.write(CONFIG.format(root=root, tz=tz))
        import factory_config
        return factory_config.load(path)

    def test_the_stamp_is_the_factory_s_time_with_its_zone(self):
        import fleetlib
        self.assertEqual(fleetlib.letter_date(self.config("Etc/GMT+5"), NOW), ("2026-11-12", "2026-11-12 22:25 -05:00"))
        self.assertEqual(fleetlib.letter_date(self.config("Etc/GMT-1"), NOW), ("2026-11-13", "2026-11-13 04:25 +01:00"))
        self.assertEqual(fleetlib.letter_date(self.config("UTC"), NOW), ("2026-11-13", "2026-11-13 03:25 +00:00"))

    def test_the_owner_s_letter_carries_the_time_and_its_name_the_same_day(self):
        import fleetagent
        path = fleetagent.file_letter(self.config("Etc/GMT+5"), "builders", "timed", "Timed", "awareness, no action",
                                      "Body.")
        with open(path) as h:
            found = DATE.search(h.read())
        self.assertIsNotNone(found, path)
        self.assertTrue(os.path.basename(path).startswith(found.group(1) + "-"), path)


if __name__ == "__main__":
    unittest.main()
