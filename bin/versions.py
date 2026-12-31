"""versions.py -- one set of versions for the whole project, and one environment for each room built from it (v2.0.0, part 2,
K2). Standard library only.

The list is one file (versions.file): every library the project uses, the outside ones and its own shared ones, each at one
version, and which rooms have it. The kit writes it, and nobody edits it by hand: a change of version is an order of its own,
`factory board add version <library>==<version> ...`, whose steps the kit does (change()):

  1. a new environment beside the one in use, for each room the library is in, built from the list as it would be;
  2. the suite of every space in those rooms, run on it from a copy of the space's branch;
  3. all green: the new environments take over in one write. Any red: nothing changes, and the order goes back to the planner
     naming each space that failed.

What is in use is in <tools_dir>/versions/state.json: `now` and `before`, each a whole set (the list and every room's
environment), so the product goes back as one. An environment is named <naming.env_prefix><room>__<n> and is never changed once
it is built. One that neither set names is removed once nothing runs from it.
"""
import contextlib
import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

BIN = os.path.dirname(os.path.abspath(__file__))
for _p in (BIN, os.path.join(os.path.dirname(BIN), "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

NAME_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")
VERSION_RE = re.compile(r"\s*v?(?:(\d+)!)?(\d+(?:\.\d+)*)(?:[-_.]?(a|b|c|rc|alpha|beta|pre|preview)[-_.]?(\d*))?"
                        r"(?:(?:[-_.]?(?:post|rev|r)[-_.]?(\d*))|-(\d+))?(?:[-_.]?(dev)[-_.]?(\d*))?(?:\+([a-z0-9]+(?:[-_.][a-z0-9]+)*))?\s*",
                        re.IGNORECASE)
MAKERS = ("pip", "setuptools", "wheel")        # what an environment is made with: no library of the project's
MB = 1024 * 1024


class Red(Exception):
    """The change cannot be made: nothing changed, and the order goes back with these words."""


class Waits(Exception):
    """The change cannot be made now (no room on the disk): nothing changed, and it is tried again."""


class Building(Waits):
    """A room's first environment is being built by a process of the kit's: what needs it is asked again."""


def lib():
    import fleetlib
    return fleetlib


# ---------------------------------------------------------------- the list

def plain(name):
    """A library's name as every index reads it: Foo.Bar and foo-bar are one."""
    return re.sub(r"[-_.]+", "-", str(name)).lower()


def list_path(config):
    return config.at_root(config.versions["file"])


def folder(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "versions"))


def empty():
    return {"libraries": {}, "own": {}, "rooms": {}, "brought": {}}


def read_list(path):
    """The list as the file says it: {libraries: {name: version}, own: {name: the space it is in}, rooms: {room: [name]},
    brought: {name: version}}. A missing file is an empty list; one that is no list raises ValueError."""
    import tomllib
    try:
        with open(path, "rb") as h:
            data = tomllib.load(h)
    except FileNotFoundError:
        return empty()
    except tomllib.TOMLDecodeError as problem:
        raise ValueError("%s is no list of versions: %s" % (path, problem))
    wrong = sorted(set(data) - set(empty()))
    if wrong:
        raise ValueError("%s: [%s] is no part of the list (%s)" % (path, wrong[0], ", ".join(empty())))
    out = empty()
    for part in data:
        if not isinstance(data[part], dict):
            raise ValueError("%s: %s is no table: it begins with a line [%s]" % (path, part, part))
    for part in ("libraries", "own", "brought"):
        for name, value in (data.get(part) or {}).items():
            if not isinstance(value, str) or part != "own" and not VERSION_RE.fullmatch(value):
                raise ValueError("%s: %s.%s is %r, not %s" % (path, part, name, value, "a space" if part == "own" else "a version"))
            if plain(name) in MAKERS and part != "brought":
                raise ValueError("%s: %s is what an environment is made with, so it is on no list: take it out" % (path, name))
            if plain(name) in out[part]:
                raise ValueError("%s: %s is there twice" % (path, plain(name)))
            out[part][plain(name)] = value
    for room, names in (data.get("rooms") or {}).items():
        if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
            raise ValueError("%s: rooms.%s is a list of libraries" % (path, room))
        out["rooms"][room] = sorted({plain(n) for n in names})
        lost = [n for n in out["rooms"][room] if n not in out["libraries"]]
        if lost:
            raise ValueError("%s: rooms.%s has %s, which the list gives no version" % (path, room, lost[0]))
    lost = [n for n in out["own"] if n not in out["libraries"]]
    if lost:
        raise ValueError("%s: own.%s has no version in [libraries]" % (path, lost[0]))
    return out


def list_text(got):
    def table(head, note, items):
        return ["", "# " + note, "[%s]" % head] + ["%s = %s" % (json.dumps(k), json.dumps(v)) for k, v in sorted(items.items())]
    return "\n".join(["# Every library of the project, each at one version. The kit writes this file, and nobody edits it: a change is",
                      "# an order, `factory board add version <library>==<version> --why \"<why>\"`."]
                     + table("libraries", "each library the project asks for", got["libraries"])
                     + table("own", "the project's own shared libraries: the space each is built from", got["own"])
                     + table("rooms", "the libraries each room's environment has", got["rooms"])
                     + table("brought", "what those bring with them", got["brought"])) + "\n"


# ---------------------------------------------------------------- versions, compared

def parsed(version):
    """A version as a key that sorts as Python's packaging sorts it (epoch, release, pre, post, dev), or None."""
    m = VERSION_RE.fullmatch(str(version))
    if not m:
        return None
    epoch, release, pre, pre_n, post, dash, dev, dev_n, local = m.groups()
    numbers = [int(n) for n in release.split(".")]
    while len(numbers) > 1 and numbers[-1] == 0:
        numbers.pop()
    is_post = post is not None or dash is not None
    if pre:
        first = ({"a": 0, "alpha": 0, "b": 1, "beta": 1}.get(pre.lower(), 2), int(pre_n or 0))
    elif dev and not is_post:
        first = (-1, 0)                                     # 1.0.dev1 comes before 1.0a1
    else:
        first = (3, 0)
    return (int(epoch or 0), tuple(numbers), first, int((post or dash) or 0) if is_post else -1,
            int(dev_n or 0) if dev else float("inf"))


def is_it(has, asked):
    """Whether an installed version is the one asked for: a build named with it (2.1.0+cu121) is that build and no other."""
    return parsed(has) == parsed(asked) and ("+" not in asked or has.lower() == asked.lower() or re.split("[-_.]", has.lower().partition("+")[2])
                                             == re.split("[-_.]", asked.lower().partition("+")[2]))


def _release(version):
    m = VERSION_RE.fullmatch(version)
    return (int(m.group(1) or 0), [int(n) for n in m.group(2).split(".")])


def _starts(version, prefix):
    (e1, have), (e2, want) = _release(version), _release(prefix)
    return e1 == e2 and (have + [0] * len(want))[:len(want)] == want


def allows(spec, version):
    """Whether a declaration's words after the name (`>=1.2,<2`) allow a version; None: the words cannot be read."""
    ours = parsed(version)
    for part in [p.strip() for p in spec.strip().strip("()").split(",") if p.strip()]:
        m = re.fullmatch(r"(===|==|!=|~=|<=|>=|<|>)\s*(\S+)", part)
        if not m or ours is None:
            return None
        op, theirs = m.groups()
        if op == "===":
            ok = str(version) == theirs
        elif theirs.endswith(".*") and op in ("==", "!="):
            if not VERSION_RE.fullmatch(theirs[:-2]):
                return None
            ok = _starts(version, theirs[:-2]) == (op == "==")
        else:
            other = parsed(theirs)
            if other is None:
                return None
            if op == "~=":
                release = _release(theirs)[1]
                if len(release) < 2:
                    return None
                ok = ours >= other and _starts(version, ".".join(str(n) for n in release[:-1]))
            else:
                ok = {"==": ours == other, "!=": ours != other, "<=": ours <= other, ">=": ours >= other,
                      "<": ours < other, ">": ours > other}[op]
        if not ok:
            return False
    return True


# ---------------------------------------------------------------- what a repository declares

DECLARED_IN = ("pyproject.toml", "requirements.txt", "setup.cfg", "environment.yml", "environment.yaml")
REQUIREMENT = re.compile(r"\s*(%s)\s*(\[[^\]]*\])?\s*(.*)" % NAME_RE.pattern)


MARKER = re.compile(r"""\s*(?:([()])|("[^"]*"|'[^']*')|(<=|>=|==|!=|~=|===|<|>|not\s+in\b|in\b)|([A-Za-z_][A-Za-z_.]*))""")


def applies(marker, python_):
    """Whether what is declared for some environments alone (`; python_version < "3.11"`) is declared for this factory's: its Python,
    this machine. Words it does not know, an extra among them, apply."""
    import platform
    here = {"python_version": python_, "sys_platform": sys.platform, "platform_system": platform.system(), "os_name": os.name,
            "platform_machine": platform.machine(),
            "platform_python_implementation": platform.python_implementation(), "implementation_name": sys.implementation.name}
    words, at = [], 0
    while at < len(marker.rstrip()):
        m = MARKER.match(marker, at)
        if not m:
            return True
        words.append(next((kind, " ".join(g.split())) for kind, g in zip(("mark", "text", "sign", "name"), m.groups()) if g))
        at = m.end()

    def one():
        if words and words[0] == ("mark", "("):
            words.pop(0)
            got = either()
            if not words or words.pop(0) != ("mark", ")"):
                raise ValueError
            return got
        (a, left), (b, sign), (c, right) = words.pop(0), words.pop(0), words.pop(0)
        if b != "sign" or {a, c} != {"name", "text"}:
            raise ValueError
        name, value = (left, right[1:-1]) if a == "name" else (right, left[1:-1])
        if a == "text":
            sign = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}.get(sign, sign)
        if name == "python_full_version":            # whatever its last number
            return True in (allows(sign + value, python_), allows(sign + value, python_ + ".99"))
        if name not in here:
            return True
        if sign in ("in", "not in"):
            return (here[name] in re.split(r"[\s,|]+", value)) == (sign == "in")
        if name == "python_version":
            return allows(sign + value, python_) is not False
        return {"==": here[name] == value, "!=": here[name] != value}.get(sign, True)

    def both():
        got = one()
        while words and words[0] == ("name", "and"):
            words.pop(0)
            got = one() and got
        return got

    def either():
        got = both()
        while words and words[0] == ("name", "or"):
            words.pop(0)
            got = both() or got
        return got
    try:
        got = either()
        return True if words else got
    except (IndexError, ValueError):
        return True


