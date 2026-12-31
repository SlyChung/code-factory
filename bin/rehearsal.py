#!/usr/bin/env python3
"""rehearsal.py -- V20 (K4): a throwaway factory to rehearse a release on, beside any real one, and the checklist read
off its own records. The owner's, from his own shell. Standard library only.

  factory rehearsal make [--dir D] [--prefix P] [--port N] [--release vN.N.N] [--no-start] [--apply] [--yes]
  factory rehearsal remove [--dir D] [--apply]
  factory rehearsal read [--dir D]

make: the kit's sample project (examples/toy-factory) in its own folder (default ~/factory-rehearsal), its own tmux
sessions (launcher.session_prefix, default `rehearsal-`), its own monitor port (default 8776) and factory MCP server
port (the next one), the cheapest model for every agent and subagent, and a board of four small orders. Then
`factory apply kit <release>` and `factory up` on it, unless --no-start. It refuses, before anything is made, a folder
that is not empty or nests with a registered factory's, a name another factory is registered under, a session prefix
any tmux session or registered factory already uses, and a port in use or set for a registered factory. It reads the
machine's registry and each registered factory's factory.toml, read only, and nothing else of any factory; it writes
none of them. The owner's rulings of 2026-12-05 (#48): it runs from a second clone of the kit, and refuses the checkout
a registered factory runs on; and before `apply kit` and `up` start the rehearsal's sessions it says they spend the
account's usage, shows the rehearsal's usage gate and pace line, and asks (--yes: no question). Without a terminal and
without --yes it refuses before it makes anything; --no-start starts no session and asks nothing. The third review
of #48: it refuses a prefix another rehearsal's marker names (in the folder beside this one, or the default), and,
when it is to start the rehearsal, an agent's Bash tool that would find another `factory` than this clone's once
Claude Code has read the owner's rc file (own_factory.py).

remove: only a folder `make` wrote its marker in. Every tmux session under its prefix, its slug's state outside the
folder (the drain's, the monitor's history and socket, the environments' logs), its Claude Code project folders, its
entry in the machine's registry, its merge trigger and its seal command (sudo, each only if there), then the folder.

read: each row of the checklist, `seen <date>`, `not seen`, `seen to fail <date>: <why>`, or `yours to see: <how>`
where no record holds the answer.

Without --apply, make and remove print every step and change nothing. Exit 0 ok, 2 refused (nothing changed), 1 error.
"""
import datetime
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import time

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT, "hooks"))
sys.path.insert(0, os.path.join(KIT, "bin"))

PYTEST = "8.4.2"                                 # what the toy factory's suites run with
MARKER = ".rehearsal.json"
DEFAULT_DIR = "~/factory-rehearsal"
DEFAULT_PREFIX = "rehearsal-"
DEFAULT_PORT = 8776
DEFAULT_RELEASE = "v2.0.0"
CHEAPEST = "haiku"
TRADE = "workshop"
V19_7_SIGNED = os.path.join(KIT, "docs", "build", "v19.7", "files.sha256")   # the charters v19.7 signed, by hash
CLEAR_SESSION_SECONDS = 600          # a clear took when its agent's next session began within this long (the loop's
                                     # own check, theloop.CLEAR_CHECK_MINUTES)

# the board make leaves: one goal, two tasks, four small orders (each task's tests, then its code)
SEED = [
    ["add", "phase", "1"],
    ["sign", "1", "open"],
    ["add", "goal", "p1-toy1", "Light parts and priced lists"],
    ["add", "task", "p1-toy1", "List the parts lighter than a weight", "--component", "widgets"],
    ["add", "requirement", "t1", "widgets.lighter_than(w) returns every part in the catalog lighter than w grams."],
    ["add", "task", "p1-toy1", "Total a list of parts", "--component", "gadgets"],
    ["add", "requirement", "t2", "gadgets.total(parts) returns the sum of the parts' prices, 0 for an empty list."],
]
ORDERS = [                           # each is two orders, its tests and then its code (v19.2, K4)
    ("t1", "light-parts", "--covers", "t1-r1", "--text", "widgets.lighter_than, in widgets/widgets.py."),
    ("t2", "price-totals", "--covers", "t2-r1", "--text", "gadgets.total, in gadgets/gadgets.py."),
]

ROWS = (
    ("kit", "Each agent's own shell finds this clone's `factory`", "a rehearsal whose agents' shells find another kit "
                                                                 "has not exercised v20 (the fifth review of #48)"),
    ("clear", "A real /clear gives the monitor's lane a new session id", "every clear is judged by it (v19.2)"),
    ("error", "A turn that ends on an error or a usage limit reads idle on the lane",
     "a stopped agent is found by it (v19.2)"),
    ("typed", "A line typed into a session mid-turn waits for the turn's end", "a clear owed is typed on that belief"),
    ("loop", "One order goes picked, done, verdict, clear, next order, with no hand on it", "the loop, end to end"),
    ("denial", "A denial reaches the agent once, and a second makes the order stuck", "v19.2's rule"),
    ("planner", "A spec commit gives the planner one job and one start", "v19.3"),
    ("inspector", "The inspector rules without reading code in its own session", "v19.4"),
    ("screens", "Each screen draws from the rehearsal's record", "v19.5"),
    ("pace", "At the pace line a new order is not told or picked, a picked one runs to its verdict, and picking resumes "
             "without a hand on it", "v19.6"),
    ("probe", "The probe records a start size for every subagent type, and Health names none as unmeasured", "v19.6"),
    ("charter", "Each agent starts on v19.7's charter and reads its upgrade note once", "v19.7"),
    ("halt", "`factory halt`, an hour, `factory resume`: the ledger holds no model call from the grace's end to the "
             "resume", "V20, the halt addendum"),
)
YOURS = {
    "error": "end a turn at a usage limit (or stop the network a moment) and watch its lane on the monitor's Lanes",
    "typed": "type a line into a working session's pane and see it wait for the turn's end",
    "inspector": "watch the inspector's session while it rules: its subagents read the code, it does not",
    "screens": "open each of the monitor's screens on the rehearsal's port and match it to `factory board show`",
}


class Refused(Exception):
    pass


# ---------------------------------------------------------------- what is already on the machine

