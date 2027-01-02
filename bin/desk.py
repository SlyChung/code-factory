"""desk.py -- v2.0.0 (part 5, K2 and K4): the front desk, what goes out of the factory and what comes in. Standard library only.

Out. Every turn of the watcher's compares what waits on the owner (questions, gaps, run requests, documents held) and what
has finished with what was said of it. Something new is worded by the desk, an agent of type `desk` the kit starts for that
and stops after: its two forms below write its words here, and the kit adds the rest from the board (what it holds up, the
choices, the asker's default, where to answer; the phase's figures) and hands it to bin/tracker.py. A figure that is not
the board's is refused, and so is a text outgoing.refusal names. With no desk, no tracker, or no words after
desk.wait_minutes, the kit's own words go. A notice comes down when its item leaves the list, however it was settled.

In. A tracker's pass lists the deliveries (look, below), fetches each document whole and records its digest. The owner's
goes to the vault as a letter and a folder with the document in it, byte for byte; anyone else's is held until he says so.
The vault says it has it, or what is wrong with its form, and the task is closed or goes back. No document, and no word of
one, is shown to the desk.

    factory desk jobs                                         what waits to be worded, with the board's facts
    factory desk notice <name> --title "<t>" --text "<w>"     the desk's words for one
    factory desk progress --text "<one line>"                 ... for the line of progress
    factory desk idle                                         the desk's end
    factory desk took <d1> [--order <letter>]                 the vault: it has the document, and the change order it is
    factory desk refuse <d1> --why "<what is wrong>"          the vault: its form cannot be used
    factory desk accept|decline <d1> <mark>                   the owner: a document held, by the mark the notice shows

The record is <tools_dir>/tracker/desk.json, in the folder no agent reads.
"""
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import re
import secrets
import sys
import time

