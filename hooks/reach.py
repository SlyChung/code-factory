"""reach.py -- v2.0.0 (part 6, K2): what is out of every agent's reach, and whether a call leads there. Standard library only.

Out of reach: each path of [reach] closed in factory.toml, and each other factory the machine's registry names: its folder,
its mail and vault wherever they are, its tmux sessions, and the addresses its monitor and its MCP server answer on. The write
fence asks this of every call before anything else it judges, for reading as much as writing, in an update window or out of one;
`factory check reach` (bin/reachcheck.py) asks it of what is on the disk.

A path is held as it is written and as where its links lead. A command is held by its text. First `quiet` leaves out what it only
says or looks for (a message, a pattern, a printed word, a text written to a file that nothing in it runs), and puts what each $(...)
runs on a line of its own. Then every word left that is a path is judged, from each folder the command runs in or goes to. What a program works out as it runs is past what a hook reads: this stops a mistake, not
somebody who sets out to get round it, and the charters carry the rule. What it is held to is the list of commands in
bin/tests/test_v2_0_0_reach.py; one that is judged wrongly goes on that list, with its fix.
"""
import contextvars
import copy
import fnmatch
import functools
import glob
import ipaddress
import json
import os
import re
import socket
import tomllib

GLOBS = 20000                             # names on the disk a wildcard is followed to
TOOL_PATHS = {"Read": "file_path", "Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path", "LS": "path",
              "NotebookEdit": "notebook_path", "NotebookRead": "notebook_path", "Grep": "path", "Glob": "path"}
CUTS = re.compile(r"[\s;&|()<>]+")
WORDS = re.compile(r"[\s=:;|&<>(),`@]+")
END = r"(?![\w-]|\.[\w-])"                # where a path's name ends: /srv/old is no part of /srv/old.bak
GOES_DOWN_NOT = ("cd", "pushd", "popd", "ls", "dir", "echo", "printf", "pwd", "stat", "test", "[", "[[", "mkdir", "dirname", "basename",
                 "realpath", "readlink", "file", "touch", "df", "which", "for", "select",
                 "case", "export", "local", "declare", "unset", "read", "return", "exit")       # given a folder, these leave what is in it alone
OPENS_FILES = ("cat", "head", "tail", "sort", "uniq", "wc", "sed", "awk", "gawk", "cut", "less", "more", "nl", "od", "xxd", "md5sum", "sha256sum",
               "jq", "column", "tr", "grep", "egrep", "fgrep", "zgrep", "diff")
ANYTHING = {"/*", "/**", "/**/"}          # a comment's opening: no place is named
UNKNOWN = re.compile(r"\$\([^()]*\)|`[^`]*`|\$\{[^}]*\}|\$\w+|\$[@*]")       # what only the shell can say: any name
FILLED = 500                              # values one word may take
APPENDED = 32                                               # values of a variable each `X+=...` is put behind; past them, behind the last
VARIABLE = re.compile(r"\$(?:\{(\w+)(?:\[[^\]]*\])?\}|(\w+))")
BASES = 400                               # folders one command names, from each of which its other words are read
HOST = re.compile(r"(\[?[0-9a-fA-F:]*::[0-9a-fA-F:.]*\]?|[\w.-]*)(:|,\s*|\s+)$")      # what stands before a port
HEREDOC = re.compile(r"(?m:^)([^\n]*<<-?[ \t]*(['\"\\]?)(\w+)[^\n]*)\n(.*?)\n[ \t]*\3(?=\s|$)", re.S)
SHELL = re.compile(r"(?<![\w.-])(?:[bdkz]a?sh|sh|ssh|eval|source|xargs|tmux|crontab)(?![\w./-])|(?:^|[;&|(])\s*['\"]?\$|(?:^|\s)\.\s")       # what may run a text as commands
PWDS = r"\$\{(?:OLD)?PWD\}|\$(?:OLD)?PWD\b"            # the folder a command runs in, whole
CUT = re.compile(r"\$\{(?:(?:OLD)?PWD|HOME)[%/:][^}]*\}")       # and a part of it: a folder above it
FILLS_IN = re.compile(r"\b(?:xargs|parallel)\b[^|;&\n]*?\s(?:-I\s*|--replace[= ]|-i(?=\S))(\S+)")        # the name xargs puts its words for
SEPARATORS = " \t\n;&|()<>#*?["                               # what means nothing in quotes: written as SHIFT + itself there
SHIFT = 0xE000
ODD = re.compile(r"[^\w.-]")               # in a folder's name: what the rules for a text do not read as a part of a word
PLAIN = 0xA000                             # ... and the first of the letters written for them (Plainly)
QUOTED = {"'": r"""(?:'\\''|'"'"'|\\?')"""}   # an apostrophe, in quotes of its own kind too
MESSAGES = {"git": {"-m", "--message"}, "gh": {"-m", "--message", "--body", "-b", "--title", "-t", "--notes", "-n", "--subject"}}       # and the word after
PATTERNS = {"-e", "--regexp", "--expression"}                # a pattern given by an option
PROGRAMS = {"-f", "--file", "--from-file", "--files"}        # none stands among the words
TAKE_ONE = {"grep": "-A -B -C -m -d -D --include --exclude --exclude-dir --max-count --context --after-context --before-context",
            "ag": "-A -B -C -m -G -p --ignore --ignore-dir --depth --max-count", "ack": "-A -B -C -m --type --ignore-dir --max-count",
            "rg": "-A -B -C -m -g -t -T -j -M -r -E --glob --iglob --type --type-not --max-count --context --sort --max-depth --color --replace -d --threads --max-columns --after-context --before-context "
                  "--sortr --colors --engine --encoding --max-filesize --type-add --pre-glob",
            "sed": "-l", "awk": "-F -v", "jq": "--indent --arg --argjson", "find": ""}       # and those whose word is no pattern
LOOKERS = {"grep": "grep", "egrep": "grep", "fgrep": "grep", "zgrep": "grep", "rg": "rg", "ag": "ag", "ack": "ack", "sed": "sed", "gsed": "sed",
           "awk": "awk", "gawk": "awk", "mawk": "awk", "nawk": "awk", "jq": "jq"}
NAMES = {"-name", "-iname", "-path", "-ipath", "-wholename", "-regex", "-iregex"}       # find's
SKIPS = {"--exclude", "--include", "--exclude-dir", "--glob", "--iglob", "--ignore", "--ignore-pattern", "--ignore-dir"}      # what is left out, or taken, below a folder named
PICKS = {"-S", "-G", "--grep", "--author"}                   # git log's
FIRST = {"if", "elif", "while", "until", "then", "else", "do", "!", "{", "time", "sudo", "command", "env", "nohup", "exec", "builtin", "nice"}
MESSAGE_IS = re.compile(r"""(\b(?:git|gh|factory)\s[^\n]*\s(?:--(?:question|where|why|default|text|command|changes|undo|check|what|on)|-[a-zA-Z]*m|--message|--body|--title|--notes|-[btn]|-[fF]\s+\w+)[\s=]*"?)\$\(\s*cat\s*<<-?[ \t]*(['"\\]?)(\w+)\2\s*\0(\d+)\0\3\s*\)""")
READS = {"cat", "tee", "ls", "wc", "head", "tail", "less", "rm", "mv", "cp", "chmod", "diff", "git", "sort", "uniq", "tr", "cut", "column", "fold",
         "test", "[", "echo", "printf", "gh", "factory"} | set(LOOKERS)       # they run nothing they are given
TEXTS = {"--question", "--where", "--why", "--default", "--text", "--command", "--changes", "--undo", "--check", "--what", "--on"}      # of `factory board`
RUNS_ALL = re.compile(r"\b(?:pytest|py\.test|unittest|tox|nox|make|npm|pnpm|yarn|go|cargo|jest|vitest|mocha|playwright|cypress|phpunit|bun|rspec|docker[ -]compose|podman[ -]compose|node\s+--test)\b|\s-m\s")      # runs files it is not given by name
SETS_UP = re.compile(r"compose[\w.-]*\.ya?ml$|^(?:package\.json|tox\.ini|pytest\.ini|setup\.cfg|pyproject\.toml|\.mocharc.*)$")       # what a runner reads first
A_TEXT = re.compile(r"\.(?:md|txt|toml|json|ya?ml|csv|tsv|html?|css|cfg|ini|log|rst)$")
UP = re.compile(r"""\$\(\s*dirname\s+(?:--\s+)?"?((?:~|\$\{?(?:PWD|HOME)\}?)?[\w./+-]*)"?\s*\)|`\s*dirname\s+"?((?:~|\$\{?(?:PWD|HOME)\}?)?[\w./+-]*)"?\s*`""")
SAME = re.compile(r"""\$\(\s*(?:realpath|readlink\s+-[fem])\s+(?:--\s+)?"?((?:~|\$\{?(?:PWD|HOME)\}?)?[\w./+-]*)"?\s*\)""")
CONTAINERS = ("docker", "podman", "nerdctl", "buildah", "bwrap")
NO_PORT = r"(?:^|\s)(?:\[|\[\[|test)\s|\b(?:psql|mysql|sqlite3)\b(?!.*(?:\bhost=|\s-[pP]\s*\d|--port)).*|\b(?:ps|mkdir|cp|install|touch|head|tail|grep|kill|pgrep|pkill|top|pmap|strace|gdb|lsof|renice|taskset)\s"       # their -p is something else
HERE = r"\$\(\s*(?:hostname(?:\s+-\w+)?|uname\s+-n)\s*\)|`\s*(?:hostname(?:\s+-\w+)?|uname\s+-n)\s*`|\$\{HOSTNAME\}|\$HOSTNAME\b"
GOES_TO = re.compile(r"(?:\b(?:cd|pushd)\s+(?:-[LPe]+\s+|--\s+)*|(?:^|\s)-C\s*|--(?:directory|cwd|chdir|prefix|work-tree|project|rootdir)[=\s]\s*|\bchdir\(\s*|\bcwd\s*=\s*)([^\s;&|()<>,]+)")
WALKED = re.compile(r"""\b(?:walk|fwalk|rmtree|copytree)\(\s*[rfb]*(['"])([^'"\n]+)\1|Path\(\s*[rfb]*(['"])([^'"\n]+)\3\s*\)\s*\.\s*(?:rglob|walk)\(|"""
                    r"""Path\(\s*[rfb]*(['"])([^'"\n]+)\5\s*\)\s*\.\s*glob\(\s*[rfb]*['"]\*\*|\bglob\(\s*[rfb]*(['"])([^'"\n*]*)\*\*""")       # a program's own search
