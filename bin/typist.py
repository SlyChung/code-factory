#!/usr/bin/env python3
"""typist.py -- v20.3 (K1): the one sender. Everything the kit types into a tmux session goes through this module, and
`send-keys` appears nowhere else in the kit (bin/tests/test_v20_3_typist.py scans for it). Standard library only.

Why: v20.2 sent a line's text and its Enter in two calls with nothing between, and the start line straight behind
`/clear`. A session that takes fast input as a paste turns that Enter into a new line, so the line sat unsent in the
input box, and the loop recorded it told. On the CLI (v2.1.351, read 2026-12-17 in a tmux pane): `/clear`, Enter, the
start line and Enter sent back to back left `/clear` and the start line in the box, unsent, on two lines.

What the CLI's documentation says (code.claude.com/docs/en/interactive-mode and /terminal-config, read 2026-12-17):
Enter submits; Ctrl+J or a backslash before Enter adds a line; a paste over 800 characters or three lines collapses
to `[Pasted text #N]`; Ctrl+U deletes from the cursor to the line's start, and repeated clears across lines;
Ctrl+C clears the input only when nothing runs (a second press exits); Esc Esc clears a draft but opens the rewind
menu on an empty box. It says nothing of timing, so nothing here rests on a pause alone: every line is read back.

The input box, as the CLI draws it: a rule of `─`, the prompt `❯ ` and the text (wrapped lines indented two spaces),
a rule, then the footer. An empty box may show a hint: its first letter in reverse video (the CLI's own cursor) and
the rest faint; that is no text. `box()` reads the pane with its attributes (`capture-pane -e`) and returns the box's
text, "" when it is empty, or None when no box can be found (not a CLI's screen, or a dialog over it).

One line, `send()` (the halt's door in front, as every typist's): the box is read first. Empty: the text is sent,
then after `launcher.enter_pause_seconds` its Enter by itself, then the box is read again; if the text still sits in
it, Enter alone again, `launcher.enter_tries` Enters in all. The text is never typed twice. The box already holding
text: the kit's own line, unsent, gets its Enter (the same line) or is emptied with Ctrl+U (anything else of the
kit's, such as `/clear` run together with a start line, which an Enter would send as one); someone else's text, or a
client attached and active in the last TYPING_SECONDS, and nothing is typed. No box: nothing is typed.

The ledger, <tools_dir>/typist/<stem>.json: the line not yet seen to go in, by its kind, its time and a hash of its
words (never the words), so Health can name it and the next try can tell it from anything else in the box.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)

SUBMITTED = "submitted"        # the look says the line went in
HELD = "held"                  # typed, and still in the box after every Enter: not told
BUSY = "busy"                  # someone's text in the box, or someone typing: nothing typed
UNREAD = "unread"              # no input box on the pane: nothing typed
DOWN = "down"                  # no such session
HALTED = "halted"              # the factory is halted: nothing typed
WAITS = "waits"                # the review of #53: the kit's earlier line went in now; this one waits for the next pass
UNSEEN = "unseen"              # v20.4 (K2): typed with no box to read, and no turn started within the bound: not told
DISPUTED = "disputed"          # v20.4 (K2): the box and the session's own sign disagree: not told, named on Health
NO_BOX = "no input box on the pane"
OUT_OF_SIGHT = "its input box went out of sight as it was typed (a prompt, perhaps)"      # v21.5: no Enter pressed into that
WENT_IN = {}                    # v21.5: {session: the hash of the kit's earlier line that went in as the answer was WAITS}
LEFT_HELD = "the kit's own line, left in the box, still there after its Enters"

ENTER_PAUSE = 1.0              # launcher.enter_pause_seconds: between the text and its Enter, and an Enter and its look
ENTER_TRIES = 3                # launcher.enter_tries: Enters for one line at most (the first and two more)
CLEAR_SEEN_SECONDS = 30        # launcher.clear_seen_seconds: the new session after /clear, seen within this
UNSENT_MINUTES = 10            # launcher.unsent_minutes: a line not gone in this long is named on Health, and left
TURN_SEEN_SECONDS = 45         # launcher.turn_seen_seconds: v20.4 (K2), a line typed with no box is told only when a turn
                               # starts within this (the monitor's lane is written every 15 s; a hook stamps at once)
TYPE_WITHOUT_BOX = True        # launcher.type_without_box: v20.4 (K2), false types nothing where no box can be read
TYPING_SECONDS = 10            # a client attached and active this recently: someone is typing
EMPTY_TRIES = 8                # Ctrl+U at most, emptying the kit's own text (one a line, repeated across lines)
RULE = re.compile(r"^\s*─{8,}\s*$")         # v20.3's rule: `─` and nothing else
RULE_RUN = re.compile(r"─{8,}")               # v20.4 (K1): a rule may carry text (the session's name today)
RULE_SHARE = 0.6                              # ... so long as `─` is at least this share of what is drawn on it
PROMPTS = ("❯", ">")
SGR = re.compile(r"\x1b\[([0-9;:]*)m")
OTHER_ESCAPE = re.compile(r"\x1b(?:\[[0-9;?]*[A-Za-z]|\][^\x07]*\x07|.)")


def settings(config):
    """The four defaults one edit can undo, from [launcher]."""
    la = getattr(config, "launcher", None) or {}
    test = os.environ.get("FACTORY_TEST_TYPIST_PAUSE")    # the suites' stand-in tmux: no pane to wait on
    return {"pause": float(test) if test else float(la.get("enter_pause_seconds", ENTER_PAUSE)),
            "tries": max(1, int(la.get("enter_tries", ENTER_TRIES))),
            "clear_seen": float(la.get("clear_seen_seconds", CLEAR_SEEN_SECONDS)),
            "unsent": float(la.get("unsent_minutes", UNSENT_MINUTES)),
            "turn_seen": float(la.get("turn_seen_seconds", TURN_SEEN_SECONDS)),
            "blind": bool(la.get("type_without_box", TYPE_WITHOUT_BOX))}


# ---------------------------------------------------------------- keys and the look

def _keys(tmux, target, args):
    """The kit's one `tmux send-keys`. Every caller is in this module."""
    try:
        return subprocess.run([tmux, "send-keys", "-t", target] + list(args), capture_output=True,
                              timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def capture(tmux, target):
    """The visible pane with its attributes, or None."""
    try:
        r = subprocess.run([tmux, "capture-pane", "-e", "-J", "-p", "-t", target], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", "replace")


def _cells(line):
    """[(char, faint, reverse)] for one captured line: the SGR state each character is drawn in."""
    out, faint, rev, pos = [], False, False, 0
    for m in SGR.finditer(line):
        for ch in OTHER_ESCAPE.sub("", line[pos:m.start()]):
            out.append((ch, faint, rev))
        codes = [c for c in re.split(r"[;:]", m.group(1)) if c != ""] or ["0"]
        i = 0
        while i < len(codes):
            c = codes[i]
            if c == "0":
                faint = rev = False
            elif c == "2":
                faint = True
            elif c == "22":
                faint = False
            elif c == "7":
                rev = True
            elif c == "27":
                rev = False
            elif c in ("38", "48"):           # a colour's own numbers are no codes
                i += 2 if i + 1 < len(codes) and codes[i + 1] == "5" else 4
            i += 1
        pos = m.end()
    for ch in OTHER_ESCAPE.sub("", line[pos:]):
        out.append((ch, faint, rev))
    return out


def _text(cells):
    """A box line's text: a faint run is a hint, and so is the reverse-video letter just before it (the cursor drawn on
    the hint's first letter)."""
    keep = []
    for i, (ch, faint, rev) in enumerate(cells):
        if faint:
            continue
        if rev and i + 1 < len(cells) and cells[i + 1][1]:
            continue
        keep.append(ch)
    return "".join(keep)


def ruled(plain):
    """v20.4 (K1): whether a line is a rule as the CLI draws one: mostly `─`, beginning or ending with it, and maybe
    carrying text (`claude -n <name>` prints the name at the top rule's right end, and v20.3, which took a rule for a
    line of `─` alone, found no box on any named session)."""
    drawn = "".join(plain.split())
    if not drawn or not RULE_RUN.search(drawn) or not (drawn[0] == "─" or drawn[-1] == "─"):
        return False
    return drawn.count("─") >= RULE_SHARE * len(drawn)


def box(pane):
    """The input box's text ("" empty), or None when the pane shows no box: the prompt line with a rule under it and
    a line that is mostly rule over it (v20.4, K1: the last two rules, a prompt after the first). Wrapped and added
    lines are joined with newlines, their indent dropped."""
    if pane is None:
        return None
    lines = pane.split("\n")
    plain = [OTHER_ESCAPE.sub("", SGR.sub("", ln)) for ln in lines]
    rules = [i for i, ln in enumerate(plain) if ruled(ln)]
    if len(rules) < 2:
        return None
    top, bottom = rules[-2], rules[-1]
    inside = lines[top + 1:bottom]
    if not inside:
        return None
    first = _text(_cells(inside[0]))
    head = first.lstrip()
    if not head.startswith(PROMPTS):
        return None
    rows = [head[1:]] + [_text(_cells(ln)) for ln in inside[1:]]
    rows = [r.replace("\xa0", " ").strip() for r in rows]
    while rows and not rows[-1]:
        rows.pop()
    return "\n".join(rows)


def norm(text):
    return " ".join((text or "").split())


def digest(text):
    return hashlib.sha256(norm(text).encode("utf-8")).hexdigest()[:16]


def pasted(found):
    """A paste the box collapsed (`[Pasted text #N]`): its words cannot be read back."""
    return norm(found).startswith("[Pasted text")


def holds(found, text):
    """Whether the box still holds this line: its words in the box, or a paste the box collapsed."""
    b = norm(found)
    if not b:
        return False
    return norm(text) in b or "[Pasted text" in b


def typing(tmux, session):
    """Whether a client is attached to the session and was active in the last TYPING_SECONDS."""
    try:
        r = subprocess.run([tmux, "list-clients", "-t", session, "-F", "#{client_activity}"], capture_output=True,
                           text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    now = time.time()
    for ln in (r.stdout or "").split():
        try:
            if now - int(ln) < TYPING_SECONDS:
                return True
        except ValueError:
            continue
    return False


def wait(seconds):
    if seconds > 0:
        time.sleep(seconds)


# ---------------------------------------------------------------- the kit's own lines

def kit_lines():
    """Every line the kit types into an agent's session, as templates: what `own()` reads as the kit's."""
    sys.path[:0] = [p for p in (BIN, os.path.join(KIT, "hooks")) if p not in sys.path]
    out = ["/clear", "/exit"]
    try:
        import theloop
        out += [v for k, v in vars(theloop).items() if k.endswith("_LINE") and isinstance(v, str)]
    except Exception:
        pass
    try:
        import fleetfresh
        out.append(fleetfresh.LINE)
    except Exception:
        pass
    out += ["New mail: %s", "%d letters waiting: %s", "%s letters waiting: %s"]
    return out


def _pattern(template):
    t = re.escape(norm(template))
    for spec in (r"%s", r"%d", r"%r"):
        t = t.replace(re.escape(spec), ".*?")
    return t


_OWN = None


def own(found):
    """Whether the box holds the kit's words only: one or more of its lines, run together."""
    global _OWN
    if _OWN is None:
        one = "(?:%s)" % "|".join(_pattern(t) for t in kit_lines())
        _OWN = re.compile(r"^%s(?: %s)*$" % (one, one), re.S)
    b = norm(found)
    return bool(b) and _OWN.match(b) is not None


# ---------------------------------------------------------------- one line

def line(tmux, target, session, text, pause=ENTER_PAUSE, tries=ENTER_TRIES, pending=None, blind=False,
         pending_pasted=False, enter_left=True, follow=False):
    """Type one line into a session's input box and read it back. -> (outcome, detail). pending: the hash of the
    kit's own line left in the box, which gets its Enter rather than being emptied. blind: a session the kit stops
    (factory-up's /exit), typed even with no box to read. The review of #53: pending_pasted: the kit's own line left
    there was seen collapsed (`[Pasted text #N]`), so such a box is the kit's; enter_left False: a line left in the box
    gets no Enter (a shut gate, a hold); follow: a one-shot sender's line is typed after a leftover that went in."""
    found = box(capture(tmux, target))
    if found is None and not blind:
        return UNREAD, NO_BOX
    if not blind and typing(tmux, session):       # the owner's own `factory down` types its /exit all the same
        return BUSY, "a client is attached and typing"
    if found:
        left = digest(found) == pending or bool(pending and pending_pasted and pasted(found))   # the review of #53
        if not own(found) and not left:
            return BUSY, "the box holds text that is not the kit's"
        same = digest(found) == digest(text) or (pasted(found) and left and pending == digest(text))
        if same:                                  # the line asked for, already there: its Enter is its typing
            got = enter(tmux, target, found, pause, tries)
            if got != SUBMITTED:
                return got, LEFT_HELD
            return SUBMITTED, "it was in the box already: sent with its Enter"
        if norm(found).startswith("/clear") and own(found) and not blind:   # the fourth round on #53: only the loop
            # puts a /clear right, whether or not the ledger names it (the fifth round); factory-up's /exit empties it
            # and goes in (the sixth round)
            return BUSY, "a /clear the kit typed waits in the box: the loop's next pass puts it right"
        if left and pasted(found) and not enter_left:    # ... and a paste is never emptied: it may be the owner's
            return BUSY, "a paste waits in the box: no Enter under a shut gate or a hold, and never emptied"
        if left and enter_left:
            got = enter(tmux, target, found, pause, tries)
            if got != SUBMITTED:
                return got, LEFT_HELD
            if not follow:
                WENT_IN[session] = pending if pasted(found) else digest(found)
                return WAITS, "the kit's earlier line went in now: this one waits for the next pass, never typed into " \
                          "the turn that line began"
        else:                                     # the third round on #53: a /clear left there, or anything left under
            # a shut gate or a hold, is emptied, never sent: the loop owes its clear, and owes its tells
            if not empty(tmux, target, pause):
                return BUSY, "the kit's own unsent text, which would not empty"
    if not blind and box(capture(tmux, target)) is None:    # v21.5: read again just before the keys: a digit in them
        return UNREAD, "its input box went out of sight before a word was typed (a prompt, perhaps)"    # would answer it
    _keys(tmux, target, ["-l", text])
    wait(pause)
    if not blind and look(tmux, target, pause) is None:    # v21.5: a subagent running behind the prompt may have asked a
        return UNREAD, OUT_OF_SIGHT               # permission since, and an Enter would answer it: none is pressed
    got = enter(tmux, target, text, pause, tries)
    if got == UNREAD and blind:
        return SUBMITTED, "typed with no box to read back"
    return got, ""


def look(tmux, target, pause, reads=4):
    """The box after a key: read again a few times while the screen shows none (a redraw, a command at work)."""
    for i in range(reads):
        found = box(capture(tmux, target))
        if found is not None or i == reads - 1:
            return found
        wait(max(pause, 0.2))
    return None


def enter(tmux, target, text, pause, tries):
    for _ in range(tries):
        _keys(tmux, target, ["Enter"])
        wait(pause)
        found = look(tmux, target, pause)
        if found is None:
            return UNREAD
        if not holds(found, text):
            return SUBMITTED
    return HELD


def empty(tmux, target, pause):
    """Ctrl+U until the box is empty (EMPTY_TRIES at most). -> True when it is."""
    for _ in range(EMPTY_TRIES):
        _keys(tmux, target, ["C-u"])
        wait(min(pause, 0.3))
        found = box(capture(tmux, target))
        if found == "":
            return True
        if found is None:
            return False
    return False


def key(tmux, target, name):
    """One named key (Escape), as factory-up stops a session."""
    return _keys(tmux, target, [name])


def shell(tmux, target, text):
    """A command line into a shell (factory-up starts the CLI from the pane's shell, through its launch file): there is
    no box to read back. Keep it short: a terminal hands over at most 4,095 characters of a line (v21.8, K1)."""
    _keys(tmux, target, ["-l", text])
    wait(0.2)
    return _keys(tmux, target, ["Enter"])


# ---------------------------------------------------------------- an agent's session

def ledger_path(config, stem):
    return os.path.join(config.at_root(config.layout["tools_dir"]), "typist", stem + ".json")


def read_ledger(config, stem):
    try:
        with open(ledger_path(config, stem), encoding="utf-8") as h:
            data = json.load(h)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_ledger(config, stem, data):
    path = ledger_path(config, stem)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as h:
            json.dump(data, h, sort_keys=True)
        os.replace(path + ".tmp", path)
    except OSError:
        pass


def unsent(config, stem):
    """The line not seen to go in: {kind, since, hash, outcome, named}, or None."""
    return read_ledger(config, stem).get("unsent")


def send(config, stem, text, kind="line", now=None, enter_left=None, follow=False, lane=None):
    """One line into an agent's session, through the halt's door. -> (outcome, detail). A line that does not go in is
    kept in the ledger (its kind, since when, the hash of what the box holds, never its words) and named on Health
    past launcher.unsent_minutes; once named, the kit types into that session nothing more until its box is read empty
    or a line goes in. The review of #53: enter_left False gives a line left in the box no Enter (the loop, under a
    shut gate or a hold); follow: a one-shot sender (a poke, the handoff note's request), whose line has no next pass,
    is typed after a leftover that went in. v20.4 (K2): with no box to read, the line is typed once when the session's
    turn is over with nothing pending, and judged by the session's own sign that a turn started (`blind`); lane: the
    caller's reading of the agent's lane, else it is read here."""
    import halt
    if halt.door(config):
        return HALTED, "the factory is halted"
    now = time.time() if now is None else now
    s = settings(config)
    session = config.session(stem)
    if not running(session):
        return DOWN, "its session is not up"
    if not has_claude(session):                   # v21.8 (K2): a line typed there would be the shell's
        return DOWN, "claude does not run in its session"
    if enter_left is None:                        # the third round on #53: every caller, the gate's and the pace's
        enter_left = gate_open(config, now)
    led = read_ledger(config, stem)
    left = led.get("unsent") or None
    if left and left.get("named"):
        found = box(capture("tmux", session + ":"))
        if found and (digest(found) == left.get("hash") or (left.get("pasted") and pasted(found))):
            if typing("tmux", session):
                return BUSY, "its last line is still unsent (on Health): nothing more is typed into it"
            if norm(found).startswith("/clear") or (pasted(found) and not enter_left):   # the fourth round on #53
                return BUSY, "its last line is still unsent (on Health): the loop's next pass puts it right"
            if not enter_left:                    # emptied, never sent; the line is typed after
                if not empty("tmux", session + ":", s["pause"]):
                    return BUSY, "its last line is still unsent (on Health) and would not empty"
                led.pop("unsent", None)
                write_ledger(config, stem, led)
                found, left = "", None
        if left and found and (digest(found) == left.get("hash") or (left.get("pasted") and pasted(found))):
            got = enter("tmux", session + ":", found, s["pause"], 1)
            if got != SUBMITTED:
                return got, "its last line is still unsent (on Health): nothing more is typed into it"
            led.pop("unsent", None)
            led["typed"] = now
            write_ledger(config, stem, led)
            if not follow:                        # the review of #53: never typed into the turn that line began
                WENT_IN[session] = left.get("hash") if pasted(found) else digest(found)
                return WAITS, "its last line went in now: this one waits for the next pass"
            left = None
        elif found:
            return BUSY, "its last line is still unsent (on Health): nothing more is typed into it"
    outcome, detail = line("tmux", session + ":", session, text, s["pause"], s["tries"],
                           pending=(left or {}).get("hash"), pending_pasted=bool((left or {}).get("pasted")),
                           enter_left=enter_left, follow=follow)
    if outcome == UNREAD and detail == NO_BOX and s["blind"]:     # v20.4 (K2): judged by more than the drawing
        outcome, detail = blind(config, stem, session, text, lane, left, s, now)
    if outcome in (SUBMITTED, WAITS, DISPUTED):
        led["typed"] = now                        # v2.0.0 (part 2, K2): no session is started again on a line that has just gone in
    if outcome in (SUBMITTED, WAITS):
        led.pop("unsent", None)
    elif outcome == BUSY and left:                # the fifth round on #53: turned away by what is left there, the
        pass                                      # ledger keeps that line's own entry, its clock running
    elif outcome in (HELD, BUSY, UNREAD, UNSEEN, DISPUTED):
        same = left and left.get("kind") == kind and left.get("outcome") == outcome
        entry = {"kind": kind, "outcome": outcome, "since": left["since"] if same else now,
                 "hash": (left or {}).get("hash"), "pasted": bool((left or {}).get("pasted")),
                 "named": bool(same and left.get("named"))}
        if outcome in (UNSEEN, DISPUTED):         # v20.4 (K2): the kit's own line may sit in a box it cannot read
            entry["blind"], entry["hash"] = True, digest(text)
        if outcome == DISPUTED:
            entry["disputed"] = detail
        if detail == OUT_OF_SIGHT:                # v21.5: the kit's line waits in that box; a paste seen there later may
            entry["hash"], entry["pasted"] = digest(text), False     # be the owner's, so it is never taken for the kit's
        if detail == OUT_OF_SIGHT or (outcome == UNREAD and (left or {}).get("blind")):
            entry["blind"] = True                 # v21.5: emptied before a line is typed with no box to read, whenever
        if outcome == HELD:                       # the review of #53: the ledger names what the box holds now
            found = box(capture("tmux", session + ":"))
            if found and pasted(found):           # the kit's own line, collapsed: kept as the kit's
                entry["pasted"] = True
                if detail != LEFT_HELD:
                    entry["hash"] = digest(text)
            elif found:
                entry["hash"], entry["pasted"] = digest(found), False
            elif detail != LEFT_HELD:
                entry["hash"] = digest(text)
        led["unsent"] = entry
    write_ledger(config, stem, led)
    name_unsent(config, stem, now)
    if outcome == DISPUTED:                       # v20.4 (K2): said at once, naming which said what
        name_disputed(config, stem, kind, detail, now)
    return outcome, detail


WORDS = {                                          # v20.4 (K3): what the owner's poke is answered with
    SUBMITTED: "sent: it went in",
    WAITS: "not sent: the kit's earlier line went in just now, and this one would have run into its turn",
    HELD: "not sent: it was typed and still sits in the input box after every Enter",
    BUSY: "not sent: someone's text is in the input box, or someone is typing there",
    UNREAD: "not sent: the kit cannot read the session's input box",
    UNSEEN: "not counted sent: it was typed with no input box to read, and no turn started after it",
    DISPUTED: "not counted sent: what the kit could see disagrees",
    DOWN: "not sent: the session is not up",
    HALTED: "not sent: the factory is halted",
}


def plain(outcome, detail=""):
    """A send's outcome in plain words, with its reason: for the owner, never a code."""
    words = WORDS.get(outcome, "not sent: %s" % outcome)
    if outcome == SUBMITTED and "turn started" not in (detail or ""):
        return words                              # the box read back: nothing more to say
    return words + (" (%s)" % detail if detail else "")


# ---------------------------------------------------------------- v20.4 (K2): no box, the session's own sign

_BLIND_TYPED = {}                                  # stem -> when a line was typed with no box: once a pass
BLIND_PASS_SECONDS = 50                            # a caller with no pass of its own (a poke): once in this long


def new_pass():
    """The loop's pass begins: each agent may take one line typed with no box again."""
    _BLIND_TYPED.clear()


def at_prompt(config, stem):
    """Whether a permission prompt waits in the agent's session (record.py's <tools_dir>/watch/at-prompt.json)."""
    path = os.path.join(config.at_root(config.layout["tools_dir"]), "watch", "at-prompt.json")
    try:
        with open(path, encoding="utf-8") as h:
            data = json.load(h)
        return isinstance(data, dict) and stem in data
    except (OSError, ValueError):
        return False


def read_lane(config, stem, now):
    """The agent's lane as the loop reads it (the monitor's, else its pane's), or None."""
    try:
        sys.path[:0] = [p for p in (BIN,) if p not in sys.path]
        import theloop
        return theloop.read_lanes(config, now).get(stem)
    except Exception:
        return None


def turn_state(config, stem, now, lane=None):
    """-> "over" (its turn ended, no subagent running, nothing pending), "question" (a permission prompt or a question
    waits: an Enter would answer it), "working", or None (no lane: the kit cannot tell)."""
    lane = read_lane(config, stem, now) if lane is None else lane
    if at_prompt(config, stem) or (lane or {}).get("state") == "waiting":
        return "question"
    if not lane or lane.get("state") is None:
        return None
    import fleetwatch
    return "over" if fleetwatch.turn_over(lane) else "working"


def _stamp(config, stem, suffix):
    try:
        sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "drain_inbox"),) if p not in sys.path]
        import drain_settings
        return os.path.getmtime(os.path.join(drain_settings.state_dir(config.drain["state_dir"]), stem + suffix))
    except Exception:
        return None


