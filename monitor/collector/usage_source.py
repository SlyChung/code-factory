"""Weekly usage from the usage gate's meter file, or, preferred whenever a live session reports it, from
the engine's own rate limit (the mod's v1.3 `rate_limit`, seven_day). Read-only; nothing here writes except the
optional series file (and, through the history store's callbacks, the history database). The meter is re-read on
every poll. Nothing about the reset weekday or hour is assumed: week_start and reset_at come from the reading's own
reset time each time. Every reading says where it came from: `source` is "rate_limits" or "meter"."""
import datetime
import json
import math
import os
import tempfile
import threading
import time

import factory_site as site  # noqa: E402

DEFAULT_THRESHOLD = 87.0   # same default as _tools/write_fence/usage_gate.py
MAX_FILE = 65536           # bytes read from the meter / threshold file
HOUR = 3600
BURN_WINDOW = 3 * HOUR
DRAWN_STALE = 600          # v21.3: seconds without any status line drawn: the live figure is shown, and not kept
FALLBACK_OFFSET = datetime.timezone.utc
CHECK = "usage-check"        # v21.6: bin/usagecheck.py's NAME, the session asked for a reading before a hold lifts
SAME_WEEK = HOUR             # reset times this close are the same week (the meter's and the engine's may differ a little)


def display_tz():
    """(tzinfo, note). The factory's time zone (project.timezone) via zoneinfo; UTC when the system has no tz data for it."""
    name = site.SITE.timezone
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name), None
    except Exception:  # ZoneInfoNotFoundError, ImportError, ...
        return FALLBACK_OFFSET, "no tz data for %s: UTC used" % name


def iso(ts, tz):
    return datetime.datetime.fromtimestamp(ts, tz).replace(microsecond=0).isoformat()


