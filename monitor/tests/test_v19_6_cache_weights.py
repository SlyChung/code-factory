"""v19.6 (K4): cache-write weights are settings, per lifetime, with the documented charges as defaults (a five-minute
write 1.25 times an input token, a one-hour write 2 times), replacing the single stand-in (1.25 for every write).
Which lifetime a row's writes had is monitor.cache_lifetime: an agent's own session "1h" and a subagent's "5m", as
Claude Code's prompt-caching page gives for a subscription within its plan's usage.

    python3 -m unittest discover -s tests -p 'test_v19_6_cache_weights.py'     (in monitor/)
"""
import unittest

from _collector_support import Tree

import collector
import efficiency as E
import history_store
import work_source

MW = {"opus": 5, "sonnet": 3, "default": 3}
TW = {"input": 1, "output": 5, "cache_read": 0.1, "cache_write_5m": 1.25, "cache_write_1h": 2}


def load(monitor=""):
    import factory_site
    t = Tree()
    path = t.factory_toml(extra="\n[monitor]\n" + monitor + "\n" if monitor else "")
    try:
        return factory_site.load_config(path)
    finally:
        t.close()


class Settings(unittest.TestCase):
    def test_the_defaults_are_the_documented_charges_and_lifetimes(self):
        mon = load().monitor
        self.assertEqual(mon["token_weights"], {"input": 1, "output": 5, "cache_read": 0.1,
                                                "cache_write_5m": 1.25, "cache_write_1h": 2})
        self.assertEqual(mon["cache_lifetime"], {"agent": "1h", "subagent": "5m"})

    def test_a_table_that_leaves_a_kind_out_keeps_its_default(self):
        tw = load("token_weights = {input = 2}").monitor["token_weights"]
        self.assertEqual((tw["input"], tw["output"], tw["cache_write_5m"], tw["cache_write_1h"]), (2, 5, 1.25, 2))

    def test_the_old_single_weight_still_weighs_both_lifetimes_unless_one_is_given(self):
        tw = load("token_weights = {cache_write = 1.5}").monitor["token_weights"]
        self.assertEqual((tw["cache_write_5m"], tw["cache_write_1h"]), (1.5, 1.5))
        self.assertNotIn("cache_write", tw)
        tw = load("token_weights = {cache_write = 1.5, cache_write_1h = 3}").monitor["token_weights"]
        self.assertEqual((tw["cache_write_5m"], tw["cache_write_1h"]), (1.5, 3))

    def test_a_lifetime_is_5m_or_1h_and_only_agent_and_subagent_have_one(self):
        import factory_config
        self.assertEqual(load('cache_lifetime = {agent = "5m"}').monitor["cache_lifetime"],
                         {"agent": "5m", "subagent": "5m"})
        for bad in ('cache_lifetime = {agent = "2h"}', 'cache_lifetime = {owner = "1h"}', 'cache_lifetime = "1h"',
                    'token_weights = {cache_write_2h = 1}', 'token_weights = {input = "one"}'):
            with self.subTest(bad), self.assertRaises(factory_config.ConfigError):
                load(bad)


class Weighed(unittest.TestCase):
    def test_an_agent_s_writes_weigh_at_one_hour_and_a_subagent_s_at_five_minutes(self):
        own = {"model": "Sonnet", "sub": "", "cache_write": 1000}
        sub = dict(own, sub="scout")
        self.assertEqual(E.weigh(own, TW, MW), 2000 * 3)
        self.assertEqual(E.weigh(sub, TW, MW), 1250 * 3)

    def test_the_lifetime_setting_moves_a_row_to_the_other_weight(self):
        old = dict(E.CACHE_LIFETIME)
        self.addCleanup(E.CACHE_LIFETIME.update, old)
        E.CACHE_LIFETIME.update(agent="5m", subagent="1h")
        self.assertEqual(E.weigh({"model": "Sonnet", "sub": "", "cache_write": 1000}, TW, MW), 1250 * 3)
        self.assertEqual(E.weigh({"model": "Sonnet", "sub": "scout", "cache_write": 1000}, TW, MW), 2000 * 3)

    def test_a_table_with_the_old_single_weight_weighs_every_write_with_it(self):
        old = {"input": 1, "output": 5, "cache_read": 0.1, "cache_write": 1.25}
        self.assertEqual(E.weigh({"model": "Sonnet", "sub": "", "cache_write": 1000}, old, MW), 1250 * 3)

    def test_the_ledger_s_stored_weight_follows_the_lifetime(self):
        self.assertEqual(history_store.row_weight("Sonnet", (0, 0, 0, 1000)), 6000)
        self.assertEqual(history_store.row_weight("Sonnet", (0, 0, 0, 1000), sub="scout"), 3750)

    def test_an_order_s_own_part_and_its_subagents_are_each_weighed_at_their_lifetime(self):
        row = {"agent": "builders", "model": "Sonnet", "input": 0, "output": 0, "cache_read": 0, "cache_write": 1000,
               "start_sizes": [1], "subagents": [{"name": "scout", "model": "Sonnet", "input": 0, "output": 0,
                                                  "cache_read": 0, "cache_write": 1000}]}
        c = work_source.cost_of(row, TW, MW)
        self.assertEqual([p["weighted"] for p in c["parts"]], [6000, 3750])

    def test_the_screen_names_both_weights_and_which_writes_take_each(self):
        text = E.weights_text(TW, {"opus": 5})
        self.assertIn("cache write 1h 2 · cache write 5m 1.25 (an agent's own writes 1h, a subagent's 5m)", text)

    def test_the_collector_takes_the_weights_and_lifetimes_from_the_settings(self):
        saved = (dict(history_store.TOKEN_WEIGHT), dict(E.CACHE_LIFETIME))
        self.addCleanup(lambda: (history_store.TOKEN_WEIGHT.clear(), history_store.TOKEN_WEIGHT.update(saved[0]),
                                 E.CACHE_LIFETIME.clear(), E.CACHE_LIFETIME.update(saved[1])))
        collector.apply_weights({"token_weights": dict(TW, cache_write_1h=3), "model_weights": {},
                                 "cache_lifetime": {"agent": "1h", "subagent": "1h"}})
        self.assertEqual(history_store.TOKEN_WEIGHT["cache_write_1h"], 3.0)
        self.assertEqual(E.CACHE_LIFETIME, {"agent": "1h", "subagent": "1h"})


if __name__ == "__main__":
    unittest.main()
