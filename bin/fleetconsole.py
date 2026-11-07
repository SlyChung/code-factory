"""fleetconsole.py -- the run console you drive with the arrow keys (v13): `factory runs` on a terminal.

A full-screen list of the run requests waiting, live: it polls the queue every POLL_SECONDS and redraws, the selection
following its request by id, a request that arrives marked `new` with the bell rung once. Enter shows a request exactly
as `factory run` shows it, with three buttons, Back, Run and Deny, the focus always starting on Back. A request that runs
as root, as another user, or calls sudo asks once more. Run leaves the full screen and runs through fleetruns.execute,
the one way a request runs, in the ordinary terminal; Deny asks for a reason and goes through fleetruns.deny.

The screen is a thin layer (`main`) over a pure state machine: `update` takes the queue's entries (fleetruns.entries),
`press` takes a key and returns an action, ("run", id, fingerprint), ("deny", id, reason) or ("quit",), and `render`
gives the lines to draw. The tests drive the machine without a terminal (bin/tests/test_fleetconsole.py). Everything
the console draws is plain ASCII (a request through fleetruns.visible), so it draws the same in any locale.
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
        self.message = ""
        self.page = 20                       # the preview's page, set by the screen to its height


# ---------------------------------------------------------------- the machine

BATCH = "batch:"          # v14 (K4): a batch row's id is BATCH + the batch's name; a request's id never starts so


def entry_of(st, rid):
    return next((e for e in st.entries if e["id"] == rid), None)


def grouped(e):
    """A request that belongs to a batch of the goal's setup; one of batch fix stands alone."""
    return e.get("batch") not in (None, "fix")


def rows(st):
    """The list as drawn: each batch as a row of its own, its requests straight after it, the rest in queue order."""
    out, seen = [], set()
    for e in st.entries:
        if not grouped(e):
            out.append({"kind": "request", "id": e["id"], "entry": e})
            continue
        if e["batch"] in seen:
            continue
        seen.add(e["batch"])
        members = [m for m in st.entries if m.get("batch") == e["batch"]]
        out.append({"kind": "batch", "id": BATCH + e["batch"], "batch": e["batch"], "members": members})
        out += [{"kind": "request", "id": m["id"], "entry": m, "member": True} for m in members]
    return out


def batch_members(st, name):
    return [e for e in st.entries if grouped(e) and e["batch"] == name]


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
        lines = ["batch %s: %d requests, run in this order; it stops at the first that fails" % (name, len(members)), ""]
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


def batch_text(n, row, width):
    members = row["members"]
    marks = sorted({"ROOT" if m["user"] == "root" else "sudo" for m in members if m["user"] == "root" or m["sudo"]})
    return cut("    %2d  BATCH %s  %d request%s%s" % (n, row["batch"], len(members), "" if len(members) == 1 else "s",
                                                 "  " + " ".join(marks) if marks else ""), width)


def row_text(n, e, new, width, member=False):
    if member:
        return cut(("new " if new else "    ") + "  " + row_text(n, e, False, width)[4:], width)
    if e.get("running"):
        text = "%2d  %-14s %-12s running since %s" % (n, e["task"] or "?", e["from"] or "?", e["running"])
    elif e["problem"] is not None:
        text = "%2d  %s  invalid: %s" % (n, e["id"], e["problem"])
    else:
        mark = "ROOT" if e["user"] == "root" else ("sudo" if e["sudo"] else "")
        text = "%2d  %-14s %-12s %-4s %s" % (n, e["task"], e["from"], mark, e["purpose"])
    return cut(("new " if new else "    ") + text, width)


