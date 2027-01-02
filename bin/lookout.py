"""lookout.py -- v2.0.0 (part 6, K1): what starts the watcher again. Standard library only.

The watcher is a tmux session; when it dies, nothing in the factory moves and nothing says so. The system's own timer runs one
look here each minute, as the owner's user and never as root (`factory put-together` installs it):

  - the watcher down, or stuck: started again. Three times in an hour, then the owner is told and it is tried every 15 minutes
  - none of the factory's sessions there, the machine having been started again: what was running before is brought back, by
    the record the watcher keeps (restarts.running_path), step by step (restarts.go_on)
  - the kit's work that waits with no watcher to begin it, a half-applied repair first of all: begun

Never while the owner has stopped or halted the factory, never before the owner first started it, and never in an install's
window. It reads only modules no repair may touch, so no repair can take it down.

    python3 bin/lookout.py --config <factory.toml>        one look; a line for what it did, nothing when all is well
"""
import os
import sys
import time
import tomllib
import types

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)
if __name__ == "__main__":
    sys.path[:0] = [p for p in (BIN, os.path.join(KIT, "hooks")) if p not in sys.path]

import repair  # noqa: E402
import restarts  # noqa: E402
import together  # noqa: E402

HOUR = 3600
STARTS_AN_HOUR = 3
AGAIN_SECONDS = 900
STUCK_LOOKS = 300              # a watcher that looks stuck is so this long before it is ended: a machine that slept wakes late


def state_path(config):
    return restarts.at(config, "lookout.json")


def take_env(path):
    """The search path and places the watcher ran with: a timer's own are bare, and an agent's environment needs conda. Before the settings are
    read and checked: their paths may begin with a variable."""
    import factory_config
    with open(path, "rb") as h:
        raw = tomllib.load(h)
    layout = dict(factory_config.DEFAULTS["layout"], **raw.get("layout") or {})
    root = os.path.realpath(os.path.join(os.path.dirname(os.path.realpath(path)), os.path.expanduser(str((raw.get("project") or {}).get("root") or "."))))
    there = types.SimpleNamespace(raw=raw, layout=layout, root=root, at_root=lambda p: factory_config.Config.at_root(there, p))
    tools = there.at_root(layout["tools_dir"])
    if "$" in tools:                              # what was running is written down there, the variable too
        raise ValueError("layout.tools_dir is %s, and that variable is not set in the timer's shell: write the path out in factory.toml" % tools)
    kept = restarts.env_kept(there)
    ran = restarts.was_running(there) or together.read_state(there) or {}          # before its first start: the owner's command's
    for k, v in (ran.get("env") or {}).items():
        if k in kept and isinstance(v, str):
            os.environ[k] = v


def nothing_there(config, ran, sessions):
    """Whether the machine, or the whole of tmux, was started again since: none of the factory's sessions is there."""
    ours = {config.session(s) for s in config.agents} | {restarts.watcher_session(config)}
    return not ours & set(sessions) and (ran.get("boot") != restarts.boot_id() or not sessions)


def look(config, now=None, spawn=None, start=None, sessions=None):
    """One look, under the lock of whatever else starts things (a repair, a restart, an install): with one of them at work it
    is theirs. The work that waits is begun once the lock is let go. -> lines."""
    begin, out = [], []
    with restarts.worker(config, "restarts") as free:
        if free:
            out = looked(config, now, begin, start, sessions)
    for kind, line in begin:
        if (spawn or restarts.spawn)(config, kind) and line:
            out.append(line)
    return out


def going_on(config, now, up, ours=False):
    """The millwright's list, where it lies still. `ours`: only the kit's own reminder, where a watcher tells of every other letter."""
    if ours and "-go-on-" not in os.path.basename(together.owed(config) or "-go-on-"):
        together.owe(config, None)                # an older one: the watcher tells of it
    if config.session(repair.millwright(config)) in up:
        together.go_on(config, now)
    else:
        together.woken(config, now)
    together.tell_again(config, now)