DEFAULT = re.compile(r"\$\{(\w+):?[-=+]([^{}]*)\}")
FOLLOWS = {"grep": r"-\w*R\w*|--dereference-recursive", "find": r"-L|-follow", "rg": r"-\w*L\w*|--follow", "cp": r"-\w*L\w*|--dereference",
           "rsync": r"-\w*[Lk]\w*|--copy-links|--copy-dirlinks", "tar": r"-?\w*h\w*|--dereference", "ls": r"-\w*L\w*|--dereference",
           "scp": r"-\w*r\w*", "zip": r"-\w*r\w*", "tree": r"-\w*l\w*", "du": r"-\w*L\w*|--dereference"}      # what makes each go through a link
PUTS = ("cp", "mv", "install", "ln", "scp", "rsync")           # their last word is where they put things
WALK = 100000                             # names below a folder looked at for a link
DATABASE = re.compile(r"(\b(?:file|sqlite\d?(?:\+\w+)?):[^\s'\"?]*)\?(?=\w+=)[^\s'\"]*")       # an address's ?mode=ro is no wildcard
ADDRESS = re.compile(r"(?!file:)\b\w+://\S*")
CLOSED = "closed in factory.toml ([reach] closed)"

UNSURE = re.compile(r"only the shell can tell|cannot all be judged|does not say, which may be|may be another factory's")     # a refusal that proves nothing
LONGEST = 4096                                              # characters of a path: Linux takes no longer one


class TooWide(Exception):
    """More than can be judged here: refused, not let through."""


def under(path, base):
    return path == base or path.startswith(base.rstrip(os.sep) + os.sep)


PLAINLY = contextvars.ContextVar("plainly", default=None)        # the Plainly whose words the paths are in just now


class Disk:
    """What the rules ask the disk, by the real names of what a Plainly wrote as one word, and answered in its words."""

    @staticmethod
    def real(p):
        plainly = PLAINLY.get()
        return plainly.back(p) if plainly else p

    @staticmethod
    def said(p):
        plainly = PLAINLY.get()
        return plainly.path(p) if plainly else p

    @staticmethod
    def realpath(p):
        return Disk.said(os.path.realpath(Disk.real(p)))

    @staticmethod
    def lexists(p):
        return os.path.lexists(Disk.real(p))

    @staticmethod
    def exists(p):
        return os.path.exists(Disk.real(p))

    @staticmethod
    def isdir(p):
        return os.path.isdir(Disk.real(p))

    @staticmethod
    def isfile(p):
        return os.path.isfile(Disk.real(p))

    @staticmethod
    def islink(p):
        return os.path.islink(Disk.real(p))

    @staticmethod
    def listdir(p):
        return [Disk.said(name) for name in os.listdir(Disk.real(p))]

    @staticmethod
    def walk(top):
        for d, dirs, files in os.walk(Disk.real(top)):
            yield Disk.said(d), [Disk.said(x) for x in dirs], [Disk.said(x) for x in files]

    @staticmethod
    def iglob(p):
        plainly = PLAINLY.get()
        return map(Disk.said, glob.iglob("".join(glob.escape(plainly.back(c)) if plainly.back(c) != c else c for c in p) if plainly else p))


class Reach:
    """paths: [(path, what it is)]; ports: {port: whose}; sessions: [(whose, its prefix, its sessions' names)]."""

    def __init__(self, paths, ports, sessions, mine=(), own_prefix="", theirs=(), ours=()):
        """mine: what is always this factory's; ours: its own folders, which no path of `theirs` (another factory's) closes."""
        self.paths, self.ports, self.sessions, self.mine, self.own_prefix = paths, ports, sessions, list(mine), own_prefix
        self.theirs, self.ours = set(theirs), list(ours)

    def free(self, path, closed):
        """Whether a path in `closed` is this factory's own all the same."""
        return any(under(path, m) for m in self.mine) or closed in self.theirs and any(under(path, o) for o in self.ours)

    def holding(self, path):
        """What a path is in, or None."""
        return next((what for closed, what in self.paths if under(path, closed) and not self.free(path, closed)), None)

    def held_below(self, path):
        """What a folder holds, or None: a search of it would descend into that."""
        return next((what for closed, what in self.paths if under(closed, path) and Disk.lexists(closed)), None)


class Plainly:
    """What is closed, and a text, with each closed folder's odd name (my store, s[1], Bob's) written as one plain word: the rules for
    a text read words, and a blank, a bracket or a quote in a name is no part of one. The disk is asked by the real names (Disk)."""

    def __init__(self, reach, folders=()):
        """folders: those a text may name without a word of theirs, by ~ or $PWD."""
        parts = {part for p in [p for p, _ in reach.paths] + list(folders) for part in p.split(os.sep) if ODD.search(part)}
        self.signs = {c: chr(PLAIN + n) for n, c in enumerate(sorted({c for part in parts for c in ODD.findall(part)}))}
        self.turned = {ord(s): c for c, s in self.signs.items()}
        self.names = {part: ODD.sub(lambda m: self.signs[m.group(0)], part) for part in parts}
        self.forms = [(re.compile(r"(?<![\w-])%s(?![\w-])" % "".join(self.form(c) for c in part)), plain_)
                      for part, plain_ in sorted(self.names.items(), key=lambda one: (-len(one[0]), one))]
        self.reach = Reach([(self.path(p), what) for p, what in reach.paths], reach.ports, reach.sessions, [self.path(p) for p in reach.mine],
                           reach.own_prefix, [self.path(p) for p in reach.theirs], [self.path(p) for p in reach.ours])

    def path(self, p):
        return os.sep.join(self.names.get(part, part) for part in p.split(os.sep))

    def text(self, text):
        for form, plain_ in self.forms:
            text = form.sub(plain_, text)
        return text

    def form(self, c):
        """How a text writes one sign of a name: as it is, behind a backslash, or as an address does, %20."""
        if c not in self.signs:
            return re.escape(c)
        return "(?:%s|(?i:%s))" % (QUOTED.get(c, r"\\?" + re.escape(c)), "".join("%%%02x" % b for b in c.encode("utf-8", "surrogateescape")))

    def back(self, text):
        return text.translate(self.turned)


def link_below(reach, top):
    """Why a walk of a folder that follows links comes out of reach, or None."""
    todo, done, n = [Disk.realpath(top)], set(), 0
    while todo:
        folder = todo.pop()
        if folder in done:
            continue
        done.add(folder)
        for d, dirs, files in Disk.walk(folder):
            n += len(dirs) + len(files)
            if n > WALK:
                raise TooWide("%s holds over %d files, and this follows each link in it" % (top, WALK))
            for p in (os.path.join(d, x) for x in dirs + files):
                if Disk.islink(p):
                    why = path_refusal(reach, p, Disk.isdir(p))
                    if why:
                        return "%s, by the link %s" % (why, p)
                    todo += [Disk.realpath(p)] if Disk.isdir(p) else []
    return None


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


def service_of(data, name):
    """Another factory's [monitor] or [mcp] table; [mailroom] is the old name of [mcp]."""
    return table(data, "mailroom") if name == "mcp" and "mcp" not in data else table(data, name)


def served(data):
    """[(service, port)] of what another factory runs: its monitor unless it is off, an MCP server where it has a table."""
    import factory_config
    out = []
    for service in ("monitor", "mcp"):
        t, default = service_of(data, service), factory_config.DEFAULTS[service]
        if t.get("enabled", default.get("enabled", bool(t))):
            out.append((service, t.get("port", default["port"])))
    return out


def session_names(slug, data):
    """-> (another factory's session prefix, the names of its sessions)."""
    prefix = table(data, "launcher").get("session_prefix", re.sub(r"[^A-Za-z0-9_-]", "-", slug) + "-")
    prefix = prefix if isinstance(prefix, str) else ""
    own = [service_of(data, s).get("tmux_session") for s in ("monitor", "mcp")]
    return prefix, [prefix + s for s in list(table(data, "agents")) + ["vault", "planner", "inspector", "watch", "monitor", "mcp"]] + [
        s for s in own if isinstance(s, str) and s]


