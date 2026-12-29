#!/usr/bin/env python3
"""v19.3 (K8): the vault keeps only the spec.

  its list        a gap that needs the spec's words (scope, goal or task level, not escalated) is one gap order on the
                  vault's list; the planner's `order` gap is none; the order is done on the pass after its gap closes or
                  is escalated (then the owner's, holding what the gap held)
  the limit       a change order the vault writes to close a gap (`**Gap:** gap-n`) touches at most
                  vault.gap_section_limit spec sections (2): three sections is refused, naming `gap escalate`, and
                  nothing changes; two applies. A design session's change order that answers an escalated gap has no
                  limit. Applied, it closes each gap it names, by the change order, and keeps who settled it
  the doc         Board/Resolutions.md, generated: every gap the vault settled itself and every provisional decision
                  (v18.5), each open until a design session confirms or overturns it with `rule`; the doc's commit, and
                  the board's, make no planner job, the vault's own resolution does
  overturned      a provisional decision naming its gap (`gap: gap-n`), overturned, reopens the gap once; the vault has
                  it again, and the change order that overturns it closes it
  the setting     vault.gap_section_limit, a whole number of sections from 1

The vault's `add goal` and `add task` are refused by [board.may] (hooks/tests/test_v19_3_planner_config.py).

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_vault_spec.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_change_orders as K6  # noqa: E402

W = K6.W
NOW = W.NOW
VAULT = "keeper"
BELL_OLD = "The bell rings on the hour."


def three_sections():
    return "\n\n".join([
        K6.section(prose=[(K6.PROSE_OLD, K6.PROSE_NEW)]),
        K6.section(block="clock-bell", prose=[(BELL_OLD, "The bell rings on the hour, once.")]),
        K6.section(block="clock-chime", new="The chime marks the half hour", prose=[(None, "A chime sounds at half.")]),
    ])


def two_sections():
    return "\n\n".join([
        K6.section(prose=[(K6.PROSE_OLD, K6.PROSE_NEW)]),
        K6.section(block="clock-bell", prose=[(BELL_OLD, "The bell rings on the hour, once.")]),
    ])


def gap_letter(sections, gaps="gap1", sender=VAULT):
    text = K6.letter(sections, sender=sender, subject="The tick's batching, settled")
    return text.replace("**Asking for:**", "**Gap:** %s\n**Asking for:**" % gaps, 1)


class VaultSpec(K6.ChangeOrders):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, "mail", VAULT, "handled"), exist_ok=True)

    def gap(self, level="task", holds="p1-t2-builders", who="planner"):
        import unplanned
        return unplanned.gap(self.vault, ["add", "1", level, "nothing says how a tick batches", "--holds", holds],
                             who, NOW)

    def gaps(self):
        return self.board.load(self.vault).gaps

    def loop_orders(self, now=NOW):
        import theloop
        import factory_config
        config = factory_config.load(self.toml)
        return theloop.gap_orders(config, self.board.load(self.vault), now)

    def vault_jobs(self):
        rec = self.board.load(self.vault)
        return [(o["id"], o.get("kind"), o.get("gap"), o["status"]) for o in rec.orders.values()
                if o.get("agent") == VAULT and o.get("kind") == "gap"]

    def decision(self, title, gap=None, state="true", over=None):
        os.makedirs(os.path.join(self.vault, "Decisions"), exist_ok=True)
        lines = ["---", "by: vault", "by_default: true", "provisional: %s" % state, "confirm_by: claude_design",
                 "made: 2026-12-03T10:00"]
        if gap:
            lines.append("gap: %s" % gap)
        if state != "true":
            lines += ["answered: 2026-12-03T12:00", "answered_by: claude_design"]
        if over:
            lines.append('overturned_by: "[[%s]]"' % over)
        lines += ["---", "", "# %s" % title, "", "The tick batches what arrived since the last one.", ""]
        with open(os.path.join(self.vault, "Decisions", title + ".md"), "w") as h:
            h.write("\n".join(lines))


class ItsList(VaultSpec):
    def test_a_gap_that_needs_the_spec_s_words_is_a_gap_order_on_the_vault_s_list(self):
        gid = self.gap()
        found = self.loop_orders()
        self.assertEqual(self.vault_jobs(), [(found[0][1].split()[2].rstrip(":"), "gap", gid, "open")])
        self.assertEqual(self.loop_orders(), [], "once")
        r = self.run_board("jobs", VAULT, where="vault")
        self.assertIn(gid, r.stdout)

    def test_the_planners_order_gap_is_none(self):
        self.gap(level="order")
        self.loop_orders()
        self.assertEqual(self.vault_jobs(), [])

    def test_closed_or_escalated_its_order_is_done(self):
        a = self.gap()
        b = self.gap(holds="p1-t1301-builders")
        self.loop_orders()
        import unplanned
        unplanned.gap(self.vault, ["close", a, "--by", "co-1"], VAULT, NOW)
        unplanned.gap(self.vault, ["escalate", b, "--why", "the owner decides it"], VAULT, NOW)
        self.loop_orders(NOW + 60)
        self.assertEqual(sorted(s for _, _, _, s in self.vault_jobs()), ["done", "done"])
        g = self.gaps()[b]
        self.assertEqual((unplanned.holder(g)[0], g["holds"]), ("owner", ["p1-t1301-builders"]))

    def test_done_by_the_kit_never_by_a_form(self):
        self.gap()
        self.loop_orders()
        oid = self.vault_jobs()[0][0]
        r = self.run_board("pick", oid, where="vault")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_board("done", oid, "--commit", "abc1234", where="vault")
        self.assertEqual(r.returncode, 2, r.stderr + r.stdout)
        self.assertIn("gap", r.stderr)


class NobodyAnswers(VaultSpec):
    """The brief's "nobody answers": checks of what the kit already does, green on arrival."""

    def test_the_vault_down_its_gap_waits_and_nothing_decides_it(self):
        gid = self.gap()
        for k in range(5):
            self.loop_orders(NOW + k * 24 * 3600)
        g = self.gaps()[gid]
        self.assertEqual((g.get("closed"), g.get("escalated")), (None, None), "neither closed nor escalated for it")
        self.assertEqual([s for _, _, _, s in self.vault_jobs()], ["open"], "one order, still the vault's")

    def test_the_owner_away_an_escalation_is_listed_and_nothing_is_decided(self):
        import unplanned
        gid = self.gap()
        unplanned.gap(self.vault, ["escalate", gid, "--why", "the owner decides it"], VAULT, NOW)
        for k in range(5):
            self.loop_orders(NOW + k * 24 * 3600)
        g = self.gaps()[gid]
        self.assertEqual((unplanned.holder(g)[0], g.get("closed")), ("owner", None))
        self.assertEqual(self.vault_jobs(), [], "not handed back to the vault")
        r = self.run_board("unplanned", where="vault")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(gid, r.stdout)
        self.assertIn("owner", r.stdout)


