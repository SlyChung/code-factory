"""fleetconsole.py -- the run console you drive with the arrow keys (v13): `factory runs` on a terminal.

A full-screen list of the run requests waiting, live: it polls the queue every POLL_SECONDS and redraws, the selection
following its request by id, a request that arrives marked `new` with the bell rung once. Enter shows a request exactly
as `factory run` shows it, with three buttons, Back, Run and Deny, the focus always starting on Back. A request that runs
as root, as another user, or calls sudo asks once more. Run leaves the full screen and runs through fleetruns.execute,
the one way a request runs, in the ordinary terminal; Deny asks for a reason and goes through fleetruns.deny.

The screen is a thin layer (`main`) over a pure state machine: `update` takes the queue's entries (fleetruns.entries),
`press` takes a key and returns an action, ("run", id, fingerprint), ("deny", id, reason) or ("quit",), and `render`
gives the lines to draw. The tests drive the machine without a terminal (bin/tests/test_fleetconsole.py). Everything
the console draws is plain ASCII (a request through fleetruns.visible), so it draws the same in any locale, but the
selected row's bar (v16.3), left out where the locale cannot write it.

v16.3 (K2): render_spans gives each line as spans with roles; role_map gives each role its colours, on the terminal's
own background: at 256 colours the owner's palette, at 8 magenta and red, and with none or NO_COLOR exactly the look
before v16.3; paint turns the lines into what draw writes.
"""
import os
import sys
import time

POLL_SECONDS = 2
HANDLED_SHOWN = 10
KEYS_HELP = "Up/Down or j/k move | 1-9 row | Enter open | d deny | h verdicts | q quit"
PREVIEW_HELP = "Up/Down PgUp/PgDn scroll | Left/Right choose | Enter press | Esc back"
REASON_HELP = "type the reason | Enter files it | Esc cancels"


class State:
    def __init__(self, owner):
        self.owner = owner
        self.entries, self.handled = [], []
        self.selected = None                 # the selected request's id: it follows the request, not the row
        self.known = None                    # the ids seen so far; None until the first update
        self.new, self.bell = set(), False
        self.mode = "list"                   # list | preview | confirm | reason
        self.preview = None                  # {id, fingerprint, lines, scroll, changed} while one is open
        self.focus = 0
        self.reason, self.reason_for, self.reason_from = "", None, "list"
        self.show_handled = False
        self.standing = []                   # v18.4 (K1.7): a line per standing approval, from poll()
        self.permissions = None              # v18.5 (K4): sessions at a permission prompt, refusals today, from poll()
        self.message = ""
        self.page = 20                       # the preview's page, set by the screen to its height


# ---------------------------------------------------------------- the machine

BATCH = "batch:"          # v14 (K4): a batch row's id is BATCH + the batch's name; a request's id never starts so


def entry_of(st, rid):
    return next((e for e in st.entries if e["id"] == rid), None)


def grouped(e):
    """A request that belongs to a batch of the goal's setup; one of batch fix stands alone."""
    return e.get("batch") not in (None, "fix")


SEQ = "seq:"              # v17.10 (K3): a sequence is drawn and run as a batch named SEQ + its first request's id


def ordered(members):
    """v17.10 (K3): members in dependency order (each after what it is after), the queue's order where nothing says."""
    import fleetruns
    by = {m["id"]: m for m in members}
    return [by[i] for i in fleetruns.dependency_order([m["id"] for m in members],
                                                       {m["id"]: m.get("after_ids") or [] for m in members})]


def sequences(st):
    """v17.10 (K3): the requests joined by after:, each set in run order, whatever their batch; [] of a set that is
    wholly inside one goal batch (that batch runs it in order). -> {SEQ name: [entries]}."""
    ids = {e["id"] for e in st.entries}
    links = {e["id"]: set() for e in st.entries}
    for e in st.entries:
        for a in e.get("after_ids") or []:
            if a in ids and a != e["id"]:
                links[e["id"]].add(a)
                links[a].add(e["id"])
    out, seen = {}, set()
    for e in st.entries:
        if e["id"] in seen or not links[e["id"]]:
            continue
        group, todo = [], [e["id"]]
        while todo:
            x = todo.pop()
            if x in seen:
                continue
            seen.add(x)
            group.append(x)
            todo += links[x]
        members = ordered([m for m in st.entries if m["id"] in group])
        batches = {m.get("batch") for m in members}
        if len(batches) == 1 and grouped(members[0]):
            continue                             # one goal batch holds it: the batch runs it in order
        out[SEQ + members[0]["id"]] = members
    return out