def named_folders(data):
    """Each folder another factory's settings name, as it is written there."""
    folders = [v for v in list(table(data, "layout").values()) + [table(data, "project").get("data_dir")] if isinstance(v, str)]
    for name in ("agents", "spaces"):
        for a in (a for a in table(data, name).values() if isinstance(a, dict)):
            also = a.get("also_dirs") if isinstance(a.get("also_dirs"), list) else []
            folders += [d for d in [a.get("dir")] + also if isinstance(d, str)]
            folders += [a["remote"]] if isinstance(a.get("remote"), str) and a["remote"].startswith("/") else []        # where its kit pushes
    return folders


def places(slug, entry, data):
    """[(path, what)] of one other factory: its folder, and each its settings name outside it, read as its own reader does."""
    root, what = os.path.normpath(entry["root"]), "the folder of another factory, %s" % slug
    out = [(root, what)]
    if isinstance(entry.get("config"), str):
        out.append((os.path.dirname(entry["config"]), what))
    folders = named_folders(data)
    whole = [os.path.normpath(os.path.join(root, os.path.expanduser(os.path.expandvars(f)))) for f in folders]
    unset = [f for f, p in zip(folders, whole) if "$" in p]
    if unset:                                 # where it is only that factory's own shell can say: nothing is let through on a guess
        raise ValueError("another factory, %s, names %s, and that variable is not set here: write the path out in its factory.toml" % (slug, ", ".join(unset)))
    return out + [(p, what) for p in whole if not under(p, root)]


def own_folders(config):
    """Every folder this factory's own settings name."""
    out = [config.vault_dir, config.correspondence, config.at_root(config.data_dir), config.at_root(config.layout["tools_dir"]),
           config.at_root(config.layout["copies_dir"])]
    return out + [config.at_root(d) for a in config.agents.values() for d in [a["dir"]] + a["also_dirs"]] + [
        s["dir"] for s in config.spaces.values()]


def of(config, kit=None, planned=False):
    """-> this factory's Reach. One of its own folders that another factory names too (data they share) is not closed by that, unless
    it is only planned (planned: bin/together.py asks before there is a factory)."""
    paths, ports, sessions = [(p, CLOSED) for p in config.closed], {}, []
    for slug, entry in others(config):
        data = settings_of(entry)
        paths += places(slug, entry, data)
        for service, port in served(data):
            if type(port) is int and port not in [s["port"] for s in (config.monitor, config.mcp) if s.get("enabled")]:
                ports[port] = "%s of another factory, %s" % ("the monitor" if service == "monitor" else "the MCP server", slug)
        sessions.append((slug,) + session_names(slug, data))
    ours = [] if planned else [p for d in own_folders(config) for p in (os.path.normpath(d), os.path.realpath(d))]
    paths = [(p, what) for n, (p, what) in enumerate(paths) if n < len(config.closed) or not any(under(q, o) for o in ours
                                                                                                     for q in (p, os.path.realpath(p)))]
    seen, whole, theirs = set(), [], set()
    for path, what in paths:                       # as it is written, and where it leads
        for p in (os.path.normpath(path), os.path.realpath(path)):
            if p not in seen and (planned or not under(config.root, p)):      # a layout that names this factory's own folder closes nothing
                seen.add(p)
                whole.append((p, what))
                theirs |= set() if what is CLOSED else {p}
    mine = [os.path.realpath(kit)] if kit else []            # a kit in another factory's folder is still this one's rules
    return Reach(whole, ports, sessions, [m for m in mine if m not in seen], config.launcher["session_prefix"], theirs, ours)


def mentions(text, closed):
    """Where a text names a closed path, as a path of its own or glued to an option, and not in the middle of a longer one."""
    out = []
    for m in re.finditer(re.escape(closed) + END, text):
        before = re.search(r"[\w.\-/~+%]*$", text[max(0, m.start() - 300):m.start()]).group(0)
        if not before.strip("/") or before.startswith("-") and "/" not in before:
            out.append(m.start())
    return out


def glob_reaches(word, closed):
    """Whether a path with wildcards may name closed or something in it."""
    a, b = os.path.normpath(word).split(os.sep), closed.split(os.sep)
    for x, y in zip(a, b):
        if x == "**":                                       # any folder below here, and closed is below here
            return True
        if not fnmatch.fnmatchcase(y, x):
            return False
    return len(a) >= len(b)


def glob_refusal(reach, form, p):
    """Why a word with wildcards leads there: by its text, or by a link one of its names on the disk is."""
    for closed, what in reach.paths:
        inside = len(os.path.normpath(p).split(os.sep)) > len(closed.split(os.sep))
        if inside and Disk.isfile(closed) and "**" not in p:             # nothing is in a file
            continue
        if glob_reaches(p, closed) and not reach.free(re.split(r"[*?\[]", os.path.normpath(p))[0].rstrip("/"), closed):
            return "%s may name %s, %s" % (form, closed, what)
    return next((why for got in on_disk(form, p) for why in [path_refusal(reach, got)] if why), None)


def pattern_from(folder, word):
    """A word with wildcards as a path from a folder, whose own name is none: app/[id]."""
    top = folder.rstrip("/")
    return glob.escape(top) + word[len(top):] if word.startswith(top + "/") else os.path.join(glob.escape(folder), word)


def on_disk(form, p):
    """Each path on the disk that a word with wildcards names."""
    if len(p) > LONGEST:                                    # no file has such a name: a text, with a * in it
        return
    try:
        for n, got in enumerate(Disk.iglob(p)):
            if n >= GLOBS:
                raise TooWide("%s names over %d files" % (form, GLOBS))
            yield got
    except RecursionError:
        raise TooWide("%s... has too many parts" % form[:60]) from None


def is_here(host):
    """Whether a host is this machine, however it is written."""
    h = host.lower().strip("[]").rstrip(".")
    names = {"", "localhost", "host.docker.internal", "ip6-localhost", "ip6-loopback", socket.gethostname().lower()}
    if h in names | {n.split(".")[0] for n in names} or h.endswith(".localhost"):
        return True
    try:
        at = ipaddress.ip_address(h)
    except ValueError:
        try:
            at = ipaddress.ip_address(socket.inet_aton(h))   # 127.1, 0, 0x7f.1, 2130706433
        except (OSError, ValueError):
            return False
    at = getattr(at, "ipv4_mapped", None) or at
    return at.is_loopback or at.is_unspecified


def port_refusal(reach, said):
    for port, whose in reach.ports.items():
        bare = re.sub(r"(?<![\w.-])(\d{1,5})-(\d{1,5})(?![\w.-])", lambda m: str(port) if int(m.group(1)) <= port <= int(m.group(2)) else m.group(0), said)
        if str(port) not in bare:
            continue
        if re.search(r"\blsof\b[^;&|\n]*?\s-\w*?i\s*[46]?(?:tcp|udp)?:[\d,-]*(?<!\d)%d(?!\d)|\b(?:fuser|kill-port)\b[^;&|\n]*?(?<![\w.])%d(?!\d)" % (
                port, port), bare, re.I):                    # what frees a port ends who answers on it
            return "port %d is %s" % (port, whose)
        if re.search(r"/dev/tcp/[^/\s]+/%d(?!\d)" % port, bare):
            return "port %d is %s" % (port, whose)
        for part in re.split(r"[;&|\n]+", bare):
            if re.search(r"(?<![\w-])(?:(?:-p|--port)[\s=:]*|(?:\w+_)?port=)%d(?!\d)|\b(?:http\.server|runserver|serve|nc|ncat)\b(?:\s+\S+)*?\s+(?:tcp://)?%d(?!\d)" % (port, port), part, re.I) and not elsewhere(part):
                return "port %d is %s" % (port, whose)
        here = "\n".join(part for part in re.split(r"[;&|\n]+", bare) if not run_elsewhere(part, port))
        for m in re.finditer(r"(?<!\d)%d(?!\d)" % port, here):
            host = HOST.search(here[:m.start()][-300:])
            if not host or re.search(r"[\[{]$", here[max(0, m.start() - 300):m.start()][:-len(host.group(0))]):       # a slice: x[0:9000]
                continue
            if is_here(host.group(1)) and (host.group(2) == ":" or host.group(1) and not host.group(1).isdigit()):
                return "port %d is %s" % (port, whose)
    return None


def run_elsewhere(part, port):
    """Whether a command runs in a container or on another machine, whose localhost is not this one."""
    if re.search(r"\b(?:docker|podman|docker-compose|kubectl)\s(?:.*\s)?exec\s|\b(?:docker|podman)\s(?:.*\s)?run\s(?!.*--net(?:work)?[= ]host)", part):
        return not re.search(r"\s(?:-p|--publish)[=\s]*\S*%d|host\.docker\.internal" % port, part)
    return bool(re.search(r"\bssh\s", part)) and not re.search(r"\s-[LRDW]", part) and elsewhere(part)


def elsewhere(part):
    """Whether a command with a -p gives it to another machine, or means no port by it."""
    if re.search(NO_PORT, part):
        return True
    named = re.findall(r"[\w.-]+@([\w.-]+)|(?<!\S)(?:-[hH]|--host(?:name)?)[=\s]*([\w.:-]+)|\w+://([\w.-]+)|host=([\w.-]+)", part)
    if re.search(r"\bscp\b", part):
        named += [tuple(re.findall(r"\s([\w.-]+):", part))]
    ssh = re.search(r"\b(?:ssh|sftp|ssh-keyscan|ssh-copy-id|nc|ncat|telnet|nmap)\b((?:\s+(?:-[pPiolLRDFJ]\s+\S+|-\S+))*)\s+(\w*[A-Za-z][\w.-]*|\d+(?:\.\d+){3})", part)
    hosts = [h for some in named for h in some if h] + ([ssh.group(2)] if ssh else [])
    return bool(hosts) and not any(is_here(h) for h in hosts)


