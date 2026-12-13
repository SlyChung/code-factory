#!/usr/bin/env python3
"""halt.py -- V20, the halt addendum: the owner halts the factory and keeps it up. Standard library only.

The record, one for each factory, in its own folder (<tools_dir>/halt/, the rulings of 2026-12-10 evening, 7):

  halt.json         present only while the factory is halted: {"since": "<ISO 8601 UTC>", "why": <str or null>,
                    "now": <bool>}. Written and removed by `factory halt` and `factory resume` alone, atomically. A
                    record that is there but cannot be read, or is not of that shape, means halted (fails closed).

  spans.jsonl       appended by `factory resume`, one line for each halt that ended: {"halted": "<since>", "resumed":
                    "<ISO 8601 UTC>", "why": <str or null>, "now": <bool>}.

The commands (H1), the owner's alone: `factory halt [--now] [--why "..."]` and `factory resume`, each safe to repeat
(ruling 7): a halt while halted says since when and changes nothing (but --now); a resume while not halted says so.
The functions that write the record (halt_factory, resume_factory, write, append_span) refuse an agent's session
themselves, as the commands do (the first review of #48, H-1): importing this module is no way round the owner.

The door (H2): every call that types into a session, starts one for a job, or runs the CLI headless asks door(config)
first, and types nothing while it answers. The write and read fences do not ask it (ruling 4).

    python3 halt.py door        exit 0 when the factory may type; 1, and why on stdout, while it is halted
"""
import calendar
import json
import os
import re
import sys
import time

FOLDER = "halt"
RECORD = "halt.json"
SPANS = "spans.jsonl"
INTERRUPTED = "interrupted.json"
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def folder(config):
    """The halt's folder: <tools_dir>/halt/. config may be the folder itself, as a path (the monitor's collector reads
    the floor's folder beside it, with no factory config)."""
    if isinstance(config, str):
        return config
    return config.at_root(os.path.join(config.layout["tools_dir"], FOLDER))


def beside(where):
    """The halt's folder beside another of <tools_dir>'s folders (the floor's, the watcher's)."""
    return os.path.join(os.path.dirname(os.path.normpath(where)), FOLDER)


def path(config, name=RECORD):
    return os.path.join(folder(config), name)


def iso(t):
    return time.strftime(STAMP, time.gmtime(t))


def epoch(text):
    """An ISO 8601 UTC stamp as the record writes it -> seconds, or None."""
    try:
        return float(calendar.timegm(time.strptime(text, STAMP)))
    except (TypeError, ValueError):
        return None


def _mtime(p):
    """The record file's own time: the file's, or the link's own when it points nowhere; None when neither reads."""
    for look in (os.stat, os.lstat):
        try:
            return look(p).st_mtime
        except OSError:
            pass
    return None


def read(config):
    """-> None when the factory is not halted; else {since, t, why, now, problem}: `since` as the record has it, `t` its
    seconds (the record file's time when it cannot be read), `problem` None or why the record cannot be read. The one
    reading, the kit's and the dashboard's (monitor/collector/halt_source.py reads through it): open() the record;
    nothing at its path means not halted; anything else that fails, a dangling link included, is a halt (fails
    closed). A missing `why` is no reason."""
    p = path(config)
    try:
        with open(p, encoding="utf-8") as h:
            text = h.read()
    except FileNotFoundError:
        if os.path.lexists(p):                    # a link to nothing: something is there (kit finding 6, H-2)
            return _unreadable(p, "it is a link to nothing")
        return None
    except OSError as problem:
        return _unreadable(p, "it cannot be read (%s)" % (problem.strerror or type(problem).__name__))
    except ValueError:
        return _unreadable(p, "it is not UTF-8 text")
    got = parse(text)
    return got if isinstance(got, dict) else _unreadable(p, got)


def parse(text):
    """The record's text -> {since, t, why, now, problem: None}, or, when it is not of the record's shape, why not (a
    string). The dashboard's sample server, which writes no file, reads its record through this."""
    try:
        doc = json.loads(text)
    except ValueError:
        return "it is not JSON"
    if not isinstance(doc, dict):
        return "it is not a table"
    t = epoch(doc.get("since"))
    why = doc.get("why")
    if t is None:
        return "its `since` is not an ISO 8601 UTC time"
    if why is not None and not isinstance(why, str):
        return "its `why` is neither text nor null"
    if not isinstance(doc.get("now"), bool):
        return "its `now` is not true or false"
    return {"since": doc["since"], "t": t, "why": why, "now": doc["now"], "problem": None}