def alike(st):
    """v18.4 (K4): requests from one sender whose blocks differ only in a few words (the same number of words, at most
    a quarter of them different, and at least one the same), with nothing ordering them (a request in an after: chain is
    ordered): [(sender, [ids])], each group of two or more. Running them all still stops at the first failure; the
    console tells the owner to run one first."""
    import re as _re
    ordered_ids = {e["id"] for e in st.entries if e.get("after_ids")} | {a for e in st.entries
                                                                         for a in e.get("after_ids") or []}
    words = {e["id"]: _re.findall(r"\S+", e.get("block") or "") for e in st.entries
             if e.get("from") and e.get("block") and e["id"] not in ordered_ids}
    linked = set()
    out, seen = [], set()
    for e in st.entries:
        if e["id"] in seen or e["id"] not in words:
            continue
        group = [e["id"]]
        for o in st.entries:
            if o["id"] == e["id"] or o["id"] in seen or o["id"] not in words or o.get("from") != e.get("from"):
                continue
            a, b = words[e["id"]], words[o["id"]]
            if len(a) != len(b) or sum(x != y for x, y in zip(a, b)) > max(1, len(a) // 4):
                continue
            if any((x, y) in linked or (y, x) in linked for x in group for y in (o["id"],)):
                continue
            group.append(o["id"])
        if len(group) > 1:
            seen.update(group)
            out.append((e.get("from"), group))
    return out


def rows(st):
    """The list as drawn: each sequence (v17.10) and each batch as a row of its own, its requests straight after it in
    run order, the rest in queue order."""
    seqs = sequences(st)
    in_seq = {m["id"]: name for name, members in seqs.items() for m in members}
    out, seen = [], set()
    for e in st.entries:
        if e["id"] in in_seq:
            name = in_seq[e["id"]]
            if name in seen:
                continue
            seen.add(name)
            members = seqs[name]
            out.append({"kind": "batch", "id": BATCH + name, "batch": name, "members": members, "sequence": True})
            out += [{"kind": "request", "id": m["id"], "entry": m, "member": True} for m in members]
            continue
        if not grouped(e):
            out.append({"kind": "request", "id": e["id"], "entry": e})
            continue
        if e["batch"] in seen:
            continue
        seen.add(e["batch"])
        members = batch_members(st, e["batch"])
        out.append({"kind": "batch", "id": BATCH + e["batch"], "batch": e["batch"], "members": members})
        out += [{"kind": "request", "id": m["id"], "entry": m, "member": True} for m in members]
    return out


def batch_members(st, name):
    """A batch's requests, or a sequence's (v17.10), in the order they run."""
    if name.startswith(SEQ):
        return list(sequences(st).get(name, []))
    in_seq = {m["id"] for members in sequences(st).values() for m in members}
    return ordered([e for e in st.entries if grouped(e) and e["batch"] == name and e["id"] not in in_seq])


def update(st, entries, handled):
    """The queue as it now stands. The selection follows its id; a request not seen before is new, and rings once."""
    before = [r["id"] for r in rows(st)]
    requests = [e["id"] for e in entries]
    arrived = [] if st.known is None else [i for i in requests if i not in st.known]
    st.known = set(requests) | (st.known or set())
    st.new = (st.new | set(arrived)) & set(requests)
    st.bell = bool(arrived)
    st.entries, st.handled = list(entries), list(handled)
    ids = [r["id"] for r in rows(st)]
    if st.selected not in ids:
        if not ids:
            st.selected = None
        elif st.selected in before:          # it went: the row that took its place, or the last one
            at = min(before.index(st.selected), len(ids) - 1)
            st.selected = ids[at]
        else:
            st.selected = ids[0]
    st.new.discard(st.selected)
    if st.preview is not None and st.preview.get("batch"):
        now = [(e["id"], e["fingerprint"]) for e in batch_members(st, st.preview["batch"])]
        if now != st.preview["members"]:
            st.preview["changed"] = True
            st.focus = 0
    elif st.preview is not None:
        e = entry_of(st, st.preview["id"])
        if e is None or e["fingerprint"] != st.preview["fingerprint"]:
            st.preview["changed"] = True
            st.focus = 0                     # only Back is left
            if st.mode == "confirm":
                st.mode = "preview"


def confirm_label(st, e):
    if e["user"] == "root":
        return "Run as root"
    if e["user"] != st.owner:
        return "Run as %s" % e["user"]
    if e["sudo"]:
        return "Run, with sudo"
    return None


def buttons(st):
    if st.mode == "confirm":
        return ["Back", confirm_label(st, entry_of(st, st.preview["id"]))]
    if st.mode != "preview":
        return []
    if st.preview["changed"]:
        return ["Back"]
    if st.preview.get("batch"):
        members = batch_members(st, st.preview["batch"])
        if any(m["problem"] is not None or m.get("running") for m in members):
            return ["Back"]                  # one request of it cannot run: the batch does not
        return ["Back", "Run all %d" % len(members)]
    e = entry_of(st, st.preview["id"])
    if e.get("running"):
        return ["Back"]                      # claimed in running/: it is not run or denied again from here
    if e.get("held"):
        return ["Back", "Deny"]              # v17.10 (K2): nothing runs before what it is after
    return ["Back", "Deny"] if e["problem"] is not None else ["Back", "Run", "Deny"]


def move(st, step):
    ids = [r["id"] for r in rows(st)]
    if not ids:
        return
    at = ids.index(st.selected) if st.selected in ids else 0
    st.selected = ids[max(0, min(len(ids) - 1, at + step))]
    st.new.discard(st.selected)


def open_preview(st):
    if st.selected and st.selected.startswith(BATCH):
        name = st.selected[len(BATCH):]
        members = batch_members(st, name)
        what = ("sequence %s" % " → ".join(tag(m) or m["id"] for m in members)) if name.startswith(SEQ) else "batch %s" % name
        lines = ["%s: %d requests, run in this order; it stops at the first that fails" % (what, len(members)), ""]
        for m in members:
            lines += list(m["lines"]) + ["", "-" * 40, ""]
        st.preview = {"id": st.selected, "batch": name, "members": [(m["id"], m["fingerprint"]) for m in members],
                      "fingerprint": None, "lines": lines, "scroll": 0, "changed": False}
        st.mode, st.focus = "preview", 0
        return
    e = entry_of(st, st.selected)
    if e is None:
        return
    st.preview = {"id": e["id"], "fingerprint": e["fingerprint"], "lines": list(e["lines"]), "scroll": 0, "changed": False}
    st.mode, st.focus = "preview", 0


def close_preview(st, message=None):
    st.preview, st.mode, st.focus = None, "list", 0
    if message is not None:
        st.message = message


def ask_reason(st, rid, came_from):
    """The Deny prompt; for an invalid request, pre-filled with its reason, problem and fix (v16.3, K1), so the owner
    never types one: Enter files it."""
    e = entry_of(st, rid) or {}
    st.mode, st.reason, st.reason_for, st.reason_from = "reason", e.get("reason") or "", rid, came_from


def press(st, key):
    """One key. -> None, or the action the screen must carry out: ("run", id, fingerprint), ("deny", id, reason),
    ("quit",)."""
    if st.mode == "list":
        if key in ("q", "esc"):
            return ("quit",)
        if key in ("down", "j"):
            move(st, 1)
        elif key in ("up", "k"):
            move(st, -1)
        elif len(key) == 1 and key in "123456789":
            n, listed = int(key), rows(st)
            if n <= len(listed):
                st.selected = listed[n - 1]["id"]
                st.new.discard(st.selected)
        elif key == "enter":
            open_preview(st)
        elif key == "d" and st.selected is not None:
            if st.selected.startswith(BATCH):
                st.message = "a batch is denied request by request: select each one and press d, one by one"
            elif (entry_of(st, st.selected) or {}).get("running"):
                st.message = "%s is being run; it cannot be denied now" % st.selected
            else:
                ask_reason(st, st.selected, "list")
        elif key == "h":
            st.show_handled = not st.show_handled
        return None
    if st.mode in ("preview", "confirm"):
        labels = buttons(st)
        if key in ("left", "right"):
            st.focus = max(0, min(len(labels) - 1, st.focus + (1 if key == "right" else -1)))
        elif key == "esc":
            close_preview(st) if st.mode == "preview" else setattr(st, "mode", "preview")
        elif st.mode == "preview" and key in ("up", "down", "pgup", "pgdn"):
            p = st.preview
            step = {"up": -1, "down": 1, "pgup": -st.page, "pgdn": st.page}[key]
            p["scroll"] = max(0, min(max(0, len(p["lines"]) - st.page), p["scroll"] + step))
        elif key == "enter":
            label, p = labels[st.focus], st.preview
            if label == "Back":
                if st.mode == "confirm":
                    st.mode, st.focus = "preview", 0
                else:
                    close_preview(st)
            elif label == "Deny":
                ask_reason(st, p["id"], "preview")
            elif p.get("batch"):             # Run all N: root and sudo ask on their own, in carry_out
                close_preview(st)
                return ("run batch", p["batch"], p["members"])
            elif label == "Run":
                if confirm_label(st, entry_of(st, p["id"])):
                    st.mode, st.focus = "confirm", 0
                else:
                    close_preview(st)
                    return ("run", p["id"], p["fingerprint"])
            else:                            # the second confirmation's Run as ...
                close_preview(st)
                return ("run", p["id"], p["fingerprint"])
        return None
    if st.mode == "reason":
        if key == "esc":
            st.mode, st.reason = st.reason_from if st.preview is not None else "list", ""
            st.message = "not denied"
        elif key == "enter":
            if not st.reason.strip():
                st.message = "a denial needs a reason: type one, or Esc"
                return None
            rid, reason = st.reason_for, st.reason.strip()
            close_preview(st)
            st.reason = ""
            return ("deny", rid, reason)
        elif key == "backspace":
            st.reason = st.reason[:-1]
        elif len(key) == 1 and key.isprintable():
            st.reason += key
        return None
    return None


# ---------------------------------------------------------------- the screen, as lines

def cut(text, width):
    return text if len(text) <= width else text[:max(0, width - 1)] + "~"


def cut_spans(spans, width):
    """cut() on a line of spans: the joined text as cut gives it, each character keeping its span's role."""
    text = "".join(s for s, _ in spans)
    if len(text) <= width:
        return [(s, r) for s, r in spans if s]
    out, room = [], max(0, width - 1)
    for s, r in spans:
        if room <= 0:
            break
        out.append((s[:room], r))
        room -= len(s[:room])
    if width >= 1:
        out.append(("~", out[-1][1] if out else "text"))
    return [(s, r) for s, r in out if s]


def tag(e):
    """v16.5: a request's number as it is said, "p3-t212-run57", or "" while it has none."""
    return e.get("name") or ""


def batch_spans(n, row):
    members = row["members"]
    marks = sorted({"ROOT" if m["user"] == "root" else "sudo" for m in members if m.get("user") == "root" or m.get("sudo")})
    numbers = ", ".join(tag(m) for m in members if tag(m))
    if row.get("sequence"):                  # v17.10 (K3): its requests, in the order they run
        tasks = {m.get("task") for m in members if m.get("task")}      # v18.4 (K9): it holds everything in it
        return ([("    %2d  " % n, "text"), ("SEQUENCE %s" % " → ".join(tag(m) or m["id"] for m in members), "batch")] +
                [("  %d requests" % len(members), "count")] + ([("  ", "text"), (" ".join(marks), "root")] if marks else []) +
                holds_spans({"tasks": len(tasks), "requests": len(members)}))
    return ([("    %2d  " % n, "text"), ("BATCH %s" % row["batch"], "batch")] +
            ([("  " + numbers, "text")] if numbers else []) +
            [("  %d request%s" % (len(members), "" if len(members) == 1 else "s"), "count")] +
            ([("  ", "text"), (" ".join(marks), "root")] if marks else []))


def row_spans(n, e, new, member=False):
    lead = [("new ", "new")] if new else [("    ", "text")]
    if member:
        return lead + [("  ", "text")] + row_spans(n, e, False)[1:]
    lead = lead + [("%2d  " % n, "text")] + ([("%s  " % tag(e), "text")] if tag(e) else [])
    if e.get("running"):
        return lead + [("%-14s %-12s running since %s" % (e["task"] or "?", e["from"] or "?", e["running"]), "text")]
    if e["problem"] is not None:
        return lead + [("%s  " % e["id"], "text"), ("invalid: %s" % e["problem"], "invalid")]
    if e.get("held"):                    # v17.10 (K2): held until what it is after has run with exit 0
        return lead + [("%-14s %-12s " % (e["task"], e["from"]), "text"), ("held · %s" % e["held"], "invalid"),
                       (" %s" % e["purpose"], "text")]
    mark = "ROOT" if e["user"] == "root" else ("sudo" if e["sudo"] else "")
    return lead + [("%-14s %-12s " % (e["task"], e["from"]), "text"), ("%-4s" % mark, "root" if mark else "text"),
                   (" %s" % e["purpose"], "text")] + ([("  %s" % (e.get("replaces") or "refiles %s" % e["refiles"]), "count")]
                                                      if e.get("refiles") else []) + holds_spans(e.get("holds"))


def holds_spans(h):
    """v18.4 (K9): "holds 2 tasks · 3 requests", once a request holds up more than its own task."""
    if not h or (h["requests"] == 0 and h["tasks"] <= 1):
        return []
    return [("  holds %d task%s · %d request%s" % (h["tasks"], "" if h["tasks"] == 1 else "s", h["requests"],
                                                 "" if h["requests"] == 1 else "s"), "count")]


def batch_text(n, row, width):
    return "".join(s for s, _ in cut_spans(batch_spans(n, row), width))


def row_text(n, e, new, width, member=False):
    return "".join(s for s, _ in cut_spans(row_spans(n, e, new, member), width))


def render_spans(st, width, height):
    """v16.3 (K2): -> [{"spans": [(text, role)], "line": attr}], top to bottom, each line at most width long. A span's
    role is what it is (title, text, new, batch, count, invalid, root, auto, button, button_focus, warn, footer); the
    line's attr is today's: None, "title", "selected" (the selected row), "buttons", "warn" or "footer". draw maps
    roles to colours (role_map); render joins the spans."""
    out = []

    def line(spans, attr=None):
        out.append({"spans": cut_spans(spans, width), "line": attr})

    if st.mode == "list" or (st.mode == "reason" and st.preview is None):
        line([("RUN REQUESTS WAITING - %d" % len(st.entries), "title")], "title")
        for sender, ids in alike(st):              # v18.4 (K4): the first of a kind runs alone
            line([("    %d alike from %s: run one first" % (len(ids), sender), "warn")], "warn")
        for text in st.standing:             # v18.4 (K1.7): each standing approval, how often it ran, its last result
            line([("    " + text, "count")])
        if st.permissions:                   # v18.5 (K4): a session stopped on a permission, counted
            line([("    " + st.permissions, "warn")], "warn")
        if not st.entries:
            line([("    nothing waits", "text")])
        for n, r in enumerate(rows(st), 1):
            spans = batch_spans(n, r) if r["kind"] == "batch" else row_spans(n, r["entry"], r["id"] in st.new,
                                                                              r.get("member", False))
            line(spans, "selected" if r["id"] == st.selected else None)
        if st.show_handled:
            line([])
            line([("THE LAST %d VERDICTS" % HANDLED_SHOWN, "title")], "title")
            for h in st.handled[:HANDLED_SHOWN] or [{"id": "none yet", "verdict": ""}]:
                num = h["name"] + "  " if h.get("name") else ""    # v16.5
                if h.get("auto"):            # v16.3 (K1): an invalid request denied on its own, marked so
                    line([("    %s%s  auto  %s" % (num, h["id"], h["verdict"]), "auto")])
                else:
                    line([("    %s%s  %s" % (num, h["id"], h["verdict"]), "text")])
    else:
        p = st.preview
        body = height - 4
        st.page = max(1, body)
        if p["changed"]:
            line([("This request changed since it was opened: nothing of it runs. Back, and open it again.", "warn")], "warn")
            body -= 1
        for text in p["lines"][p["scroll"]:p["scroll"] + max(0, body)]:
            line([(text, "text")])
        labels = buttons(st)
        if labels:
            line([])
            spans = []
            for i, l in enumerate(labels):
                if i:
                    spans.append(("   ", "text"))
                spans.append(("[ %s ]" % l, "button_focus") if i == st.focus else ("  %s  " % l, "button"))
            line(spans, "buttons")
    if st.mode == "reason":
        line([])
        line([("Deny %s. Reason: %s_" % (st.reason_for, st.reason), "warn")], "warn")
    help_line = {"list": KEYS_HELP, "preview": PREVIEW_HELP, "confirm": PREVIEW_HELP, "reason": REASON_HELP}[st.mode]
    footer = []
    if st.message:
        footer.append({"spans": cut_spans([(st.message, "footer")], width), "line": "footer"})
    footer.append({"spans": cut_spans([(help_line, "footer")], width), "line": "footer"})
    room = max(0, height - len(footer))
    return out[:room] + footer


def render(st, width, height):
    """-> [(text, attr)], top to bottom, each at most width long: render_spans' lines, joined. attr: None, "title",
    "selected" (the selected row), "buttons" (the button line, the focused one in [ ]), "warn" or "footer"."""
    return [("".join(s for s, _ in l["spans"]), l["line"]) for l in render_spans(st, width, height)]


# ---------------------------------------------------------------- v16.3 (K2): the colours

BAR = "\u258c"          # the selected row's mark in its first column, purple
PURPLE, RED, FOCUS_BG = 141, 167, 97
GREY_COUNT, GREY_FOOTER, GREY_ROW, LIGHT = 246, 244, 237, 255
TODAY = {"title": ("bold",), "selected": ("reverse",), "buttons": ("bold",), "warn": ("bold",), "footer": ("dim",)}


def no_color(environ=None):
    """NO_COLOR set to anything but empty (no-color.org)."""
    return bool((os.environ if environ is None else environ).get("NO_COLOR"))


def role_map(colors, no_color=False):
    """-> {role: (foreground, background, attributes)} on the terminal's own background (-1). 256 colours: the owner's
    palette, dark with warm greys, a purple and a red. 8: purple is magenta, red is red, the greys the terminal's own,
    the selected row bold behind its bar. Fewer, or NO_COLOR: today's look, by the line's attr (TODAY)."""
    if no_color or colors < 8:
        return {attr: (-1, -1, a) for attr, a in TODAY.items()}
    if colors >= 256:
        return {"title": (PURPLE, -1, ("bold",)), "batch": (PURPLE, -1, ()), "count": (GREY_COUNT, -1, ()),
                "text": (-1, -1, ()), "new": (PURPLE, -1, ()), "invalid": (RED, -1, ()), "auto": (GREY_COUNT, -1, ()),
                "root": (RED, -1, ("bold",)), "button_focus": (LIGHT, FOCUS_BG, ()), "button": (GREY_COUNT, -1, ()),
                "warn": (RED, -1, ()), "footer": (GREY_FOOTER, -1, ()), "selected": (-1, GREY_ROW, ()),
                "bar": (PURPLE, GREY_ROW, ())}
    import curses
    magenta, red = curses.COLOR_MAGENTA, curses.COLOR_RED
    return {"title": (magenta, -1, ("bold",)), "batch": (magenta, -1, ()), "count": (-1, -1, ("dim",)),
            "text": (-1, -1, ()), "new": (magenta, -1, ()), "invalid": (red, -1, ()), "auto": (-1, -1, ("dim",)),
            "root": (red, -1, ("bold",)), "button_focus": (-1, magenta, ("bold",)), "button": (-1, -1, ("dim",)),
            "warn": (red, -1, ()), "footer": (-1, -1, ("dim",)), "selected": (-1, -1, ("bold",)),
            "bar": (magenta, -1, ("bold",))}


def paint(lines, width, height, scheme):
    """-> [(y, x, text, (fg, bg, attrs))], what draw writes: the footer at the screen's foot, as before. With colours,
    each span in its role's colour; the selected row the selected background across the width, its bar in the first
    column (on its blank), the spans on that background and with its attributes. With today's scheme (no "text" role),
    each line whole, in its attr's look."""
    ops = []
    for y, l in enumerate(lines[:height]):
        if y == len(lines) - 1 or l["line"] == "footer":
            y = height - (len(lines) - y)
        text = "".join(s for s, _ in l["spans"])
        if "text" not in scheme:
            ops.append((y, 0, text, scheme.get(l["line"], (-1, -1, ()))))
            continue
        selected = l["line"] == "selected"
        sel = scheme["selected"]
        if selected and sel[1] != -1:
            ops.append((y, 0, " " * width, sel))
        x, spans = 0, list(l["spans"])
        if selected:
            ops.append((y, 0, BAR, scheme["bar"]))
            if spans and spans[0][0][:1] == " ":
                spans[0] = (spans[0][0][1:], spans[0][1])
                x = 1
        for s, role in spans:
            if not s:
                continue
            fg, bg, attrs = scheme.get(role, scheme["text"])
            if selected:
                bg = sel[1] if bg == -1 else bg
                attrs = tuple(sorted(set(attrs) | set(sel[2])))
            ops.append((y, x, s, (fg, bg, attrs)))
            x += len(s)
    return ops


# ---------------------------------------------------------------- the terminal

def handled_verdicts(config, fleetruns):
    """The last verdicts in the queue's handled/, newest first: id and verdict line, written out."""
    folder = os.path.join(fleetruns.queue(config), config.layout["handled"])
    try:
        names = [n for n in os.listdir(folder) if n.endswith(".verdict.md")]
    except OSError:
        return []
    import runnumbers
    dated = []
    for n in names:                          # handled/ only grows: sort by lstat, read only the newest few (review of #4)
        try:
            dated.append((os.lstat(os.path.join(folder, n)).st_mtime, n))
        except OSError:
            continue
    dated.sort(reverse=True)
    dated_at = {n: t for t, n in dated}
    rows = []
    for _, n in dated[:HANDLED_SHOWN]:
        try:
            raw = fleetruns.read_request(os.path.join(folder, n))
        except (OSError, fleetruns.Invalid):
            continue
        text = raw.decode("utf-8", "replace")
        first = text.split("\n", 1)[0].replace("**Verdict:**", "").strip()
        by = next((l for l in text.split("\n") if l.startswith("**By:**")), "")
        called = next((l[len("**Number:**"):].strip() for l in text.split("\n") if l.startswith("**Number:**")), "")
        rows.append({"id": n[:-len(".verdict.md")], "verdict": fleetruns.shown(first), "auto": by.rstrip().endswith("(auto)"),
                     "number": runnumbers.parse_number(called), "name": fleetruns.shown(called), "t": dated_at.get(n)})
    rows += withdrawn_verdicts(config, fleetruns)              # v16.8 (K6): among the verdicts, newest first
    rows.sort(key=lambda r: -(r.pop("t") or 0))
    return rows[:HANDLED_SHOWN]


def withdrawn_verdicts(config, fleetruns):
    """v16.8 (K6): the requests their requesters withdrew, as verdict rows: `withdrawn: <reason>`, their numbers."""
    import runnumbers
    folder = fleetruns.withdrawn_dir(config)
    try:
        names = [n for n in os.listdir(folder) if n.endswith(".md")]
    except OSError:
        return []
    numbers, known = runnumbers.numbers_by_id(config), runnumbers.known(config)
    rows = []
    for n in names:
        p = os.path.join(folder, n)
        try:
            t = os.lstat(p).st_mtime
        except OSError:
            continue
        rows.append({"id": n[:-3], "verdict": fleetruns.shown(fleetruns.withdrawn_reason(p)), "auto": False,
                     "number": numbers.get(n[:-3]), "name": runnumbers.name(numbers.get(n[:-3]), n[:-3], known), "t": t})
    return rows


def poll(config, st):
    """One look at the queue: its entries, and the last verdicts only while their pane is open."""
    import fleetruns
    denied = fleetruns.auto_deny(config)          # v16.3 (K1): an invalid request never waits for the owner
    if denied:
        st.message = fleetruns.shown("denied automatically: %s" % "; ".join("%s (%s)" % d for d in denied))
    replaced = fleetruns.supersede(config)        # v17.9 (K5): a waiting request its sender replaced is withdrawn
    if replaced:
        st.message = fleetruns.shown("withdrawn, superseded: %s" % "; ".join("%s by %s" % r for r in replaced))
    update(st, fleetruns.entries(config, st.owner), handled_verdicts(config, fleetruns) if st.show_handled else [])
    import standing
    try:
        st.standing = standing.lines(config, time.time())
    except Exception:                         # the list is a view: the console goes on without it
        st.standing = []
    import permstops
    try:
        st.permissions = permstops.console_line(permstops.counts(config, time.time()))
    except Exception:                         # a view too
        st.permissions = None


KEYMAP = None


def key_name(curses, code):
    global KEYMAP
    if KEYMAP is None:
        KEYMAP = {curses.KEY_UP: "up", curses.KEY_DOWN: "down", curses.KEY_LEFT: "left", curses.KEY_RIGHT: "right",
                  curses.KEY_PPAGE: "pgup", curses.KEY_NPAGE: "pgdn", curses.KEY_ENTER: "enter", 10: "enter", 13: "enter",
                  27: "esc", curses.KEY_BACKSPACE: "backspace", 127: "backspace", 8: "backspace"}
    if code in KEYMAP:
        return KEYMAP[code]
    if 32 <= code < 127:
        return chr(code)
    return None


def run_shown(config, e, shown_print, got=None):
    """Run the request whose preview was shown with fingerprint shown_print, through fleetruns.execute. The file is
    parsed again here, so nothing runs unless the bytes just parsed are the ones shown: execute then reads them once
    more before anything starts, as `factory run` does. Refuses (fleetlib.refuse) when it is gone or changed. got: a
    list the request it ran is appended to (v18.4: the rerun window's question)."""
    import fleetlib
    import fleetruns
    if e is None:
        fleetlib.refuse("the request is no longer in the queue; nothing ran")
    try:
        req = fleetruns.parse(config, e["path"])
    except fleetruns.Invalid as problem:
        fleetlib.refuse(fleetruns.shown("%s is not a request the console runs: %s; nothing ran" % (e["id"], problem)))
    if fleetruns.fingerprint(req["raw"]) != shown_print:
        fleetlib.refuse("%s changed since it was shown (fingerprint %s); nothing ran. Open it again"
                        % (fleetruns.shown(e["id"]), shown_print))
    if got is not None:
        got.append(req)
    return fleetruns.execute(config, req, e["path"], shown_print)


def wait_for_enter():
    try:
        input("Press Enter to return to the list. ")
    except EOFError:
        pass


def logged(st, script, args, commit, status):
    """The action's line in the run log; a log that cannot be written is said in the footer, not a closed console."""
    import fleetlib
    try:
        fleetlib.log_append(script, args, commit, status)
    except OSError as problem:
        st.message += " (the run log could not be written: %s)" % (problem.strerror or problem)


def terminal_ask(question):
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def run_batch(config, st, action, ask):
    """A batch, in order, each request as `factory run` runs it; it stops at the first that fails, is refused, or that
    runs as root, another user or with sudo and is not confirmed on its own. -> the footer's message."""
    import fleetlib
    import fleetruns
    name, members = action[1], action[2]
    ran, stopped = 0, None
    for rid, fp in members:
        e = entry_of(st, rid)
        label = confirm_label(st, e) if e is not None else None
        if label and not ask("%s: %s?" % (fleetruns.shown(rid), label)):
            stopped = "%s: not confirmed" % rid
            break
        try:
            code = run_shown(config, e, fp)
        except fleetlib.Refused as refusal:
            logged(st, "factory run", [rid], fp, "refused: %s" % refusal)
            stopped = "%s: not run: %s" % (rid, refusal)
            break
        except Exception as problem:
            logged(st, "factory run", [rid], fp, "error: %s: %s" % (type(problem).__name__, problem))
            stopped = "%s: error: %s: %s" % (rid, type(problem).__name__, problem)
            break
        logged(st, "factory run", [rid], fp, "ok")
        ran += 1
        if code != 0:
            stopped = "%s (exit %d)" % (rid, code)
            break
    what = ("sequence %s" % " → ".join(fleetruns.label_of(config, rid) if config is not None else rid for rid, _ in members)
            if name.startswith(SEQ) else "batch %s" % name)
    message = fleetruns.closing_line(config, what, ran, len(members), stopped, [rid for rid, _ in members])
    print(fleetruns.shown(message))
    return fleetruns.shown(message)


def carry_out(config, st, action, leave, back, wait, ask=terminal_ask):
    """Do what the machine asked: a denial in place, or a run out of the full screen (leave, then back), so sudo can
    ask, the output scrolls and Ctrl-C interrupts as `factory run` does. Every outcome, a refusal or any other error,
    ends in the footer and the run log; the console goes on (the review of #4)."""
    import fleetlib
    import fleetruns
    kind, rid = action[0], action[1]
    if kind == "run batch":                  # v14 (K4): out of the full screen, one request after another
        leave()
        st.message = ""
        st.message = run_batch(config, st, action, ask) + st.message
        wait()
        back()
        return
    e = entry_of(st, rid)
    if kind == "deny":
        if e is None:
            st.message = fleetruns.shown("not denied: %s is no longer in the queue" % rid)
            return
        try:
            fleetruns.deny(config, rid, e["path"], action[2])
            st.message, status = fleetruns.shown("denied %s: %s" % (rid, action[2])), "ok"
        except fleetlib.Refused as refusal:
            st.message, status = fleetruns.shown("not denied: %s" % refusal), "refused: %s" % refusal
        except Exception as problem:            # an error is an error, never a closed console
            st.message = status = fleetruns.shown("error: %s: %s" % (type(problem).__name__, problem))
        logged(st, "factory deny", [rid, action[2]], e["fingerprint"], status)
        return
    leave()
    status = "ok"
    try:
        got = []
        code = run_shown(config, e, action[2], got)
        st.message = fleetruns.shown("ran %s, exit %d" % (rid, code))
        import standing                       # v18.4 (K2): a clean run may be allowed again, for a while
        if code == 0 and got and not standing.never(got[0]) and ask(
                "Allow this exact block again for %d minutes, up to %d runs, unasked?"
                % (config.runs["rerun_minutes"], config.runs["rerun_max"])):
            line = standing.offer(config, got[0], code)
            print(line)
            st.message += "; " + line
        if code == 0 and got:                 # v18.4 (A1.6): a list grows by approval
            said = standing.offer_value(config, got[0], ask)
            if said:
                print(said)
                st.message += "; " + said
    except fleetlib.Refused as refusal:
        print("not run: %s" % fleetruns.shown(refusal))
        st.message, status = fleetruns.shown("not run: %s" % refusal), "refused: %s" % refusal
    except Exception as problem:
        st.message = status = fleetruns.shown("error: %s: %s" % (type(problem).__name__, problem))
        print(st.message)
    logged(st, "factory run", [rid], action[2], status)
    wait()
    back()


def main(config, ctx):
    """`factory runs` on a terminal. Each run or denial is written to the run log as `factory run`, `factory deny` is."""
    import curses
    import getpass
    import fleetlib
    import fleetruns
    os.environ.setdefault("ESCDELAY", "25")
    st = State(owner=getpass.getuser())

    def refresh():
        poll(config, st)

    pairs = {}

    def look(curses, spec):
        """A (fg, bg, attrs) as a curses attribute: its colour pair, made on first use, and its attributes."""
        fg, bg, attrs = spec
        value = 0
        if (fg, bg) != (-1, -1) and curses.has_colors():
            if (fg, bg) not in pairs and len(pairs) + 1 < curses.COLOR_PAIRS:
                curses.init_pair(len(pairs) + 1, fg, bg)
                pairs[(fg, bg)] = len(pairs) + 1
            value |= curses.color_pair(pairs.get((fg, bg), 0))
        for a in attrs:
            value |= {"bold": curses.A_BOLD, "dim": curses.A_DIM, "reverse": curses.A_REVERSE}[a]
        return value

    def draw(screen):
        screen.erase()
        height, width = screen.getmaxyx()
        lines = render_spans(st, width - 1, height)
        for y, x, text, spec in paint(lines, width - 1, height, scheme[0]):
            try:
                screen.addstr(y, x, text, look(curses, spec))
            except (curses.error, UnicodeEncodeError):   # the bar, in a locale that cannot write it: left out
                pass
        if st.bell:
            curses.beep()
            st.bell = False
        screen.refresh()

    scheme = [role_map(0)]

    def loop(screen):
        curses.curs_set(0)
        if not no_color() and curses.has_colors():      # v16.3 (K2): on the terminal's own background
            try:
                curses.use_default_colors()
                scheme[0] = role_map(curses.COLORS)
            except curses.error:
                scheme[0] = role_map(0)
        screen.keypad(True)
        screen.timeout(POLL_SECONDS * 1000)
        refresh()
        last = time.monotonic()
        while True:
            draw(screen)
            code = screen.getch()
            if code == -1 or time.monotonic() - last >= POLL_SECONDS:
                refresh()
                last = time.monotonic()
            if code == -1:
                continue
            if code == curses.KEY_RESIZE:
                continue
            key = key_name(curses, code)
            if key is None:
                continue
            action = press(st, key)
            if key == "h" and st.mode == "list":
                refresh()                    # the pane opens with its verdicts, not on the next poll
                last = time.monotonic()
            if action is None:
                continue
            if action[0] == "quit":
                return
            carry_out(config, st, action, leave=lambda: (curses.def_prog_mode(), curses.endwin()),
                      back=lambda: (curses.reset_prog_mode(), screen.clear()), wait=wait_for_enter)
            refresh()
            last = time.monotonic()

    try:
        curses.wrapper(loop)
    except KeyboardInterrupt:           # Ctrl-C on the list quits, as q does; during a run, execute refuses it
        print("the console closed; nothing was run or denied by that key")