def read_registry(dispatch_dir):
    """{slug: entry} of every factory registered on the machine; none when there is no registry. Unreadable: refused."""
    path = os.path.join(dispatch_dir, "factories.json")
    try:
        with open(path, encoding="utf-8") as h:
            data = json.load(h)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise Refused("the machine's registry %s cannot be read (%s): it cannot be told what is in use" % (path, e))
    if not isinstance(data, dict) or not isinstance(data.get("factories"), dict):
        raise Refused("the machine's registry %s has no factories table: it cannot be told what is in use" % path)
    return data["factories"]


def registered_settings(registry):
    """[(slug, root, prefix, sessions, monitor port, mcp port)] of each registered factory, from its own factory.toml;
    sessions: every tmux session it runs (its agents, the watcher, the MCP server, the monitor)."""
    import factory_config
    out = []
    for slug, entry in sorted(registry.items()):
        path = entry.get("config") if isinstance(entry, dict) else None
        try:
            c = factory_config.load(path)
        except Exception as e:                       # fails closed: a factory whose names cannot be read may be any
            raise Refused("factory %s's settings (%s) cannot be read (%s): its sessions and ports cannot be told"
                          % (slug, path, e))
        prefix = c.launcher["session_prefix"]
        sessions = sorted({prefix + stem for stem in c.agents} | {prefix + "watch", prefix + "fresh", prefix + "usage-check",
                                                                   c.mcp["tmux_session"], c.monitor["tmux_session"]})
        out.append((slug, c.root, prefix, sessions, c.monitor["port"], c.mcp["port"]))
    return out


def tmux_sessions(tmux="tmux"):
    """The names of every tmux session running; none with no server. tmux not installed: none."""
    try:
        r = subprocess.run([tmux, "list-sessions", "-F", "#{session_name}"], capture_output=True, text=True, timeout=20)
    except FileNotFoundError:
        return []
    return [s for s in r.stdout.split()] if r.returncode == 0 else []


