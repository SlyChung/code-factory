"""reach.py -- v2.0.0 (part 6, K2): what is out of every agent's reach, and whether a call leads there. Standard library only.

Out of reach: each path of [reach] closed in factory.toml, and each other factory the machine's registry names: its folder,
its mail and vault wherever they are, its tmux sessions, and the addresses its monitor and its MCP server answer on. The write
fence asks this of every call before anything else it judges, for reading as much as writing, in an update window or out of one;
`factory check reach` (bin/reachcheck.py) asks it of what is on the disk.

A path is held as it is written and as where its links lead. A command is held by its text: every word that is a path, from
each folder the command runs in. What a program works out as it runs is past what a hook reads.
"""
import fnmatch
import json
import os
import re
import tomllib

TOOL_PATHS = {"Read": "file_path", "Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "LS": "path",
              "NotebookEdit": "notebook_path", "NotebookRead": "notebook_path", "Grep": "path", "Glob": "path"}
WORDS = re.compile(r"[\s=:;|&<>(),`]+")
HERE = r"(?:localhost|127(?:\.\d+){3}|0\.0\.0\.0|\[?::1?\]?)"


def under(path, base):
    return path == base or path.startswith(base.rstrip(os.sep) + os.sep)


class Reach:
    """paths: [(path, what it is)]; ports: {port: whose}; sessions: [(whose, its prefix, its names when it has no prefix)]."""

    def __init__(self, paths, ports, sessions, mine=(), own_prefix=""):
        self.paths, self.ports, self.sessions, self.mine, self.own_prefix = paths, ports, sessions, list(mine), own_prefix

    def holding(self, path):
        """What a path is in, or None."""
        if any(under(path, m) for m in self.mine):
            return None
        return next((what for closed, what in self.paths if under(path, closed)), None)

    def held_below(self, path):
        """What a folder holds, or None: a search of it would descend into that."""
        return next((what for closed, what in self.paths if under(closed, path) and os.path.lexists(closed)), None)


def others(config):
    """[(slug, entry)] of the machine's other factories. No registry: none. One that cannot be read: an error, for the caller to
    refuse on."""
    path = os.path.join(os.path.expanduser(config.ops["dispatch_dir"]), "factories.json")
    try:
        with open(path, encoding="utf-8") as h:
            data = json.load(h)
    except FileNotFoundError:
        return []
    table = data.get("factories") if isinstance(data, dict) else None
    if not isinstance(table, dict):
        raise ValueError("the factory registry %s has no factories table" % path)
    out = []
    for slug, entry in sorted(table.items()):
        if not isinstance(entry, dict) or not isinstance(entry.get("root"), str):
            raise ValueError("the factory registry's entry %s has no root" % slug)
        if slug != config.slug and os.path.realpath(entry["root"]) != config.root:
            out.append((slug, entry))
    return out


def settings_of(entry):
    """Another factory's factory.toml as it is written, or {}: it may be of a release this one cannot check."""
    try:
        with open(entry["config"], "rb") as h:
            return tomllib.load(h)
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def table(data, name):
    return data.get(name) if isinstance(data.get(name), dict) else {}


def places(slug, entry, data):
    """[(path, what)] of one other factory."""
    root, what = entry["root"], "the folder of another factory, %s" % slug
    out = [(root, what)]
    if isinstance(entry.get("config"), str):
        out.append((os.path.dirname(entry["config"]), what))
    folders = [v for v in table(data, "layout").values() if isinstance(v, str)]
    for name in ("agents", "spaces"):
        folders += [a["dir"] for a in table(data, name).values() if isinstance(a, dict) and isinstance(a.get("dir"), str)]
    out += [(os.path.join(root, os.path.expanduser(f)), what) for f in folders if os.path.isabs(os.path.expanduser(f))
            or f.startswith("..")]
    return out


def of(config, kit=None):
    """-> this factory's Reach."""
    import factory_config
    paths, ports, sessions = [(p, "closed in factory.toml ([reach] closed)") for p in config.closed], {}, []
    for slug, entry in others(config):
        data = settings_of(entry)
        paths += places(slug, entry, data)
        for service in ("monitor", "mcp"):
            port = table(data, service).get("port", factory_config.DEFAULTS[service]["port"])
            if type(port) is int and port not in (config.monitor["port"], config.mcp["port"]):
                ports[port] = "%s of another factory, %s" % ("the monitor" if service == "monitor" else "the MCP server", slug)
        prefix = table(data, "launcher").get("session_prefix", re.sub(r"[^A-Za-z0-9_-]", "-", slug) + "-")
        sessions.append((slug, prefix if isinstance(prefix, str) else "", list(table(data, "agents")) + [
            "vault", "planner", "inspector", "watch", "monitor", "mcp"]))
    seen, whole = set(), []
    for path, what in paths:                       # as it is written, and where it leads
        for p in (os.path.normpath(path), os.path.realpath(path)):
            if p not in seen and not under(config.root, p):      # a layout that names this factory's own folder closes nothing
                seen.add(p)
                whole.append((p, what))
    mine = [os.path.realpath(kit)] if kit else []            # a kit in another factory's folder is still this one's rules
    return Reach(whole, ports, sessions, [m for m in mine if m not in seen], config.launcher["session_prefix"])