def render(st, width, height):
    """-> [(text, attr)], top to bottom, each at most width long. attr: None, "title", "selected" (the selected row),
    "buttons" (the button line, the focused one in [ ]), "warn" or "footer"."""
    out = []
    if st.mode == "list" or (st.mode == "reason" and st.preview is None):
        out.append((cut("RUN REQUESTS WAITING - %d" % len(st.entries), width), "title"))
        if not st.entries:
            out.append(("    nothing waits", None))
        for n, r in enumerate(rows(st), 1):
            text = batch_text(n, r, width) if r["kind"] == "batch" else row_text(n, r["entry"], r["id"] in st.new, width,
                                                                                  r.get("member", False))
            out.append((text, "selected" if r["id"] == st.selected else None))
        if st.show_handled:
            out.append(("", None))
            out.append((cut("THE LAST %d VERDICTS" % HANDLED_SHOWN, width), "title"))
            for h in st.handled[:HANDLED_SHOWN] or [{"id": "none yet", "verdict": ""}]:
                out.append((cut("    %s  %s" % (h["id"], h["verdict"]), width), None))
    else:
        p = st.preview
        body = height - 4
        st.page = max(1, body)
        if p["changed"]:
            out.append((cut("This request changed since it was opened: nothing of it runs. Back, and open it again.",
                            width), "warn"))
            body -= 1
        for line in p["lines"][p["scroll"]:p["scroll"] + max(0, body)]:
            out.append((cut(line, width), None))
        labels = buttons(st)
        if labels:
            out.append(("", None))
            out.append((cut("   ".join("[ %s ]" % l if i == st.focus else "  %s  " % l for i, l in enumerate(labels)),
                            width), "buttons"))
    if st.mode == "reason":
        out.append(("", None))
        out.append((cut("Deny %s. Reason: %s_" % (st.reason_for, st.reason), width), "warn"))
    help_line = {"list": KEYS_HELP, "preview": PREVIEW_HELP, "confirm": PREVIEW_HELP, "reason": REASON_HELP}[st.mode]
    footer = [(cut(st.message, width), "footer")] if st.message else []
    footer.append((cut(help_line, width), "footer"))
    room = max(0, height - len(footer))
    return out[:room] + footer


# ---------------------------------------------------------------- the terminal

def handled_verdicts(config, fleetruns):
    """The last verdicts in the queue's handled/, newest first: id and verdict line, written out."""
    folder = os.path.join(fleetruns.queue(config), config.layout["handled"])
    try:
        names = [n for n in os.listdir(folder) if n.endswith(".verdict.md")]
    except OSError:
        return []
    dated = []
    for n in names:                          # handled/ only grows: sort by lstat, read only the newest few (review of #4)
        try:
            dated.append((os.lstat(os.path.join(folder, n)).st_mtime, n))
        except OSError:
            continue
    dated.sort(reverse=True)
    rows = []
    for _, n in dated[:HANDLED_SHOWN]:
        try:
            raw = fleetruns.read_request(os.path.join(folder, n))
        except (OSError, fleetruns.Invalid):
            continue
        text = raw.decode("utf-8", "replace")
        first = text.split("\n", 1)[0].replace("**Verdict:**", "").strip()
        by = next((l for l in text.split("\n") if l.startswith("**By:**")), "")
        rows.append({"id": n[:-len(".verdict.md")], "verdict": fleetruns.shown(first), "auto": by.rstrip().endswith("(auto)")})
    return rows


def poll(config, st):
    """One look at the queue: its entries, and the last verdicts only while their pane is open."""
    import fleetruns
    denied = fleetruns.auto_deny(config)          # v16.3 (K1): an invalid request never waits for the owner
    if denied:
        st.message = fleetruns.shown("denied automatically: %s" % "; ".join("%s (%s)" % d for d in denied))
    update(st, fleetruns.entries(config, st.owner), handled_verdicts(config, fleetruns) if st.show_handled else [])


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


def run_shown(config, e, shown_print):
    """Run the request whose preview was shown with fingerprint shown_print, through fleetruns.execute. The file is
    parsed again here, so nothing runs unless the bytes just parsed are the ones shown: execute then reads them once
    more before anything starts, as `factory run` does. Refuses (fleetlib.refuse) when it is gone or changed."""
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
    message = "batch %s: ran %d of %d" % (name, ran, len(members)) + ("; stopped at %s" % stopped if stopped else "")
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
        code = run_shown(config, e, action[2])
        st.message = fleetruns.shown("ran %s, exit %d" % (rid, code))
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

    def draw(screen):
        screen.erase()
        height, width = screen.getmaxyx()
        attrs = {"title": curses.A_BOLD, "selected": curses.A_REVERSE, "buttons": curses.A_BOLD, "warn": curses.A_BOLD,
                 "footer": curses.A_DIM}
        lines = render(st, width - 1, height)
        for y, (text, attr) in enumerate(lines[:height]):
            if y == len(lines) - 1 or attr == "footer":
                y = height - (len(lines) - y)
            try:
                screen.addstr(y, 0, text, attrs.get(attr, curses.A_NORMAL))
            except curses.error:
                pass
        if st.bell:
            curses.beep()
            st.bell = False
        screen.refresh()

    def loop(screen):
        curses.curs_set(0)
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
