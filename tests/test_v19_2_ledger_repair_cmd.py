"""v19.2 addendum (A8): `factory ledger repair [--apply]`, the owner's. It reads monitor.history_db and
monitor.ledger_minute_bound from factory.toml; a dry run unless --apply; refused from an agent's session, refused (nothing
changed) with no database or one the monitor has not opened on this release. The rule and the marks are
monitor/collector/ledger_repair.py's (monitor/tests/test_v19_2_ledger_repair.py).

    python3 -m unittest discover -s tests -p 'test_v19_2_ledger_repair_cmd.py'
"""
import contextlib
import hashlib
import io
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "hooks"))
sys.path.insert(0, os.path.join(REPO, "bin"))
sys.path.insert(0, os.path.join(REPO, "tests"))
sys.path.insert(0, os.path.join(REPO, "monitor", "collector"))
import factorycli  # noqa: E402
from test_factory_mcp_settings import BASE  # noqa: E402

M0 = 29000000          # an epoch minute


def sha(path):
    with open(path, "rb") as h:
        return hashlib.sha256(h.read()).hexdigest()


class Command(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="ledger-repair-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.db = os.path.join(self.tmp, "state", "history.sqlite3")
        self.toml = os.path.join(self.tmp, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(BASE.format(root=self.tmp) + '\n[monitor]\nhistory_db = "%s"\nledger_minute_bound = 1000000\n' % self.db)
        saved = {k: os.environ.get(k) for k in ("FACTORY_TOML", "CLAUDECODE")}
        os.environ["FACTORY_TOML"] = self.toml
        os.environ.pop("CLAUDECODE", None)
        self.addCleanup(lambda: [os.environ.__setitem__(k, v) if v is not None else os.environ.pop(k, None)
                                 for k, v in saved.items()])
        import fleetlib
        fleetlib._CONFIG = None                                         # read once per process: this test's factory

    def store(self, rows):
        import history_store
        os.makedirs(os.path.dirname(self.db), mode=0o700, exist_ok=True)
        history_store.HistoryStore(self.db, lambda t: str(t), clock=lambda: M0 * 60.0, repo=REPO).close()
        con = sqlite3.connect(self.db)
        con.executemany("INSERT INTO ledger(minute, agent, sub, model, activity, task, cache_read) "
                        "VALUES (?, 'vault', '', 'Opus', 'code', '', ?)", rows)
        con.commit()
        con.close()

    def run_cmd(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = factorycli.run("ledger", list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_it_is_listed(self):
        self.assertIn("ledger", factorycli.COMMANDS)
        self.assertIn("ledger repair [--apply]", factorycli.USAGE)

    def test_a_dry_run_by_default_with_the_factory_s_bound(self):
        self.store([(M0, 900000), (M0 + 1, 1500000)])                   # the setting's bound: 1,000,000
        before = sha(self.db)
        code, out, err = self.run_cmd("repair")
        self.assertEqual(code, 0, err)
        self.assertIn("vault  1 rows  1500000 tokens", out)
        self.assertIn("dry run", out)
        self.assertEqual(sha(self.db), before)
        code, out, err = self.run_cmd("repair", "--apply")
        self.assertEqual(code, 0, err)
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT minute FROM ledger WHERE marked = 1").fetchall(), [(M0 + 1,)])
        con.close()

    def test_no_database_is_refused(self):
        code, out, err = self.run_cmd("repair")
        self.assertEqual(code, 2)
        self.assertIn("no history database", err)

    def test_a_store_the_monitor_has_not_opened_on_this_release_is_refused(self):
        os.makedirs(os.path.dirname(self.db))
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE ledger(minute INTEGER, agent TEXT, sub TEXT, input INTEGER, output INTEGER, "
                    "cache_read INTEGER, cache_write INTEGER)")
        con.commit()
        con.close()
        before = sha(self.db)
        code, out, err = self.run_cmd("repair", "--apply")
        self.assertEqual(code, 2)
        self.assertIn("restart the monitor", err)
        self.assertEqual(sha(self.db), before)

    def test_a_wrong_usage_and_an_agent_s_session_are_refused(self):
        self.assertEqual(self.run_cmd()[0], 2)
        self.assertEqual(self.run_cmd("mend")[0], 2)
        os.environ["CLAUDECODE"] = "1"
        code, out, err = self.run_cmd("repair")
        self.assertEqual(code, 2)
        self.assertIn("owner's own shell", err)


if __name__ == "__main__":
    unittest.main()