def port_free(port, host="127.0.0.1"):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((host, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def nested(a, b):
    a, b = os.path.realpath(a), os.path.realpath(b)
    return a == b or a.startswith(b + os.sep) or b.startswith(a + os.sep)


def slug_for(root):
    """The slug `factory init` gives a folder's name."""
    return re.sub(r"[^a-z0-9]+", "_", os.path.basename(root).lower()).strip("_") or "factory"


def other_rehearsals(root):
    """[(marker path, prefix)] of the rehearsals make made in the folders beside root and in the default folder, root's
    own left out. Only a marker that is there is opened."""
    folders = set()
    parent = os.path.dirname(os.path.abspath(root))
    try:
        folders.update(os.path.join(parent, n) for n in os.listdir(parent))
    except OSError:
        pass
    folders.add(os.path.abspath(os.path.expanduser(DEFAULT_DIR)))
    out = []
    for folder in sorted(folders):
        path = os.path.join(folder, MARKER)
        if os.path.realpath(folder) == os.path.realpath(root) or not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as h:
                marker = json.load(h)
        except (OSError, ValueError):
            continue
        if isinstance(marker, dict) and isinstance(marker.get("prefix"), str):
            out.append((path, marker["prefix"]))
    return out


def refusals(root, prefix, ports, dispatch_dir, sessions=None, free=port_free, kit=KIT):
    """-> [why] make refuses; empty when nothing collides. kit: the checkout this runs from (the owner's ruling of
    2026-12-05: a registered factory's own checkout never rehearses, so it never moves under a running factory)."""
    out = []
    if os.path.exists(root) and (not os.path.isdir(root) or os.listdir(root)):
        out.append("%s is there and not empty: the rehearsal is made only in a new folder" % root)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", prefix):
        out.append("the prefix %r may hold only letters, digits, _ and -" % prefix)
    registry = read_registry(dispatch_dir)
    slug = slug_for(root)
    for other, entry in sorted(registry.items()):
        theirs = entry.get("kit") if isinstance(entry, dict) else None
        if (isinstance(theirs, str) and os.path.realpath(theirs) == os.path.realpath(kit)) or (
                isinstance(entry, dict) and isinstance(entry.get("root"), str) and nested(kit, entry["root"])):
            out.append("factory %s runs on this kit's checkout (%s): clone the kit elsewhere (git clone %s "
                       "<another folder>) and rehearse from that clone, so this one never moves under the factory" % (
                           other, os.path.realpath(kit), os.path.realpath(kit)))
    for other, other_root, other_prefix, other_sessions, *other_ports in registered_settings(registry):
        if other == slug:
            out.append("a factory is registered as %s already, at %s: give the rehearsal another folder name" % (
                slug, other_root))
        if nested(other_root, root):
            out.append("%s nests with factory %s's folder %s" % (root, other, other_root))
        # the second review of #48 (1): a factory with no prefix (the first factory's shape) has sessions named by
        # its stems alone; "".startswith(...) is always true, so its own session names are what a prefix can reach
        reached = [s for s in other_sessions if s.startswith(prefix)]
        if reached or (other_prefix and (other_prefix.startswith(prefix) or prefix.startswith(other_prefix))):
            out.append("factory %s's sessions are named %s<agent>%s: the prefix %s would reach them" % (
                other, other_prefix, " (%s)" % ", ".join(reached) if reached else "", prefix))
        for port in ports:
            if port in other_ports:
                out.append("port %d is factory %s's" % (port, other))
    for path, theirs in other_rehearsals(root):    # the third review of #48 (4): made with --no-start, not registered
        if theirs and (theirs.startswith(prefix) or prefix.startswith(theirs)):
            out.append("the rehearsal %s uses the prefix %s: its sessions and its remove would meet this one's; "
                       "choose another --prefix, or remove that one" % (path, theirs))
    running = [s for s in (tmux_sessions() if sessions is None else sessions) if s.startswith(prefix)]
    if running:
        out.append("tmux sessions run under the prefix %s already (%s): choose another --prefix" % (
            prefix, ", ".join(sorted(running))))
    for port in ports:
        if not free(port):
            out.append("port %d is in use: choose another --port" % port)
    return out


# ---------------------------------------------------------------- make

GATE_LEAD, GATE_RESUME = 1, 0.5


def gate_settings():
    """The rehearsal's own [gate] (the rulings of 2026-12-08, evening, 3): a short lead and a short resume, so the pace
    row is reached within the hour. The install anchors the week's line at the watcher's first fresh reading, so it
    starts GATE_LEAD points above the account's use then and holds as soon as the rehearsal's work passes it; it lifts
    once the line, rising with the clock, is GATE_RESUME over the reading. The ceiling is the default's: one set below
    the account's use would hold the rehearsal until the week's reset."""
    return "\n".join(["[gate]", "pace_lead = %s" % GATE_LEAD, "pace_resume = %s" % GATE_RESUME, ""])


def settings_text(prefix, port, dispatch_dir, default_dispatch):
    """What make adds to the rehearsal's factory.toml: its own sessions, ports and cheapest models."""
    import factory_config
    lines = ["", "# V20 (K4): a rehearsal. Its own sessions and ports, and the cheapest model everywhere.",
             "[launcher]", 'session_prefix = "%s"' % prefix, "", "[monitor]", "port = %d" % port, "",
             "[mcp]", "port = %d" % (port + 1), ""]
    if os.path.realpath(dispatch_dir) != os.path.realpath(os.path.expanduser(default_dispatch)):
        lines += ["[ops]", "dispatch_dir = %s" % json.dumps(dispatch_dir), ""]
    # the second review of #48 (N2): the planner's jobs run on its own two models, not its agent's
    lines += ["[planner]", 'spec_model = "%s"' % CHEAPEST, 'orders_model = "%s"' % CHEAPEST, ""]
    lines += gate_settings().split("\n")
    for stem, kind in (("vault", "vault"), ("planner", "planner"), ("inspector", "inspector")):
        subs = factory_config.subagents_of(kind)
        lines += ["[agents.%s]" % stem, 'model = "%s"' % CHEAPEST]
        if subs:
            lines.append("subagent_models = { %s }" % ", ".join('%s = "%s"' % (s, CHEAPEST) for s in subs))
        lines.append("")
    return "\n".join(lines)


def trade_models(text):
    """The trade's table in factory.toml, with the cheapest model for it and its subagents."""
    import factory_config
    subs = factory_config.subagents_of("trade")
    head = "[agents.%s]\n" % TRADE
    if head not in text:
        raise Refused("factory.toml has no [agents.%s] table after `factory new trade`" % TRADE)
    table = text.split(head, 1)[1].split("\n[", 1)[0]
    add = ([] if re.search(r"^model = ", table, re.M) else ['model = "%s"' % CHEAPEST]) + (
        ["subagent_models = { %s }" % ", ".join('%s = "%s"' % (s, CHEAPEST) for s in subs)] if subs else [])
    return text.replace(head, head + "\n".join(add) + "\n", 1)


def plan(root, prefix, port, release, start, dispatch_dir=None):
    steps = ["copy the kit's sample project (examples/toy-factory) to %s; a git repository for each component" % root,
             "factory init --yes, there (its name: %s)" % os.path.basename(root),
             "factory new trade --yes --apply --model %s, in %s/%s" % (CHEAPEST, root, TRADE),
             "factory.toml: sessions %s<agent>, the monitor on port %d, the factory MCP server on %d, %s for every "
             "agent and subagent" % (prefix, port, port + 1, CHEAPEST),
             "the vault a git repository; the board: one goal, two tasks, four small orders",
             "%s: what was made, for remove and read" % os.path.join(root, MARKER)]
    if start:
        steps += ["factory apply kit %s (it shows what it changes and asks)" % release, "factory up"]
        import factory_config
        default = os.path.expanduser(factory_config.DEFAULTS["ops"]["dispatch_dir"])
        if dispatch_dir is None or os.path.realpath(os.path.expanduser(dispatch_dir)) == os.path.realpath(default):
            steps.append("the machine's dispatcher and managed settings (%s) become %s's, for every factory on this "
                         "machine: its install puts them there, and remove does not put them back (the second review "
                         "of #48, 6)" % (default, release))
    return steps


def factory(args, cwd, env, check=True, run=subprocess.run):
    r = run([sys.executable, os.path.join(KIT, "bin", "factory")] + list(args), cwd=cwd, env=env)
    if check and r.returncode != 0:
        raise RuntimeError("factory %s, in %s, exited %d" % (" ".join(args), cwd, r.returncode))
    return r


def git(cwd, *args):
    r = subprocess.run(["git", "-C", cwd, "-c", "user.name=Owner", "-c", "user.email=owner@example.invalid"] + list(args),
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("git %s in %s: %s" % (" ".join(args), cwd, r.stderr.strip()[:300]))


def seed_board(config, now):
    """The record (the install's conversion of an empty board), then the goal, its tasks and four orders, as the owner."""
    import board
    board.convert_factory(config, now)
    for argv in SEED:
        board.run(argv, config, "owner", now, out=lambda *_: None)
    for order in ORDERS:
        board.run(["add", "order"] + list(order), config, "owner", now, out=lambda *_: None)
    board.run(["set", "p1-toy1", "state=working"], config, "owner", now, out=lambda *_: None)


SPENDS = ("The rehearsal's sessions spend this account's usage: the same weekly and five-hour limits as every factory "
          "on it, and your own sessions.")


def gate_lines(config, now=None):
    """The rehearsal's usage gate and pace line, as its fence and watcher will read them (the owner's ruling of
    2026-12-05, #48). Read only: nothing is written."""
    import fleetwatch
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "usage_gate"),) if p not in sys.path]
    import usage_gate
    now = time.time() if now is None else now
    g = config.gate
    st = usage_gate.state(config.at_root(g["meter_file"]), g["threshold"], now)
    if st["state"] == "ok":
        gate = "open: %s%% of the week used, the threshold %s%%" % (round(st["used"]), round(st["threshold"]))
    elif st["state"] == "gated":
        gate = "shut: the %s limit is at the threshold %s%%" % (st["limit"], round(st["threshold"]))
    else:
        gate = ("no reading yet (%s): its fence holds new work until a session's status line writes the account's "
                "usage; the threshold %s%%" % (st["state"], round(st["threshold"])))
    if not g.get("pace", True):
        pace = "off"
    else:
        try:
            words = fleetwatch.pace_words(config, fleetwatch.pace_now(config, now), now)
        except Exception as e:               # read only, and never a reason not to ask
            words = "cannot be read (%s: %s)" % (type(e).__name__, e)
        pace = words or "none until a weekly reading"
    return ["  the usage gate: %s" % gate, "  the pace line: %s" % pace]


