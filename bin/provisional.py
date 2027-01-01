"""provisional.py -- v18.5 (K1): provisional decisions, read from the vault. Standard library only.

A question that states its default (`default:: <text>`) and what undoes it (`undo:: <text>`) is settled at once by
a decision the vault marks provisional: `by: vault`, `by_default: true`, `provisional: true`, `confirm_by: <design
session>`, `made: <YYYY-MM-DDTHH:MM>`. The design session answers: `provisional: confirmed` or `provisional:
overturned` (with `overturned_by: [[D-nnnn <Title>]]`, the ordinary decision that replaces it), and `answered:` and
`answered_by:`, never the vault. The question links the decision (`settled:: [[D-nnnn <Title>]]`) and the tasks it
parked. One reader for the check, the floor, the Board and Health.
"""
import datetime
import json
import os
import re

import vaultnotes as vn

STATES = ("true", "confirmed", "overturned")
SETTLED_RE = re.compile(r"^settled::\s*\[\[([^\]|#]+)")
FIELD_RE = re.compile(r"^(default|undo)::\s*(.*?)\s*$")


def when(value):
    """`2026-11-25T14:00` (or a date) -> a timestamp, local time; None when it is not one."""
    v = str(value or "").strip().strip('"')
    for f in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(v, f).timestamp()
        except ValueError:
            continue
    return None


def _notes(vault, folder):
    found = vn.grouped_notes(os.path.join(vault, folder), vault=vault)
    return [] if found in (None, vn.OUTSIDE) else found


def read(vault):
    """The vault's questions and provisional decisions, read from disk: from_texts."""
    items = []
    for folder in ("Questions", "Decisions"):
        for rel, path in _notes(vault, folder):
            try:
                items.append(("%s/%s" % (folder, rel.replace(os.sep, "/")), vn.read_note(path)))
            except vn.Malformed:
                continue
    got = from_texts(items)
    took = taken_up(vault)
    for title, d in got["decisions"].items():
        d["tasks"] = sorted({*d["tasks"], *took.get(plain(title), ())})
    return got


def plain(title):
    """A decision's name as an item of what an older factory left has it: with no comma, which parts two items (bin/sorting.py)."""
    return " ".join(title.replace(",", " ").split())


def taken_up(vault):
    """v2.0.0 (part 6, K4): {a decision that was provisional when a project was taken in: the tasks that took up what was built on it}: its question
    names the older factory's tasks alone."""
    try:
        with open(os.path.join(vault, "Board", "record", "sorted.json"), encoding="utf-8") as h:
            items = json.load(h)["items"]
        return {k.partition(" ")[2]: list(s.get("to") or ()) for k, s in items.items() if k.startswith("decision ")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):          # none was taken in; or who sorts says that it cannot be read
        return {}


def from_texts(items):
    """items: [(vault-relative path, text)] of Questions/ and Decisions/ notes. -> {"decisions": {title: decision},
    "questions": {title: question}}, the provisional ones only for decisions: {title, rel, provisional
    (true|confirmed|overturned|<other>), confirm_by, made, answered, answered_by, overturned_by, by, by_default,
    questions: [titles], tasks: [ids], goals: [ids], kinds: [kinds]}."""
    questions, raw = {}, []
    for rel, text in items:
        try:
            props, body = vn.front_matter(text)
        except vn.Malformed:
            continue
        parts = rel.split("/")
        title = parts[-1][:-3]
        if parts[0] == "Decisions":
            raw.append((rel, title, props))
            continue
        fields, settled = {}, None
        for line in body:
            m = FIELD_RE.match(line.strip())
            if m and m.group(2):
                fields[m.group(1)] = m.group(2)
            st = SETTLED_RE.match(line.strip())
            if st:
                settled = st.group(1).strip()
        folder = parts[1] if len(parts) == 3 else None
        tasks = sorted(set(re.findall(r"\[\[(%s)(?:[|#][^\]]*)?\]\]" % vn.names.TASK, "\n".join(body))))
        questions[title] = {"title": title, "rel": rel, "kind": props.get("kind"), "default": fields.get("default"),
                            "undo": fields.get("undo"), "settled": settled, "tasks": tasks,
                            "goal": folder if folder and vn.ID_RE.fullmatch(folder) else None}
    decisions = {}
    for rel, title, props in raw:
        if "provisional" not in props:
            continue
        mine = [q for q in questions.values() if q["settled"] == title]
        over = props.get("overturned_by")
        decisions[title] = {
            "title": title, "rel": rel, "provisional": str(props.get("provisional")).strip().lower(),
            "confirm_by": (props.get("confirm_by") or None), "made": when(props.get("made")),
            "answered": when(props.get("answered")), "answered_by": props.get("answered_by") or None,
            "overturned_by": vn.board_id(over) if isinstance(over, str) and over else None,
            "by": props.get("by"), "by_default": str(props.get("by_default", "")).strip().lower() == "true",
            "gap": (str(props.get("gap")).strip() or None) if props.get("gap") else None,     # v19.3 (K8)
            "questions": sorted(q["title"] for q in mine),
            "tasks": sorted({t for q in mine for t in q["tasks"]}),
            "goals": sorted({q["goal"] for q in mine if q["goal"]}),
            "kinds": sorted({q["kind"] for q in mine if q["kind"]})}
    return {"decisions": decisions, "questions": questions}


