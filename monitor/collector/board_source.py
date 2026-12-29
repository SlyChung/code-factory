"""The board and the roadmap (v11): the vault's goals, tasks, spec states and conformance record, with what holds each
task, for GET /api/board and GET /api/roadmap. The formats are the kit's method/spec-system.md.

What is read, and nothing else:
  * <vault>/Board/Goals/*.md and <vault>/Board/Tasks/*.md: the front matter, the `# <id> · <title>` heading and the
    requirement lines (`- <sentence> ^<id>`, with a `run:: owner` line under one);
  * <vault>/Specs/**/*.md: the `state::` lines under the headings, with their block IDs; nothing else of a page;
  * <vault>/Conformance/*.md: the front matter and the table's rows;
  * <vault>/Decisions/*.md (vault.decisions): only their `factory:` lines, as Health reads them;
  * the run queue, <mail folder>/<layout.runs>/*.md, through the run console's own parser (bin/fleetruns.py), and the
    verdicts beside the requests in its handled/ (the panel's own reading, W4, is not here);
  * which letters are owed a reply: the letters source's verdicts, by file name only.
Never a letter's body, ask line or subject: a hold names its letter by its Mail id (the owner's) or by the mailbox it
waits on, and the page takes the subject from Mail, which already shows the owner's letters. A run request's purpose
is served written out as the console prints it (visible()); its command block is not served here.

The notes are parsed by bin/vaultnotes.py, the one parser `factory check vault` uses too (v12). A note that cannot
be read as its format says is counted and named (its path in the vault) in `sources`, never fatal.
Standard library only."""
import datetime
import heapq
import json
import os
import re
import sys
import threading
import time
import unicodedata

import factory_site as site  # noqa: E402

KIT = site.KIT
for _part in ("hooks", "bin"):
    _p = os.path.join(KIT, _part)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import kept  # noqa: E402
import mailnames  # noqa: E402
import names as naming  # noqa: E402
from vaultnotes import (  # noqa: E402  the one parser of the vault's formats, shared with `factory check vault`
    CONFORMANCE, GOALS, ID_RE, MAX_AFTER, OUTSIDE, SPECS, TASKS, Malformed, _notes, grouped_notes, link, note_id,
    parse_conformance, parse_goal, parse_spec_page, parse_task, read_note)
import vaultnotes  # noqa: E402

DECISIONS = "Decisions"                          # vault.decisions
MAX_NOTES = 5000                                 # notes of one kind read at once; past this they are counted
CACHE_SECONDS = 10.0                             # a document is rebuilt at most this often
IN_PROGRESS, TO_DO = ("claimed", "proposed done"), ("planned", "open")
HOLD_ORDER = {"you": 0, "loop": 1, "stale": 2}                 # then the others, oldest first
HANDLED_DAYS = 7

# ------------------------------------------------------------------ the vault, read
class Problems:
    def __init__(self):
        self.named = []

    def add(self, rel, why):
        if len(self.named) < 200:
            self.named.append({"note": rel, "why": why})


@vaultnotes.looks_once
def read_vault(vault, decisions=DECISIONS):
    """-> the vault's board, spec states, conformance and upgrades, with the problems found and the folders missing."""
    problems, missing, counts = Problems(), [], {}
    goals, tasks, specs, conf, ups = {}, {}, {}, {}, []

    def each(sub, parse, into, recursive=False, keyed=True, grouped=False):
        # v15.2 (method/vault-layout.md): tasks and conformance flat or in their goal's folder, keyed by the file's name
        found = grouped_notes(os.path.join(vault, sub), vault=vault) if grouped else _notes(os.path.join(vault, sub), recursive, vault=vault)
        if found is None or found == OUTSIDE:
            missing.append(sub.replace(os.sep, "/"))
            counts[sub.replace(os.sep, "/")] = 0
            if found == OUTSIDE:
                problems.add(sub.replace(os.sep, "/"), "a link out of the vault, not read")
            return
        counts[sub.replace(os.sep, "/")] = len(found)
        for rel, path in found[:MAX_NOTES]:
            name = os.path.join(sub, rel).replace(os.sep, "/")
            nid = note_id(rel) if grouped else rel[:-3]
            if keyed and not ID_RE.fullmatch(nid):
                problems.add(name, "the name is not a board ID")
                continue
            try:
                into(nid, parse(read_note(path), nid) if keyed else parse(read_note(path)), name)
            except Malformed as e:
                problems.add(name, str(e))
        for rel, _ in found[MAX_NOTES:]:
            problems.add(os.path.join(sub, rel).replace(os.sep, "/"), "past the note limit")

    def put(table):
        def into(nid, value, name):
            table[nid] = value
        return into

    def put_spec(nid, value, name):
        specs[nid.rsplit("/", 1)[-1]] = value


    each(GOALS, parse_goal, put(goals))
    each(TASKS, parse_task, put(tasks), grouped=True)
    each(SPECS, parse_spec_page, put_spec, recursive=True, keyed=False)
    each(CONFORMANCE, parse_conformance, put(conf), grouped=True)
    for tid, t in list(tasks.items()):
        if t["goal"] not in goals:
            problems.add("%s/%s.md" % (TASKS.replace(os.sep, "/"), tid), "its goal is not on the board")
            del tasks[tid]
    try:                                          # v2.0.0 (K4): a requirement of the spec's is read where it stands
        import specreqs
        spec = specreqs.read(vault) if any(r.get("spec") for t in tasks.values() for r in t["requirements"]) else {}
        for t in tasks.values():
            for r in t["requirements"]:
                r["text"] = specreqs.said(r, spec)
    except (ImportError, OSError, ValueError) as e:
        problems.add(SPECS, "the requirements' words could not be read (%s)" % type(e).__name__)
    gaps = read_gaps(vault, goals)
    import health_source
    ups, found = health_source.read_upgrades(vault, decisions)    # Health's own source, the old page too when named (W5)
    if found["decisions"] == "missing":
        missing.append(decisions)
    try:                                          # v18.5 (K1): the tasks built on a provisional decision
        import provisional
        built_on = provisional.tasks_on(vault)
    except Exception:
        built_on = {}
    over, stays = set(), {}                       # when a goal gives a carried task on (closing.ways), and what was built
    try:                                          # where it `stays` (closing.homes)
        import board
        import closing
        if board.exists(vault):
            rec = board.load_cached(vault)
            over = closing.over_or_listed(rec)
            stays = {t: x["stays"] for t, x in rec.tasks.items() if x.get("stays") in rec.goals}
    except Exception:
        pass
    return {"goals": goals, "tasks": tasks, "specs": specs, "conformance": conf, "upgrades": ups, "gaps": gaps, "over": over, "stays": stays,
            "problems": problems.named, "missing": missing, "counts": counts, "provisional": built_on}