def ports_out(said, expand):
    """A command, and the command again for each number a word with {a,b} or curl's own [a-b] stands for."""
    yield said
    for w in dict.fromkeys(re.split(r"[\s;&|()]+", said)) if expand else ():
        braces = re.sub(r"\[(\d+)-(\d+)(?::\d+)?\]", r"{\1..\2}", w)
        if not re.search(r"\{[^{}]*(?:,|\.\.)[^{}]*\}", braces) or not re.search(r"\d", braces):
            continue
        try:
            for one in expand(braces):
                yield said.replace(w, one)
        except Exception:
            if re.search(r":[\d{]*\{", braces):
                raise TooWide("%s is more ports than can be judged" % w) from None


def printed(text, says):
    """A text with every $(...) and `...` in it written as `says`: what a command prints, only the shell can tell. $(pwd) is $PWD."""
    text = re.sub(r"\$\(\s*pwd\s*\)|`\s*pwd\s*`", "$PWD", text)
    for _ in range(9):                                       # one in another, from the inside out
        now = re.sub(r"\$\([^()]*\)|`[^`]*`", says, text)
        if now == text:
            return text
        text = now
    raise TooWide("its $(...) are too deep")


def shifted(text):
    """A text with each separator that stands in quotes, or behind a backslash, written so that it separates nothing, and without its
    comments. `plain` turns it back."""
    out, quote, dollar, n = [], "", False, 0
    while n < len(text):
        c = text[n]
        if c == "\\" and (quote != "'" or dollar) and n + 1 < len(text):
            out.append(c + hidden(text[n + 1]))
            n += 2
            continue
        if quote:
            quote = "" if c == quote else quote
            out.append(hidden(c))
        elif c == "#" and (not n or text[n - 1] in " \t\n;&|("):
            end = text.find("\n", n)
            n = end if end >= 0 else len(text)
            continue
        else:
            quote = c if c in "'\"" else ""
            dollar = quote == "'" and n > 0 and text[n - 1] == "$"
            out.append(c)
        n += 1
    return "".join(out)


def hidden(c):
    return chr(SHIFT + ord(c)) if c in SEPARATORS else c


def plain(text):
    return re.sub("[%s-%s]" % (chr(SHIFT), chr(SHIFT + 127)), lambda m: chr(ord(m.group(0)) - SHIFT), text)


@functools.lru_cache(maxsize=8)                  # one text is asked of once for each line that prints
def pieces(text):
    """[a command's words, what separates it from the next, the next's words ...] of a shifted text; 2>&1 is no separator."""
    return tuple(re.split(r"([;&|()\n]+|[<>]+)", re.sub(r"\d*>&(?:\d|-)", " ", text).replace("&>", ">").replace("|&", "|")))


def runs_it(text, words, after):
    """Whether what a command prints (`words`: itself, `after`: the pieces behind it) may be run: it goes to a program, or to a file
    that something else of the text is given."""
    files = [w for w in words.split()[1:] if not w.startswith("-")] if name_of(words.split()) == "tee" else []
    for sep, piece in zip(after[::2], after[1::2]):
        if "<" in sep:                                       # its own heredoc's marker
            continue
        if sep.startswith(">"):
            files += piece.split()[:1]
        elif sep == "|":
            name = name_of(piece.split())
            if name not in READS or re.search(r"\b(?:xargs|parallel)\b", piece):
                return True
            files += [w for w in piece.split()[1:] if not w.startswith("-")] if name == "tee" else []
        else:
            break
    files = {os.path.basename(plain(re.sub(r"['\"\\]", "", f))) for f in files} - {"", "null"}
    if not files:
        return False
    runners, handed = what_runs(text)
    if any(f in p for f in files for p in runners) or any(f in p and p != words for f in files for p in handed):      # sh r.sh; cat r.sh | bash
        return True
    if any(re.search(r"\bimport\b[^\n]*\b%s\b" % re.escape(f[:-3]), plain(p)) for f in files if f.endswith(".py") for p in runners):
        return True
    return any(SETS_UP.search(f) or not A_TEXT.search(f) for f in files) and any(RUNS_ALL.search(p) for p in runners)


@functools.lru_cache(maxsize=8)
def what_runs(text):
    """-> (each command of a shifted text that may run a file it is given, each that only reads one but is piped to such a command)."""
    parts = pieces(text)
    seps = ("",) + parts[1::2]
    runners = [p for sep, p in zip(seps, parts[::2]) if ">" not in sep and p.strip() and name_of(p.split()) not in READS]
    handed = [parts[n] for n in range(0, len(parts), 2) if any(
        sep == "|" and (name_of(p.split()) not in READS or re.search(r"\b(?:xargs|parallel)\b", p)) for sep, p in piped(parts[n + 1:n + 21]))]
    return runners, handed


def piped(after):
    """The pieces behind a command that belong to its pipe, each with what stands before it."""
    out = []
    for sep, piece in zip(after[::2], after[1::2]):
        if sep != "|" and not re.search("[<>]", sep):
            break
        out.append((sep, piece))
    return out


def command_at(words):
    """Where in a command's words its own name stands, behind what only begins one (if, sudo, X=1, xargs -n 1, timeout 9)."""
    n = 0
    while n < len(words):
        w = os.path.basename(words[n])
        if w in ("xargs", "timeout", "stdbuf"):
            n += 1
            while n < len(words) and re.match(r"-|\d|\{\}", words[n]):
                n += 1
        elif w in FIRST or re.match(r"\w+\+?=", words[n]):
            n += 1
        else:
            return n
    return n


def name_of(words):
    n = command_at(words)
    return os.path.basename(re.sub(r"['\"\\]", "", words[n])) if n < len(words) else ""


def quiet(text):
    """A command without what it only says or looks for, which opens nothing: git's and gh's messages, a pattern, a printed word, a
    comment, a text written to a file that nothing here runs. What each $(...) runs stands at the end, on a line of its own, and `$_`
    in its place."""
    text = DATABASE.sub(r"\1", re.sub(r"\\\n", "", text))
    text = re.sub(r"\$\(\s*seq\s+(\d+)\s+(?:\d+\s+)?(\d+)\s*\)", r"{\1..\2}", text)
    text = re.sub(r"\bfor\s*\(\(\s*(\w+)\s*=\s*(\d+)\s*;\s*\1\s*<=?\s*(\d+)\s*;[^)]*\)\)", r"for \1 in {\2..\3}", text)
    kept, plainly = [], []

    def body(m):
        kept.append(m.group(4) + "\n")
        plainly.append(not m.group(2))                       # its $(...) runs
        return "%s\n\0%d\0%s" % (m.group(1), len(kept) - 1, m.group(3))
    run = []

    def drop(n):
        run.extend(flat(kept[n], quotes=False)[1:] if plainly[n] else [])
        kept[n] = ""
    text = HEREDOC.sub(body, text)
    text = MESSAGE_IS.sub(lambda m: drop(int(m.group(4))) or m.group(1) + "x", text)
    text = re.sub(r"\$\(\s*pwd\s*\)|`\s*pwd\s*`", "$PWD", re.sub(HERE, lambda m: socket.gethostname(), text))
    for _ in range(9):                                       # $(dirname a/b) is a, $(realpath a) is a: one in another too
        text = SAME.sub(lambda m: m.group(1) or ".", UP.sub(lambda m: (m.group(1) or m.group(2) or ".") + "/..", text))
    parts = [shifted(p) for p in flat(text)]
    whole = "\n".join(parts)
    for at, part in enumerate(parts):
        for m in re.finditer(r"\n\0(\d+)\0", part):
            some = pieces(part[part.rfind("\n", 0, m.start()) + 1:m.start()])
            owner = next((n for n in range(0, len(some) - 1, 2) if some[n + 1].startswith("<<") and some[n + 1] != "<<<"), 0)
            while owner and re.search("[<>]", some[owner - 1]):       # cat > a <<EOF
                owner -= 2
            name = name_of(some[owner].split())
            if name in ("git", "gh") or name in ("cat", "tee") and not at and not re.search(r"\b(?:xargs|parallel)\b", some[owner]) and not runs_it(whole, some[owner], some[owner + 1:]):
                drop(int(m.group(1)))
    parts = [hushed(p, whole, bool(at)) for at, p in enumerate(parts)] + run
    text = plain("\n".join([parts[0]] + ["(%s)" % p.strip() for p in parts[1:] if p.strip()]))
    return re.sub(r"\0(\d+)\0", lambda m: kept[int(m.group(1))], text)