def _requirement(text, python_=None):
    """`numpy[x] >=1; python_version > "3"` -> (numpy, `>=1`, {x}), or None: it is for another Python than this or another machine. A
    direct link's words are None. (None, the text, {}): a link, a path or a file's name with no library's before it."""
    text, _, marker = _of(text)
    if python_ and marker.strip() and not applies(marker, python_):
        return None
    m = REQUIREMENT.fullmatch(text.strip())
    rest = m.group(3).strip() if m else ""
    if not m or rest and not re.match(r"\(?\s*[<>=!~]|@", rest):
        return None if re.fullmatch(r"\.?(\[[^\]]*\])?", text.strip()) else (None, text.strip(), set())     # `.` is the repository itself
    parts = {plain(e.strip()) for e in (m.group(2) or "[]")[1:-1].split(",") if e.strip()}
    return plain(m.group(1)), None if rest.startswith("@") else rest, parts


def _of(text):
    """(what is asked, "; ", for which environments)"""
    return re.split(r"\s#", text)[0].partition("; " if " @ " in text else ";")


def _poetry(library, asked):
    """A dependency as Poetry writes it (`^1.2`, `~1.2`, `1.*`, {version, extras, git}), as the others do."""
    more = asked if isinstance(asked, dict) else {}
    words, out = more.get("version", "") if isinstance(asked, dict) else str(asked), []
    if any(k in more for k in ("git", "path", "url", "file")):
        words = ""
    for one in words.split(",") if "||" not in words else ["||"]:               # `||`: a choice, which allows() does not read
        one = one.strip()
        m = re.fullmatch(r"([\^~])\s*(\d+(?:\.\d+)*)(\S*)", one)
        if m and m.group(1) == "~" and "=" not in one or m and m.group(1) == "^":
            n = [int(x) for x in m.group(2).split(".")]
            at = next((i for i, x in enumerate(n) if x), len(n) - 1) if m.group(1) == "^" else min(1, len(n) - 1)
            out += [">=" + m.group(2) + m.group(3), "<" + ".".join(map(str, n[:at] + [n[at] + 1]))]
        elif one not in ("", "*"):
            out.append("==" + one if re.match(r"\d", one) else one)
    marks = ["(%s)" % more["markers"]] if more.get("markers") else []
    if more.get("python"):                                    # for which Python it is, as a marker says it
        marks += ["python_version %s '%s'" % m for m in re.findall(r"([<>=!~]+)\s*([\w.*]+)", _poetry("python", str(more["python"])))]
    if more.get("platform"):
        marks.append("sys_platform == '%s'" % more["platform"])
    if any(k in more for k in ("git", "path", "url", "file")):
        out = ["@ a link"]
    return "%s%s %s%s" % (library, "[%s]" % ",".join(more["extras"]) if more.get("extras") else "", ",".join(out), "; " + " and ".join(marks) if marks else "")


def at_branch(repo, branch):
    """A reader of a repository's files as its branch's newest commit has them: path -> its text, or None."""
    import copies

    def read(rel):
        r = copies.raw(repo, "show", "refs/heads/%s:%s" % (branch, rel))
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None
    return read


CONDA = "environment.yml, for conda"
UNNAMED = "%s, with no library's name"
UNREAD = "%s, which cannot be read"


def declared(read, python_=None, extras=None):
    """[(library, the words after it or None, the file)] a repository declares; what makes it a package is not one. read: a file of
    it, by its path (at_branch). python_: the factory's, so what is declared for another alone is left out. extras:
    {library: {the parts of it asked for}}, filled in. What an environment.yml asks of conda itself is said to be in CONDA; what names
    no library is there as its text, in UNNAMED; a file that cannot be read as what went wrong, in UNREAD."""
    import configparser
    import tomllib
    out, seen, own = [], set(), {}

    def add(text, where):
        got = _requirement(text, python_) if isinstance(text, str) else None
        if got and got[0] is None:
            out.append((got[1], None, UNNAMED % where))
        elif got and got[0] != own.get("name"):
            parts = {e for e in got[2] or () if where != CONDA and re.fullmatch(r"\w[\w.-]*", e)}      # conda's brackets hold no parts
            if parts and extras is not None:
                extras.setdefault(got[0], set()).update(parts)
            out.append((got[0], got[1], where))

    def requirements(where):
        where = os.path.normpath(where)
        text = None if where in seen or where.startswith("..") else read(where)
        seen.add(where)
        for line in (text or "").replace("\\\n", " ").splitlines():
            line = line.strip()
            m = re.match(r"(?:-r|--requirement)[ =]*(\S+)", line)
            if m:
                requirements(os.path.join(os.path.dirname(where), m.group(1)))
            elif line and line[0] not in "#-":
                add(re.split(r"\s--", line)[0], where)
    def file(name):
        if name == "requirements.txt":
            requirements(name)
            return
        text = read(name)
        if text is None:
            return
        if name == "pyproject.toml":
            data = tomllib.loads(text)
            project = data.get("project") or {}
            poetry = (data.get("tool") or {}).get("poetry") or {}
            own["name"] = plain(str(project.get("name") or poetry.get("name") or ""))
            for group in [poetry] + list((poetry.get("group") or {}).values()):
                for part in ("dependencies", "dev-dependencies"):
                    for library, asked in (group.get(part) or {}).items():
                        for one in asked if isinstance(asked, list) else [asked]:
                            add(_poetry(library, one), name)
            for group in (data.get("dependency-groups") or {}).values():
                for item in group:
                    add(item, name)
            dynamic = ((data.get("tool") or {}).get("setuptools") or {}).get("dynamic") or {}
            for part in [dynamic.get("dependencies") or {}] + list((dynamic.get("optional-dependencies") or {}).values()):
                files = part.get("file") or []
                for f in [files] if isinstance(files, str) else files:
                    requirements(f)
            if project.get("requires-python"):
                add("python " + str(project["requires-python"]), name)
            for item in list(project.get("dependencies") or []) + [i for v in (project.get("optional-dependencies") or {}).values() for i in v]:
                add(item, name)
        elif name == "setup.cfg":
            cfg = configparser.ConfigParser(interpolation=None, strict=False)
            cfg.read_string(text)
            own["name"] = plain(cfg.get("metadata", "name", fallback="")) or own.get("name")
            if cfg.get("options", "python_requires", fallback=""):
                add("python " + cfg.get("options", "python_requires"), name)
            lines = cfg.get("options", "install_requires", fallback="").splitlines()
            part = "options.extras_require"
            lines += [i for _, v in (cfg.items(part) if cfg.has_section(part) else []) for i in v.splitlines()]
            for item in lines:
                if item.strip().startswith("file:"):
                    for f in item.partition(":")[2].split(","):
                        requirements(f.strip())
                else:
                    add(item.strip(), name)
        else:                                               # environment.yml: the items of `dependencies:`, conda's and pip's
            inside, pip = False, None                       # pip: how far in `- pip:` stands, while what it holds is read
            for line in text.splitlines():
                if re.match(r"\S", line) and not line.startswith(("-", "#")):
                    inside = line.startswith("dependencies:")
                m = re.match(r"(\s*)-\s+(.+?)\s*$", line) if inside else None
                if not m:
                    continue
                if pip is not None and len(m.group(1)) <= pip:
                    pip = None
                item = re.split(r"\s#", m.group(2))[0].strip().strip("'\"")
                if item.startswith(("-r ", "--requirement ")) and pip is not None:
                    requirements(item.split()[1])
                elif item == "pip:":
                    pip = len(m.group(1))
                elif pip is not None:
                    if not item.startswith("-"):
                        add(item, name)
                else:
                    item = item.split("::")[-1]
                    add(re.sub(r"^([A-Za-z0-9._-]+)(?:\s*=\s*|\s+)(\d[^=\s]*?)(\.?\*)?(=\S*)?$", r"\1==\2.*", item),
                        name if re.match(r"python(?![\w-])", item) else CONDA)
    for name in DECLARED_IN:
        try:
            file(name)
        except (ValueError, AttributeError, TypeError, configparser.Error) as problem:         # not as such a file is written
            out.append((" ".join(str(problem).split())[:120], None, UNREAD % name))
    return out


def extras(config, room):
    """{library: {the parts of it (`uvicorn[standard]`) the spaces of a room ask for}}"""
    import spaces
    out = {}
    for _, s in spaces.found(config):
        if s["room"] == room:
            declared(at_branch(s["dir"], s["branch"]), config.naming["python"], out)
    return out


def parts_lacking(config, now, room):
    """{library: [each part of it a room's spaces ask for that the room's environment was built without]}"""
    had = (now.get("extras") or {}).get(room) if "extras" in now else None
    wants = {n: sorted(e - set(had.get(n) or ())) for n, e in extras(config, room).items()} if had is not None else {}
    return {n: e for n, e in wants.items() if e and n in now["list"]["rooms"].get(room, ())}


