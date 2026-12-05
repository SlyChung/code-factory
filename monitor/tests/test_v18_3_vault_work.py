"""v18.3 (K4): the numbers that say whether the vault's workers worked. From events the plugin already sends (a tool's
name and the subagent, nothing else), per day:

  calls     the vault's own calls by kind: reads, writes and edits, shell, sends of a worker, other
  context   its context at its own calls: the median and the largest
  weighted  weighted tokens by who spent them: the vault itself, and each worker type
  workers   workers sent, by type, and how many scribes ended without a check line (a scribe run with no shell call
            ran no `factory check vault`: only tool names reach the ledger, never a result)

A day with no worker reads as zero, not as missing.
"""
import datetime
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import efficiency

UTC = datetime.timezone.utc
DAY = datetime.datetime(2026, 10, 12, tzinfo=UTC).timestamp()
M = int(DAY // 60)
WORKERS = ("reader", "second-reader", "scribe", "mail-clerk")


def row(minute, agent, sub, w):
    return {"minute": minute, "agent": agent, "sub": sub, "model": "opus", "activity": "spec", "task": "", "w": w,
            "calls": 1, "input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "starts": 0}


def tool(minute, agent, sub, name, n):
    return {"minute": minute, "agent": agent, "sub": sub, "tool": name, "n": n}


def run(name, t0, t1, parent="vault"):
    return {"row": parent + "/" + name, "parent": parent, "name": name, "t0": t0, "t1": t1, "calls": 3, "w": 0,
            "outcome": "done"}


class VaultWork(unittest.TestCase):
    def doc(self, **kw):
        rows = [row(M + 10, "vault", "", 1000), row(M + 20, "vault", "scribe", 300), row(M + 40, "vault", "mail-clerk", 50),
                row(M + 50, "vault", "reader", 20), row(M + 10, "builders", "", 999),
                row(M + 1440 + 5, "vault", "", 400)]                                       # the next day: no worker
        tools = [tool(M + 10, "vault", "", "Read", 5), tool(M + 11, "vault", "", "Grep", 2),
                 tool(M + 12, "vault", "", "Write", 1), tool(M + 13, "vault", "", "Edit", 2),
                 tool(M + 14, "vault", "", "Bash", 3), tool(M + 15, "vault", "", "Agent", 4),
                 tool(M + 16, "vault", "", "TodoWrite", 1), tool(M + 20, "vault", "scribe", "Bash", 1),
                 tool(M + 20, "vault", "scribe", "Edit", 4), tool(M + 31, "vault", "scribe", "Edit", 2),
                 tool(M + 10, "builders", "", "Read", 9), tool(M + 1440 + 5, "vault", "", "Read", 2)]
        samples = [{"agent": "vault", "t": DAY + 600, "tokens": 50000}, {"agent": "vault", "t": DAY + 1200, "tokens": 80000},
                   {"agent": "vault", "t": DAY + 1800, "tokens": 120000}, {"agent": "builders", "t": DAY, "tokens": 999999}]
        runs = [run("scribe", DAY + 19 * 60, DAY + 22 * 60), run("scribe", DAY + 30 * 60, DAY + 33 * 60),
                run("mail-clerk", DAY + 39 * 60, DAY + 41 * 60), run("reader", DAY + 49 * 60, DAY + 51 * 60),
                run("scout", DAY, DAY + 60, parent="builders")]
        return efficiency.vault_work(rows, tools, samples, runs, ["vault"], WORKERS, UTC, **kw)

    def test_a_sample_day(self):
        days = {d["day"]: d for d in self.doc()["days"]}
        d = days["2026-10-12"]
        self.assertEqual(d["calls"], {"reads": 7, "writes": 3, "shell": 3, "sends": 4, "other": 1})
        self.assertEqual(d["context"], {"median": 80000, "largest": 120000})
        self.assertEqual(d["weighted"], {"vault": 1000, "reader": 20, "second-reader": 0, "scribe": 300, "mail-clerk": 50})
        self.assertEqual(d["workers"]["scribe"], {"sent": 2, "no_check": 1})
        self.assertEqual(d["workers"]["mail-clerk"]["sent"], 1)
        self.assertEqual(d["workers"]["second-reader"]["sent"], 0)

    def test_a_day_with_no_worker_reads_zero(self):
        d = {d["day"]: d for d in self.doc()["days"]}["2026-10-13"]
        self.assertEqual(d["weighted"], {"vault": 400, "reader": 0, "second-reader": 0, "scribe": 0, "mail-clerk": 0})
        self.assertEqual({k: v["sent"] for k, v in d["workers"].items()},
                         {"reader": 0, "second-reader": 0, "scribe": 0, "mail-clerk": 0})
        self.assertEqual(d["workers"]["scribe"]["no_check"], 0)
        self.assertEqual(d["calls"]["reads"], 2)
        self.assertEqual(d["context"], {"median": None, "largest": None}, "no sample that day: none, not zero")

    def test_the_window_bounds_the_days(self):
        got = self.doc(frm=DAY + 86400, to=DAY + 2 * 86400)["days"]
        self.assertEqual([d["day"] for d in got], ["2026-10-13"])

    def test_no_vault_no_days(self):
        self.assertEqual(efficiency.vault_work([], [], [], [], [], WORKERS, UTC)["days"], [])


if __name__ == "__main__":
    unittest.main()


from test_collector_history import agent, iso  # noqa: E402
from test_efficiency_endpoint import Endpoint  # noqa: E402


class Served(Endpoint):
    """GET /api/efficiency carries vault_work, from the history's own records of the vault's events."""

    def test_the_document_carries_the_vault_s_work(self):
        self.at(2.1)
        self.store.observe("agent", agent("vault", kind="vault", t=self.t[0], context_tokens=40000,
                                          tokens={"input": 0, "output": 0}))
        for name in ("Read", "Read", "Agent"):
            self.store.observe("tool_call", {"id": "vault", "t": iso(self.t[0]), "tool": name})
        self.store.observe("agent", agent("vault/scribe", kind="subagent", parent="vault", t=self.t[0]))
        self.store.observe("tool_call", {"id": "vault/scribe", "t": iso(self.t[0]), "tool": "Edit"})
        code, doc = self.src.doc("")
        self.assertEqual(code, 200)
        days = doc["vault_work"]["days"]
        self.assertEqual(len(days), 1, days)
        self.assertEqual((days[0]["calls"]["reads"], days[0]["calls"]["sends"]), (2, 1))
        self.assertEqual(days[0]["workers"]["scribe"]["sent"], 1)
        self.assertEqual(days[0]["context"]["largest"], 40000)
        # v19.3 (K5): second-reader is the planner's
        self.assertEqual(doc["vault_work"]["workers"], ["reader", "scribe", "mail-clerk"])


for _name in dir(Endpoint):
    if _name.startswith("test_"):
        setattr(Served, _name, None)