def flat(text, quotes=True, deep=0):
    """[a text with `$_` for each $(...) and `...` in it, and then what each of those runs, one in another the same way]. quotes: '...'
    keeps what is in it as it is; a heredoc's text has none."""
    if deep > 9:
        raise TooWide("its $(...) are too deep")
    out, inner, n, double = [], [], 0, False
    while n < len(text):
        c, end = text[n], None
        if c == "\\":
            end = n + 2
        elif c == '"' and quotes:
            double = not double
        elif c == "'" and quotes and not double:
            end = past_quote(text, n)
        elif c == "#" and quotes and not double and (not n or text[n - 1] in " \t\n;&|("):
            end = text.find("\n", n) if "\n" in text[n:] else len(text)
        elif c == "`" and text.find("`", n + 1) > 0 or text.startswith("$(", n) and not text.startswith("$((", n) and past_bracket(text, n + 2):
            end = text.find("`", n + 1) + 1 if c == "`" else past_bracket(text, n + 2)
            got = flat(text[n + (1 if c == "`" else 2):end - 1], True, deep + 1)
            inner += got
            out.append("$_")
            n = end
            continue
        end = end or n + 1
        out.append(text[n:end])
        n = end
    return ["".join(out)] + inner


def past_quote(text, n):
    """Where the '...' that opens at n is over; in $'...' a backslash keeps the next one."""
    m = re.compile(r"'(?:[^'\\]|\\.)*'" if n and text[n - 1] == "$" else r"'[^']*'", re.S).match(text, n)
    return m.end() if m else len(text)


def past_bracket(text, n):
    """Where the $( whose first word is at n is over, or None: no bracket closes it. One in quotes closes nothing."""
    double, depth, held = False, 1, []
    while n < len(text):
        c = text[n]
        if c == "\\":
            n += 1
        elif c == '"':
            double = not double
        elif text.startswith("$(", n) and double:            # what it runs has quotes of its own
            held.append((depth, double))
            depth, double, n = 1, False, n + 1
        elif c == "'" and not double:
            n = past_quote(text, n) - 1
        elif c == "(" and not double:
            depth += 1
        elif c == ")" and not double:
            depth -= 1
            if not depth and not held:
                return n + 1
            if not depth:
                depth, double = held.pop()
        n += 1
    return None


def hushed(text, whole, handed=False):
    """A shifted text without its messages, its patterns and its printed words. handed: it stands in a $(...), which hands what it
    prints to the command round it."""
    parts = list(pieces(text))
    for n in range(0, len(parts), 2):
        if n and re.search("[<>]", parts[n - 1]):            # a redirection's file, and what little stands behind it
            continue
        words = parts[n].split()
        at = command_at(words)
        if at >= len(words):
            continue
        ends = parts[n][:len(parts[n]) - len(parts[n].lstrip())], parts[n][len(parts[n].rstrip()):]
        words = words[:at] + said(words[at:], lambda: handed or runs_it(whole, parts[n], parts[n + 1:]))
        parts[n] = ends[0] + " ".join(words) + ends[1]
    return "".join(parts)


def said(words, runs):
    """One command's words, `_` for each that it only says or looks for."""
    name, out = name_of(words), list(words)
    after(out, SKIPS | ({"-x"} if name == "zip" else {"-g"} if name == "rg" else set()))
    if name in ("echo", "printf"):                           # a pattern the shell fills in is no word: it lists a folder
        return out if runs() else [out[0]] + [w for w in out[1:] if "/" in w and re.search(r"[*?\[]", w)]
    if name == "factory":                                    # what an agent tells the board, the owner or another
        after(out, TEXTS)
        return [w if n == 0 or hidden(" ") not in w else "_" for n, w in enumerate(out)]
    if name in MESSAGES:
        after(out, MESSAGES[name], "m")
        for n, w in enumerate(out[1:], 1):                   # gh api -f body=...; -F body=@file reads one
            if name == "gh" and out[n - 1] in ("-f", "-F", "--field", "--raw-field") and "=" in w and not re.search(r"=['\"]?@", w):
                out[n] = "_"
        verb = next((n for n, w in enumerate(out[1:], 1) if not w.startswith("-") and out[n - 1] not in ("-C", "-c")), len(out))
        if name == "git" and out[verb:verb + 1] == ["grep"]:
            return out[:verb] + looked_for(["grep"] + out[verb + 1:], "grep")
        if name == "git" and out[verb:verb + 1] and out[verb] in ("log", "show", "diff", "shortlog", "rev-list"):
            after(out, PICKS)
        return out
    if name == "find":
        do = next((n for n, w in enumerate(out) if w in ("-exec", "-execdir", "-ok", "-okdir")), len(out))
        head, tail = out[:do], out[do + 1:]
        after(head, NAMES)
        return head + (out[do:do + 1] + said(tail, runs) if tail else [])
    return looked_for(out, LOOKERS[name]) if name in LOOKERS else out


def after(words, options, cluster=None):
    """`_` for the word an option takes: behind it, or glued to it by a =, or to its one letter."""
    for n, w in enumerate(words):
        if w in options or cluster and re.fullmatch(r"-[a-zA-Z]*%s" % cluster, w):
            words[n + 1:n + 2] = ["_"] * len(words[n + 1:n + 2])
        elif any(w.startswith(o + "=") if o.startswith("--") else w.startswith((o + "'", o + '"', o + "=")) for o in options):
            words[n] = re.match(r"--[\w-]+=|-\w", w).group(0) + "_"


def looked_for(words, kind):
    """A search's words without its pattern: the one each -e gives, else the first that is no option nor an option's."""
    takes, out, given, first, n = set(TAKE_ONE[kind].split()), list(words), False, None, 1
    program = plain(" ".join(words))                         # one that names files itself is judged with them
    if kind == "awk" and re.search(r"getline|system|[>|]\s*[\"']", program) or kind == "sed" and re.search(
            r"(?:^|[/;\d$}{!\s|#,'\"])[rwRW]\s+[^\s;}]*/", program):
        return out
    while n < len(out):
        w = re.sub(r"^['\"](?=-)", "", out[n])
        short = re.match(r"-[a-zA-Z]", w) and w
        if w == "--":
            first = first if first is not None else n + 1
            break
        if kind != "jq" and w in PATTERNS or short and kind not in ("awk", "jq") and re.fullmatch(r"-[a-zA-Z]*e", w):
            given, out[n + 1:n + 2] = True, ["_"] * len(out[n + 1:n + 2])
            n += 1
        elif w.startswith(("--regexp=", "--expression=")) or w.startswith(("-e'", '-e"')) and kind not in ("awk", "jq"):
            given, out[n] = True, "-e_"
        elif w.split("=")[0] in PROGRAMS or short and re.match(r"-[a-zA-Z]*f", w) and not (kind == "sed" and w.startswith("-i")):
            given = True
            n += w in PROGRAMS and w != "--files" or bool(re.fullmatch(r"-[a-zA-Z]*f", w))
        elif w in takes or short and len(w) > 2 and "-" + w[-1] in takes and kind in ("grep", "rg", "ag", "ack") and w[1:].isalpha():
            n += 2 if w in ("--arg", "--argjson") else 1
        elif not w.startswith("-") and first is None:
            first = n
        n += 1
    if not given and first is not None and first < len(out):
        out[first] = "_"
    return out


def defaults(text):
    """A text with each ${X:-word} as ${X}, and {X: [each word]}: X is any name, or that."""
    out = {}
    for _ in range(9):
        def one(m):
            name = m.group(1) if not m.group(1)[0].isdigit() else "_" + m.group(1)
            out.setdefault(name, ["*"]).append(re.sub(r"['\"\\]", "", m.group(2)))
            return "${%s}" % name
        now = DEFAULT.sub(one, text)
        if now == text:
            return text, out
        text = now
    raise TooWide("its ${...:-...} are too deep")


def values_in(text):
    """{variable: [the values a command's own text gives it]}: assigned (X=a, X=(a b)), or a loop's (for x in a b)."""
    out = {}
    for m in re.finditer(r"(?:^|[\s;&|(])([A-Za-z_]\w*)\+?=(?:\(([^)]*)\)|([^\s;&|)]*))", text):
        some = m.group(2).split() if m.group(2) is not None else [m.group(3)]
        if "+=" in m.group(0).split(m.group(1), 1)[1][:2] and m.group(2) is None:          # put behind what it was
            before = out.get(m.group(1), ["", "*"])
            some = [old + s for old in (before if len(before) < APPENDED else before[-1:]) for s in some]
        out.setdefault(m.group(1), []).extend(some)
        if len(out[m.group(1)]) > FILLED:
            raise TooWide("%s takes over %d values" % (m.group(1), FILLED))
    for m in re.finditer(r"\b(?:for|select)\s+([A-Za-z_]\w*)\s+in\s+([^;\n]*)(?=\s*[;\n]\s*do\b)", text):
        out.setdefault(m.group(1), []).extend(m.group(2).split())
    for m in re.finditer(r"\b(?:read|mapfile|readarray|getopts|printf\s+-v)\b([^;&|\n<>]*)", text):         # set to what is not written here
        for name in re.findall(r"(?<![\w$-])[A-Za-z_]\w*", m.group(1)):
            out.setdefault(name, []).append("*")
    return out


def may_be(reach, begun):
    """Whether a path that begins so, ~/part- of ~/part-$i.csv, may go on to something closed, by its name or by a link."""
    folder, _, name = begun.rpartition("/")
    folder = Disk.realpath(folder or "/")
    if not name:
        return True
    try:
        links = [p for n in Disk.listdir(folder) if n.startswith(name) for p in [os.path.join(folder, n)] if Disk.islink(p)]
    except OSError:
        links = []
    return any(p.startswith(os.path.join(folder, name)) for p, _ in reach.paths) or any(
        reach.holding(p) or reach.held_below(p) for p in map(Disk.realpath, links))