def _unreadable(p, why):
    return {"since": None, "t": _mtime(p), "why": None, "now": False, "problem": why}


halted = read


def clock(config, t):
    """A time as the owner reads it, in the factory's zone: `2026-12-10 12:00 -05:00`; UTC when the zone cannot be read."""
    try:
        import fleetlib
        return fleetlib.letter_date(config, t)[1]
    except Exception:
        return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(t))


def words(config, h=None):
    """`halted since <time>` (`, why: ...` when the owner gave one), or, for a record that cannot be read, `halted: its
    record <path> cannot be read (...)`. None when not halted."""
    h = read(config) if h is None else h
    if h is None:
        return None
    if h["problem"]:
        return "halted: its record %s is there and %s, so the factory is held as halted" % (path(config), h["problem"])
    return "halted since %s%s" % (clock(config, h["t"]), "" if not h["why"] else " (%s)" % h["why"])


def door(config):
    """H2, the door: None when the kit may type into a session, start one for a job, or run the CLI; else why not, one
    line. Every typist asks it; nothing gets through a halt, the owner's poke included (ruling 11)."""
    said = words(config)
    return None if said is None else "the factory is %s; nothing is typed until the owner runs factory resume" % said


_SPANS_CACHE = {}


def pause(seconds):
    """The stagger between two resume tells (launcher.stagger_seconds, as factory up starts sessions)."""
    time.sleep(seconds)


def _stat_key(p):
    try:
        st = os.stat(p)
        return (st.st_mtime_ns, st.st_size, st.st_ino)
    except OSError:
        return None


def spans(config, now=None):
    """H4: the halted spans, [(start, end)] in seconds, merged and in order: each line of spans.jsonl, and the halt
    under way (end None: it has not ended) when the record is there. A line that cannot be decoded (not UTF-8) or read
    as a span is left out and the rest counted (the second review of #48, M-6); a record that cannot be read counts
    from its file's time."""
    p = path(config, SPANS)
    key = (p, _stat_key(p))
    got = _SPANS_CACHE.get(key)
    if got is None:
        done, last = [], None
        try:
            with open(p, "rb") as h:
                for raw in h:
                    try:
                        doc = json.loads(raw.decode("utf-8"))
                        a, b = epoch(doc.get("halted")), epoch(doc.get("resumed"))
                    except (ValueError, AttributeError, TypeError):
                        continue
                    if a is not None and b is not None and b > a:
                        done.append((a, b))
                        last = doc.get("resumed")
        except OSError:
            pass
        _SPANS_CACHE.clear()
        _SPANS_CACHE[key] = got = (done, last)
    out = list(got[0])
    h = read(config)
    if h is not None and h["t"] is not None:
        out.append((h["t"], None))
    out.sort(key=lambda x: x[0])
    merged = []
    for a, b in out:
        if merged and (merged[-1][1] is None or a <= merged[-1][1]):
            last = merged[-1]
            merged[-1] = (last[0], None if (last[1] is None or b is None) else max(last[1], b))
        else:
            merged.append((a, b))
    return merged


def last_resumed(config):
    """The last resume's time, as spans.jsonl has it, or None: what the loop's resume tells key on."""
    spans(config)
    p = path(config, SPANS)
    return _SPANS_CACHE.get((p, _stat_key(p)), ([], None))[1]


def elapsed(config, start, end):
    """H4, the one clock every wait reads (the rulings of 2026-12-10 evening, 2): the seconds from start to end, the
    halted spans left out. A clock that waits reads this, never end - start: a halt longer than every clock sets none
    of them off."""
    if start is None or end is None:
        raise TypeError("elapsed needs a start and an end")
    total = end - start
    if total <= 0:
        return total
    for a, b in spans(config):
        b = end if b is None else b
        lo, hi = max(a, start), min(b, end)
        if hi > lo:
            total -= hi - lo
    return total


def halted_for(config, start, end):
    """The seconds of [start, end] the factory was halted."""
    return (end - start) - elapsed(config, start, end) if end > start else 0


def _lib():
    if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import fleetlib
    return fleetlib


def owners_alone():
    """The first review of #48 (H-1): the record is the owner's, so the functions that write it refuse an agent's session
    themselves, not only the command: CLAUDECODE set, a Claude Code process among the callers, or callers that cannot
    be read (fleetlib.owner_shell_refusal, fails closed). Raises fleetlib.Refused, or returns."""
    lib = _lib()
    why = ("CLAUDECODE is set: this runs only from the owner's own shell" if "CLAUDECODE" in os.environ
           else lib.owner_shell_refusal())
    if why:
        lib.refuse("the halt's record is the owner's: %s" % why)


