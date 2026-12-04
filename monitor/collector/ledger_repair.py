"""v19.2 addendum (A8): find the rows the ledger fault wrote, and mark them. `factory ledger repair [--apply]` runs it.

The fault (before A6): the ledger kept one running total per agent, and a figure lower than the last was read as a new
session whose whole total was that minute's use. Two sessions of one agent reporting in turn added a whole session's
total at every turn: one agent's minute held 18.5 billion cache reads.

The rule is A6's bound applied backwards. One agent's (or one worker type's) ledger rows in one minute, the four kinds of
token together, above `bound` (monitor.ledger_minute_bound) are the fault's, and every row of that agent and minute is
marked. With them: the history's weights for that agent and minute (usage), the wake-ups of that agent (turns) and the
runs of that worker type whose span holds the minute. The true increases of those minutes are lost; nothing is
invented for them. A whole total the fault added below the bound is not found: a minute that looks like a session's
is not told from one. Nothing is deleted: a marked row stays, and every figure leaves it out.

A dry run by default: the rows it would mark by day and agent, and each day's ledger total before and after. --apply
marks them, in one transaction. A second run finds nothing (marked rows are not read again). Standard library only.
"""
import datetime

KINDS = "input + output + cache_read + cache_write"


class Refusal(Exception):
    """Nothing changed: no database, or one the monitor has not opened on this release."""


def _has_marks(con):
    return all("marked" in {r[1] for r in con.execute("PRAGMA table_info(%s)" % t).fetchall()}
               for t in ("ledger", "usage", "turns", "runs"))


def find(con, bound):
    """-> [(minute, agent, sub, rows, tokens)]: each agent's (or worker type's) unmarked minutes above the bound."""
    return [tuple(r) for r in con.execute(
        "SELECT minute, agent, sub, COUNT(*), SUM(%s) FROM ledger WHERE marked = 0 GROUP BY minute, agent, sub "
        "HAVING SUM(%s) > ? ORDER BY minute, agent, sub" % (KINDS, KINDS), (bound,)).fetchall()]


def _day(minute, tz):
    return datetime.datetime.fromtimestamp(minute * 60.0, tz).date().isoformat()


def report(con, found, tz):
    """{(day, agent): [rows, tokens]} and {day: (total before, total after)} for the days the found minutes are on."""
    by, days = {}, {}
    for minute, agent, sub, n, tokens in found:
        name = agent + ("." + sub if sub else "")
        r = by.setdefault((_day(minute, tz), name), [0, 0])
        r[0] += n
        r[1] += tokens
    for day in sorted({d for d, _ in by}):
        d = datetime.date.fromisoformat(day)
        lo = datetime.datetime(d.year, d.month, d.day, tzinfo=tz).timestamp()
        hi = lo + 86400
        before = con.execute("SELECT COALESCE(SUM(%s), 0) FROM ledger WHERE marked = 0 AND minute >= ? AND minute < ?"
                             % KINDS, (int(lo // 60), int(hi // 60))).fetchone()[0]
        lost = sum(t for (dd, _), (_, t) in by.items() if dd == day)
        days[day] = (before, before - lost)
    return by, days


def mark(con, found):
    """Mark the found minutes' rows: the ledger's, the history's weights, the wake-ups and the runs that hold them."""
    con.execute("BEGIN IMMEDIATE")
    try:
        for minute, agent, sub, _, _ in found:
            con.execute("UPDATE ledger SET marked = 1 WHERE minute = ? AND agent = ? AND sub = ?", (minute, agent, sub))
            a, b = minute * 60.0, minute * 60.0 + 60.0
            if sub:
                con.execute("UPDATE usage SET marked = 1 WHERE minute = ? AND agent LIKE ? ESCAPE '\\'",
                            (minute, _like(agent) + "/" + _like(sub) + "%"))
                con.execute("UPDATE runs SET marked = 1 WHERE parent = ? AND name = ? AND t0 < ? AND (t1 IS NULL OR t1 > ?)",
                            (agent, sub, b, a))
            else:
                con.execute("UPDATE usage SET marked = 1 WHERE minute = ? AND agent = ?", (minute, agent))
                con.execute("UPDATE turns SET marked = 1 WHERE agent = ? AND t0 < ? AND t1 > ?", (agent, b, a))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def _like(s):
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def repair(path, bound, tz, apply=False, out=None):
    """The command's work on the history database at `path`; -> 0. Raises Refusal (nothing changed)."""
    import os
    import sqlite3
    import sys
    out = out or sys.stdout
    if not os.path.isfile(path):
        raise Refusal("no history database at %s: nothing to repair" % path)
    # read-only for a dry run: the file is not touched
    con = sqlite3.connect(("file:%s?mode=ro" % path) if not apply else path, uri=not apply, isolation_level=None,
                          timeout=30)
    try:
        if not _has_marks(con):
            raise Refusal("the history database has no `marked` column yet: restart the monitor on this release first, "
                          "then run the repair again")
        found = find(con, bound)
        if not found:
            print("nothing to mark: no agent's minute holds more than %d tokens" % bound, file=out)
            return 0
        by, days = report(con, found, tz)
        print("minutes above the bound (%d tokens, the four kinds together, one agent in one minute):" % bound, file=out)
        for (day, name), (n, tokens) in sorted(by.items()):
            print("  %s  %s  %d rows  %d tokens" % (day, name, n, tokens), file=out)
        print("each day's ledger, before and after:", file=out)
        for day, (before, after) in sorted(days.items()):
            print("  %s  before %d  after %d" % (day, before, after), file=out)
        rows = sum(n for _, _, _, n, _ in found)
        if not apply:
            print("dry run: nothing marked; --apply marks them (%d rows)" % rows, file=out)
            return 0
        mark(con, found)
        print("marked %d rows in %d minutes; every figure leaves them out from the monitor's next read, and the meter's "
              "fit is taken again without them" % (rows, len(found)), file=out)
        return 0
    finally:
        con.close()
