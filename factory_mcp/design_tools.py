"""design_tools.py -- v18.7 (K4): tools for a design session, so it can see where a phase stands. They read the vault and
the kit's own records, and write nothing (v2.0.0, part 5, K5): an answer or a change is a document the owner's tracker
delivers, or the owner's own on his dashboard.

  goal       one goal's state and, read from the unplanned board, what holds it from opening (v19.3, K9: the
             readiness check retired); its open questions, its gaps by kind
  unplanned  the unplanned board (v19.3, K3): every open gap and the kit check's rows, who has each and since when
  plan       the phase as rows: each task, what it waits for, its rank and its trade; the review's operations
  questions  what is open, each as one packet; the provisional decisions to confirm; the gaps the owner has
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
for _p in (HERE, os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import names as naming  # noqa: E402
import rulings  # noqa: E402

PAGE = 20                 # questions answers this many at a time; offset pages
MAX_BYTES = 4096          # and at most this many bytes, as the figures tools
MAX_OPTIONS = 600         # characters of one question's options shown in its packet


class Refused(Exception):
    """A call the tool will not make, with the reason to read."""


# ---------------------------------------------------------------- reading the vault

def _decisions(config):
    import provisional
    return provisional.read(config.vault_dir).get("decisions") or {}


# ---------------------------------------------------------------- the read tools

def goal(config, gid):
    """v19.3 (K9): a goal's state and what holds it from opening, read from the unplanned board (the readiness check
    retired); its open questions and gaps by kind, as before."""
    qs = [q for q in rulings.questions(config) if q["goal"] == gid]
    kinds = {}
    for q in qs:
        kinds[q["kind"] or "none"] = kinds.get(q["kind"] or "none", 0) + 1
    out = {"goal": gid, "state": None, "opens": None, "held_by": [],
           "open_questions": sorted(q["title"] for q in qs if not q["settled"]), "gaps_by_kind": kinds}
    import board
    if board.exists(config.vault_dir):
        import unplanned
        rec = board.load(config.vault_dir)
        g = rec.goals.get(gid)
        out["state"] = (g or {}).get("front", {}).get("state")
        out["opens"] = out["state"] not in (None, "planned") or unplanned.opens(rec, gid)
        out["held_by"] = [] if out["state"] not in (None, "planned") else unplanned.why_not(rec, gid)
    return out


def unplanned(config, phase=None, closed=False, offset=0):
    """v19.3 (K3): the unplanned board as rows (bin/unplanned.py), PAGE at a time from offset and at most MAX_BYTES:
    every open gap (or closed, with how) and the kit check's rows: level, phase, kind, what is missing, what it holds,
    who has it and since when."""
    import board
    import unplanned as u
    if not board.exists(config.vault_dir):
        raise Refused("the vault has no board record yet: the unplanned board comes with it")
    rows = u.view(board.load(config.vault_dir), board.log_entries(config.vault_dir), phase=phase, closed=closed)
    out = {"total": len(rows), "offset": offset, "rows": []}
    for r in rows[offset:offset + PAGE]:
        row = dict(r, answer=_short(r.get("answer")) or None, missing=_short(r["missing"]), since=u.when(r["since"]), closed=u.when(r["closed"]) if r["closed"] else None)
        if out["rows"] and _size(dict(out, rows=out["rows"] + [row])) > MAX_BYTES:     # one row at least: a page moves on
            out["cut"] = "at %d bytes: page on with offset %d" % (MAX_BYTES, offset + len(out["rows"]))
            break
        out["rows"].append(row)
    return out


def _review_operations(config, gid):
    """The goal note's `## Operations` (v19.3: the readiness review retired), else an old review's."""
    for rel, path in rulings.notes(config, "Board/Goals"):
        if os.path.splitext(os.path.basename(rel))[0] == gid:
            body = rulings.front(rulings.read(path))[1]
            if "## Operations" in body:
                section = body.split("## Operations", 1)[1].split("\n## ", 1)[0]
                return [l.strip("- ").strip() for l in section.splitlines() if l.strip()]
    for rel, path in rulings.notes(config, "Design"):
        props, body = rulings.front(rulings.read(path))
        if props.get("type") == "review" and gid in str(props.get("goal")):
            section = body.split("## Operations", 1)[1].split("\n## ", 1)[0] if "## Operations" in body else ""
            return [l.strip("- ").strip() for l in section.splitlines() if l.strip()]
    return []


def plan(config, gid):
    import vaultnotes
    try:
        import floor
        orders = floor.orders(config)
    except Exception:
        orders = {}
    trade_of = {}
    for o in orders.values():
        trade_of[o.get("task")] = o.get("trade")
    rows = []
    for rel, path in rulings.notes(config, "Board/Tasks"):
        props, _ = rulings.front(rulings.read(path))
        if props.get("type") != "task" or vaultnotes.board_id(props.get("goal") or "") != gid:
            continue
        tid = props.get("id") or os.path.splitext(os.path.basename(path))[0]
        rows.append({"id": tid, "title": _title(path), "state": props.get("state"), "rank": props.get("rank"),
                     "waits_for": [vaultnotes.board_id(w) for w in props.get("waits_for") or []],
                     "component": props.get("component"), "trade": trade_of.get(tid),
                     "stream": None})          # a later release adds streams: the column is kept
    rows.sort(key=lambda r: (r["rank"] if isinstance(r["rank"], (int, float)) else 1e9, naming.sort_key(r["id"])))
    return {"goal": gid, "rows": rows, "operations": _review_operations(config, gid)}


def _title(path):
    for line in rulings.read(path).splitlines():
        if line.startswith("# "):
            return line[2:].split(" · ", 1)[-1].strip()
    return None


def _size(obj):
    return len(json.dumps(obj, ensure_ascii=False).encode("utf-8"))      # as sent, spaces and all


def _short(text, limit=MAX_OPTIONS):
    text = text or ""
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "\u2026"


def _escalated(config, answered=()):
    """The open gaps escalated to the owner (`factory board gap escalate`), from the unplanned board; none without a
    board record."""
    import board
    import unplanned as u
    if not board.exists(config.vault_dir):
        return []
    return [{"gap": r["gap"], "level": r["level"], "phase": r["phase"], "kind": r["kind"], "missing": r["missing"],
             "holds": r["holds"], "since": u.when(r["since"])}
            for r in u.gap_rows(board.load(config.vault_dir)) if r["who"] == "owner" and r["gap"] not in answered]


def questions(config, goal=None, offset=0):
    """Every open question in the vault (of one goal when named) that no letter waiting for the vault answers, PAGE at a
    time from offset and at most MAX_BYTES; the provisional decisions to confirm, each with who is to; and the gaps
    escalated to the owner."""
    done = rulings.waiting(config)
    packets = [{"question": q["title"], "goal": q["goal"], "kind": q["kind"], "options": _short(q["options"]),
                "default": q["default"], "undo": q["undo"], "touches": q["touches"][:5]}
               for q in rulings.questions(config) if not q["settled"] and q["title"] not in done["questions"]
               and (goal is None or q["goal"] == goal)]
    provisional = [{"decision": t, "made": d.get("made"), "confirm_by": d.get("confirm_by")}
                   for t, d in sorted(_decisions(config).items())
                   if d.get("provisional") == "true" and t not in done["decisions"]]
    escalated = _escalated(config, done["gaps"])                    # the review of #45 (spec 6): the gaps that wait on the owner
    offset = max(0, int(offset or 0))
    out = {"total": len(packets), "offset": offset, "provisional_total": len(provisional),
           "provisional": provisional[:PAGE], "escalated_total": len(escalated), "escalated": escalated[:PAGE]}
    shown = packets[offset:offset + PAGE]
    narrow = "goal" if goal is None else "offset"

    def whole(rows):
        return dict(out, questions=rows, cut={"of": len(packets), "shown": len(rows), "narrow": narrow})
    room = MAX_BYTES // 2 if shown else MAX_BYTES               # half is the questions': a page always moves on
    while out["provisional"] and _size(whole([])) > room:
        out["provisional"].pop()
    while out["escalated"] and _size(whole([])) > room:
        out["escalated"].pop()
    if shown and _size(whole(shown[:1])) > MAX_BYTES:            # one alone too long: cut short, never left out
        shown[0] = dict(shown[0], options=_short(shown[0]["options"], 300), default=_short(shown[0]["default"], 200),
                        undo=_short(shown[0]["undo"], 200), touches=shown[0]["touches"][:2])
    while len(shown) > 1 and _size(whole(shown)) > MAX_BYTES:
        shown.pop()
    out["questions"] = shown
    if offset + len(shown) < len(packets):
        out["cut"] = {"of": len(packets), "shown": len(shown), "next_offset": offset + len(shown), "narrow": narrow}
    return out
