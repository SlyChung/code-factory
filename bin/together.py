"""together.py -- putting a factory together from one plan file (v2.0.0, part 6, K2). Standard library only.

    factory put-together <plan.toml> [--yes] [--dry-run]     the owner's, from his own shell
    factory put-together --example                           a plan to fill in
    factory step | next | <name>                             the millwright's: the list, the next step, one step again

The owner's command does what needs root, a key or his shell, and ends: factory.toml from the plan; the folders the install
writes into and the millwright's own; each space's repository, made or cloned; the kit's release (its root parts); the tracker's
key; the timer that looks at the watcher; the millwright started. Run again, it takes up where it stopped.

The rest is a list (STEPS), one step at a time. The millwright asks for a step (`factory step next`) and the kit does it, by the
same timer, never as the agent: it does what is missing, reads back what is there, and says so or says in one line what is
wrong. A step is asked for only when every one before it has passed, so none is skipped. No other agent is started by any of
it: that is `factory up`, the owner's.

What the plan holds is judged before anything is written, all of it at once: names, folders, ports, sessions and environments in
use, and the machine's other factories, which nothing here touches.
"""
import contextlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.parse

BIN = os.path.dirname(os.path.realpath(__file__))
KIT = os.path.dirname(BIN)
for _p in (BIN, os.path.join(KIT, "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

FOLDER = "together"                      # under <tools_dir>
WAIT = 110                               # seconds `factory step` waits for the kit's answer
QUIET, AGAIN, REMINDERS = 900, 3600, 8    # a list that lies still: seconds to the first reminder and between two; past a five-hour limit
PLAIN = re.compile(r"^/[A-Za-z0-9_./-]+$")
USAGE = "usage: factory put-together <plan.toml> [--yes] [--dry-run]  |  factory put-together --example"
STEP_USAGE = "usage: factory step  |  factory step next  |  factory step <name>"

EXAMPLE = '''# The plan of a factory: read once by `factory put-together <this file>`, from your own shell.
release = "v2.0.0"                     # the kit's release to install

[project]
name = "Toyworks"
root = "~/toyworks"                    # its folder; left out: the folder this file is in
timezone = "UTC"

[owner]
name = "Owner"
mailbox = "owner"

[folders]                              # inside the root
vault = "vault"
factory = "factory"
mail = "mail"

[models]                               # left out: the kit's own for each type
# planner = "opus"
# rooms = "sonnet"

[rooms.shop]                           # a room: one folder, one agent that works there
# dir = "shop"                         # left out: its name
# model = "sonnet"

[spaces.store]                         # a space: one repository, in one room
room = "shop"
# dir = "shop/store"                   # left out: the room's folder and its name
# branch = "main"
# test = "python3 -m pytest -q"
# from = "git@example.invalid:me/store.git"    # cloned from there; left out: the repository that is there, or a new one

[ports]                                # on this machine only
monitor = 8790
mcp = 8791

[sessions]
# prefix = "toyworks-"

[closed]                               # paths no agent reads, writes or runs in; other factories here are closed already
paths = []

# [take_in]                            # a project already under way: the older factory's vault, only ever read
# vault = "~/old/vault"

# [tracker]                            # where your notices go, as docs/tracker.md writes it; left out: to your mailbox

# [settings.watch]                     # any other table of factory.toml, as it is written there
'''


class Wrong(Exception):
    """What is wrong with a step, in one line."""


def lib():
    import fleetlib
    return fleetlib


# ---------------------------------------------------------------- the plan

TABLES = {"project": ("name", "root", "timezone", "slug", "data_dir"), "owner": ("name", "mailbox"),
          "folders": ("vault", "factory", "mail", "tools"), "models": ("vault", "planner", "inspector", "millwright", "rooms"),
          "ports": ("monitor", "mcp"), "sessions": ("prefix",), "closed": ("paths",)}
ROOM = ("dir", "also_dirs", "model", "context", "env")
SPACE = ("room", "dir", "branch", "test", "orders_at_once", "strict", "own_copies", "source", "relies_on", "scan_allows", "remote", "from")
NOT_WORDS = ("room", "from", "also_dirs", "context", "orders_at_once", "strict", "own_copies", "source", "relies_on", "scan_allows", "paths", "monitor", "mcp")       # judged below, or by factory.toml's reader
WHOLE = ("tracker", "take_in", "settings", "rooms", "spaces")


def dump_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False).replace("\x7f", "\\u007f")
    if isinstance(v, list):
        return "[%s]" % ", ".join(dump_value(x) for x in v)
    if isinstance(v, dict):
        return "{%s}" % ", ".join("%s = %s" % (dump_key(k), dump_value(x)) for k, x in v.items())
    return v.isoformat()                         # a date or a time


def dump_key(k):
    return k if re.fullmatch(r"[A-Za-z0-9_-]+", k) else json.dumps(k, ensure_ascii=False)


def dump(data, at=()):
    """A dict of tables as TOML text."""
    lines = []
    plain = {k: v for k, v in data.items() if not isinstance(v, dict)}
    if at and (plain or not data):
        lines += ["", "[%s]" % ".".join(dump_key(k) for k in at)]
    lines += ["%s = %s" % (dump_key(k), dump_value(v)) for k, v in plain.items()]
    for k, v in data.items():
        if isinstance(v, dict):
            lines += dump(v, at + (k,))
    return lines


def merge(into, more, at, wrong):
    """more's keys put into `into`; one that is there already is said."""
    for k, v in more.items():
        if isinstance(v, dict) and isinstance(into.get(k), dict):
            merge(into[k], v, at + (k,), wrong)
        elif k in into:
            wrong.append("[settings] says %s again: the plan has it already" % ".".join(at + (k,)))
        else:
            into[k] = v


def has_tracker():
    import importlib.util
    return importlib.util.find_spec("tracker") is not None


class Plan:
    """The plan file read. wrong: every fault that needs nothing but the file; text: the factory.toml it gives; config: that
    text read by factory.toml's own reader (None when it refuses it)."""

    def __init__(self, path, written=None, take_in=True):
        """written: where a kept copy was first read, which its folders are from. take_in: False reads it as if it took nothing in."""
        import factory_config
        self.path, self.wrong, self.config, self.text = os.path.realpath(path), [], None, None
        try:
            with open(self.path, "rb") as h:
                self.raw = h.read()
            self.path = written or self.path
            data = tomllib.loads(self.raw.decode("utf-8"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError) as problem:
            self.wrong.append("the plan cannot be read: %s" % problem)
            return
        no = self.wrong.append
        for name, keys in TABLES.items():
            if not isinstance(data.setdefault(name, {}), dict):
                no("[%s] is a table" % name)
                data[name] = {}
            for k in sorted(set(data[name]) - set(keys)):
                no("%s.%s is nothing a plan says (%s)" % (name, k, ", ".join(keys)))
        for k in sorted(set(data) - set(TABLES) - set(WHOLE) - {"release"}):
            no("%s is nothing a plan says: another table of factory.toml goes in [settings.%s]" % (k, k))
        said_take = "take_in" in data
        for name in WHOLE:
            if not isinstance(data.setdefault(name, {}), dict):
                no("[%s] is a table" % name)
                data[name] = {}
        if not take_in:
            data["take_in"], said_take = {}, False
        if data["tracker"] and not has_tracker():
            no("[tracker]: this release of the kit has no tracker")
        take = data["take_in"]                  # v2.0.0 (part 6, K3)
        if said_take and not take:
            no("[take_in] names no vault: the older factory's vault folder, or take the table out")
        for k in sorted(set(take) - {"vault", "phases"}):
            no("take_in.%s is nothing a plan says (vault, phases)" % k)
        if take and (not isinstance(take.get("vault"), str) or not take["vault"].strip()):
            no("take_in.vault is the older factory's vault folder")
        if not isinstance(take.get("phases", {}), dict) or not all(isinstance(v, str) for v in take.get("phases", {}).values()):
            no("[take_in.phases] is a table: an older goal that says no phase, and the phase it is of, like clock-g3 = \"2\"")
        self.data = data
        self.release = data.get("release")
        if not isinstance(self.release, str) or not re.fullmatch(r"v\d+(\.\d+)*", self.release):
            no("release names the kit's release to install, like \"v2.0.0\"")
        for table, key in (("project", "name"), ("owner", "name")):
            if not isinstance(data[table].get(key), str) or not data[table][key].strip():
                no("%s.%s is missing" % (table, key))
        import fleetagent
        zone = data["project"].get("timezone", "UTC")
        if not isinstance(zone, str) or not fleetagent.as_zone(zone):
            no("project.timezone, %s, is no time zone (like \"Europe/Paris\")" % zone)
        root = data["project"].get("root", os.path.dirname(self.path))
        root = root if isinstance(root, str) and root.strip() else "."
        self.root = os.path.realpath(os.path.join(os.path.dirname(self.path), os.path.expanduser(root)))
        for name, table, keys in [("rooms.%s" % n, t, ROOM) for n, t in data["rooms"].items()] + [
                ("spaces.%s" % n, t, SPACE) for n, t in data["spaces"].items()]:
            if not isinstance(table, dict):
                no("[%s] is a table" % name)
            else:
                for k in sorted(set(table) - set(keys)):
                    no("%s.%s is nothing a plan says (%s)" % (name, k, ", ".join(keys)))
        for name, table in [(n, data[n]) for n in TABLES if n != "ports"] + [
                ("%s.%s" % (kind, n), t) for kind in ("rooms", "spaces") for n, t in data[kind].items() if isinstance(t, dict)]:
            for k, v in table.items():
                if k not in NOT_WORDS and not isinstance(v, str) and (name, k) not in (("project", "name"), ("owner", "name"), ("project", "timezone")):
                    no("%s.%s is words in quotes, not %s" % (name, k, dump_value(v)))
            if table.get("env") == "base" and name.startswith("rooms."):
                no("%s.env is conda's own environment, base: name one made for the room, or leave it out and the kit makes one" % name)
        for name, s in data["spaces"].items():
            if isinstance(s, dict) and not isinstance(s.get("room"), str):
                no("the space %s is in %s: a space is in one room, named in its `room`" % (
                    name, "two rooms or more" if isinstance(s.get("room"), list) and len(s["room"]) > 1 else "no room"))
            if isinstance(s, dict) and "from" in s and (not isinstance(s["from"], str) or not s["from"].strip()
                                                         or s["from"].startswith("-")):
                no("spaces.%s.from is where its repository is cloned from" % name)
            elif isinstance(s, dict) and "from" in s and bare(s["from"]) != s["from"]:
                no("spaces.%s.from has a password in its address, which the space's agent could read: take it out, and git asks you for it" % name)
        if self.wrong:
            return
        self.factory = os.path.join(self.root, data["folders"].get("factory", "factory"))
        if os.path.dirname(os.path.normpath(self.factory)) != os.path.normpath(self.root):
            no("folders.factory is one folder in the plan's root, where the factory commands look for factory.toml, not %s" % self.factory)
        self.toml = os.path.join(self.factory, "factory.toml")
        table = self.table()
        if self.wrong:
            return
        self.text = "# The factory's settings, written by `factory put-together` from its plan. Every key and its default: the kit's\n" \
                    "# docs/build/factory.toml.md.\n" + "\n".join(dump(table)).lstrip("\n") + "\n"
        try:
            self.config = factory_config.Config(tomllib.loads(self.text), self.toml)
        except (factory_config.ConfigError, tomllib.TOMLDecodeError) as problem:
            no(str(problem).replace(self.toml + ": ", ""))
        except (KeyError, TypeError, ValueError, AttributeError) as problem:       # a kind the reader does not name itself
            no("factory.toml would not load: %s: %s" % (type(problem).__name__, problem))

    def table(self):
        """factory.toml's tables."""
        import copy
        import factory_config
        d = copy.deepcopy(self.data)
        name, slug = d["project"]["name"], d["project"].get("slug")
        slug = slug or re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "factory"
        project = {"name": name}
        if slug != name.lower():
            project["slug"] = slug
        project.update(root=os.path.relpath(self.root, self.factory), timezone=d["project"].get("timezone", "UTC"))
        project.update({k: d["project"][k] for k in ("data_dir",) if k in d["project"]})
        folders = d["folders"]
        layout = {"vault": folders.get("vault", "vault"), "factory": folders.get("factory", "factory"),
                  "correspondence": folders.get("mail", "mail")}
        layout.update({"tools_dir": folders["tools"]} if "tools" in folders else {})
        agents = {stem: {"model": d["models"][stem]} for stem in factory_config.CORE if stem in d["models"]}
        agents["millwright"] = dict({"type": "millwright", "dir": os.path.join(layout["factory"], "millwright")},
                                    **({"model": d["models"]["millwright"]} if "millwright" in d["models"] else {}))
        if d["tracker"] and "desk" in factory_config.TYPES and "desk" not in d["rooms"]:       # who reads the tracker for the owner
            agents["desk"] = {"type": "desk"}
        for stem, room in d["rooms"].items():
            if stem in agents or stem in factory_config.CORE:
                self.wrong.append("the room %s has the name of an agent every factory has" % stem)
            agents[stem] = dict({"type": "room", "dir": room.pop("dir", stem)},
                                **({"model": d["models"]["rooms"]} if "rooms" in d["models"] else {}))
            agents[stem].update(room)
        spaces = {n: {k: v for k, v in s.items() if k != "from"} for n, s in d["spaces"].items()}
        out = {"project": project, "owner": d["owner"], "layout": layout, "agents": agents, "spaces": spaces}
        for service in ("monitor", "mcp"):
            if service in d["ports"]:
                out[service] = {"port": d["ports"][service]}
        if "prefix" in d["sessions"]:
            out["launcher"] = {"session_prefix": d["sessions"]["prefix"]}
        if d["tracker"]:
            out["tracker"] = d["tracker"]
        if d["closed"].get("paths"):
            paths = d["closed"]["paths"]                  # from the plan's own folder, as a space's `from` is
            out["reach"] = {"closed": [os.path.normpath(os.path.join(os.path.dirname(self.path), os.path.expanduser(os.path.expandvars(p))))
                                       if isinstance(p, str) and p.strip() else p for p in paths] if isinstance(paths, list) else paths}
        if d["take_in"]:                         # no agent reads there: the kit takes in what is taken in
            closed = out.setdefault("reach", {}).setdefault("closed", [])
            if isinstance(closed, list) and self.older() not in closed:
                closed.append(self.older())
        merge(out, d["settings"], (), self.wrong)
        if "kit_release" in out["project"]:
            self.wrong.append("[settings] says project.kit_release: it is written once the release is installed, and the plan's own release says which")
        return {k: v for k, v in out.items() if v != {}}

    def older(self):
        """The older factory's vault, whole, or None."""
        said = self.data["take_in"].get("vault")
        return os.path.normpath(os.path.join(os.path.dirname(self.path), os.path.expanduser(said))) if said else None

    def sources(self):
        """{space: where it is cloned from}, for those that are: a folder of this machine as its whole path, from the plan's own."""
        out = {}
        for n, s in self.data["spaces"].items():
            source = s.get("from")
            if source and source.startswith("file://"):
                source = urllib.parse.unquote(source[7:])         # git reads the %20 of such an address
            elif source and re.match(r"[A-Za-z][\w+.-]*://|[^/]*:", source):
                out[n] = source                           # an address, as git tells one
                continue
            if source:
                out[n] = os.path.normpath(os.path.join(os.path.dirname(self.path), os.path.expanduser(source)))
        return out


def bare(address):
    """An address with no password in it, nor a token in its name's place: an agent reads what a repository keeps of it."""
    return re.sub(r"^(https?://)[^/@]{20,}@", r"\1", re.sub(r"^([A-Za-z][\w+.-]*://[^/@:]*):[^/@]*@", r"\1@", address))


# ---------------------------------------------------------------- the record

def folder(config):
    return os.path.join(config.at_root(config.layout["tools_dir"]), FOLDER)


def state_path(config):
    return os.path.join(folder(config), "state.json")


def read_state(config):
    import repair
    got = repair.read_json(state_path(config), None)
    return got if isinstance(got, dict) else None


def write_state(config, st):
    import repair
    os.makedirs(folder(config), mode=0o700, exist_ok=True)
    repair.write_json(state_path(config), st)


def steps_done(st):
    return [n for n, _, _ in STEPS if (st.get("steps") or {}).get(n, {}).get("t")]


def next_step(st):
    """The first step that has not passed, or None."""
    done = steps_done(st)
    return next((n for n, _, _ in STEPS if n not in done), None)


def going(config):
    """Whether the millwright's list is under way: begun by the owner's command and not ended."""
    st = read_state(config)
    return bool(st and st.get("begun") and not st.get("ended"))


def held_by_usage(config, now):
    """Whether the usage gate holds the millwright: not while no session has written a meter yet, as in a factory just begun."""
    import fleetwatch
    return os.path.exists(config.at_root(config.gate["meter_file"])) and fleetwatch.gate_is_shut(config, now)


def waiting(config):
    """Whether a step is asked for that the kit has not done."""
    st = read_state(config)
    return bool(st and st.get("begun") and st.get("asked"))


# ---------------------------------------------------------------- what is refused before anything is written

def others_names(config):
    """{environment: whose} of the machine's other factories."""
    import reach
    out = {}
    for slug, entry in reach.others(config):
        data = reach.settings_of(entry)
        prefix = reach.table(data, "naming").get("env_prefix", slug + "_")
        for stem, a in reach.table(data, "agents").items():
            env = a.get("env", "auto") if isinstance(a, dict) else "-"
            if isinstance(env, str) and env not in ("", "-"):
                out[prefix + stem if env == "auto" else env] = slug
    return out


def session_clash(config, sessions):
    """Why this factory's session names meet another's, or nothing. sessions: those running now."""
    import reach
    mine = {config.session(s) for s in config.agents} | {config.launcher["session_prefix"] + "watch", config.mcp["tmux_session"],
                                                           config.monitor["tmux_session"]}
    prefix, out = config.launcher["session_prefix"], []
    for slug, entry in reach.others(config):
        data = reach.settings_of(entry)
        if not data:
            out.append("another factory, %s, is on this machine and its settings cannot be read (%s): its sessions and ports "
                       "cannot be told" % (slug, entry.get("config")))
            continue
        theirs, names = reach.session_names(slug, data)
        if set(names) & mine or prefix and any(n.startswith(prefix) for n in names) or theirs and any(
                n.startswith(theirs) for n in mine):
            out.append("the sessions of another factory, %s, are named %s<agent>, which meets this one's %s<agent>: give the "
                       "plan another [sessions] prefix" % (slug, theirs, prefix))
    up = sorted(mine & set(sessions))
    if up:
        out.append("tmux sessions of these names are running already: %s" % ", ".join(up))
    return out


def release_refusals(release, kit=KIT):
    import fleetkit
    out = []
    if not fleetkit.RELEASE.match(release):
        out.append("this kit installs no release named %s" % release)
    elif fleetkit.git_ok("rev-parse", "--verify", "--quiet", "refs/tags/%s^{commit}" % release).returncode:
        out.append("the kit at %s has no release %s (git -C %s fetch --tags)" % (kit, release, kit))
    elif fleetkit.git_ok("cat-file", "-e", "refs/tags/%s:bin/together.py" % release).returncode:
        out.append("the release %s is from before `factory put-together`, and cannot be installed by it" % release)
    else:
        at = fleetkit.git_ok("rev-parse", "HEAD^{commit}", "refs/tags/%s^{commit}" % release).stdout.split()
        if len(at) != 2 or at[0] != at[1]:        # the first folders are made from what is checked out
            out.append("the kit at %s is not at %s: git -C %s checkout %s, and run this again" % (kit, release, kit, release))
    return out


def refusals(plan, sessions=None, free=None, envs=None, kit=KIT):
    """Everything that stands against a plan nothing has been done of yet. -> [why]."""
    import copies
    import fleetagent
    import pushing
    import reach
    import rehearsal
    config, out = plan.config, []
    if os.path.lexists(plan.toml):
        out.append("%s is there already: a factory is put together once; to change it, edit that file" % plan.toml)
    if not PLAIN.match(plan.root):
        out.append("the folder %s has a character a hook or a timer's line cannot carry (letters, digits and _ . / - only)" % plan.root)
    out += folder_refusals(plan)
    if not PLAIN.match(kit):
        out.append("the kit is in %s, which a timer's line cannot carry (letters, digits and _ . / - only)" % kit)
    out += release_refusals(plan.release, kit)
    import own_factory
    for stem, a in config.agents.items():
        own = os.path.join(config.at_root(a["dir"]), ".claude")
        there = [p for p in [os.path.join(own, n) for n in ("settings.json", "settings.local.json")] + [
            p for p, _ in fleetagent.definitions(config, stem)] if os.path.lexists(p)]
        if there:
            out.append("%s's folder has Claude Code files of its own where the kit writes or reads its own, %s: move them away first" % (
                stem, ", ".join(there)))
    theirs = own_factory.problem(os.path.join(kit, "bin"))       # else no agent starts, once all is made
    if theirs:
        out.append(theirs)
    try:
        for slug, entry in reach.others(config):
            if rehearsal.nested(entry["root"], plan.root):
                out.append("%s and the folder of another factory, %s (%s), are one inside the other" % (plan.root, slug, entry["root"]))
            if isinstance(entry.get("kit"), str) and os.path.realpath(entry["kit"]) == os.path.realpath(kit):
                out.append("another factory, %s, runs on this checkout of the kit (%s): clone the kit into a folder of its own and "
                           "run that clone's bin/factory" % (slug, kit))
        try:
            with open(os.path.join(os.path.expanduser(config.ops["dispatch_dir"]), "factories.json"), encoding="utf-8") as h:
                table = json.load(h)["factories"]
        except FileNotFoundError:
            table = {}
        taken = table.get(config.slug)
        out += ["%s is the folder of another factory, %s: give the plan a folder of its own" % (plan.root, slug) for slug, e in sorted(table.items())
                if slug != config.slug and os.path.realpath(e["root"]) == plan.root]       # reach.others takes it for this one
        if taken:
            out.append("a factory is registered as %s already, at %s: give the plan another project.slug" % (config.slug, taken.get("root")))
        out += session_clash(config, rehearsal.tmux_sessions() if sessions is None else sessions)
        for slug, entry in reach.others(config):              # this shell may know the variable: an agent's session does not, and its fence lets nothing through then
            named = [f for f in reach.named_folders(reach.settings_of(entry)) if "$" in f]
            if named:
                out.append("another factory, %s, names %s in its factory.toml, and no other factory's fence can tell where that is: write the path out there" % (
                    slug, ", ".join(named)))
        if any("$" in p for p in reach.table(config.raw, "reach").get("closed", [])):
            out.append("a closed path begins with a variable, which an agent's session does not know: write it out, or name it in the plan's [closed] paths")
        closed = reach.of(config, kit, planned=True)
        for n, s in config.spaces.items():
            out += settings_refusals(n, s["dir"], closed)
        for what, path in [("the folder", plan.root), ("the kit", kit), ("the vault", config.vault_dir), ("the mail", config.correspondence),
                           ("factory.toml", plan.toml), ("the tools folder", config.at_root(config.layout["tools_dir"])),
                           ("the data folder", config.at_root(config.data_dir)),
                           ("the folder of the orders' own copies", config.at_root(config.layout["copies_dir"]))] + [
                ("the space %s" % n, s["dir"]) for n, s in config.spaces.items()] + [
                    ("the folder of %s" % s, config.at_root(d)) for s, a in config.agents.items() for d in [a["dir"]] + a["also_dirs"]]:
            for p in {path, os.path.realpath(path)}:
                held = closed.holding(p)
                if held:
                    out.append("%s, %s, is in %s" % (what, p, held))
                out += ["%s, %s, has %s in it" % (what, p, w) for q, w in closed.paths if q in closed.theirs and q != p and reach.under(q, p)]
        for n, s in config.spaces.items():       # where the kit itself pushes what is merged
            held = s["remote"] and s["remote"].startswith("/") and (closed.holding(s["remote"]) or closed.holding(os.path.realpath(s["remote"])))
            if held:
                out.append("the remote of the space %s, %s, is in %s" % (n, s["remote"], held))
        hosts = pushing.hosts(config)
        if len(hosts) > 1:
            out.append("the spaces' remotes are on %s: there is one key, and it is shown to one host only" % " and ".join(hosts))
        theirs = others_names(config)
        there = set(fleetagent.conda_envs() if envs is None else envs)
    except (OSError, ValueError) as problem:
        out.append("what is on this machine cannot be told: %s" % problem)
        return out
    for stem in config.agents:
        spec = config.agents[stem]["env"]
        env = config.naming["env_prefix"] + stem if spec == "auto" else config.env_name(stem)      # no list of versions is there yet to say which
        whose = theirs.get(env) or theirs.get(re.sub(r"__\d+$", "", env or ""))       # a built one has a number after its room's (bin/versions.py)
        if env and (whose or env in there and spec == "auto"):
            out.append("the environment %s, which %s would have, is there already%s: name another in its room's `env`" % (
                env, stem, ", another factory's (%s)" % whose if whose else ""))
        elif env and spec != "auto":
            why = named_wrong(config, env)
            if why:
                out.append("the environment of the room %s: %s" % (stem, why))
    ports = {}
    for service in ("monitor", "mcp"):
        if getattr(config, service).get("enabled"):
            port = getattr(config, service)["port"]
            if port in ports:
                out.append("the monitor and the MCP server cannot both have port %d" % port)
            elif port in closed_ports(config):
                out.append("port %d is %s" % (port, closed_ports(config)[port]))
            elif not (free or rehearsal.port_free)(port):
                out.append("port %d is in use: give the plan another for %s" % (port, "the monitor" if service == "monitor" else "mcp"))
            ports[port] = service
    for name, s in config.spaces.items():
        out += space_refusals(name, s, plan.sources().get(name), copies.on(config, name))
        folder_ = plan.sources().get(name) or s["dir"]
        out += [w for w in [os.path.isdir(folder_) and not_pushed(config, name, folder_)] if w]
    out += source_refusals(plan)
    out += older_refusals(plan)
    if config.mcp["enabled"]:
        python = os.path.expanduser(config.mcp["python"])
        try:
            there = subprocess.run([python, "-c", "import mcp"], capture_output=True, timeout=60, cwd="/").returncode == 0
        except (OSError, subprocess.SubprocessError):
            there = False
        if not there:
            out.append("the MCP server needs the Python package mcp, which %s has not: name one that has it, as python in [settings.mcp], or "
                       "leave the server out (enabled = false there)" % python)
    python = config.ops["system_python"]                          # what the installer itself refuses, before anything is made
    import fleetkit
    if not fleetkit.python_ok(python):
        out.append("the fence needs Python 3.11 or newer, and %s is not: name one that is, as system_python in [settings.ops]" % python)
    out += fleetkit.settings_refusals(config)
    out += [why for why in [fleetkit.same_seal({"factories": dict(reach.others(config))}, config)] if why]
    text = fleetkit.installed_text(config.ops["managed_settings"])
    other = fleetkit.foreign_dispatcher(text, os.path.join(fleetkit.dispatch_dir(config), "dispatch.py")) if text else None
    if other:
        out.append("this machine's fence runs %s: set dispatch_dir in [settings.ops] to its folder" % other)
    for tool in ("git", "tmux", "crontab", "claude"):
        if not shutil.which(tool):
            out.append("%s is not on this machine's PATH, and the factory needs it" % tool)
    if any(a["env"] not in ("", "-") for a in config.agents.values()) and not shutil.which("conda"):
        out.append("conda is not on this machine's PATH, and a room has an environment (env = \"-\" in its table: none)")
    return list(dict.fromkeys(out))


def closed_ports(config):
    """{port: whose} of the machine's other factories."""
    import reach
    return {port: "another factory's, %s" % slug for slug, entry in reach.others(config) for _, port in reach.served(reach.settings_of(entry))}


def named_wrong(config, env):
    """Why no agent could work in an environment that a room names, or None: asked as a start asks it, and it needs a Python, wherever conda has it."""
    import fleetagent
    import restarts
    why = restarts.no_conda() or restarts.named_environment(env)
    if why:
        return why
    python = os.path.join(fleetagent.conda_folders().get(env) or os.path.join(config.at_root(config.ops["conda_envs_dir"]), env), "bin", "python")
    return None if os.path.isfile(python) else "%s has no Python in it (%s)" % (env, python)


def folder_refusals(plan):
    """What is wrong with where the plan puts things. A hook, a timer's line and an import each end a path at a space."""
    import fleetagent
    import reach
    config = plan.config
    tools = config.at_root(config.layout["tools_dir"])
    out = []
    named = [f for f in reach.named_folders(config.raw) if "$" in f]
    if named:                                    # nor does an agent's session, or the fence of another factory, which then lets nothing through
        out.append("the plan names %s: write the path out, as the timer that does the millwright's steps does not know that variable" % ", ".join(named))
    for what, path in [("the vault", config.vault_dir), ("the mail", config.correspondence), ("factory.toml", plan.toml),
                       ("the tools folder", tools), ("the folder of the orders' own copies", config.at_root(config.layout["copies_dir"])),
                       ("ops.system_python", config.ops["system_python"])] + [
                           ("the folder of %s" % s, config.at_root(d)) for s, a in config.agents.items() for d in [a["dir"]] + a["also_dirs"]]:
        if not PLAIN.match(path):
            out.append("%s, %s, has a character a hook, an import or a timer's line cannot carry (letters, digits and _ . / - only)" % (
                what, path))
    for what, path in [("the plan's folder", plan.root), ("the factory folder", os.path.dirname(plan.toml)), ("the vault", config.vault_dir),
                       ("the mail", config.correspondence), ("the tools folder", tools), ("the data folder", config.at_root(config.data_dir)),
                       ("the folder of the orders' own copies", config.at_root(config.layout["copies_dir"]))] + [
                           ("the folder of %s" % s, config.at_root(d)) for s, a in config.agents.items() for d in [a["dir"]] + a["also_dirs"]]:
        while not os.path.lexists(path) and path != os.path.dirname(path):
            path = os.path.dirname(path)
        if not os.path.isdir(path):              # it, or one it would be in
            out.append("%s cannot be made: %s is there and is no folder" % (what, path))
    apart = [("the vault", config.vault_dir), ("the mail", config.correspondence), ("the tools folder", tools),
             ("the data folder", config.at_root(config.data_dir))]
    factory = ("the factory folder", os.path.dirname(plan.toml))
    for n, (what, path) in enumerate(apart):
        for other, p in apart[n + 1:] + ([factory] if n < 2 else []):
            if fleetagent.overlaps(os.path.realpath(path), os.path.realpath(p)):
                out.append("%s, %s, and %s, %s, are one inside the other" % (what, path, other, p))
    for stem, a in config.agents.items():
        if any(fleetagent.overlaps(os.path.realpath(config.at_root(d)), os.path.realpath(tools)) for d in [a["dir"]] + a["also_dirs"]):
            out.append("the tools folder, %s, is in %s's, or the other way round: the kit's own records are no agent's" % (tools, stem))
        why = a["type"] == "room" and fleetagent.name_refusal(config, stem)
        if why:
            out.append("the room %s: %s" % (stem, why))
        for d in [a["dir"]] + a["also_dirs"] if a["type"] == "room" else []:
            why = fleetagent.lane_refusal(config, os.path.realpath(config.at_root(d)), [s for s in config.agents if s != stem])
            if why:
                out.append("the room %s: %s" % (stem, why))
    return out


def older_refusals(plan):
    """What of the older factory could not be taken in, found by reading it all once: nothing is written, there or here."""
    import takein
    if not plan.older():
        return []
    try:
        return ["[take_in]: %s" % w for w in takein.Intake(takein.Older(plan.older()), plan.data["take_in"].get("phases")).wrong]
    except (takein.Wrong, OSError) as problem:
        return ["[take_in]: %s" % problem]


def source_refusals(plan, config=None, was=None):
    """Each repository a space is cloned from, asked for its branch: the owner's keys answer for him, in his terminal.
    `config`: the settings in use, once there are any; `was`: the plan as it was, for a `from` that came too late."""
    out = []
    for name, source in plan.sources().items():
        s = (config or plan.config).spaces.get(name)
        if s is None:                            # taken out of the settings since
            continue
        if os.path.exists(os.path.join(s["dir"], ".git")):
            if was and was.sources().get(name) != source:
                out.append("the space %s: its repository is made already, at %s, and not from %s: move that folder away to have it "
                           "cloned, or put its `from` back as it was" % (name, s["dir"], source))
            continue
        r = subprocess.run(["git", "ls-remote", "--heads", "--", source, "refs/heads/" + s["branch"]], stdout=subprocess.PIPE, text=True)
        if r.returncode:
            out.append("the space %s: nothing can be cloned from %s" % (name, source))
        elif not r.stdout.strip():
            out.append("the space %s: %s has no branch %s" % (name, source, s["branch"]))
    return out


def unborn(s):
    """Why a space's branch is no beginning for an order, or None: it has no commit, and what the repository holds is somewhere else."""
    import copies
    if copies.commit(s["dir"], "refs/heads/" + s["branch"]) is None and copies.git(s["dir"], "rev-list", "-n", "1", "--all").stdout.strip():
        return "the repository at %s has commits, and none of them on its branch %s: name the branch that has them, or `git -C %s branch %s <that one>`" % (
            s["dir"], s["branch"], shlex.quote(s["dir"]), s["branch"])
    return None


def no_submodule(at):
    """The submodule no order's copy could be given, and what mends it, or None: each is checked out, at a commit it holds."""
    import copies

    def lacks(top):
        for path, key, asked in copies._submodules_of(top):
            lib = os.path.join(top, path)
            if not os.path.exists(os.path.join(lib, ".git")) or copies.commit(lib, asked) is None:
                said = [copies.git(top, "config", *at_).stdout.strip() for at_ in (("--file", os.path.join(top, ".gitmodules"), key + "url"), ("remote.origin.url",))]
                return lib, said[0].startswith(("/", "file:")) or said[0].startswith(".") and not re.match(r"(?!file:)(?:[\w+.-]+://|[^/]+:)", said[1])
            deeper = lacks(lib)
            if deeper:
                return deeper
        return None
    lib, local = lacks(at) or (None, False)
    return lib and "its submodule %s is not checked out as it is committed, and an order's copy takes it from there: `%s`" % (lib, checks_out(at, local))


def git_settings(top):
    """A repository's own settings files, each of its submodules' and theirs, and what .gitmodules says."""
    out = [os.path.join(top, ".gitmodules"), os.path.join(top, ".git", "config")]
    for d, dirs, files in os.walk(os.path.join(top, ".git", "modules")):
        dirs[:] = [n for n in dirs if n not in ("objects", "refs", "logs", "hooks")]
        out += [os.path.join(d, n) for n in files if n == "config"]
    return [p for p in out if os.path.isfile(p)]


def settings_refusals(name, top, closed):
    """What in a repository that is there already leads its agents to a closed path, or has a password in it."""
    import reachcheck
    seen, out = reachcheck.Seen(closed, os.path.expanduser("~")), []
    for path in git_settings(top):
        seen.text("the space %s" % name, path, top)
        if path.endswith("config"):
            seen.borrows("the space %s" % name, os.path.join(os.path.dirname(path), "objects", "info", "alternates"))
        said = subprocess.run(["git", "config", "--file", path, "--null", "--list"], capture_output=True, text=True, errors="replace").stdout
        for one in said.split("\0"):
            key, _, value = one.partition("\n")
            held = re.match(r"(?i)url\.(.*)\.(?:push)?insteadof$", key)           # an address in a key's own name
            if held and bare(held.group(1)) != held.group(1) or bare(value) != value:
                out.append("the space %s: an address in %s (%s) has a password in it, which its agent could read: take it out, and git asks you for it" % (
                    name, path, "url.<it>.insteadOf" if held else key))
    return [w + ": take that out first (`git remote` shows a repository's addresses)" for w in seen.leads] + out


def not_pushed(config, name, folder):
    """Why the kit could push nothing of a repository a space with a remote is, or is cloned from, or None."""
    import copies
    import pushing
    tip = name in pushing.wanted(config) and copies.commit(folder, "refs/heads/" + config.spaces[name]["branch"])
    why = tip and pushing.not_carried(folder, tip)
    return why and "the space %s: nothing of it could be pushed to its remote: %s" % (name, why)


def space_refusals(name, s, source, own_copies=True):
    import fleetkit
    import merging
    import spaces
    path = s["dir"]
    if not PLAIN.match(path):
        return ["the space %s is in %s, a path the merge trigger cannot carry (letters, digits and _ . / - only)" % (name, path)]
    if os.path.realpath(path) != path:            # the space's rules hold a folder, not where a link leads (spaces.why_not)
        return ["the space %s: %s is a link, or is behind one, to %s: a space is a folder of its room's" % (name, path, os.path.realpath(path))]
    if not os.path.lexists(path) or os.path.isdir(path) and not os.listdir(path):
        return []
    if not spaces.is_repository(path):
        return ["the space %s: %s is there and is no git repository" % (name, path)]
    if source:
        return ["the space %s: a repository is at %s already: take its `from` out to use that one" % (name, path)]
    if not spaces.has_branch(path, s["branch"]):
        return ["the space %s: the repository at %s has no branch %s" % (name, path, s["branch"])]
    why = unborn(s)
    if why:
        return ["the space %s: %s" % (name, why)]
    why = own_copies and merging.not_as_committed(s)
    if why:                                       # no order would ever be merged there
        return ["the space %s: %s" % (name, why)]
    pages = [p for p in ("CLAUDE.md", os.path.relpath(os.path.realpath(os.path.join(path, "CLAUDE.md")), path)) if not p.startswith("..")]       # a link, and what it leads to
    left = subprocess.run(["git", "-C", path, "ls-files", "--others", "--exclude-standard", "--", *pages], capture_output=True, text=True).stdout.splitlines()
    if own_copies and left:
        return ["the space %s: %s is there and nobody committed it, so no order's copy would have it: commit it, have git ignore it, or move it away" % (
            name, os.path.join(path, left[0]))]
    why = own_copies and no_submodule(path)
    if why:
        return ["the space %s: %s" % (name, why)]
    hooks = fleetkit.hooks_path_of(path)
    own = os.path.join(path, ".git", "hooks")
    planted = sorted(n for n in os.listdir(own) if not n.endswith(".sample")) if os.path.isdir(own) else []
    if hooks or planted:
        return ["the space %s: the repository at %s has git hooks of its own (%s), which the merge trigger would stop: move them "
                "into its own tooling first" % (name, path, hooks or ", ".join(planted))]
    return []


# ---------------------------------------------------------------- the owner's one command

def run(argv, cwd=None, env=None, quiet=True):
    r = subprocess.run(argv, cwd=cwd, env=env, capture_output=quiet, text=True, stdin=subprocess.DEVNULL if quiet else None)
    if r.returncode:
        raise Wrong("%s failed%s" % (" ".join(shlex.quote(a) for a in argv[:4]), ": " + " / ".join(
            (r.stderr or r.stdout or "").strip().splitlines()[-2:]) if quiet else " (exit %d)" % r.returncode))
    return r.stdout or ""


def git_as(config, repo, *args):
    """git with the owner's own name and address, or the plan's name and none of theirs where git lacks one."""
    who = []
    for key, ours in (("user.name", config.owner), ("user.email", "owner@example.invalid")):
        if not subprocess.run(["git", "-C", repo, "config", key], capture_output=True, text=True).stdout.strip():
            who += ["-c", "%s=%s" % (key, ours)]
    return run(["git", "-C", repo] + who + list(args))


def empty_commit(config, repo, message):
    """A first commit with nothing in it: what the owner staged there, or left there, stays theirs to commit."""
    tree = run(["git", "-C", repo, "hash-object", "-w", "-t", "tree", "/dev/null"]).strip()
    run(["git", "-C", repo, "update-ref", "HEAD", git_as(config, repo, "commit-tree", tree, "-m", message).strip(), ""])


def do_steps(steps):
    """fleetagent's (label, do, check) steps, done and read back."""
    for _, do, _ in steps:
        do()
    for label, _, check in steps:
        problem = check()
        if problem:
            raise Wrong("%s: %s" % (label.strip(), problem))


def write_toml(plan):
    if os.path.lexists(plan.toml):
        return
    os.makedirs(plan.factory, exist_ok=True)
    tmp = plan.toml + ".new"
    with open(tmp, "w", encoding="utf-8", newline="\n") as h:
        h.write(plan.text)
    os.replace(tmp, plan.toml)


def first_folders(config):
    """What the install writes into, and the millwright's own folder."""
    import fleetagent
    import repair
    do_steps(fleetagent.plan_init(config, [repair.millwright(config)])[0])
    vault_repository(config)


def vault_repository(config):
    vault = config.vault_dir
    if not os.path.exists(os.path.join(vault, ".git")):
        run(["git", "init", "-q", "--template=", "-b", "main", vault])
    if subprocess.run(["git", "-C", vault, "rev-parse", "--verify", "--quiet", "HEAD"], capture_output=True).returncode:
        empty_commit(config, vault, "the vault, begun by `factory put-together`")


def checks_out(top, local=True):
    """The owner's own command that has a repository's submodules checked out in it. local: one may be in a folder of this machine, which git takes
    only when told to."""
    return "git %s-C %s submodule update --init --recursive --checkout" % ("-c protocol.file.allow=always " if local else "", shlex.quote(top))


def submodules(at, source, closed, missed=None):
    """The submodules of a clone, and theirs, in the owner's terminal: an order's copy takes them from here, and asks no network. source: the
    folder the owner said it is cloned from, or None, for an address. One is taken from the source's own checkout where it has one, and from no
    other folder of this machine that only the repository names: that would bring in what its author has no right to. Nothing of them leads back to
    a closed path either, and no password is kept. missed: a list for what cannot be had, where the rest is taken all the same."""
    import copies
    from urllib.parse import quote, unquote

    def git(folder_, *args):
        return subprocess.run(["git", "-C", folder_, *args], capture_output=True, text=True).stdout.strip()
    if source and git(source, "rev-parse", "--is-bare-repository") != "true":
        mend = ": `%s` checks it out there, and it is taken from there then" % checks_out(source)
    else:
        mend = ": clone it yourself with its submodules (`git %sclone --recurse-submodules`), and give that folder as the space's `from`" % (
            "-c protocol.file.allow=always " if source else "")
    for path, key, asked in copies._submodules_of(at):
        lib, have = os.path.join(at, path), os.path.join(source, path) if source else None
        have = have if have and os.path.exists(os.path.join(have, ".git")) and copies.commit(have, asked) else None

        def address():
            """Where its own line says it is, written from its parent's origin. -> (the address, the folder that is, or None)"""
            git(at, "config", "--unset-all", key + "url")
            run(["git", "-C", at, "submodule", "-q", "init", "--", path])
            said = git(at, "config", key + "url")
            return said, unquote(said[len("file://"):]) if said.startswith("file:///") else said if os.path.isabs(said) else None
        said, there, whole = None, None, False
        try:
            said, there = address()
            if there and source and not os.path.exists(there):           # the source is itself a clone: written from where that came from
                was, theirs = (git(d, "config", "remote.origin.url") for d in (at, source))
                if was and theirs:
                    theirs = theirs if "://" in theirs or not os.path.exists(os.path.join(source, theirs)) else os.path.normpath(os.path.join(source, theirs))
                    run(["git", "-C", at, "remote", "set-url", "origin", theirs])
                    try:
                        said, there = address()
                    finally:
                        run(["git", "-C", at, "remote", "set-url", "origin", was])
            if there and not have and not (source and git(at, "config", "--file", os.path.join(at, ".gitmodules"), key + "url").startswith(("./", "../"))):
                raise Wrong("its submodule %s is, by its .gitmodules, in a folder of this machine, which only you may name%s" % (
                    path, mend if source else mend.replace("git clone", "git -c protocol.file.allow=always clone")))
            url = have or there
            try:
                run(["git", "-C", at] + (["-c", "protocol.file.allow=always"] if url else []) + [
                     "-c", "clone.defaultRemoteName=origin", "-c", "%surl=%s" % (key, "file://" + quote(url) if url else said),          # file://: no file is shared
                     "submodule", "update", "-q", "--checkout", "--", path], env=dict(os.environ, GIT_TEMPLATE_DIR=""), quiet=False)
            except Wrong:
                raise Wrong("its submodule %s cannot be had from where .gitmodules says%s" % (path, mend)) from None
            if copies.commit(lib) != asked:
                raise Wrong("git submodule update left %s at another commit than %s" % (path, asked))
            run(["git", "-C", lib, "remote", "set-url", "origin", said])          # its own are written from there
            submodules(lib, have or there, closed, missed)
            whole = True
        except Wrong as problem:
            if missed is None:
                raise
            missed.append(str(problem))
        finally:                                     # whatever became of it
            shut = there and (closed.holding(os.path.normpath(there)) or closed.holding(os.path.realpath(there)))
            if shut or not whole:
                git(at, "config", "--unset-all", key + "url")
            else:
                git(at, "config", key + "url", bare(said))
            if os.path.exists(os.path.join(lib, ".git")):
                git(lib, *(["remote", "remove", "origin"] if shut else ["remote", "set-url", "origin", bare(said)]))


def make_spaces(config, sources, kit=KIT):
    """Each space's repository: the one there, a clone, or a new one. -> lines."""
    import copies
    import reach
    import reachcheck
    import spaces
    out = []
    for name, s in config.spaces.items():
        path, source = s["dir"], sources.get(name)
        if spaces.is_repository(path):
            has = subprocess.run(["git", "-C", path, "rev-list", "-n", "1", "--all"], capture_output=True, text=True)
            if has.returncode:
                raise Wrong("the repository of the space %s, %s, cannot be read: %s" % (name, path, has.stderr.strip()[:200]))
            if has.stdout.strip():               # with commits, whatever branch it is on now: the owner's as it is
                continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if source:
            part = os.path.join(folder(config), "clone")         # the kit's own place: one stopped half way is no repository of the room's
            os.makedirs(folder(config), mode=0o700, exist_ok=True)
            shutil.rmtree(part, ignore_errors=True)
            run(["git", "clone", "-q", "--template=", "--origin", "origin", "--no-hardlinks", "--dissociate", "-b", s["branch"], "--", source, part], quiet=False)
            closed = reach.of(config, kit)
            missed = None if copies.on(config, name) else []
            try:
                submodules(part, source if os.path.isabs(source) else None, closed, missed)        # before its origin goes: an address may be written from there
            except Wrong as problem:
                shutil.rmtree(part, ignore_errors=True)
                raise Wrong("the space %s: %s" % (name, problem)) from None
            out += ["the space %s: %s. Its orders work in its own folder, so it goes on without" % (name, w) for w in missed or []]
            if os.path.isabs(source) and any(closed.holding(p) for p in (source, os.path.realpath(source))):
                run(["git", "-C", part, "remote", "remove", "origin"])        # nothing leads back to a closed path
            if os.path.isdir(path):
                os.rmdir(path)
            beside = tempfile.mkdtemp(prefix=".clone-", dir=os.path.dirname(path))        # on the room's own disk: it is there whole, or not at all
            try:
                os.rename(shutil.move(part, os.path.join(beside, "clone")), path)
            finally:
                shutil.rmtree(beside, ignore_errors=True)
            out.append("the space %s: cloned into %s" % (name, path))
            led = reachcheck.Seen(closed, os.path.expanduser("~"))
            led.folder("it", path, reachcheck.runs)
            out += ["the space %s: %s. The list does not end before that is mended and committed there" % (name, w) for w in led.leads]
        else:
            os.makedirs(path, exist_ok=True)
            run(["git", "init", "-q", "--template=", "-b", s["branch"], path])        # no hooks of the owner's template: a space has the merge trigger
            empty_commit(config, path, "%s: empty first commit" % name)
            out.append("the space %s: a new repository at %s" % (name, path))
    return out


def not_installed(config, release):
    """What of a release's root parts is not on the machine as the release has it, or None."""
    import fleetkit
    if fleetkit.pinned_files(fleetkit.pin_dir(config)) != fleetkit.release_hooks(release):
        return "the hooks in %s are not %s's" % (fleetkit.pin_dir(config), release)
    if fleetkit.installed_text(config.ops["managed_settings"]) != json.dumps(fleetkit.managed_settings(config), indent=2) + "\n":
        return "the machine's managed settings (%s) are not %s's" % (config.ops["managed_settings"], release)
    return None


def install(config, release, yes):
    """The release and its root parts, by the installer itself, in the owner's terminal: sudo may ask them for a password."""
    import fleetkit
    release = config.kit_release or release        # the owner may have installed a newer one since
    if config.kit_release and not os.path.exists(os.path.join(folder(config), "installing")) and not not_installed(
            config, release) and all(
            fleetkit.hooks_path_of(s["dir"]) == fleetkit.trigger_dir(config) for s in config.spaces.values()):
        return                                    # else a repository made since then has no merge trigger yet
    os.makedirs(folder(config), mode=0o700, exist_ok=True)
    mark = os.path.join(folder(config), "installing")
    open(mark, "w").close()
    sys.stdout.flush()
    run([sys.executable, os.path.join(BIN, "factory"), "apply", "kit", release, "--first"] + (["--yes"] if yes else []), cwd=config.root,
        env=dict(os.environ, FACTORY_TOML=config.path), quiet=False)
    os.remove(mark)


def timer_line(config):
    log = os.path.join(config.at_root(config.layout["tools_dir"]), "repair", "lookout.log")
    return "* * * * * %s %s --config %s >> %s 2>&1 %s" % (config.ops["system_python"], os.path.join(BIN, "lookout.py"), config.path, log,
                                                         timer_mark(config))


def timer_mark(config):
    return "# code-factory lookout: %s" % config.slug


def set_timer(config):
    """The owner's crontab with this factory's one line in it and every other line as it was."""
    line = timer_line(config)
    if any(not PLAIN.match(w) for w in (config.ops["system_python"], BIN, config.path, config.at_root(config.layout["tools_dir"]))):
        raise Wrong("the timer's line cannot carry one of its paths (letters, digits and _ . / - only): %s" % line)
    os.makedirs(os.path.join(config.at_root(config.layout["tools_dir"]), "repair"), exist_ok=True)

    def table():
        r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        if r.returncode and "no crontab" not in r.stderr.lower():
            raise Wrong("crontab -l failed: %s" % r.stderr.strip()[:200])
        return r.stdout
    before = table()
    kept = [ln for ln in before.splitlines() if not ln.endswith(timer_mark(config))]
    if line in before.splitlines() and len(kept) == len(before.splitlines()) - 1:
        return
    r = subprocess.run(["crontab", "-"], input="\n".join(kept + [line]) + "\n", capture_output=True, text=True)
    if r.returncode:
        raise Wrong("crontab - failed: %s" % r.stderr.strip()[:200])
    if table().splitlines() != kept + [line]:
        raise Wrong("the crontab does not read back with the timer's line in it: look at it (crontab -l)")


def tracker_key(config):
    """The tracker's key asked of the owner, where the plan has a tracker and no key is in yet."""
    t = getattr(config, "tracker", None) or {}
    if not t.get("adapter") or os.path.exists(config.at_root(t["key_file"])):
        return
    run([sys.executable, os.path.join(BIN, "factory"), "tracker", "key"], cwd=config.root, env=dict(os.environ, FACTORY_TOML=config.path),
        quiet=False)


def push_setup(config):
    """What pushes the merged work of a space with a remote: the helper, root's, and the key its remote takes, asked of the owner."""
    import pushing
    want = pushing.wanted(config)
    if set(pushing.set_up(config)) == set(want):
        return                                    # or no space has one
    run([sys.executable, os.path.join(BIN, "factory"), "push", "key" if pushing.keyless(config) else "setup"], cwd=config.root,
        env=dict(os.environ, FACTORY_TOML=config.path), quiet=False)


def mcp_secret(config):
    """The MCP server's secret, made once, the owner's alone to read: the server starts with none but this."""
    if not config.mcp["enabled"]:
        return
    path = config.at_root(config.mcp["secret_file"])
    if os.path.exists(path):
        return
    import secrets
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".new"
    with contextlib.suppress(FileNotFoundError):
        os.remove(tmp)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as h:
        h.write("FACTORY_MCP_SECRET=%s\n" % secrets.token_urlsafe(32))
    os.replace(tmp, path)


JOB = ("Put this factory together. The kit has a list for it, one step at a time: `factory step` shows it, `factory step next` asks for "
       "the next step, and the kit does it within a minute or two and says how it went. Go on until the list is done; skip nothing. "
       "When a step does not pass, its line says what is wrong: find the cause, mend it as your charter says (`factory repair` for a "
       "fault of the kit's), and ask for the step again. What only the owner can mend goes to them in one line, by letter, and you "
       "stop there. Start no other agent: that is the owner's, once the list is done.")


LOCKED = 120                                     # seconds the kit's own work is waited for; after them the start goes on as it is


def start_millwright(config, marks):
    """marks: which of the owner's downs came before this command (restarts.asked). A whole one is undone by it, as by `factory up`,
    or the kit does no step; each other agent keeps its own."""
    import fleetagent
    import repair
    import restarts
    stem = repair.millwright(config)
    # the timer is in by now: a look at a session with no claude in it yet would close it as one that stopped
    with restarts.worker(config, "lookout", wait=LOCKED), restarts.worker(config, "restarts", wait=LOCKED):
        code, said = restarts.factory_up(config, ["up", "--job", stem], {"CLAUDE_ARGS": shlex.quote(JOB), "FACTORY_ASKED": marks})
    if code == 3:                                # up already: its job as a letter
        path = fleetagent.file_letter(config, stem, "put-together", "Put this factory together",
                                      "a reply: once the list is done, or what stops it", JOB, next_free=True)
        owe(config, path)
        tell_again(config)                       # and the timer, each minute, where the line did not go in
    elif code:
        raise Wrong("the millwright did not start: %s" % (said or "factory-up exit %d" % code))
    woken(config, time.time())
    restarts.undo_down_of_all(config, marks)


def to_take(plan):
    """What the step `intake` takes in, or None."""
    return {"vault": plan.older(), "phases": plan.data["take_in"].get("phases") or {}} if plan.older() else None


def parts(plan, config, yes, out):
    """What the owner's command does, in order: (what it says, do)."""
    import restarts
    st, marks = read_state(config) or {}, restarts.asked(config)

    def begin():
        now = time.time()
        env = restarts.env_now(config)
        left = sorted(k for k in restarts.env_kept(config) if os.environ.get(k) and k not in env)
        write_state(config, dict(read_state(config) or {}, begun=st.get("begun") or now, env=env, env_left=left, release=plan.release,
                                 take_in=to_take(plan)))
        if left:
            out("   %s has a password in it, so it is written down nowhere, and the steps the kit does by itself run without it" % " and ".join(left))

    def the_spaces():
        for line in make_spaces(config, plan.sources()):
            out("   " + line)
    return [("the folders the install writes into, and the millwright's", lambda: first_folders(config)),
            ("the spaces' repositories", the_spaces),
            ("release %s of the kit, with its parts that need root" % plan.release, lambda: install(config, plan.release, yes)),
            ("the tracker's key", lambda: tracker_key(config)),
            ("what pushes the merged work of a space with a remote, and its key", lambda: push_setup(config)),
            ("the MCP server's secret, in a file only you read", lambda: mcp_secret(config)),
            ("the timer that looks at the watcher each minute, a line of your crontab", lambda: set_timer(config)),
            ("the record of what is left to do", begin),
            ("the millwright", lambda: start_millwright(config, marks))]


def put_together(argv, out=print):
    """-> exit code. Refusals as fleetlib's."""
    import factory_config
    import takein
    refuse = lib().refuse
    if argv == ["--example"]:
        out(EXAMPLE.rstrip("\n"))
        return 0
    yes, dry = "--yes" in argv, "--dry-run" in argv
    args = [a for a in argv if a not in ("--yes", "--dry-run")]
    if len(args) != 1 or args[0].startswith("-"):
        refuse(USAGE)
    plan = Plan(args[0])
    if plan.wrong:
        refuse("the plan cannot be used:\n   " + "\n   ".join(plan.wrong))
    os.environ["FACTORY_TOML"] = plan.toml
    kept = os.path.join(folder(plan.config), "plan.toml")
    again, taken = os.path.exists(kept), False
    if again:
        with open(kept, "rb") as h:
            same = h.read() == plan.raw
        if not same:                             # where a space is cloned from may be mended: the settings do not hold it
            was = Plan(kept, plan.path)
            used = factory_config.load(plan.toml) if os.path.exists(plan.toml) else None
            begun = used.kit_release if used else None
            taken = plan.data["take_in"] != was.data["take_in"]
            if taken and "intake" in steps_done(read_state(plan.config) or {}):
                refuse("the plan's [take_in] is another now, and the list is past the step that takes a project in (intake): one is taken in at the start alone")
            named = taken and Plan(kept, plan.path, False).text == Plan(args[0], None, False).text       # and nothing else
            if was.text != plan.text and not named or was.release != plan.release and begun:
                refuse("this factory is being put together from another plan, kept at %s: what is in %s is its settings now. Change that "
                       "file for anything but a space's `from` (or the release, before one is installed), and run this with the plan as it was" % (kept, plan.toml))
            joined = takein._joined(plan.config.vault_dir) if taken else None
            if joined and not (plan.older() and takein.has(plan.older(), joined)):
                refuse("the vault has the pages of %s already, and [take_in] names another now: one that has its commit %s, as a moved copy does, goes on" % (
                    was.older(), joined[:12]))
            if named and used and plan.older() and plan.older() not in used.closed:       # the settings are the file's now: this is the one line of it that goes with it
                refuse("the plan takes a project in now: add \"%s\" to [reach] closed in %s first, so that no agent reads it, and run this again" % (
                    plan.older(), plan.toml))
            wrong = (older_refusals(plan) if taken else []) + release_refusals(begun or plan.release) + source_refusals(plan, used, was)
            if wrong:
                refuse("the plan cannot be used:\n   " + "\n   ".join(wrong))
        st = read_state(plan.config) or {}
        if st.get("ended"):
            refuse("this factory was put together on %s: factory up starts it" % time.strftime("%Y-%m-%d", time.localtime(st["ended"])))
    else:
        wrong = refusals(plan)
        if wrong:
            refuse("nothing was written:\n   " + "\n   ".join(wrong))
    config = factory_config.load(plan.toml) if os.path.exists(plan.toml) else plan.config
    todo = parts(plan, config, yes, out)
    out("%s, for %s, at %s%s" % (config.name, config.owner, config.root, ": gone on with where it stopped" if again else ""))
    if not os.path.exists(plan.toml):
        out("   %s will say:\n%s" % (plan.toml, "".join("      %s\n" % ln for ln in plan.text.splitlines() if ln).rstrip("\n")))
    for name, s in config.spaces.items():
        out("   the space %s, in the room %s: %s%s" % (name, s["room"], s["dir"], " from %s" % plan.sources()[name] if name in plan.sources() else ""))
    if plan.older():
        out("   a project under way is taken in from %s, which is only read" % plan.older())
    for p in config.closed:
        out("   closed to every agent: %s%s" % (p, "" if os.path.lexists(p) else ", WHICH IS NOT THERE: is it spelled right?"))
    for n, (what, _) in enumerate(todo, 1):
        out("   %d  %s" % (n, what))
    out("   then the millwright does the rest, step by step: %s" % ", ".join(n for n, _, _ in STEPS))
    out("   no other agent starts until you type factory up")
    if dry:
        out("dry run: nothing changed.")
        return 0
    if not yes:
        import fleetagent
        if not fleetagent.confirm("Put it together?"):
            out("nothing was done.")
            return 0
    import restarts
    os.makedirs(folder(config), mode=0o700, exist_ok=True)
    with restarts.worker(config, "together") as got:          # never beside a step the kit is doing, nor a second one of these
        if not got:
            refuse("the kit is doing a step of this factory's list (factory step): run this again when it is done")
        if not again or not same:
            with open(kept + ".new", "wb") as h:
                h.write(plan.raw)
            if taken and "intake" in steps_done(read_state(config) or {}):
                refuse("the project was taken in just now: [take_in] stays as it was")
            if again and (taken or plan.older()):             # before the plan is kept: whatever stops this run, the list knows of it
                write_state(config, dict(read_state(config) or {}, take_in=to_take(plan)))
            os.replace(kept + ".new", kept)
        for n, (what, do) in enumerate([("factory.toml", lambda: write_toml(plan))] + todo):
            try:
                do()
            except Wrong as problem:
                raise lib().Failed("%s: %s. Nothing after it was done; once it is mended, run this again: it goes on from here" % (
                    what, problem)) from None
            out("   ok  %s" % what)
    out("the millwright is at work: `factory step`, in %s, shows how far it is; it writes you when the list is done or stops" % config.root)
    return 0


def put_together_main(argv, prog="factory put-together"):
    """No factory is there yet to keep a run log, so the owner's shell is asked for here."""
    why = "CLAUDECODE is set" if "CLAUDECODE" in os.environ else lib().owner_shell_refusal()
    if why:
        print("%s: refused: %s: this runs only from the owner's own shell" % (prog, why), file=sys.stderr)
        return 2
    try:
        return put_together(argv)
    except lib().Refused as refusal:
        print("%s: refused: %s" % (prog, refusal), file=sys.stderr)
        return 2
    except (lib().Failed, Wrong, OSError, ValueError) as failure:
        print("%s: error: %s" % (prog, failure), file=sys.stderr)
        return 1


# ---------------------------------------------------------------- the list

def step_folders(config):
    import fleetagent
    steps, _ = fleetagent.plan_init(config, [])
    do_steps(steps)
    vault_repository(config)
    return ["%d made" % len(steps) if steps else "all there"]


def commit_page(config, page):
    """A page this list wrote in a space's repository, committed on its branch, and nothing else there: an order's copy has what is
    committed, and no order is merged where something is not. One its owner has git ignore stays as it is. One that was there and not
    committed is no such page: the plan is refused for it (space_refusals), where the orders have copies, and in any other space nothing is committed."""
    import copies
    for s in [s for n, s in config.spaces.items() if copies.on(config, n)]:
        top = os.path.realpath(s["dir"])
        name = os.path.relpath(os.path.realpath(page), top)
        if name.startswith("..") or not os.path.isfile(page) or os.path.islink(page):
            continue

        def git(*args):
            return subprocess.run(["git", "-C", top, *args], capture_output=True, text=True).stdout.strip()
        if git("rev-parse", "--show-toplevel") != top or not git("rev-parse", "--verify", "--quiet", "HEAD") or git("symbolic-ref", "--quiet", "HEAD") != "refs/heads/" + s["branch"] or git("check-ignore", "--", name) or not git(
                "status", "--porcelain", "--untracked-files=all", "--", name):
            continue
        git_as(config, top, "add", "--", name)
        git_as(config, top, "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", "commit", "-q", "--no-verify", "-m",
               "%s: the page an agent reads first" % name, "--only", "--", name)


def step_agents(config):
    """Each agent's folder, and a page in each space that has none, as `factory new` gives them."""
    import fleetagent
    import fleetsettings
    import importline
    import repair
    steps, _ = fleetagent.plan_init(config)
    do_steps(steps)
    for name, s in config.spaces.items():
        page = os.path.join(s["dir"], "CLAUDE.md")
        room = config.agents[s["room"]]
        if os.path.isdir(s["dir"]) and not os.path.lexists(page):
            values = fleetagent.values_for(config, s["room"], "room", config.at_root(room["dir"]), room["model"], room["context"])
            text = fleetagent.fill_text(fleetagent.template("component", "CLAUDE.md"), dict(values, component=name))
            with open(page, "x", encoding="utf-8", newline="\n") as h:
                h.write(text)
        commit_page(config, page)
    kept = []
    for stem, a in config.agents.items():         # a page that came with the folder loads no rules without the import on top
        page = os.path.join(config.at_root(a["dir"]), "CLAUDE.md")
        to = os.path.realpath(page)
        if os.path.islink(page) and not to.startswith(os.path.realpath(config.at_root(a["dir"])) + os.sep):
            raise Wrong("%s is a link out of the room, to %s, which this step does not write in: put a page there instead" % (page, to))
        page = to if os.path.islink(page) else page         # a link to another page of the room's stays one
        first = fleetagent.import_line(config, stem)
        with open(page, encoding="utf-8") as h:
            text = h.read()
        if not importline.same(page, text.split("\n", 1)[0], first):
            with open(page + ".new", "w", encoding="utf-8", newline="\n") as h:
                h.write(first + "\n\n" + text)
            os.replace(page + ".new", page)
            kept.append(page)
        commit_page(config, page)
    for stem, a in config.agents.items():
        local = os.path.join(config.at_root(a["dir"]), ".claude", "settings.local.json")
        # it came with a space cloned into the room's own folder; the millwright's, which runs, holds what the owner answered it
        others = [local] if stem != repair.millwright(config) and os.path.lexists(local) else []
        for path, text in fleetagent.definitions(config, stem):
            with open(path, encoding="utf-8") as h:
                others += [] if h.read() == text else [path]
        if others:
            raise Wrong("%s has files that are not the kit's, where the kit's are read: %s. The owner moves them away" % (stem, ", ".join(others)))
        got = fleetsettings.status(config, stem)
        if got["state"] != "in line":
            raise Wrong("the settings of %s are not what factory.toml gives (%s): the owner runs `factory apply settings`" % (
                stem, fleetsettings.WHY.get(got["state"], got["state"])))
    return ["%s: %d files or folders made" % (", ".join(config.agents), len(steps))] + (
        ["the line that loads an agent's rules put on top of %s" % ", ".join(kept)] if kept else [])


def ask_fence(config, stem, tool, tool_input):
    """What the installed dispatcher answers a session of an agent. -> (exit code, its words)."""
    folder_ = config.at_root(config.agents[stem]["dir"])
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "FACTORY"))}
    r = subprocess.run([config.ops["system_python"], os.path.join(os.path.expanduser(config.ops["dispatch_dir"]), "dispatch.py")],
                       input=json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": folder_}), capture_output=True, text=True,
                       env=dict(env, CLAUDE_PROJECT_DIR=folder_), timeout=60)
    return r.returncode, r.stderr.strip()