def turn_started(config, stem, since, lane=None):
    """The second evidence (v20.4, K2), none of it from the drawing: since `since`, a hook stamped a tool call or a
    permission prompt (`.turn-worked`, record.py), the end of a turn (`.turn-ended`, the Stop hook) or a new session
    (`.session-started`, after /clear); or the monitor's lane left idle or made a call. -> what said so, or None."""
    for suffix, what in ((".turn-worked", "a tool call stamped by its hook"), (".turn-ended", "its turn's end "
                         "stamped by the Stop hook"), (".session-started", "a new session stamped by its hook")):
        t = _stamp(config, stem, suffix)
        if t is not None and t >= since - 1:
            return what
    try:
        import fleetwatch
        now_lane = (fleetwatch.fresh().read_lanes(config, time.time()) or {}).get(stem) or {}
    except Exception:
        now_lane = {}
    if now_lane.get("state") in ("working", "waiting") and (lane or {}).get("state") == "idle":
        return "the monitor's lane, which reads %s" % now_lane["state"]
    if (now_lane.get("last_call") or 0) >= since:
        return "the monitor's lane, which shows a call since"
    return None


def blind(config, stem, session, text, lane, left, s, now):
    """v20.4 (K2): no box can be found. The session's turn over with nothing pending: the line is typed as v20.3 types
    it (text, the pause, Enter alone), once, and judged by turn_started within launcher.turn_seen_seconds. Working, or
    a question, a prompt or a dialog waiting, or a turn the kit cannot read: nothing is typed (an Enter into a dialog
    would answer it). Never typed twice in one pass. -> (outcome, detail)."""
    target = session + ":"
    state = turn_state(config, stem, now, lane)
    if state != "over":
        return UNREAD, NO_BOX + ", and " + {"working": "its turn runs", "question": "a question or a prompt waits",
                                            None: "the kit reads no lane for it"}[state] + ": nothing typed"
    t = _BLIND_TYPED.get(stem)
    if t is not None and time.time() - t < BLIND_PASS_SECONDS:
        return UNREAD, NO_BOX + ": a line was typed with no box this pass already"
    if typing("tmux", session):
        return BUSY, "a client is attached and typing"
    _BLIND_TYPED[stem] = time.time()
    if left and left.get("blind"):              # the kit's own earlier line may sit there, unread: emptied first
        for _ in range(EMPTY_TRIES):
            _keys("tmux", target, ["C-u"])
            wait(min(s["pause"], 0.3))
    t0 = time.time()
    _keys("tmux", target, ["-l", text])
    wait(s["pause"])
    _keys("tmux", target, ["Enter"])
    bound = s["turn_seen"]
    if os.environ.get("FACTORY_TEST_TYPIST_PAUSE") and bound:
        bound = min(bound, 3.0)                   # the suites' stand-in stamps at once
    end = time.monotonic() + bound
    said = turn_started(config, stem, t0, lane)
    while not said and time.monotonic() < end:
        time.sleep(0.25)
        said = turn_started(config, stem, t0, lane)
    after = box(capture("tmux", target))
    if said:
        if after is not None and holds(after, text):
            return DISPUTED, "the box still holds the line, and %s says a turn started" % said
        return SUBMITTED, "no box to read: %s says a turn started after it" % said
    if after == "":
        return DISPUTED, "the box reads empty, and no sign of a turn within %d s (no hook stamp, no lane)" % bound
    return UNSEEN, "typed with no box to read, and no turn started within %d s: not told; tried again next pass" % bound