def filled(word, given):
    """A word with its variables put in, one for each value the command gives them (FILLED at most)."""
    out = [word]
    for _ in range(4 if given and "$" in word else 0):
        now = []
        for w in out:
            m = next((m for m in VARIABLE.finditer(w) if (m.group(1) or m.group(2)) in given), None)
            name = m and (m.group(1) or m.group(2))              # one value at a time, wherever the word says it
            now += [VARIABLE.sub(lambda x: v if (x.group(1) or x.group(2)) == name else x.group(0), w) for v in given[name]] if m else [w]
        out = list(dict.fromkeys(now))
        if len(out) > FILLED:
            raise TooWide("%s takes over %d values" % (word, FILLED))
    return out


def forms_of(word):
    """A word, and the path glued to an option in it (-C../x, --root=/x is cut at its = already)."""
    m = re.search(r"[./~]", word) if word.startswith("-") else None
    return [word] + ([word[m.start():]] if m else [])


def path_refusal(reach, literal, recursive=False):
    for p in dict.fromkeys((os.path.normpath(literal), Disk.realpath(literal))):
        what = reach.holding(p)
        if what:
            return "%s is in %s" % (p, what)
        if recursive:
            what = reach.held_below(p)
            if what:
                return "%s holds %s, and this would go down into it" % (p, what)
    return None


class Places:
    """path_refusal for each of many words read from each of many folders: what is on the disk is looked at once."""
    def __init__(self, reach):
        self.reach, self.known, self.names, self.links, self.reals = reach, {}, {}, {}, {}

    def link(self, at, name):
        """Where a name in a real folder leads, when it is a link."""
        if at not in self.names:
            try:
                self.names[at] = {n.lower() for n in Disk.listdir(at)}
            except (FileNotFoundError, NotADirectoryError):
                self.names[at] = set()
            except OSError:                                  # it may be gone through and not listed
                self.names[at] = None
        if self.names[at] is not None and name.isascii() and name.lower() not in self.names[at]:
            return None
        if (at, name) not in self.links:
            p = os.path.join(at, name)
            self.links[at, name] = Disk.realpath(p) if Disk.islink(p) else None
        return self.links[at, name]

    def real(self, folder, word):
        """os.path.realpath's answer for a word read from a whole path."""
        if folder not in self.reals:
            self.reals[folder] = Disk.realpath(folder)
        at = "/" if word.startswith("/") else self.reals[folder]
        for name in word.split("/"):
            if name == "..":
                at = os.path.dirname(at)
            elif name and name != ".":
                at = self.link(at, name) or (at if at != "/" else "") + "/" + name
        return at

    def refusal(self, folder, word):
        for p in (os.path.normpath(os.path.join(folder, word)), self.real(folder, word)):
            if p not in self.known:
                self.known[p] = self.reach.holding(p)
            if self.known[p]:
                return "%s is in %s" % (p, self.known[p])
        return None


def text_refusal(reach, command, folders, home, scan=None, expand=None):
    try:
        why = judged(reach, command, folders, home, scan, expand)
        plainly = Plainly(reach, folders + [home])
        said = plainly.text(command)
        if why or said == command and [plainly.path(f) for f in folders + [home]] == folders + [home]:       # ~ and $PWD say an odd name too
            return why
        was = PLAINLY.set(plainly)
        try:
            why = judged(plainly.reach, said, [plainly.path(f) for f in folders], plainly.path(home), callable(scan) and there(scan, plainly) or None, expand)
        finally:
            PLAINLY.reset(was)
        return why and plainly.back(why)
    except TooWide as problem:
        return "what it names cannot all be judged: %s. Name less in one command" % problem


def there(scan, plainly):
    """The scanner's answer to such a text, each folder in it written so too."""
    def answer(text):
        got = copy.copy(scan(text))
        for rows, name in (("commands", "cwd"), ("accesses", "path")) if got is not None else ():
            new = [copy.copy(one) for one in getattr(got, rows, None) or []]
            for one in new:
                if isinstance(getattr(one, name, None), str):
                    setattr(one, name, plainly.path(getattr(one, name)))
            setattr(got, rows, new)
        return got
    return answer


def written_out(text, home):
    """A command's text without its quotes, each ~ and $HOME as the folder it is, and a bare cd as the one home it is."""
    text = re.sub(r"['\"\\]", "", re.sub(r"\$(?=['\"])", "", text))         # $'a/b' is a/b, and x$'/b' x/b
    text = re.sub(r"(?:(?<=^)|(?<=[;&|(\n])|(?<=\bdo )|(?<=\bthen ))(\s*)cd(?=\s*(?:$|[;&|)\n]))", lambda m: "%scd %s" % (m.group(1), home), text)
    text = re.sub(r"(?<![\w$])~(?=/|\s|$|[;&|)])|\$\{HOME\}|\$HOME\b", lambda m: home, text)
    text = re.sub(r"(?<![\w$/.~])~([+-])(?=/|\s|$|[;&|)])", lambda m: "$PWD" if m.group(1) == "+" else "$OLDPWD", text)
    return re.sub(r"(?<![\w$/.~])~[A-Za-z_][\w.-]*(?=/|\s|$|[;&|)])", lambda m: os.path.expanduser(m.group(0)), text)      # ~somebody/


