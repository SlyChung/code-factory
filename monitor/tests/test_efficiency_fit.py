"""Weighted tokens and the calibration to the week (v15, K1): collector/efficiency.py, pure functions.

  Weights     a weighted token is each kind times its weight times the model's; applied when a figure is computed, so a
              changed weight recomputes the past
  Fit         weekly-limit points per million weighted tokens, from the meter's readings against the fleet's weighted
              tokens over the same intervals, with r² and the number of readings; too few readings: no fit, and why
  Residual    the meter minus what the fit gives the fleet: outside the fleet; never below 0 without saying so
"""
import unittest

from _collector_support import REPO  # noqa: F401  (puts collector/ on sys.path)

import efficiency as E

TW = {"input": 1, "output": 5, "cache_read": 0.1, "cache_write": 1.25}
MW = {"opus": 5, "fable": 5, "sonnet": 3, "haiku": 1, "default": 3}
H = 3600.0


class Weights(unittest.TestCase):
    def test_a_weighted_token_is_each_kind_times_its_weight_times_the_model_s(self):
        row = {"model": "Sonnet", "input": 100, "output": 20, "cache_read": 1000, "cache_write": 40}
        self.assertEqual(E.weigh(row, TW, MW), (100 + 100 + 100 + 50) * 3)
        self.assertEqual(E.weigh(dict(row, model="Haiku"), TW, MW), 350)
        self.assertEqual(E.weigh(dict(row, model="Mystery"), TW, MW), 350 * 3, "an unknown model takes the default")
        self.assertEqual(E.weigh(dict(row, model=""), TW, MW), 350 * 3)

    def test_a_changed_weight_recomputes_the_past(self):
        rows = [{"model": "Opus", "input": 10, "output": 2, "cache_read": 100, "cache_write": 0}] * 3
        before = sum(E.weigh(r, TW, MW) for r in rows)
        after = sum(E.weigh(r, dict(TW, cache_read=0.5), MW) for r in rows)
        self.assertEqual((before, after), ((10 + 10 + 10) * 5 * 3, (10 + 10 + 50) * 5 * 3))

    def test_a_weighted_only_row_keeps_its_weighted_figure(self):
        # the days copied in from the history before v15 (K8's backfill): their kinds were never kept
        self.assertEqual(E.weigh({"model": "Opus", "weighted_only": 1, "w": 1234}, TW, MW), 1234)

    def test_the_weights_in_use_are_named(self):
        self.assertEqual(E.weights_text(TW, MW),
                         "input 1 · output 5 · cache read 0.1 · cache write 1.25; Opus 5 · Fable 5 · Sonnet 3 · Haiku 1 · other 3")


def readings(slope, rate, xs, start=0.0, step=H, used0=1.0, week=1):
    """Meter readings every `step` seconds; the fleet's weighted tokens in each interval are xs[i]; the meter moves by
    slope (points per million) x tokens + rate (points per hour) x hours."""
    out, used, t = [(start, used0, week)], used0, start
    for x in xs:
        t += step
        used += slope * x / 1e6 + rate * step / H
        out.append((t, used, week))
    return out


