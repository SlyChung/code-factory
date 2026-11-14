"""v16.8 (K7): a time on every letter (claude_code_dev's V16.8-BRIEF). The `**Date:**` line carries the time with its
zone, `**Date:** 2026-11-12 22:25 -05:00`; every reader that parses it accepts both forms, and a date without a time is
not a format error. Names keep their date-only prefix.

  Mail     the received time is the letter's own when it says one (was the file's time on the letter's day)
  Health   a letter whose block carries a time is a block, never counted as misformed
"""
import datetime
import os
import tempfile
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import health_source
import mail_source

TZ = datetime.timezone(datetime.timedelta(hours=-5))
MTIME = datetime.datetime(2026, 11, 13, 8, 30, tzinfo=TZ).timestamp()


def letter(date):
    return ("**From:** orchestrator\n**To:** owner\n**Date:** %s\n**Subject:** S\n**Asking for:** a reply: which\n\nBody.\n"
            % date)


class Mail(unittest.TestCase):
    def received(self, date):
        return mail_source.build_message("2026-11-12-orchestrator-x", letter(date), MTIME, False, TZ)["received_at"]

    def test_a_date_and_time_with_its_zone_is_the_letter_s_own_time(self):
        self.assertEqual(self.received("2026-11-12 22:25 -05:00"), "2026-11-12T22:25:00-05:00")
        self.assertEqual(self.received("2026-11-12 22:25 +01:00"), "2026-11-12T16:25:00-05:00", "in the factory's zone")

    def test_a_time_without_a_zone_is_the_factory_s(self):
        self.assertEqual(self.received("2026-11-12 22:25"), "2026-11-12T22:25:00-05:00")

    def test_a_date_alone_reads_as_before(self):
        self.assertEqual(self.received("2026-11-12"), "2026-11-12T08:30:00-05:00", "the letter's day at the file's time")


class Health(unittest.TestCase):
    def test_both_forms_are_a_header_block(self):
        d = tempfile.mkdtemp(prefix="letter-date-")
        self.addCleanup(__import__("shutil").rmtree, d, True)
        for date in ("2026-11-12 22:25 -05:00", "2026-11-12"):
            path = os.path.join(d, "x.md")
            with open(path, "w") as h:
                h.write(letter(date))
            self.assertEqual(health_source._ask_line(path), ("a reply: which", "block"), date)


if __name__ == "__main__":
    unittest.main()