def disagreements(config, got):
    """[(space, words)]: each declaration of a space that the list does not hold to. `factory check` says them;
    a change is judged by the suites alone, so no declaration that is read wrongly, or is wrong, stops one."""
    import spaces
    out = []
    for name, s in spaces.found(config):
        room = s["room"]
        if room not in rooms(config):
            continue
        mine = {n for n, space in got["own"].items() if space == name}
        for library, words, where in declared(at_branch(s["dir"], s["branch"]), config.naming["python"]):
            if library in MAKERS or library in mine:
                continue
            if library == "python":                          # one Python for the product, whatever its last number
                floor = config.naming["python"]
                words = re.sub(r"==\s*(\d+\.\d+)\.\d+(\.\*)?(?![\d.])", r"==\1.*", words or "")
                if words and True not in (allows(words, floor), allows(words, floor + ".99")):
                    out.append((name, "%s declares Python %s, and naming.python is %s" % (where, words, floor)))
                continue
            version = got["libraries"].get(library) if library in got["rooms"].get(room, ()) else None
            if where.endswith(UNREAD[2:]):
                out.append((name, "%s: %s" % (where, library)))
            elif where.endswith(UNNAMED[2:]):
                out.append((name, "%s, asks for `%s`: write the library's name before it, `<library> @ <the link>`, or take it out: the "
                            "list says every version" % (where, library)))
            elif version is None and where == CONDA:
                out.append((name, "%s, asks for %s, which is not on the list for its room, %s: a library goes on the list; what is none "
                            "is a program of the machine's, which the owner installs" % (where, library, room)))
            elif version is None:
                out.append((name, "%s declares %s, which is not on the list for its room, %s" % (where, library, room)))
            elif words is None:
                out.append((name, "%s takes %s from a link: the list says its version, %s" % (where, library, version)))
            elif allows(words, version) is not True:
                out.append((name, "%s declares %s %s, and the list has %s" % (where, library, words, version)))
    return out


# ---------------------------------------------------------------- what is in use

def state_path(config):
    return os.path.join(folder(config), "state.json")


def read_state(config):
    try:
        with open(state_path(config), encoding="utf-8") as h:
            got = json.load(h)
        return got if isinstance(got, dict) else {}
    except FileNotFoundError:
        return {}


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as h:
        h.write(text)
        h.flush()
        os.fsync(h.fileno())
    os.replace(tmp, path)


def write_state(config, state):
    _write(state_path(config), json.dumps(state, indent=1, sort_keys=True) + "\n")


@contextlib.contextmanager
def only_one(config, wait=False, merges=False):
    """One change at a time: the lock goes with the process that holds it. Yields whether it is ours. merges: and no merge under way
    (merging.same_versions), which it waits for with "wait"; none begins meanwhile, so one after another holds up no change."""
    os.makedirs(folder(config), exist_ok=True)
    with open(os.path.join(folder(config), "lock"), "a") as h:
        try:
            fcntl.flock(h, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
            return
        if not merges:
            yield True
            return
        with open(os.path.join(folder(config), "merges"), "a") as m:
            try:
                fcntl.flock(m, fcntl.LOCK_EX | (0 if merges == "wait" else fcntl.LOCK_NB))
            except BlockingIOError:
                yield False
                return
            yield True


def merges_run(config):
    """Whether a space's suite runs before its merge, which a change of version waits for."""
    os.makedirs(folder(config), exist_ok=True)
    with open(os.path.join(folder(config), "merges"), "a") as m:
        try:
            fcntl.flock(m, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False


def in_use(config):
    """The list in use: what the state holds, else (none built yet) the file's."""
    now = read_state(config).get("now")
    return now["list"] if now else read_list(list_path(config))


def by_hand(config):
    """Whether the file says something else than the list in use."""
    now = read_state(config).get("now")
    try:
        return bool(now) and read_list(list_path(config)) != now["list"]
    except ValueError:
        return True


def envs_dir(config):
    return os.path.normpath(os.path.expanduser(os.path.expandvars(config.ops["conda_envs_dir"])))


def prefix(config, env):
    return os.path.join(envs_dir(config), env)


def numbers(config):
    """The number of each environment of the kit's that is there: a new one never takes the place of one."""
    own, top = re.compile(re.escape(config.naming["env_prefix"]) + r"[a-z0-9_-]+__(\d+)"), envs_dir(config)
    return [int(m.group(1)) for m in map(own.fullmatch, os.listdir(top) if os.path.isdir(top) else ()) if m]


def rooms(config):
    """Each agent whose environment is built from the list: a trade whose `env` is "auto"."""
    return [s for s, a in config.agents.items() if a["type"] == "trade" and a["env"] == "auto"]


# ---------------------------------------------------------------- an environment

# run with -I: what lies in a copy, on its PYTHONPATH, is no module of the guard's own
SPACECODE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "spacecode.py")
BUILD_SECONDS = 3600         # a build that takes longer hangs
ANSWER_SECONDS = 300         # an environment that takes longer to say what it holds does too


def end(p):
    """End a spacecode.py begun in a session of its own, with all it started."""
    if p.poll() is None:
        p.terminate()                                       # it ends what is in another session too
        with contextlib.suppress(subprocess.TimeoutExpired):
            p.wait(10)
    with contextlib.suppress(OSError):
        os.killpg(p.pid, signal.SIGKILL)
    p.wait()


def _run(argv, log, cwd=None, env=None, timeout=None):
    """Run it with everything it says in the log, as a space's own code (spacecode.py): it may be. -> its exit code; 124: it took longer than it may, and was stopped with all it
    started."""
    with open(log, "a", encoding="utf-8") as h:
        h.write("$ %s\n" % " ".join(argv))
        h.flush()
        p = subprocess.Popen([sys.executable, "-I", SPACECODE] + argv, stdin=subprocess.DEVNULL, stdout=h, stderr=subprocess.STDOUT, cwd=cwd, env=env, start_new_session=True)
        try:
            return p.wait(timeout)
        except subprocess.TimeoutExpired:
            h.write("stopped after %d s\n" % timeout)
            return 124
        finally:
            end(p)


# a terminal's colours and commands, and what else prints nothing: a reason is typed into a session, where Escape is a key
PAINT = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)?|[ -/]*[0-~])|[^\S\r\n\t ]|[\x00-\x08\x0e-\x1f\x7f-\x9f]")


def tail(log, config, lines=3):
    """Its last lines, with none of the factory's secrets in them: a space's own programs may print one of its settings."""
    import outgoing
    try:
        with open(log, encoding="utf-8", errors="replace") as h:
            got = [l.strip() for l in PAINT.sub("", h.read()).splitlines() if l.strip()]
    except OSError:
        return ""
    return " / ".join(outgoing.hidden(config, "\n".join(got[-lines:])).splitlines())[-400:]


def conflict(log, config, since):
    """What pip says of which library asks for what, or None: its last lines are advice alone."""
    with open(log, encoding="utf-8", errors="replace") as h:
        h.seek(since)
        found = re.search(r"The conflict is caused by:\s*\n((?:[ \t]+\S.*\n)+)", h.read())
    import outgoing
    return found and "; ".join(line.strip() for line in outgoing.hidden(config, found.group(1)).splitlines())[:400]


FULL = "the disk filled up: make room, and it goes on by itself"


def filled_up(log, *where):
    """Raises Waits when what a program that failed says is that the disk is full. where: folders of which one is full too, for a program
    that may say it of something else (a suite)."""
    with open(log, encoding="utf-8", errors="replace") as h:
        said = re.search(r"No space left on device|NoSpaceLeft|Errno 28\b|not enough (free |disk )*space", h.read(), re.I)
    if said and (not where or is_full(*where)):
        raise Waits(FULL)


def is_full(*where):
    for w in where:
        while not os.path.isdir(w):                      # a suite may have taken its own scratch folder away
            w = os.path.dirname(w)
        if shutil.disk_usage(w).free < 256 * MB:
            return True
    return False