def write(config, doc):
    """The record written whole or not at all: a file beside it, then renamed over it. The owner's alone (H-1)."""
    owners_alone()
    os.makedirs(folder(config), mode=0o700, exist_ok=True)
    target = path(config)
    tmp = "%s.%d.tmp" % (target, os.getpid())
    try:
        with open(tmp, "w", encoding="utf-8") as h:
            h.write(json.dumps({"since": doc["since"], "why": doc["why"], "now": bool(doc["now"])}) + "\n")
            h.flush()
            os.fsync(h.fileno())
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def append_span(config, span):
    owners_alone()
    os.makedirs(folder(config), mode=0o700, exist_ok=True)
    with open(path(config, SPANS), "a", encoding="utf-8") as h:
        h.write(json.dumps({k: span[k] for k in ("halted", "resumed", "why", "now")}) + "\n")
        h.flush()
        os.fsync(h.fileno())


def sessions(config, now, lanes=None, running=None, activity=None):
    """-> {"idle": [stem], "working": [stem], "down": [stem]}: each agent's session as the halt finds it. Idle: its turn
    is over (fleetwatch.idle, the loop's reading); working: its turn goes on, and the halt lets it finish."""
    import fleetfresh
    import fleetwatch
    if lanes is None:
        try:
            lanes = fleetfresh.read_lanes(config, now)
        except Exception:
            lanes = {}
        lanes = fleetwatch.with_millwright_lanes(config, lanes, activity, now)
    running = running or (lambda stem: fleetfresh.is_running(config, stem))
    out = {"idle": [], "working": [], "down": []}
    for stem in sorted(config.agents):
        if not running(stem):
            out["down"].append(stem)
        elif fleetwatch.idle(lanes.get(stem), now):
            out["idle"].append(stem)
        else:
            out["working"].append(stem)
    return out


def session_words(found):
    working = found["working"]
    return "sessions: %d idle, %d let finish%s, 0 interrupted" % (
        len(found["idle"]), len(working), " (%s)" % ", ".join(working) if working else "")


NOT_INTERRUPTED = ("--now interrupts no session: the CLI's own interrupt (Escape) ends a turn but leaves its background "
                   "subagents running, and their results start a later turn, so the kit does not send it (the rulings "
                   "of 2026-12-10 evening, 5); a turn under way finishes however long it takes, and the watcher names "
                   "each session still working after halt.grace_minutes")


def halt_factory(config, now, why=None, at_once=False, found=None):
    """H1, `factory halt`. -> the lines it says. Writes the record when the factory is not halted; while it is, says
    since when and changes nothing, but --now on a halt without it (ruling 7). The owner's alone (H-1)."""
    owners_alone()
    h = read(config)
    lines = []
    if h is not None and h["problem"]:
        return [words(config, h), "nothing changed: factory resume removes the record"]
    if h is None:
        write(config, {"since": iso(now), "why": why, "now": at_once})
        lines.append("the factory is %s: nothing is typed into a session and none is started for a job until "
                     "factory resume; letters are still filed, and delivered after" % words(config))
    elif at_once and not h["now"]:
        write(config, {"since": h["since"], "why": h["why"], "now": True})
        lines.append("already %s; now marked --now, its time kept" % words(config))
    else:
        lines.append("already %s; nothing changed" % words(config, h))
    if at_once:
        lines.append(NOT_INTERRUPTED)
    if found is None:
        found = sessions(config, now)
    lines.append(session_words(found))
    return lines


def interrupted(config):
    """interrupted.json's sessions, [{agent, order, uncommitted, at}]: none, since the kit interrupts nothing (H3 not
    built, ruling 5); read so a record left by hand is seen, and removed at the resume."""
    try:
        with open(path(config, INTERRUPTED), encoding="utf-8") as h:
            doc = json.load(h)
        return [x for x in doc.get("sessions") or [] if isinstance(x, dict)]
    except (OSError, ValueError, AttributeError):
        return []