class TheLimit(VaultSpec):
    def test_three_sections_is_refused_and_names_the_escalation(self):
        gid = self.gap()
        before = (self.head(), self.page())
        with self.assertRaises(K6.CO().Refused) as e:
            self.apply(gap_letter(three_sections()))
        self.assertIn("vault.gap_section_limit", str(e.exception))
        self.assertIn("factory board gap escalate %s" % gid, str(e.exception))
        self.assertEqual((self.head(), self.page()), before, "nothing changed")
        self.assertIsNone(self.gaps()[gid].get("closed"))

    def test_two_sections_resolves_it(self):
        gid = self.gap()
        got = self.apply(gap_letter(two_sections()))
        g = self.gaps()[gid]
        self.assertEqual(g["closed"], NOW)
        self.assertIn("Gap: %s" % gid, self.git("log", "-1", "--format=%B", got["commit"]).stdout)
        self.assertIn("2026-12-03-claude_design-the-store-commits.md", g["closed_by"])
        self.assertEqual(g["settled_by"], VAULT)
        self.assertEqual(got["gaps"], [gid])

    def test_a_design_sessions_change_order_answering_an_escalated_gap_has_no_limit(self):
        import unplanned
        gid = self.gap()
        unplanned.gap(self.vault, ["escalate", gid, "--why", "the owner decides it"], VAULT, NOW)
        self.apply(gap_letter(three_sections(), sender=K6.SENDER))
        g = self.gaps()[gid]
        self.assertEqual((bool(g["closed"]), g["settled_by"]), (True, K6.SENDER))

    def test_a_gap_not_escalated_is_the_vaults_whatever_the_letter_says(self):
        # the review of #45 (spec 8): the limit and settled_by came from the letter's free-text From
        gid = self.gap()
        with self.assertRaises(K6.CO().Refused) as e:
            self.apply(gap_letter(three_sections(), sender=K6.SENDER))
        self.assertIn("vault.gap_section_limit", str(e.exception))
        self.apply(gap_letter(two_sections(), sender=K6.SENDER))
        self.assertEqual(self.gaps()[gid]["settled_by"], VAULT)

    def test_a_gap_it_names_must_be_open(self):
        with self.assertRaises(K6.CO().Refused) as e:
            self.apply(gap_letter(two_sections(), gaps="gap9"))
        self.assertIn("gap9", str(e.exception))

    def test_the_limit_is_a_setting(self):
        gid = self.gap()
        self.write_config("\n[vault]\ngap_section_limit = 3\n")
        self.apply(gap_letter(three_sections()))
        self.assertTrue(self.gaps()[gid]["closed"])