def name_disputed(config, stem, kind, detail, now):
    """Two pieces of evidence that disagree: the line is not told, and Health says which said what, at once."""
    try:
        import floor
        u = unsent(config, stem) or {}
        floor.find(config, stem, "a %s line the kit typed into %s's session is not counted told: %s; look at the "
                   "session (tmux attach -t %s)" % (kind, stem, detail, config.session(stem)), now,
                   cause={"kind": "unsent", "agent": stem, "since": u.get("since")})
    except Exception:
        pass


def gate_open(config, now):
    """Whether a line left in a box may get its Enter: the usage gate open and no pace hold (fleetwatch's). Unknown:
    no (fails closed: the leftover is emptied, and the line asked for is typed)."""
    try:
        import fleetwatch
        return not (fleetwatch.gate_is_shut(config, now) or fleetwatch.pace_holds(config, now))
    except Exception:
        return False


def name_unsent(config, stem, now):
    """Past launcher.unsent_minutes, the unsent line is a red finding on Health, kept while it stays unsent."""
    led = read_ledger(config, stem)
    u = led.get("unsent")
    if not u or u.get("named"):
        return False
    import halt
    if halt.elapsed(config, u["since"], now) < settings(config)["unsent"] * 60:
        return False
    try:
        import floor
        floor.find(config, stem, "a %s line the kit typed into %s's session has not gone in for over %d min (%s): "
                   "the kit types into it nothing more until its input box is read empty or that line goes in; look "
                   "at the session (tmux attach -t %s)" % (u.get("kind"), stem, settings(config)["unsent"],
                                                          u.get("outcome"), config.session(stem)), now,
                   cause={"kind": "unsent", "agent": stem, "since": u["since"]})
    except Exception:
        pass
    u["named"] = True
    write_ledger(config, stem, led)
    return True


