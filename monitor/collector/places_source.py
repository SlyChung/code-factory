"""v21.7: the Places screen's document (GET /api/places), from bin/placelog.py: every place now, and its history.

Read only, and kept between requests as v21's screens are (kept.Kept): a request never waits on a full read of the
board. The history is read again only when a minute has passed: its columns are hours and days. Standard library only.

  {now, tz, ceiling, counts, why, next, pool, own, trades, folded, inspector, ranges: {24h, 14d}, offsets}
"""
import datetime
import time

import kept

CACHE_SECONDS = 10.0
HISTORY_SECONDS = 60.0
OFFSET_DAYS = 400              # the clock's changes are said so far back, and to the start of the record


class PlacesSource:
    def __init__(self, config, clock=time.time, cache_seconds=CACHE_SECONDS, tz=None, wait=None):
        self.config, self.clock, self.tz, self.cache_seconds = config, clock, tz, cache_seconds
        self._history = None                      # (when, the ranges)
        self._kept = kept.Kept(self.build, cache_seconds, wait=wait, clock=clock, name="places")

    def build(self):
        """-> (status, body)."""
        import board
        import placelog
        now = self.clock()
        vault = getattr(self.config, "vault_dir", None)
        if not vault or not board.exists(vault):
            return 503, {"error": "no board record (a vault not converted to v19.1's record)"}
        try:
            rec = board.load(vault)
        except (board.Unreadable, OSError, ValueError) as e:
            return 503, {"error": "the board's record cannot be read: %s" % e}
        tz = self.tz or placelog.zone(self.config) or datetime.timezone.utc
        try:
            doc = placelog.view(self.config, rec, now)
            if self._history is None or not 0 <= now - self._history[0] < HISTORY_SECONDS:
                self._history = (now, placelog.history(self.config, now, tz), placelog.offsets(
                    min(doc.get("measured_since") or now, now - OFFSET_DAYS * 86400), now, tz))
        except Exception as e:                    # one item this reading does not expect is a 503, never a crash
            return 503, {"error": "the places could not be worked out: %s: %s" % (type(e).__name__, e)}
        return 200, dict(doc, now_iso=placelog.iso(now, tz), ranges=self._history[1],
                         offsets=self._history[2])

    def doc(self):
        got, info = self._kept.get()
        if got is None:
            return kept.pending(info, "the places", self.clock)
        code, doc = got
        if code == 200 and info["age"] is not None and info["age"] > self.cache_seconds:
            doc = kept.stamp(doc, info, self.clock)
        return code, doc

    def poll(self):
        """The collector's board thread keeps the document young, so a request finds it built."""
        self._kept.poll()