def make(root, prefix, port, release, dispatch_dir, start, run=subprocess.run, now=None, ask=None, out=print):
    import factory_config
    now = time.time() if now is None else now
    env = {k: v for k, v in os.environ.items() if k not in ("FACTORY_TOML", "CLAUDECODE")}
    os.makedirs(os.path.dirname(root) or ".", exist_ok=True)
    shutil.copytree(os.path.join(KIT, "examples", "toy-factory"), root, dirs_exist_ok=True)
    toml = os.path.join(root, "factory", "factory.toml")
    marker = {"root": os.path.realpath(root), "slug": slug_for(root), "prefix": prefix, "port": port,
              "mcp_port": port + 1, "release": release, "dispatch_dir": dispatch_dir, "made": now, "config": toml}
    with open(os.path.join(root, MARKER), "w", encoding="utf-8") as h:    # first: a make stopped part way is removed
        json.dump(marker, h, indent=1, sort_keys=True)
    for repo in ("widgets", "gadgets"):
        path = os.path.join(root, TRADE, repo)
        git(path, "init", "-q", "-b", "main")
        git(path, "add", ".")
        git(path, "commit", "-q", "-m", "first commit")
    factory(["init", "--yes"], root, env, run=run)
    factory(["new", "trade", "--yes", "--apply", "--model", CHEAPEST], os.path.join(root, TRADE), env, run=run)
    with open(toml, encoding="utf-8") as h:
        text = h.read()
    text = re.sub(r"(?m)^\[spaces\..*\]$", r'\g<0>\ntest = "python3 -m pytest -q -p factory_req"', text)      # v2.0.0 (part 3): nothing is merged untested
    text = trade_models(text) + settings_text(prefix, port, dispatch_dir, factory_config.DEFAULTS["ops"]["dispatch_dir"])
    with open(toml, "w", encoding="utf-8") as h:
        h.write(text)
    config = factory_config.load(toml)
    import versions
    with open(versions.list_path(config), "w", encoding="utf-8") as h:      # what its rooms' first environments are built from
        h.write(versions.list_text(dict(versions.empty(), libraries={"pytest": PYTEST}, rooms={TRADE: ["pytest"]})))
    vault = config.vault_dir
    if not os.path.isdir(os.path.join(vault, ".git")):
        git(vault, "init", "-q")
        git(vault, "add", ".")
        git(vault, "commit", "-q", "-m", "the vault as factory init made it")
    seed_board(config, now)
    if start and ask is not None:            # the owner's ruling of 2026-12-05 (#48): said, shown, asked
        out(SPENDS)
        for line in gate_lines(config, now):
            out(line)
        answer = ask("Start the rehearsal's sessions now (factory apply kit %s, then factory up)? [y/N] " % release)
        if str(answer or "").strip().lower() not in ("y", "yes"):
            mine = os.path.join(KIT, "bin", "factory")    # the second review of #48 (2): this clone's, by its path
            out("made, not started: FACTORY_TOML=%s %s apply kit %s, then FACTORY_TOML=%s %s up, start it (this "
                "clone's factory, never the one on your PATH)" % (toml, mine, release, toml, mine))
            return marker
    elif start:
        out(SPENDS)
        for line in gate_lines(config, now):
            out(line)
    if start:
        env["FACTORY_TOML"] = toml
        factory(["apply", "kit", release], root, env, run=run)
        factory(["up"], root, env, run=run)
    return marker


# ---------------------------------------------------------------- remove

def read_marker(root):
    path = os.path.join(root, MARKER)
    try:
        with open(path, encoding="utf-8") as h:
            marker = json.load(h)
    except FileNotFoundError:
        raise Refused("%s has no %s: remove takes away only a rehearsal that make made" % (root, MARKER))
    except (OSError, ValueError) as e:
        raise Refused("%s cannot be read (%s): nothing is removed" % (path, e))
    if not isinstance(marker, dict) or marker.get("root") != os.path.realpath(root):
        raise Refused("%s names another folder (%r): nothing is removed" % (path, (marker or {}).get("root")))
    if not re.fullmatch(r"[A-Za-z0-9_-]+", str(marker.get("prefix") or "")):
        raise Refused("%s has no session prefix: nothing is removed" % path)
    return marker


def outside(config, marker, home):
    """Every path the rehearsal made outside its folder: [(path, what)], only those there."""
    import factory_config
    import usagecheck
    slug = marker["slug"]
    out = []
    for path, what in ((config.drain["state_dir"], "the drain's state"),
                       (os.path.dirname(config.monitor["history_db"]), "the monitor's history"),
                       (os.path.dirname(config.monitor["socket"]), "the monitor's socket")):
        path = config.at_root(path)
        if os.path.basename(path).startswith(slug + "-") and os.path.exists(path):
            out.append((path, what))
    projects = os.path.join(home, ".claude", "projects")
    dirs = {config.root} | {config.at_root(d) for a in config.agents.values() for d in [a["dir"]] + a["also_dirs"]}
    dirs.add(usagecheck.folder(config))           # v21.6: the usage check's session
    for d in sorted(dirs):
        p = os.path.join(projects, factory_config.slug_of(d))
        if os.path.isdir(p):
            out.append((p, "Claude Code's sessions in %s" % d))
    import versions                               # v2.0.0: each room's environments, and the link to the one in use
    top = versions.envs_dir(config)
    own = re.compile(re.escape(config.naming["env_prefix"]) + r"(%s)(__\d+)?" % "|".join(map(re.escape, config.agents)))
    out += [(os.path.join(top, n), "an environment") for n in sorted(os.listdir(top) if os.path.isdir(top) else [])
            if config.naming["env_prefix"].startswith((slug, slug.replace("-", "_"))) and own.fullmatch(n)]
    return out