def resume_factory(config, now):
    """H1, `factory resume`. -> the lines it says. The halt's span appended to spans.jsonl, then the record removed;
    not halted, it says so and changes nothing. The owner's alone (H-1)."""
    owners_alone()
    h = read(config)
    if h is None:
        return ["the factory is not halted; nothing changed"]
    since = h["since"] or iso(h["t"] if h["t"] is not None else now)
    append_span(config, {"halted": since, "resumed": iso(now), "why": h["why"], "now": h["now"]})
    os.remove(path(config))
    try:
        os.remove(path(config, INTERRUPTED))      # the loop's resume tell covers every order picked, interrupted or not
    except FileNotFoundError:
        pass
    lines = ["resumed: the factory was %s, for %d minutes; no clock that waits counts that time" % (
        words(config, h), max(0, (now - epoch(since)) // 60))]
    try:
        import housekeep
        moved = housekeep.resumed(config, epoch(since), now)
        if moved:
            lines.append("housekeeping: the run open in %s keeps the time it had left" % ", ".join(moved))
    except Exception as problem:                  # the resume stands; the run's own limit then reads elapsed time
        lines.append("housekeeping: the deadlines of the runs open could not be moved (%s)" % problem)
    lines += next_words(config, now)
    lines += install_words(config, now)
    return lines


def install_words(config, now):
    """Package 19 (M-4, Q31 option c): what the resume says of an install's job that waits for a millwright whose
    session is down: the letter, and `factory up <millwright>` to start it; and, once the update window has closed, the
    time it closed and `factory apply kit <release>` to run again. It starts nothing and leaves the window as it is."""
    try:
        with open(config.at_root(config.ops["update_window"]), encoding="utf-8") as h:
            window = json.load(h)
        release, stem, expires = window["release"], window["agent"], float(window["expires_at"])
        if (config.agents.get(stem) or {}).get("type") != "millwright":
            return []
        _lib()
        import shutil
        import fleetagent
        import mailnames
        box = config.mailbox(stem)
        shape = re.compile(r"-%s(-[0-9]+)?\.md$" % re.escape(mailnames.slugify("install kit %s" % release)))
        jobs = sorted(e.name for e in os.scandir(os.path.join(config.correspondence, box))
                      if shape.search(e.name) and e.is_file(follow_symlinks=False))
        if not jobs or not shutil.which("tmux") or config.session(stem) in fleetagent.tmux_sessions():
            return []
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []                                 # no window, no job, or no way to tell: nothing said
    lines = ["the millwright's install job %s waits, and its session is down: `factory up %s` starts it" % (
        ", ".join("%s/%s" % (box, n) for n in jobs), stem)]
    if expires <= now:
        lines.append("its update window closed at %s: run `factory apply kit %s` again" % (clock(config, expires), release))
    return lines


def next_words(config, now):
    """What the watcher types next, said at the resume: the gate and the pace line decide (H4)."""
    try:
        import fleetwatch
        if fleetwatch.gate_is_shut(config, now):
            return ["nothing is typed while the usage gate is shut: the watcher tells each agent once it opens"]
        out = []
        if fleetwatch.pace_holds(config, now):
            out.append("the factory holds to its pace: the work under way goes on, no new order is told")
        import board
        import theloop
        rec = board.load(config.vault_dir) if board.exists(config.vault_dir) else None
        picked = sorted((o.get("agent"), oid) for oid, o in (rec.orders.items() if rec else [])
                        if o.get("status") == "picked" and (config.agents.get(o.get("agent")) or {}).get("type")
                        in theloop.LIST_TYPES)
        firsts = {}
        for stem, oid in picked:
            firsts.setdefault(stem, oid)
        out.append("the watcher's next turn tells, in turn: %s; then each agent's waiting mail, one line each" % (
            ", ".join("%s to go on with %s" % kv for kv in sorted(firsts.items())) or "no agent has an order picked"))
        return out
    except Exception as problem:
        return ["what is told next could not be read (%s): the watcher's turns decide" % problem]




def halt_body(argv, ctx):
    """factory halt [--now] [--why "..."]"""
    at_once, why, rest = False, None, list(argv)
    while rest:
        word = rest.pop(0)
        if word == "--now":
            at_once = True
        elif word == "--why" and rest and rest[0].strip():
            why = rest.pop(0).strip()
        else:
            _lib().refuse('usage: factory halt [--now] [--why "..."]')
    for line in halt_factory(_lib().config(), time.time(), why=why, at_once=at_once):
        print(line)


def resume_body(argv, ctx):
    """factory resume"""
    if argv:
        _lib().refuse("usage: factory resume")
    for line in resume_factory(_lib().config(), time.time()):
        print(line)


def main(argv):
    if argv[:1] != ["door"] or len(argv) != 1:
        print("usage: halt.py door", file=sys.stderr)
        return 2
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import fleetlib
        refused = door(fleetlib.config())
    except Exception as problem:          # fails closed: what cannot be read cannot say the factory may type
        print("the factory's settings cannot be read (%s): whether it is halted cannot be told" % problem)
        return 1
    if refused:
        print(refused)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