_TIMES = {}


def read_gaps(vault, goals):
    """v17.1 (K1): {goal: {"notes": [...], "by_hand": n}} for the goals on the board: their Questions/<goal>/ notes
    (vaultnotes.gap_notes) and their reviews' hand-written ## Misses. An accomplished goal's notes are timed by their
    first commit (its score freezes then), read again only when the vault's git index changes; else a file's time."""
    notes = {g: n for g, n in vaultnotes.gap_notes(vault).items() if g in goals}
    if any(goals[g]["state"] == "accomplished" for g in notes):
        try:
            key = os.stat(os.path.join(vault, ".git", "index")).st_mtime_ns
        except OSError:
            key = None
        if key is None or _TIMES.get("key") != (vault, key):
            _TIMES.update(key=(vault, key), times=vaultnotes.first_added(vault, vaultnotes.QUESTIONS) if key else {})
        for n in (x for g in notes for x in notes[g]):
            n["t"] = _TIMES["times"].get(n["rel"], n["t"])
    out = {}
    for gid in goals:
        built = {n["title"] for n in notes.get(gid, []) if n["found"] == "build"}
        out[gid] = {"notes": notes.get(gid, []), "by_hand": vaultnotes.hand_misses(vault, gid, built),
                    "review": review_state(vault, gid)}
    return out


def review_state(vault, gid):
    """v17.2 (K3): a goal's readiness review: written or not, with a `## Gap hunt`, its open items (`- [ ]`)."""
    try:
        lines = vaultnotes.read_note(os.path.join(vault, *vaultnotes.review_rel(gid).split("/"))).split("\n")
    except vaultnotes.Malformed:
        return {"exists": False, "gap_hunt": None, "open_items": 0}
    return {"exists": True, "gap_hunt": any(re.match(r"^##\s+gap hunt\s*$", l.strip(), re.I) for l in lines),
            "open_items": sum(1 for l in lines if re.match(r"^\s*[-*]\s+\[ \]", l))}


def _ranked(counts):
    return [[k, n] for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0] == "by hand",
                                      vaultnotes.GAP_KINDS.index(kv[0]) if kv[0] in vaultnotes.GAP_KINDS else 99))]