def _number(value):
    """A finite JSON number, never a bool or a string (as usage_gate._number)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("not a number")
    if not math.isfinite(value):
        raise ValueError("not finite")
    return float(value)


def parse_meter(text):
    """As usage_gate.parse_meter. Raises ValueError (json errors are ValueError too)."""
    m = json.loads(text)
    if not isinstance(m, dict):
        raise ValueError("meter is not an object")
    used, resets, seen = _number(m.get("used_percentage")), _number(m.get("resets_at")), _number(m.get("observed_at"))
    if not 0 <= used <= 100:
        raise ValueError("used_percentage outside 0..100")
    if resets <= 0 or seen <= 0:
        raise ValueError("a timestamp is not positive")
    out = {"used_percentage": used, "resets_at": resets, "observed_at": seen}
    try:                                 # v21.3: when its response came, where the meter can say
        if _number(m.get("responded_at")) > 0:
            out["responded_at"] = float(m["responded_at"])
    except ValueError:
        pass
    if m.get("agent") == CHECK:          # v21.6 (K2): the usage check's session brought it, not an agent's turn
        out["check"] = True
    return out


def valid_threshold(value):
    """value when it is a number in 1..100 (gate.threshold from factory.toml), else None."""
    try:
        value = _number(value)
    except ValueError:
        return None
    return value if 1 <= value <= 100 else None


def read_threshold(path):
    """The number in the file; DEFAULT_THRESHOLD when missing, empty, not a number or outside 1..100."""
    try:
        with open(path, "rb") as h:
            value = _number(float(h.read(MAX_FILE).decode("utf-8").strip()))
        if 1 <= value <= 100:
            return value
    except (OSError, ValueError):
        pass
    return DEFAULT_THRESHOLD


def slope_per_hour(samples):
    """Least-squares slope in % per hour over [(t_seconds, used_pct)]; None with fewer than 2 samples or no spread."""
    if len(samples) < 2:
        return None
    xs = [(t - samples[0][0]) / HOUR for t, _ in samples]
    ys = [v for _, v in samples]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def _clean_num(v):
    v = round(v, 4)
    return int(v) if v == int(v) else v


class UsageSource:
    def __init__(self, meter_path, threshold_path=None, series_file=None, clock=time.time, tz=None, history=None,
                 threshold=None):
        """threshold: the factory's gate.threshold; when it is a number in 1..100 it is the target and the file is not read."""
        self.meter_path = meter_path
        self.threshold = valid_threshold(threshold) if threshold is not None else None
        self.threshold_path = threshold_path or os.path.join(os.path.dirname(meter_path), "threshold")
        self.series_file = series_file
        self.clock = clock
        if tz is None:
            tz, self.tz_note = display_tz()
        else:
            self.tz_note = None
        self.tz = tz
        self.lock = threading.Lock()
        self.resets_at = None
        self.series = []      # [(t_seconds, used_pct, source)]
        self._restored = False
        # history: an object with record_usage(t, used_pct, source, resets_at) and hourly_series(resets_at) -> [(t, used,
        # source)] (the history store): every reading is kept there, and the hourly series survives a restart.
        self.history = history
        self._last_seen = None

    def iso(self, ts):
        return iso(ts, self.tz)

    # -- series persistence (only when --series-file is given) --
    def _restore(self, resets_at):
        if self._restored:
            return
        self._restored = True
        if self.history is not None:
            try:
                self.series = [(float(t), float(v), str(src)) for t, v, src in self.history.hourly_series(resets_at)][-1000:]
            except Exception:
                self.series = []
            if self.series or not self.series_file:
                return
        if not self.series_file:
            return
        try:
            with open(self.series_file, "rb") as h:
                doc = json.loads(h.read(4 * MAX_FILE).decode("utf-8"))
            if not isinstance(doc, dict) or _number(doc.get("resets_at")) != resets_at:
                return
            out = []
            for row in doc.get("series", []):
                src = row.get("source") if row.get("source") in ("meter", "rate_limits") else "meter"
                out.append((_number(row["t"]), _number(row["used_pct"]), src))
            self.series = sorted(out)[-1000:]
        except (OSError, ValueError, KeyError, TypeError):
            self.series = []

    def _persist(self):
        if not self.series_file:
            return
        doc = {"resets_at": self.resets_at, "series": [{"t": t, "used_pct": v, "source": src} for t, v, src in self.series]}
        d = os.path.dirname(os.path.abspath(self.series_file))
        try:
            fd, tmp = tempfile.mkstemp(prefix=".series.", dir=d)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as h:
                    json.dump(doc, h)
                os.replace(tmp, self.series_file)
            except BaseException:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
                raise
        except OSError:
            pass  # persistence is best effort; the in-memory series is unaffected

    def read_meter(self):
        """-> (meter dict | None, error | None)."""
        try:
            with open(self.meter_path, "rb") as h:
                raw = h.read(MAX_FILE + 1)
            if len(raw) > MAX_FILE:
                raise ValueError("meter file too large")
            return parse_meter(raw.decode("utf-8")), None
        except FileNotFoundError:
            return None, "no meter file"
        except OSError as e:
            return None, "meter file unreadable (%s)" % type(e).__name__
        except (ValueError, RecursionError) as e:
            kind = "not valid JSON" if isinstance(e, json.JSONDecodeError) else "invalid: %s" % str(e)[:60]
            return None, "meter file malformed (%s)" % kind

    def drawings(self):
        """v21.3: when each agent's status line was last drawn (readings.json, beside the meter), those that read."""
        try:
            with open(os.path.join(os.path.dirname(self.meter_path), "readings.json"), "rb") as h:
                agents = json.loads(h.read(16 * MAX_FILE).decode("utf-8"))["agents"]
            agents = [r for name, r in agents.items() if name != CHECK]     # v21.6: drawn whatever happens to the agents'
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
            return []
        out = []
        for r in agents:
            try:
                out.append(_number(r.get("read_at")))
            except (ValueError, TypeError, AttributeError):
                pass
        return out

    @staticmethod
    def _told(m, live, now):
        """v21.3: whether the meter says when its response came, for a week that has not reset and is no earlier than a
        live session's."""
        return (m is not None and m.get("responded_at") is not None and m["responded_at"] <= now < m["resets_at"]
                and not (live is not None and (live.get("resets_at") or 0) - m["resets_at"] >= SAME_WEEK))

    def poll(self, live=None):
        """Read the usage now. -> (usage dict | None, source dict). Never raises; never invents a number.
        live: the freshest seven_day rate limit a live session reported ({"pct", "resets_at" epoch | None, "at"}) or
        None. When given, it is the reading (source "rate_limits"); its reset time, else the meter's, sets the week.
        Otherwise the meter is (source "meter"). v21.3: a meter that says when its response came is the reading, live or
        not: a mod that connects again re-sends the figure its session last had, received now, however old it is. Once
        no status line is drawn (DRAWN_STALE) the live figure is shown again, and not kept: it may be such a one, as
        when a machine that slept wakes, and nothing says otherwise."""
        m, err = self.read_meter()
        drawings = self.drawings()
        now = self.clock()               # read after the files: a drawing written meanwhile is not ahead of it
        drawn = max((t for t in drawings if t <= now), default=None)
        told = self._told(m, live, now)
        standing = told and drawn is not None and now - drawn <= DRAWN_STALE
        if told and live is not None and (live["at"] <= m["responded_at"]
                                          or m["resets_at"] - (live.get("resets_at") or m["resets_at"]) >= SAME_WEEK):
            live = None                  # older than the meter's, or of an earlier week
        kept = None                      # the time the series keeps the figure at, where that is not the reading's own
        if standing or told and live is None:
            # it stands while the status lines are drawn: an idle factory's burn falls to 0. v21.6: never from before its
            # own response, which the usage check may have brought with no agent drawn
            kept = m["responded_at"] if drawn is None else max(drawn, m["responded_at"])
            resets, seen, used, origin = m["resets_at"], m["responded_at"], m["used_percentage"], "meter"
        elif live is not None and (live.get("resets_at") or m is not None and now < m["resets_at"]):
            resets = live.get("resets_at") or m["resets_at"]
            seen, used, origin = live["at"], float(live["pct"]), "rate_limits"
        elif m is not None and now >= m["resets_at"]:     # v21.6: kept past its reset (usage_gate.merge), and over
            return None, {"ok": False, "error": "the week reset, no reading since"}
        elif m is not None:
            resets, seen, used, origin = m["resets_at"], m["observed_at"], m["used_percentage"], "meter"
        else:
            return None, {"ok": False, "error": err}
        kept = seen if kept is None else kept
        keep = origin == "meter" or not told
        week = resets if keep else m["resets_at"]
        with self.lock:
            if self.resets_at is None:
                self._restore(week)          # keeps a saved series only when it is for this very reset
            elif abs(week - self.resets_at) >= SAME_WEEK:   # a new week: the old series is not this week's
                self.series = []
            self.resets_at = week
            changed = False
            if keep and (not self.series or kept - self.series[-1][0] >= HOUR):
                self.series.append((kept, used, origin))     # the reading's own time, not the poll time
                changed = True
            self.series = self.series[-1000:]
            if changed:
                self._persist()
            window = [s[:2] for s in self.series if s[0] >= now - BURN_WINDOW]
            burn = slope_per_hour(window)
            series_out = [{"t": self.iso(t), "used_pct": v, "source": src} for t, v, src in self.series]
            fresh = keep and kept != self._last_seen
            self._last_seen = kept if keep else self._last_seen
        if fresh and self.history is not None:
            try:
                self.history.record_usage(kept, used, origin, resets)
            except Exception:
                pass
        target = self.threshold if self.threshold is not None else read_threshold(self.threshold_path)
        usage = {
            "used_pct": _clean_num(used),
            "target_pct": _clean_num(target),
            "week_start": self.iso(resets - 7 * 24 * HOUR),
            "reset_at": self.iso(resets),
            "burn_pct_per_h_3h": None if burn is None else round(burn, 4),
            "series_hourly": series_out,
            "observed_at": self.iso(seen),
            "source": origin,
            "read_by": "check" if origin == "meter" and m.get("check") else "turn",     # v21.6 (K2)
        }
        src = {"ok": True, "source": origin}
        if origin == "rate_limits" and m is None:
            src["note"] = "meter: %s" % err
        if self.tz_note:
            src["note"] = self.tz_note
        return usage, src