def unconfirmed(vault):
    return [d for d in read(vault)["decisions"].values() if d["provisional"] == "true"]


def problems(got, linked_from_interfaces, enabled):
    """-> [(rel, field, text)] for the check: what it can see. Whether a gap is truly reversible is the vault's."""
    out = []
    for d in sorted(got["decisions"].values(), key=lambda d: d["title"]):
        rel = d["rel"]
        if d["provisional"] not in STATES:
            out.append((rel, "provisional", "provisional: %s is not true, confirmed or overturned" % d["provisional"]))
            continue
        if d["provisional"] == "true" and not enabled:
            out.append((rel, "provisional", "a provisional decision while questions.provisional is off: the question "
                                            "waits for its answer"))
        if d["by"] != "vault" or not d["by_default"]:
            out.append((rel, "by", "a provisional decision is the vault's marked default: `by: vault`, `by_default: "
                                   "true`"))
        if not d["confirm_by"]:
            out.append((rel, "provisional", "names no design session to confirm it (`confirm_by:`)"))
        if d["made"] is None:
            out.append((rel, "provisional", "has no `made: <YYYY-MM-DDTHH:MM>`"))
        if not d["questions"]:
            out.append((rel, "provisional", "settles no question (a question's `settled::` names it)"))
        for q in d["questions"]:
            q = got["questions"][q]
            if not q["default"]:
                out.append((rel, "provisional", "its question %s states no default (`default::`)" % q["title"]))
            if not q["undo"]:
                out.append((rel, "provisional", "its question %s does not say what undoes it (`undo::`)" % q["title"]))
        if d["provisional"] == "true" and d["title"] in linked_from_interfaces:
            out.append((rel, "provisional", "linked from the interface page %s: a page two components share waits for "
                                            "its answer" % linked_from_interfaces[d["title"]]))
        if d["provisional"] in ("confirmed", "overturned"):
            if d["answered"] is None or not d["answered_by"]:
                out.append((rel, "provisional", "%s with no `answered:` and `answered_by:`" % d["provisional"]))
            elif str(d["answered_by"]).strip() == "vault":
                out.append((rel, "answered_by", "answered_by: vault: the vault never confirms its own"))
            if d["provisional"] == "overturned" and not d["overturned_by"]:
                out.append((rel, "provisional", "overturned with no `overturned_by: [[D-nnnn <Title>]]`"))
    return out


def day_list(vault):
    """{design session: [line]}: the provisional decisions each is to confirm, for the vault's day's letter."""
    got = read(vault)
    out = {}
    for d in sorted(got["decisions"].values(), key=lambda d: d["title"]):
        if d["provisional"] != "true" or not d["confirm_by"]:
            continue
        for qt in d["questions"] or [None]:
            q = got["questions"].get(qt) if qt else None
            line = "- [[%s]]" % d["title"]
            if q:
                line += " settles [[%s]] on its default: %s (undone by: %s)" % (q["title"], q["default"], q["undo"])
                if q["tasks"]:
                    line += " · %s" % ", ".join(q["tasks"])
            out.setdefault(d["confirm_by"], []).append(line)
    return out


def health_at(vault, now):
    """Health's line: how many provisional decisions are unconfirmed and the age of the oldest; None when none is.
    Nothing else happens when nobody answers (the owner's ruling)."""
    try:
        open_ = unconfirmed(vault)
    except Exception:
        return None
    if not open_:
        return None
    made = [d["made"] for d in open_ if d["made"] is not None]
    oldest = " the oldest %d d" % max(0, int((now - min(made)) // 86400)) if made else ""
    return "provisional decisions: %d unconfirmed,%s" % (len(open_), oldest) if oldest else \
        "provisional decisions: %d unconfirmed" % len(open_)


def tasks_on(vault):
    """{task: [decision titles]}: the tasks built on a decision still provisional."""
    out = {}
    for d in unconfirmed(vault):
        for t in d["tasks"]:
            out.setdefault(t, []).append(d["title"])
    return {t: sorted(v) for t, v in out.items()}


def record(vault):
    """v18.5 (K2): the record of defaults against rulings: {goal: {kind: {made, confirmed, overturned, median_hours}}}
    from the provisional decisions (a decision's goal and kind are its question's; one with no goal or kind is counted
    under "-"). Counts and times only; nothing here decides anything."""
    out, hours = {}, {}
    for d in read(vault)["decisions"].values():
        if d["provisional"] not in STATES:
            continue
        for goal in d["goals"] or ["-"]:
            for kind in d["kinds"] or ["-"]:
                row = out.setdefault(goal, {}).setdefault(kind, {"made": 0, "confirmed": 0, "overturned": 0,
                                                                  "median_hours": None})
                row["made"] += 1
                if d["provisional"] in ("confirmed", "overturned"):
                    row[d["provisional"]] += 1
                    if d["made"] is not None and d["answered"] is not None:
                        hours.setdefault((goal, kind), []).append(max(0.0, (d["answered"] - d["made"]) / 3600.0))
    for (goal, kind), hs in hours.items():
        hs = sorted(hs)
        mid = len(hs) // 2
        out[goal][kind]["median_hours"] = round(hs[mid] if len(hs) % 2 else (hs[mid - 1] + hs[mid]) / 2, 1)
    return out
