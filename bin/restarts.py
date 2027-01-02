"""restarts.py -- v2.0.0 (part 6, K1): the kit starts again what is down, when the millwright asks. Standard library only.

`factory repair restart <agent>|monitor|watcher|factory --why "<one line>"` files a request; the kit's own worker, a process of
the owner's beside the watcher and never an agent's, checks it here and carries it out:

  - never while the factory is halted, and never what the owner stopped (`factory down`, all of it or that agent). A halt or
    a down that comes in the middle ends it there: after a halt it goes on at the resume, after a down it is over
  - only what is down: an agent with no session, no claude in it, or one that does not answer; the monitor with no heartbeat;
    the watcher with no turn. An agent at work is refused
  - `repair.tries` times for one thing in `repair.tries_days`, then the owner is told: the cause is what is started again,
    whatever words the request gives
  - the whole factory lets the work under way reach its end first: no new order is told, and each session finishes its turn, for
    repair.settle_minutes at most. An order still picked is taken up again by the session started after it
  - nothing here lifts a usage hold: a session is started with no prompt while the gate is shut

A whole restart is written down step by step (<tools_dir>/repair/restart.json), so one the machine stops half way goes on. After
the machine itself was restarted, bin/lookout.py writes the same record, with what was running before.

    python3 bin/restarts.py work repairs|restarts|reports      the worker, one of each at a time (`spawn` starts it)
"""
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)
if __name__ == "__main__":
    sys.path[:0] = [p for p in (BIN, os.path.join(KIT, "hooks")) if p not in sys.path]

import agentup  # noqa: E402
import halt  # noqa: E402
import repair  # noqa: E402

KINDS = ("repairs", "restarts", "reports", "together")
SERVICES = ("monitor", "watcher", "factory")
EVERYONE = "+all"              # factory-up's name for a bare `factory down`
COMES_UP = 180                 # seconds a watcher or a monitor started again has to show a sign of life
LOOK_EVERY = 5
TURN_SECONDS = 1860            # a watcher's turn is waited for this long: past it one that starts nothing counts as stuck
UP_SECONDS = 1800              # one agent's start at most, its environment made anew included
WHOLE_SECONDS = 3600           # the starts of a whole restart at most: nothing is picked or told meanwhile
WHOLE_TRIES = 3                # how often one that fails for a fault of the kit's own is gone on with
WATCHER_LATE = 1800            # a watcher whose last turn began longer ago is stuck: a start it waits on is covered for 900
LOOK_AGAIN = 300               # a restart that waits for an environment is looked at again after this long
BUILD_LOOKS = 12               # and the owner told of a build that is not done after this many looks: an hour, as versions.BUILD_SECONDS
DOWN_SECONDS = 300             # an agent down this long is a letter to the millwright
AGAIN_SECONDS = 300            # the millwright's own starts: twice, this far apart, then the owner, then every two hours
SELDOM_SECONDS = 7200
STAYS_SECONDS = 3600           # ... and one that has stayed up this long since is no longer counted
TOLD_TRIES = 2
GO_ON = ("Your session was started again by the kit. %s is still picked by you. Go on with it where it was left: `factory board "
         "show %s` has it, and what was not committed is in your working copy. End it one of the ways method/the-loop.md names.")
