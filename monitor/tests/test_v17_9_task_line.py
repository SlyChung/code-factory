"""v17.9 (K4): weighted tokens per task done, by day: a daily line beside the "By release" table, with a mark at each
release from the installs record. A day with no task done has no point; an undercounted day (v17.8) is drawn hollow."""
import datetime
import unittest

import _collector_support  # noqa: F401  (the collector on the path)
import efficiency
import history_store as H

UTC = datetime.timezone.utc
DAY = 86400
T0 = 1793000000 - 1793000000 % DAY            # a day's start, UTC
TW = dict(H.TOKEN_WEIGHT)
MW = dict({k.lower(): v for k, v in H.MODEL_WEIGHT.items()}, default=H.DEFAULT_MODEL_WEIGHT)


def row(t, agent, calls=1, i=0):
    return {"minute": int(t // 60), "agent": agent, "sub": "", "model": "Opus", "activity": "code", "task": "",
            "input": i, "output": 0, "cache_read": 0, "cache_write": 0, "calls": calls, "starts": 0, "weighted_only": 0,
            "w": 0, "estimated": 1, "no_usage": 0}


def day(n):
    return datetime.datetime.fromtimestamp(T0 + n * DAY, UTC).date().isoformat()


class TaskLine(unittest.TestCase):
    def fortnight(self):
        rows, done = [], []
        for n in range(14):
            rows.append(row(T0 + n * DAY + 3600, "builders", i=1000 * (n + 1)))
            if n != 5:                                        # day 5: no task done
                done.append({"day": day(n), "agent": "builders"})
        rows.append(row(T0 + 9 * DAY + 7200, "keeper", calls=4))     # day 9: calls in an hour with no tokens
        ups = [{"short": "v17.8", "d": day(3), "source": "install", "at": None},
               {"short": "v17.9", "d": day(10), "source": "install", "at": None}]
        return rows, done, ups

    def test_the_series(self):
        rows, done, ups = self.fortnight()
        doc = efficiency.figures(rows, {"tasks_done": done}, [], TW, MW, now=T0 + 14 * DAY, tz=UTC,
                                 week_start=T0 + 7 * DAY, upgrades=ups)
        line = doc["task_line"]
        self.assertEqual([p["day"] for p in line["days"]], [day(n) for n in range(14)])
        by = {p["day"]: p for p in line["days"]}
        self.assertEqual(by[day(0)]["per_task"], 1000 * 5)
        self.assertIsNone(by[day(5)]["per_task"], "no task done: no point")
        self.assertTrue(by[day(9)]["undercounted"], "drawn hollow")
        self.assertFalse(by[day(8)]["undercounted"])
        self.assertEqual(line["releases"], [{"release": "v17.8", "day": day(3)}, {"release": "v17.9", "day": day(10)}])
