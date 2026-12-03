#!/usr/bin/env python3
"""v19.2 (K6): an agent type that works from a list (trade, inspector, vault, millwright) starts each order clear, so
v16.7's idle-and-large restart (`[fresh]`) and v17.9's idle compaction (`[idle_compaction]`) no longer apply to it.
Their settings are read, ignored, and named by a bare `factory check`. The orchestrator keeps both.

v19.3 (K1): the orchestrator retired; the planner, the one type that works from no list, keeps idle compaction.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_ignored.py'
"""
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402

SET = ('\n[fresh.trade]\nthreshold = 90000\n\n[idle_compaction.trade]\nenabled = true\nmin_tokens = 120000\n'
       '\n[idle_compaction.planner]\nenabled = true\n')     # v19.3 (K1): the planner's


class Ignored(F.Floor):
    def setUp(self):
        super().setUp()
        self.write_config(F.INSPECTOR + SET)

    def test_the_fresh_pass_restarts_no_list_working_agent(self):
        import fleetfresh
        lanes = {s: {"state": "idle", "context_tokens": 500000, "since": F.NOW - 86400} for s in self.config().agents}
        got = dict(fleetfresh.pass_once(self.config(), F.NOW, lanes=lanes, dry_run=True, running=lambda s: True))
        for stem in ("builders", "readers", "keeper", "inspector"):
            self.assertIn("works from its job list", got[stem], stem)

    def test_idle_compaction_is_not_rendered_for_a_list_working_type(self):
        import fleetsettings
        c = self.config()
        trade = fleetsettings.desired(c, "builders")
        self.assertNotIn("idleCompaction", trade)
        self.assertNotIn("CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS", trade.get("env", {}))
        self.assertIs(fleetsettings.desired(c, "planner").get("idleCompaction"), True, "the planner keeps it")

    def test_a_bare_factory_check_names_each_ignored_setting(self):
        import fleetcheck
        os.environ["FACTORY_TOML"] = self.toml
        out = io.StringIO()
        fleetcheck.main([], out=out, err=io.StringIO())
        text = out.getvalue()
        self.assertIn("[fresh.trade] is ignored", text)
        self.assertIn("[idle_compaction.trade] is ignored", text)
        self.assertNotIn("[idle_compaction.planner]", text)


for _name in dir(F.Floor):          # the floor's own rows run in their own file
    if _name.startswith("test_") and _name not in Ignored.__dict__:
        setattr(Ignored, _name, None)


if __name__ == "__main__":
    unittest.main()