def no_answer(log, config, since, code):
    """Raises Waits when what a program that failed says, from a place in the log on, is that the network or the index did not answer,
    or it hung."""
    with open(log, encoding="utf-8", errors="replace") as h:
        h.seek(since)
        said = h.read()
    if code == 124:
        raise Waits("building an environment was stopped after %d minutes: it goes on by itself" % (BUILD_SECONDS // 60))
    if re.search(r"NewConnectionError|ConnectTimeout|ReadTimeout|Read timed out|Connection (?:refused|reset|timed out|aborted|broken)|"
                 r"name resolution|Could not resolve host|Failed to connect|Name or service not known|Max retries exceeded|Conda(?:HTTP|SSL|Connection)Error|ProxyError|SSLError|"
                 r"HTTP error (?:5\d\d|429)|HTTP (?:5\d\d|429)|IncompleteRead", said) and not re.search(
                     r"ResolutionImpossible|conflicting dependencies|from versions: (?!none)", said):
        raise Waits("the network, or the package index, did not answer (%s): it goes on by itself" % tail(log, config, 1)[-160:])


PIP_KEEPS = {"PIP_" + k for k in ("INDEX_URL", "EXTRA_INDEX_URL", "NO_INDEX", "FIND_LINKS", "TRUSTED_HOST", "PROXY", "CERT", "CLIENT_CERT",
                                  "CONFIG_FILE", "KEYRING_PROVIDER", "CACHE_DIR", "NO_CACHE_DIR", "TIMEOUT", "DEFAULT_TIMEOUT", "RETRIES")}


def surroundings(config, env):
    """The process environment in which the room's programs are the environment's, and nothing of the user's own is found: of what pip is
    told, only where the packages come from."""
    at = prefix(config, env)
    out = {k: v for k, v in os.environ.items() if not k.startswith(("CONDA_", "PYTHON", "VIRTUAL_ENV", "PIP_")) or k in PIP_KEEPS}
    out.update(PIP_REQUIRE_VIRTUALENV="0", PIP_USER="0")             # said here, a pip.conf of the user's does not say it
    out.update(PATH=os.path.join(at, "bin") + os.pathsep + os.environ.get("PATH", os.defpath), CONDA_PREFIX=at, PYTHONNOUSERSITE="1")
    return out


def python(config, env):
    return os.path.join(prefix(config, env), "bin", "python")


HOLDS = """import importlib.metadata as m, json
print(json.dumps([[d.metadata["Name"], d.version, json.loads(d.read_text("direct_url.json") or "{}")] for d in m.distributions()]))"""


def what_is_in(config, env):
    """What an environment's Python prints when it is asked what is installed. -> (that, its stderr)"""
    p = subprocess.Popen([sys.executable, "-I", SPACECODE, python(config, env), "-c", HOLDS], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         env=surroundings(config, env), cwd="/", start_new_session=True)
    try:
        return p.communicate(timeout=ANSWER_SECONDS)
    except subprocess.TimeoutExpired:                        # what a library does as Python starts hangs
        end(p)
        raise Red("the Python of the environment %s did not say in %d s what it holds: a library hangs as it starts" % (env, ANSWER_SECONDS))
    finally:
        p.stdout.close()
        p.stderr.close()


def installed(config, env):
    """{library: version} an environment holds, those it is made with aside; raises Red when it cannot say, or one is installed
    from a working folder."""
    said, wrong = what_is_in(config, env)
    try:
        got = json.loads(said)
    except ValueError:
        raise Red("the environment %s does not say what it holds: %s" % (env, wrong.strip()[-200:]))
    for name, _, link in got:
        if (link.get("dir_info") or {}).get("editable"):
            raise Red("%s is installed from a working folder, %s" % (name, link.get("url")))
    return {plain(name): version for name, version, _ in got if plain(name) not in MAKERS}


def close(path):
    """Take the right to write off everything an environment holds: it is never changed once it is in use."""
    for top, dirs, files in os.walk(path):
        for name in files + ["."]:
            full = os.path.join(top, name)
            if not os.path.islink(full) and (name == "." or os.stat(full).st_nlink == 1):     # else another environment's file too
                with contextlib.suppress(OSError):
                    os.chmod(full, os.stat(full).st_mode & ~0o222)


def remove(config, env):
    """Take an environment of the kit's own naming away, whole."""
    if not re.fullmatch(re.escape(config.naming["env_prefix"]) + r"[a-z][a-z0-9_]*?__\d+", env):
        raise ValueError("%r is no environment the kit made" % env)
    path = prefix(config, env)
    for top, dirs, _ in os.walk(path):
        with contextlib.suppress(OSError):
            os.chmod(top, os.stat(top).st_mode | 0o700)
    if os.path.isdir(path):
        shutil.rmtree(path)


def used_by(config, env):
    """[(pid, program)] of the processes that run from an environment, or whose shell has it as its own."""
    at, out = os.path.realpath(prefix(config, env)) + os.sep, []

    def inside(path):                                         # by whatever links it was called; its own last name aside, which may be one
        return path.startswith("/") and (os.path.realpath(os.path.dirname(path)) + os.sep).startswith(at)
    if not os.path.isdir("/proc/self"):                       # macOS
        r = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True)
        told = [l.split(None, 1) for l in r.stdout.splitlines()]
        return [(int(l[0]), l[1]) for l in told if len(l) == 2 and any(map(inside, l[1].split()[:2])) and int(l[0]) != os.getpid()]
    for pid in filter(str.isdigit, os.listdir("/proc")):
        if int(pid) == os.getpid():
            continue
        seen = []
        with contextlib.suppress(OSError):
            seen.append(os.readlink("/proc/%s/exe" % pid))
        with contextlib.suppress(OSError):
            with open("/proc/%s/cmdline" % pid, "rb") as h:
                seen += h.read().decode("utf-8", "replace").split("\0")[:2]
        with contextlib.suppress(OSError):
            with open("/proc/%s/environ" % pid, "rb") as h:
                seen += [v.split("=", 1)[1] + os.sep for v in h.read().decode("utf-8", "replace").split("\0")
                         if v.startswith("CONDA_PREFIX=")]
        if any(map(inside, seen)):
            out.append((int(pid), seen[0]))
    return out


def size(path):
    total = 0
    for top, _, files in os.walk(path):
        for name in files:
            with contextlib.suppress(OSError):
                total += os.lstat(os.path.join(top, name)).st_size
    return total


# ---------------------------------------------------------------- a change

def words_of(asked):
    """`numpy==2.1.0`, `numpy==none` -> (numpy, 2.1.0 or None); raises ValueError."""
    name, eq, version = asked.partition("==")
    if not eq or not NAME_RE.fullmatch(name) or version != "none" and not VERSION_RE.fullmatch(version) or version != version.strip():
        raise ValueError("%r is no change of version: <library>==<version>, or <library>==none to take it out" % asked)
    return plain(name), None if version == "none" else version


def changed_list(got, change, there=None):
    """The list as a change leaves it, and the rooms whose environments it changes. change: {libraries: {name: version or None},
    rooms: [room] or None, space: the space the library is built from, or None}. there: the factory's rooms, for the list may still
    name one that is gone."""
    new = json.loads(json.dumps(got))
    touched = set()
    for name, version in change["libraries"].items():
        has = {r for r, names in got["rooms"].items() if name in names}
        if version is None:
            if name not in got["libraries"]:
                raise Red("%s is not on the list: there is nothing to take out" % name)
            out = set(change.get("rooms") or has)
            for r in out & has:
                new["rooms"][r].remove(name)
            if has and not out & has:
                raise Red("%s is in no room this change names (%s)" % (name, ", ".join(sorted(has))))
            touched |= out & has
            if out >= has:
                if new["own"].pop(name, None) is None:
                    new["brought"][name] = new["libraries"][name]     # where another library brings it, it stays at its version
                del new["libraries"][name]
            continue
        new["libraries"][name] = version
        new["brought"].pop(name, None)
        if change.get("space"):
            new["own"][name] = change["space"]
        want = has | set(change.get("rooms") or ())
        if not want or there is not None and not want & set(there):
            raise Red("%s is %s: say the rooms that have it, --room <room>,..." % (
                name, "in no room there is any more (%s)" % ", ".join(sorted(want)) if want else "new to the list"))
        for r in want - has:
            new["rooms"][r] = sorted(new["rooms"].get(r, []) + [name])
        touched |= want
    return new, touched


def _source(config, got, name, commits, parts=None, at=None):
    """What pip is told to install for a library: its version, or (the project's own) its space's repository at a commit. parts: those
    of a library the room's spaces ask for. at: a folder for a link to a repository whose path pip cannot read (a space in it)."""
    full = name + "[%s]" % ",".join(sorted(parts[name])) if (parts or {}).get(name) else name
    if name in got["own"]:
        s = config.spaces.get(got["own"][name])
        if s is None:
            raise Red("%s is built from %s, which is no space of this factory" % (name, got["own"][name]))
        if name not in commits:
            raise Red("%s has no commit to build %s from" % (got["own"][name], name))
        where = s["dir"]
        if at and re.search(r"[^\w./+~-]", where):
            where = os.path.join(at, "own-" + got["own"][name])
            if not os.path.islink(where):
                os.symlink(s["dir"], where)
        return "%s @ git+file://%s@%s" % (full, where, commits[name])
    return "%s==%s" % (full, got["libraries"][name])


def commit_of(config, got, name, before=None):
    """The commit a version of the project's own library is: the one it was built from before, else its tag's, else its branch's
    newest (tagged once the change is made)."""
    space = got["own"][name]
    version = got["libraries"][name]
    if before and before["list"]["libraries"].get(name) == version and before["list"]["own"].get(name) == space and name in (before.get("commits") or {}):
        return before["commits"][name]
    s = config.spaces.get(space)
    if s is None:
        raise Red("%s is built from %s, which is no space of this factory" % (name, space))
    import copies
    for ref in ("refs/tags/%s-%s" % (name, version), "refs/heads/%s" % s["branch"]):
        commit = copies.commit(s["dir"], ref)
        if commit:
            return commit
    raise Red("%s has no commit on its branch %s to build %s from" % (space, s["branch"], name))


def build(config, env, room, got, brought, commits, log, python_, gone=()):
    """Make an environment for a room from the list. -> (what its libraries brought with them {name: version}, the parts of them it was
    made with {name: [part]})."""
    # gone: the project's own libraries that this change or one before took off the list: what an index has by that name is a stranger's
    names, parts = got["rooms"].get(room, []), extras(config, room)
    since = os.path.getsize(log) if os.path.exists(log) else 0
    code = _run(["conda", "create", "-y", "-q", "--copy", "-p", prefix(config, env), "python=%s" % python_], log, timeout=BUILD_SECONDS)
    if code:
        filled_up(log)
        no_answer(log, config, since, code)
        raise Waits("no environment could be made for %s (conda create: exit %d): %s" % (room, code, tail(log, config)))      # no library is in it yet
    if names:
        with tempfile.TemporaryDirectory(prefix="versions-") as tmp:
            for part, lines in (("asked", [_source(config, got, n, commits, parts, tmp) for n in names]),
                                ("held", [_source(config, got, n, commits, None, tmp) for n in got["libraries"]
                                          if n not in names and (n not in got["own"] or n in commits and got["own"][n] in config.spaces)]
                                 + ["%s==%s" % kv for kv in brought.items() if kv[0] not in gone] + ["%s<0" % n for n in gone])):
                with open(os.path.join(tmp, part), "w", encoding="utf-8") as h:
                    h.write("\n".join(lines) + "\n")
            code = _run([python(config, env), "-m", "pip", "install", "--no-input", "--disable-pip-version-check",
                         "-r", os.path.join(tmp, "asked"), "-c", os.path.join(tmp, "held")], log, env=surroundings(config, env),
                        timeout=BUILD_SECONDS)
        if code:
            filled_up(log)
            no_answer(log, config, since, code)
            raise Red("%s's libraries do not install together%s: %s (the whole of it: %s)" % (
                room, " without %s, the project's own" % ", ".join(sorted(gone)) if gone else "", conflict(log, config, since) or tail(log, config), log))
    have = installed(config, env)
    for name in names:
        if name not in have or not is_it(have[name], got["libraries"][name]):
            raise Red("%s asks for %s %s and got %s%s" % (
                room, name, got["libraries"][name], have.get(name) or "none",
                ": the space %s says another version of itself at %s" % (got["own"][name], commits[name][:12]) if name in got["own"] else ""))
    return {n: v for n, v in have.items() if n not in names}, {n: sorted(e) for n, e in parts.items()}


# the submodules of a copy, from the space's own folder where it has them, so that no network is asked
SUBMODULES = """git submodule init -q || exit 1
git config --file .gitmodules --get-regexp '^submodule[.].*[.]path$' | while read -r key path; do
  [ -e "$1/$path/.git" ] && git config "${key%.path}.url" "$1/$path"
done
git -c protocol.file.allow=always submodule update -q --recursive"""


def suite(config, name, env, log, minutes):
    """Run a space's whole suite on an environment, in a copy of its branch's newest commit. -> None, or why it is not green."""
    import spaces
    s = config.spaces[name]
    why = spaces.why_not(config, name)
    if why:
        return why
    import copies
    r = copies.git(s["dir"], "ls-tree", "--name-only", "refs/heads/" + s["branch"])
    if r.returncode:
        if not spaces.has_branch(s["dir"], s["branch"]):
            return "%s: it has no branch %s (spaces.%s.branch), so nothing shows it still works" % (name, s["branch"], name)
        there = copies.git(s["dir"], "show-ref", "--verify", "--quiet", "refs/heads/" + s["branch"])
        if there.returncode != 1:                        # 1: no commit yet. Else it has one, which git cannot read
            return "%s: git cannot read its branch %s: %s" % (name, s["branch"], r.stderr.strip())
    if not [f for f in r.stdout.splitlines() if not re.match(r"CLAUDE\.md$|README|LICEN[CS]E|\.git", f)]:
        return None                                      # nothing in it yet but its page
    if not s["test"]:
        return "%s has no test command (spaces.%s.test), so nothing shows it still works" % (name, name)
    with tempfile.TemporaryDirectory(prefix="versions-") as tmp:
        copy = os.path.join(tmp, name)
        if _run(["git", "clone", "-q", "--no-hardlinks", "--branch", s["branch"], s["dir"], copy], log, timeout=BUILD_SECONDS):
            filled_up(log, tempfile.gettempdir(), envs_dir(config))
            return "%s: no copy of its branch %s could be made: %s" % (name, s["branch"], tail(log, config))
        since = os.path.getsize(log)
        code = _run(["sh", "-c", SUBMODULES, "sh", s["dir"]], log, cwd=copy, timeout=BUILD_SECONDS) if os.path.exists(
            os.path.join(copy, ".gitmodules")) else 0
        if code:
            filled_up(log, tempfile.gettempdir(), envs_dir(config))
            no_answer(log, config, since, code)
            return "%s: its submodules could not be copied: %s" % (name, tail(log, config))
        c = {"space": name, "name": "versions"}                                # its own ports, names and scratch folder, as in an order's copy
        with copies.scratch_folder("copy", c) as scratch:                      # but no folder of the checkout first on its path: what is tried is the environment
            try:
                held, slot = copies.ports(0)
            except copies.Refused as problem:
                raise Waits(str(problem)) from None
            with held:
                code = _run(["bash", "-c", s["test"]], log, cwd=copy, timeout=minutes * 60,
                            env=dict(copies.surroundings(dict(c, slot=slot), scratch, surroundings(config, env)), PWD=copy,
                                     PYTHONPATH=copies.PLUGIN))         # the kit's own plugin, which its pages name
            if code:                                     # before the copy and the scratch folder go, and the room they took is there again
                filled_up(log, tempfile.gettempdir(), envs_dir(config))
    if code == 124:
        return "%s: its suite was stopped after %d minutes (versions.test_minutes)" % (name, minutes)
    return "%s: its suite failed (exit %d): %s" % (name, code, tail(log, config)) if code else None


def room_on_disk(config, touched, now):
    """Raises Waits when the disk does not hold the new environments beside the old, and versions.free_gb more."""
    top = envs_dir(config)
    os.makedirs(top, exist_ok=True)
    need = sum(size(prefix(config, (now.get("rooms") or {}).get(r) or "-")) for r in touched) + config.versions["free_gb"] * 1024 * MB
    free = shutil.disk_usage(top).free
    if free < need:
        raise Waits("the disk of %s has %.1f GB free, and the change needs %.1f: make room, and it goes on by itself" % (
            top, free / 1024 / MB, need / 1024 / MB))


def recover(config, state):
    """What a change the kit was stopped in left: its environments go, and the file says the list in use again."""
    half = state.pop("making", None)
    if half:
        for env in half["envs"]:
            if not used_by(config, env):         # one something runs from is no half: this record is of before (the way back)
                remove(config, env)
        write_state(config, state)
    if state.get("writing"):
        settled(config, state)
    return bool(half)


def settled(config, state):
    """The set in use is said everywhere else: the list's file, each room's link, and a tag for each version of the project's own."""
    _write(list_path(config), list_text(state["now"]["list"]))
    links(config, state)
    tag(config, state["now"]["list"], state["now"].get("commits") or {})
    state.pop("writing", None)
    write_state(config, state)


def links(config, state=None):
    """<env_prefix><room> beside the environments, a link to the one in use: the name a cron line or a unit can keep."""
    now = (read_state(config) if state is None else state).get("now") or {}
    for room in set(rooms(config)) - set(now.get("rooms") or {}):        # a set of before this room was
        link = prefix(config, config.naming["env_prefix"] + room)
        if os.path.islink(link) and os.readlink(link).startswith(os.path.basename(link) + "__"):
            os.remove(link)
    for room, env in ((r, e) for r, e in (now.get("rooms") or {}).items() if r in rooms(config)):
        link = prefix(config, config.naming["env_prefix"] + room)
        if (os.readlink(link) if os.path.islink(link) else None) != env and (os.path.islink(link) or not os.path.exists(link)):
            tmp = "%s.%d" % (link, os.getpid())
            os.symlink(env, tmp)
            os.replace(tmp, link)


def first(config, stem=None, say=lambda line: None, now=None):
    """Build the environments the rooms lack, from the list in use: together, so that they agree on what their libraries bring, else each
    alone, so that one whose libraries do not install keeps no other from starting. stem: the room asked for, and what is wrong with no
    other is raised."""
    lack = [r for r in rooms(config) if not has_its_own(config, r)]
    if stem and stem not in lack:
        return                                                # built while this one waited
    try:
        change(config, "first", {}, say, now)
    except Exception as problem:
        if len(lack) == 1 or not (stem or isinstance(problem, Red)):
            raise
        wrong = {}
        for room in [stem] if stem else lack:
            try:
                change(config, "first", {}, say, now, only=room)
            except Red as problem:
                wrong[room] = problem
        if wrong:
            raise wrong[sorted(wrong)[0]]


def change(config, order, what, say=lambda line: None, now=None, only=None):
    """Make a change: the three steps. what: changed_list()'s change; {} builds what the rooms lack (only: that one) from the list as it is.
    -> the rooms whose environments are new. Raises Red (nothing changed) or Waits (nothing changed, try again)."""
    no_session("a change of version is the kit's to make")
    state = read_state(config)
    recover(config, state)
    was = state.get("now") or {"list": read_list(list_path(config)), "rooms": {}, "commits": {}}
    mine = rooms(config)
    got, touched = changed_list(was["list"], what, mine) if what else (was["list"], set())
    touched &= set(mine)                                  # the list may still name a room that is gone
    python_ = config.naming["python"]
    if not what:
        python_ = was.get("python") or python_              # a room more is built as the others are
    there = {r for r in mine if os.path.isfile(python(config, was["rooms"].get(r) or "-"))}
    if not what:
        touched |= (set(mine) if only is None else {only}) - there
    elif was.get("python") not in (None, python_):
        touched |= there                                      # another Python is for every room, or for none
    moved = {n: v for n, v in (what.get("libraries") or {}).items() if v is not None}
    touched |= {r for r in mine if set(moved) & set(parts_lacking(config, was, r))}
    for room in sorted(there - touched) if moved else ():        # one that has it because another library brings it
        had = installed(config, was["rooms"][room])
        if any(n in had and not is_it(had[n], v) for n, v in moved.items()):
            touched.add(room)
    if not touched and got == was["list"]:
        return []
    room_on_disk(config, touched, was)
    commits = {}
    for name in got["own"]:
        try:
            commits[name] = commit_of(config, got, name, was)
        except Red:                                       # it stops the rooms that have it, and no other
            if any(name in got["rooms"].get(r, []) for r in touched):
                raise
    n = max([state.get("last") or 0] + numbers(config)) + 1
    logs = os.path.join(folder(config), "logs")
    os.makedirs(logs, exist_ok=True)
    log = os.path.join(logs, "%d.log" % n)
    state["last"], state["making"] = n, {"order": order, "envs": [], "n": n, "at": time.time() if now is None else now}
    made, held, brought, parts = {}, dict(got["brought"]), {}, {}
    gone = (set(was.get("gone") or ()) | set(was["list"]["own"])) - set(got["own"]) - set(got["libraries"])

    def env_for(room):
        env = "%s%s__%d" % (config.naming["env_prefix"], room, n)
        state["making"]["envs"].append(env)
        write_state(config, state)                       # before it is made: one stopped half way is taken away
        return env
    try:
        todo, loose = [r for r in mine if r in touched], False
        while todo:
            room = todo.pop(0)
            env = env_for(room)
            say("building %s for %s" % (env, room))
            try:
                got_with, parts[room] = build(config, env, room, got, held, commits, log, python_, gone)
            except Red:
                if loose or not held or not got["rooms"].get(room) or not what and there:
                    raise                                 # nor for a room more: it would move the others, and no suite is run
                say("%s: what its libraries bring moves too" % room)       # tried first with every other version kept
                remove(config, env)
                state["making"]["envs"].remove(env)
                loose, held = True, {}
                todo = [r for r in mine if r in touched and r != room or r in made]
                for done in made.values():
                    remove(config, done)
                    state["making"]["envs"].remove(done)
                made, brought = {}, {}
                todo.insert(0, room)
                continue
            made[room] = env
            for name, version in got_with.items():
                version = got["libraries"].get(name, version)
                held[name] = brought[name] = version
            if loose:                                       # another room that has one of them at its old version is built too
                for other in mine:
                    if other not in made and other not in todo and other in there:
                        had = installed(config, was["rooms"][other])
                        if any(n_ in had and not is_it(had[n_], v) for n_, v in brought.items()):
                            todo.append(other)
        for room in mine:
            if room not in made and room in there:
                for name, version in installed(config, was["rooms"][room]).items():
                    if name in gone:
                        raise Red("%s cannot be taken out: another library in %s's environment brings it" % (name, room))
                    if name not in got["libraries"]:
                        brought.setdefault(name, version)
        got = dict(got, brought={k: v for k, v in brought.items() if k not in got["libraries"]})
        red = []
        for env in made.values():                         # before a suite runs on it: what one installs would go into use too
            close(prefix(config, env))
        if what:
            for name, s in config.spaces.items():
                if s["room"] in made:
                    say("testing %s on %s" % (name, made[s["room"]]))
                    why = suite(config, name, made[s["room"]], log, config.versions["test_minutes"])
                    if why:
                        red.append(why)
        if red:
            raise Red("; ".join(red) + " (the whole of it: %s)" % log)
    except BaseException as problem:
        for env in list(state["making"]["envs"]):
            remove(config, env)
        state.pop("making", None)
        write_state(config, state)
        if isinstance(problem, OSError) and problem.errno == 28:
            raise Waits(FULL)
        raise
    fresh = {"list": got, "rooms": dict({r: e for r, e in was["rooms"].items() if r in mine}, **made), "commits": commits, "order": order,
             "at": state["making"]["at"]}
    fresh["python"], fresh["gone"] = python_, sorted(gone)
    fresh["extras"] = dict({r: e for r, e in (was.get("extras") or {}).items() if r in mine and r not in made},
                           **{r: parts[r] for r in made})
    if what:
        fresh["new"] = sorted(n for n in moved if n not in was["list"]["libraries"])
    elif state.get("now"):                                # a room more, on the versions in use: the set before stays what it is
        fresh.update({k: was[k] for k in ("order", "new") if k in was})
    state.pop("making")
    if what and state.get("now") and [state["now"].get("python")] + [state["now"]["list"][k] for k in ("libraries", "own", "rooms")] != [
            python_] + [got[k] for k in ("libraries", "own", "rooms")]:
        state["before"] = state["now"]                    # the same list built again leaves the set to go back to as it is
    state["now"], state["writing"] = fresh, True
    state["built"] = sorted(set(state.get("built") or []) | set(fresh["rooms"]))
    state.pop("waits", None)
    if what:
        state["made"] = [order]                           # until its order is closed, whatever set is in use by then
    write_state(config, state)                           # the one write that makes the change
    settled(config, state)
    return sorted(made)


def tag(config, got, commits):
    """Each version of the project's own libraries is a tag in its space: the kit's, once the change is made."""
    import copies
    for name, commit in commits.items():
        if got["own"].get(name) not in config.spaces:
            continue
        repo, ref = config.spaces[got["own"][name]]["dir"], "%s-%s" % (name, got["libraries"][name])
        if copies.git(repo, "rev-parse", "--verify", "--quiet", "refs/tags/" + ref).returncode:
            r = copies.git(repo, "-c", "tag.gpgSign=false", "-c", "tag.forceSignAnnotated=false", "tag", ref, commit)
            if r.returncode:
                print("!! %s is not tagged %s: %s" % (repo, ref, r.stderr.strip()[-200:]), file=sys.stderr, flush=True)


def go_back(config, now=None):
    """The set before this one is in use again, every room's environment with its list. -> the rooms that change."""
    no_session("the versions go back at the owner's word alone")
    state = read_state(config)
    recover(config, state)
    if not state.get("before"):
        raise Red("there is no earlier set of versions to go back to")
    gone = [e for e in state["before"]["rooms"].values() if not os.path.isfile(python(config, e))]
    if gone:
        raise Red("the environment %s is gone: there is nothing to go back to" % gone[0])
    was = state["now"]
    state["now"], state["before"], state["writing"] = dict(state["before"], at=time.time() if now is None else now, order="back"), was, True
    write_state(config, state)
    settled(config, state)
    return sorted(r for r, e in state["now"]["rooms"].items() if was["rooms"].get(r) != e)


def tidy(config, kept=()):
    """Take away each environment neither set names, once nothing runs from it. kept: those a session was started on.
    -> [those removed]."""
    state, top = read_state(config), envs_dir(config)
    named = {e for part in ("now", "before") for e in ((state.get(part) or {}).get("rooms") or {}).values()} | set(kept) | set(
        (state.get("making") or {}).get("envs") or []) | {a["env"] for a in config.agents.values()}
    own = re.compile(re.escape(config.naming["env_prefix"]) + r"(%s)__\d+" % "|".join(map(re.escape, set(config.agents) | set(state.get("built") or []))))
    out = []
    for room in set(state.get("built") or []) - set(rooms(config)):          # a room that is gone, or has an environment of its own now
        link = prefix(config, config.naming["env_prefix"] + room)
        if os.path.islink(link) and own.fullmatch(os.readlink(link)):
            os.remove(link)
            out.append(os.path.basename(link))
    for env in sorted(os.listdir(top)) if os.path.isdir(top) else []:
        if own.fullmatch(env) and env not in named and not used_by(config, env):
            remove(config, env)
            out.append(env)
    return out


# ---------------------------------------------------------------- an order for a change

def session_env(config, stem):
    """The environment an agent's session was started on (factory-up writes it), or None: none is known."""
    try:
        with open(os.path.join(config.at_root(config.layout["tools_dir"]), "launch", stem + ".runs-on"), encoding="utf-8") as h:
            return os.path.basename(h.read().strip()) or None
    except OSError:
        return None


def seen_env(config, stem):
    """The environment claude runs on in an agent's session, from its own process, where factory-up's word of it is gone: somebody
    started it again by hand. None: it cannot be told."""
    if not os.path.isdir("/proc/self"):
        return None
    own = re.compile(re.escape(config.naming["env_prefix"] + stem) + r"__\d+")
    for pid in filter(str.isdigit, os.listdir("/proc")):
        with contextlib.suppress(OSError):
            with open("/proc/%s/environ" % pid, "rb") as h:
                told = dict(v.split("=", 1) for v in h.read().decode("utf-8", "replace").split("\0") if "=" in v)
            env = os.path.realpath(told.get("CONDA_PREFIX") or "/")
            if told.get(config.launcher["agent_env_var"]) == stem and own.fullmatch(os.path.basename(env)) and os.path.dirname(env) == os.path.realpath(envs_dir(config)):
                return os.path.basename(env)
    return None


def behind(config, stem):
    """Whether an agent's session runs on an environment that is not its room's any more."""
    if ((getattr(config, "agents", None) or {}).get(stem) or {}).get("env") != "auto":     # a reader's own few settings
        return False
    now, was = (read_state(config).get("now") or {}).get("rooms"), session_env(config, stem)
    return bool(now and was) and was != now.get(stem)


def begun(o):
    """Whether an order is in work, so its room's environment stays as it is until it ends. One put down, held or back on its list, is
    not: it goes on, on the versions of then, when it is picked again, so no two orders that wait on each other lock their agents."""
    return o.get("status") in ("picked", "reported")


def holds(config, rec, stem, o):
    """Why an agent's order waits: its session is on the versions before the last change. An order in work there ends there."""
    if begun(o) or not behind(config, stem):
        return None
    return "%s waits: the versions changed, and %s's session is on those before: it is started again on the new ones once what it has in " \
           "work is done" % (o["id"], stem)


def subject(o):
    c = o.get("change") or {}
    more = (["built from " + c["space"]] if c.get("space") else []) + (["for " + ", ".join(c["rooms"])] if c.get("rooms") else [])
    return ", ".join("%s %s" % (n, v or "out") for n, v in sorted((c.get("libraries") or {}).items())) + (" (%s)" % "; ".join(more) if more else "")


def ask(config, who, words, why, now, room=None, space=None, after=()):
    """`factory board add version`: an order for a change of version, which the kit works. It takes the place of one that is stuck and
    asked no more. -> (its name, those it replaces)."""
    import board
    import floor
    if not words:
        raise board.Refused("add version: name what changes, <library>==<version>")
    if not (why or "").strip():
        raise board.Refused("add version: say why, --why \"<why>\"")
    try:
        libraries = dict(words_of(w) for w in words)
    except ValueError as problem:
        raise board.Refused("add version: %s" % problem)
    asked = [r.strip() for r in (room or "").split(",") if r.strip()]
    wrong = [r for r in asked if r not in rooms(config)]
    if wrong:
        raise board.Refused("add version: %s is no room with an environment (%s)" % (wrong[0], ", ".join(rooms(config)) or "there is none"))
    if space is not None and space not in config.spaces:
        raise board.Refused("add version: %s is no space of this factory" % space)
    if space is not None and len(libraries) != 1:
        raise board.Refused("add version: --space says where one library is built from: name that one alone")
    if (config.agents.get(who) or {}).get("type") == "trade":            # a trade asks for its own room
        if [r for r in asked if r != who]:
            raise board.Refused("add version: %s asks for its own room only; the planner asks for the others" % who)
        asked = asked or [who]
        if who not in rooms(config):
            raise board.Refused("add version: %s is no room with an environment of the kit's (%s)" % (who, ", ".join(rooms(config)) or "there is none"))
    made_with = sorted(set(libraries) & set(MAKERS))
    if made_with:
        raise board.Refused("add version: %s is what every environment is made with, and on no list" % made_with[0])
    change_ = {"libraries": libraries, "rooms": asked or None, "space": space}
    try:
        changed_list(in_use(config), change_, rooms(config))
    except (Red, ValueError) as problem:
        raise board.Refused("add version: %s" % problem)
    vault = config.vault_dir
    oid = floor.reserve_number(config, "version")
    replaced = []
    with board.locked(vault):
        rec = board.load(vault)
        for o in rec.orders.values():                        # the project's own library stays its own, though the one who asks again forgot
            if o.get("kind") == "version" and o.get("status") == "stuck" and o["change"].get("space") and set(o["change"]["libraries"]) <= set(libraries):
                if space is None and len(libraries) > 1:
                    raise board.Refused("add version: %s built %s from %s: ask for that library alone, with --space %s" % (
                        o["id"], ", ".join(o["change"]["libraries"]), o["change"]["space"], o["change"]["space"]))
                change_["space"] = space or o["change"]["space"]
        board._check_orders(rec, after, "after")
        if change_["space"] is None:                         # else an index is asked for one of the project's own, and may have another's
            known, own = in_use(config)["libraries"], {plain(s): s for s in config.spaces}
            for n in sorted(libraries):
                if libraries[n] is not None and n not in known and n in own:
                    raise board.Refused("add version: %s is new to the list and has the name of the space %s: ask for it alone, with "
                                        "--space <the space it is built from>" % (n, own[n]))
        listed = in_use(config)["rooms"]

        def replaces(o):                                     # all it asked, in every room it asked it for
            if o.get("kind") != "version" or o.get("status") != "stuck" or not set(o["change"]["libraries"]) <= set(libraries):
                return False
            for n, v in o["change"]["libraries"].items():
                has, was = {r for r, names in listed.items() if n in names}, set(o["change"].get("rooms") or ())
                if not (was or has if v is None else was) <= (set(asked) or has if libraries[n] is None else has | set(asked)):
                    return False
            return True
        todo, seen = list(after), set()
        while todo:
            i = todo.pop()
            if i in rec.orders and i not in seen:
                seen.add(i)
                if replaces(rec.orders[i]):
                    raise board.Refused("add version: it takes the place of %s, and by --after it would wait on itself" % i)
                todo += [k for kind, k in board._waits(rec.orders[i]) if kind == "order"] + [rec.orders[i].get("replaced_by")]
        out = [("orders", {"id": oid, "kind": "version", "agent": "kit", "task": None, "change": change_, "why": why.strip(), "by": who,
                           "status": "new", "since": now, "after": list(after), "links": [], "covers": []})]
        for i, o in sorted(rec.orders.items(), key=lambda kv: board.order_number(kv[0])):
            if replaces(o):
                o = json.loads(json.dumps(o))
                board._move(o, "withdrawn", "withdraw", now)
                o["replaced_by"] = oid
                replaced.append(i)
                out.append(("orders", o))
        board._save_many(vault, rec, out, who, now, "add order")
    return oid, replaced


def give_up(config, oid, why, who, now):
    """`factory board withdraw <wo> --why`: a change of version nobody wants any more. What waits for it goes on."""
    import board

    def apply(rec, o):
        if o.get("kind") != "version":
            raise board.Refused("withdraw: %s is no change of version: name the order that replaces it, --replaced-by <wo>" % oid)
        if o["status"] == "picked" and (not mine or (state.get("now") or {}).get("order") == oid):
            raise board.Refused("withdraw: %s is under way: it ends by itself, done or stuck" % oid)
        if not (why or "").strip():
            raise board.Refused("withdraw: say why, --why \"<why>\"")
        if o["status"] == "picked":                      # one that waits for room, say: stuck, for all it can do
            board._move(o, "stuck", "stuck", now)
        board._move(o, "withdrawn", "withdraw", now)
        o["ended"] = why.strip()
    with only_one(config) as mine:                       # one that waits, for room on the disk say, is under way for nobody
        state = read_state(config)
        board._order_change(config.vault_dir, oid, who, now, "withdraw", apply)
        if mine and (state.get("waits") or {}).get("order") == oid:
            del state["waits"]
            write_state(config, state)


def waiting(rec):
    """The changes to make, the one that was begun first."""
    import board
    return sorted((o for o in rec.orders.values() if o.get("kind") == "version" and o.get("status") in ("picked", "open")),
                  key=lambda o: (o["status"] != "picked", board.order_number(o["id"])))


def news_path(config):
    return os.path.join(folder(config), "news.jsonl")


def news(config, since=None):
    """The libraries new to the list, for the owner's day: [{"t", "library", "version", "rooms", "by", "why", "order"}]."""
    out = []
    with contextlib.suppress(FileNotFoundError), open(news_path(config), encoding="utf-8", errors="replace") as h:
        for line in h:
            with contextlib.suppress(ValueError, KeyError, TypeError):           # half a line: the kit was stopped as it wrote it
                n = json.loads(line)
                if since is None or n["t"] >= since:
                    out.append(n)
    return out


def work(config, now=None, say=lambda line: None):
    """Make every change that waits, one after another. Nothing when another process is at it. -> [(order, what became of it)]"""
    no_session("a change of version is the kit's to make")
    import board
    import halt
    clock = (lambda: time.time()) if now is None else (lambda: now)
    vault, out = config.vault_dir, []
    with only_one(config, merges="wait") as mine:
        if not mine:
            return out

        def waits(oid, problem):                              # Waits, or what nobody expected: told, and tried again later
            why = str(problem) if isinstance(problem, Waits) else "%s: %s" % (type(problem).__name__, problem)
            state = read_state(config)
            state["waits"] = {"order": oid, "at": clock(), "why": why, "lack": [r for r in rooms(config) if not has_its_own(config, r)]}
            write_state(config, state)
            return out + [(oid, "waits: %s" % why)]
        def tell(oid, o, red):                                # what became of a change: the news, and the order closed
            state = read_state(config)
            told = {n["library"] for n in news(config) if n["order"] == oid}
            made = state.get("now") or {}
            fresh = [n for n in made.get("new") or [] if n not in told] if made.get("order") == oid and not red else []
            if fresh:
                with open(news_path(config), "a", encoding="utf-8") as h:
                    h.write("\n")                               # a half line before it stays its own
                    h.writelines(json.dumps({"t": clock(), "library": n, "version": o["change"]["libraries"][n], "by": o.get("by"), "why": o.get("why"),
                                             "order": oid, "rooms": sorted(r for r, names in in_use(config)["rooms"].items() if n in names)},
                                            sort_keys=True) + "\n" for n in fresh)
            if red:
                def stop(rec, x, red=red):
                    board._move(x, "stuck", "stuck", clock())
                    x.update(stuck=red, stuck_by="version")
                board._order_change(vault, oid, "kit", clock(), "stuck", stop)
            else:
                board.close_mail_order(vault, oid, clock())
            if any([state.pop(k, None) for k in ("waits", "made")]):
                write_state(config, state)
        try:
            recover(config, read_state(config))
        except Exception as problem:
            return waits(([o["id"] for o in waiting(board.load(vault))] or ["what a stopped change left"])[0], problem)
        lack = [r for r in rooms(config) if not has_its_own(config, r)]
        if lack and not halt.door(config):                    # a room's first: a change of others' libraries neither waits for it nor builds it
            try:
                first(config, None, say, now)
            except Exception as problem:
                if not waiting(board.load(vault)):
                    return waits("the first environment of " + ", ".join(lack), problem)
        state = read_state(config)
        if not waiting(board.load(vault)) and state.pop("waits", None):     # what it was about is over
            write_state(config, state)
        while True:
            todo = waiting(board.load(vault))
            if not todo or halt.door(config):                 # none is begun in a halt
                return out
            o = todo[0]
            oid = o["id"]
            if o["status"] == "open":
                board.pick(vault, oid, "kit", clock())
            state = read_state(config)
            red = None
            if oid not in (state.get("made") or ()):                  # else it was made, and the kit stopped before it said so
                try:
                    change(config, oid, o["change"], say, now)
                except Red as problem:
                    red = str(problem)
                except Exception as problem:
                    return waits(oid, problem)
            try:
                tell(oid, o, red)
            except Exception as problem:                          # made, and not yet said: said the next time
                return waits(oid, problem)
            out.append((oid, "stuck: %s" % red if red else "done"))


RUNNING = []         # the process this watcher started, looked at so that it is not left behind when it ends


def start_work(config):
    """The watcher's: a process of its own, which looks itself who began it. All it can do is a change the board already holds."""
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    os.makedirs(folder(config), exist_ok=True)
    with open(os.path.join(folder(config), "work.log"), "a", encoding="utf-8") as log:
        RUNNING.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), "work"], stdin=subprocess.DEVNULL, stdout=log,
                                        stderr=subprocess.STDOUT, start_new_session=True, env=dict(env, FACTORY_TOML=config.path)))