def settle(config, stem, now=None, enter_ok=True):
    """The start of a pass, and the install's catch-up: a box holding the kit's own text is put right. The one line
    the ledger names, or one kit line alone, gets its Enter; anything else of the kit's (`/clear` run together with
    the line after it) is emptied, and the caller owes that agent a clear. Someone's own text is left. -> (what,
    detail): "sent" (detail: the hash of what went in), "emptied", "left" or "" (nothing to do)."""
    import halt
    if halt.door(config):
        return "", "halted"
    now = time.time() if now is None else now
    session = config.session(stem)
    if not running(session):
        return "", "down"
    if not has_claude(session):                   # v21.8: a claude stopped with Ctrl-Z: Health names it, as any with no box
        return "", "no box"
    found = box(capture("tmux", session + ":"))
    led = read_ledger(config, stem)
    u = led.get("unsent") or {}
    if not found:
        if found == "" and u:
            led.pop("unsent", None)               # read empty: whatever was held went in or was taken out
            write_ledger(config, stem, led)
        return "", "empty" if found == "" else "no box"
    if typing("tmux", session) or not (own(found) or digest(found) == u.get("hash") or (u.get("pasted") and pasted(found))):
        return "left", "not the kit's text, or someone typing"
    pause = settings(config)["pause"]
    if not norm(found).startswith("/clear"):     # sent whole: one line, or lines a session reads as one message; any
        # /clear is emptied and owed, so the loop clears it and knows (the second round on #53); with enter_ok False
        # (a shut gate, a hold, a turn running) nothing gets an Enter, but a /clear is still emptied (the fifth round)
        if not enter_ok:
            return "left", "no Enter now: a shut gate, a hold or a turn running"
        if enter("tmux", session + ":", found, pause, settings(config)["tries"]) == SUBMITTED:
            led.pop("unsent", None)
            write_ledger(config, stem, led)
            return "sent", u.get("hash") if pasted(found) else digest(found)     # v21.5: a paste by the line it hides
        return "left", "the kit's own line would not go in"
    if empty("tmux", session + ":", pause):
        led.pop("unsent", None)
        write_ledger(config, stem, led)
        return "emptied", "the kit's own lines run together, emptied"
    return "left", "the kit's own lines would not empty"