def step_fences(config):
    """The installed fence, read back, then asked: each agent's own folder, and what is closed to it."""
    import reach
    release = config.kit_release
    again = "the owner runs `factory put-together` with the plan again, or `factory apply kit %s`" % release
    why = not_installed(config, release)
    if why:
        raise Wrong("%s: %s" % (why, again))
    closed = reach.of(config, KIT)
    asked = 0
    for stem, a in config.agents.items():
        own = os.path.join(config.at_root(a["dir"]), ".factory", "probe.md")
        may = ("Bash", {"command": "factory desk jobs"}, "its own command") if a["type"] == "desk" else ("Read", {"file_path": own}, "a file in its own folder")
        code, said = ask_fence(config, stem, *may[:2])
        if code:
            raise Wrong("the fence refuses %s %s: %s" % (stem, may[2], " ".join(said.split())[:300]))
        for tool, path in [("Write", config.path)] + [(t, os.path.join(p, "probe.md")) for p, _ in closed.paths for t in ("Read", "Write")]:
            code, said = ask_fence(config, stem, tool, {"file_path": path, "content": ""})
            asked += 1
            if code != 2 or "FAIL_CLOSED" in said:
                raise Wrong("the fence does not hold %s from %s (%s): %s" % (stem, path, tool, " ".join(said.split())[:200] or "allowed"))
    return ["%d agents, %d refusals asked for and given" % (len(config.agents), asked)]