def glob_reaches(word, closed):
    """Whether a path with wildcards may name closed or something in it."""
    a, b = os.path.normpath(word).split(os.sep), closed.split(os.sep)
    return "**" in a or len(a) >= len(b) and all(fnmatch.fnmatchcase(y, x) for x, y in zip(a, b))


def path_refusal(reach, literal, recursive=False):
    for p in dict.fromkeys((os.path.normpath(literal), os.path.realpath(literal))):
        what = reach.holding(p)
        if what:
            return "%s is in %s" % (p, what)
        if recursive:
            what = reach.held_below(p)
            if what:
                return "%s holds %s, and this would go down into it" % (p, what)
    return None


def text_refusal(reach, command, folders, home, scan=None, expand=None):
    """Why a command's text leads out of reach, or None. folders: where it runs."""
    text = re.sub(r"\\\n", "", command)
    bare = re.sub(r"['\"\\]", "", text)
    bare = re.sub(r"(?<![\w$])~(?=/|\s|$)|\$\{HOME\}|\$HOME\b", lambda m: home, bare)
    for closed, what in reach.paths:                                          # one with a space in it too
        for m in re.finditer(re.escape(closed) + r"(?![\w.-])", bare):
            if not any(under(bare[m.start():].split()[0], own) for own in reach.mine):
                return "it names %s, %s" % (closed, what)
    folders = list(dict.fromkeys(f for f in folders if f))
    for folder in folders:
        why = path_refusal(reach, folder)
        if why:
            return why
    whole = bare.split()
    for w in [w for w in whole if "{" in w] if expand else []:
        try:
            whole += expand(w)
        except Exception:                                    # too many to work out: it is judged as it is written
            pass
    words = dict.fromkeys(part for w in whole for part in [w] + WORDS.split(w) if part)
    for w in words:
        forms = [w] + ([w[w.index("/"):]] if w.startswith("-") and "/" in w else [])
        for form in forms:
            for folder in folders:
                p = os.path.join(folder, form)
                if "/" not in form and not os.path.islink(p):
                    continue
                if any(c in form for c in "*?["):
                    for closed, what in reach.paths:
                        if form.startswith(("/", "..")) and glob_reaches(p, closed):
                            return "%s may name %s, %s" % (form, closed, what)
                    continue
                try:
                    why = path_refusal(reach, p)
                except (OSError, ValueError):                # no path at all
                    continue
                if why:
                    return why
    for a in getattr(scan, "accesses", None) or []:
        if a.recursive or a.operation == "search":
            why = path_refusal(reach, a.path, True)
            if why:
                return why
    for port, whose in reach.ports.items():
        if re.search(HERE + r"[:\s]+%d(?!\d)" % port, bare) or re.search(r"/dev/tcp/[^/\s]+/%d(?!\d)" % port, bare):
            return "port %d is %s" % (port, whose)
    for c in getattr(scan, "commands", None) or []:
        if c.name == "tmux":
            why = session_refusal(reach, c.args)
            if why:
                return why
    return None


def session_refusal(reach, args):
    for n, a in enumerate(args):
        target = args[n + 1] if a == "-t" and n + 1 < len(args) else a[2:] if a.startswith("-t") and len(a) > 2 else None
        if target is None:
            continue
        name = target.lstrip("=").split(":")[0]
        if reach.own_prefix and name.startswith(reach.own_prefix):
            continue
        for slug, prefix, names in reach.sessions:
            if name.startswith(prefix) if prefix else name in names:
                return "%s is a session of another factory, %s" % (name, slug)
    return None


def refusal(config, payload, cwd, home, kit=None, scan=None, expand=None):
    """Why this call is out of reach, or None."""
    tool, inp = payload.get("tool_name"), payload.get("tool_input")
    if tool != "Bash" and tool not in TOOL_PATHS or not isinstance(inp, dict):
        return None
    reach = of(config, kit)
    if not reach.paths and not reach.ports:
        return None
    if tool == "Bash":
        if not isinstance(inp.get("command"), str):
            return None                            # the fence refuses it itself
        return text_refusal(reach, inp["command"], [cwd] + [c.cwd for c in getattr(scan, "commands", None) or []], home, scan,
                            expand)
    raw = inp.get(TOOL_PATHS[tool])
    raw = raw if isinstance(raw, str) and raw else "."
    if raw == "~" or raw.startswith("~/"):
        raw = home + raw[1:]
    base = os.path.join(cwd, raw)
    if tool != "Glob":
        return path_refusal(reach, base, recursive=tool == "Grep" and os.path.isdir(base))
    pattern = inp.get("pattern") if isinstance(inp.get("pattern"), str) else ""
    fixed = []
    for part in pattern.split("/"):
        if any(c in part for c in "*?[{"):
            break
        fixed.append(part)
    start = os.path.join(base, "/".join(fixed) or ("/" if pattern.startswith("/") else ""))
    return path_refusal(reach, start, recursive=True)