def running(session):
    try:
        return subprocess.run(["tmux", "has-session", "-t", "=" + session], capture_output=True,
                              timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def has_claude(session):
    """v21.8 (K2): False when the session is known to hold no Claude Code process, or a stopped one (bin/agentup.py): a
    line typed there would be the shell's."""
    import agentup
    return not agentup.without({session}, stopped=True)


# ---------------------------------------------------------------- the new session after /clear

def session_stamp(config, stem):
    """Where record.py stamps a session's start (the SessionStart hook, any source)."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "drain_inbox"),) if p not in sys.path]
    import drain_settings
    return os.path.join(drain_settings.state_dir(config.drain["state_dir"]), stem + ".session-started")


def stamped(config, stem):
    """When the session's SessionStart hook last ran, or None."""
    try:
        return os.path.getmtime(session_stamp(config, stem))
    except (OSError, Exception):
        return None


def started_since(config, stem, since):
    at = stamped(config, stem)
    return at is not None and at >= since - 1


def new_session(config, stem, since, bound=None):
    """Whether the session's SessionStart hook has run since `since`, waited for up to launcher.clear_seen_seconds."""
    bound = settings(config)["clear_seen"] if bound is None else bound
    if os.environ.get("FACTORY_TEST_TYPIST_PAUSE") and bound:
        bound = min(bound, 1.0)                   # the suites' stand-in tmux stamps the new session at once
    end = time.monotonic() + bound
    while True:
        if started_since(config, stem, since):
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(0.25)


# ---------------------------------------------------------------- the command line (factory-up)

def main(argv):
    """typist.py line TARGET TEXT | key TARGET NAME | shell TARGET TEXT, for factory-up: `line` reads the box back
    (typed blind when there is none: a session being stopped), `shell` types into the pane's shell."""
    if len(argv) != 3 or argv[0] not in ("line", "key", "shell"):
        print("usage: typist.py line|key|shell TARGET TEXT", file=sys.stderr)
        return 2
    what, target, text = argv
    if what == "key":
        return 0 if key("tmux", target, text) else 1
    if what == "shell":
        return 0 if shell("tmux", target, text) else 1
    outcome, _ = line("tmux", target, target.split(":")[0].lstrip("="), text, pause=0.5, tries=2, blind=True)
    return 0 if outcome == SUBMITTED else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