def step_environments(config):
    import restarts
    import versions
    rooms = [s for s in config.agents if config.env_name(s)]
    if not rooms:
        return ["no room has one"]
    failed, bad, auto = {}, [], [s for s in rooms if config.agents[s]["env"] == "auto"]
    for stem in rooms:                             # the first to ask has all that lack one built with its own (versions.first): the time of a build for each
        lack = [s for s in auto if not versions.has_its_own(config, s)]
        code, said = restarts.factory_up(config, ["envs", "--create", stem], seconds=2 * versions.BUILD_SECONDS * max(1, len(lack)))      # its Python, then its libraries
        if code:
            failed[stem] = said
    for stem in rooms:                             # read back, whatever its making said
        if stem not in auto:
            why = named_wrong(config, config.env_name(stem))
            if why:
                bad.append(stem)
                failed.setdefault(stem, why)
            continue
        r = subprocess.run([sys.executable, os.path.join(BIN, "versions.py"), "built", stem], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                           env=dict(os.environ, FACTORY_TOML=config.path))
        if r.returncode:
            bad.append(stem)
    for stem in [s for s in failed if s not in bad]:         # whole all the same: a later room's ask may have built it. Asked once more
        code, said = restarts.factory_up(config, ["envs", "--create", stem], seconds=2 * versions.BUILD_SECONDS)
        if code:
            failed[stem] = said
        else:
            del failed[stem]
    if failed or bad:
        left = [k for k in (read_state(config) or {}).get("env_left") or [] if not os.environ.get(k)]
        raise Wrong("the environment of %s is not whole: %s%s" % (", ".join(sorted(set(bad) | set(failed))), "; ".join(
            "%s: %s" % one for one in failed.items()) or "factory envs shows it",
            ". The kit ran it without the owner's %s, which has a password in it: where the network needs that, the owner types `factory step "
            "environments` in the terminal that has it" % " and ".join(left) if left else ""))
    return [", ".join("%s (%s)" % (config.env_name(s), s) for s in rooms)]