def begin(config, now=None):
    """Have what is lacking built, by a process of its own. -> None, or why not now: the last try failed less than versions.retry_minutes ago,
    and left no room out that lacks one now."""
    import halt
    stopped = read_state(config).get("waits") or {}
    if stopped and {r for r in rooms(config) if not has_its_own(config, r)} <= set(stopped.get("lack") or ()) and halt.elapsed(
            config, stopped["at"], time.time() if now is None else now) < 60 * config.versions["retry_minutes"]:
        return "%s waits: %s" % (stopped["order"], stopped["why"])
    start_work(config)
    return None


TYPED_SECONDS = 60           # the monitor writes a lane every 15 s


def free_to_restart(config, rec, stem):
    """Whether nothing is under way in an agent's session."""
    return not any(o.get("agent") == stem and begun(o) for o in rec.orders.values())


def versions_pass(config, now, start=start_work, restart=None, running=None):
    """The watcher's: a change that waits is begun; a session on an environment of before is started again once it has nothing under
    way; an environment nothing uses goes. -> [(name, what)]"""
    import board
    import fleetfresh
    import fleetwatch
    import halt
    import housekeep
    out = []
    if not board.exists(config.vault_dir):
        return out
    RUNNING[:] = [p for p in RUNNING if p.poll() is None]
    rec, state = board.load(config.vault_dir), read_state(config)
    todo, stopped, started = waiting(rec), state.get("waits") or {}, False
    if stopped:
        import floor
        floor.find(config, "versions", "%s waits: %s" % (stopped["order"], stopped["why"]), now, cause={"kind": "versions"})
    if (todo or stopped or state.get("making") or state.get("writing")) and halt.elapsed(
            config, stopped.get("at") or 0, now) >= 60 * config.versions["retry_minutes"]:
        with only_one(config) as mine:
            pass
        if mine and (todo or stopped):
            start(config)
            started = True
            out.append((todo[0]["id"], "begun" if todo[0]["status"] == "open" else "taken up again") if todo else (stopped["order"], "tried again"))
        elif mine:
            with only_one(config, merges=True) as still:
                if still:
                    recover(config, read_state(config))
    restart = restart or (lambda stem: fleetfresh.restart(config, stem))
    running = running or (lambda stem: fleetfresh.is_running(config, stem))

    def at_rest(stem):                                   # read again for each: starting one takes a while, and others go on meanwhile
        if not free_to_restart(config, board.load(config.vault_dir), stem) or housekeep.open_run(config, stem):
            return False
        at = now + time.monotonic() - began
        import typist
        if abs(at - (typist.read_ledger(config, stem).get("typed") or 0)) < TYPED_SECONDS:
            return False                                      # a line has just gone into it, and its lane may not show the turn yet
        if typist.typing("tmux", config.session(stem)) or typist.box(typist.capture("tmux", config.session(stem) + ":")):
            return False                                      # the owner's at it, or their words wait in its box
        lanes = fleetfresh.read_lanes(config, at)
        import theloop                                    # the monitor says nothing of it: its pane and its Stop hook, as the job loop
        lane = lanes.get(stem) or theloop.pane_lanes(config, {}, at, every=True).get(stem)
        if lane and lane.get("pane") and theloop.turn_ended(config, stem) is None and theloop.turn_worked(config, stem) is None and (
                at - lane["last_call"] >= theloop.PANE_QUIET_SECONDS):
            return True                                   # it has had no turn yet
        if lane is None:
            import floor
            floor.find(config, "versions", "%s's session is on the versions of before, and is started again once it is in no turn: neither the "
                       "monitor nor its pane says whether it is" % stem, now, cause={"kind": "behind", "agent": stem})
        return lane is not None and fleetwatch.idle(lane, at)
    began, lack = time.monotonic(), []
    kept = [o["env"] for o in rec.orders.values() if o.get("env") and (
        begun(o) or o.get("status") == "stuck" and o.get("stuck_from") == "reported")]       # it goes back to its inspection
    for stem in rooms(config):
        env, up = session_env(config, stem), running(stem)
        said = os.path.join(config.at_root(config.layout["tools_dir"]), "launch", stem + ".runs-on")
        if up and not env:                                # started by hand, in the shell its session was left with
            env = seen_env(config, stem)
            if env:
                with open(said, "w", encoding="utf-8") as h:
                    h.write(prefix(config, env) + "\n")
        up = up and bool(env)
        if env and not up:                                # no session, so none is on the versions of before (one just starting aside)
            with contextlib.suppress(OSError):
                if halt.elapsed(config, os.stat(said).st_mtime, now) > 300:
                    os.remove(said)
        if up:
            if behind(config, stem) and not has_its_own(config, stem):       # the set gone back to is of before this room was
                lack.append(stem)
            elif behind(config, stem) and at_rest(stem):
                failed = restart(stem)
                out.append((stem, "stopped, and not started again: %s" % failed if failed else "started again on the new versions"))
            kept.append(env)
    if lack and not stopped and not started and not any(p.poll() is None for p in RUNNING):
        start(config)
        started = True
        out.append((lack[0], "its environment is being built"))
    if state.get("now") and not started:                    # else the one just begun would find the lock taken
        with only_one(config, merges=True) as mine:
            if mine:
                links(config)
                out += [(env, "removed: nothing uses it") for env in tidy(config, kept)]
    return out