ENV_KEPT = ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "TMUX_TMPDIR", "CLAUDE_CONFIG_DIR", "SHELL", "XDG_STATE_HOME",
            "XDG_RUNTIME_DIR", "TMPDIR") + tuple(
    # the way out, which a space's suite and an environment's build need: a merge would find every order red without it
    form(k) for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY") for form in (str, str.lower)) + (
    "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "NODE_EXTRA_CA_CERTS", "GIT_SSL_CAINFO")


PATHS = ("layout", "agents", "spaces", "ops", "versions", "fence", "gate", "file_roots", "reach")      # tables of factory.toml whose texts are paths


def env_kept(config):
    """The names of what the timer's own shell lacks: ENV_KEPT, and what the paths of factory.toml begin with ($WORK/tools), or are ($VAULT, in a
    table of paths). None that stands elsewhere in a text, as in a command: it may be a password, and is kept nowhere."""
    def begun(value, paths=False):
        if isinstance(value, dict):
            return [name for key, one in value.items() for name in begun(
                one, paths or key in PATHS or key.endswith(("_dir", "_dirs", "_file", "_root", "_bin", "_db", "python", "socket")))]
        if isinstance(value, list):
            return [name for one in value for name in begun(one, paths)]
        return re.findall(r"^\$(?:\{(\w+)\}|(\w+))%s" % ("(?:/|$)" if paths else "/"), value) if isinstance(value, str) else []
    return ENV_KEPT + tuple(sorted({a or b for a, b in begun(config.raw)}))


def env_now(config):
    """Those of them this process has, to be kept in a file: no proxy with a password in its address."""
    return {k: os.environ[k] for k in env_kept(config) if os.environ.get(k) and not (k.upper().endswith("_PROXY") and "@" in os.environ[k])}


def at(config, *names):
    return os.path.join(repair.folder(config), *names)


@contextlib.contextmanager
def worker(config, kind="repairs", wait=0):
    """The lock of one kind of the kit's work, waited for up to `wait` seconds. -> whether it was got; it goes with the
    process."""
    os.makedirs(repair.folder(config), exist_ok=True)
    with open(at(config, kind + ".lock"), "a", encoding="utf-8") as h:
        got = agentup.lock(h.fileno(), wait)
        try:
            yield got
        finally:
            if got:
                with contextlib.suppress(OSError):         # a filesystem that takes no locks (agentup.lock)
                    fcntl.flock(h, fcntl.LOCK_UN)


def read_whole(config, name, began):
    """began: when this process did, before it read any of the kit. For work that goes on for hours beside repairs and installs, a merge or a push: every module of the kit it could come to is read now, while
    nobody changes the kit's files, so it runs on no file that is still being tested, and on none that changed half way. What it starts as a process
    of its own (bin/spacecode.py, bin/witness, a suite's plugin) is read as that starts: no repair may touch those. -> why not now, or None. What
    another look would say again is written down for Health (not_read)."""
    note = at(config, "not-read.json")
    try:
        why = _read_whole(config, name, began)
    except Exception as problem:
        why = "%s: %s" % (type(problem).__name__, problem)
        repair.write_json(note, {"why": why})
    if why is None:
        with contextlib.suppress(FileNotFoundError):
            os.remove(note)
    return why


def not_read(config, now=None):
    """Why no merge and no push can begin, whatever waits, or None: each that tried in the last quarter of an hour could not read the kit."""
    if repair.not_whole(config):
        return "the installed kit is not whole: a repair was stopped half way and could not be put back. Install the release again"
    note = at(config, "not-read.json")
    try:
        old = (time.time() if now is None else now) - os.stat(note).st_mtime > 900
    except FileNotFoundError:
        return None
    return None if old else str((repair.read_json(note, None) or {}).get("why") or "a file of the kit cannot be read")


def tell_not_read(config, now):
    """The finding of it, for Health. -> why, or None"""
    import floor
    why = not_read(config)
    if why:
        floor.find(config, "pushes and merges", "nothing is merged or pushed: %s" % why, now, cause={"kind": "kit not read"})
    return why


def _read_whole(config, name, began):
    import ast
    import glob
    import importlib
    why = "the kit's files are being changed, or something is started again"
    with worker(config, "restarts", wait=15) as alone:         # a repair and an install hold it; an undo says so in applying.json
        if alone and repair.not_whole(config):
            return "the installed kit is not whole"
        if not alone or os.path.lexists(repair.applying_path(config)):
            return why
        look, seen = [name], set()
        folders = [os.path.join(repair.KIT, "bin"), os.path.join(repair.KIT, "hooks")] + sorted(glob.glob(os.path.join(repair.KIT, "hooks", "*"))) + [
            os.path.join(repair.KIT, "monitor", "collector")]
        had = list(sys.path)
        sys.path += [f for f in folders if f not in had]
        while look:                               # each name is one file's alone (test_v2_0_0_merging_reviews)
            stem = look.pop()
            path = next((p for p in (os.path.join(top, stem + ".py") for top in folders) if os.path.isfile(p)), None)
            if path is None or stem in seen:
                continue
            seen.add(stem)
            # changed since this process began, which had read some before it came here; a time still to come is a clock that was put back
            if began - 1 < os.stat(path).st_ctime < time.time() + 60:
                return why
            importlib.import_module(stem)
            with open(path, encoding="utf-8") as h:
                for node in ast.walk(ast.parse(h.read())):
                    look += [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
        sys.path[:] = [p for p in sys.path if p in had or p not in folders]
        return why if os.path.lexists(repair.applying_path(config)) else None


# ---------------------------------------------------------------- what the owner stopped, and what was running

def _mark(config, name, ext):
    try:
        with open(os.path.join(config.at_root(config.layout["tools_dir"]), "launch", name + ext), encoding="utf-8") as h:
            return h.read().strip()
    except FileNotFoundError:
        return ""
    except OSError as problem:
        raise repair.Refused("whether the owner stopped %s cannot be read (%s)" % (name, problem.strerror))


def stopped(config, name=EVERYONE):
    """Whether the owner's last word on it was `factory down` (factory-up's marks), the whole factory by default."""
    mark = _mark(config, name, ".owner")
    return bool(mark) and mark != _mark(config, name, ".undone")


def no_start(config, stem=None):
    """Why nothing is started now, or None: the halt, then the owner's down, of the factory or of this agent."""
    why = halt.door(config)
    if why:
        return why
    if stopped(config):
        return "the owner stopped the factory (factory down): only the owner starts it"
    if stem is not None and stopped(config, stem):
        return "the owner stopped %s (factory down %s): only the owner starts it" % (stem, stem)
    return None


def down_since(config, marks, *names):
    """Whether the owner typed `factory down` for one of these since marks (`asked`) were read, undone since or not."""
    then = dict(ln.split("\t", 1) for ln in (marks or "").split("\n") if "\t" in ln)
    return any(_mark(config, n, ".owner") != then.get(n, "") for n in names)


def asked(config):
    """factory-up's FACTORY_ASKED for a start of several steps: which of the owner's downs came before this moment."""
    return "\n".join("%s\t%s" % (n, _mark(config, n, ".owner")) for n in list(config.agents) + [EVERYONE])


def undo_down_of_all(config, marks):
    """factory-up's undo_down of a bare `factory down` that is among marks (`asked`), never of a newer one."""
    mark = _mark(config, EVERYONE, ".owner")
    if mark and not down_since(config, marks, EVERYONE):
        path = os.path.join(config.at_root(config.layout["tools_dir"]), "launch", EVERYONE + ".undone")
        with open(path + ".new", "w", encoding="utf-8") as h:
            h.write(mark + "\n")
        os.replace(path + ".new", path)


def boot_id():
    try:
        with open("/proc/sys/kernel/random/boot_id", encoding="utf-8") as h:
            return h.read().strip()
    except OSError:
        r = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True) if sys.platform == "darwin" else None
        found = re.search(r"sec = (\d+)", r.stdout) if r is not None else None
        return found.group(1) if found else None


def running_path(config):
    return at(config, "running.json")


def was_running(config):
    """What the watcher last wrote of itself, or None: this factory's watcher has never run."""
    got = repair.read_json(running_path(config), None)
    return got if isinstance(got, dict) else None


def note_running(config, now, sessions=None, loop=True):
    """Each turn of the watcher: the agents that are to be up, for when the machine or the watcher stops. An agent once seen
    up stays on it until the owner stops it; one started for each job is never on it. Written by the watcher's own loop alone:
    a turn run by hand (`factory watch --once`) is no sign that the owner started the factory."""
    sessions = up_now() if sessions is None else sessions
    before = was_running(config) or {}
    want = {s for s in config.agents if config.session(s) in sessions} | set(before.get("agents") or [])
    want = sorted(s for s in want if s in config.agents and s not in config.for_one_job() and not stopped(config, s))
    new = {"agents": want, "boot": boot_id(), "env": env_now(config), "pid": os.getpid()}
    if loop and {k: before.get(k) for k in new} != new:
        repair.write_json(running_path(config), dict(new, since=now))
    return want


def up_now():
    import fleetagent
    return fleetagent.agents_up()


def watcher_on(config):
    """Whether this factory has a watcher at all (factory_up_settings' WATCH)."""
    return bool(config.fresh["enabled"] or config.watch["mail_enabled"] or config.watch["open_enabled"])


def watcher_beat(config):
    got = repair.read_json(config.at_root(os.path.join(config.layout["tools_dir"], "watch", "last-pass.json")), None)
    t = got.get("t") if isinstance(got, dict) else None
    return float(t) if isinstance(t, (int, float)) else None


def watcher_session(config):
    return config.launcher["session_prefix"] + "watch"


def by_hand(config):
    """Whether a watcher runs outside its session: `factory watch` in a shell of the owner's, by the record its loop wrote."""
    ran = was_running(config) or {}
    if not isinstance(ran.get("pid"), int) or ran.get("boot") != boot_id():
        return False
    r = subprocess.run(["ps", "-o", "args=", "-p", str(ran["pid"])], capture_output=True, text=True)
    return re.search(r"(?:^|\s)watch(?:\s|$)|fleetwatch\.py", r.stdout) is not None


def watcher_down(config, now, sessions=None):
    """Why the watcher counts as down, or None. Its session gone and none run by hand, or its last turn begun over
    WATCHER_LATE ago."""
    import fleetagent
    beat = watcher_beat(config)
    if watcher_session(config) not in (fleetagent.tmux_sessions() if sessions is None else sessions) and not (
            beat is not None and now - beat <= WATCHER_LATE and by_hand(config)):
        return "its session is gone"
    if beat is not None and now - beat > WATCHER_LATE:
        return "its last turn began %d minutes ago" % ((now - beat) // 60)
    return None


def monitor_down(config, now):
    import monitorwatch
    if not monitorwatch.running(config):
        return "its session is gone"
    try:
        beat, _ = monitorwatch.heartbeat(config)
        late = beat is None or now - beat > monitorwatch.bound()
    except Exception as problem:                  # what reads it (a repair may touch it) does not load
        return "its heartbeat cannot be read (%s)" % type(problem).__name__
    if late:
        return "it has no heartbeat"
    return None


def lanes_now(config, now):
    """What the monitor says of each agent's session, or {}: it says nothing now, or what reads it (a repair may touch it) does not load."""
    try:
        import fleetfresh
        return fleetfresh.read_lanes(config, now) or {}
    except Exception:
        return {}


def agent_down(config, stem, now):
    """-> (why it counts as down or None, whether something of somebody's is in its session)."""
    import fleetagent
    session = config.session(stem)
    if session not in fleetagent.tmux_sessions():
        return "its session is gone", False
    state = agentup.states().get(session)
    if state == agentup.IDLE:
        return "no claude runs in its session", read_by_owner(config, stem)
    if state in (agentup.OTHER, agentup.STOPPED):
        return "no claude answers in its session", True
    import fleetwatch
    import roomwatch
    import typist
    if roomwatch.subagents(config, stem, now):    # the monitor forgets one it hears nothing of for five minutes
        return None, False
    theirs = lambda: config.agents[stem]["type"] == "room" and (typist.at_prompt(config, stem) or roomwatch.looked_at(session))      # noqa: E731  the rooms' pass leaves it alone too
    if config.agents[stem]["type"] == "room":     # whatever its lane says: a turn that hangs reads as one that works
        if roomwatch.goes_on(config, stem, now, lanes_now(config, now).get(stem)):
            return None, False
        if roomwatch.given_up(config, stem) and not roomwatch.tried_again(config, stem, now) and (not roomwatch.rests_in_line(config, stem) or stem in fleetwatch.silent_agents(config, now)):
            return "the watcher started it again, and that did not take", theirs()
    if not lanes_now(config, now):                # no monitor to say what it does, and all look silent
        return None, False
    import theloop
    if typist.turn_state(config, stem, now) == "working":
        return None, False
    if stem in fleetwatch.silent_agents(config, now):
        return "it does not answer", theirs()
    if stem in (theloop.read_state(config).get("stopped_found") or {}):
        import places
        import seats
        if config.agents[stem]["type"] in ("room", "inspector") and (not places.enabled(config) or seats.counted(config)[2]) and agentup.commands(session):
            return None, False                    # with no count to go by, the command may be a subagent's suite
        return "it stopped in the middle of an order", theirs()
    return None, False


def read_by_owner(config, stem):
    """Whether its owner may be reading in a room's session why its claude ended, as factory-up's own guard has it. Once they leave, the rooms' pass
    starts it; no pass does that for another agent, which a terminal left open would keep down for good."""
    import roomwatch
    return config.agents[stem]["type"] == "room" and roomwatch.looked_at(config.session(stem))


def in_use(config):
    """Whether a session the whole restart would end holds something of the owner's: which, or None."""
    import typist
    states = agentup.states()
    for stem in sorted(config.agents):
        if states.get(config.session(stem)) in (agentup.OTHER, agentup.STOPPED):
            return "something of the owner's is in %s's session: factory attach %s shows it" % (stem, stem)
        if config.session(stem) in states and typist.typing("tmux", "=" + config.session(stem)):
            return "somebody is typing in %s's session" % stem
        if states.get(config.session(stem)) == agentup.IDLE and read_by_owner(config, stem):
            return "%s's claude has ended and a terminal is open on its session: once it is closed, this can be asked for again" % stem
    return None


# ---------------------------------------------------------------- asked for

def requests(config):
    d = at(config, "requests")
    try:
        names = [n for n in os.listdir(d) if re.match(r"^r\d+\.json$", n)]
    except OSError:
        return []
    found = [repair.read_json(os.path.join(d, n), None) for n in sorted(names, key=lambda n: int(n[1:-5]))]
    return [r for r in found if isinstance(r, dict)]


def save(config, r):
    repair.write_json(at(config, "requests", r["id"] + ".json"), r)


def cause(target):
    return "restart:" + target


class Busy(repair.Refused):
    """What passes: somebody is at a session now, or nothing says what the agent does."""


def judge(config, r, now):
    """Whether the request may be carried out now. Raises Refused saying why not. -> what is wrong with what it names."""
    target = r["target"]
    import typist
    if target not in SERVICES and target not in config.agents:
        raise repair.Refused("%r is neither an agent of factory.toml nor monitor, watcher or factory" % target)
    if target in config.for_one_job():
        raise repair.Refused("%s has no session of its own to start: the kit starts it for each job" % target)
    import together
    if (together.going(config) or together.read_state(config) is not None and watcher_on(config)) and was_running(config) is None and target not in ("monitor", repair.millwright(config)):
        raise repair.Refused("this factory was never started since it was put together (factory step says how far that is): only the owner starts %s, with factory up" % (
            "it" if target == "factory" else target))
    why = no_start(config, target if target in config.agents else None) or repair.installing(config, now)
    if why:
        raise repair.Refused(why)
    if r.get("marks") is not None and down_since(config, r["marks"], EVERYONE, *([target] if target in config.agents else [])):
        raise repair.Refused("the owner's factory down came after it was asked for")
    if target == "factory":
        wrong = "asked for"
        theirs = in_use(config)
        if theirs:
            raise Busy(theirs)
    elif target == "watcher":
        wrong = watcher_down(config, now) if watcher_on(config) else None
    elif target == "monitor":
        wrong = monitor_down(config, now) if config.monitor.get("enabled") else None
    else:
        try:
            wrong, theirs = agent_down(config, target, now)
        except Exception as problem:              # what reads its turn does not load
            raise Busy("%s is not down as far as can be told: %s: %s" % (target, type(problem).__name__, problem)) from None
        if theirs:
            raise Busy("something of the owner's is in %s's session: factory attach %s shows it" % (target, target))
        if wrong and typist.typing("tmux", "=" + config.session(target)):
            raise Busy("somebody is typing in %s's session" % target)
    if not wrong and target in config.agents and config.monitor.get("enabled") and not lanes_now(config, now):
        raise Busy("%s is not down as far as can be told: the monitor says nothing now" % target)
    if not wrong:
        raise repair.Refused("%s is not down: only what is down is started again" % target)
    if r.get("by") != "kit":                      # the kit's own starts of the millwright are counted by themselves
        repair.refuse_tried(config, [cause(target)], "restart %s: %s" % (target, r["why"]), now, but=r["id"])
    return wrong


def ask(config, target, why, by="owner", now=None):
    """The millwright's request, filed when it may be carried out. -> lines."""
    import kitreport
    now = time.time() if now is None else now
    if not why or not why.strip() or "\n" in why:
        raise repair.Refused("--why says what is wrong, in one line")
    if by != "kit":
        refused = kitreport.refusal_now(config, why)
        if refused:
            raise repair.Refused("--why could not be reported to kit development as it is: %s" % refused)
    os.makedirs(repair.folder(config), exist_ok=True)
    with open(at(config, "asking.lock"), "a", encoding="utf-8") as h:
        agentup.lock(h.fileno(), 60)              # two asked for at one moment: each its own number
        return filed(config, target, why, by, now)


def filed(config, target, why, by, now):
    have = requests(config)
    waits = [r["id"] for r in have if r["target"] == target and r["state"] in ("asked", "doing")]
    if waits:
        raise repair.Refused("%s asks for that already" % waits[0])
    r = {"id": "r%d" % (max([int(x["id"][1:]) for x in have] or [0]) + 1), "target": target, "why": why.strip(), "by": by,
         "at": now, "state": "asked", "marks": asked(config)}
    judge(config, r, now)
    save(config, r)
    return ["asked for as %s: the kit starts %s again within a minute or two, and a letter in issues says how it went" % (
        r["id"], target), "end your turn now" + (": the restart waits for each session's turn to end" if target == "factory" else "")]


def finish(config, r, state, said, now):
    """The request is over: said to whoever asked, and to kit development."""
    import kitreport
    if r.get("by") != "kit" and state != "refused":       # first, as it is kept once: a kit that stops here says it again
        target = (config.agents.get(r["target"]) or {}).get("type") or r["target"]
        name = hashlib.sha256(("%s %s %s" % (config.path, r["id"], r["at"])).encode()).hexdigest()[:10]       # each factory counts from r1
        with contextlib.suppress(OSError):
            kitreport.put(config, "restart-" + name, "Restarted: %s" % target, kitreport.restart_text(
                config, target, r["why"], state), now)
    r["state"], r["said"], r["ended_at"] = state, said, now
    save(config, r)
    if r.get("by") == "kit":
        if state == "failed" and r["target"] in config.agents and r["target"] != repair.millwright(config):       # keep_millwright tells of that one
            repair.tell_owner(config, "start-failed-%s" % r["id"], "%s did not start" % r["target"], "%s. The kit was to start it: %s. "
                              "It is still down: `factory up` starts it, and `factory repair status` says more." % (said, r["why"]))
        return ["%s: %s %s: %s" % (r["id"], r["target"], state, said)]
    repair.tell_millwright(config, "restart-%s" % r["id"], "Restart of %s: %s" % (r["target"], state),
                           "You asked for %s to be started again (%s). %s: %s.\n\nCheck it on the real factory. What brought it down "
                           "is a fault: find its cause, and file its repair (`factory repair file`) or tell it (`factory repair "
                           "tell`). The kit starts one thing again %d times in %d days, then the owner is told." % (
                               r["target"], r["why"], state.capitalize(), said, repair.setting(config, "tries"),
                               repair.setting(config, "tries_days")))
    return ["%s: %s %s: %s" % (r["id"], r["target"], state, said)]


# ---------------------------------------------------------------- carried out

def ended_in(command, env, seconds):
    """A command in a session of its own, ended whole when it takes longer. -> (its exit code or None, its words, its errors
    first)."""
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as err, \
            tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as out:
        p = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True)
        try:
            code = p.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            repair.end_group(p.pid)
            p.wait()
            code = None
        err.seek(0), out.seek(0)
        return code, err.read() + "\n" + out.read()


def factory_up(config, args, env=None, seconds=None):
    """The kit's own factory-up, within `seconds` (one agent's start). -> (exit code, its last words)."""
    seconds = seconds or UP_SECONDS
    drop = ("CLAUDE_ARGS", "FACTORY_START_MODEL", "FACTORY_ASKED", "TMUX", "TMUX_PANE")
    base = {k: v for k, v in os.environ.items() if k not in drop}
    base.update(env or {}, FACTORY_TOML=config.path)
    code, said = ended_in([os.path.join(BIN, "factory-up")] + list(args), base, seconds)
    if code is None:
        return 124, "factory-up %s did not end within %d minutes" % (" ".join(args), seconds // 60)
    lines = [ln.strip() for ln in said.splitlines() if ln.strip()]
    return code, " / ".join(lines[:3])[:400]


def go_on_prompt(config, stem):
    """What a session started again is told first: the order it still has picked. None with none, and while the usage gate is
    shut, when nothing is told."""
    try:
        import board
        import fleetwatch
        import together
        if stem == repair.millwright(config) and together.going(config) and not together.held_by_usage(config, time.time()):
            return together.JOB                   # v2.0.0 (part 6, K2): the list it is at
        if fleetwatch.gate_is_shut(config, time.time()):
            return None
        if not board.exists(config.vault_dir):
            return None
        rec = board.load(config.vault_dir)
    except Exception:                             # the loop tells it later, as it tells any session it finds at rest
        return None
    picked = sorted((i for i, o in rec.orders.items() if o.get("agent") == stem and o.get("status") == "picked"),
                    key=lambda i: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", i)])
    check = next((i for i in picked if rec.orders[i].get("kind") == "phase"), None)       # its own ending, as theloop.resume_tells has it
    rest = [i for i in picked if i != check]
    if check:
        try:
            import theloop
            return " ".join(["Your session was started again by the kit. " + theloop.CHECK_LINE % (check, check, check)] + (
                [GO_ON % (", ".join(rest), rest[0])] if rest else []))
        except Exception as problem:              # it does not load: told as any order is, and started
            print("the words for %s's phase check cannot be read: %s" % (stem, problem), file=sys.stderr)
    if picked and config.agents[stem]["type"] == "room":
        try:
            import roomwatch                      # each order's work is in its own copy, and the subagents that did it are gone
            return roomwatch.line(config, rec, stem, "what ran was ended for it")
        except Exception as problem:
            print("the words for %s's orders cannot be read: %s" % (stem, problem), file=sys.stderr)
    return GO_ON % (", ".join(picked), picked[0]) if picked else None


def cannot_start_again(config):
    """Of a restart of the whole factory: (an agent at work now that could not be started again, why), or None. Nothing is ended for it."""
    up = up_now()
    for stem in config.agents:
        lacks = no_environment(config, stem) if config.session(stem) in up and stem not in config.for_one_job() else None
        if lacks:
            return stem, lacks
    return None


BUILDS = "its environment is being built"
UNREAD = "what its environment is cannot be read"
NAMED_GONE = "no conda environment of that name, and factory.toml names it"


def no_conda():
    """Why no environment can be started at all, whoever built it, or None: factory-up's conda_sh, which it asks after the close."""
    try:
        p = subprocess.run(["conda", "info", "--base"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as problem:
        return "conda does not answer (%s), and every environment is started by it" % type(problem).__name__
    if p.returncode or not os.path.isfile(os.path.join(p.stdout.strip(), "etc", "profile.d", "conda.sh")):
        return "conda does not say where it is (%s), and every environment is started by it" % (
            " ".join((p.stderr or p.stdout).split())[-300:] or "exit %d" % p.returncode)
    return None


def named_environment(env):
    """Of an environment that factory.toml names: why no session can be started on it, or None. As factory-up has it, which looks after the close."""
    try:
        p = subprocess.run(["conda", "env", "list"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as problem:
        return "%s: conda does not say whether it is there (%s)" % (env, type(problem).__name__)
    if p.returncode:
        return "%s: conda does not say whether it is there (%s)" % (env, " ".join((p.stderr or p.stdout or "exit %d" % p.returncode).split())[-300:])
    return None if env in [ln.split()[0] for ln in p.stdout.splitlines() if ln.strip()] else "%s: %s" % (env, NAMED_GONE)


def no_environment(config, stem):
    """v2.0.0 (part 2): why there is nothing to start an agent on, or None. What is lacking is built by a process of its own (BUILDS): a build
    takes longer than a start may. What fails here is said of this agent alone: the others start."""
    if stem not in config.agents:              # retired since it was asked for: factory-up says so
        return None
    env = config.agents[stem]["env"]
    if env != "auto":
        return None if env in ("", "-") else no_conda() or named_environment(env)
    wrong = "bin/versions.py does not load"
    try:
        import versions
        wrong = UNREAD
        if versions.there_for(config, stem):
            return no_conda()
        versions.read_state(config)
        wrong = "the building of its environment could not be begun"
        return versions.begin(config) or BUILDS
    except Exception as problem:
        return "%s (%s: %s)" % (wrong, type(problem).__name__, problem)


CLOSED = "the owner's factory down closed it"


def owners_down(config, marks, target, why):
    """Whether what was not started is so because the owner stopped it since marks were read, whichever step met it."""
    mine = [target] if target in config.agents else []
    return why == CLOSED or any(stopped(config, name) for name in [EVERYONE] + mine) or down_since(config, marks, EVERYONE, *mine)


def start_agent(config, stem, marks, run=None):
    """-> None, or why it is not up. marks: `asked` as the restart began, so a down typed since ends this start too."""
    why = halt.door(config) or no_environment(config, stem)          # a start for a job, as the door has it: nothing in a halt
    if why:
        return why
    prompt = go_on_prompt(config, stem)
    command = [os.path.join(BIN, "factory-up"), "up"] + (["--job"] if prompt else []) + [stem]
    env = {"FACTORY_ASKED": marks, "FACTORY_START_WAIT": "60"}
    if prompt:
        env["CLAUDE_ARGS"] = shlex.quote(prompt)
    code, said = (run or factory_up)(config, command[1:], env)
    if code == 3 and agentup.states().get(config.session(stem)) != agentup.CLAUDE:       # up already, or another start of it goes on
        return "another start of it had not ended after a minute, and no claude runs in its session: %s" % (said or "factory-up exit 3")
    if code in (0, 3):
        put_off(config, stem)                     # what the session before it was told, this one is told
    return None if code in (0, 3) else CLOSED if code == 5 else said or "factory-up exit %d" % code


def wait_for(check, seconds=COMES_UP, every=LOOK_EVERY):
    """-> None once check() is None, else its last answer after so many seconds."""
    end = time.monotonic() + seconds
    while True:
        wrong = check()
        if wrong is None or time.monotonic() >= end:
            return wrong
        time.sleep(every)


def restart_watcher(config, marks, run=None, wait=None):
    """The watcher ended if it is there, and started. -> None, or what went wrong: up only once a turn of its own began."""
    with contextlib.ExitStack() as turn:          # never in the middle of a line it types or a start
        if not in_no_turn(config, turn):
            return LONG_TURN
        run, wait, began = run or factory_up, wait or wait_for, time.time()
        subprocess.run(["tmux", "kill-session", "-t", "=" + watcher_session(config)], capture_output=True)
    code, said = run(config, ["begin", "watch"], {"FACTORY_ASKED": marks})
    if code != 0:
        return said or "factory-up exit %d" % code
    return wait(lambda: watcher_down(config, time.time()) or (
        None if (watcher_beat(config) or 0) >= began else "it began no turn"))


def restart_monitor(config, wait=None):
    import monitorwatch
    wait, began = wait or wait_for, time.time()
    problem = monitorwatch.owner_restart(config, by="the kit", wait=60)      # on record: the watcher's pass waits for its start
    return problem or wait(lambda: monitor_down(config, time.time()) or (
        None if (monitorwatch.heartbeat(config)[0] or 0) >= began else "it has not beaten since"))


def restart_mcp(config, marks, run=None, pause=time.sleep):
    """factory-up starts nothing on an address still taken, and says so with exit 0: the server that ended may hold it a moment
    longer, so it is asked again, and judged by its session."""
    import fleetagent
    said = ""
    for _ in range(4):                            # ended before each: factory-up says "already up" of one that hangs
        subprocess.run(["tmux", "kill-session", "-t", "=" + config.mcp["tmux_session"]], capture_output=True)
        code, said = (run or factory_up)(config, ["begin", "mcp"], {"FACTORY_ASKED": marks})
        if config.mcp["tmux_session"] in fleetagent.tmux_sessions() and code == 0:
            return None
        pause(3)
    return said or "its session is gone"


def after_repair(config, files):
    """What runs the files a repair changed is started again, where it runs, and seen to run. -> None, or what did not come
    up. bin/ is read by all three: the watcher runs it, and the monitor and the MCP server import it; monitor/ is read by the
    watcher too. After an owner's down only the monitor still runs. A watcher the owner runs in a shell is theirs to start."""
    import fleetagent
    tops = {f.split("/")[0] for f in files if not repair.is_test(f)}
    if not tops & {"bin", "monitor", "factory_mcp"}:
        return None
    with worker(config, "restarts", wait=repair.setting(config, "settle_minutes") * 60 + 1200) as got:
        if not got:
            return "a restart was still going on, so what runs these files could not be started again"
        marks, up, wrong = asked(config), fleetagent.tmux_sessions(), []
        j = repair.read_json(repair.applying_path(config), None)
        if isinstance(j, dict):                   # what a repair ended is started on the files put back too, though it is not up now
            ran, agents = set(j.get("ran") or []), {config.session(s) for s in config.agents}
            if j.get("boot") in (None, boot_id()) and (up & agents or not ran & agents):
                up |= ran                         # else the machine, or all of tmux, stopped since: the timer brings back what ran
            repair.write_json(repair.applying_path(config), dict(j, ran=sorted(up), boot=boot_id()))
        if stopped(config):                       # the rest is down: the owner's next start reads the new files
            up = {s for s in up if s == config.monitor["tmux_session"]}
        if config.monitor.get("enabled") and config.monitor["tmux_session"] in up and tops & {"bin", "monitor"}:
            wrong.append(("the monitor", restart_monitor(config)))
        if config.mcp["enabled"] and config.mcp["tmux_session"] in up and tops & {"bin", "factory_mcp"}:
            wrong.append(("the MCP server", restart_mcp(config, marks)))
        if watcher_session(config) in up and tops & {"bin", "monitor"}:
            wrong.append(("the watcher", restart_watcher(config, marks)))
        elif by_hand(config) and tops & {"bin", "monitor"}:
            repair.tell_owner(config, "watch-again", "End the watcher in your shell", "The kit's files changed (%s), and the watcher "
                              "runs in a shell of yours, which the kit does not touch: it runs the old files. End `factory watch` "
                              "there; within a minute the kit starts one in its own session, on the new ones." % ", ".join(files))
    down = stopped(config)                        # typed meanwhile: it closed what was being started, all but the monitor
    return "; ".join("%s did not come up again: %s" % (what, why) for what, why in wrong if why and not (
        down and what != "the monitor")) or None


def after_afresh(config, files):
    """after_repair in a process of its own, which reads the files as they are now: this one may hold a module as a repair left
    it, and could not start on the files put back what that module broke."""
    code, said = ended_in([sys.executable, os.path.join(BIN, "restarts.py"), "after"] + list(files), dict(os.environ, FACTORY_TOML=config.path),
                          repair.setting(config, "settle_minutes") * 60 + 1200 + TURN_SECONDS + 4 * UP_SECONDS)
    try:
        return json.loads(said.strip().split("\n")[-1])["failed"]
    except (ValueError, KeyError, TypeError, IndexError):
        return "what runs these files could not be started again (%s)" % (
            "it did not end" if code is None else said.strip()[-300:] or "exit %d" % code)


def restart_path(config):
    return at(config, "restart.json")


def under_way(config):
    """The whole restart written down and not over, or None. One that cannot be read is one: nothing new is begun beside it."""
    if not os.path.lexists(restart_path(config)):
        return None
    got = repair.read_json(restart_path(config), None)
    return got if isinstance(got, dict) and got.get("phase") in ("settle", "stop", "start") else {
        "phase": "start", "agents": (was_running(config) or {}).get("agents") or [], "asked": asked(config), "at": time.time()}


def settling(config):
    """Whether a whole restart waits for the work under way to end: no subagent is started until it has (hooks/place_count/count.py)."""
    got = under_way(config)
    return got is not None and got["phase"] == "settle" and not stopped(config)


def quiet(config):
    """Whether the watcher tells nobody anything now: a whole restart is under way. Not one the owner's down ended: the next
    worker, or the next install, takes it off the record, and an agent the owner starts meanwhile works."""
    return under_way(config) is not None and not stopped(config)


def begin(config, phase, agents, request=None, now=None, marks=None):
    """marks: `asked` as the request was looked at, where that was earlier: a down typed since ends the restart."""
    j = {"phase": phase, "agents": sorted(agents), "asked": asked(config) if marks is None else marks, "at": time.time() if now is None else now,
         "request": request}
    repair.write_json(restart_path(config), j)
    return j


def with_desk(config, lanes, now):
    """The lanes, with the desk's: the monitor has none of it, and its Stop hook leaves no mark. Its one job types and prints all along, so a
    pane that has printed nothing for a while is a turn that is over."""
    import fleetwatch
    import theloop
    out = dict(lanes)
    for stem, a in config.agents.items():
        if a["type"] == "desk" and not out.get(stem):
            t = fleetwatch.session_activity(config, stem)
            if t is not None:
                out[stem] = {"state": "idle" if now - t >= theloop.PANE_QUIET_SECONDS else "working", "last_call": t, "subs_running": 0, "pane": True}
    return out


def subagents_of(config, now):
    """The agents that are up with a subagent at work by the kit's own count, or one that has just ended: the monitor forgets one it hears nothing
    of for five minutes, as while a suite runs. The millwright's second reader is in no count: a repair filed a short while ago waits for it."""
    import places
    import roomwatch
    import seats
    up, wright = up_now(), repair.millwright(config)
    reads = [wright] if wright and config.session(wright) in up and any(p.get("state") == "filed" and halt.elapsed(config, p.get("filed_at") or 0, now) < repair.setting(
        config, "settle_minutes") * 60 for p in repair.filed(config)) else []
    if not places.enabled(config) or seats.counted(config)[2]:       # not counted, or not read: those with something in work may have one
        import board
        rec = board.load(config.vault_dir) if board.exists(config.vault_dir) else None
        return reads + [s for s in places.rooms(config) + places.inspectors(config) if config.session(s) in up and (
            rec is None or any(o["status"] == "picked" for o in places.busy(rec, s)) or s in places.inspectors(config) and places.to_rule(rec))]
    has = seats.live(config, now, silent=True)
    return reads + [s for s in places.rooms(config) + places.inspectors(config) if config.session(s) in up and (
        s in has or roomwatch.freed(config, s, now) or roomwatch.just_ended(config, s, now))]


def working_now(config):
    """-> (the agents in a turn, whether that could be read). With no monitor beating nobody can say whose turn is over: every
    agent that is up counts as in one."""
    now = time.time()
    try:
        import fleetwatch
        lanes = lanes_now(config, now)
        if lanes:                                 # one the monitor has no word of may be in its first turn: it counts as in one
            lanes = with_desk(config, fleetwatch.with_millwright_lanes(config, lanes, None, now), now)
            found = halt.sessions(config, now, lanes)
            return sorted({*found["working"], *subagents_of(config, now), *(s for s in found["idle"] if not fleetwatch.has_lane(lanes.get(s))
                                                                            and (lanes.get(s) or {}).get("state") is None or agentup.commands(config.session(s)))}), True
    except Exception as problem:                  # what reads a turn (a repair may touch it) does not load
        print("whose turn is over cannot be read: %s: %s" % (type(problem).__name__, problem), file=sys.stderr)
    up = up_now()
    return sorted(s for s in config.agents if config.session(s) in up), False


LONG_TURN = "the watcher's turn did not end within %d minutes" % (TURN_SECONDS // 60)


def in_no_turn(config, turn):
    """The lock of the watcher's turn, held in `turn` (a contextlib.ExitStack). -> whether the watcher may be ended: it is in no
    turn, or it is gone or stuck."""
    late = watcher_down(config, time.time()) if watcher_on(config) else None
    return turn.enter_context(worker(config, "turn", wait=0 if late else TURN_SECONDS)) or bool(
        late or watcher_down(config, time.time()))


def settled(config, j, ended, working, turn, pause):
    """A whole restart's wait for the turns under way, up to settle_minutes; then the watcher's own turn, held in `turn`, and
    who is working looked at again: it may have told an order or started a session meanwhile. -> how it is over, or None."""
    began = time.monotonic()
    while j["phase"] == "settle":
        how = ended()
        if how:
            return how
        late = time.monotonic() - began >= repair.setting(config, "settle_minutes") * 60
        left = working()
        if late or not left:
            if not in_no_turn(config, turn):
                return "failed", LONG_TURN
            left = working()
            if late or not left:
                j["cut"] = left
                return None
            turn.close()
        pause(LOOK_EVERY)
    if j["phase"] == "stop" and not in_no_turn(config, turn):
        return "failed", LONG_TURN
    return None


NOT_ENDED = "not ended, so what runs is the one from before"


def go_on(config, run=None, wait=None, working=None, pause=time.sleep, j=None):
    """The whole restart written down, from the step it is at. -> (state, said) once it is over, or None: a halt holds it, and
    it goes on after the resume."""
    import fleetagent
    run, wait, j = run or factory_up, wait or wait_for, j or under_way(config)
    marks = j["asked"]
    if j.get("over"):                             # the kit stopped before it was said
        return tuple(j["over"])
    if working is None:
        def working():
            left, j["read"] = working_now(config)
            return left

    def ended():
        """Whether the owner ended it: (state, said), "held" under a halt, or None. A down that a later `factory up` undid
        ended it too: what is up now is the owner's own start."""
        if stopped(config) or down_since(config, marks, EVERYONE):
            return "ended", "the owner's factory down ended it"
        if halt.door(config):
            if j["phase"] == "start":             # its sessions are ended: the watcher is there to go on after the resume
                run(config, ["begin", "watch"], {"FACTORY_ASKED": marks})
            return "held"
        return None

    def to(phase):
        j["phase"] = phase
        repair.write_json(restart_path(config), j)
    j.setdefault("cut", [])
    with contextlib.ExitStack() as turn:          # the watcher's: it starts nothing and types nothing from the last look on
        how = settled(config, j, ended, working, turn, pause)
        if how:
            return over(config, how)
        if j["phase"] == "settle":                # looked at here alone: from the next step on, sessions may be ended already
            stays = cannot_start_again(config) if ended() is None else None
            if stays:
                j["stays"] = list(stays)          # whole() has the request wait for it; on record with how it ended, or not at all
                return over(config, ("failed", "nothing was ended, as %s could not be started again: %s" % stays), stays=list(stays))
            to("stop")
        if j["phase"] == "stop":
            how = ended()
            theirs = in_use(config)               # looked at again: the turns took up to settle_minutes to end
            if how == "held":                     # nothing is ended yet: after the resume the turns under way end first again
                to("settle")
            if how or theirs:
                j["busy"] = None if how else theirs             # and whole() has one that waited for an environment go on waiting
                return over(config, how or ("failed", theirs), busy=j["busy"])
            j["asked"] = marks = asked(config)    # an agent the owner stopped and started while the turns ended is started too
            j["mcp"] = config.mcp["tmux_session"] in fleetagent.tmux_sessions()
            up = up_now()                         # and one the owner started meanwhile, which is closed with the others
            j["agents"] = sorted(set(j["agents"]) | {s for s in config.agents if config.session(s) in up and s not in config.for_one_job()})
            repair.write_json(restart_path(config), j)
            for r in requests(config):
                if r["id"] == j.get("request") and r.get("by") != "kit":
                    repair.note_try(config, "restart", [cause("factory")], r["id"], time.time())
            others = fleetagent.tmux_sessions() & {watcher_session(config), config.mcp["tmux_session"]}
            said = run(config, ["close", "--everything"])[1]
            up, there = up_now(), fleetagent.tmux_sessions()
            j["left"] = {s: said for s in config.agents if config.session(s) in up}       # what would not end is not started again
            j["left"].update({s: said for s in others & there})
            for stem in set(j["agents"]) - set(j["left"]):
                put_off(config, stem)             # what its ended session was told, the new one is told
            to("start")
    cut, left = j["cut"], j.get("left") or {}
    builds, closed = [], []
    failed, first = ["%s: %s%s" % (s, NOT_ENDED, " (%s)" % said if said else "")
                     for s, said in sorted(left.items())], time.time()
    for stem in j["agents"]:
        how = ended()
        if how:
            return over(config, how)
        if stem not in config.agents or stem in left or stopped(config, stem):
            continue
        late = time.time() - first > WHOLE_SECONDS
        if not late and not halt.door(config) and no_environment(config, stem):          # it is being built, or was tried and is tried again
            builds.append(stem)
            continue
        why = "not started: the starts before it took over %d minutes" % (WHOLE_SECONDS // 60) if late else \
            start_agent(config, stem, j["asked"], run)
        if why and owners_down(config, j["asked"], stem, why):
            closed.append(stem)
        elif why:
            failed.append("%s: %s" % (stem, why))
    for stem in builds:                           # started by a request of the kit's own once there is something to start it on
        with contextlib.suppress(repair.Refused):
            ask(config, stem, "its environment was being built as the factory was started again", by="kit")
    how = ended()
    if how:
        return over(config, how)
    began = time.time()
    code, said = run(config, ["begin", "rest"], {"FACTORY_ASKED": j["asked"]})
    how = ended()
    if how:
        return over(config, how)
    if code != 0:
        failed.append(said or "factory-up exit %d" % code)
    if config.mcp["enabled"] and j.get("mcp") and config.mcp["tmux_session"] not in fleetagent.tmux_sessions():
        why = restart_mcp(config, j["asked"], run, pause)        # the one that ended may have held its address (restart_mcp)
        if why:
            failed.append("the factory's MCP server: %s" % why)
    if watcher_on(config):
        why = wait(lambda: watcher_down(config, time.time()) or (
            None if (watcher_beat(config) or 0) >= began else "it began no turn"))
        if why:
            failed.append("the watcher: %s" % why)
    up = len(j["agents"]) - len(builds) - len(closed) - len([f for f in failed if f.split(":")[0] in j["agents"]])
    said = "%d agent%s up" % (up, "" if up == 1 else "s") + ("; %s once the environment for it is built" % ", ".join(builds) if builds else "")
    if cut:
        said += ("; still in a turn after %d minutes, and ended in it: %s" if j.get("read", True) else "; the monitor could not say "
                 "whose turn was over, so after %d minutes these were ended, in a turn or not: %s") % (
                     repair.setting(config, "settle_minutes"), ", ".join(cut))
    return over(config, ("failed", "; ".join(failed)) if failed else ("done", said))


def put_off(config, stem):
    """An agent's pick was refused for a whole restart, or the kit ended or started its session: it is told of its orders again, once a whole restart is over."""
    with contextlib.suppress(OSError):            # it is refused all the same
        repair.write_json(at(config, "put-off", stem + ".json"), {"t": time.time()})


def tell_again(config, forget):
    """The loop's pass, which runs again after the restart, forgets what it told the agents whose picks were put off: forget(stems).
    Not yet one the owner has stopped since: told of nothing, it would be started for what it knew of already."""
    try:
        found = sorted(n[:-len(".json")] for n in os.listdir(at(config, "put-off")) if n.endswith(".json"))
    except OSError:
        return
    found = [s for s in found if not stopped(config, s)]
    if found:
        forget(found)
    for stem in found:
        os.remove(at(config, "put-off", stem + ".json"))


def let_go(config):
    """A whole restart that a halt holds, or that the owner's down left behind, ended by the owner's install: the kit's files
    change under it. -> its line or None."""
    j = under_way(config)
    if j is None or not held_up(config):
        return None
    os.remove(restart_path(config))
    for r in requests(config):
        if r["id"] == j.get("request"):
            finish(config, r, "ended", "the owner's install came while the owner's halt or down held it", time.time())
    return "the restart of the factory that your halt or down held is ended by this install: `factory up`, not halted, starts what is down"


def held_up(config):
    """Whether a whole restart that is on record cannot go on: a halt, or the owner's down. With its lock held, nobody is at it."""
    return bool(halt.door(config) or stopped(config))


def over(config, how, **more):
    """One that was asked for stays on the record, with how it ended, until its request is finished (whole)."""
    if how == "held":
        return None
    j = under_way(config) or {}
    if j.get("request"):
        repair.write_json(restart_path(config), dict(j, over=list(how), **more))
    else:
        os.remove(restart_path(config))
    return how


def look_again(config, r, why, now):
    """Not a worker, and a build begun, at each turn of the watcher. -> lines."""
    r["state"], r["next"] = "asked", now + LOOK_AGAIN
    save(config, r)
    return ["%s waits: %s" % (r["id"], why)]


def wait_for_environment(config, r, stem, lacks, now):
    """A request that waits for an agent's environment. The owner is told once: where the build failed or the record cannot be read, and where it is
    not there after BUILD_LOOKS looks, as of a build that ends each time before it can say why; and once more where it is another agent's, or
    another of these reasons. -> lines."""
    kind = next((k for k in (UNREAD, NAMED_GONE, BUILDS) if k in lacks), "failed")
    r["looks"] = r.get("looks", 0) + 1
    told = r.setdefault("told", [])
    if [stem, kind] not in told and (lacks != BUILDS or r["looks"] > BUILD_LOOKS):         # a build that failed is tried again by itself, every so often
        if lacks.startswith(UNREAD):
            more = "That record is yours to put right, or to put away: it is under the factory's tools folder, in versions/."
        elif lacks.endswith(NAMED_GONE):
            more = "Make that environment, or name another in factory.toml."
        elif lacks != BUILDS:
            more = "The kit goes on trying."
        else:
            more = "It was not there at %d looks, %d minutes apart. The last lines of versions/work.log, under the factory's tools folder, say how " \
                "far it comes." % (r["looks"], LOOK_AGAIN // 60)
        repair.tell_owner(config, "no-environment-%s-%d" % (r["id"], len(told) + 1), "%s has no environment to start on" % stem, "%s was to be started again (%s), "
                          "and there is nothing to start %s on: %s.\n\n%s The kit starts %s once there is an environment." % (
                              "The whole factory" if r["target"] == "factory" else stem, r["why"], stem, lacks, more,
                              "the factory again" if r["target"] == "factory" else stem))
        told.append([stem, kind])
    return look_again(config, r, lacks, now)


def do(config, r, now=None):
    """One request, checked again and carried out. -> lines."""
    now = time.time() if now is None else now
    target = r["target"]
    if halt.door(config):
        return ["%s waits for the resume" % r["id"]]
    marks = asked(config)                         # before the check: a down typed after it is seen by the start
    try:
        judge(config, r, now)
    except repair.Refused as problem:
        if isinstance(problem, Busy) and r.get("looks"):       # it waits for an environment, and the owner may have been told that it does
            return look_again(config, r, str(problem), now)
        return finish(config, r, "refused", str(problem), now)
    if target == "factory":                       # looked at before anybody waits for the turns to end
        stem, lacks = cannot_start_again(config) or (None, None)
    else:
        stem, lacks = target, no_environment(config, target) if target in config.agents else None
    if lacks:                                     # no session is ended for that, and no try is counted: started once there is something to start on
        return wait_for_environment(config, r, stem, lacks, now)
    r["state"] = "doing"
    save(config, r)
    if r.get("by") != "kit" and target != "factory":       # that one counts once its sessions are ended (go_on)
        repair.note_try(config, "restart", [cause(target)], r["id"], now)
    if target == "factory":
        begin(config, "settle", (was_running(config) or {}).get("agents") or [
            s for s in config.agents if config.session(s) in up_now() and s not in config.for_one_job()], r["id"], now, marks)
        return whole(config)
    if target == "watcher":
        wrong = restart_watcher(config, marks)
    elif target == "monitor":
        wrong = restart_monitor(config)
    else:
        import fleetagent
        said = ""
        if config.session(target) in fleetagent.tmux_sessions():
            said = factory_up(config, ["close", target])[1]
        wrong = no_start(config, target) or (
            NOT_ENDED + (" (%s)" % said if said else "") if config.session(target) in up_now() else start_agent(config, target, marks))
    if wrong and halt.door(config):               # a halt came in the middle: asked again after the resume, the same one try
        r["state"] = "asked"
        save(config, r)
        return ["%s waits for the resume" % r["id"]]
    if wrong and target != "monitor" and owners_down(config, marks, target, wrong):
        return finish(config, r, "ended", CLOSED, time.time())
    return finish(config, r, "failed" if wrong else "done", wrong or "it is up again", time.time())


def whole(config):
    """The whole restart under way, on to its end, and the request it was asked by. -> lines."""
    j = under_way(config)
    try:
        got = go_on(config, j=j)
    except Exception as problem:                  # again at the next look, a few times: while it is on record nobody works
        j = under_way(config) or j
        j["fails"] = (j.get("fails") or 0) + 1
        if j["fails"] < WHOLE_TRIES:
            repair.write_json(restart_path(config), j)
            raise
        got = over(config, ("failed", "the kit's own fault, %d times: %s: %s" % (j["fails"], type(problem).__name__, problem)))
    if got is None:
        return ["the restart of the factory waits for the resume"]
    mine = [r for r in requests(config) if r["id"] == (j or {}).get("request")]
    if got[0] == "failed" and (not mine or (j or {}).get("phase") == "start"):       # the millwright may be one that is down
        repair.tell_owner(config, "start-failed", "The factory did not come up whole", "%s Not up: %s." % (
            "The factory was started again as %s asked (%s)." % (mine[0].get("by") or "it", mine[0]["why"]) if mine else
            "After the machine was started again the kit brought back what was running before.", got[1]))
    failed, lines = None, ["the factory was brought back: %s: %s" % tuple(got)]
    if mine:
        try:
            now, lacks, busy = time.time(), (j or {}).get("stays"), (j or {}).get("busy") or got[1] == LONG_TURN and LONG_TURN
            if lacks:
                lines = wait_for_environment(config, mine[0], *lacks, now)
            elif busy and mine[0].get("looks"):
                lines = look_again(config, mine[0], busy, now)
            else:
                lines = finish(config, mine[0], got[0], got[1], now)
        except Exception as problem:              # off the record all the same: while it is on it, nobody works
            failed = problem
    if (j or {}).get("phase") == "start" and got[0] in ("done", "failed"):       # one that waited for an environment is done with it
        for r in requests(config):
            if r["target"] == "factory" and r["state"] == "asked" and r["at"] <= j["at"]:
                with contextlib.suppress(OSError):
                    lines += finish(config, r, got[0], "the whole factory was started again meanwhile: %s" % got[1], time.time())
    with contextlib.suppress(FileNotFoundError):
        os.remove(restart_path(config))
    if failed:
        raise failed
    return lines


# ---------------------------------------------------------------- the worker

def pending(config, now=None):
    """The kinds of work the kit has to do now."""
    import kitreport
    now = time.time() if now is None else now
    out = []
    halted, installing = halt.door(config), repair.installing(config, now)
    if os.path.lexists(repair.applying_path(config)) and not repair.not_whole(config):
        return ["repairs"]                        # half applied, or being applied: nothing is started on that kit
    if os.path.lexists(repair.applying_path(config)) or not installing and any(
            p.get("state") == "undo" or p.get("state") == "read" and not halted and not repair.half_installed(config)
            for p in repair.filed(config)):
        out.append("repairs")
    if not halted and not installing and (quiet(config) or any(
            r["state"] == "doing" or r["state"] == "asked" and (r.get("next") or 0) <= now for r in requests(config))):
        out.append("restarts")
    import together
    if not halted and not installing and together.waiting(config):
        out.append("together")
    try:
        import tracker
        if tracker and kitreport.due(config, now):
            out.append("reports")
    except ImportError:
        pass
    return out


def spawn(config, kind):
    """The worker for one kind, in a session of its own, so ending the watcher's does not end it. -> whether one was started:
    not beside one at work."""
    with worker(config, kind) as got:
        if not got:
            return False
    log = at(config, "work.log")
    env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE", "CLAUDE_ARGS", "CLAUDECODE")}         # the last from tmux's server
    env["FACTORY_TOML"] = config.path
    with open(log, "a", encoding="utf-8") as h:
        subprocess.Popen([sys.executable, "-B", os.path.abspath(__file__), "work", kind], stdout=h, stderr=h,
                         stdin=subprocess.DEVNULL, start_new_session=True, cwd=config.root, env=env)
    return True


def whole_again(config, out):
    """A half-applied repair put back first. -> whether the kit is whole; where it cannot be, the owner is told, once."""
    path = repair.not_whole_path(config)
    try:
        out += repair.recover(config, after=lambda files: after_afresh(config, files))
    except Exception as problem:
        out.append("a repair stopped half way could not be put back: %s" % problem)
        if not os.path.exists(path):
            repair.tell_owner(config, "kit-not-whole", "The installed kit is not whole", "A repair was stopped half way, and the "
                              "kit could not put its files back: %s.\n\nNo repair is applied, and nothing is merged or pushed, until it can. `factory verify` "
                              "names the files that differ from the release; installing the release again puts them right." % problem)
            repair.write_json(path, {"said": str(problem)})
        return False
    if os.path.exists(path):
        os.remove(path)
    return True


def put_back(config, p):
    """A repair the millwright said did not mend it, taken out; one that cannot be stays, and the millwright and the owner are
    told. -> lines."""
    try:
        lines = repair.undo(config, p["id"], after=lambda files: after_afresh(config, files))
    except repair.Refused as problem:
        if repair.installing(config):
            return ["%s waits: %s" % (p["id"], problem)]
        return stays(config, p, str(problem))
    repair.tell_undone(config, p)
    return lines


def stays(config, p, why):
    on = any(r["proposal"] == p["id"] for r in repair.repairs(config))
    p["state"], p["why"] = "applied" if on else "undone", why
    if on:                                        # still there: it can be reported, or found wanting again
        p.pop("seen", None), p.pop("not_fixed", None)
    repair.save(config, p)
    text = "Repair %s (%s) did not mend its fault, and the kit could not take it out: %s." % (p["id"], p["fault"], why)
    repair.tell_millwright(config, "repair-%s-stays" % p["id"], "Repair %s is not put back" % p["id"], text + "\n\nLook for the "
                           "cause again.")
    if on:
        repair.tell_owner(config, "repair-%s-stays" % p["id"], "Repair %s could not be taken out" % p["id"], text + "\n\nIt is "
                          "still on the installed kit. `factory repair undo %s` takes it out once that is put right; an install "
                          "replaces it." % p["id"])
    return ["%s is not put back: %s" % (p["id"], why)]


def trouble(config, pid, problem):
    """A repair the kit could not work on (a full disk, a file it cannot read): again at the next look, twice, then no more.
    -> lines."""
    why = "%s: %s" % (type(problem).__name__, problem)
    p = repair.read_json(repair.proposal_path(config, pid), None)
    if not isinstance(p, dict) or p.get("state") not in ("read", "undo"):
        return ["%s: %s" % (pid, why)]
    p["troubles"] = (p.get("troubles") or 0) + 1
    if isinstance(problem, repair.Refused) or p["troubles"] >= repair.CARRY_TRIES:
        return stays(config, p, why) if p["state"] == "undo" else repair.refused(config, p, why, time.time())
    repair.save(config, p)
    return ["%s: %s" % (pid, why)]


def unable(config, r, why):
    """A request the kit could not carry out for a fault of its own (a mark it cannot read): again at the next look, twice, then
    no more. -> lines."""
    if under_way(config):                         # a whole restart counts by itself (whole)
        return ["%s: %s" % (r["id"], why)]
    r["fails"] = (r.get("fails") or 0) + 1
    if r["fails"] >= repair.CARRY_TRIES:
        return finish(config, r, "failed", "the kit's own fault, %d times: %s" % (r["fails"], why), time.time())
    save(config, r)
    return ["%s: %s" % (r["id"], why)]


def work(config, kind):
    """What waits of one kind. -> lines."""
    import kitreport
    with worker(config, kind) as got:
        if not got:
            return []
        out = []
        if kind == "repairs":
            if not whole_again(config, out):
                return out
            for p in repair.filed(config):
                try:
                    if p.get("state") == "undo":
                        out += put_back(config, p)
                    elif p.get("state") == "read":
                        out += repair.carry(config, p["id"], after=lambda files: after_afresh(config, files))
                except Exception as problem:      # this one's: the others go on
                    if not os.path.lexists(repair.applying_path(config)):
                        out += trouble(config, p["id"], problem)
                        continue
                    out.append("%s: %s: %s" % (p["id"], type(problem).__name__, problem))
                    if not whole_again(config, out):        # it says whether this one is tried again
                        break
        elif kind == "restarts" and repair.installing(config):
            pass
        elif kind == "restarts":
            if quiet(config):
                out += whole(config)
            for r in requests(config):
                if r["state"] == "doing" and not quiet(config):       # the machine stopped in the middle of it: asked again
                    r["state"] = "asked"
                if r["state"] == "asked" and (r.get("next") or 0) <= time.time():
                    try:
                        out += do(config, r)
                    except Exception as problem:  # this one's: the others go on
                        out += unable(config, r, "%s: %s" % (type(problem).__name__, problem))
        elif kind == "reports":
            out += kitreport.send(config)
        elif kind == "together" and not repair.installing(config):
            import together
            out += together.work(config)
        return out


# ---------------------------------------------------------------- the watcher's part

def one_watcher(config, wait=15):
    """The lock the watcher's loop holds while it runs, so there is never a second beside it (one in the owner's shell, one in
    its session). -> the open file to keep, or None: another runs."""
    os.makedirs(repair.folder(config), exist_ok=True)
    h = open(at(config, "watch.lock"), "a", encoding="utf-8")
    if agentup.lock(h.fileno(), wait):
        return h
    h.close()
    return None


def watch_over(config, now, spawn=None, up=None, loop=True):
    """Each turn of the watcher, halted or not: what is to be up is written down; the kit's work is begun; and, unless the
    factory is halted, the millwright is started again when it is down, and told of any other agent that is. -> lines."""
    spawn = spawn or globals()["spawn"]
    out = []
    try:
        sessions = up_now() if up is None else up
        want = note_running(config, now, sessions, loop)
        out += repair.send_unsent(config)
        if halt.door(config) is None and not quiet(config) and not repair.installing(config, now):
            out += keep_millwright(config, now, want, sessions)
            out += tell_down(config, now, want, sessions)
            out += repair.tell_half_installed(config)
    except Exception as problem:                  # a repair may have broken what these read: it must still come off
        out.append("the look at what is down failed: %s: %s" % (type(problem).__name__, problem))
    for kind in pending(config, now):
        if spawn(config, kind):
            out.append("the kit's worker for %s is started" % kind)
    return out


def keep_millwright(config, now, want, sessions):
    stem = repair.millwright(config)
    path = at(config, "millwright.json")
    if stem is None or stem not in want:
        return []
    st = repair.read_json(path, None) or {"tries": [], "told": False}
    last = st["tries"][-1] if st["tries"] else None
    if config.session(stem) in sessions:
        if last is not None and now - last >= STAYS_SECONDS:      # up, and still up: one that starts and ends again is not
            os.remove(path)
        return []
    if agent_down(config, stem, now)[1]:          # something of the owner's is in its session: Health names it
        return []
    if last is not None and now - last < (AGAIN_SECONDS if len(st["tries"]) <= TOLD_TRIES and not st["told"] else SELDOM_SECONDS):
        return []
    try:
        ask(config, stem, "the millwright is down", by="kit", now=now)
    except repair.Refused as problem:             # asked for already, or the owner's is in the way: no start, so no try
        return ["the millwright is down: %s" % problem]
    out = ["the millwright is down: started again"]
    if len(st["tries"]) >= TOLD_TRIES and not st["told"]:
        st["told"] = True
        alarm(config, "millwright-down", "The millwright does not come up", "The kit started it %d times and it is still down: "
              "factory up %s says why. The kit goes on trying, every %d hours." % (len(st["tries"]), stem, SELDOM_SECONDS // 3600))
        out.append("the millwright does not come up: the owner is told")
    st["tries"] = (st["tries"] + [now])[-10:]
    repair.write_json(path, st)
    return out


def alarm(config, slug, subject, text):
    """The owner's letter, and watch.alarm_cmd with its subject."""
    import fleetwatch
    repair.tell_owner(config, slug, subject, text)
    if config.watch.get("alarm_cmd"):
        fleetwatch.run_alarm_cmd(config.watch["alarm_cmd"], subject)


def tell_down(config, now, want, sessions):
    """One letter in issues for each time an agent goes down and stays down DOWN_SECONDS, and for a monitor the watcher has
    given up on: nobody else would ask for its restart."""
    import monitorwatch
    import roomwatch
    path = at(config, "down.json")
    st = repair.read_json(path, None) or {}
    down = {s for s in want if s != repair.millwright(config) and config.session(s) not in sessions and not (
        (config.agents.get(s) or {}).get("type") == "room" and roomwatch.has_it(config, s, now))}
    stop = (monitorwatch.read_state(config).get("stop") or {}) if config.monitor.get("enabled") else {}
    if stop.get("refused"):
        down.add("monitor")
    new = {s: dict(st.get(s) or {"since": now, "told": False}) for s in down}
    out = []
    for s in sorted(new):
        if new[s]["told"] or (s != "monitor" and halt.elapsed(config, new[s]["since"], now) < DOWN_SECONDS):
            continue
        new[s]["told"] = True
        repair.tell_millwright(config, "%s-down" % s.replace("_", "-"), "%s is down" % s,
                               "%s has been down since %s, and the owner did not stop it. Look at why. `factory repair restart %s "
                               "--why \"<one line>\"` has the kit start it again; its cause is a fault to report." % (
                                   s, repair.stamp(new[s]["since"]), s), asking="a reply: what brought it down")
        out.append("%s is down: the millwright is told" % s)
    if new != st:
        repair.write_json(path, new)
    return out


def status_lines(config):
    import kitreport
    out = []
    j = under_way(config)
    if j:
        out.append("the whole factory is being started again (%s)" % {
            "settle": "the work under way ends first", "stop": "its sessions are being ended", "start": "its sessions are being "
            "started"}[j["phase"]] + (": held by the halt" if halt.door(config) else ""))
    out += ["restart %s waits: %s (%s)" % (r["id"], r["target"], r["why"]) for r in requests(config) if r["state"] == "asked"]
    return out + kitreport.status_lines(config)


def main(argv):
    if argv[:1] != ["after"] and (len(argv) != 2 or argv[0] != "work" or argv[1] not in KINDS):
        print("usage: restarts.py work %s | after <file>..." % "|".join(KINDS), file=sys.stderr)
        return 2
    import fleetlib
    why = "CLAUDECODE is set" if "CLAUDECODE" in os.environ else fleetlib.owner_shell_refusal()
    if why:                                       # the kit's own process, never an agent's
        print("restarts.py: refused: %s" % why, file=sys.stderr)
        return 2
    config = fleetlib.config()
    if argv[0] == "after":
        print(json.dumps({"failed": after_repair(config, argv[1:])}))
        return 0
    code = 0
    try:
        lines = work(config, argv[1])
    except Exception as problem:                  # said, and the next look goes on: what was half done is on the record
        lines, code = ["the kit's work on %s failed: %s: %s" % (argv[1], type(problem).__name__, problem)], 1
    for line in lines:
        print("%s %s" % (time.strftime("%Y-%m-%d %H:%M"), line), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