def step_spaces(config):
    import copies
    import fleetkit
    import merging
    import pushing
    import spaces
    for name, s in config.spaces.items():
        why = spaces.why_not(config, name)
        if why:
            raise Wrong(why)
        if not spaces.has_branch(s["dir"], s["branch"]):
            raise Wrong("the space %s has no branch %s" % (name, s["branch"]))
        why = unborn(s)
        if why:
            raise Wrong("the space %s: %s" % (name, why))
        if fleetkit.hooks_path_of(s["dir"]) != fleetkit.trigger_dir(config):
            raise Wrong("the merge trigger is not on the space %s: the owner runs `factory apply kit %s`" % (name, config.kit_release))
        why = copies.on(config, name) and (merging.not_as_committed(s) or no_submodule(s["dir"]))
        if why:
            raise Wrong("no order can be merged in the space %s: %s" % (name, why))
        why = not_pushed(config, name, s["dir"])
        if why:
            raise Wrong(why)
    unset = sorted(set(pushing.wanted(config)) - set(pushing.set_up(config)))
    if unset:
        raise Wrong("nothing of %s can be pushed to its remote yet: the owner runs `factory push %s" % (
            ", ".join(unset), "key` with a key for its host" if pushing.keyless(config) else "setup`"))
    stray = spaces.unlisted(config)
    untested = [n for n, s in config.spaces.items() if s["test"] is None]
    return ["%d" % len(config.spaces)] + (["no test command yet: %s" % ", ".join(untested)] if untested else []) + (
        ["repositories in a room that no space names, which take no order: %s" % ", ".join(str(x) for x in stray)] if stray else [])