BIN = os.path.dirname(os.path.realpath(__file__))
for _p in (BIN, os.path.join(os.path.dirname(BIN), "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import halt  # noqa: E402
import names as naming  # noqa: E402
import tracker  # noqa: E402

TITLE_MAX, WORDS_MAX = 100, 120          # characters of a notice's title, words of its text
LINE_MAX = 60                            # words of a line of progress
SHOWN = 1500                             # characters of an item's own text that go out
CUT = "\u2026 (cut here: the rest is where you answer it)"
WHY_MAX = 1000                           # ... and of what the vault says of a document it sends back, which stands nowhere else
AGAIN = 15 * 60                          # seconds before the desk is started again after a session that left work
KEPT = 30 * 86400                        # a delivery over is remembered this long after it left the tracker's list
SILENT = 3                               # looks at which one document gets no answer before it is told as unread
UNHEARD = 7 * 86400                      # the vault's words on a document whose task is gone stand this long in a notice
READ = 15 * 60                           # and go before that with the next document of his, posted this long after them
CLOSES = 5                               # a task the tracker will not close is his after this many
YES, NO = "Deliver it to the vault", "Do not deliver it"
DOCUMENT = "document.md"
FIGURE_RE = re.compile(r"\d+(?:[.,:]\d+)*")


class Refused(Exception):
    """Nothing was written; the text says why."""


# ---------------------------------------------------------------- the record
#
# {"items": {key: {digest, raised, said: {title, text, by}, posted}}, "told": {goals, phases, tasks, libraries, day}, "line": {key, raised},
#  "session": {since}, "idle": when, "left": when, "deliveries": {id: ...}, "n": the last delivery's number}

def path(config):
    return os.path.join(tracker.folder(config), "desk.json")


def read(config):
    try:
        with open(path(config), encoding="utf-8") as h:
            got = json.load(h)
    except FileNotFoundError:
        got = {}
    if not isinstance(got, dict):
        raise ValueError("%s is not the desk's record" % path(config))
    for name in ("items", "deliveries"):
        got.setdefault(name, {})
    return got


@contextlib.contextmanager
def record(config):
    """The record, read and written back under a lock. The tracker's own lock may be taken inside it, never around it."""
    os.makedirs(tracker.folder(config), mode=0o700, exist_ok=True)
    with open(path(config) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        got = read(config)
        before = json.dumps(got, sort_keys=True)
        yield got
        if json.dumps(got, sort_keys=True) != before:
            tracker._save(path(config), got)


def name_of(config):
    """The desk's name, for a letter filed for it: the factory's desk, or `desk` where it has none."""
    return getattr(config, "desk_stem", None) or "desk"


# ---------------------------------------------------------------- what waits on the owner

def _item(key, kind, name, what, plain=False, **more):
    """plain: said in the kit's own words at once, never shown to the desk."""
    what = (what or "").strip()
    short = re.sub(r"(?<=\s)\S+\Z", "", what[:SHOWN + 1]).rstrip()[:SHOWN]           # no word is cut in two: half a secret reads as none
    out = {"key": key, "kind": kind, "name": name, "what": what if len(what) <= SHOWN else short + CUT, "why": None, "holds": [], "default": None,
           "choices": [], "by": None, "where": None, "note": None, "mark": None, "plain": plain, "uncut": what if len(what) > SHOWN else None}
    out.update(more)
    return out


def _dashboard(config):
    """Whether he can answer on the factory's dashboard: it is served, and its answers are on."""
    return bool(config.monitor.get("enabled", True) and config.monitor.get("handled", True))


def _asked(config, rows):
    out, dash = [], _dashboard(config)
    for r in rows:
        at = ("in Mail on the factory's dashboard" if dash else "with a reply to its letter in your factory mailbox") if r.get("letter") else (
            "on the factory's dashboard: Board, under To answer" if dash else
            "in your own terminal: factory board %s %s \"<your answer>\"" % (
                "gap answer" if r["kind"] == "gap" else "answer", r["id"]) if r["kind"] != "vault" else "with a letter to the vault")
        goal = r["holds"][0] if r["kind"] == "vault" and r["holds"] else None      # two goals may each have a note of one title
        twice = goal and len([x for x in rows if x["kind"] == "vault" and x["id"] == r["id"]]) > 1
        name = "%s (%s)" % (r["id"], goal) if twice else r["id"]
        out.append(_item("%s %s" % (r["kind"], "%s/%s" % (goal, r["id"]) if goal else r["id"]), r["kind"], name, r["text"], why=r["why"], holds=r["holds"],
                         default=r["default"], choices=r["choices"], by=r["by"], where=at))
    return out


def _runs(config):
    import fleetruns
    import runnumbers
    import standing
    out = []
    for e in fleetruns.entries(config):
        if e["running"] or e["problem"] is not None or standing.runs_itself(config, e["path"]):      # his word on the last is in already
            continue
        name = runnumbers.label(e["number"]) if e.get("number") else e["id"]
        out.append(_item("run " + e["id"], "run", name, e["purpose"], by=e["from"], note=e["held"] and "It runs %s." % e["held"],
                         holds=[x for x in [e["task"]] if x and not x.endswith(".md")], where="in your own terminal: factory runs"))
    return out


def _stopped(config):
    """v2.0.0 (part 3): the orders their merge stopped, for what its scan found or for coming back too often: his alone to free."""
    import board
    out = []
    for o in board.load(config.vault_dir).orders.values() if board.exists(config.vault_dir) else ():
        if o.get("status") == "stuck" and o.get("stuck_by") in ("scan", "merge"):
            why = o.get("stuck") or ""              # a suite's own reason names folders of this machine, and no such text goes out: the board has it
            why = why if o["stuck_by"] == "scan" else "%s. `factory board show %s` says what stopped it" % (why.split(";")[0], o["id"])
            out.append(_item("stopped " + o["id"], "stopped", o["id"], "This order is confirmed and stays out of the product: %s" % why, plain=True,
                             holds=[o["task"]] if o.get("task") else [], title="An order was not merged",
                             where="in your own terminal, once that is settled: factory board free %s" % o["id"]))
    return out


def _held_documents(config, got, inside=False):
    """inside: for the factory's own dashboard. Else a title or a name that may not go out is left out, and the rest goes."""
    import outgoing

    def fits(d, text):
        """Not known just now changes no words: as it was the last time it was known, and left out where it never was."""
        if inside:
            return True
        why, was = outgoing.refusal(config, text), d.get("fits") or {}
        if isinstance(why, outgoing.Unread):
            return was.get(text, False)
        d["fits"] = {k: v for k, v in was.items() if k in (d["title"], d["by"], "")}
        d["fits"][text] = not why
        return not why
    told = {did: d for did, d in got["deliveries"].items() if d["state"] in ("held", "unread", "unclosed") or d["state"] == "refused" and not d.get("said")}
    new = [(d, text) for did, d in got["deliveries"].items() if did not in told and d["state"] not in ("closed", "gone", "declined", "replaced")
           for text in (d["title"] or "", d["by"]) if text is not None and text not in (d.get("fits") or {})]      # judged once before there is anything to tell
    if not tracker._delivers(config):
        return []
    with outgoing.one_look():
        for d, text in new:
            fits(d, text)
        return [i for did, d in told.items() for i in _held(config, did, d, fits)]


def _held(config, did, d, fits):
    """What the owner is told of one delivery -> [the item]."""
    out = []
    about = "\"%s\"" % (_short(d["title"]) or "no title") if fits(d, d["title"] or "") else "A document whose title stays in the factory"
    if not d["by"]:
        about += ", from someone your tracker does not name"
    elif fits(d, d["by"]):
        about += ", posted by %s" % _short(d["by"])
    else:
        about += ", posted by you" if d["state"] != "held" and d.get("own") else ", posted by someone (the task says who)"
    if d["state"] == "held" and d["by"]:      # a name may look like the owner's and not be it
        about += ", a name that is not in tracker.owners"
    if d["state"] == "held":
        out.append(_item("delivery " + did, "delivery", did, "%s, waits%s. It goes to the vault as a request of yours for the spec "
                         "only if you say so." % (about, ", changed since you were asked" if d.get("changed") else ""), plain=True,
                         mark=d["mark"], choices=[YES, NO], where="%sin your own terminal: factory desk accept %s %s (or decline)" % (
                             "on the factory's dashboard, or " if _dashboard(config) else "", did, d["mark"]), title="A document for the vault waits for your word"))
    elif d["state"] == "unread" and d.get("unheard"):
        out.append(_item("delivery " + did, "delivery", did, "%s, was delivered, but its letter was taken out of the vault's mailbox unread, "
                         "and the kit's own copy is gone too. Post it again, and it is delivered." % about, plain=True,
                         where="on a task of its own: the one it came on is off the tracker's list", title="A document did not reach the vault"))
    elif d["state"] == "unread":
        out.append(_item("delivery " + did, "delivery", did, "%s, could not be taken whole: %s. It was not delivered; the kit "
                         "looks at it again." % (about, d.get("why")), plain=True, where="on the task itself",
                         title="A document for the vault cannot be read"))
    elif d["state"] == "refused" and not d.get("said"):
        out.append(_item("delivery " + did, "delivery", did, "%s, went to the vault, which cannot use its form: %s" % (about, d["words"]),
                         plain=True, where="on a task of its own, changed: the one it came on is off the tracker's list" if d.get("unheard") else
                         "on the task itself: change the document there, and it is delivered again",
                         title="The vault sent a document back"))
    elif d["state"] == "unclosed":
        out.append(_item("delivery " + did, "delivery", did, "%s, is with the vault, and your tracker does not close its task: %s" % (
            about, d.get("why")), plain=True, where="on the task itself: it is yours to close", title="A delivered document's task is still open"))
    return out


def items(config, got, broke=None):
    """What waits on the owner now: {key: item}. broke: a list that takes (the kinds, the failure) of each source that could
    not be read, so that the others are still said; without one, a failure is raised."""
    import owneranswers
    out = {}
    for kinds, read_ in ((("question", "gap"), lambda: _asked(config, owneranswers.on_board(config, letters=True))),
                         (("vault",), lambda: _asked(config, owneranswers.in_vault(config, his=True))),
                         (("run",), lambda: _runs(config)), (("stopped",), lambda: _stopped(config)), (("delivery",), lambda: _held_documents(config, got))):
        try:
            out.update({i["key"]: i for i in read_()})
        except Exception as problem:
            if broke is None:
                raise
            broke.append((kinds, problem))
    return out


def digest(item):
    """What the words are about: what it holds and where it is answered are the kit's own lines, and change with no new words."""
    return hashlib.sha256(json.dumps([item[k] for k in ("what", "why", "default", "choices", "by", "mark")]).encode()).hexdigest()[:16]


KINDS = {"question": "a question", "gap": "a gap in the spec", "vault": "a question of the vault's", "run": "a run request", "stopped": "an order that was not merged"}


def draft(item):
    """The kit's own words: {title, text}."""
    first = re.sub(r"\s+", " ", item["what"])
    title = item.get("title") or "%s: %s" % (KINDS[item["kind"]].capitalize(), first)
    text = item["what"] if item["plain"] else "%s%s asks: %s%s" % (
        KINDS[item["kind"]].capitalize(), " from " + item["by"] if item["by"] else "", item["what"], "\n\nWhy: " + item["why"] if item["why"] else "")
    if item["kind"] == "run":
        text = "A run request%s waits: %s" % (" from " + item["by"] if item["by"] else "", item["what"])
        text += " (%s)" % item["why"] if item["why"] else ""
    return {"title": title if len(title) <= TITLE_MAX else title[:TITLE_MAX - 1].rstrip() + "\u2026", "text": text}


def whole(item, said):
    """The notice as it goes out: the words, then the kit's own lines from the board."""
    lines = [said["text"].strip(), ""]
    if item["holds"]:
        lines.append("Holds up: %s." % ", ".join(item["holds"]))
    if item["note"]:
        lines.append(item["note"])
    if item["choices"]:
        lines.append("Choices: %s." % "; ".join("%s%s" % (c, " (the asker's default)" if c == item["default"] else "")
                                                for c in item["choices"]))
    lines.append("Answer: %s." % item["where"] if item["choices"] or item["kind"] != "delivery" else "Where: %s." % item["where"])
    return "%s \u00b7 %s" % (item["name"], said["title"].strip()), "\n".join(lines)


def facts(item):
    """What the desk is shown of an item, line by line."""
    out = ["what: " + item["what"]]
    out += ["%s: %s" % (k, item[k]) for k in ("why", "by", "default") if item[k]]
    out += ["choices: " + " | ".join(item["choices"])] if item["choices"] else []
    return out + (["holds up: " + ", ".join(item["holds"])] if item["holds"] else [])


# ---------------------------------------------------------------- progress

def _title(item):
    import board
    head = next((l for l in board.body_lines(item) if l.startswith("# ")), None)
    said = head[2:].strip() if head else ""
    return said[len(item["id"]):].lstrip(" \u00b7") or item["id"] if said.startswith(item["id"]) else said or item["id"]


def _undone(rec, got):
    """What is open again is told of once more when it ends: taken off what the last lines told."""
    ids, now = standing(rec, {})["ids"], rec.known().now
    for told in (got.get("told"), (got.get("before") or {}).get("told")):
        for k in ("goals", "phases", "tasks") if told else ():
            told[k] = [x for x in told.get(k) or [] if (x if k == "phases" else now(x)) in ids[k]]


def _news(config):
    """The libraries new to the project's list (part 2): [(a name for each, what the owner is told of it)]."""
    import versions
    return [("%s %s" % (n["order"], n["library"]), "%s v%s (asked for by %s: %s)" % (           # v: a bare 4.10.0.84 reads as a host's address
        n["library"], n["version"], n.get("by") or "the owner", (_one_line(n.get("why")) or "no reason given").rstrip(" .")))
            for n in versions.news(config) if all(isinstance(n.get(k), str) for k in ("order", "library", "version"))]


def standing(rec, told, news=()):
    """The board's own figures: {goals finished, phases closed, tasks done since they were last told, under way, next, the
    open phases}, each a name with its title; and the libraries new since then."""
    import board
    import closing
    s, now = closing.of(rec), rec.known().now
    told = dict(told, **{k: [now(x) for x in told[k]] for k in ("goals", "tasks") if k in told})      # one renamed is the same one
    ids = lambda d: sorted(d, key=naming.sort_key)  # noqa: E731
    away = {t for t, item in rec.tasks.items() if item.get("left")}      # dropped, merged or moved: not finished, not to do
    done = [t for t in ids(rec.tasks) if s.done(t) and t not in away]
    over = [g for g in ids(rec.goals) if (rec.goals[g].get("front") or {}).get("state") in ("ready for review", "accomplished")]
    shut = [p for p in sorted(rec.phases) if rec.phases[p].get("closed")]
    live = [p for p in sorted(rec.phases) if closing.is_live(rec.phases[p])]
    begun = {o.get("task") for o in rec.orders.values() if closing.under_way(rec, o) or o.get("status") in ("done", "stuck")}
    away |= {t for t in rec.tasks if t not in done and board.aside(rec, t)}
    working = [t for t in ids(rec.tasks) if t in begun and t not in done and t not in away]      # one held on his answer too
    here = [t for p in live for t in s.tasks(str(rec.phases[p].get("number"))) if t not in away]

    def rank(t):
        try:
            return float((rec.tasks[t].get("front") or {}).get("rank"))
        except (TypeError, ValueError):
            return float("inf")
    after = sorted([t for t in here if t not in done and t not in working], key=lambda t: (rank(t), naming.sort_key(t)))
    phases = []
    for p in live:
        n = str(rec.phases[p].get("number"))
        tasks = [t for t in s.tasks(n) if t not in away]
        goals = [g for g in rec.goals if str((rec.goals[g].get("front") or {}).get("phase") or "") == n]
        phases.append("phase %s: %d of %d tasks done, %d of %d goals finished" % (
            n, len([t for t in tasks if t in done]), len(tasks), len([g for g in goals if g in over]), len(goals)))
    named = lambda kind, some: ["%s (%s)" % (_title(kind[i]), i) for i in some]  # noqa: E731
    signed = lambda g: "" if rec.goals[g]["front"]["state"] == "accomplished" else ", which waits for your sign-off"  # noqa: E731
    return {"ids": {"goals": over, "phases": shut, "tasks": done, "libraries": [k for k, _ in news]},
            "libraries": [what for k, what in news if k not in told.get("libraries", [k for k, _ in news])],
            "goals": ["%s%s" % (n, signed(g)) for g, n in zip([g for g in over if g not in told.get("goals", over)], named(
                rec.goals, [g for g in over if g not in told.get("goals", over)]))],
            "closed": ["phase %s" % rec.phases[p].get("number") for p in shut if p not in told.get("phases", shut)],
            "done": named(rec.tasks, [t for t in done if t not in told.get("tasks", done)]),
            "under way": named(rec.tasks, working), "next": named(rec.tasks, after[:3]), "phases": phases}


def _few(some, most=5):
    return "; ".join(some[:most]) + (" and %d more" % (len(some) - most) if len(some) > most else "")


def progress_facts(now_):
    rows = (("goals finished", now_["goals"]), ("phases closed", now_["closed"]), ("tasks finished since the last line", now_["done"]),
            ("under way", now_["under way"]), ("next", now_["next"]), ("the phase", now_["phases"]))
    return ["%s: %s" % (k, _few(v) or "none") for k, v in rows] + ["new library, which the kit adds to the line: " + v for v in now_["libraries"]]


def figures(now_):
    return "; ".join(now_["phases"])


def progress_draft(now_):
    ended = now_["closed"] + now_["goals"] + now_["done"]
    return " ".join("%s: %s." % (k, _few(v)) for k, v in (("Finished", ended), ("Under way", now_["under way"]), ("Next", now_["next"]))
                    if v) or ("" if now_["libraries"] else "Nothing has moved since the last line.")


def progress_line(now_, said):
    """The words, then the kit's own: each library new to the project, whole and none left out, and the figures."""
    said = " ".join([re.sub(r"\s+", " ", said).strip()] + ["New library: %s." % v for v in now_["libraries"]]).strip()
    tail = figures(now_)
    return "%s (%s)" % (said, tail) if tail else said


def _local(config, now):
    return datetime.datetime.fromtimestamp(now, tracker.zone(config))


def _line_due(config, got, now_, now):
    """Whether a line of progress is wanted, and its key: one a day from desk.day_line, and one when a goal or a phase
    ends. The first look tells nothing of what was over already."""
    told, at = got.get("told"), _local(config, now)
    day, hour = at.strftime("%Y-%m-%d"), config.desk["day_line"]
    if told is None:
        got["told"] = dict(now_["ids"], day=day if hour and at.strftime("%H:%M") >= hour else None)
        return None
    if now_["goals"] or now_["closed"]:
        return "moved %d %s" % (told.get("n") or 0, hashlib.sha256(json.dumps([now_["goals"], now_["closed"]]).encode()).hexdigest()[:12])
    if hour and at.strftime("%H:%M") >= hour and told.get("day") != day:
        return "day " + day
    before = (got.get("line") or {}).get("key") or ""      # one still waiting for its words at midnight goes out yet
    return before if hour and before.startswith("day ") and before != "day " + (told.get("day") or "") else None


# ---------------------------------------------------------------- the desk's words, taken

def fault(config, words, known, title=None, most=WORDS_MAX):
    """Why these words do not go out, or None. known: the facts they are of."""
    import outgoing
    text = "%s\n%s" % (title, words) if title is not None else words
    if not words.strip() or title is not None and not title.strip():
        return "the words are empty"
    if title is not None and ("\n" in title or len(title) > TITLE_MAX):
        return "a title is one line of at most %d characters" % TITLE_MAX
    if len(words.split()) > most:
        return "%d words, and at most %d go out" % (len(words.split()), most)
    mine = set(FIGURE_RE.findall("\n".join(known)))
    other = sorted(set(FIGURE_RE.findall(text)) - mine)
    if other:
        return "%s is no figure of the board's: say only what the facts say" % ", ".join(other)
    why = outgoing.refusal(config, text)
    return "it holds %s, which stays in the factory" % why if why else None


def notice(config, name, title, words, now):
    """The desk's words for one item that waits. Raises Refused."""
    with record(config) as got:
        found = [i for i in items(config, got, []).values() if name in (i["name"], i["key"])]
        if not found:
            raise Refused("%s waits on the owner no more: there is nothing to say" % name)
        item = found[0]
        if item["plain"]:
            raise Refused("%s is said in the kit's own words" % name)
        why = fault(config, words, facts(item) + [item["name"]], title)
        if why:
            raise Refused("not taken: " + why)
        entry = got["items"].get(item["key"]) or {}
        if entry.get("shown") != digest(item):
            raise Refused("%s is not what you were shown, or was not shown to you: factory desk jobs shows it as it is now" % name)
        entry.update(digest=digest(item), said={"title": title.strip(), "text": words.strip(), "by": name_of(config)})
        if _past(config, entry["raised"], "settle_minutes", now):      # one that has not settled yet: the pass puts it up
            _post(config, entry, item, now)


def progress(config, words, now):
    """The desk's line of progress. Raises Refused."""
    with record(config) as got:
        line = got.get("line")
        if not line:
            raise Refused("no line of progress is wanted now")
        now_ = line.get("shown")                  # what it read: more may have finished since, for the next line to tell
        if not now_:
            raise Refused("more has moved, or it was not shown to you: factory desk jobs shows the board as it is now")
        if line.get("base") != _base(config, got):      # what it told of again has gone out meanwhile
            raise Refused("the line before this one is out now: factory desk jobs shows what is left to tell")
        why = fault(config, words, progress_facts(now_), most=LINE_MAX)
        if why:
            raise Refused("not taken: " + why)
        if not _say(config, got, now_, words, now):
            raise Refused("the line before this one is being posted: send it again in a minute")


def _asks(is_, said):
    return tracker.digest({"title": is_, "text": json.dumps(said, sort_keys=True)})


def _post(config, entry, item, now):
    title, text = whole(item, entry["said"])
    uncut = item["uncut"] if entry["said"].get("by") == "kit" else None      # the desk's words are read as they stand
    said = tracker.digest({"title": title, "text": "%s\n%s" % (text, uncut) if uncut else text})
    if entry.get("posted") != said or not tracker.has(config, item["key"]):       # its record may have been begun anew
        asks = _asks(digest(item), entry["said"])
        tracker.want_notice(config, item["key"], title, text, now, same=entry.get("asks") == asks,              # same: the kit's own lines alone
                            uncut=uncut)
        entry.update(posted=said, asks=asks)


def _base(config, got):
    """What had been told when the last line that reached the tracker was written: one still waiting gives way to the next,
    which then tells what it told."""
    before = got.get("before")
    return before["told"] if before and not tracker.progress_sent(config, before["key"]) else got.get("told") or {}


def _say(config, got, now_, words, now):
    """-> whether the line is taken: not while the last one is being posted."""
    before = {"key": got["line"]["key"], "told": {k: _base(config, got).get(k) or [] for k in ("goals", "phases", "tasks", "libraries")}}
    if not tracker.want_progress(config, got["line"]["key"], progress_line(now_, words), now):
        return False
    got["before"] = before
    day = got["told"].get("day")
    at = _local(config, now)
    if config.desk["day_line"] and at.strftime("%H:%M") >= config.desk["day_line"]:
        day = at.strftime("%Y-%m-%d")            # it is the day's too
    got["told"] = dict(now_["ids"], day=day, n=(got["told"].get("n") or 0) + 1)
    got.pop("line")
    return True


# ---------------------------------------------------------------- the watcher's pass

def _by_letter(config, got):
    """The vault's words on a document it sent back, where the tracker brings no documents any more: in his next letter."""
    out = []
    for did, d in got["deliveries"].items() if not tracker._delivers(config) else ():
        if d["state"] == "refusing" or d["state"] == "refused" and not d.get("said"):
            tracker.tell(config, "## The vault sent a document back\n\n%s: \"%s\" went to the vault, which cannot use its form: %s\n\nThe tracker brings no "
                         "documents now, so this is not on its task." % (did, _short(d["title"]) or "no title", d["words"]))
            d.pop("unheard", None)
            d.update(state="refused", said=True)
            out.append(("desk", "%s: sent back, by letter" % did))
    return out


def staffed(config):
    """Whether a desk words what goes out: there is one, the kit starts agents, and a tracker is there to post it on."""
    return bool(getattr(config, "desk_stem", None) in config.on_demand() and tracker.is_set(config))


def outstanding(config, got, unread=()):
    """What waits for the desk's words, so no document: [(key, since)]; unread: kinds that cannot be read just now, so not
    worded either."""
    out = [(k, e["raised"]) for k, e in got["items"].items() if not e.get("said") and k.split(" ")[0] not in unread + ("delivery", "stopped")]
    return out + ([("progress", got["line"]["raised"])] if got.get("line") and not {"question", "progress"} & set(unread) else [])


def _past(config, since, name, now):
    return halt.elapsed(config, since, now) >= config.desk[name] * 60


def _of(item):
    return [item["uncut"] or item["what"], item["why"], item["default"], item["choices"], item["by"], item["mark"]]


def _moves(config, entry, item):
    """{a goal's or a task's former name: the one it has}, where these alone tell an item from what is kept of it; else None."""
    import board
    import names as naming
    was = entry.get("of")
    if not was:
        return None
    known, said = board.names_now(config.vault_dir), json.dumps(was, ensure_ascii=False)
    moves = {f: g for f, g in known.goals.items() if f != g}
    moves.update((n, known.get("tasks", n)) for n in naming.in_text(said) if naming.TASK_RE.fullmatch(n) and known.get("tasks", n) not in (None, n))
    return moves if moves and board._renamed_in(was, moves) == _of(item) else None


def _entry(config, got, key, item, now):
    """What is kept of one item, begun again when it asks something else; a goal or a task named anew in it is no such thing."""
    import board
    entry, is_ = got["items"].setdefault(key, {"raised": now}), digest(item)
    if entry.get("digest") != is_:
        moves = _moves(config, entry, item) if entry.get("digest") else None
        if moves:
            if entry.get("shown") == entry["digest"]:
                entry["shown"] = is_
            if entry.get("said"):
                entry["said"] = dict(draft(item), by="kit") if entry["said"].get("by") == "kit" else board._renamed_in(entry["said"], moves)
            if entry.get("asks"):
                entry["asks"] = _asks(is_, entry["said"]) if entry.get("said") else None
            entry["digest"] = is_
        else:
            entry.pop("shown", None)
            entry.pop("said", None)               # the notice up stays until the new words are there
            entry.update(digest=is_, raised=now)
    entry["of"] = _of(item)
    return entry


def keep_up(config, now, broke=None, shut=lambda: False):
    """What is said of each item brought up to what waits now; what has waited too long for the desk said by the kit, and at once
    while the gate (shut) lets none start and none is up."""
    import board
    mine = not staffed(config)
    late = lambda t: mine or _past(config, t, "wait_minutes", now) or alone  # noqa: E731
    out, broke = [], [] if broke is None else broke
    alone = not mine and not read(config).get("session") and shut()
    with record(config) as got:
        out += _by_letter(config, got)
        here = items(config, got, broke)
        unread = {kind for kinds, _ in broke for kind in kinds}       # what was up of these stays as it is
        for key in [k for k in got["items"] if k not in here and k.startswith("vault ")]:       # its goal has another name, or a goal took it: the same note
            new = next((k for k, i in here.items() if k not in got["items"] and i["kind"] == "vault" and k[6:].split("/", 1)[-1] == key[6:].split("/", 1)[-1]
                        and (digest(i) == got["items"][key].get("digest") or _moves(config, got["items"][key], i))), None)
            if new:
                moved = tracker.renamed(config, key, new, now)
                got["items"][new] = got["items"].pop(key)
                if not moved:
                    got["items"][new].pop("posted", None)      # put up again, in the same words
        for key in [k for k in got["items"] if k not in here and k.split(" ")[0] not in unread]:
            tracker.settled(config, key, now)     # before it is forgotten here: said again, it changes nothing
            del got["items"][key]
            out.append(("desk", "%s: settled" % key))
        for key, item in here.items():
            try:
                entry = _entry(config, got, key, item, now)
                settled = _past(config, entry["raised"], "settle_minutes", now)
                if not entry.get("said") and settled and (item["plain"] or late(entry["raised"])):
                    entry["said"] = dict(draft(item), by="kit")
                    out.append(("desk", "%s: said in the kit's own words" % key))
                if entry.get("said") and (settled or entry.get("posted")):
                    _post(config, entry, item, now)
            except Exception as problem:          # what is wrong with one keeps no other back
                broke.append((("item",), problem))
        if board.exists(config.vault_dir) and tracker.is_set(config) and "question" not in unread:
            try:
                out += _line(config, got, late, now)
            except Exception as problem:          # the notices above are kept whatever is wrong with the line
                broke.append((("progress",), problem))
    return out


def _line(config, got, late, now):
    """The line of progress brought up to now, and said when the desk has not for too long."""
    import board
    rec = board.load(config.vault_dir)
    _undone(rec, got)
    now_ = standing(rec, got.get("told") or {}, _news(config))
    key = _line_due(config, got, now_, now)
    if key is None:
        got.pop("line", None)
    elif (got.get("line") or {}).get("key") != key:
        got["line"] = {"key": key, "raised": (got.get("line") or {}).get("raised", now)}
    if not got.get("line") or not late(got["line"]["raised"]):
        return []
    now_ = standing(board.load(config.vault_dir), _base(config, got), _news(config))
    if not _say(config, got, now_, progress_draft(now_), now):
        return []
    return [("desk", "the line of progress said in the kit's own words")]


def prompt(config):
    return ("The kit started you for one job: word what waits to go to the owner. Run `factory desk jobs`, write each one's "
            "words with the command it names, then `factory desk jobs` again until nothing waits, then `factory desk idle`.")


def _end(name):
    import agentup
    import subprocess
    if agentup.states().get(name) == agentup.OTHER:
        return                                    # a program of the owner's there now
    subprocess.run(["tmux", "kill-session", "-t", "=" + name], capture_output=True, timeout=20)


def desk_pass(config, now, **with_):
    """The watcher's, every turn: one source that cannot be read is Health's, once the rest is seen to."""
    broke = []
    out = _pass(config, now, broke, **with_)
    if broke:
        raise broke[0][1]
    return out


def _pass(config, now, broke, running=None, start=None, stop=None, gate_shut=None, end=_end, holds=None, starts=True):
    """The watcher's, every turn, gated or not (the gate holds the desk's session, never a notice). starts: whether a session may
    be started now; one that is up is ended all the same. -> [(who, a line)]"""
    import fleetwatch
    gate_shut = gate_shut or (lambda: fleetwatch.starts_held(config, now))
    out, stem = keep_up(config, now, broke, gate_shut), getattr(config, "desk_stem", None)
    none = stem is None or stem not in config.on_demand()
    mine = (read(config).get("session") or {}).get("name")
    if mine and (none or mine != config.session(stem)):           # taken out, named anew or off the floor while it was up: by its name
        end(mine)
        with record(config) as r:
            r.pop("session", None)
        out.append(("desk", "stopped: factory.toml gives the kit no desk to run now" if none else
                    "stopped: factory.toml names the desk's session %s now" % config.session(stem)))
    if none:
        return out
    import agentup
    import floor
    holds = holds or (lambda s: floor.session_holds(config, s))
    running = running or (lambda s: fleetwatch.fresh().is_running(config, s) or holds(s) in (agentup.CLAUDE, agentup.STOPPED))
    start = start or (lambda s, first: floor.session_start(config, s, first))
    stop = stop or (lambda s: floor.session_stop(config, s))
    got = read(config)
    cur, waits = got.get("session"), outstanding(config, got, tuple(kind for kinds, _ in broke for kind in kinds))
    if cur:
        up, since = running(stem), cur["since"]
        idle = (got.get("idle") or 0) >= since
        over = halt.elapsed(config, since, now) >= config.desk["session_minutes"] * 60
        young = not idle and halt.elapsed(config, since, now) < 120
        if not idle and not over if up else young or not cur.get("missed"):
            missed = not up and not young         # one look that did not find it is no end of it: the next one says
            if missed != bool(cur.get("missed")):
                with record(config) as r:
                    r["session"] = dict(cur, missed=missed)
            return out
        if up or holds(stem) == agentup.IDLE:     # the empty shell of one that went down too; never a program of the owner's
            stop(stem)
        with record(config) as r:
            r.pop("session", None)
            # it left something that was there when it began, or that it was shown; what came as it ended is the next one's
            r["left"] = now if any(t <= since or (got["line"] if k == "progress" else got["items"][k]).get("shown") for k, t in waits) else 0
        return out + [(stem, "stopped: %s" % ("done" if idle else "its time was over" if up else "its session went down"))]
    if not waits or not tracker.is_set(config):
        return out
    if max(halt.elapsed(config, t, now) for _, t in waits) < config.desk["settle_minutes"] * 60 or (
            got.get("left") and halt.elapsed(config, got["left"], now) < AGAIN) or not starts or gate_shut() or running(stem):
        return out                                # running, and not for a job: a session of the owner's own
    with record(config) as r:                     # before it is up: a watcher that ends meanwhile leaves none that nobody stops
        r["session"] = {"since": now, "name": config.session(stem)}
        r.pop("left", None)
    why = start(stem, prompt(config))
    if why:
        with record(config) as r:
            r.pop("session", None)
            r["left"] = now
    return out + [(stem, "not started: %s" % why if why else "started for %d thing%s to say" % (len(waits), "" if len(waits) == 1 else "s"))]


# ---------------------------------------------------------------- K4: the documents delivered

def _his(config, by):
    """Whether the tracker's name for who posted is one of the owner's, letter for letter."""
    return bool(by) and by in config.tracker["owners"]


def _doc_path(config, did):
    return os.path.join(tracker.folder(config), "documents", did)


def _put(at, data):
    os.makedirs(os.path.dirname(at), mode=0o700, exist_ok=True)
    with open(at, "wb") as h:
        h.write(data)
        h.flush()
        os.fsync(h.fileno())


def look(config, session, clock):
    """The tracker's pass: the deliveries as they are now, each brought one step on. -> [(who, a line)]. Raises tracker.Trouble
    when the tracker does not answer; what one delivery alone is refused is kept on it."""
    rows = [row for row in tracker.deliveries(config, session) if not tracker.is_own(config, row)]       # a wide list has the kit's notices too
    now, out, here, broke = clock(), [], tracker.place(config), None
    with record(config) as got:
        if got.setdefault("place", here) != here:       # another tracker: none of the old one's ids means anything
            got["place"] = here
            for d in got["deliveries"].values():
                d.update(ref=None, moved=True)
        for row in rows:
            ref = str(row["id"])
            did = next((k for k, d in got["deliveries"].items() if d["ref"] == ref), None)
            if did is None:
                got["n"] = got.get("n", 0) + 1
                did = "d%d" % got["n"]
                got["deliveries"][did] = {"ref": ref, "id": row["id"], "state": "new", "seen": now}
            d = got["deliveries"][did]
            d["at"] = now
            d.pop("over", None)
            if d.pop("unheard", None):            # its task is back: the vault's words go on it, or it is fetched again
                d["state"] = "refusing" if d["state"] == "refused" else "new"
            if d["state"] == "gone":              # it is back: what was decided of that text stands
                d["state"] = d.pop("prior", None) or "new"
            elif d["state"] == "closed" and d.pop("off", None):
                if d.get("prior"):                # it was only off the list: its close, or the vault's words, are still owed
                    d["state"] = d.pop("prior")
                else:
                    d["again"] = True             # opened again: another text is another delivery
            elif d["state"] == "closed" and not d.get("again"):
                d["still"] = (d.get("still") or 0) + 1       # a list may lag behind a close, but not for long: opened
                if d["still"] >= SILENT:                     # again between two looks
                    d.update(again=True, still=None)
            if d["state"] == "new":
                d.update(title=_one_line(row["title"]), by=_one_line(row["by"]), own=_his(config, row["by"]))      # by the name as it came: a space more is another's
        there = {str(row["id"]): row for row in rows}

        def old(d):                               # from when it was over, not from when its task was last there
            due = now - d.setdefault("over", now) > KEPT
            return due and not (d.get("package") and not d.get("order") and _stood(d) in THE_VAULTS)       # an order from it may come yet
        for did, d in list(got["deliveries"].items()):
            if d["ref"] in there:
                continue
            if d["state"] == "refusing" or d["state"] == "refused" and not d.get("said") and not d.get("unheard"):
                d.update(state="refused", unheard=now)      # no task to put the vault's words on: a notice brings them
            if d.get("redo") and d["state"] == "deliver":
                continue                          # sent once, unread, and here whole: it is sent again
            if d.get("redo") and d["state"] in ("new", "accepted", "unread") and not d.get("unheard"):
                d.update(state="unread", unheard=now)       # and it is nowhere to be had: a notice says so
                d.pop("prior", None)
            if d.get("unheard"):                  # it stands till he posts another document, or a week
                later = any(o.get("filed") and not o.get("let_in") and o["seen"] > d["unheard"] + READ for o in got["deliveries"].values())
                if not later and now - d["unheard"] <= UNHEARD:
                    continue
                d.pop("unheard")
                d["said"] = True
            if d["ref"] is None and d["state"] == "unclosed":       # the task he would close is not on this tracker
                d["state"] = "taken"
            if d["ref"] is None and d["state"] in WITH_VAULT + ("replaced",):       # of another tracker's: kept, for the task may be here too
                if d["state"] != "filed" and old(d):
                    del got["deliveries"][did]
                continue
            if d["state"] in ("taken", "unclosed"):       # its close landed, or he closed it
                d.update(state="closed", off=True, prior=d["state"] if d["state"] != "unclosed" and not d.get("sent") else None)
            elif d["state"] in ("closed", "declined"):
                d["off"] = True
                d.pop("again", None)
            elif d["state"] not in ("filed", "filing", "gone"):       # he took it off the tracker before it was delivered
                d.update(state="gone", prior=d.get("prior") if d["state"] == "unread" else d["state"] if d["state"] != "deliver" else
                         "accepted" if d.get("let_in") else None)
            if d["state"] in ("closed", "gone", "declined") and old(d):
                del got["deliveries"][did]
        todo = [did for did, d in got["deliveries"].items() if d["ref"] in there or d["state"] in ("filing", "filed") or d["state"] == "deliver" and d.get("redo")]       # its letter is the vault's, whatever became of its task
        for did, d in got["deliveries"].items():
            if d["state"] in ("closed", "gone", "declined", "replaced"):
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(_doc_path(config, did))
        todo.sort(key=lambda did: got["deliveries"][did].get("tried") or 0)     # a pass cut short begins the next with the rest
    for did in todo:
        if tracker._halted(config):               # the owner's halt, while this pass was under way
            break
        with record(config) as got:
            got["deliveries"][did]["tried"] = clock()
        try:
            line = _step(config, session, did, there.get(read(config)["deliveries"][did]["ref"]), clock)
        except tracker.Trouble as why:
            if tracker._is_down(why):
                raise
            line = "not known yet: %s" % why
        except Exception as fault_:                # the kit's own with this one: no other waits on it
            broke = type(fault_).__name__
            line = "the kit failed on it (%s)" % broke
        if line:
            out.append(("desk", "%s: %s" % (did, line)))
    if broke:
        raise RuntimeError(broke)                 # on Health, the rest seen to
    return out


THE_VAULTS = ("filed", "taken", "unclosed", "closed")            # one it has: an order written from it is the owner's
WITH_VAULT = ("filed", "taken", "unclosed", "refusing", "refused")


def _again(config, did, data, moved=True):
    """Whether what is on a new task is a text the kit knows. One the vault sent back is sent back again, on whatever task, with
    the same words; moved=False: that alone, for another text on a task. After a change of tracker, one the vault was sent, or
    he declined or let in, is that delivery, under its new id."""
    was = lambda d: d["prior"] if d["state"] in ("closed", "gone", "unread") and d.get("prior") else (  # noqa: E731
        "refused" if d["state"] == "replaced" and d["stood"] == "refused" else d["state"])
    with record(config) as got:
        new, lines = got["deliveries"][did], _lines(got)
        same = [d for d in got["deliveries"].values() if d is not new and _same_text(d, data, lines)]
        back = [d for d in same if was(d) in ("refused", "refusing") and d.get("words")]
        if back:
            for k in ("prior", "why", "silent", "mute", "tries", "sent", "again", "said", "let_in", "mark", "held", "changed", "order"):
                new.pop(k, None)
            new.update(state="refusing", digest=hashlib.sha256(data).hexdigest(), words=back[0]["words"])
            new["bare"], new["lined"] = _bare(data, lines)
            for d in back:
                if d["ref"] is None or d["state"] in ("closed", "gone") or d.get("unheard"):      # its own task is no more: told here
                    d.pop("unheard", None)
                    d["said"] = True
            return True
        if not moved:
            return False
        his = lambda d, *said: was(d) in said and (d["by"], d["title"]) == (new["by"], new["title"])  # noqa: E731    (his word was on that)
        mine = [d for d in same if d["ref"] is None and d.get("moved") and (new.get("own") or not d.get("own") and d["by"] == new["by"]) and (      # never the owner's for a stranger's task
            was(d) in WITH_VAULT + ("filing", "closed") or his(d, "accepted", "declined")) or d["state"] == "gone" and his(d, "accepted")]
        if not mine:
            return False
        old = min(mine, key=lambda d: (d["by"] != new["by"], d["title"] != new["title"], was(d) not in WITH_VAULT))     # the task's own, then one under way
        old["state"] = was(old)
        for k in ("prior", "off", "stood", "moved"):
            old.pop(k, None)
        if old["state"] == "closed":
            old["again"] = True                   # its task is open: another text there is another delivery
        got["deliveries"].pop(did)
        old.update(ref=new["ref"], id=new["id"], at=new["at"], silent=0, mute=0, tries=0)
        if old["state"] == "unclosed":
            old["state"] = "taken"
        return True


def _another(config, did, was, stood):
    """Another text on a task whose text the vault was sent is a delivery of its own: a change order names the text it was
    written from, and each text has one. -> its name, or None: this one was changed meanwhile."""
    with record(config) as got:
        d = got["deliveries"].get(did)
        if d is None or d["state"] != was:
            return None
        got["n"] = got.get("n", 0) + 1
        new = "d%d" % got["n"]
        got["deliveries"][new] = {"ref": d["ref"], "id": d["id"], "state": "new", "seen": d["at"], "at": d["at"], "after": did,
                                  "title": d.get("title"), "by": d.get("by"), "own": d.get("own"), "lines": list(d.get("lines") or ())}      # they are on the task yet
        for k in ("prior", "off", "again", "why", "silent", "mute", "tries", "sent", "unheard"):
            d.pop(k, None)
        d.update(ref=None, state="replaced", stood=stood)
        return new


def _stood(d):
    """Where a delivery stood with the vault, whatever has become of its task since."""
    return d["stood"] if d["state"] == "replaced" else d.get("prior") or "new" if d["state"] in ("unread", "gone") else d["state"]


def _lines(got):
    """Every line the kit put on a task."""
    return {line for d in got["deliveries"].values() for line in d.get("lines") or ()}


def _bare(data, lines):
    """What a text says, whatever its spaces, without the kit's own lines, and whether one is there: a tracker may write a
    comment into the text it is about, and that is no edit. -> (its digest, whether)"""
    words, found = b" ".join(data.split()), False
    for line in sorted(lines, key=len, reverse=True):              # one may begin as another does
        said = b" ".join(line.encode("utf-8").split())
        if said in words:
            words, found = b" ".join(words.replace(said, b" ").split()), True
    return hashlib.sha256(words).hexdigest(), found


def _blank(data, lines):
    """Whether a task holds no text of anybody's: nothing, or the kit's own lines alone."""
    return _bare(data, lines)[0] == hashlib.sha256(b"").hexdigest()


def _saying(config, did, was, line):
    """A line about to be put on a delivery's task: kept first, for it may be there though no answer comes. -> whether to."""
    with record(config) as got:
        d = got["deliveries"].get(did)
        if d is None or d["state"] != was:
            return False
        if line not in d.setdefault("lines", []):
            d["lines"].append(line)
        return True


def _same_text(d, data, lines):
    """Whether what is fetched is the text of a delivery; spaces count, unless a line of the kit's is or was in it."""
    if hashlib.sha256(data).hexdigest() == d.get("digest"):
        return True
    bare, found = _bare(data, lines)
    return bool(d.get("bare")) and (found or d["lined"]) and bare == d["bare"]


def forget(config):
    """`factory tracker afresh`: another account at the same address, where an id is another task's."""
    if os.path.exists(path(config)):
        with record(config) as got:
            got["place"] = "another"


def _one_line(text):
    import letterfile
    return letterfile.one_line(text, len(text)) if text else None


def _short(text):
    """A title or a name as it is shown; it is kept, and read for secrets, whole."""
    return text[:160] if text else None


def _now(config, did, was, **new):
    """One delivery changed, if it is still as this step found it. -> whether it was."""
    with record(config) as got:
        d = got["deliveries"].get(did)
        if d is None or d["state"] != was:
            return False
        for k, v in new.items():
            if v is None and k not in ("by", "title"):      # not known is something to say
                d.pop(k, None)
            else:
                d[k] = v
        return True


def _step(config, session, did, row, clock):
    d = read(config)["deliveries"][did]
    state = d["state"]
    was = d.get("prior") if state == "unread" else state
    if state in ("new", "held", "accepted", "unread", "refused", "declined") or d.get("again"):
        try:
            data = tracker.fetch(config, session, d["id"])
            if was in ("new", None) and tracker.is_own(config, row, data):       # never judged yet, though it may have been unread
                _now(config, did, state, state="gone", prior=None, why=None, silent=None)
                return None
            if _blank(data, _lines(read(config))):
                raise tracker.Refused("it holds no document")
        except tracker.Trouble as why:
            if _theirs(why) or _silent(config, did, state, d, why):
                raise
            if was in ("refused", "closed", "declined"):       # it is over, until another text is there
                return None
            return "not taken: %s" % why if _now(config, did, state, state="unread", prior=was, why=d.get("why") if state == "unread" else str(why)) and state != "unread" else None
        lines = _lines(read(config))
        sha = d["digest"] if _same_text(d, data, lines) else hashlib.sha256(data).hexdigest()
        if (was == "new" or not d.get("package") and sha != d.get("digest")) and _again(config, did, data, was == "new"):
            return "known already, by its text"
        by, title = _one_line(row["by"]), _one_line(row["title"])      # who it is now: a task may have changed hands
        mine = _his(config, row["by"])
        asked = sha == d.get("digest") and (by, title) == (d.get("by"), d.get("title"))      # what he was asked about, and nothing else
        if sha == d.get("digest") and was in ("refused", "closed", "declined") or asked and was == "held" and not mine:       # read again, and no other text
            _now(config, did, state, state=was, prior=None, why=None, silent=None)
            return None
        if d.get("package"):
            new = _another(config, did, state, was)
            return new and _step(config, session, new, row, clock)
        yes = was == "accepted" and asked         # what he said yes to
        bare, lined = _bare(data, lines)
        _put(_doc_path(config, did), data)
        if not _now(config, did, state, state="deliver" if mine or yes else "held", digest=hashlib.sha256(data).hexdigest(), bare=bare, lined=lined, size=len(data), by=by, own=mine, title=title, why=None,
                    said=None, words=None, package=None, let_in=yes and not mine or None, prior=None, silent=None, mute=None, again=None, order=None, made=None, tries=None, sent=None,
                    held=None if mine or yes else clock(), mark=None if mine or yes else secrets.token_hex(4), changed=True if not mine and not yes and was in ("held", "accepted") else None):
            return None                           # he answered meanwhile: seen to at the next look
        if not (mine or yes):
            return "held: posted by %s" % (by or "no one the tracker names")
        state = "deliver"
    if tracker._halted(config):                   # a halt that came while it was fetched
        return None
    if state in ("deliver", "filing"):
        return _file(config, did, clock())
    if state == "filed":
        box = os.path.join(config.correspondence, config.mailbox(config.vault_stem))
        here, done = [os.path.lexists(os.path.join(f, d["package"] + ".md")) for f in (box, os.path.join(box, config.layout["handled"]))]
        if done:
            _now(config, did, "filed", state="taken", taken=clock(), away=None, unsaid=True)
            return "taken: the vault filed its letter"
        if here or not d.get("away"):             # in neither place at two looks: a way back took it out, or a hand
            _now(config, did, "filed", away=None if here else True)
            return None
        if not _now(config, did, "filed", state="deliver", away=None, redo=True):
            return None
        again = _file(config, did, clock())
        return again and "its letter was in the vault's mailbox no more, unread: %s" % again
    if state in ("taken", "unclosed"):            # he was told of the second, and it is still tried: a tracker comes back
        return _close(config, session, did, d)
    if state == "refusing":
        return _send_back(config, session, did, d)
    return None


def _file(config, did, now):
    """The letter to the vault with the document beside it, byte for byte; never twice, whenever this was stopped."""
    import mailnames
    d = read(config)["deliveries"][did]
    box = os.path.join(config.correspondence, config.mailbox(config.vault_stem))
    done = os.path.join(box, config.layout["handled"])
    if d["state"] == "filing" and any(os.path.lexists(os.path.join(f, d["package"] + ".md")) for f in (box, done)):
        _now(config, did, "filing", state="filed", redo=None)
        return "delivered to the vault"
    try:
        with open(_doc_path(config, did), "rb") as h:
            data = h.read()
    except OSError:
        data = b""
    if hashlib.sha256(data).hexdigest() != d["digest"]:            # the copy kept is not what was fetched: fetched again
        if d.get("let_in"):                       # his yes was to that text, and holds for it
            _now(config, did, d["state"], state="accepted", package=None)
        else:
            _now(config, did, d["state"], state="new", digest=None, bare=None, lined=None, package=None)
        return "not delivered: the copy kept is not the document that was fetched; it is fetched again"
    at = _local(config, now)
    base = mailnames.build(at.strftime("%Y-%m-%d"), name_of(config), "document-%s" % did)[:-3]
    name, n = base, 2
    if d["state"] == "filing":                    # stopped before the letter was there: the same package, made whole
        name = d["package"]
    used = d.get("used") or []                    # a letter taken out had its order: the loop makes none for that name again
    while d["state"] != "filing" and (name in used or any(os.path.lexists(os.path.join(f, name + end)) for f in (box, done) for end in ("", ".md"))):
        name, n = "%s-%d" % (base, n), n + 1
    if not _now(config, did, d["state"], state="filing", package=name, used=used if name in used else used + [name]):
        return None
    inside = os.path.join(box, name, DOCUMENT)
    _put(inside, data)
    with open(inside, "rb") as h:
        if hashlib.sha256(h.read()).hexdigest() != d["digest"]:
            _now(config, did, "filing", state="deliver")
            return "not delivered: the document did not read back whole"
    rel = "%s/%s/%s" % (os.path.basename(box), name, DOCUMENT)
    who = "posted by the owner (%s)" % _short(d["by"]) if not d.get("let_in") else "posted by %s, and let in by the owner" % (
        _short(d["by"]) or "someone the tracker does not name")
    zone = at.strftime("%z")
    text = "\n".join([
        "**From:** %s" % name_of(config), "**To:** %s" % config.vault_stem, "**Date:** %s" % (at.strftime("%Y-%m-%d %H:%M ") + zone[:3] + ":" + zone[3:]),
        "**Subject:** Document %s for the spec" % did, "**Asking for:** a vault update: the document in this package, made a change order",
        "**Delivery:** %s" % did, "",
        "What it is, by its title on the tracker: \"%s\"; %s." % (_short(d["title"]) or "no title", who) + (
            " It is %s, changed since that was delivered to you." % d["after"] if d.get("after") else ""), "",
        "The document: `%s`, %d bytes, sha256 `%s`. It is as it was posted: read it whole." % (rel, len(data), d["digest"]), "",
        "It is what the owner asks of the spec. Do with it what `method/change-orders.md` says under \"A delivered document\", then say "
        "`factory desk took %s --order <your change order>`, or `factory desk refuse %s --why \"<what is wrong with its form>\"`." % (did, did), ""])
    tmp = os.path.join(box, "." + name + ".desk")
    with open(tmp, "w", encoding="utf-8") as h:
        h.write(text)
    os.link(tmp, os.path.join(box, name + ".md"))                  # whole, and never over another
    os.unlink(tmp)
    _now(config, did, "filing", state="filed", filed=now, redo=None)
    return "delivered to the vault"


def is_delivery(config, letter):
    """Whether a letter in the vault's mailbox, by its path, is one of these: by the record, not by what it says."""
    name = os.path.basename(letter)[:-3]
    try:
        return any(d.get("package") == name for d in read(config)["deliveries"].values())
    except (OSError, ValueError):
        return False


def _plain(value):
    """A header's value as the kit's other readers take it: without the code marks some writers put round a name."""
    return (value or "").strip().strip("`").strip()


def owners_words(config, rel, delivery=None, sender=None):
    """Whether a change order is the owner's by a document delivered: it is the document itself (rel: its place in the mail
    folder), or the vault, by the letter's name and its From: (sender), wrote it from the one its `**Delivery:**` names, and
    no other was applied from that one."""
    import mailnames
    parts, delivery, sender = rel.split("/"), _plain(delivery), _plain(sender)
    try:
        all_ = _arrived(config, read(config))["deliveries"]
    except (OSError, ValueError):
        return False
    if len(parts) >= 3 and parts[-1] == DOCUMENT and parts[0] == config.mailbox(config.vault_stem):
        return any(d.get("package") == parts[-2] and d.get("order") in (None, DOCUMENT) and _stood(d) in THE_VAULTS and _same(
            os.path.join(config.correspondence, rel), d["digest"]) for d in all_.values())
    d, his = all_.get(delivery), {config.vault_stem.lower(), config.mailbox(config.vault_stem).lower()}
    return bool(d and d.get("package") and _stood(d) in THE_VAULTS and sender.lower() in his
                and (mailnames.parse(parts[-1]) or {}).get("sender") in his and d.get("order") in (None, parts[-1]))


def applied(config, rel, delivery):
    """The document itself, or the change order written from it, is in the spec: no other counts as the owner's by it."""
    parts = rel.split("/")
    with record(config) as got:
        for did, d in got["deliveries"].items():
            if d.get("package") == parts[-2] if parts[-1] == DOCUMENT and len(parts) > 2 else did == _plain(delivery):
                d["order"] = parts[-1]


def document_of(config, letter):
    """The text of the document a letter of these brings (its name in the vault's mailbox), or None."""
    try:
        if not any(d.get("package") == letter[:-3] and _stood(d) not in ("refusing", "refused") for d in read(config)["deliveries"].values()):
            return None                           # none of these, or one the vault sent back: it settles nothing
    except (OSError, ValueError):
        return None
    try:
        with open(os.path.join(config.correspondence, config.mailbox(config.vault_stem), letter[:-3], DOCUMENT),
                  encoding="utf-8", errors="replace") as h:
            return h.read()
    except OSError:
        return None


def _same(at, sha):
    try:
        with open(at, "rb") as h:
            return hashlib.sha256(h.read()).hexdigest() == sha
    except OSError:
        return False


def _delivery(got, did, *states):
    d = got["deliveries"].get(did)
    if d is None:
        raise Refused("%s is no delivery" % did)
    if d["state"] not in states:
        raise Refused("%s is not waiting for that: it is %s" % (did, WORDS.get(d["state"], d["state"])))
    return d


WORDS = {"new": "not read yet", "held": "held for the owner's word", "accepted": "let in, and goes to the vault at the next look",
         "deliver": "on its way to the vault", "filing": "on its way to the vault", "filed": "with the vault", "taken": "taken by the vault",
         "closed": "over", "unclosed": "taken by the vault", "refusing": "sent back by the vault", "refused": "sent back by the vault",
         "replaced": "changed since: its new text is a delivery of its own", "unread": "not taken: it could not be read whole", "gone": "off the tracker", "declined": "declined by the owner"}


HAS = ("filed", "taken", "unclosed", "closed", "refusing", "refused", "replaced")      # the states of one the vault was sent


def _arrived(config, got):
    """The record, with each letter that is in the vault's mailbox called so: a pass may have been stopped before it wrote it down,
    and the next waits for a tracker that answers."""
    box = os.path.join(config.correspondence, config.mailbox(config.vault_stem))
    for d in got["deliveries"].values():
        for folder in (box, os.path.join(box, config.layout["handled"])) if d["state"] == "filing" else ():
            with contextlib.suppress(OSError):
                d.update(filed=os.lstat(os.path.join(folder, d["package"] + ".md")).st_mtime, state="filed")
    return got


def _his_word(config, got, did):
    """A delivery the vault may say something of: one it has, or one whose letter it filed first with no word, until its
    task is closed."""
    _arrived(config, got)
    unsaid = (got["deliveries"].get(did) or {}).get("unsaid")
    return _delivery(got, did, "filed", *(("taken", "unclosed") if unsaid else ()))


def took(config, did, order, now):
    """The vault has it. order: the change order it wrote from it, unless the document is one itself."""
    import changeorder
    with record(config) as got:
        d = _his_word(config, got, did)
        made, known = None, d.get("order")        # the one the spec was changed by, where one was
        if known == DOCUMENT:
            known = "%s/%s/%s" % (config.mailbox(config.vault_stem), d["package"], DOCUMENT)
        if order or known:
            try:
                at, rel = changeorder.resolve(config, order or known)
                with open(at, encoding="utf-8", errors="replace") as h:
                    text = h.read()
            except (changeorder.Refused, OSError) as why:
                if order:
                    raise Refused(str(why))
                text = None                       # filed away since: said without its name
            if text is not None:
                if not changeorder.is_change_order(text):
                    raise Refused("%s is no change order (method/change-orders.md)" % (order or known))
                own = rel.split("/")[-2:] == [d["package"], DOCUMENT]
                if not own and _plain(changeorder.headers(text).get("delivery")) != did:
                    raise Refused("%s is not written from %s: its header **Delivery:** names %s" % (order, did, _plain(changeorder.headers(text).get("delivery")) or "none"))
                if d.get("order") and rel.split("/")[-1] != d["order"]:
                    raise Refused("the spec was changed from %s by %s, not by %s" % (did, d["order"], order))
                made = changeorder.headers(text).get("subject") or changeorder.called(rel)
        d.update(state="taken", made=made, taken=now)
        d.pop("unsaid", None)


def refuse(config, did, words, now):
    with record(config) as got:
        d = _his_word(config, got, did)
        if d.get("order"):
            raise Refused("the spec was changed from %s already, by %s: say factory desk took %s, and ask the owner what is left open" % (
                did, d["order"] if d["order"] != DOCUMENT else "the document itself", did))
        if not words.strip():
            raise Refused("say what is wrong with its form: --why \"<words>\"")
        if len(words.strip()) > WHY_MAX:
            raise Refused("%d characters, and the owner is shown at most %d: say each thing to put right in fewer" % (len(words.strip()), WHY_MAX))
        d.update(state="refusing", words=words.strip())
        for k in ("unsaid", "tries", "why", "silent", "mute"):
            d.pop(k, None)


def answer(config, did, yes, now, since=None, mark=None):
    """The owner's word on a document held, as he read it: since, when that text was held; mark, what its notice calls
    it, made afresh for each text, so that nobody can write another text for a yes to this one.
    Raises Refused."""
    if not tracker._delivers(config):
        raise Refused("factory.toml names no tracker that delivers documents now: put its tables back first")
    with record(config) as got:
        d = _delivery(got, did, "held")
        if since is None and mark is None:
            raise Refused("say which text of %s you read: its mark, or when it was held" % did)
        if since not in (None, d.get("held")) or mark is not None and mark != d["mark"]:
            raise Refused("%s is not the document you were asked about: it was changed since. Read it again, then answer" % did)
        d.update(state="accepted" if yes else "declined", answered=now)
        d.pop("changed", None)


def held(config):
    """The documents that wait for the owner's word, for his list on the dashboard. A record that cannot be read is Health's,
    and hides none of his other questions."""
    try:
        got = read(config)
    except (OSError, ValueError):
        return []
    return [dict(i, since=got["deliveries"][i["name"]].get("held"), mark=got["deliveries"][i["name"]]["mark"])
            for i in _held_documents(config, got, inside=True) if i["choices"]]


def _theirs(why):
    """Whether it is surely the tracker that does not work: it cannot be reached, or does not take the key. Any other
    trouble may be this one delivery's, so it is counted (_silent)."""
    return not isinstance(why, (tracker.Refused, tracker.Lost)) and tracker._is_down(why) and why.status in (None, 401)


def _silent(config, did, was, d, why, on="silent"):
    """No answer about this one, and not yet often enough in a row to be this one's fault and not the tracker's: counted,
    the reading of its text (silent) and what is said on its task (mute) each by itself."""
    if not (isinstance(why, tracker.Lost) or tracker._is_down(why)) or (d.get(on) or 0) >= SILENT - 1:
        return False
    d[on] = (d.get(on) or 0) + 1
    _now(config, did, was, **{on: d[on]})
    return True


def _close(config, session, did, d):
    import outgoing
    was = d["state"]
    try:
        there = tracker.fetch(config, session, d["id"])
    except tracker.Empty:
        there = b""                               # none there: what was delivered stands
    except tracker.Trouble as why:                # he may have changed it, and a closed task would hide that
        if _theirs(why) or _silent(config, did, was, d, why):
            raise
        why = "its text cannot be read again, and it may have changed since: %s" % why
        return why if was != "unclosed" and _now(config, did, was, state="unclosed", why=why) else None        # told once, in one wording
    else:
        if d.pop("silent", None):
            _now(config, did, was, silent=None)
    if not _blank(there, _lines(read(config))) and not _same_text(d, there, _lines(read(config))):      # what the vault has is not what is there now
        new = _another(config, did, was, "taken")
        return new and "changed since it was delivered: its new text is %s" % new
    if tracker._halted(config):
        return None
    line = "Delivered to the vault on %s." % tracker._when(config, d.get("filed") or d["taken"])
    more = line + (" It became the change order \"%s\"." % d["made"] if d.get("made") else " The vault has it.")
    line = line if outgoing.refusal(config, more) else more
    if not _saying(config, did, was, line):
        return None
    try:
        tracker.close(config, session, d["id"], line)
    except tracker.Trouble as why:
        if _theirs(why):
            raise
        if isinstance(why, tracker.Lost):
            _now(config, did, was, sent=True)      # it may be closed: the next list says
        if _silent(config, did, was, d, why, "mute"):
            raise
        if was == "unclosed":
            return None
        n = (d.get("tries") or 0) + 1
        _now(config, did, was, tries=n, why=str(why), state="unclosed" if n >= CLOSES else was)
        return "its task was not closed: %s" % why
    _now(config, did, was, state="closed", why=None)
    return "its task is closed"


def _send_back(config, session, did, d):
    import outgoing
    op, said = config.tracker.get("refuse"), False
    line = "The vault cannot use this document's form: %s" % d["words"]
    if op and not outgoing.refusal(config, line) and _saying(config, did, "refusing", line):
        try:
            tracker.ask(config, session, op, {"id": d["id"], "line": line})
            said = "line" in tracker.places(op["args"])       # one that sets a mark alone says none of the words
        except tracker.Trouble as why:
            if _theirs(why) or not isinstance(why, tracker.Lost) and _silent(config, did, "refusing", d, why, "mute"):
                raise
            # he is told by a notice instead; a comment that may be there is not sent twice
    _now(config, did, "refusing", state="refused", said=said or None)
    return "sent back with the vault's words"


# ---------------------------------------------------------------- the command

USAGE = ("usage: factory desk jobs | factory desk notice <name> --title \"<title>\" --text \"<words>\" | factory desk progress --text "
         "\"<one line>\" | factory desk idle | factory desk took <d1> [--order <change order>] | factory desk refuse <d1> --why "
         "\"<what is wrong>\" | factory desk accept|decline <d1> <its mark, as the notice "
         "gives it>")
MAY = {"desk": ("jobs", "notice", "progress", "idle"), "vault": ("jobs", "took", "refuse"), None: ("jobs", "accept", "decline")}


def show(config, now):
    """`factory desk jobs` run by the desk: what it is shown is kept, for its words are of that and of nothing newer."""
    import board
    with record(config) as got:
        broke = []
        for key, item in items(config, got, broke).items():
            if not item["plain"]:                 # one the watcher has not seen yet too: its words are taken as well
                _entry(config, got, key, item, now)["shown"] = digest(item)
        if got.get("line") and not any("question" in kinds for kinds, _ in broke):
            base = _base(config, got)
            with contextlib.suppress(Exception):          # said below, and the watcher's to report
                got["line"].update(shown=standing(board.load(config.vault_dir), base, _news(config)), base=base)
        return shown(config, got)


def _word(name):
    """A name as one word of a command, the way the charter has the desk quote."""
    return name if re.fullmatch(r"[\w.-]+", name, re.A) else "'%s'" % name.replace("'", "'\\''")


def shown(config, got):
    """What waits for words, with the facts and the command for each."""
    import board
    broke, out = [], []
    here = items(config, got, broke)
    for kinds, problem in broke:
        out += ["not read just now (%s): %s" % (type(problem).__name__, ", ".join(KINDS.get(k, "a document") for k in kinds)), ""]
    for key, item in here.items():
        if item["plain"] or (got["items"].get(key) or {}).get("said") and got["items"][key].get("digest") == digest(item):
            continue
        out += ["%s, %s" % (item["name"], KINDS[item["kind"]])] + ["  " + l.replace("\n", "\n    ") for l in facts(item)] + [
            "  say it: factory desk notice %s --title \"...\" --text \"...\"" % _word(item["name"]), ""]
    if got.get("line") and not any("question" in kinds for kinds, _ in broke):
        try:
            now_ = got["line"].get("shown") or standing(board.load(config.vault_dir), got["told"], _news(config))
            out += ["the line of progress"] + ["  " + l for l in progress_facts(now_)] + ["  say it: factory desk progress --text \"...\"", ""]
        except Exception as problem:
            out += ["not read just now (%s): the line of progress" % type(problem).__name__, ""]
    return out or ["nothing waits for words"]


def _options(words, *names):
    out, rest, i = {}, [], 0
    while i < len(words):
        if words[i] in names and i + 1 < len(words):
            out[words[i]] = words[i + 1]
            i += 2
        elif words[i].startswith("--"):
            raise Refused(USAGE)
        else:
            rest.append(words[i])
            i += 1
    return out, rest


def run(argv, config, kind, now, out=print):
    """One command; kind: the caller's type, None for the owner. Raises Refused."""
    name = argv[0] if argv else ""
    if not any(name in names for names in MAY.values()):
        raise Refused(USAGE)
    if name not in MAY.get(kind, ("jobs",)):
        whose = " or the ".join(k or "owner" for k, names in MAY.items() if name in names)
        raise Refused("`factory desk %s` is the %s's" % (name, whose))
    try:
        "\n".join(argv).encode("utf-8")
    except UnicodeEncodeError:
        raise Refused("the words hold half a character: they are not whole UTF-8 text") from None
    opts, rest = _options(argv[1:], "--title", "--text", "--order", "--why")
    want = {"jobs": 0, "progress": 0, "idle": 0, "accept": 2, "decline": 2}.get(name, 1)
    need = {"notice": ("--title", "--text"), "progress": ("--text",), "refuse": ("--why",)}.get(name, ())
    if len(rest) != want or any(n not in opts for n in need) or set(opts) - set(need) - ({"--order"} if name == "took" else set()):
        raise Refused(USAGE)
    if name == "jobs":
        got = read(config)
        for line in show(config, now) if kind == "desk" else shown(config, got):
            out(line)
        for did, d in got["deliveries"].items() if kind != "desk" else ():
            if kind is None or d.get("package") and d["state"] in HAS:      # the vault: what it was sent, and no stranger's title
                out("%s, \"%s\": %s%s" % (did, _short(d.get("title")) or "no title", WORDS[d["state"]],
                                         "; its mark is %s" % d["mark"] if d["state"] == "held" else ""))
    elif name == "notice":
        notice(config, rest[0], opts["--title"], opts["--text"], now)
        out("%s: taken" % rest[0])
    elif name == "progress":
        progress(config, opts["--text"], now)
        out("the line is taken")
    elif name == "idle":
        with record(config) as got:
            got["idle"] = now
        out("done: the kit stops this session")
    elif name == "took":
        took(config, rest[0], opts.get("--order"), now)
        out("%s: its task is closed at the kit's next look at the tracker" % rest[0])
    elif name == "refuse":
        refuse(config, rest[0], opts["--why"], now)
        out("%s goes back with your words" % rest[0])
    else:
        answer(config, rest[0], name == "accept", now, mark=rest[1])
        out("%s: %s" % (rest[0], WORDS["accepted" if name == "accept" else "declined"]))


def desk_body(argv, ctx):
    import board
    import fleetlib
    config = fleetlib.config()
    try:
        _, kind = board.caller(config)
        run(list(argv), config, kind, time.time())
    except (Refused, board.Refused) as why:
        fleetlib.refuse(str(why), log_reason="the desk's command was not taken")      # a refusal may say the words again


def log_args(argv):
    """What of a command the run log keeps: its name, its options and what reads as an ID, an order or a mark where one goes;
    of anything else, refused or not, how many words it was."""
    known = {name for names in MAY.values() for name in names}
    out, rest, last = [], 0, None
    for n, a in enumerate(argv):
        if n == 0:
            keep = a in known
        elif last == "--order" or last is None and not a.startswith("--"):
            rest += last is None
            keep = rest <= 2 and bool(re.fullmatch(r"[\w.-]{1,40}", a))
        else:
            keep = last is None and a in ("--title", "--text", "--why", "--order")
        last = a if last is None and a.startswith("--") and "=" not in a else None       # the word after it goes with it
        out.append(a if keep else "(%d words)" % len(a.split()))
    return out