# ---------------------------------------------------------------- what `factory check` says, and the commands

def check(config):
    """[(rule, line)]"""
    if not rooms(config):
        return []
    try:
        filed = read_list(list_path(config))
    except ValueError as problem:
        return [("version.list", "%s" % problem)]
    out = []
    if by_hand(config):
        out.append(("version.by-hand", "%s is not the list in use: nobody edits it, and the next change writes over it; a change is an order, "
                    "factory board add version <library>==<version> --why \"<why>\"" % list_path(config)))
        filed = in_use(config)
    out += [("version.declared", "%s: %s" % f) for f in disagreements(config, filed)]
    now = read_state(config).get("now") or {}
    if now.get("python") not in (None, config.naming["python"]):
        out.append(("version.python", "every environment is Python %s, and naming.python is %s: the next change of version builds them all on "
                    "it, `factory board add version <library>==<its version>` for one" % (now["python"], config.naming["python"])))
    for room in rooms(config):
        for library, more in sorted(parts_lacking(config, now, room).items()):
            out.append(("version.extras", "a space of %s declares %s[%s], which its environment was built without: ask for the version it "
                        "has again, `factory board add version %s==%s`" % (room, library, ",".join(more), library, now["list"]["libraries"][library])))
    for room in sorted(set(rooms(config)) & set(now.get("rooms") or {})):
        link = prefix(config, config.naming["env_prefix"] + room)
        if os.path.exists(link) and not os.path.islink(link):
            out.append(("version.link", "%s is a folder of its own, no link to %s, the environment in use: a cron line or a unit that names it runs "
                        "on what it holds. Move it away, and the kit makes the link" % (link, now["rooms"][room])))
    stopped = read_state(config).get("waits")
    if stopped:
        out.append(("version.waits", "%s waits: %s" % (stopped["order"], stopped["why"])))
    return out