def step_monitor(config):
    import monitorwatch
    import restarts
    if not config.monitor.get("enabled"):
        return ["none (monitor.enabled is false)"]
    if restarts.monitor_down(config, time.time()):
        problem = restarts.restart_monitor(config)
        if problem:
            raise Wrong("the monitor does not come up: %s" % problem)
    return ["up, %s, port %d" % (monitorwatch.session(config), config.monitor["port"])]


def step_mcp(config):
    import factory_up_settings
    import fleetagent
    import fleetkit
    import restarts
    if not config.mcp["enabled"]:
        return ["none (mcp.enabled is false)"]
    if config.mcp["tmux_session"] not in fleetagent.tmux_sessions() or not factory_up_settings.listening(config):     # a failed start leaves its session
        problem = restarts.restart_mcp(config, restarts.asked(config))
        if problem:
            raise Wrong("the MCP server does not come up: %s" % problem)
    ok, line = fleetkit.mcp_line(config)
    if not ok or not line.startswith("ok"):
        raise Wrong(line)
    return ["up, %s, port %d" % (config.mcp["tmux_session"], config.mcp["port"])]


def step_desk(config):
    t = getattr(config, "tracker", None) or {}
    if not t.get("adapter"):
        return ["no tracker: every notice goes to the owner's mailbox"]
    import tracker
    said = io.StringIO()
    if tracker.check(config, said):
        lines = [ln for ln in said.getvalue().splitlines() if ln.startswith("FAIL")]
        raise Wrong("the tracker: %s" % (lines or [said.getvalue().strip()])[0])
    return [said.getvalue().splitlines()[0]]