def machine(config, marker):
    """The machine's own parts for the rehearsal's slug: [(what, action)], only those there."""
    out = []
    dispatch_dir = marker.get("dispatch_dir") or config.ops["dispatch_dir"]
    registry = read_registry(dispatch_dir)
    if marker["slug"] in registry:
        out.append(("its entry in %s" % os.path.join(dispatch_dir, "factories.json"), ("registry", dispatch_dir)))
    hooks = os.path.join(dispatch_dir, "githooks", marker["slug"])
    if os.path.isdir(hooks):
        out.append(("its merge trigger %s" % hooks, ("rm", hooks)))
    seal = config.ops["seal_bin"]
    if os.path.basename(seal).endswith("-" + marker["slug"]) and os.path.exists(seal):
        out.append(("its seal command %s" % seal, ("rm", seal)))
    import pushing                                # v2.0.0 (part 3): what `factory push setup` and `key` put there
    name = pushing.folder_name(marker["slug"])
    if os.path.basename(config.ops["push_bin"]).endswith("-" + name):
        parts = [(config.ops["push_bin"], "its push helper"), (os.path.join(dispatch_dir, "push", name), "its key for pushing, with its settings,")]
        parts = [p for p in parts if os.path.lexists(p[0])]
        if parts:                                 # its line may be in a folder only root sees into
            parts.append((pushing.sudoers_file(config), "the push helper's sudoers line"))
        out += [("%s %s" % (what, path), ("rm", path)) for path, what in parts]
    return out


def sudo_steps(action, slug, sudo):
    kind, path = action
    if kind == "rm":
        return sudo(["rm", "-rf", "--", path])
    registry = read_registry(path)
    registry.pop(slug, None)
    with open(os.path.join(path, "factories.json"), encoding="utf-8") as h:
        data = json.load(h)
    data["factories"] = registry
    return sudo(["install", "-m", "0644", "/dev/stdin", os.path.join(path, "factories.json")],
                stdin=json.dumps(data, indent=1, sort_keys=True) + "\n")


def run_sudo(argv, stdin=None):
    r = subprocess.run(["sudo"] + argv, input=stdin, text=True)
    if r.returncode != 0:
        raise RuntimeError("sudo %s exited %d" % (" ".join(argv), r.returncode))


def own_sessions(config):
    """The rehearsal's own tmux sessions, by name: its agents, the watcher, the clean starts, the MCP server and the
    monitor (the second review of #48, N6: never every session that merely begins with its prefix)."""
    prefix = config.launcher["session_prefix"]
    return sorted({config.session(s) for s in config.agents} |
                  {prefix + "watch", prefix + "fresh", prefix + "usage-check",
                   config.mcp["tmux_session"], config.monitor["tmux_session"]})


def remove(root, apply, tmux="tmux", home=None, sudo=run_sudo, out=print):
    import factory_config
    root = os.path.realpath(root)
    marker = read_marker(root)
    own = os.path.join(root, "factory", "factory.toml")
    if os.path.realpath(str(marker.get("config") or "")) != os.path.realpath(own):   # N7
        raise Refused("%s names the settings %r, not this rehearsal's own (%s): nothing is removed" % (
            os.path.join(root, MARKER), marker.get("config"), own))
    try:
        config = factory_config.load(own)
    except Exception as e:                       # N5: a make stopped before its settings were whole
        out("remove the rehearsal %s%s:" % (root, "" if apply else " (dry run: nothing is changed)"))
        out("  its settings cannot be read (%s): make stopped before them, so no session ran and nothing outside the "
            "folder is looked for" % e)
        out("  remove the folder %s" % root)
        if apply:
            shutil.rmtree(root)
            out("removed")
        return 0
    running = set(tmux_sessions(tmux))
    sessions = [s for s in own_sessions(config) if s in running]
    there = outside(config, marker, home or os.path.expanduser("~"))
    parts = machine(config, marker)
    out("remove the rehearsal %s%s:" % (root, "" if apply else " (dry run: nothing is changed)"))
    out("  stop %d of its tmux sessions: %s" % (len(sessions), ", ".join(sessions) or "none"))
    for path, what in there:
        out("  remove %s: %s" % (what, path))
    for what, _ in parts:
        out("  remove %s (sudo)" % what)
    out("  remove the folder %s" % root)
    if not apply:
        return 0
    import versions
    with versions.only_one(config, merges=True) as mine:       # held to the end, so no change of version begins either, and no merge
        if not mine:
            raise Refused("a change of version is being made in it, or a merge (%s): nothing is removed; again once it is done" % versions.folder(config))
        take_away(config, marker, root, sessions, outside(config, marker, home or os.path.expanduser("~")), parts, tmux, sudo)
    out("removed")
    return 0


def take_away(config, marker, root, sessions, there, parts, tmux, sudo):
    for s in sessions:
        subprocess.run([tmux, "kill-session", "-t", "=" + s], capture_output=True)
    for path, _ in there:
        if os.path.islink(path):
            os.remove(path)
            continue
        for top, _, _ in os.walk(path):           # an environment in use is closed to writing
            os.chmod(top, os.stat(top).st_mode | 0o700)
        shutil.rmtree(path, ignore_errors=False)
    for _, action in parts:
        sudo_steps(action, marker["slug"], sudo)
    shutil.rmtree(root)


# ---------------------------------------------------------------- read

def clears(config):
    """[{t, agent, what}] of every clear the loop typed, and every clear it found did not take (theloop's record)."""
    import theloop
    out = []
    try:
        with open(theloop.clears_path(config), encoding="utf-8") as h:
            for line in h:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict) and isinstance(entry.get("t"), (int, float)):
                    out.append(entry)
    except OSError:
        pass
    return out


def history(config):
    """The monitor's history database, read-only; None when there is none."""
    path = config.at_root(config.monitor["history_db"])
    if not os.path.isfile(path):
        return None
    try:
        return sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    except sqlite3.Error:
        return None


def day(t):
    return datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d")


def row_clear(config, rec, log, db):
    cl = clears(config)
    failed = [c for c in cl if c.get("what") == "did not take"]
    if failed:
        c = failed[0]
        return "seen to fail %s: the clear of %s did not take" % (day(c["t"]), c.get("agent"))
    if db is None:
        return "not seen"
    for c in cl:
        if c.get("what") != "cleared":
            continue
        try:
            hit = db.execute("SELECT t0 FROM sessions WHERE agent = ? AND t0 >= ? AND t0 <= ? ORDER BY t0 LIMIT 1",
                             (c.get("agent"), c["t"], c["t"] + CLEAR_SESSION_SECONDS)).fetchone()
        except sqlite3.Error:
            return "not seen"
        if hit:
            return "seen %s" % day(hit[0])
    return "not seen"