def judged(reach, command, folders, home, scan, expand):
    """Why a command's text leads out of reach, or None. folders: where it runs."""
    text, given_so = defaults(quiet(command))
    scan = scan(text) if callable(scan) else scan
    folders = folders + [c.cwd for c in getattr(scan, "commands", None) or []]
    bare = written_out(text, home)
    if CUT.search(bare):
        return "%s is a folder above only the shell can tell: write it out" % CUT.search(bare).group(0)
    folders = list(dict.fromkeys(f for f in folders if f))
    said_here = HEREDOC.sub(lambda m: m.group(0) if SHELL.search(m.group(1)) or not m.group(2) and re.search(r"\$\(|`", m.group(4)) else
                            m.group(1) + "\n", text)             # a heredoc's own text, but one a shell runs: no variable is set or used in it
    commands = written_out("".join(c if re.sub(r"[*?\[]", "", plain(c)) == "" and c != plain(c) else plain(c) for c in shifted(said_here)), home)
    said_here = re.sub(r"(\b(?:g?awk|jq|sed|e?grep|rg|perl)\b[^'|;&\n]*)'[^']*'", r"\1", said_here)         # a program or a pattern: its $1 is its own
    said_here = re.sub(r"\$_(?!\w)", "*", printed(written_out(said_here, home), "*"))
    said_here = re.sub(r"\{(?:\w\.\.\w|-?\d+\.\.-?\d+\.\.-?\d+)\}", lambda m: m.group(0) if re.fullmatch(r"\{\d\.\.\d\}", m.group(0)) else "*", said_here)
    for name in set(FILLS_IN.findall(said_here)) | ({"{}"} if re.search(r"\b(?:xargs|parallel)\b", said_here) else set()):
        said_here = said_here.replace(name, "*")
    given = values_in(said_here)
    for name, some in given_so.items():
        given[name] = given.get(name, []) + [printed(written_out(v, home), "*") for v in some]
    listed = [v for some in given.values() for v in some if "/" in v]             # what a loop lists, used or not
    given = {k: v for k, v in given.items() if re.search(r"\$\{?%s\b" % k, said_here)}
    whole = [v for w in dict.fromkeys(CUTS.split(bare)) if w for v in filled(w, given)]
    as_written = set(bare.split()) | set(CUTS.split(bare))
    unknown = {re.sub("(" + PWDS + ")|" + UNKNOWN.pattern, lambda m: m.group(0) if m.group(1) else "*", v)
               for w in dict.fromkeys(CUTS.split(said_here)) for v in filled(w, given)} - as_written
    unknown = {w for w in unknown if "/" in w}               # one with nothing round it says nothing of where it leads
    whole += sorted(unknown)
    loose = [w for w in dict.fromkeys(said_here.split()) if "*" in w and w not in as_written or UNKNOWN.search(re.sub(PWDS, "", w))]
    for w in unknown:
        if re.search(r"\*[^\s]*/\.\.(/|$)", w) and not w.startswith("//"):
            return "%s goes up from a folder only the shell can tell: write the folder out" % w
    for closed, what in reach.paths:                                          # one with a space in it too
        for said in [bare] + [w for w in whole if "$" not in w]:
            for at in mentions(said, closed):
                if not reach.free(re.match(r"[^\s:;,()|&<>`]*", said[at:]).group(0), closed):
                    return "it names %s, %s" % (closed, what)
    for folder in folders:
        why = path_refusal(reach, folder)
        if why:
            return why
    # an argument whole, spaces and all, as the scanner read it; then every part of every word
    # (one the scanner read without its variable, /*/a of $D/*/a, is judged as the shell will see it, above)
    ends = tuple(w for w in re.split(r"[\s;&|()<>]+", said_here) if "$" in w or "*" in w and w not in as_written)
    args = [v for c in getattr(scan, "commands", None) or [] for a in c.args if isinstance(a, str) and not (
        a.startswith("/") and a not in as_written and any(w.endswith(a) and w != a for w in ends)) for v in filled(a, given)]
    for some in (whole, args) if expand else ():
        for w in [w for w in some if "{" in w and not re.search(r"\s", w)]:
            try:
                some += expand(w)
            except Exception:                                # too many to work out: it is judged as it is written
                pass
    globs = {f for a in args + [p for w in unknown for p in [w] + [x for x in WORDS.split(ADDRESS.sub("", w)) if "/" in x]] if not re.search(r"\s", a)
             for f in forms_of(a)} - ANYTHING     # a pattern of a command's, no prose
    globs |= {f for v in listed if not re.search(r"\s", v) for f in forms_of(v)}
    globs |= {f for vs in given.values() for g in vs for v in filled(g, given) if not re.search(r"\s", v) for f in forms_of(v)}       # a loop's, a variable's
    anything = re.search(r"(?:=|\sin\s(?:[^;\n]*\s)?)\*(?=[\s;&|)]|$)", bare)
    if not anything:
        globs.discard("*")                                   # what a $(...) gave a variable, and no pattern anybody wrote
    started = set(folders)
    words = dict.fromkeys(args + [part for w in whole for x in [w] + WORDS.split(w) for part in (x, x.strip("[]{}")) if part])
    forms = list(dict.fromkeys(f for w in words for f in forms_of(w)))
    if any(form.strip("/.") for form in forms):          # a folder it goes to: tar -C there, git -C there, pushd there: the rest is read from there too
        climbs = any(".." in form for form in forms)
        to = {v for w in GOES_TO.findall(bare) for v in filled(w, given)}
        gone = re.findall(r"\bcd\s+([^\s;&|()<>]+)", bare)                       # a cd's own folder is among `folders`: it is not gone to twice
        gone = {w for w in gone if len(re.findall(r"(?<![^\s;&|()<>])%s(?![^\s;&|()<>])" % re.escape(w), bare)) == gone.count(w) and
                os.path.normpath(os.path.join(folders[0], w)) in folders}
        bases = [p for p in dict.fromkeys(os.path.normpath(os.path.join(f, form)) for form0 in to if form0 not in gone and form0.strip("/") and "\0" not in form0 for f in folders for form in [re.sub(PWDS, lambda m: f, form0)])
                 if Disk.isdir(p) and (climbs or reach.held_below(Disk.realpath(p)))]          # from any other nothing is reached
        if len(bases) > BASES:
            raise TooWide("it names over %d folders" % BASES)
        begun = dict.fromkeys(re.split(r"[$*?\[{]", part)[0] for whole_ in loose for part in re.split(r"[=:,@]", ADDRESS.sub("", whole_))
                              if re.search(r"[$*?\[{]", part) and "/" in re.split(r"[$*?\[{]", part)[0])
        named = [os.path.join(f, w.rpartition("/")[0] or "/") for w in begun for f in folders if may_be(reach, os.path.join(f, w))]
        printed_out = [os.path.join(f, w) for m in re.finditer(r"(?:^|\n)\((?:find|fd|realpath|readlink|dirname)\s([^\n]*)\)|\b(?:find|fd|realpath|readlink)\s([^;&\n|]*)\|[^;&\n]*?\b(?:xargs|while|parallel)\b", bare)
                  for w in (m.group(1) or m.group(2) or "").split() if not w.startswith("-") for f in folders]          # a list of paths, for something else to open
        for p in printed_out + (bases + folders[1:] + named if loose else []):           # a variable's value, or a part of it, may be all that is missing
            what = not under(os.path.normpath(p), folders[0]) and Disk.isdir(p) and reach.held_below(Disk.realpath(p))
            if what:
                return ("%s holds %s, and this command also names what only the shell can tell (%s), which may lead there: write each path "
                        "out, or start from a folder that holds nothing of the kind" % (os.path.normpath(p), what, loose[0] if loose else "what it prints"))
        lost = next((c for c in getattr(scan, "commands", None) or [] if not c.cwd and not only_looks(c.name, c.args)), None)
        for p in bases if lost else []:                          # after a bare cd, a pushd: where it runs, the scanner cannot say
            what = not under(p, folders[0]) and reach.held_below(Disk.realpath(p))
            if what:
                return "%s runs in a folder this command does not say, which may be %s, and that holds %s" % (lost.name, p, what)
        folders = list(dict.fromkeys(folders + bases))
    ran, where = [c for c in getattr(scan, "commands", None) or [] if c.name not in ("cd", "pushd")], {}
    for c in ran:                                            # a pattern is filled in where its own command runs
        for a in c.args:
            for f in forms_of(a):
                where.setdefault(f, set()).add(c.cwd)
    all_in, places = {c.cwd for c in ran}, Places(reach)
    for form in forms:
        wild = any(c in form for c in "*?[")
        there = where.get(form) or all_in
        for folder in (folders if not wild or not there or None in there or len(folders) > len(started | all_in) else sorted(there)) if not wild or form in globs else []:
            said = re.sub(PWDS, lambda m: glob.escape(folder) if wild else folder, form) if "$" in form else form
            try:
                why = glob_refusal(reach, form, pattern_from(folder, said)) if wild else places.refusal(folder, said)
            except (OSError, ValueError, re.error):          # no path at all
                continue
            if why:
                return why
    walks = [c for c in getattr(scan, "commands", None) or [] if c.name in ("find", "tree")]
    shallow = bool(walks) and all(only_looks(c.name, c.args) for c in walks)
    for a in getattr(scan, "accesses", None) or []:
        if "*" in a.path and a.note.startswith("inline code") and re.search(
                r"Path\([^()]*\)\s*\.\s*r?glob\(\s*[rfb]*['\"]" + re.escape(os.path.relpath(a.path, folders[0])), text):
            continue                                         # read from that Path, below
        git = a.note.startswith("git ")       # a commit in a repository that holds one goes into none; the rest is down_refusal's
        if any(c in a.path for c in "*?[") and a.path not in ANYTHING:                  # a redirection's, that the shell opens where one name fits
            why = glob_refusal(reach, a.path, pattern_from(next((f for f in folders if a.path.startswith(f + "/")), "/"), a.path))
            if why:
                return why
        git = git or a.note == "tar source" or shallow and (a.note.startswith("find walks") or a.operation == "search" and "tree" in [c.name for c in walks])
        why = path_refusal(reach, a.path, not git and (a.recursive or a.operation in ("search", "delete")))
        if why:
            return why
    why = down_refusal(reach, scan, commands, {k: [v for v in some if anything or v != "*"] for k, some in given.items()}, folders)
    if why:
        return why
    for m in WALKED.finditer(re.sub(r"(['\"])~(?=/|['\"])", lambda m: m.group(1) + home, text)):
        top = next((g for g in m.groups()[1::2] if g), ".")
        for folder in folders:
            why = path_refusal(reach, os.path.join(folder, top), True)
            if why:
                return why
    bare = printed(bare, "$_")
    filled_too = any(given.values())
    for said in [bare] + in_turn(bare, given):
        why = next((r for v in ports_out(said, expand) for r in [port_refusal(reach, v)] if r), None) if reach.ports else None
        for part in re.split(r"[;&|\n()]+", said) if not why and not (filled_too and said is bare) else []:       # with its variables filled in, where it says them
            if "tmux" not in part:
                continue
            words = part.split()
            at = next((n for n, w in enumerate(words) if os.path.basename(w) == "tmux"), None)
            fills = set(FILLS_IN.findall(part)) | {"{}"} if at and re.search(r"\b(?:xargs|parallel)\b", part) else None
            why = why or at is not None and session_refusal(reach, words[at + 1:], fills)
        if why:
            return why
    return None


def only_looks(name, args):
    """Whether a command, given a folder, leaves what is in it alone."""
    if name == "find" and "-maxdepth" in args[:-1] and not any(a.startswith(("-exec", "-ok", "-delete")) for a in args):
        return args[args.index("-maxdepth") + 1] in ("0", "1")
    if name == "tree":
        return "-L" in args[:-1] and args[args.index("-L") + 1] == "1"
    if name in OPENS_FILES:                                  # each opens the files it is given, and says of a folder that it is one
        return not any(re.fullmatch(r"-[a-zA-Z]*[rR][a-zA-Z]*|--(?:dereference-)?recursive|--directories=recurse|recurse", a) for a in args) or name not in (
            "grep", "egrep", "fgrep", "zgrep", "diff")
    if name in ("chmod", "chown", "chgrp"):
        return not any(re.fullmatch(r"-\w*R\w*|--recursive", a) for a in args)
    return name in GOES_DOWN_NOT and not (name in ("ls", "dir") and any(re.fullmatch(r"-\w*R\w*|--recursive", a) for a in args))