def step_intake(config):
    import takein
    take = (read_state(config) or {}).get("take_in")
    if not take:
        return ["a new project: nothing to take in"]
    try:
        return takein.take(config, take["vault"], take["phases"]) + tell_vault(config)
    except takein.Wrong as problem:
        raise Wrong(str(problem)) from None


def tell_vault(config):
    """One letter to the vault of what of an older factory only it can settle, once. -> lines."""
    import repair
    import takein
    st, some = read_state(config) or {}, takein.for_vault(takein.read(config.vault_dir))
    stem = next((s for s, a in sorted(config.agents.items()) if a["type"] == "vault"), None)
    if not some or not stem or st.get("vault_told"):
        return []
    repair.letter(config, stem, "taken-in", "What the older factory's project leaves for you to settle: %d" % (len(some) - 1), "a vault update",
                  "A project under way was taken in, and what follows is on no requirement of the spec, or says otherwise than a page does. Settle "
                  "each: it belongs to a requirement of the spec, and the page says so; the spec lacks it, and it is written; or it is dropped, "
                  "with the reason in the change. `factory board before <its older name>` shows the older item whole, and `factory board before` "
                  "this list.\n\n%s" % "\n".join("- " + l.strip() for l in some[1:]))
    write_state(config, dict(read_state(config) or {}, vault_told=time.time()))
    return ["%d for the vault to settle: it has a letter" % (len(some) - 1)]