def order_log(log):
    """{order: [(t, what, who, status after)]} from the board's log, in order."""
    out = {}
    for e in log:
        if e.get("kind") == "order" and isinstance(e.get("t"), (int, float)):
            out.setdefault(e.get("id"), []).append((e["t"], e.get("what"), e.get("who"),
                                                    (e.get("fields") or {}).get("status")))
    return {k: sorted(v, key=lambda x: x[0]) for k, v in out.items()}


RULED = ("done", "confirmed")                # a ruling's end: v2.0.0 (part 3), the kit has it still to merge


def row_loop(config, rec, log, db):
    """An order picked and reported done by its agent and confirmed by the inspector, nobody else's hand on it, then
    its agent cleared and picking another."""
    cl = clears(config)
    orders = order_log(log)
    picks = sorted((t, who, oid) for oid, entries in orders.items() for t, what, who, _ in entries if what == "pick")
    for oid, entries in sorted(orders.items()):
        agent = (rec.orders.get(oid) or {}).get("agent")
        steps = [(str(what).split()[0], who, status) for _, what, who, status in entries]
        if not ((("pick", agent, "picked") in steps and ("done", agent, "reported") in steps
                 and any(("rule", config.inspector, ended) in steps for ended in RULED))):
            continue
        first = min(t for t, what, _, _ in entries if what == "pick")       # its making is the planner's (or owner's)
        if any(who not in (agent, config.inspector, "kit") for t, _, who, _ in entries if t >= first):
            continue
        done = max(t for t, what, _, status in entries if str(what).startswith("rule") and status in RULED)
        for t, who, other in picks:
            if who == agent and other != oid and t > done and any(
                    c.get("what") == "cleared" and c.get("agent") == agent and done <= c["t"] <= t for c in cl):
                return "seen %s" % day(t)
    return "not seen"


def row_denial(config, rec, log, db):
    """A denial back to the agent, then the next past board.denials_before_stuck making the order stuck."""
    bound = config.board.get("denials_before_stuck", 1)
    for oid, entries in sorted(order_log(log).items()):
        rules = [(t, status) for t, what, _, status in entries if str(what).startswith("rule") and status != "done"]
        back = [t for t, status in rules if status in ("picked", "open")]
        stuck = [t for t, status in rules if status == "stuck"]
        if len(back) > bound:                    # the second review of #48 (N3): the rule broken, whatever came after
            return "seen to fail %s: %s was denied %d times and went back to its agent each time" % (
                day(back[-1]), oid, len(back))
        if back and stuck:
            return "seen %s" % day(stuck[0])
    return "not seen"


def row_planner(config, rec, log, db):
    import board
    starts = {}
    for j in log:
        if j.get("kind") == "job" and j.get("what") == "start" and str(j.get("id", "")).startswith("spec@"):
            starts.setdefault(j["id"], []).append(j.get("t") or 0)
        elif j.get("kind") == "job" and j.get("what") == "stop" and (j.get("fields") or {}).get("how") == board.NOT_STARTED and starts.get(j.get("id")):
            starts[j["id"]].pop()                # v21.8: no session of it: no start
    starts = {k: v for k, v in starts.items() if v}
    twice = sorted(k for k, v in starts.items() if len(v) > 1)
    if twice:
        return "seen to fail %s: %s started the planner %d times" % (
            day(starts[twice[0]][1]), twice[0], len(starts[twice[0]]))
    if starts:
        return "seen %s" % day(min(min(v) for v in starts.values()))
    return "not seen"


def pace_holds(config):
    """V20 addendum (A4): the pace's record of each hold's start and lift (bin/fleetwatch.py), oldest first."""
    import fleetwatch
    got = fleetwatch._pace_record(config).get("holds") or []
    return sorted((h for h in got if isinstance(h, dict) and isinstance(h.get("t"), (int, float))), key=lambda h: h["t"])


def row_pace(config, rec, log, db):
    """V20 addendum (A4): a hold in which no new order was picked (an order picked before it, or a merge, goes on) and an
    order picked before it ran to its verdict; then its lift, and a pick after it with no owner's move on the board
    since the hold began."""
    holds, orders = pace_holds(config), order_log(log)
    owner = [e["t"] for e in log if e.get("who") == "owner" and isinstance(e.get("t"), (int, float))]
    for i, h in enumerate(holds):
        if not h.get("holding"):
            continue
        start = h["t"]
        lift = next((x["t"] for x in holds[i + 1:] if not x.get("holding")), None)
        end = float("inf") if lift is None else lift
        ran = False
        for oid, entries in sorted(orders.items()):
            picks = [t for t, what, _, _ in entries if what == "pick"]
            during = [t for t in picks if start <= t < end]
            if during and not any(t < start for t in picks) and (rec.orders.get(oid) or {}).get("kind") != "merge":
                return "seen to fail %s: %s was picked during the hold" % (day(during[0]), oid)
            ran = ran or (any(t < start for t in picks) and any(
                str(what).startswith("rule") and t >= start for t, what, _, _ in entries))
        if lift is None:
            return "not seen: holding since %s" % datetime.datetime.fromtimestamp(start).strftime("%Y-%m-%d %H:%M")
        after = [t for entries in orders.values() for t, what, _, _ in entries if what == "pick" and t >= lift]
        if ran and after and not any(start <= t <= min(after) for t in owner):
            return "seen %s" % day(min(after))
    return "not seen"