class TheDoc(VaultSpec):
    def doc(self):
        import resolutions
        import factory_config
        resolutions.write(factory_config.load(self.toml), NOW)
        path = os.path.join(self.vault, "Board", "Resolutions.md")
        if not os.path.exists(path):
            return ""                         # nothing settled and nothing provisional: no page
        with open(path) as h:
            return h.read()

    def test_a_gap_the_vault_settled_is_open_until_its_decision_is_confirmed(self):
        gid = self.gap()
        self.apply(gap_letter(two_sections()))
        text = self.doc()
        self.assertIn("generated by the kit", text)
        self.assertIn("%s · settled by %s" % (gid, VAULT), text)
        self.assertIn("no provisional decision names it", text)
        self.decision("D-0007 The tick batches", gap=gid)
        self.assertIn("[[D-0007 The tick batches]] · provisional", self.doc())
        self.decision("D-0007 The tick batches", gap=gid, state="confirmed")
        self.assertNotIn("%s · settled by" % gid, self.doc().split("## Closed")[0])

    def test_a_gap_the_vault_closes_on_the_board_is_on_it(self):
        # the review of #45 (spec 8): `gap close` set no settled_by, so the doc never listed it
        import unplanned
        gid = self.gap()
        unplanned.gap(self.vault, ["close", gid, "--by", "p1-t2-builders"], VAULT, NOW)
        self.assertEqual(self.gaps()[gid]["settled_by"], VAULT)
        self.assertIn("%s · settled by %s" % (gid, VAULT), self.doc())

    def test_an_escalated_gap_closed_on_the_board_is_the_owners(self):
        import unplanned
        gid = self.gap()
        unplanned.gap(self.vault, ["escalate", gid, "--why", "the owner decides it"], VAULT, NOW)
        unplanned.gap(self.vault, ["close", gid, "--by", "p1-t2-builders"], VAULT, NOW)
        self.assertEqual(self.gaps()[gid]["settled_by"], "owner")
        self.assertNotIn("%s · settled by" % gid, self.doc())

    def test_every_provisional_decision_is_on_it(self):
        self.decision("D-0008 The bell is quiet at night")
        self.assertIn("[[D-0008 The bell is quiet at night]] · provisional", self.doc())

    def test_a_gap_a_design_session_settled_is_not(self):
        import unplanned
        gid = self.gap()
        unplanned.gap(self.vault, ["escalate", gid, "--why", "the owner decides it"], VAULT, NOW)
        self.apply(gap_letter(three_sections(), sender=K6.SENDER))
        self.assertNotIn("%s · settled by" % gid, self.doc())

    def test_its_commit_and_the_boards_make_no_planner_job_and_the_vaults_resolution_does(self):
        import floor
        import factory_config
        config = factory_config.load(self.toml)
        seen = {"seen": self.head()}                          # where the planner last looked
        self.gap()
        self.decision("D-0009 Something provisional")
        self.git("add", "Decisions")
        self.git("commit", "-q", "-m", "a decision")
        self.doc()
        self.assertEqual([j for j in floor.planner_jobs(config, NOW + 3600, dict(seen)) if j["kind"] == "spec"], [])
        self.apply(gap_letter(two_sections()))
        self.assertEqual(len([j for j in floor.planner_jobs(config, NOW + 7200, dict(seen)) if j["kind"] == "spec"]), 1)


    def test_a_write_that_fails_is_on_health_until_one_succeeds(self):
        import floor
        import factory_config
        import resolutions
        self.decision("D-0012 The chime is optional")
        config = factory_config.load(self.toml)

        def kinds():
            return [f["cause"]["kind"] for f in floor.findings(config) if (f.get("cause") or {}).get("kind") == "resolutions"]

        old = resolutions.write
        resolutions.write = lambda config, now=None: (_ for _ in ()).throw(OSError("the vault is read-only"))
        try:
            floor.floor_pass(config, NOW)
        finally:
            resolutions.write = old
        self.assertEqual(kinds(), ["resolutions"])
        floor.floor_pass(config, NOW + 60)
        self.assertEqual(kinds(), [], "written on the next pass, the finding goes")
        self.assertIn("D-0012", self.doc())


class Overturned(VaultSpec):
    def test_an_overturned_entry_reopens_its_gap_once(self):
        import floor
        import factory_config
        import unplanned
        gid = self.gap()
        self.apply(gap_letter(two_sections()))
        self.decision("D-0010 The tick batches", gap=gid, state="overturned", over="D-0011 The tick commits each")
        config = factory_config.load(self.toml)
        floor.overturned_pass(config, NOW + 60)
        g = self.gaps()[gid]
        self.assertIsNone(g.get("closed"))
        self.assertEqual(unplanned.holder(g)[0], "vault")
        self.assertIn("D-0010", g.get("reopened_by") or "")
        floor.overturned_pass(config, NOW + 120)
        self.assertEqual(len([e for e in self.board.log_entries(self.vault) if e.get("what") == "gap reopen"]), 1)
        self.loop_orders(NOW + 180)
        self.assertEqual([s for _, _, g2, s in self.vault_jobs() if g2 == gid][-1:], ["open"])


class TheSetting(VaultSpec):
    def test_a_whole_number_from_one(self):
        import factory_config
        self.assertEqual(self.config().vault["gap_section_limit"], 2)
        for bad in ("0", "-1", "2.5", '"two"'):
            with self.subTest(bad=bad):
                self.write_config("\n[vault]\ngap_section_limit = %s\n" % bad)
                with self.assertRaises(factory_config.ConfigError):
                    self.config()


if __name__ == "__main__":
    unittest.main()