def step_suites(config):
    import takein
    try:
        return takein.suites(config)
    except takein.Wrong as problem:
        raise Wrong(str(problem)) from None


def step_reach(config):
    import reachcheck
    led, blind = reachcheck.look(config)
    if led:
        raise Wrong("%s%s" % (led[0], "; and %d more (factory check reach)" % (len(led) - 1) if led[1:] else ""))
    return ["nothing found that leads to a closed path or another factory", "%d things that cannot be proved: factory check reach lists "
            "them" % len(blind)]


def step_release(config):
    """`factory verify`, which puts the install on the record once every part reads back."""
    import fleetkit
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            fleetkit.verify([], lib().Context(), config)
    except (lib().Failed, lib().Refused) as problem:
        lines = [ln.strip() for ln in said.getvalue().splitlines() if ln.strip().startswith("FAIL")]
        raise Wrong("%s%s" % (lines[0] if lines else problem, "; and %d more (factory verify)" % (len(lines) - 1) if lines[1:] else "")) from None
    return ["%s reads back whole" % config.kit_release]


STEPS = (
    ("folders", "the vault, the mailboxes and the run queue", step_folders),
    ("agents", "each agent's folder, settings, subagents and skills", step_agents),
    ("fences", "the installed fence read back, and asked", step_fences),
    ("environments", "each room's environment", step_environments),
    ("spaces", "each space's repository, branch and merge trigger", step_spaces),
    ("monitor", "the monitor up and beating", step_monitor),
    ("mcp", "the factory's MCP server up", step_mcp),
    ("desk", "the owner's tracker answers", step_desk),
    ("intake", "an older factory's project taken in, and counted", step_intake),
    ("reach", "nothing of a room's leads to a closed path or another factory", step_reach),
    ("suites", "each space's suite run once: the starting line, not a gate", step_suites),         # after reach: their tests lead to nothing closed
    ("release", "every part of the release reads back", step_release),
)
TWICE = 2                                # a step that fails this often is a letter to the owner