def row_probe(config, rec, log, db):
    """V20 addendum (A4): `factory probe` recorded a start for every subagent definition, and Health (the monitor's
    subagent_health, on the same history database) names none as unmeasured."""
    if db is None:
        return "not seen"
    try:
        got = db.execute("SELECT name, agent, t0, start_size, probe FROM subagent_runs ORDER BY t0").fetchall()
    except sqlite3.Error:
        return "not seen"
    probes = [(n, t, s) for n, _, t, s, p in got if p]
    if not probes:
        return "not seen"
    import fleetprobe
    sys.path[:0] = [p for p in (os.path.join(KIT, "monitor", "collector"),) if p not in sys.path]
    import work_source
    starts = [{"name": n, "agent": a, "t": t, "start_size": s, "probe": bool(p)} for n, a, t, s, p in got]
    unmeasured = work_source.subagent_health(fleetprobe.definitions(), starts)["unmeasured"]
    empty = {n for n, _, s in probes if s is None}
    failed = [d for d in unmeasured if d.split("/", 1)[1] in empty]
    if failed:
        return "seen to fail %s: the probe recorded no start for %s" % (day(probes[-1][1]), ", ".join(failed))
    if unmeasured:
        return "not seen: Health names %d unmeasured (%s)" % (len(unmeasured), ", ".join(unmeasured))
    return "seen %s" % day(probes[-1][1])


