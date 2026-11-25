"""v18.5 (K4): a refused or waiting session is on Health at once. The collector reads the two owner files the
permission hook writes (<tools_dir>/watch/permission-refusals.jsonl and at-prompt.json) through the kit's own reader
(bin/permstops.health_at) at each request: one line per agent, the refusals today and the last one's time, a session
waiting at a prompt with since when. A session with no refusals shows nothing. Names and times only.
"""
import copy
import json
import os
import time
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
from test_health_source import Base


class PermissionHealth(Base):
    def setUp(self):
        super().setUp()
        watch = os.path.join(self.tmp, "_tools", "watch")
        os.makedirs(watch)
        self.refusals = os.path.join(watch, "permission-refusals.jsonl")
        self.prompts = os.path.join(watch, "at-prompt.json")
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.permissions = {"refusals": self.refusals, "prompts": self.prompts}
        factory_site.use(site)

    def lines(self):
        src = self.source()
        src._now = lambda: __import__("datetime").datetime.fromtimestamp(time.time(), src.tz)
        src.compute()
        return src.document()[1]["permissions"]

    def test_a_refusal_and_a_prompt(self):
        now = time.time()
        with open(self.refusals, "w") as h:
            h.write(json.dumps({"t": now - 5, "agent": "builders", "tool": "Bash"}) + "\n")
        with open(self.prompts, "w") as h:
            json.dump({"keeper": now - 60}, h)
        got = self.lines()
        self.assertEqual([(l["agent"], l["tone"]) for l in got], [("builders", "amber"), ("keeper", "red")])
        self.assertIn("1 permission refusal today, the last at %s" % time.strftime("%H:%M", time.localtime(now - 5)),
                      got[0]["text"])
        self.assertIn("waiting at a permission prompt since", got[1]["text"])

    def test_nothing_to_say(self):
        self.assertEqual(self.lines(), [])

    def test_the_site_names_the_records_from_factory_toml(self):
        class C:
            layout = {"tools_dir": "_tools"}

            def at_root(self, p):
                return os.path.join("/r", p)
        self.assertEqual(factory_site.permission_paths(C()),
                         {"refusals": "/r/_tools/watch/permission-refusals.jsonl",
                          "prompts": "/r/_tools/watch/at-prompt.json"})


if __name__ == "__main__":
    unittest.main()
