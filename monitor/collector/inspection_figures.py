"""v22.2 (K5): the Efficiency screen's inspections, from the record bin/inspections.py keeps (<tools_dir>/floor/
rulings.jsonl) and the inspector's subagents' runs, each under the order its description names.

  {since, days: [{day, all: side, light: side, strict: side}], total: {all, light, strict}, questions: [[question, n]]}
  side: {n, denied, first, first_denied, waited, took, tokens, filed, later}

A ruling counts on the day it was filed, in the factory's time zone; waited and took (minutes) and tokens are the middle
ruling's, null where none was measured (never zero). later: faults found since in work that was confirmed, on the day
they were found, under the risk that work was confirmed at (none, before v22.2: in `all` alone). Counts, names of
questions and times only: what a fault says stays in the vault. Standard library only.
"""
import datetime
import json
import statistics

import factory_site  # noqa: F401
import names as naming  # noqa: E402  (hooks/, on the path from factory_site)

RISKS = ("light", "strict")
SIDES = ("all",) + RISKS
EARLY = 60.0            # a run may be seen this long before the brief its own subagent reads stamps the start


def read(path):
    """The record's lines, oldest first; [] when there is none."""
    out = []
    try:
        with open(path, encoding="utf-8") as h:
            for raw in h:
                try:
                    got = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(got, dict) and isinstance(got.get("t"), (int, float)):
                    out.append(got)
    except (OSError, TypeError):
        pass
    return out


def spent(line, runs):
    """The tokens of the runs that served a ruling: those named for its order that began while it was ruled on. runs: by
    order, [(start, tokens)]."""
    lo = line.get("began") if line.get("began") is not None else line.get("reported")
    if lo is None:
        return None
    got = [n for t0, n in runs.get(naming.short(line.get("order"))) or [] if lo - EARLY <= t0 <= line["t"]]
    return sum(got) if got else None


def _middle(values, scale=1.0):
    have = [v for v in values if isinstance(v, (int, float))]
    return round(statistics.median(have) / scale, 1) if have else None


def side(rulings, later):
    first = [r for r in rulings if r.get("look") == 1]
    return {"n": len(rulings), "denied": sum(r.get("verdict") == "deny" for r in rulings),
            "first": len(first), "first_denied": sum(r.get("verdict") == "deny" for r in first),
            "waited": _middle([r.get("waited") for r in rulings], 60.0),
            "took": _middle([r.get("took") for r in rulings], 60.0),
            "tokens": _middle([r["tokens"] for r in rulings]),
            "filed": sum(len(r.get("filed") or []) for r in rulings), "later": len(later)}


def _sides(rulings, later):
    return {s: side([r for r in rulings if s == "all" or r.get("risk") == s],
                    [f for f in later if s == "all" or f.get("risk") == s]) for s in SIDES}


def figures(lines, runs, tz, frm=None, to=None):
    """lines: read()'s; runs: [(order, start, tokens)], the inspector's subagents' (history_store.about_runs)."""
    def day(t):
        return datetime.datetime.fromtimestamp(t, tz).date().isoformat()
    kept = [l for l in lines if (frm is None or l["t"] >= frm) and (to is None or l["t"] < to)]
    by_order = {}
    for order, t0, n in runs:
        by_order.setdefault(naming.short(order), []).append((t0, n))
    rulings = [dict(l, tokens=spent(l, by_order)) for l in kept if l.get("what") == "ruling"]
    later = [l for l in kept if l.get("what") == "found later"]
    asked = {}
    for r in rulings:
        for f in r.get("faults") or []:
            asked[f.get("question")] = asked.get(f.get("question"), 0) + 1
    return {"since": min((l["t"] for l in lines), default=None),
            "days": [dict(_sides([r for r in rulings if day(r["t"]) == d], [f for f in later if day(f["t"]) == d]),
                          day=d) for d in sorted({day(l["t"]) for l in rulings + later}, reverse=True)],
            "total": _sides(rulings, later),
            "questions": [list(kv) for kv in sorted(asked.items(), key=lambda kv: (-kv[1], str(kv[0])))]}