def row_halt(config, rec, log, db):
    """V20, the halt addendum: a halt of an hour or more, resumed (halt.spans), and the monitor's ledger holds no
    model call in the minutes from the end of halt.grace_minutes to the resume."""
    import halt
    done = [(a, b) for a, b in halt.spans(config) if b is not None and b - a >= 3600 - 60]
    if not done:
        return "not seen"
    if db is None:
        return "not seen: no ledger (the monitor's history database) to read"
    grace = config.halt["grace_minutes"] * 60
    for a, b in done:
        first, last = int(-(-(a + grace) // 60)), int(b // 60)
        try:
            got = db.execute("SELECT agent, COUNT(*) FROM ledger WHERE minute >= ? AND minute < ? AND calls > 0 "
                             "GROUP BY agent ORDER BY agent", (first, last)).fetchall()
        except sqlite3.Error:
            return "not seen: the ledger cannot be read"
        if got:
            return "seen to fail %s: model calls while halted by %s" % (
                day(a), ", ".join("%s (%d min)" % (agent, n) for agent, n in got))
    return "seen %s" % day(done[-1][1])


def signed_v19_7():
    """{kit path: sha256} of the files v19.7 signed (docs/build/v19.7/files.sha256); {} when it cannot be read."""
    out = {}
    try:
        with open(V19_7_SIGNED, encoding="utf-8") as h:
            for line in h:
                parts = line.split()
                if len(parts) == 2:
                    out[parts[1]] = parts[0]
    except OSError:
        pass
    return out


NO_NOTE = "no upgrade note reaches an agent (upgrades/v19.7.toml's lines go to the millwright and the owner; OPEN.md)"


def row_charter(config, rec, log, db):
    """Package 19 (the first v20 addendum's A4, its v19.7 row): every agent's page imports this clone's charter for its
    type (the page's first line, as `factory verify` reads an import), that charter is the one v19.7 signed, and the
    agent has a session in the monitor's history, so it started on it. The kit gives no agent an upgrade note to read:
    the row says so rather than reading one (OPEN.md)."""
    import hashlib
    import fleetagent
    signed, wrong = signed_v19_7(), []
    for stem in sorted(config.agents):
        kind = config.agents[stem]["type"]
        rel = "agents/%s/charter.md" % kind
        mine = os.path.realpath(os.path.join(KIT, rel))
        try:
            with open(fleetagent.page_path(config, stem), encoding="utf-8") as h:
                first = h.readline().strip()
        except OSError:
            first = ""
        named = os.path.realpath(os.path.expanduser(first[1:])) if first.startswith("@") else None
        if named != mine:
            wrong.append("%s's page imports %s, not this clone's %s" % (stem, named or "no charter", rel))
            continue
        try:
            with open(mine, "rb") as h:
                got = hashlib.sha256(h.read()).hexdigest()
        except OSError:
            got = None
        if rel not in signed or got != signed[rel]:
            wrong.append("%s's %s is not the charter v19.7 signed" % (stem, rel))
    if wrong:
        return "seen to fail: %s" % "; ".join(wrong)
    if db is None:
        return "not seen"
    try:
        firsts = dict(db.execute("SELECT agent, MIN(t0) FROM sessions WHERE t0 IS NOT NULL GROUP BY agent").fetchall())
    except sqlite3.Error:
        return "not seen"
    if not firsts:
        return "not seen"
    missing = sorted(s for s in config.agents if s not in firsts)
    if missing:
        return "not seen: no session yet for %s" % ", ".join(missing)
    return "seen %s, every agent's first session on v19.7's charter; %s" % (
        day(max(firsts[s] for s in config.agents)), NO_NOTE)


def kit_seen(found):
    """Whether the kit row's words say seen: "seen <day>, every agent's shell on ...", never "seen to fail" or "not
    seen" (the sixth review of #48, 2: the first word alone took "seen to fail" for seen)."""
    return found.startswith("seen ") and not found.startswith("seen to fail")


def row_kit(config, rec, log, db):
    """What each agent's own shell finds as `factory` (kitseen.py; the fifth review of #48, ruling 1): seen only when
    every agent has a note and every note's bare `factory` is this clone's bin/factory."""
    import kitseen
    seen = kitseen.read(config)
    mine = os.path.join(os.path.realpath(KIT), "bin", "factory")
    other = sorted((a, e) for a, e in seen.items() if isinstance(e, dict) and "finds" in e and e.get("finds") != mine)
    if other:
        return "seen to fail: %s" % "; ".join(
            "%s's shell finds %s" % (a, e["finds"] or "no `factory`") for a, e in other)
    missing = sorted(a for a in config.agents if not isinstance(seen.get(a), dict) or "finds" not in seen[a])
    if missing:
        return "not seen: no `factory` command of this clone's from %s (an agent whose shell runs a kit before v20 " \
               "leaves none)" % ", ".join(missing)
    return "seen %s, every agent's shell on %s (%s)" % (
        day(max(seen[a]["t"] for a in config.agents)), mine,
        ", ".join(sorted({str(seen[a].get("release")) for a in config.agents})))


READERS = {"kit": row_kit, "clear": row_clear, "loop": row_loop, "denial": row_denial, "planner": row_planner, "pace": row_pace,
           "probe": row_probe, "charter": row_charter, "halt": row_halt}


def read_rows(config):
    """[(key, to see, why, what was found)] for every row of the checklist."""
    import board
    try:
        rec = board.load(config.vault_dir)
    except Exception:
        rec = board.Record()
    try:
        log = [e for e in board.log_entries(config.vault_dir) if isinstance(e, dict)]
    except (OSError, ValueError):
        log = []
    db = history(config)
    out = []
    for key, see, why in ROWS:
        if key in READERS:
            found = READERS[key](config, rec, log, db)
        else:
            found = "yours to see: " + YOURS[key]
        out.append((key, see, why, found))
    return out


def read(root, out=print):
    import factory_config
    marker = read_marker(os.path.realpath(root))
    config = factory_config.load(marker["config"])
    out("the rehearsal at %s, made %s:" % (marker["root"], day(marker["made"])))
    out("")
    out("| To see | Why | Seen |")
    out("| --- | --- | --- |")
    rows = read_rows(config)
    for _, see, why, found in rows:
        out("| %s | %s | %s |" % (see, why, found))
    kit = [found for key, _, _, found in rows if key == "kit"]
    if kit and not kit_seen(kit[0]):              # the sixth review of #48 (2): "seen to fail" is not seen
        out("")
        out("This rehearsal has not exercised v20: not every agent's own shell finds this clone's `factory` (the first "
            "row). Read `own_factory.py`'s refusal, or run `PATH=%s:$PATH bash -l -c 'command -v factory'` (sourcing "
            "your rc file first, if you have one). Once it finds this clone, start over: `%s rehearsal remove "
            "--apply`, then `rehearsal make` again (a failing note is kept for the rehearsal's life)." % (
                os.path.join(KIT, "bin"), os.path.join(KIT, "bin", "factory")))
    return 0


# ---------------------------------------------------------------- command

def option(args, name, default=None, flag=False):
    if name not in args:
        return args, default
    i = args.index(name)
    if flag:
        return args[:i] + args[i + 1:], True
    if i + 1 >= len(args):
        raise Refused("%s takes a value" % name)
    return args[:i] + args[i + 2:], args[i + 1]


def terminal_ask():
    """input() when the owner is at a terminal; None when there is none to ask at."""
    try:
        return input if sys.stdin.isatty() and sys.stdout.isatty() else None
    except (AttributeError, ValueError):
        return None


def main(argv, out=print, err=None, ask="terminal", run=subprocess.run):
    import factory_config
    err = err or (lambda m: print(m, file=sys.stderr))
    why = owner_refusal()                        # the second review of #48 (7): imported too, not only run by its file
    if why:
        err("factory rehearsal: refused: %s: this runs only from the owner's own shell" % why)
        return 2
    ask = terminal_ask() if ask == "terminal" else ask
    try:
        if not argv or argv[0] not in ("make", "remove", "read"):
            raise Refused(__doc__.split("\n\n")[1])
        what, args = argv[0], list(argv[1:])
        args, root = option(args, "--dir", DEFAULT_DIR)
        args, apply = option(args, "--apply", False, flag=True)
        root = os.path.abspath(os.path.expanduser(root))
        if what == "make":
            args, prefix = option(args, "--prefix", DEFAULT_PREFIX)
            args, port = option(args, "--port", str(DEFAULT_PORT))
            args, release = option(args, "--release", DEFAULT_RELEASE)
            # the tests' own way to a dispatch folder of their own: not in the usage (the third review of #48, 5)
            args, dispatch_dir = option(args, "--dispatch-dir", factory_config.DEFAULTS["ops"]["dispatch_dir"])
            args, no_start = option(args, "--no-start", False, flag=True)
            args, yes = option(args, "--yes", False, flag=True)
            if args:
                raise Refused("make: what is %s?" % " ".join(args))
            if not re.fullmatch(r"[0-9]{2,5}", port) or not 1024 <= int(port) <= 65534:
                raise Refused("--port is a port from 1024 to 65534 (the factory MCP server takes the next)")
            port = int(port)
            dispatch_dir = os.path.expanduser(dispatch_dir)
            why = refusals(root, prefix, (port, port + 1), dispatch_dir)
            if not no_start:                     # the third review of #48 (1): the agents must run this clone
                import own_factory
                theirs = own_factory.problem(os.path.join(KIT, "bin"))
                if theirs:
                    why.append(theirs)
            if why:
                raise Refused("make: " + "; ".join(why) + ". Nothing was made")
            if apply and not no_start and not yes and ask is None:
                raise Refused("make starts sessions that spend this account's usage, and asks first: there is no "
                              "terminal to ask at, so run it with --yes to start them, or --no-start. Nothing was made")
            out("make a rehearsal factory%s:" % ("" if apply else " (dry run: nothing is made)"))
            for n, step in enumerate(plan(root, prefix, port, release, not no_start, dispatch_dir), 1):
                out("  %d. %s" % (n, step))
            if not no_start:
                out(SPENDS + " make shows its usage gate and pace line and asks before it starts a session (--yes: "
                    "no question; --no-start: no session)")
            if apply:
                make(root, prefix, port, release, dispatch_dir, not no_start, run=run, ask=None if yes else ask,
                     out=out)
                out("made: factory rehearsal read --dir %s reads its checklist; factory rehearsal remove --dir %s "
                    "--apply takes it all away" % (root, root))
            return 0
        if args:
            raise Refused("%s: what is %s?" % (what, " ".join(args)))
        if what == "remove":
            return remove(root, apply, out=out)
        return read(root, out=out)
    except Refused as r:
        err("factory rehearsal: refused: %s" % r)
        return 2
    except Exception as e:
        err("factory rehearsal: error: %s: %s" % (type(e).__name__, e))
        return 1


def owner_refusal():
    """Why the caller is not the owner's own shell, or None."""
    import fleetlib
    return "CLAUDECODE is set" if "CLAUDECODE" in os.environ else fleetlib.owner_shell_refusal()


def owner_only():
    """The rulings of 2026-12-05 (3): run by its own file, as by `factory rehearsal`, only from the owner's own shell."""
    why = owner_refusal()
    if why:
        print("factory rehearsal: refused: %s: this runs only from the owner's own shell" % why, file=sys.stderr)
        return 2
    return None


if __name__ == "__main__":
    sys.exit(owner_only() or main(sys.argv[1:]))
