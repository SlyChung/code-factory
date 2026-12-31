"""v2.0.0 (part 3, K4): the Efficiency screen's merges by space, from the record bin/merging.py keeps (<tools_dir>/merging/figures.jsonl):
whether two orders at once is right for a space.

  {since, spaces: [{space, merged, conflicts, red, other, stuck, took, full, share}]}

conflicts, red, other: orders sent back from their merge, by what sent them; stuck: those that were stuck for it. took: the middle order's minutes
from confirmed to merged, null where none was. full: the hours the space held as many orders as it takes, a halt's time left out; share: of
the window's. Counts and times only. Standard library only.
"""
import statistics

import halt_source
from inspection_figures import read  # noqa: F401


def figures(lines, now, halts=(), frm=None, to=None):
    lo, hi = max([t for t in (frm, min((l["t"] for l in lines), default=now)) if t is not None]), min(now, to if to is not None else now)
    kept = [l for l in lines if lo <= l["t"] < hi or l["t"] == hi == now]
    out = []
    for space in sorted({str(l.get("space")) for l in lines}):
        mine = [l for l in kept if l.get("space") == space]
        done, back = [l for l in mine if l.get("what") == "merged"], [l for l in mine if l.get("what") == "back"]
        took = [l["took"] for l in done if isinstance(l.get("took"), (int, float))]
        full, since = 0.0, None
        for l in [x for x in lines if x.get("space") == space and x.get("what") == "full"] + [{"t": hi, "on": False}]:
            if l.get("on") and since is None:
                since = l["t"]
            elif not l.get("on") and since is not None:
                a, b = max(since, lo), min(l["t"], hi)
                if b > a:
                    full += halt_source.waited(halts, a, b) if halts else b - a
                since = None
        out.append({"space": space, "merged": len(done), "conflicts": sum(l.get("kind") == "conflict" for l in back),
                    "red": sum(l.get("kind") == "suite" for l in back),
                    "other": sum(l.get("kind") not in ("conflict", "suite") for l in back), "stuck": sum(bool(l.get("stuck")) for l in back),
                    "took": round(statistics.median(took) / 60.0, 1) if took else None, "full": round(full / 3600.0, 1),
                    "share": round(full / (hi - lo), 3) if hi > lo else 0.0})
    return {"since": min((l["t"] for l in lines), default=None), "spaces": out}