class Fit(unittest.TestCase):
    def fleet(self, xs, start=0.0, step=H):
        spans = {(start + i * step, start + (i + 1) * step): x for i, x in enumerate(xs)}
        return lambda t0, t1: spans.get((t0, t1), 0)

    def test_the_fit_recovers_points_per_million_and_says_how_good_it_is(self):
        xs = [2e6, 5e6, 1e6, 8e6, 3e6, 6e6, 4e6, 7e6, 2.5e6, 9e6]
        f = E.fit(E.intervals(readings(0.05, 0.1, xs), self.fleet(xs)))
        self.assertAlmostEqual(f["slope"], 0.05, places=6)
        self.assertAlmostEqual(f["rate"], 0.1, places=6)
        self.assertAlmostEqual(f["r2"], 1.0, places=6)
        self.assertEqual(f["n"], 10)

    def test_too_few_readings_to_fit_says_so(self):
        xs = [2e6, 5e6, 1e6]
        f = E.fit(E.intervals(readings(0.05, 0.1, xs), self.fleet(xs)))
        self.assertIsNone(f["slope"])
        self.assertEqual((f["n"], f["reason"]), (3, "too few readings to fit: 3 of the 8 needed"))

    def test_no_fleet_tokens_in_the_readings_is_no_fit(self):
        xs = [0] * 10
        f = E.fit(E.intervals(readings(0.05, 0.1, xs), self.fleet(xs)))
        self.assertIsNone(f["slope"])
        self.assertEqual(f["reason"], "no fleet tokens in the readings' intervals")

    def test_an_interval_across_a_reset_is_left_out(self):
        xs = [2e6, 5e6, 1e6, 8e6, 3e6, 6e6, 4e6, 7e6, 2.5e6, 9e6]
        r = readings(0.05, 0.1, xs)
        r = [(t, u, 1 if i < 5 else 2) for i, (t, u, _) in enumerate(r)]   # the week reset between readings 4 and 5
        iv = E.intervals(r, self.fleet(xs))
        self.assertEqual(len(iv), 9, "the interval that crosses the reset is not a reading of the fleet")

    def test_noise_lowers_r2(self):
        xs = [2e6, 5e6, 1e6, 8e6, 3e6, 6e6, 4e6, 7e6, 2.5e6, 9e6]
        r = readings(0.05, 0.1, xs)
        r = [(t, u + (0.05 if i % 2 else -0.05), w) for i, (t, u, w) in enumerate(r)]   # the meter's own jitter
        f = E.fit(E.intervals(r, self.fleet(xs)))
        self.assertLess(f["r2"], 0.9, "a poor fit says so in r2")
        self.assertGreater(f["se"], 0, "and in its error bar")
        self.assertAlmostEqual(E.fit(E.intervals(readings(0.05, 0.1, xs), self.fleet(xs)))["se"], 0.0, places=9, msg="a clean fit has none")


class Residual(unittest.TestCase):
    FIT = {"slope": 0.05, "rate": 0.1, "r2": 0.97, "n": 40}

    def test_the_residual_is_the_meter_minus_the_fleet_s_share(self):
        self.assertEqual(E.residual(10.0, 100e6, self.FIT), {"pct": 5.0, "over": False})

    def test_a_negative_residual_reads_0_and_says_so(self):
        self.assertEqual(E.residual(3.0, 100e6, self.FIT), {"pct": 0.0, "over": True})

    def test_no_fit_no_residual(self):
        self.assertIsNone(E.residual(10.0, 100e6, {"slope": None, "n": 3, "reason": "x"}))

    def test_a_requirement_s_share_of_the_week_with_its_error_bar(self):
        got = E.share_of_week(2e6, self.FIT)
        self.assertAlmostEqual(got["pct"], 0.1)
        self.assertEqual(got["r2"], 0.97)
        self.assertEqual(got["n"], 40)
        self.assertIsNone(E.share_of_week(2e6, {"slope": None, "n": 3, "reason": "x"}))


if __name__ == "__main__":
    unittest.main()


class Estimate(unittest.TestCase):
    """v15, K7: what a phase will cost: its requirements times the fleet's weighted tokens per requirement over the last
    four weeks, as a share of the weekly limit and in weeks at the recent rate, with a range from the weekly spread."""
    FIT = {"slope": 0.05, "rate": 0.1, "r2": 0.97, "n": 40}
    WEEKS = [(4e6, 20), (6e6, 20), (5e6, 25), (3e6, 15)]       # (weighted, proven): 200k, 300k, 200k, 200k a requirement

    def test_a_goal_with_its_tasks_written(self):
        e = E.estimate(10, self.WEEKS, self.FIT)
        self.assertEqual(e["label"], "estimate")
        self.assertEqual((e["n"], e["per_req"]), (10, 18e6 / 80))
        self.assertEqual(e["tokens"], 10 * 18e6 / 80)
        self.assertEqual(e["range"], [10 * 200000, 10 * 300000])
        self.assertAlmostEqual(e["share_pct"], 0.05 * e["tokens"] / 1e6)
        self.assertAlmostEqual(e["weeks"], e["tokens"] / (18e6 / 4))

    def test_no_fit_gives_tokens_and_weeks_only(self):
        e = E.estimate(10, self.WEEKS, {"slope": None, "n": 2, "reason": "x"})
        self.assertIsNone(e["share_pct"])
        self.assertIsNotNone(e["weeks"])

    def test_not_broken_down_yet_and_no_rate_yet(self):
        self.assertEqual(E.estimate(None, self.WEEKS, self.FIT), {"label": "estimate", "text": "not broken down yet"})
        # v16.6 (K1): one wording for no rate, whichever way it has none
        self.assertEqual(E.estimate(10, [(1e6, 0)], self.FIT)["text"], E.NO_FIGURE)
