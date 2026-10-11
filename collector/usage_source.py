"""Weekly usage (SPEC 3.3) from the usage gate's meter file. Read-only; nothing here writes except the optional
series file. The meter is re-read on every poll. Nothing about the reset weekday or hour is assumed: week_start and
reset_at come from the file's `resets_at` each time."""
import datetime
import json
import math
import os
import tempfile
import threading
import time

DEFAULT_THRESHOLD = 87.0   # same default as _tools/write_fence/usage_gate.py
MAX_FILE = 65536           # bytes read from the meter / threshold file
HOUR = 3600
BURN_WINDOW = 3 * HOUR
FALLBACK_OFFSET = datetime.timezone(datetime.timedelta(hours=-5), "UTC-05:00")


def display_tz():
    """(tzinfo, note). Europe/Paris via zoneinfo; a fixed UTC-05:00 (no DST) when the system has no tz data."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("Europe/Paris"), None
    except Exception:  # ZoneInfoNotFoundError, ImportError, ...
        return FALLBACK_OFFSET, "no tz data: fixed UTC-05:00 offset used"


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
    return {"used_percentage": used, "resets_at": resets, "observed_at": seen}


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
    def __init__(self, meter_path, threshold_path=None, series_file=None, clock=time.time, tz=None):
        self.meter_path = meter_path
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
        self.series = []      # [(t_seconds, used_pct)]
        self._restored = False

    def iso(self, ts):
        return iso(ts, self.tz)

    # -- series persistence (only when --series-file is given) --
    def _restore(self, resets_at):
        if self._restored or not self.series_file:
            return
        self._restored = True
        try:
            with open(self.series_file, "rb") as h:
                doc = json.loads(h.read(4 * MAX_FILE).decode("utf-8"))
            if not isinstance(doc, dict) or _number(doc.get("resets_at")) != resets_at:
                return
            out = []
            for row in doc.get("series", []):
                out.append((_number(row["t"]), _number(row["used_pct"])))
            self.series = sorted(out)[-1000:]
        except (OSError, ValueError, KeyError, TypeError):
            self.series = []

    def _persist(self):
        if not self.series_file:
            return
        doc = {"resets_at": self.resets_at, "series": [{"t": t, "used_pct": v} for t, v in self.series]}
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

    def poll(self):
        """Read the meter now. -> (usage dict | None, source dict). Never raises; never invents a number."""
        try:
            with open(self.meter_path, "rb") as h:
                raw = h.read(MAX_FILE + 1)
            if len(raw) > MAX_FILE:
                raise ValueError("meter file too large")
            m = parse_meter(raw.decode("utf-8"))
        except FileNotFoundError:
            return None, {"ok": False, "error": "no meter file"}
        except OSError as e:
            return None, {"ok": False, "error": "meter file unreadable (%s)" % type(e).__name__}
        except (ValueError, RecursionError) as e:
            kind = "not valid JSON" if isinstance(e, json.JSONDecodeError) else "invalid: %s" % str(e)[:60]
            return None, {"ok": False, "error": "meter file malformed (%s)" % kind}
        now = self.clock()
        resets, seen, used = m["resets_at"], m["observed_at"], m["used_percentage"]
        with self.lock:
            if self.resets_at is None:
                self._restore(resets)        # keeps a saved series only when it is for this very reset
            elif resets != self.resets_at:   # a new week: the old series is not this week's
                self.series = []
            self.resets_at = resets
            changed = False
            if not self.series or seen - self.series[-1][0] >= HOUR:
                self.series.append((seen, used))     # the reading's own time, not the poll time
                changed = True
            self.series = self.series[-1000:]
            if changed:
                self._persist()
            window = [s for s in self.series if s[0] >= now - BURN_WINDOW]
            burn = slope_per_hour(window)
            series_out = [{"t": self.iso(t), "used_pct": v} for t, v in self.series]
        target = read_threshold(self.threshold_path)
        usage = {
            "used_pct": _clean_num(used),
            "target_pct": _clean_num(target),
            "week_start": self.iso(resets - 7 * 24 * HOUR),
            "reset_at": self.iso(resets),
            "burn_pct_per_h_3h": None if burn is None else round(burn, 4),
            "series_hourly": series_out,
            "observed_at": self.iso(seen),
        }
        src = {"ok": True}
        if self.tz_note:
            src["note"] = self.tz_note
        return usage, src
