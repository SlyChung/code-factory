"""v15.4 (K1): GET /api/routes?period=<release>|current: the letters filed, sender by mailbox, under each factory
release installed, so the owner can compare how mail flows from one version to the next.

- letter files are counted by sender (the stem in the name; any sender not on the roster, not the owner and no retired
  agent is a design session, one `design` row; old stems through the agents' aliases) and the mailbox filed in,
  outstanding and handled/ together; a retired mailbox in _frozen/ counts, the run queue does not; a package folder
  counts once, by its cover letter;
- one period per installed release, from the record of installs, or from the vault's factory: lines before it; current
  runs from the last install to now;
- each period carries its start, end, hours, working days (days with at least monitor.working_day_files letter files)
  and its total; per-working-day figures count the letters of whole working days only;
- counts and stems only: no subject, no slug.

    python3 -m unittest tests.test_routes_source
"""
import datetime
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "collector"))

import factory_site  # noqa: E402
import routes_source as RS  # noqa: E402

UTC = datetime.timezone.utc


def ts(text):
    return datetime.datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp()


class Routes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="routes-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "correspondence")
        self.vault = os.path.join(self.tmp, "vault")
        os.makedirs(os.path.join(self.vault, "Decisions"))
        self.record = os.path.join(self.tmp, "_tools", "fleet", "installs.jsonl")
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        factory_site.use(factory_site.Site(
            owner="amelia", roster=[("keeper", "core", "vault"), ("conductor", "core", "orchestrator"),
                                    ("builders", "trade", "trade")],
            aliases={"shopfront": "builders"}, installs=self.record, changelog=os.path.join(self.tmp, "none.md")))
        self.now = ts("2026-11-10T12:00:00")

    def letter(self, box, day, sender, slug="note", handled=False, at="10:00:00"):
        folder = os.path.join(self.root, box, *(["handled"] if handled else []))
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "%s-%s-%s.md" % (day, sender, slug))
        with open(path, "w") as h:
            h.write("**From:** %s\n\nA body the routes never read.\n" % sender)
        t = ts("%sT%s" % (day, at))
        os.utime(path, (t, t))
        return path

    def many(self, box, day, sender, n, at="10:00:00"):
        for i in range(n):
            self.letter(box, day, sender, slug="n%02d" % i, at=at)

    def installs(self, *lines):
        os.makedirs(os.path.dirname(self.record), exist_ok=True)
        with open(self.record, "w") as h:
            for release, at, releases in lines:
                h.write(json.dumps({"at": at, "day": at[:10], "from": None, "release": release, "releases": releases,
                                    "commit": None, "downgrade": False}) + "\n")

    def doc(self, query="", minimum=20):
        src = RS.RoutesSource(self.root, UTC, vault=self.vault, clock=lambda: self.now, working_day_min=minimum)
        return src.doc(query)

    def cells(self, doc):
        return {(c["from"], c["to"]): c["n"] for c in doc["cells"]}

    # ------------------------------------------------------------------ counting
    def test_letters_are_counted_by_sender_and_mailbox_handled_or_not(self):
        self.letter("keeper", "2026-11-09", "conductor")
        self.letter("keeper", "2026-11-09", "conductor", slug="two", handled=True)
        self.letter("amelia", "2026-11-09", "builders")
        code, doc = self.doc()
        self.assertEqual(code, 200, doc)
        self.assertEqual(self.cells(doc), {("conductor", "keeper"): 2, ("builders", "amelia"): 1})
        self.assertEqual(doc["total"], 3)

    def test_design_sessions_are_one_row(self):
        self.letter("amelia", "2026-11-09", "claude_code_dev")
        self.letter("keeper", "2026-11-09", "another_design_chat")
        _, doc = self.doc()
        self.assertEqual(self.cells(doc), {("design", "amelia"): 1, ("design", "keeper"): 1})

    def test_an_old_stem_counts_as_its_agent(self):
        self.letter("keeper", "2026-11-09", "shopfront")
        self.letter("shopfront", "2026-11-09", "keeper")         # an old mailbox name, before the move
        _, doc = self.doc()
        self.assertEqual(self.cells(doc), {("builders", "keeper"): 1, ("keeper", "builders"): 1})

    def test_a_retired_mailbox_in_frozen_counts(self):
        self.letter("_frozen/indexer", "2026-11-09", "keeper")
        self.letter("_frozen/indexer", "2026-11-09", "keeper", slug="b", handled=True)
        self.letter("keeper", "2026-11-09", "indexer")
        _, doc = self.doc()
        self.assertEqual(self.cells(doc), {("keeper", "indexer"): 2, ("indexer", "keeper"): 1},
                         "a retired agent is its own row and column, never a design session")

    def test_the_run_queue_is_not_counted(self):
        self.letter("runs", "2026-11-09", "builders", slug="a-run")
        self.letter("runs", "2026-11-09", "builders", slug="done", handled=True)
        self.letter("keeper", "2026-11-09", "builders")
        _, doc = self.doc()
        self.assertEqual(self.cells(doc), {("builders", "keeper"): 1})

    def test_a_package_folder_counts_once_by_its_cover_letter(self):
        cover = self.letter("amelia", "2026-11-09", "keeper", slug="a-package")
        package = cover[:-3]
        os.makedirs(package)
        for name in ("2026-11-09-keeper-part-one.md", "2026-11-09-keeper-part-two.md"):
            with open(os.path.join(package, name), "w") as h:
                h.write("x")
        _, doc = self.doc()
        self.assertEqual(self.cells(doc), {("keeper", "amelia"): 1})

    def test_counts_and_stems_only(self):
        self.letter("amelia", "2026-11-09", "keeper", slug="a-secret-subject")
        _, doc = self.doc()
        text = json.dumps(doc)
        self.assertNotIn("secret", text)
        self.assertNotIn("body", text)
        self.assertNotIn(self.root, text)

    # ------------------------------------------------------------------ periods
    def test_one_period_per_install_and_current_since_the_last(self):
        self.installs(("v2.15.0", "2026-11-01T09:00:00Z", ["v2.15.0"]), ("v2.16.0", "2026-11-05T09:00:00Z", ["v2.15.1", "v2.16.0"]))
        self.many("keeper", "2026-11-03", "conductor", 25)
        self.many("keeper", "2026-11-07", "conductor", 30)
        self.many("amelia", "2026-11-07", "keeper", 10)
        _, doc = self.doc("period=current")
        self.assertEqual([(p["id"], p["release"]) for p in doc["periods"]], [("v2.15.0", "v2.15.0"), ("current", "v2.16.0")])
        self.assertEqual((doc["period"], doc["release"]), ("current", "v2.16.0"))
        self.assertEqual(doc["start"], "2026-11-05T09:00:00+00:00")
        self.assertEqual(doc["end"], "2026-11-10T12:00:00+00:00")
        self.assertEqual(doc["hours"], 123.0)
        self.assertEqual(doc["working_days"], 1, "11-07 has 40 letters; 11-06, 11-08 and 11-09 have none")
        self.assertEqual((doc["total"], doc["per_working_day"]), (40, 40.0))
        self.assertEqual(doc["owner_share"], 0.25)
        self.assertEqual(doc["busiest"], {"from": "conductor", "to": "keeper", "n": 30})
        _, old = self.doc("period=v2.15.0")
        self.assertEqual((old["period"], old["total"], old["working_days"]), ("v2.15.0", 25, 1))
        self.assertEqual(old["end"], "2026-11-05T09:00:00+00:00")
        _, same = self.doc("period=v2.16.0")
        self.assertEqual(same["period"], "current", "the last install's release is current")

    def test_two_installs_on_one_day(self):
        self.installs(("v2.15.2", "2026-11-05T08:00:00Z", ["v2.15.2"]), ("v2.15.3", "2026-11-05T15:00:00Z", ["v2.15.3"]))
        self.letter("keeper", "2026-11-05", "conductor", at="10:00:00")
        self.letter("keeper", "2026-11-05", "conductor", slug="late", at="16:00:00")
        _, first = self.doc("period=v2.15.2")
        self.assertEqual((first["hours"], first["total"], first["working_days"]), (7.0, 1, 0))
        _, now = self.doc("period=current")
        self.assertEqual((now["release"], now["total"]), ("v2.15.3", 1))

    def test_current_with_no_whole_working_day_gives_raw_counts_and_hours(self):
        self.now = ts("2026-11-07T15:00:00")
        self.installs(("v2.16.0", "2026-11-07T09:00:00Z", ["v2.16.0"]))
        self.many("keeper", "2026-11-07", "conductor", 30, at="11:00:00")
        _, doc = self.doc()
        self.assertEqual((doc["working_days"], doc["per_working_day"], doc["hours"]), (0, None, 6.0))
        self.assertEqual(doc["total"], 30)
        self.assertTrue(doc["partial"])
        self.assertEqual(self.cells(doc), {("conductor", "keeper"): 30})

    def test_releases_before_the_record_come_from_the_vault_s_notes(self):
        with open(os.path.join(self.vault, "Decisions", "D-0011 v2.11.0.md"), "w") as h:
            h.write("2026-10-20 factory: v2.11.0 | The board | kind: not mail (monitor)\n")
        self.installs(("v2.15.0", "2026-11-01T09:00:00Z", ["v2.15.0"]))
        self.many("keeper", "2026-10-25", "conductor", 21)
        _, doc = self.doc("period=v2.11.0")
        self.assertEqual([p["id"] for p in doc["periods"]], ["v2.11.0", "current"])
        self.assertEqual((doc["start"], doc["end"], doc["total"], doc["working_days"]),
                         ("2026-10-20T00:00:00+00:00", "2026-11-01T09:00:00+00:00", 21, 1))

    def test_the_working_day_rule_is_the_setting(self):
        self.installs(("v2.16.0", "2026-11-01T00:00:00Z", ["v2.16.0"]))
        self.many("keeper", "2026-11-03", "conductor", 5)
        self.assertEqual(self.doc(minimum=20)[1]["working_days"], 0)
        self.assertEqual(self.doc(minimum=5)[1]["working_days"], 1)

    def test_an_unknown_period_is_a_400(self):
        code, doc = self.doc("period=v2.99.0")
        self.assertEqual(code, 400)
        self.assertIn("v2.99.0", doc["error"])

    def test_no_install_and_no_note_is_one_current_period(self):
        self.letter("keeper", "2026-11-09", "conductor")
        _, doc = self.doc()
        self.assertEqual([(p["id"], p["release"]) for p in doc["periods"]], [("current", None)])
        self.assertEqual(doc["total"], 1)


class Endpoint(unittest.TestCase):
    def test_the_collector_serves_it(self):
        import collector
        self.assertTrue(hasattr(collector.App, "routes_doc"))
        app = collector.App.__new__(collector.App)
        app.routes = None
        self.assertEqual(app.routes_doc("")[0], 503)

    def test_the_site_names_the_run_queue_from_factory_toml(self):
        class Config:
            agents, owner_mailbox, owner, timezone, name = {}, "amelia", "Amelia", "UTC", "Toyworks"
            monitor, mail, vault = {}, {}, {}
            layout = {"frozen": "_frozen", "broadcast": "everybody", "tools_dir": "_tools", "runs": "queue"}

            def at_root(self, rel):
                return os.path.join("/factory", rel)
        self.assertEqual(factory_site.from_config(Config()).runs, "queue")


if __name__ == "__main__":
    unittest.main()
