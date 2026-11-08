"""v16.1 (K1): the snapshot's factory block names the agents outside the fleet's sections (the millwright, left out
of the roster on purpose) with their kind and mailbox, every mailbox that is not its agent's name, and
monitor.waiting_stale_days, so the page draws the millwright's mailbox, issues, as the millwright, an agent.

    python3 -m unittest tests.test_factory_block
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "collector"))

import factory_site  # noqa: E402


class Config:
    owner_mailbox, owner, timezone, name = "amelia", "Amelia", "UTC", "Toyworks"
    mail, vault = {}, {}
    layout = {"frozen": "_frozen", "broadcast": "everybody", "tools_dir": "_tools", "runs": "runs"}

    def __init__(self, monitor=None):
        self.monitor = monitor or {}
        self.agents = {"vault": {"type": "vault"}, "builders": {"type": "trade"}, "wright": {"type": "millwright"}}

    def at_root(self, rel):
        return os.path.join("/factory", rel)

    def mailbox(self, stem):
        return "issues" if self.agents[stem]["type"] == "millwright" else stem


class Block(unittest.TestCase):
    def test_the_millwright_is_named_with_its_mailbox(self):
        block = factory_site.from_config(Config()).block()
        self.assertEqual([r["name"] for r in block["roster"]], ["vault", "builders"], "the fleet's sections are unchanged")
        self.assertEqual(block["outside"], [{"name": "wright", "kind": "millwright", "mailbox": "issues"}])
        self.assertEqual(block["mailboxes"], {"issues": "wright"})

    def test_waiting_stale_days_from_the_monitor_table(self):
        self.assertEqual(factory_site.from_config(Config()).block()["waiting_stale_days"], 7)
        self.assertEqual(factory_site.from_config(Config({"waiting_stale_days": 3})).block()["waiting_stale_days"], 3)

    def test_a_site_with_nothing_said_has_none_outside(self):
        block = factory_site.Site().block()
        self.assertEqual((block["outside"], block["mailboxes"], block["waiting_stale_days"]), ([], {}, 7))


if __name__ == "__main__":
    unittest.main()