def looked(config, now, later, start, sessions):
    """later: a list the kinds of work to begin are put in, each with its line or None."""
    import fleetagent
    import fleetkit
    now = time.time() if now is None else now
    start = start or (lambda: restarts.restart_watcher(config, marks, wait=lambda check: None))
    st = repair.read_json(state_path(config), None) or {}
    st["t"] = now
    marks = restarts.asked(config)                # before every check: a down typed after one is seen by the start
    out = []
    ran = restarts.was_running(config)
    sessions = fleetagent.tmux_sessions() if sessions is None else sessions
    down = restarts.watcher_down(config, now, sessions) if restarts.watcher_on(config) else None
    window = fleetkit.open_window(config)
    half = os.path.lexists(repair.applying_path(config)) and not repair.not_whole(config)
    if ran is None or not restarts.watcher_on(config):
        out += repair.send_unsent(config)         # the watcher's to do, once there is one
    building = together.going(config) and not restarts.no_start(config)         # being put together: no watcher yet, or never one
    if building and (ran is None and not (half and down is not None) or not restarts.watcher_on(config)):
        import halt
        if not halt.door(config) and not repair.installing(config, now) and not together.held_by_usage(config, now):
            up = fleetagent.agents_up(sessions)
            out += restarts.keep_millwright(config, now, [repair.millwright(config)], up)       # nobody else goes on with it
            going_on(config, now, up)
        later += [(kind, None) for kind in restarts.pending(config, now)]
    elif not restarts.watcher_on(config):         # nobody else begins the kit's work here
        if not restarts.no_start(config) or half:
            later += [(kind, None) for kind in restarts.pending(config, now)]
        if together.alone(config) and not restarts.no_start(config):
            together.tell_again(config, now)
    elif half and down is not None:               # first of all: nothing is started on a kit half written
        later.append(("repairs", "a repair the machine stopped half way is put back"))
    elif ran is None or down is None or restarts.no_start(config) or (window is not None and window[3] > now):
        st.pop("stuck", None)
        if ran is None and together.read_state(config) is not None and not restarts.no_start(config):      # put together, not started yet:
            later += [(kind, None) for kind in restarts.pending(config, now)]                      # what the millwright asks for is done all the same
            together.tell_again(config, now)
        if down is None and st.get("told") and now - max(st.get("starts") or [0]) > HOUR:
            st.pop("told")
    elif restarts.quiet(config):
        later.append(("restarts", "the restart under way goes on"))
    elif restarts.watcher_session(config) in sessions and now - st.setdefault("stuck", now) < STUCK_LOOKS:
        pass                                      # late, not gone: looked at again
    else:
        starts = [t for t in st.get("starts") or [] if now - t < HOUR]
        if len(starts) < STARTS_AN_HOUR or now - starts[-1] >= AGAIN_SECONDS:
            if len(starts) >= STARTS_AN_HOUR and not st.get("told"):
                st["told"] = now
                restarts.alarm(config, "watcher-down", "The watcher does not stay up", "The kit started it %d times in the last "
                               "hour and it is down again (%s): the factory does not move without it. `factory watch --once` says "
                               "what stops it. The kit goes on trying, every %d minutes." % (len(starts), down, AGAIN_SECONDS // 60))
            st["starts"] = (starts + [now])[-20:]
            st.pop("stuck", None)
            repair.write_json(state_path(config), st)
            if nothing_there(config, ran, sessions):
                restarts.begin(config, "start", ran.get("agents") or [], now=now)
                later.append(("restarts", None))
                out.append("nothing of the factory was there: what was running before is brought back")
            else:
                wrong = start()
                out.append("the watcher was down (%s): %s" % (down, "not started: %s" % wrong if wrong else "started again"))
        later += [(kind, None) for kind in restarts.pending(config, now) if (kind, None) not in later]
    if building and ran is not None and restarts.watcher_on(config) and not half and not (window is not None and window[3] > now):
        import halt                               # the owner started the factory before its list was done
        if not halt.door(config) and not repair.installing(config, now) and not together.held_by_usage(config, now):
            going_on(config, now, fleetagent.agents_up(sessions), ours=True)
    repair.write_json(state_path(config), st)
    return out


def main(argv):
    if len(argv) != 2 or argv[0] != "--config":
        print("usage: lookout.py --config <factory.toml>", file=sys.stderr)
        return 2
    os.environ["FACTORY_TOML"] = argv[1]
    import fleetlib
    try:
        take_env(argv[1])                         # before the settings are read, which the next line does already
        why = "CLAUDECODE is set" if "CLAUDECODE" in os.environ else fleetlib.owner_shell_refusal()
        if why:                                   # the timer's, never an agent's
            print("lookout.py: refused: %s" % why, file=sys.stderr)
            return 2
        config = fleetlib.config()
        with restarts.worker(config, "lookout") as got:
            lines = look(config) if got else []
    except Exception as problem:
        print("%s lookout: %s: %s" % (time.strftime("%Y-%m-%d %H:%M"), type(problem).__name__, problem), file=sys.stderr)
        return 1
    for line in lines:
        print("%s %s" % (time.strftime("%Y-%m-%d %H:%M"), line), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