def has_its_own(config, stem):
    """Whether the set in use has an environment for a room: one of that name the kit did not build is none."""
    env = ((read_state(config).get("now") or {}).get("rooms") or {}).get(stem)
    return bool(env) and os.path.isfile(python(config, env))


def in_a_session():
    """Why the one who asks may have nothing built: a session's own, or a space's code. None: they may."""
    return "CLAUDECODE is set" if "CLAUDECODE" in os.environ else lib().owner_shell_refusal()


def no_session(rule):
    """What moves the versions refuses an agent's session itself, however it was reached (as bin/halt.py does)."""
    why = in_a_session()
    if why:
        lib().refuse("%s: %s" % (rule, why))


def env_for_start(config, stem):
    """factory-up's: the environment a session is started on, built if the room has none. -> its folder."""
    if config.agents[stem]["env"] != "auto":
        return prefix(config, config.env_name(stem))
    import board
    rec = board.load(config.vault_dir) if board.exists(config.vault_dir) else None
    for o in sorted(rec.orders.values(), key=lambda o: o.get("picked_at") or 0) if rec else ():
        if o.get("agent") == stem and o.get("env") and begun(o) and os.path.isfile(python(config, o["env"])):
            return prefix(config, o["env"])                   # an order under way ends on the environment it began on
    if not has_its_own(config, stem):
        why = in_a_session()
        if why:
            raise Red("refused: %s: only the owner and the kit have one built" % why)
        if os.environ.get("FACTORY_START_WAIT") == "0":       # the watcher's: it stands still for no build
            why = begin(config)
            if why:
                raise Waits(why)
            raise Building("%s is started once it is there" % stem)
        with only_one(config) as mine:
            if not mine:
                print("a change of version is being made: %s's environment is built after it" % stem, file=sys.stderr)
        if merges_run(config):
            print("a merge's suite is running: %s's environment is built after it" % stem, file=sys.stderr)
        with only_one(config, wait=True, merges="wait"):      # a change under way ends first
            first(config, stem, lambda line: print(line, file=sys.stderr))
    return prefix(config, config.env_name(stem))


