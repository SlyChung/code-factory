"""v15.3 (K2): every screen takes the factory's release from the record of installs (<tools_dir>/fleet/installs.jsonl,
which `factory apply kit` appends once a read-back passes), not from the vault's decision notes.

- each install is an upgrade, on its day, labelled with the release installed; it carries the point releases its walk
  applied, each with its CHANGELOG line from the kit checkout (the hover);
- a decision note whose factory: line names an installed release only gives it words; a note naming a release never
  installed shows nowhere, and Health lists it; releases before the record still come from the notes;
- Health, the Roadmap, History's and Efficiency's ticks and Efficiency's per-release figures all read health_source's
  read_upgrades, so one test per reader shows the record reaching it.

    python3 -m unittest tests.test_installs_record
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "collector"))

import factory_site  # noqa: E402
import health_source as hs  # noqa: E402

CHANGELOG = """# Changelog

| Release | Tagged | Upgrade | Kind | Status |
|---|---|---|---|---|
| v2.16.0 | at the tag | The whole version | not mail | proposed |
| v2.15.3 | at the tag | The installed version on every screen | monitor | proposed |
| v2.15.2 | at the tag | A vault you can browse | vault | proposed |
| v2.15.1 | at the tag | The Efficiency source survives | monitor | proposed |
| v2.15.0 | at the tag | Efficiency | mail | proposed |
"""

CATCH_UP = {"at": "2026-11-05T10:00:00Z", "day": "2026-11-05", "from": "v2.15.0", "release": "v2.16.0",
            "releases": ["v2.15.1", "v2.15.2", "v2.15.3", "v2.16.0"], "commit": "abc123", "downgrade": False}
BACKFILL = {"at": "2026-11-06T09:00:00Z", "day": "2026-10-20", "from": None, "release": "v2.15.0", "releases": ["v2.15.0"],
            "commit": None, "downgrade": False, "backfilled": True, "dated": "note"}


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as h:
        h.write(text)


class Record(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="installs-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.vault = os.path.join(self.tmp, "vault")
        os.makedirs(os.path.join(self.vault, "Decisions"))
        self.record = os.path.join(self.tmp, "_tools", "fleet", "installs.jsonl")
        self.changelog = os.path.join(self.tmp, "kit", "CHANGELOG.md")
        write(self.changelog, CHANGELOG)
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        factory_site.use(factory_site.Site(owner="amelia", installs=self.record, changelog=self.changelog))

    def installs(self, *lines):
        write(self.record, "".join(json.dumps(l) + "\n" for l in lines))

    def note(self, rel, line):
        write(os.path.join(self.vault, "Decisions", rel), "# a decision\n\n%s\n" % line)

    def ups(self):
        ups, src = hs.read_upgrades(self.vault)
        return ups, src

    # ------------------------------------------------------------------ the record, and the notes for words
    def test_notes_deleted_the_installed_release_still_shows(self):
        self.installs(BACKFILL, CATCH_UP)
        ups, src = self.ups()
        self.assertEqual([(u["short"], u["d"]) for u in ups], [("v2.16.0", "2026-11-05"), ("v2.15.0", "2026-10-20")])
        v16 = ups[0]
        self.assertEqual(v16["name"], "The whole version", "the release's CHANGELOG line when no note names it")
        self.assertEqual(v16["carried"], [{"release": "v2.15.1", "title": "The Efficiency source survives"},
                                          {"release": "v2.15.2", "title": "A vault you can browse"},
                                          {"release": "v2.15.3", "title": "The installed version on every screen"}])
        self.assertEqual((ups[1]["kind"], ups[1]["carried"]), ("mail", []))
        self.assertEqual(src["record"], "ok")

    def test_notes_moved_into_folders_give_the_installed_release_its_words(self):
        self.installs(CATCH_UP)
        self.note("Before phases/D-0090 v2.16.0.md", "2026-11-07 factory: v2.16.0 | The owner's words for v2.16.0 | kind: mail | "
                                                 "moves: m1 | status: in force")
        ups, _ = self.ups()
        self.assertEqual(len(ups), 1, ups)
        self.assertEqual((ups[0]["short"], ups[0]["name"], ups[0]["kind"], ups[0]["d"]),
                         ("v2.16.0", "The owner's words for v2.16.0", "mail", "2026-11-05"), "the record's day wins")

    def test_a_note_for_a_release_never_installed_shows_nowhere_and_is_listed(self):
        self.installs(CATCH_UP)
        self.note("D-0091 v2.17.0.md", "2026-11-08 factory: v2.17.0 | Not yet | kind: mail | status: proposed")
        ups, src = self.ups()
        self.assertEqual([u["short"] for u in ups], ["v2.16.0"])
        self.assertEqual(src["not_installed"], [{"short": "v2.17.0", "d": "2026-11-08"}])

    def test_a_carried_release_s_note_is_no_tick_of_its_own(self):
        self.installs(CATCH_UP)
        self.note("D-0080 v2.15.2.md", "2026-11-05 factory: v2.15.2 | A vault you can browse | kind: not mail (vault)")
        ups, src = self.ups()
        self.assertEqual([u["short"] for u in ups], ["v2.16.0"])
        self.assertEqual(src["not_installed"], [])

    def test_releases_before_the_record_come_from_the_notes(self):
        self.installs(BACKFILL, CATCH_UP)
        self.note("D-0011 v2.11.0.md", "2026-09-01 factory: v2.11.0 | The board | kind: not mail (monitor)")
        self.note("D-0001 mail.md", "2026-08-01 factory: mail-v3 | Mail before the kit | kind: mail")
        ups, _ = self.ups()
        self.assertEqual([u["short"] for u in ups], ["v2.16.0", "v2.15.0", "v2.11.0", "mail-v3"])
        self.assertNotIn("carried", ups[2], "a release from a note is drawn as today")

    def test_with_no_record_the_notes_are_read_as_today(self):
        self.note("D-0091 v2.17.0.md", "2026-11-08 factory: v2.17.0 | Not yet | kind: mail | status: proposed")
        ups, src = self.ups()
        self.assertEqual([u["short"] for u in ups], ["v2.17.0"])
        self.assertEqual((src["record"], src["not_installed"]), ("missing", []))

    def test_a_bad_line_is_left_out_and_counted(self):
        write(self.record, "not json\n" + json.dumps({"release": "nope"}) + "\n" + json.dumps(CATCH_UP) + "\n")
        ups, src = self.ups()
        self.assertEqual([u["short"] for u in ups], ["v2.16.0"])
        self.assertEqual(src["record_skipped"], 2)

    def test_a_link_for_the_record_is_not_followed(self):
        real = os.path.join(self.tmp, "elsewhere.jsonl")
        write(real, json.dumps(CATCH_UP) + "\n")
        os.makedirs(os.path.dirname(self.record), exist_ok=True)
        os.symlink(real, self.record)
        ups, src = self.ups()
        self.assertEqual((ups, src["record"]), ([], "missing"))

    def test_the_site_names_the_record_from_factory_toml(self):
        class Config:
            agents, owner_mailbox, owner, timezone, name = {}, "amelia", "Amelia", "UTC", "Toyworks"
            monitor, mail, vault = {}, {}, {}
            layout = {"frozen": "_frozen", "broadcast": "everybody", "tools_dir": "_tools"}

            def at_root(self, rel):
                return os.path.join("/factory", rel)
        site = factory_site.from_config(Config())
        self.assertEqual(site.installs, "/factory/_tools/fleet/installs.jsonl")
        self.assertEqual(site.changelog, os.path.join(factory_site.KIT, "CHANGELOG.md"))

    # ------------------------------------------------------------------ every reader takes it
    def test_health_shows_it_and_lists_the_note_not_installed(self):
        self.installs(CATCH_UP)
        self.note("D-0091 v2.17.0.md", "2026-11-08 factory: v2.17.0 | Not yet | kind: mail")
        corr = os.path.join(self.tmp, "correspondence")
        os.makedirs(os.path.join(corr, "amelia"))
        import datetime
        src = hs.HealthSource(corr, datetime.timezone.utc, vault=self.vault, roster={})
        doc = src.compute()
        self.assertEqual([u["short"] for u in doc["upgrades"]], ["v2.16.0"])
        self.assertEqual(len(doc["upgrades"][0]["carried"]), 3)
        self.assertEqual(doc["notInstalled"], [{"short": "v2.17.0", "d": "2026-11-08"}])

    def test_the_timeline_carries_the_point_releases(self):
        import efficiency_source as ES
        self.installs(CATCH_UP)
        src = ES.EfficiencySource(vault=self.vault, mail=os.path.join(self.tmp, "c"), runs=os.path.join(self.tmp, "c", "runs"),
                                  roster={}, owner="amelia", crew={}, kit=None, tz=None, store=None,
                                  upgrades=lambda: hs.read_upgrades(self.vault)[0])
        tl = src.timeline()
        self.assertEqual([(r["short"], [c["release"] for c in r["carried"]]) for r in tl["releases"]],
                         [("v2.16.0", ["v2.15.1", "v2.15.2", "v2.15.3"])])

    def test_efficiency_s_per_release_figures_and_the_base_days_take_it(self):
        import base_measures
        self.installs(BACKFILL, CATCH_UP)
        ups = hs.read_upgrades(self.vault)[0]
        import datetime
        days = base_measures.days({}, datetime.timezone.utc, upgrades=ups, today="2026-11-06")
        self.assertEqual(days["2026-11-04"].get("kit.release.v2.15.0"), 1)
        self.assertEqual(days["2026-11-06"].get("kit.release.v2.16.0"), 1)

    def test_the_roadmap_s_badges_take_it(self):
        import board_source
        self.installs(CATCH_UP)
        os.makedirs(os.path.join(self.vault, "Board", "Goals"))
        os.makedirs(os.path.join(self.vault, "Board", "Tasks"))
        v = board_source.read_vault(self.vault)
        self.assertEqual([(u["short"], len(u["carried"])) for u in v["upgrades"]], [("v2.16.0", 3)])


if __name__ == "__main__":
    unittest.main()