def work(config, now=None):
    """The kit's part: the step that is asked for, done. -> lines."""
    import halt
    st = read_state(config)
    if not st or not st.get("begun") or not st.get("asked") or halt.door(config):
        return []
    name = st["asked"]
    fn = next((f for n, _, f in STEPS if n == name), None)
    steps = st.setdefault("steps", {})
    was = steps.get(name) or {}
    order = [n for n, _, _ in STEPS]
    if fn is None or any(n not in steps_done(st) for n in order[:order.index(name)]):
        st["asked"] = None
        write_state(config, st)
        return ["%s: not done: a step before it has not passed" % name]
    began = time.time() if now is None else now
    st["doing"] = {"step": name, "t": began}
    write_state(config, st)
    try:
        said, problem = fn(config), None
    except Wrong as wrong:
        said, problem = [], " ".join(str(wrong).split())
    except Exception as wrong:                    # a fault of the kit's: said as one, for the millwright to repair
        said, problem = [], "%s: %s" % (type(wrong).__name__, " ".join(str(wrong).split()))
    st = read_state(config) or st
    st.pop("doing", None)
    st["asked"] = None
    done = began if now is not None else time.time()
    if problem is None:
        st["steps"][name] = {"t": done, "said": said}
    else:
        failed = (was.get("failed") or 0) + 1
        st["steps"][name] = {"wrong": problem, "at": done, "failed": failed}      # one that passed before counts no more
    over = problem is None and next_step(st) is None and not st.get("ended")
    if over:
        st["ended"] = done
    write_state(config, st)
    if not over and done - (st.get("asked_at") or done) > WAIT - 10:           # nobody may be waiting for it any more
        said_so = tell_millwright(config, name, problem)
        if said_so:
            said = said + [said_so]
    if problem is not None and st["steps"][name]["failed"] == TWICE:
        tell(config, "put-together-%s" % name, "Putting the factory together stops at: %s" % name, "The step `%s` has not passed twice: %s\n\n"
             "The millwright has it. Nothing after it is done until it passes; `factory step` shows the list." % (name, problem))
    if over:
        tell(config, "put-together-done", "The factory is put together: factory up starts it", "Every step of the list has passed:\n\n%s\n\n"
             "Only the millwright runs. `factory up`, from your own shell, starts the rest. `factory check reach` lists what "
             "could not be proved about the paths that are closed.%s" % ("\n".join(lines_of(st)), start_page(config)))
    return ["%s: %s" % (name, problem or "; ".join(said) or "ok")]


def start_page(config):
    """v2.0.0 (part 6, K4): `factory check start`'s page for the letter, and its short form on the tracker. Neither stops the list: it is done."""
    import startcheck
    try:
        got = startcheck.page(config)
        startcheck.notice(config, got)
        return "\n\n`factory check start`, as it says now:\n\n%s" % "\n".join(startcheck.lines(got))
    except Exception as problem:
        return "\n\nRead `factory check start` first: its page could not be made here (%s)." % type(problem).__name__


def tell_millwright(config, name, problem):
    """A letter to the millwright, and the line in its session that says so: no watcher is there to tell it. -> why not, or None."""
    import repair
    path = repair.letter(config, repair.millwright(config), "step-%s" % name, "The step %s has ended" % name, "a reply: once the list is done, or what stops it",
                         "The step `%s` %s.\n\nGo on: `factory step next`." % (name, "did not pass: " + problem if problem else "has passed"))
    if path is None:                             # it is kept, and the timer writes it and tells of it (repair.send_unsent)
        return "the millwright could not be told yet: its letter could not be written"
    owe(config, path)
    return tell_again(config)


def owe(config, path):
    """A letter the millwright is to be told of, the last one: a file of its own, since a repair writes it beside a step. None: told."""
    at = os.path.join(folder(config), "untold")
    if path is None:
        with contextlib.suppress(FileNotFoundError):
            os.remove(at)
        return
    os.makedirs(folder(config), mode=0o700, exist_ok=True)
    with open(at + ".new", "w", encoding="utf-8") as h:
        h.write(path)
    os.replace(at + ".new", at)


def owed(config):
    try:
        with open(os.path.join(folder(config), "untold"), encoding="utf-8") as h:
            return h.read() or None
    except FileNotFoundError:
        return None


def alone(config):
    """Whether this factory was put together, or is being, and has not run yet: no watcher tells the millwright of a letter."""
    import restarts
    return read_state(config) is not None and restarts.was_running(config) is None


def tell_again(config, now=None):
    """The line that a letter lies there, typed until it went in: no watcher delivers one that is owed. -> why not yet, or None."""
    import fleetagent
    import repair
    path = owed(config)
    if not path or (read_state(config) or {}).get("asked"):
        return None
    if held_by_usage(config, time.time()):       # as everybody else's: nothing is typed while the gate is shut
        return "the millwright is not told yet: the usage gate is shut, and the timer tells it once it opens"
    try:
        said = fleetagent.poke(config, repair.millwright(config), None, path)
    except (lib().Refused, lib().Failed, OSError) as wrong:
        said = str(wrong)
    if not said.startswith("poked"):
        return "the millwright is not told yet, and the timer tries again each minute: %s" % said
    if owed(config) == path:                     # else a later one came meanwhile
        owe(config, None)
    repair.write_json(still_path(config), dict(repair.read_json(still_path(config), None) or {}, told=time.time() if now is None else now))
    return None


def still_path(config):
    return os.path.join(folder(config), "still.json")


def woken(config, now):
    """The millwright's session starts now, or is not there: how long the list lies still is counted from here."""
    import repair
    os.makedirs(folder(config), mode=0o700, exist_ok=True)
    repair.write_json(still_path(config), {"from": now})


def go_on(config, now):
    """The timer's: a list that lies still while the millwright's session is up (else: woken). An ended turn, or a limit it ran into, wakes by
    itself no more than that: a letter after QUIET, its line typed again each AGAIN, REMINDERS in all, the owner told at the second."""
    import repair
    st = read_state(config) or {}
    if not going(config) or st.get("asked") or st.get("doing"):
        return
    name = next_step(st)
    was = repair.read_json(still_path(config), None) or {}
    since = max([st["begun"]] + [t for s in (st.get("steps") or {}).values() for t in (s.get("t"), s.get("at")) if t] + [was.get("from") or 0])
    if was.get("since") != since:                # something moved: a new spell
        was = {"since": since, "from": was.get("from"), "n": 0, "t": since, "told": was.get("told")}
    if was["n"] >= REMINDERS or now < max(was["t"], was.get("told") or 0) + (AGAIN if was["n"] else QUIET):
        return
    other = owed(config) if "-go-on-" not in os.path.basename(owed(config) or "") else None       # one that did not go in yet says it too
    if not other and (not was.get("path") or not os.path.exists(was["path"])):         # it may have filed the first
        was["path"] = repair.letter(config, repair.millwright(config), "go-on-%s" % name, "The list waits at the step %s" % name,
                                    "a reply: once the list is done, or what stops it", "Nothing of the list has moved for a while. Once what "
                                    "stopped it is mended, or if nothing did: `factory step next`.")
    was.update(n=was["n"] + 1, t=now)
    repair.write_json(still_path(config), was)
    if was.get("path") and not other:
        owe(config, was["path"])
    if was["n"] == 2:
        tell(config, "put-together-still", "Putting the factory together lies still at: %s" % name, "The step `%s` is next, and the millwright has "
             "not gone on, though it was told to. Its session is up: look at it (`factory attach %s`). The list goes on from there with "
             "`factory step next`." % (name, repair.millwright(config)))


def tell(config, slug, subject, text):
    import repair
    repair.tell_owner(config, slug, subject, text)


def lines_of(st):
    out = []
    for name, what, _ in STEPS:
        s = (st.get("steps") or {}).get(name) or {}
        word = "ok  " if s.get("t") else "FAIL" if s.get("wrong") else "    "
        if (st.get("doing") or {}).get("step") == name:
            word = "now "
        elif st.get("asked") == name:
            word = "next"
        out.append("%s %-13s %s%s" % (word, name, what, ": " + (s.get("wrong") or "; ".join(s.get("said") or [])) if s else ""))
    return out


def ask_step(config, name, wait=None, pause=time.sleep, clock=time.monotonic):
    """`factory step next` or one by its name: asked for, then waited for. -> (lines, whether it did not pass)."""
    import halt
    import restarts
    refuse = lib().refuse
    st = read_state(config)
    if not st or not st.get("begun"):
        refuse("no factory is being put together here: the owner begins it with `factory put-together <plan>`")
    if st.get("ended") and name != "suites" and st.get("asked") != "suites":       # a suite that was held is run once it can be: judged anew, no gate
        refuse("the list is done: factory up, the owner's, starts the factory (`factory step suites` runs what suite did not run)")
    why = halt.door(config)
    if why:
        refuse(why)
    why = restarts.no_start(config)              # the kit does no step then
    if why:
        refuse("%s: with the same plan, `factory put-together` does it, and the list goes on" % why)
    order = [n for n, _, _ in STEPS]
    if name != "next" and name not in order:
        refuse("%r is no step (%s)" % (name, ", ".join(order)))
    if st.get("asked"):
        name = st["asked"]
    else:
        due = next_step(st)
        name = due if name == "next" else name
        if due and order.index(name) > order.index(due):          # one that passed before too: the kit would not do it now
            refuse("%s comes after %s, which has not passed: no step is skipped" % (name, due))
        st["asked"], st["asked_at"] = name, time.time()
        owe(config, None)                        # it goes on, and its own turn's end shows it what lies in issues
        write_state(config, st)
        if "CLAUDECODE" not in os.environ:       # the owner's own shell may begin the kit's work; an agent's waits for the timer
            restarts.spawn(config, "together")
    wait = float(os.environ.get("FACTORY_STEP_WAIT", WAIT)) if wait is None else wait
    end = clock() + wait
    while True:
        st = read_state(config) or {}
        if st.get("asked") != name:
            s = (st.get("steps") or {}).get(name) or {}
            due = next_step(st)
            if s.get("t"):
                return ["ok   %s: %s" % (name, "; ".join(s.get("said") or [])),
                        "next: %s (factory step next)" % due if due else "the list is done, and the owner has a letter: end your turn"], False
            return ["FAIL %s: %s" % (name, s.get("wrong") or "it was not done"),
                    "mend the cause, then: factory step suites" if st.get("ended") else
                    "mend the cause, then: factory step next. Nothing after it is done until it passes"], True
        if clock() >= end:
            return ["%s is %s; the kit begins one within a minute. You have a letter when it ends; or wait for it again: factory step next" % (
                name, "under way" if st.get("doing") else "asked for and not begun yet")], False
        pause(2)


def step_body(argv, ctx):
    config = lib().config()
    if not argv:
        st = read_state(config)
        if not st or not st.get("begun"):
            lib().refuse("no factory is being put together here")
        for line in lines_of(st):
            print(line)
        print("done" if st.get("ended") else "next: %s" % next_step(st))
        return
    if len(argv) != 1:
        lib().refuse(STEP_USAGE)
    lines, failed = ask_step(config, argv[0])
    for line in lines:
        print(line)
    if failed:
        raise lib().Failed("the step did not pass")