def show(config, out=print):
    state, got = read_state(config), in_use(config)
    out("the list: %s" % list_path(config))
    for room in rooms(config):
        env = (state.get("now") or {}).get("rooms", {}).get(room)
        out("%s: %s%s" % (room, env or "no environment yet: factory up builds it", ", its session still on %s" % session_env(config, room)
                          if behind(config, room) else ""))
        out("  " + (", ".join("%s %s" % (n, got["libraries"][n]) for n in got["rooms"].get(room, [])) or "no library"))
    if state.get("before"):
        out("before it: %s (factory versions back)" % ", ".join(sorted(state["before"]["rooms"].values())))
    for n in news(config, time.time() - 86400):
        out("new today: %s %s in %s, asked by %s: %s" % (n["library"], n["version"], ", ".join(n["rooms"]), n["by"], n["why"]))


def body(argv, ctx):
    config = lib().config()
    if argv == ["show"] or not argv:
        show(config)
    elif argv == ["back"]:
        if merges_run(config):
            print("a merge's suite is running: the versions go back once it has ended, and none begins before", flush=True)
        with only_one(config, merges="wait") as mine:
            if not mine:
                lib().refuse("a change of version is under way: try again once it has ended")
            try:
                changed = go_back(config)
            except Red as problem:
                lib().refuse(str(problem))
        print("the versions of before are in use again: %s. Each session goes over to them once it has nothing under way" % (
            ", ".join(changed) or "no room's environment changed"))
    else:
        lib().refuse("usage: factory versions [show] | back")


def main(argv):
    if argv[:1] == ["work"]:                                  # the watcher's own
        why = in_a_session()
        if why:
            print("factory versions: refused: %s: the kit builds the environments" % why, file=sys.stderr)
            return lib().EXIT_REFUSED
        config = lib().config()
        for oid, what in work(config, say=lambda line: print(line, flush=True)):
            print("%s %s" % (oid, what), flush=True)
        return 0
    if argv[:1] == ["built"] and len(argv) == 2:
        config = lib().config()
        print(config.env_name(argv[1]))
        there = has_its_own(config, argv[1]) if config.agents[argv[1]]["env"] == "auto" else os.path.isfile(python(config, config.env_name(argv[1])))
        return 0 if there else 1
    if argv[:1] == ["env"] and len(argv) == 2:
        try:
            print(env_for_start(lib().config(), argv[1]))
            return 0
        except (Red, Waits, ValueError, OSError) as problem:
            print("!! %s: its environment %s: %s" % (argv[1], "is being built" if isinstance(problem, Building) else "could not be built", problem),
                  file=sys.stderr)
            return 3 if isinstance(problem, Building) else 1
    return lib().run_script("factory versions", argv, body)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