def design_doc(goals, gaps, now, kinds=vaultnotes.GAP_KINDS):
    """v17.2 (K3): the Design screen, from the Roadmap's goal cards (in phase order, each with its design score) and the
    gap notes read in the same pass. Counts, titles, paths and board IDs; never a note's body."""
    def per_kind(g):
        notes = gaps.get(g["id"], {}).get("notes", [])
        d = g.get("design") or {}
        b = {k: n for k, n in d.get("kinds", []) if k in kinds}
        r = {k: n for k, n in d.get("review_kinds", []) if k in kinds}
        return {"goal": g["id"], "phase": g.get("phase"), "build": {k: b.get(k, 0) for k in kinds},
                "review": {k: r.get(k, 0) for k in kinds},
                "per_req": {k: round(b.get(k, 0) / g["req_total"], 3) if g.get("req_total") else None for k in kinds},
                "notes": len(notes)}
    phases = []
    for g in goals:
        d = g.get("design") or {}
        rv = gaps.get(g["id"], {}).get("review") or {"exists": False, "gap_hunt": None}
        both = (d.get("build") or 0) + (d.get("review") or 0)
        phases.append({"goal": g["id"], "phase": g.get("phase"), "title": g.get("title"), "state": g["state"],
                       "place": g.get("place"), "requirements": g.get("req_total"), "review": d.get("review", 0),
                       "build": d.get("build", 0), "per_req": d.get("per_req"),
                       # the review of #23 (item 4): no rate until the goal is working; a build is what finds gaps
                       "catch_rate": round(d.get("review", 0) / both, 2) if both and g["state"] != "planned" else None,
                       "gap_hunt": rv["gap_hunt"] if rv.get("exists") else None, "backfilled": d.get("backfilled", 0),
                       "frozen": bool(d.get("frozen"))})
    by_kind = [per_kind(g) for g in goals if g.get("place") in ("accomplished", "current")]
    seen = [p for p in by_kind if any(p["build"].values()) or any(p["review"].values())]
    last_two = seen[-2:]
    through = [k for k in kinds if len(last_two) == 2 and all(p["build"][k] > p["review"][k] for p in last_two)]
    cur = next((g for g in goals if g.get("place") == "current"), None)
    done = [g for g in goals if g.get("place") == "accomplished"]
    last = done[-1] if done else None

    def head(g):
        return {"goal": g["id"], "per_req": (g.get("design") or {}).get("per_req"),
                "build": (g.get("design") or {}).get("build", 0)} if g else None
    h = {"current": head(cur), "last": head(last), "change": None, "text": ""}
    parts = []
    if cur:
        pr = h["current"]["per_req"]
        parts.append("%s: %s gaps found in build per requirement so far" % (cur["id"], "%.2f" % pr if pr is not None else "no figure yet:"
                                                                             " no requirement written"))
    if last:
        pr = h["last"]["per_req"]
        parts.append("%s ended at %s" % (last["id"], "%.2f" % pr if pr is not None else "no figure"))
    if h["current"] and h["last"] and h["current"]["per_req"] is not None and h["last"]["per_req"]:
        h["change"] = h["current"]["per_req"] / h["last"]["per_req"] - 1
    h["text"] = " \u00b7 ".join(parts)
    open_q = []
    if cur:
        for n in sorted(gaps.get(cur["id"], {}).get("notes", []), key=lambda n: (n["t"] or 0, n["title"])):
            if n["settled"]:
                continue
            open_q.append({"title": n["title"], "rel": n["rel"], "kind": n["kind"], "found": n["found"],
                           "age_days": int(max(0, now - (n["t"] or now)) // 86400), "tasks": list(n.get("links") or [])})
    nxt = next((g for g in goals if g.get("place") == "planned" and cur and cur["id"] in (g.get("after") or [])),
               next((g for g in goals if g.get("place") == "planned"), None))
    next_doc = None
    if nxt:
        rv = gaps.get(nxt["id"], {}).get("review") or {"exists": False, "gap_hunt": None, "open_items": 0}
        counts = {}
        for n in gaps.get(nxt["id"], {}).get("notes", []):
            if n["found"] in vaultnotes.GAP_FOUND:
                k = n["kind"] if n["kind"] in kinds else "other"
                counts[k] = counts.get(k, 0) + 1
        next_doc = {"goal": nxt["id"], "title": nxt.get("title"), "phase": nxt.get("phase"),
                    "review": {"exists": rv["exists"], "open_items": rv.get("open_items", 0),
                               "reviewed": nxt.get("reviewed")},
                    "gap_hunt": bool(rv.get("gap_hunt")), "kinds": _ranked(counts),
                    "owner_items": [{"part": i["part"], "what": i["what"]} for i in nxt.get("setup_items") or []]}
    return {"headline": h, "phases": phases, "kinds": {"order": list(kinds), "phases": by_kind, "through": through},
            "open": open_q, "next": next_doc}


def design_score(g, gaps, req_total, tz):
    """v17.1 (K1): a goal's design gaps, as its Roadmap card counts them: found in build (its notes and its review's
    hand-written misses) and found in review, per requirement, the kinds largest first. When the goal is accomplished
    the score freezes: a note first filed after its accomplished day is left out (counted in late), unless it is
    backfilled (filed after the fact with the owner's say), which counts and is marked. Counts only."""
    frozen = g["state"] == "accomplished"
    end = None
    if frozen and g.get("accomplished"):
        d = datetime.date.fromisoformat(g["accomplished"])
        end = datetime.datetime(d.year, d.month, d.day, tzinfo=tz).timestamp() + 86400
    build, review, late, backfilled = {}, {}, 0, 0
    for n in gaps["notes"]:
        if n["found"] not in vaultnotes.GAP_FOUND:
            continue
        if end is not None and not n["backfilled"] and n["t"] is not None and n["t"] >= end:
            late += 1
            continue
        kind = n["kind"] if n["kind"] in vaultnotes.GAP_KINDS else "other"
        into = build if n["found"] == "build" else review
        into[kind] = into.get(kind, 0) + 1
        backfilled += 1 if n["backfilled"] else 0
    if gaps["by_hand"]:
        build["by hand"] = gaps["by_hand"]
    nb = sum(build.values())
    return {"build": nb, "review": sum(review.values()), "per_req": round(nb / req_total, 2) if req_total else None,
            "kinds": _ranked(build), "review_kinds": _ranked(review), "by_hand": gaps["by_hand"],
            "backfilled": backfilled, "late": late, "frozen": frozen}


# ------------------------------------------------------------------ the run queue
def read_queue(queue, config, today, problems):
    """-> (waiting requests, handled ones of the last HANDLED_DAYS days with their verdicts). Each request as the panel
    needs it, through the console's parser; one it refuses is named in problems, never served."""
    import fleetruns
    import runnumbers
    waiting, handled = [], []
    if not queue or not os.path.isdir(queue):
        return waiting, handled
    known = runnumbers.known(config)
    numbers = runnumbers.numbers_by_id(config)          # v16.5: read only; the owner's readers give the numbers
    for name in sorted(os.listdir(queue)):
        path = os.path.join(queue, name)
        if not name.endswith(".md") or name.startswith(".") or not os.path.isfile(path) or os.path.islink(path):
            continue
        try:
            req = fleetruns.parse(config, path)
        except (fleetruns.Invalid, OSError) as e:
            problems.add("runs/" + name, "not a run request the console will run" if isinstance(e, fleetruns.Invalid)
                         else "cannot be read")
            continue
        row = request_row(req, fleetruns)
        if numbers.get(row["id"]):
            row["number"], row["name"] = numbers[row["id"]], runnumbers.name(numbers[row["id"]], row["id"], known)
        row["batch"] = fleetruns.shown(req["fields"].get("batch") or "") or None     # v17.11 (K7): a batch is one row
        try:
            row["t"] = os.lstat(path).st_mtime                                       # v17.11 (K7): "oldest 3 h"
        except OSError:
            row["t"] = None
        if req["fields"].get("after"):     # v17.10 (K6): what it runs after, and what of that holds it
            row["after"] = [fleetruns.shown(fleetruns.label_of(config, a, numbers))
                            for a in fleetruns.after_ids(config, row["id"])]
            row["held"] = [{"after": fleetruns.shown(l), "why": w} for l, w in fleetruns.held_by(config, req)]
        waiting.append(row)
    # v18.4 (K9): led by what unblocks the most, as the console is (fleetruns.holds_up, unblock_order); a request that
    # holds up only its own task keeps its row as before
    items = [{"id": r["id"], "task": r.get("task"), "after_ids": fleetruns.after_ids(config, r["id"]) if r.get("after")
              else []} for r in waiting]
    held = fleetruns.holds_up(items)
    by_id = {r["id"]: r for r in waiting}
    waiting = [by_id[i["id"]] for i in fleetruns.unblock_order(items, held)]
    for r in waiting:
        h = held[r["id"]]
        if h["requests"] or h["tasks"] > 1:
            r["holds"] = h
    hdir = os.path.join(queue, "handled")
    if os.path.isdir(hdir) and not os.path.islink(hdir):
        cutoff = (today - datetime.timedelta(days=HANDLED_DAYS)).isoformat()
        for name in sorted(os.listdir(hdir)):
            if not name.endswith(".md") or name.endswith(".verdict.md"):
                continue
            named = mailnames.about(name, known)
            if named is None or named["date"] < cutoff:
                continue
            verdict = None
            vpath = os.path.join(hdir, name[:-3] + ".verdict.md")
            try:
                vtext = read_note(vpath)
                first = next((l for l in vtext.split("\n") if l.strip()), "").strip()
                if first.startswith("**Verdict:**"):       # the console's form (v17.10: it showed the label)
                    first = first[len("**Verdict:**"):].strip()
                verdict = fleetruns.shown(first[:200])
            except Malformed:
                pass
            try:
                when = os.lstat(vpath).st_mtime          # v17.11 (K7): the verdict's time, for the last day's failures
            except OSError:
                when = None
            done = {"id": name[:-3], "task": named["task"] or named["goal"], "from": named["sender"], "date": named["date"],
                    "verdict": verdict, "t": when}
            if numbers.get(done["id"]):
                done["number"], done["name"] = numbers[done["id"]], runnumbers.name(numbers[done["id"]], done["id"], known)
            handled.append(done)
    return waiting, handled


def run_numbers(config):
    """v18.4 (K11, A4): the numbers that say whether fewer trips worked, through the kit's own reader
    (bin/runstats.numbers): the last six weeks, every goal, every template. Counts and times only."""
    empty = {"weeks": {}, "goals": {}, "templates": {}}
    if config is None:
        return empty
    import runstats
    try:
        got = runstats.numbers(config)
    except Exception:
        return empty
    got["weeks"] = {k: got["weeks"][k] for k in sorted(got["weeks"])[-6:]}
    return got


def standing_list(now):
    """v18.4 (K1.7): each standing approval, how often it ran today and in all, its last result, suspended or not; read
    through the kit's own reader (bin/standing.listing_at) from the paths the site names. [] without any."""
    where = getattr(site.SITE, "standing", None)
    if not where:
        return []
    import standing
    t = now.timestamp() if hasattr(now, "timestamp") else float(now)
    try:
        return [{k: r[k] for k in ("name", "today", "total", "last", "suspended", "cap")}
                for r in standing.listing_at(where["dir"], where["ran"], t)]
    except Exception:
        return []


def queue_notice(waiting, config, now):
    """v18.4 (K10): the Board's badge, at the crossing the owner's notice command is run at (bin/runnotice.py): the
    requests waiting reach runs.notice_waiting, or one has waited past runs.notice_hours. Read from the rows already
    read; nothing is written. -> {due, waiting, over, hours}."""
    runs = getattr(config, "runs", None) or {}
    hours, threshold = runs.get("notice_hours", 4), runs.get("notice_waiting", 5)
    t = now.timestamp() if hasattr(now, "timestamp") else float(now)
    over = sum(1 for r in waiting if isinstance(r.get("t"), (int, float)) and t - r["t"] > hours * 3600)
    return {"due": len(waiting) >= threshold or over > 0, "waiting": len(waiting), "over": over, "hours": hours}


def char_names(text):
    """{code point as hex: Unicode name} for each character the run console writes out (bin/fleetruns.visible: anything
    but a newline and plain printable ASCII) that has a name. The page's port of visible() writes them out with these,
    since a browser has no names of its own (W4)."""
    out = {}
    for ch in text:
        if not (ch == "\n" or " " <= ch <= "~"):
            name = unicodedata.name(ch, "")
            if name:
                out["%04X" % ord(ch)] = name
    return out


def request_row(req, fleetruns):
    f = req["fields"]
    return {"id": req["id"], "task": f["task"], "wo": req["named"]["wo"], "from": f["from"],
            "purpose": fleetruns.shown(f["purpose"]), "user": fleetruns.shown(f["user"]), "root": f["user"] == "root",
            "date": req["named"]["date"], "output": fleetruns.shown(f["output"]) if f.get("output") else None,
            "notify": f.get("notify"), "owner_test": bool(f.get("output"))}


# ------------------------------------------------------------------ deriving the board
def owed_letters(verdicts, root=None, known=None):
    """The letters owed a reply, from the letters source's verdicts, each whose name carries a task's or goal's ID:
    [{box, name, task, date, sender, wo, subject}]. The subject (the owner, 18:42: every hold says which letter it is)
    is read from the letter's header block under root, never its body, and written out as the run console writes a
    field (fleetruns.shown); None without root or without a Subject line."""
    import fleetruns
    known, out = known or naming.Known(), []
    for rel, why in (verdicts or {}).items():
        parts = rel.split("/")
        if why != "owed" or len(parts) != 2:
            continue
        named = mailnames.about(parts[1], known)
        if not named or not (named["task"] or named["goal"] or named["wo"]):
            continue
        subject = None
        if root:
            import letters_source
            found = letters_source.read_headers(os.path.join(root, parts[0], parts[1]), labels=("subject", "task")) or {}
            if not named["task"] and named["wo"]:           # an order the board does not know: the task its letter says
                said = (found.get("task") or [""])[0].strip(" `")
                named["task"] = known.now(said) if naming.number_in("tasks", said) is not None else None
            value = (found.get("subject") or [""])[0].strip()
            subject = fleetruns.shown(value) if value else None
        if not (named["task"] or named["goal"]):
            continue
        out.append({"box": parts[0], "name": parts[1], "task": named["task"] or named["goal"], "date": named["date"],
                    "sender": named["sender"], "wo": named["wo"], "order": named["order"], "subject": subject})
    return sorted(out, key=lambda o: (o["date"], o["name"]))


STUCK = ("loop", "stale")      # v16.6: a task whose first hold is one of these is stuck, whatever its state


def stuck(row):
    """v16.6 (K1): the one meaning of "stuck": the task's first hold is a loop or a stale agent. The summary and the bar's
    red segment both count by this."""
    holds = row.get("holds") or []
    return bool(holds) and holds[0]["kind"] in STUCK


def progress(tasks):
    """The bar's segments: done, in progress, stuck (v16.6: whatever its state), held (the held ones not stuck), to do."""
    n = {"done": 0, "in_progress": 0, "stuck": 0, "held": 0, "to_do": 0}
    for t in tasks:
        s = t["state"]
        n["done" if s == "done" else "stuck" if stuck(t) else "in_progress" if s in IN_PROGRESS else "held" if s == "held"
          else "to_do"] += 1
    total = len(tasks)
    return dict(n, total=total, pct=(n["done"] / total) if total else None)


def order_goals(goals, problems):
    """Accomplished by the day signed off, then the current phase, then the planned ones along `after:`."""
    acc = sorted((g for g in goals.values() if g["state"] == "accomplished"),
                 key=lambda g: (g["accomplished"] is None, g["accomplished"] or "", naming.sort_key(g["id"])))
    current = sorted((g for g in goals.values() if g["state"] in ("working", "ready for review")),
                     key=lambda g: (g["started"] or "9999", naming.sort_key(g["id"])))
    if len(current) > 1:
        for g in current[1:]:
            problems.add("%s/%s.md" % (GOALS.replace(os.sep, "/"), g["id"]), "a second current phase: phases run one at a time")
    # The planned ones in one pass over the goals and their after: lists (review of #2: the old scan was quadratic):
    # each waits only on planned goals it names; a goal is placed, earliest target first, once all of those are.
    planned = {g["id"]: g for g in goals.values() if g["state"] == "planned"}
    waiting = {gid: 0 for gid in planned}
    then = {gid: [] for gid in planned}
    for gid, g in planned.items():
        for a in set(g["after"]):
            if a in planned and a != gid:
                waiting[gid] += 1
                then[a].append(gid)
            elif a == gid:
                waiting[gid] += 1      # after itself: a loop of one
    key = lambda g: (g["target"] or "~", naming.sort_key(g["id"]))  # noqa: E731
    ready = [(key(planned[gid]), gid) for gid, n in waiting.items() if n == 0]
    heapq.heapify(ready)
    out_planned = []
    while ready:
        _, gid = heapq.heappop(ready)
        out_planned.append(planned[gid])
        for nxt in then[gid]:
            waiting[nxt] -= 1
            if waiting[nxt] == 0:
                heapq.heappush(ready, (key(planned[nxt]), nxt))
    left = sorted((planned[gid] for gid, n in waiting.items() if n > 0), key=key)
    for g in left:                 # a loop in after: what is left goes by target, and is named
        problems.add("%s/%s.md" % (GOALS.replace(os.sep, "/"), g["id"]), "after: runs in a loop")
    return acc, current[:1], out_planned + left


def floor_orders():
    """v18.2 (K4): the kit's work-order record, <tools_dir>/floor/orders.json: {number: order}; {} without one. v19.1
    (K7): once the vault is converted, the board's record (Board/record/orders/), with the floor's names."""
    vault = getattr(site.SITE, "vault_dir", None)
    if vault:
        try:
            import board
            if board.exists(vault):
                return board.floor_orders(vault)
        except Exception:                           # the record unreadable: no orders shown, Health says why
            return {}
    where = getattr(site.SITE, "floor", None)
    if not where:
        return {}
    try:
        with open(os.path.join(where, "orders.json"), encoding="utf-8") as h:
            got = json.load(h).get("orders")
    except (OSError, ValueError, AttributeError):
        return {}
    return {n: o for n, o in got.items() if isinstance(o, dict)} if isinstance(got, dict) else {}


def one_reading(number):
    """v19 (K2): an order's number read as the floor reads it (bin/floor.py order_key): `wo27`, its full name and `27` are one
    order; anything else, its own text in small letters."""
    try:
        import floor
        return floor.order_key(number) or str(number).lower()
    except ImportError:
        return str(number).lower()


def order_key(number):
    """An order in its numeric place: wo2 before wo11; what is none, first."""
    return (naming.number_in("orders", number) or 0, str(number))


def floor_log():
    """v18.5 (K7): the floor's log, <tools_dir>/floor/floor.jsonl, through the kit's reader; [] without one."""
    where = getattr(site.SITE, "floor", None)
    if not where:
        return []
    try:
        import tasktime
        return tasktime.read(os.path.join(where, "floor.jsonl"))
    except Exception:
        return []


class Derive:
    """One build of both documents from what was read. owed: owed_letters(); loops: [[agent, ...]]; agents: the fleet's
    agents (for stale); crew: {component: trade}; queue: read_queue()'s waiting list."""

    def __init__(self, vault, owed=(), loops=(), agents=(), crew=None, queue=(), now=None, week=None, tz=None):
        self.tz = tz or datetime.timezone.utc
        self.v, self.owed, self.loops, self.crew, self.queue = vault, list(owed), [set(l) for l in loops], crew or {}, list(queue)
        self.now = now if now is not None else time.time()
        self.week = week or {}
        self._design_extra = {}
        import history_store
        self.stale = {a.get("name") for a in agents if a.get("kind") != "subagent"
                      and history_store.display_state(a, self.now) == "stale"}
        self.floor = floor_orders()
        self.record = floor_log()                   # v18.5 (K7): the floor's log, for a task's hours
        self.results = {}
        gone = {(naming.short(t), r) for t, r in vault.get("unbuilt") or ()}      # a task merged or dropped before it built one: its row is no one's
        # v2.0.0 (K2): a task given away can have a note under each name: the one under the name it has now is read last
        # and of a spec requirement's, the newest task's that is done, before one still in work (v2.0.0, K4)
        for nid, note in sorted(vault["conformance"].items(), key=lambda n: (
                n[0] in vault["tasks"] or n[0] in vault["goals"], (vault["tasks"].get(n[0]) or {"state": "done"})["state"] == "done",
                naming.sort_key(n[0]))):
            self.results.update({r: row for r, row in note["rows"].items() if (naming.short(nid), r) not in gone})
        for rid in vault.get("retired") or ():          # its tests are gone: it neither fails nor waits on a run
            self.results.pop(rid, None)

    def owners(self, t):
        if t["component"] == "vault" and site.SITE.types:    # the vault's own chore (the owner's call, 2026-11-01)
            return [s for s, ty in site.SITE.types.items() if ty == "vault"]
        out, named = [], naming.owner(t["id"])
        if named in (site.SITE.types or {}):                 # v2.0.0 (K2): its name says whose it is
            out.append(named)
        elif t["component"] and t["component"] in self.crew:
            out.append(self.crew[t["component"]])
        if t["state"] in ("claimed", "held", "proposed done") and site.SITE.types:
            out += [s for s, ty in site.SITE.types.items() if ty == "orchestrator"]
        return out

    def holds(self, t):
        if t["state"] == "done":
            return []
        import taskholds           # v18.2 (K3.5): the letters and run requests holding it, read one way, the kit's too
        out = taskholds.holds(t["id"], t["state"], self.owed, self.queue, site.SITE.owner, site.SITE.roster)
        owners = self.owners(t)
        for group in self.loops:
            if group & set(owners):
                out.append({"kind": "loop", "agents": sorted(group)})
                break
        for o in owners:
            if o in self.stale:
                out.append({"kind": "stale", "agent": o})
        tasks = self.v["tasks"]
        for w in t["waits_for"]:
            if w not in tasks or tasks[w]["state"] != "done":
                out.append({"kind": "blocked", "task": w})
        out.sort(key=lambda h: (HOLD_ORDER.get(h["kind"], 3), h.get("since") or "9999"))
        return out

    def stages(self, t):
        """v18.2 (K4): the task's orders with their stage and whom each waits on, from the kit's record; an order the
        note lists that the record does not know, with no stage. Ordered by number."""
        found = {one_reading(n): {"order": n, "stage": o.get("stage"), "waits_on": o.get("waits_on")}
                 for n, o in self.floor.items() if o.get("task") == t["id"]}
        for n in t["orders"]:             # the review of #35 (item 7): one order whatever its case, in the note's spelling
            found.setdefault(one_reading(n), {"order": n, "stage": None, "waits_on": None})["order"] = n
        return [found[n] for n in sorted(found, key=order_key)]

    def requirement(self, r, t=None):
        """A requirement as a goal's card shows it, or a task's row (t): by its own note while it is in work."""
        row = self.results.get(r["id"])
        if row and t and t["state"] != "done":
            notes = self.v["conformance"]         # a task given away has a note under each name: its own now first
            row = next((notes[n]["rows"][r["id"]] for n in sorted(notes, key=lambda n: (n != t["id"], n)) if naming.short(n) == naming.short(
                t["id"]) and r["id"] in (notes[n].get("rows") or {})), None)
        return {"id": r["id"], "text": r["text"], "owner_run": r["owner_run"], "check": r["check"],
                "result": row["result"] if row else None, "replaced_by": row["by"] if row else [],
                "commit": row["commit"] if row else None}

    def section_state(self, page, block):
        return self.v["specs"].get(page, {}).get(block)

    def built(self, t, r):
        """Whether a requirement's task is done, and not one that left a punch list before this was built (v22.3)."""
        return t["state"] == "done" and (t["id"], r["id"]) not in (self.v.get("unbuilt") or ())

    def task_row(self, t):
        reqs = [self.requirement(r, t) for r in t["requirements"]]
        broken = [r["id"] for r in reqs if self.built(t, r) and r["result"] == "failing"]
        return {"id": t["id"], "title": t["title"], "type": t["type"], "component": t["component"], "state": t["state"],
                "rank": t["rank"], "orders": t["orders"] if t["state"] in ("claimed", "held", "proposed done") else [],
                "stages": self.stages(t),
                "owners": self.owners(t), "holds": self.holds(t), "broken": broken, "requirements": reqs,
                "builds": [dict(b, state=self.section_state(b["page"], b["block"])) for b in t["builds"]],
                "replaces": t["replaces"], "waits_for": t["waits_for"],
                "carried_from": self.carried().get(t["id"], (None, None))[1],           # v18.5 (K6)
                "time": self.task_time(t["id"]),                                     # v18.5 (K7)
                "provisional": list((self.v.get("provisional") or {}).get(t["id"], []))}   # v18.5 (K1)

    def when(self, t):
        return datetime.datetime.fromtimestamp(t, self.tz).strftime("%m-%d %H:%M")

    def task_time(self, tid):
        """v18.5 (K7): the task's hours by what it waited on (bin/tasktime.py), with its line; None when the floor's log
        has no line of it."""
        if not self.record:
            return None
        import tasktime
        got = tasktime.of_task(self.record, tid, self.now)
        return None if got is None else dict(got, text=tasktime.line(got, self.when))

    def goal_time(self, rows):
        """v18.5 (K7): the goal's hours, summed over its tasks, and how many the floor's log does not have."""
        if not self.record:
            return None
        import tasktime
        got = tasktime.of_goal(self.record, [r["id"] for r in rows], self.now)
        text = tasktime.line(got, self.when)
        if got["partial"]:
            text += " · %d counted from the record's start only" % got["partial"]
        if got["unknown"]:
            text += " · %d not in the floor's record" % got["unknown"]
        return dict(got, text=text)

    def carried(self):
        """v18.5 (K6): {task: (the goal it was carried to and is worked in, the goal it came from)}, from the goals'
        `carried forward::` lines, as the floor reads them (v21.11: once the goal it comes from is accomplished)."""
        memo = getattr(self, "_carried", None)
        if memo is not None and memo[0] is self.v:
            return memo[1]
        out = vaultnotes.carried_worked(self.v["goals"], {tid: t.get("goal") for tid, t in self.v["tasks"].items()},
                                        {gid: "accomplished" if str(g.get("phase") or "") in (self.v.get("over") or ()) else
                                         g.get("state") for gid, g in self.v["goals"].items()})
        for tid, at in (self.v.get("stays") or {}).items():
            out.pop(tid, None)
            if tid in self.v["tasks"] and at != self.v["tasks"][tid].get("goal"):
                out[tid] = (at, self.v["tasks"][tid].get("goal"))
        self._carried = (self.v, out)
        return out

    def home(self, t, carried=None):
        carried = self.carried() if carried is None else carried
        return carried[t["id"]][0] if t["id"] in carried else t["goal"]

    def goal_tasks(self, gid):
        """The goal's tasks in the board's order, a task carried to it first (the floor starts it first)."""
        carried = self.carried()
        return sorted((t for t in self.v["tasks"].values() if self.home(t, carried) == gid),
                      key=lambda t: (t["id"] not in carried, t["rank"], naming.sort_key(t["id"])))

    def signoff(self, g):
        if g["state"] != "ready for review":
            return None
        mail = next((o["name"][:-3] for o in self.owed if o["task"] == g["id"] and o["box"] == site.SITE.owner), None)
        return {"mail_id": mail}

    def goal_card(self, g, rows):
        p = progress(rows)
        first = next((h for r in rows for h in r["holds"]), None)
        signoff = self.signoff(g)
        if signoff is not None:
            first = {"kind": "you", "source": "signoff", "mail_id": signoff["mail_id"]}
        return {"id": g["id"], "title": g["title"], "phase": g.get("phase"), "state": g["state"], "target": g["target"],
                "after": g["after"],
                "started": g["started"], "accomplished": g["accomplished"], "progress": p,
                "week": self.week_change(g["id"], p), "first_hold": first, "signoff": signoff,
                "requirements": [self.requirement(r) for r in g["requirements"]],
                "broken": sorted({b for r in rows for b in r["broken"]}),
                "broken_task": min(((b, r["id"]) for r in rows for b in r["broken"]), default=(None, None))[1],
                "owner_steps": self.owner_steps(g), "waiting": self.waiting(g, rows), "time": self.goal_time(rows)}

    @staticmethod
    def owner_steps(g):
        """v17.6 (K4): the goal's open owner steps (`setup::`'s `- owner: <what> · <id>`, not yet ticked done): the card's
        "waiting on you: N", each on hover."""
        return [{"id": s["id"], "what": s["what"]} for s in g.get("setup") or [] if s["part"] == "owner" and not s["done"]]

    def waiting(self, g, rows):
        """v17.6 (K4): the requirements, the goal's own and its tasks', waiting on the owner's run (`owner run`): counted,
        never as proven."""
        shown = [self.requirement(r) for r in g["requirements"]] + [r for t in rows for r in t["requirements"]]
        return sorted({r["id"] for r in shown if r["result"] == "owner run"})

    def week_change(self, gid, p):
        then = self.week.get(gid)
        if then is None or p["pct"] is None or not then[1]:
            return None
        return p["pct"] - then[0] / then[1]

    def coverage(self, g, rows):
        """Each spec page the goal names (spec:) or its tasks build, with how many of its sections are planned, built and
        pending."""
        pages = list(dict.fromkeys(g.get("spec", [])))
        for r in rows:
            for b in r["builds"]:
                if b["page"] not in pages:
                    pages.append(b["page"])
        out = []
        for page in pages:
            states = list(self.v["specs"].get(page, {}).values())
            out.append({"page": page, "planned": states.count("planned"), "built": states.count("built"),
                        "pending": states.count("pending"), "found": page in self.v["specs"]})
        return out

    def board(self):
        problems = Problems()
        acc, current, planned = order_goals(self.v["goals"], problems)
        line = acc + current + planned
        goal = current[0] if current else None
        rows = [self.task_row(t) for t in self.goal_tasks(goal["id"])] if goal else []
        # review of #2, item 8: the summary counts the phase on screen; a break in another phase is listed under it
        summary = {"tasks": len(rows), "you": 0, "stuck": 0, "stale": 0, "loop": 0, "others": 0, "moving": 0,
                   "broken": sum(len(r["broken"]) for r in rows)}
        named = {"stale": set(), "loop": set()}       # v16.6: the agents each part of "stuck" names, for their lanes
        elsewhere = []
        carried = self.carried()
        for t in sorted(self.v["tasks"].values(), key=lambda t: (t["goal"], t["rank"], naming.sort_key(t["id"]))):
            if goal and self.home(t, carried) == goal["id"]:
                continue
            ids = [r["id"] for r in t["requirements"]
                   if self.built(t, r) and (self.results.get(r["id"]) or {}).get("result") == "failing"]
            if ids:
                elsewhere.append({"task": t["id"], "goal": t["goal"], "requirements": ids})
        for r in rows:
            first = r["holds"][0]["kind"] if r["holds"] else None
            if first == "you":
                summary["you"] += 1
            elif first in STUCK:
                summary["stuck"] += 1
                summary[first] += 1
                h = r["holds"][0]
                named[first].update([h["agent"]] if first == "stale" else h["agents"])
            elif first is not None:
                summary["others"] += 1
            elif r["state"] in IN_PROGRESS:
                summary["moving"] += 1
        summary["stale_agents"], summary["loop_agents"] = sorted(named["stale"]), sorted(named["loop"])
        card = self.goal_card(goal, rows) if goal else None
        if card and card["signoff"] is not None:
            summary["you"] += 1
        return {"phase": phase_of(line, goal), "goal": card, "tasks": rows, "summary": summary, "broken_elsewhere": elsewhere, "queue": self.queue}, problems.named

    def roadmap(self):
        self._design_extra = {}
        problems = Problems()
        acc, current, planned = order_goals(self.v["goals"], problems)
        out = []
        for part, goals in (("accomplished", acc), ("current", current), ("planned", planned)):
            for g in goals:
                tasks = self.goal_tasks(g["id"])
                rows = [self.task_row(t) for t in tasks]
                req = self.req_counts(g, tasks)
                gaps = self.v.get("gaps", {}).get(g["id"]) or {"notes": [], "by_hand": 0}
                out.append(dict(self.goal_card(g, rows), place=part, coverage=self.coverage(g, rows),
                                design=design_score(g, gaps, req["req_total"], self.tz), **req))
                self._design_extra[g["id"]] = {"reviewed": g.get("reviewed"), "setup_items": g.get("setup") or []}
        return {"goals": out, "upgrades": self.v["upgrades"]}, problems.named

    def req_counts(self, g, tasks):
        """v15 (K7): a goal's requirements, its tasks' and its own: in total (None while it has no tasks: not broken down
        yet), and still left (in tasks not done, and its own until it is accomplished)."""
        own = len(g["requirements"])
        total = own + sum(len(t["requirements"]) for t in tasks)
        if not tasks:
            return {"req_total": None, "req_left": None}
        left = sum(len(t["requirements"]) for t in tasks if t["state"] != "done") + (0 if g["state"] == "accomplished" else own)
        return {"req_total": total, "req_left": left}


def snapshot_of(board, roadmap):
    """v16.6 (K1): the stamp both screens compare: a hash of the two documents' content, `now` left out, so it changes
    exactly when what they show does."""
    import hashlib
    import json
    raw = json.dumps([board, roadmap], sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def phase_of(line, goal):
    """The Board's `phase i of n`. v14.2: when the current goal has a phase:, i is it and n the highest phase: on the line
    (both as written); else i is the goal's place on the line and n the number of goals, as before."""
    if goal and goal.get("phase"):
        return {"index": goal["phase"], "of": max([g["phase"] for g in line if g.get("phase")] + [goal["phase"]], key=naming.phase_key)}
    return {"index": line.index(goal) + 1 if goal else None, "of": len(line)}


# ------------------------------------------------------------------ the source
class BoardSource:
    """vault: the vault root; queue: the run queue folder (or None); config: the factory's settings (for the run
    console's parser and the crews), or None; store: the history store (a daily count per goal), or None."""

    def __init__(self, vault, tz, queue=None, config=None, store=None, crew=None, decisions=DECISIONS, clock=time.time,
                 cache_seconds=CACHE_SECONDS, wait=None):
        self.vault, self.tz, self.queue_dir, self.config, self.store, self.clock = vault, tz, queue, config, store, clock
        self.decisions, self.cache_seconds = decisions, cache_seconds
        self.crew = crew if crew is not None else (crew_of(config) if config is not None else {})
        self.lock = threading.Lock()
        # v21 (K8): (board doc, roadmap doc, design doc), built on a thread of its own; a request waits for a build at
        # most `wait` seconds (the collector's kept.REQUEST_WAIT; None: as long as it takes, for tests and tools)
        self._kept = kept.Kept(self._build_all, cache_seconds, wait=wait, clock=clock, name="board")
        self._design = None       # v17.2 (K3): the Design screen's document, built with them
        self._tasks = {}          # v16.6: every task's state and orders, from the last build (the lanes' lines)
        self.inputs = lambda: ((), (), ())   # -> (letters verdicts, loops, agents): set by the collector

    def _today(self):
        return datetime.datetime.fromtimestamp(self.clock(), self.tz).date()

    def _build_all(self):
        _, board, roadmap = self.build()
        return board, roadmap, self._design

    def build(self):
        now = self.clock()
        today = self._today()
        if not self.vault or not os.path.isdir(self.vault):
            doc = {"error": "no vault folder"}
            return now, doc, doc
        v = read_vault(self.vault, self.decisions)
        import board as record
        unbuilt = record.unbuilt(self.vault)      # v22.3 (K3): merged, dropped or moved: no work done
        v["unbuilt"] = record.unbuilt_requirements(self.vault)
        v["retired"] = record.retired_requirements(self.vault)
        self._tasks = {tid: {"state": t["state"], "orders": list(t["orders"])} for tid, t in v["tasks"].items()}
        problems = Problems()
        problems.named = list(v["problems"])
        waiting, handled = read_queue(self.queue_dir, self.config, today, problems) if self.config is not None else ([], [])
        verdicts, loops, agents = self.inputs()
        week = self.store.goal_counts_on((today - datetime.timedelta(days=7)).isoformat()) if self.store is not None else {}
        d = Derive(v, owed=owed_letters(verdicts, self.config.correspondence if self.config is not None else None, _known(self.vault)), loops=loops, agents=agents, crew=self.crew, queue=waiting, now=now, tz=self.tz,
                   week=week)
        board, p1 = d.board()
        board["handled"] = handled
        held = sum(1 for r in waiting if r.get("held"))
        board["queue_counts"] = {"waiting": len(waiting) - held, "held": held}     # v17.10 (K6): held apart
        board["queue_notice"] = queue_notice(waiting, self.config, now)                # v18.4 (K10): the badge
        board["standing"] = standing_list(now)                                         # v18.4 (K1.7)
        board["run_numbers"] = run_numbers(self.config)                                # v18.4 (K11, A4)
        roadmap, p2 = d.roadmap()
        # v17.2 (K3): the Design screen, from the same pass: the cards just built and the gap notes already read
        design = design_doc([dict(g, **d._design_extra.get(g["id"], {})) for g in roadmap["goals"]], v.get("gaps") or {}, now)
        if self.store is not None:
            counts = {}
            for t in (t for tid, t in v["tasks"].items() if tid not in unbuilt):
                c = counts.setdefault(t["goal"], [0, 0])
                c[0] += t["state"] == "done"
                c[1] += 1
            self.store.record_goal_counts(today.isoformat(), {g: tuple(c) for g, c in counts.items()})
        seen = set()
        named = []
        for p in problems.named + p1 + p2:
            key = (p["note"], p["why"])
            if key not in seen:
                seen.add(key)
                named.append(p)
        sources = {"board": {"ok": True, "goals": len(v["goals"]), "tasks": len(v["tasks"]), "spec_pages": len(v["specs"]),
                             "conformance": len(v["conformance"]), "upgrades": len(v["upgrades"]),
                             "missing": v["missing"], "malformed": len(named), "named": named,
                             "queue": "off" if self.config is None else len(waiting)}}
        iso = datetime.datetime.fromtimestamp(now, self.tz).replace(microsecond=0).isoformat()
        board.update(sources=sources)
        roadmap.update(sources=sources)
        stamp = snapshot_of(board, roadmap)           # v16.6 (K1): one build, one stamp on both, unchanged by time alone
        board.update(now=iso, snapshot=stamp)
        roadmap.update(now=iso, snapshot=stamp)
        try:                                   # v18.5 (K2): the record of defaults against rulings
            import provisional
            design["defaults"] = provisional.record(self.vault)
        except Exception:
            design["defaults"] = {}
        design.update(now=iso, sources=sources)
        self._design = design
        return now, board, roadmap

    def tasks(self):
        """v16.6 (K2): {task: {state, orders}} for every task the last build read."""
        with self.lock:
            return dict(self._tasks)

    def snapshot(self):
        """v16.6: the stamp of the documents built last (None before the first build, or with no vault)."""
        got = self._kept.last()
        return got[0].get("snapshot") if got is not None else None

    def documents(self, design=False):
        """-> (board, roadmap) or, with design, (board, roadmap, design): the last build's, each with its age (kept);
        before the first build, documents that say the board is being read and for how long."""
        got, info = self._kept.get()
        if got is None:
            _, doc = kept.pending(info, "the board", self.clock)
            got = (doc, doc, doc)
        elif info["age"] is not None and info["age"] > self.cache_seconds and "error" not in got[0]:
            got = tuple(kept.stamp(d, info, self.clock) if d is not None else d for d in got)
        return got if design else got[:2]

    def poll(self):
        """One collector pass: rebuild when the cache is old, so the daily counts are kept even with no page open."""
        self._kept.poll()

    def board_doc(self):
        b, _ = self.documents()
        return (503, b) if "error" in b else (200, b)

    def roadmap_doc(self):
        _, r = self.documents()
        return (503, r) if "error" in r else (200, r)

    def design_doc(self):
        """v17.2 (K3): GET /api/design, built with the board and the roadmap (never a second walk of the vault)."""
        _, r, d = self.documents(design=True)
        if "error" in r:
            return 503, r
        return 200, d

    def run_doc(self, rid):
        """GET /api/runs/<id>: a waiting request the console would run, as `factory run <id>` shows it: the file's text
        (the page writes it out with visible() and these names), its fingerprint, and the two commands to copy. Anything
        else, a handled request or one the console refuses included, is 404. Never logged."""
        missing = (404, {"error": "no such run request waiting"})
        if self.config is None or not self.queue_dir or not rid or not mailnames.parse(rid + ".md"):
            return missing
        path = os.path.join(self.queue_dir, rid + ".md")
        import fleetruns
        try:
            req = fleetruns.parse(self.config, path)
        except (fleetruns.Invalid, OSError):
            return missing
        text = req["raw"].decode("utf-8")
        names = char_names(text)
        import runnumbers
        number = runnumbers.numbers_by_id(self.config).get(req["id"])          # v16.5: the commands name its number
        name = runnumbers.name(number, req["id"], runnumbers.known(self.config)) or req["id"]
        doc = {"id": req["id"], "text": text, "fingerprint": fleetruns.fingerprint(req["raw"]), "names": names,
               "odd": fleetruns.visible(text)[1], "user": req["fields"]["user"], "root": req["fields"]["user"] == "root",
               "sudo": bool(fleetruns.SUDO_RE.search(req["block"])),
               "commands": {"run": "factory run %s" % name, "deny": 'factory deny %s "<reason>"' % name}}
        if number:
            doc["number"], doc["name"] = number, name
        return 200, doc


def _known(vault):
    import board
    return board.names_now(vault)


def crew_of(config):
    """{repository name: trade} for every repository in every trade's crew (the kit's own walk, bin/fleetkit.py)."""
    import fleetkit
    return {os.path.basename(repo): stem for repo, _, stem in fleetkit.crew(config)}