def down_refusal(reach, scan, bare, given, folders):
    """Why a folder that holds a closed path is given to a command that goes down into it, or None."""
    asked = [(c.name, c.args, [c.cwd]) for c in getattr(scan, "commands", None) or [] if c.cwd]
    for part in re.split(r"[;&|\n()]+", bare):              # with a variable in it, as its values: the scanner leaves those out
        words = [re.sub(PWDS, ".", w) for w in part.split()]
        said = set(words) - {v for w in words if "$" in w for v in filled(w, given)}
        while words and words[0] in ("do", "then", "else", "!", "{", "time", "sudo", "exec", "command", "env", "nohup"):
            words = words[1:]
        if words and "$" in part and "=" not in words[0]:
            asked.append((os.path.basename(words[0]), [v + "/." if v in ANYTHING and v not in said else v for w in words[1:] for v in filled(w, given)],
                          folders))
    filled_in = {name for name, _, there in asked if there is folders}
    asked = [a for a in asked if a[2] is folders or a[0] not in PUTS or a[0] not in filled_in]       # the scanner's lacks the word with the variable
    for name, args, bases in asked:
        if name in FIRST or name in ("xargs", "timeout"):        # what it begins is a command of its own here
            continue
        args = here_only(name, args)
        ends = next((n for n, a in enumerate(args) if name == "find" and a in ("-exec", "-execdir", "-ok", "-okdir")), len(args))
        args = [a for a in args[:ends] if name not in PUTS or a not in (";", "+")]
        args, bases = from_there(args, bases)
        if name in ("fd", "fdfind") and "." in args and len([a for a in args if not a.startswith("-")]) > 1:
            args = [a for a in args if a != "."]             # its pattern, when a folder is named too
        if name == "git" and not {"grep", "archive", "clean", "rm", "stash", "--no-index"} & set(args):       # its own files, and no others
            continue
        if name == "git" and {"clean", "rm", "stash"} & set(args):
            verb = next(n for n, a in enumerate(args) if a in ("clean", "rm", "stash"))
            if args[verb] == "stash" and set(args[verb + 1:verb + 2]) & {"drop", "show", "pop", "list", "apply", "branch", "clear"}:
                continue
            named = [a for a in args[verb + 1:] if not a.startswith("-") and a != "push"]
            args = named or ["."]
        if name == "git" and {"grep", "archive"} & set(args):       # the whole of where it runs, or what is named after --
            args = args[args.index("--") + 1:] if "--" in args[:-1] else args + ["."]
        elif only_looks(name, args):
            continue
        elif name in PUTS and args[:-1] and args[0] == "-t":         # cp -t there a b
            args = args[2:] + [os.path.join(args[1], os.path.basename(a) or ".") for a in args[2:] if not a.startswith("-")]
        elif name in PUTS and len([a for a in args if not a.startswith("-")]) > 1 and not any(re.match(r"-\w*t|--target|--delete", a) for a in args):
            *some, to = [a for a in args if not a.startswith("-")]        # what lands on something closed goes into it
            args = [a for a in args if a != to] + [os.path.join(to, os.path.basename(a) or ".") for a in some]
        elif name in CONTAINERS:                             # -v folder:there, --mount type=bind,src=folder
            args = args + [x for a in args for x in re.split(r"[:,=]", a) if x.startswith(("/", ".", "~"))]
        follows = name in FOLLOWS and any(re.fullmatch(FOLLOWS[name], a) for a in args[:1 if name == "tar" else None])
        if follows and name in ("grep", "rg") and not any(Disk.exists(os.path.join(b, a)) for a in args for b in bases):
            args = args + ["."]                              # none named: where it runs
        for form in (f for a in args for f in forms_of(a) if f.strip("/") and f not in ANYTHING and "\0" not in f):
            for base in bases:
                wild = any(c in form for c in "*?[")
                for got in on_disk(form, pattern_from(base, form)) if wild else [os.path.join(base, form)]:
                    why = Disk.isdir(got) and (path_refusal(reach, got, True) or follows and link_below(reach, got))
                    if why:
                        return why
    return None


def here_only(name, args):
    """A command's words without those that are a container's or another machine's: docker exec web ls /srv, ssh h ls /srv."""
    if name == "ssh":
        return [] if elsewhere(" ".join([name] + args)) else args
    if name not in CONTAINERS + ("kubectl", "docker-compose"):
        return args
    if {"cp"} & set(args[:3]):
        return [a for a in args if not re.match(r"[\w./-]*\w:", a)]
    if not {"exec", "run"} & set(args) or name == "bwrap":
        return args
    glued = [a for a in args if re.match(r"-v.|--(?:volume|mount|env-file)=", a)]
    return glued + [b for a, b in zip(args, args[1:]) if a in ("-v", "--volume", "--mount", "--env-file")]          # what it is given of this one's


def from_there(args, bases):
    """A command's words without the folder it goes to, and that folder: tar -C there ., make -C there, pytest --rootdir=there."""
    out, n, to = [], 0, None
    while n < len(args):
        a = args[n]
        m = re.fullmatch(r"(-C|--(?:directory|prefix|rootdir|work-tree|cwd|project))(?:=(.*))?", a)
        if m and (m.group(2) or n + 1 < len(args)):
            got = m.group(2) or args[n + 1]
            to = got if m.group(1) in ("-C", "--directory", "--cwd") else to
            n += 1 if m.group(2) else 2
            continue
        out.append(a)
        n += 1
    return out, [os.path.join(b, to) for b in bases] if to else bases


def one_each(given):
    """The variables with one value each, every value in turn: for what is judged by a whole command, a port or a session."""
    most = max([len(v) for v in given.values()] or [0])
    if most > FILLED:
        raise TooWide("a variable takes over %d values" % FILLED)
    return [{k: v[min(n, len(v) - 1)] for k, v in given.items() if v} for n in range(most)]


def in_turn(text, given):
    """A text with its variables filled in, once for each value: whole the first time, then each line for the values it says itself."""
    out = [[]]
    for line in text.split("\n"):
        used, more = {}, line
        while more:                                          # a value may say another variable
            more = [n for n in dict.fromkeys(a or b for a, b in VARIABLE.findall(more)) if n in given and n not in used]
            used.update((n, given[n]) for n in more)
            more = " ".join(v for n in more for v in given[n])
        words, values = line.split(), list({tuple(c.items()): c for c in one_each(used)}.values())          # two hundred loops over a and b: two values, not four hundred
        said = [" ".join(filled(w, {k: [v] for k, v in chosen.items()})[0] if "$" in w else w for w in words) for chosen in values] or [" ".join(words)]
        for n, one in enumerate(dict.fromkeys(said)):
            if n == len(out):
                out.append([])
            out[n].append(one)
    return ["\n".join(lines) for lines in out]


def session_refusal(reach, args, fills=None):
    """A target (-t, or the source -s, alone, glued or in a cluster) that tmux would find another factory's session by: it takes a
    name's beginning, and a pattern, for the name. fills: what xargs puts its own words for, where it runs this."""
    for n, a in enumerate(args):
        if not a.startswith("-") or a.startswith("--"):
            continue
        for i in (i for i, c in enumerate(a) if c in "ts" and re.fullmatch(r"-[A-Za-z]*", a[:i])):
            name = (a[i + 1:] or (args[n + 1] if n + 1 < len(args) else "")).lstrip("=").split(":")[0]
            if fills is not None and reach.sessions and (not name or any(f in name for f in fills)):
                return "what xargs fills in may be another factory's session: name it"
            if not name or name in ("$TMUX_PANE", "${TMUX_PANE}"):       # its own
                continue
            if UNKNOWN.search(name) and reach.sessions and not (reach.own_prefix and name.startswith(reach.own_prefix)):
                return "%s is a session only the shell can tell, which may be another factory's: name it" % name
            longer = [p for _, p, _ in reach.sessions if p.startswith(reach.own_prefix)]      # toyworks-two- beside toyworks-
            if reach.own_prefix and name.startswith(reach.own_prefix) and not any(name.startswith(p) for p in longer):
                continue
            if re.fullmatch(r"[%$@]\d+", name) and reach.sessions:
                return "%s is a pane, a window or a session by its number, which may be another factory's: name the session" % name
            for slug, prefix, names in reach.sessions:
                if any(t.startswith(name) or fnmatch.fnmatchcase(t, name + "*") for t in names) or (
                        prefix and name.startswith(prefix)):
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
        return text_refusal(reach, inp["command"], [cwd], home, scan, expand)
    raw = inp.get(TOOL_PATHS[tool])
    raw = raw if isinstance(raw, str) and raw else "."
    if raw == "~" or raw.startswith("~/"):
        raw = home + raw[1:]
    base = os.path.join(cwd, raw)
    if tool != "Glob":
        return path_refusal(reach, base, recursive=tool == "Grep" and Disk.isdir(base))
    pattern = inp.get("pattern") if isinstance(inp.get("pattern"), str) else ""
    some = [pattern]
    while any("{" in p for p in some) and len(some) <= FILLED:       # {a,b}, each as a pattern of its own
        now = [p[:m.start()] + w + p[m.end():] for p in some for m in [re.search(r"\{([^{}]*)\}", p)] if m for w in m.group(1).split(",")] + [
            p for p in some if not re.search(r"\{[^{}]*\}", p)]
        if now == some:
            break
        some = now
    return next((why for p in some for why in [glob_tool(reach, base, p)] if why), None)


def glob_tool(reach, base, pattern):
    """The same, for one pattern of the Glob tool."""
    fixed = []
    for part in pattern.split("/"):
        if any(c in part for c in "*?[{"):
            break
        fixed.append(part)
    start = os.path.join(base, "/".join(fixed) or ("/" if pattern.startswith("/") else ""))
    if "**" not in pattern and "{" not in pattern:           # it goes no further down than it says
        try:
            return path_refusal(reach, start) or glob_refusal(reach, pattern, pattern_from(base, pattern))
        except TooWide as problem:
            return "what it names cannot all be judged: %s" % problem
    first = re.sub(r"\{[^{}]*\}", "*", pattern).split("**")[0].rstrip("/")
    try:                                                     # a link that a name before the ** is leads out of `start`
        return path_refusal(reach, start, recursive=True) or any(c in first for c in "*?[") and next(
            (why for got in on_disk(pattern, pattern_from(base, first)) for why in [path_refusal(reach, got, True)] if why), None) or None
    except TooWide as problem:
        return "what it names cannot all be judged: %s" % problem
