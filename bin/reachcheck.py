"""reachcheck.py -- `factory check reach` (v2.0.0, part 6, K2): whether anything of a room's leads to what is out of reach, a path
[reach] closed names or another factory of this machine (hooks/reach.py). Read-only. Standard library only.

The fence holds what an agent types. What a room's own files do when they run it cannot see, so they are read here:

  its folder       each link in it, and each file that runs or that a program is set up by, for a closed path in its text; so in
                   each order's own copy of a space of its
  its environment  each link in it, what puts a folder on its path (.pth, .egg-link, direct_url.json, an editable install's
                   finder), its settings, what it runs when it is entered, and the scripts of its bin/
  its tests        each space's test command, from the space's folder and from a copy's; and where the kit pushes what is merged
  its programs     its agent's settings and MCP servers (they are in its folder), and the owner's cron lines that name the room

-> (what leads there, what cannot be proved). The second list is never empty: a program can work a path out as it runs.
"""
import json
import os
import re
import shlex
import subprocess
import sys

BIN = os.path.dirname(os.path.realpath(__file__))
for _p in (BIN, os.path.join(os.path.dirname(BIN), "hooks"), os.path.join(os.path.dirname(BIN), "hooks", "write_fence")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import bash_scan  # noqa: E402
import order_copies  # noqa: E402
import reach as reaching  # noqa: E402

WALK = 400000                            # files looked at in one folder
BIG = 1024 * 1024                        # bytes of a file read
RUNS = (".py", ".pyi", ".pyx", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".rb", ".pl", ".go", ".rs",
        ".c", ".h", ".cc", ".cpp", ".hpp", ".java", ".kt", ".sql", ".toml", ".cfg", ".ini", ".conf", ".json", ".yml", ".yaml",
        ".xml", ".mk", ".cmake", ".gradle", ".service", ".timer", ".cron", ".properties", ".pth", ".egg-link", ".lua", ".r", ".jl",
        ".ipynb", ".php", ".tf", ".html", ".htm", ".vue", ".svelte", ".css", ".csh", ".fish", ".ksh", ".ps1", ".bat", ".cmd", ".scala",
        ".swift", ".cs", ".fs", ".m", ".mm", ".dart", ".ex", ".exs", ".erl", ".hs", ".clj", ".groovy", ".nix", ".awk", ".sed", ".proto",
        ".graphql", ".hcl", ".j2", ".tmpl", ".in")
NAMED = ("makefile", "gnumakefile", "dockerfile", "justfile", "procfile", "rakefile", "gemfile", "crontab", "tox.ini",
         "deploy_crontab.txt", ".envrc", ".npmrc", ".gitmodules", ".mcp.json")
COMPILED = (".so", ".dylib", ".dll", ".pyc", ".a", ".o", ".jar", ".class", ".wasm", ".exe")

GIT_CONFIG = re.compile(r"/\.git/(?:modules/.+/)?config$")             # a repository's own, and each of its submodules'


def walk(top, skip=()):
    """Every file and link below a folder, never through a link, git's objects and `skip` left out. -> (paths, folders nobody
    could read, whether it stopped at WALK)."""
    out, blind = [], []
    for d, dirs, files in os.walk(top, onerror=lambda e: blind.append(e.filename or top)):
        links = [n for n in dirs if os.path.islink(os.path.join(d, n))]
        dirs[:] = sorted(n for n in dirs if n not in links and n != "__pycache__" and os.path.join(d, n) not in skip and not (
            "/.git/" in d + "/" and n in ("objects", "lfs", "logs")))
        out += [p for p in (os.path.join(d, n) for n in links + files) if p not in skip or os.path.islink(p)]
        if len(out) > WALK:
            return out[:WALK], blind, True
    return out, blind, False


def leads(found, path, top):
    """What a link in the folder `top` leads to, or None: what holds its end, or what lies below that, where it is no part of `top`."""
    if not os.path.islink(path):
        return None
    at = os.path.realpath(path)
    return found.holding(at) or (None if reaching.under(at, os.path.realpath(top)) else found.held_below(at))


def names(found, text):
    """[(line, the closed path, what it is)] a text names."""
    out = []
    for closed, what in found.paths:
        for at in reaching.mentions(text, closed):
            end = re.match(r"[^\s'\":;,)]*", text[at:]).group(0)
            if not found.free(end, closed):
                out.append((text.count("\n", 0, at) + 1, closed, what))
    return sorted(set(out))


def runs(path):
    """Whether a file is one a program is, or is set up by."""
    name = os.path.basename(path).lower()
    if name.endswith(RUNS) or name in NAMED or name.startswith(("dockerfile", "makefile", "requirements", "constraints")):
        return True
    try:
        return bool(os.stat(path).st_mode & 0o111) or "/.git/hooks/" in path or path.endswith("/.git") or bool(
            GIT_CONFIG.search(path))              # a worktree's .git is a file
    except OSError:
        return False


QUOTES = r"['\"\\]"


def at_home(text, home):
    """A text with the home folder in it as a path; $(HOME) is a Makefile's."""
    return re.sub(r"""~/|(["']?)(?:\$HOME|\$\{HOME\}|\$\(HOME\))\1/""", lambda m: home + "/", text)


def without_denied(text):
    """A settings file of Claude Code's without the paths its permissions.deny keeps an agent out of; its lines stay where they are."""
    try:
        denied = json.loads(text)["permissions"]["deny"]
    except (ValueError, KeyError, TypeError):
        return text
    for said in denied if isinstance(denied, list) else []:
        text = text.replace(json.dumps(said), '""').replace(json.dumps(said, ensure_ascii=False), '""')
    return text


class Seen:
    def __init__(self, found, home):
        self.found, self.home, self.leads, self.blind, self.compiled = found, home, [], [], 0
        self.own = []                                 # the folders that are looked at

    def beyond(self, where, path, to):
        """A folder outside those looked at that something of a room's leads to: nobody has looked there."""
        to = os.path.realpath(to)
        if os.path.isdir(to) and not any(reaching.under(to, o) for o in self.own):
            self.blind.append("%s: %s leads to %s, which is outside it: nothing in there is looked at" % (where, path, to))

    def borrows(self, where, path):
        """The folders a repository reads another's objects in, each from its own objects folder where it is written short."""
        try:
            with open(path, encoding="utf-8", errors="surrogateescape") as h:
                lines = h.read().splitlines()
        except FileNotFoundError:
            return
        except OSError as problem:
            self.blind.append("%s: %s cannot be read (%s)" % (where, path, problem.strerror))
            return
        for line in lines:
            to = os.path.join(os.path.dirname(os.path.dirname(path)), line.strip().strip('"'))
            what = line.strip() and not line.startswith("#") and (self.found.holding(os.path.normpath(to)) or self.found.holding(os.path.realpath(to)))
            if what:
                self.leads.append("%s: %s reads the objects of a repository in %s" % (where, path, what))
            elif line.strip() and not line.startswith("#"):
                self.beyond(where, path, to)

    def page(self, where, path, seen=()):
        """What a page of an agent's loads into its session with no tool asked for: each @path in it, and in those pages, five deep."""
        import importline
        try:
            with open(path, encoding="utf-8", errors="replace") as h:
                lines = h.read(BIG).splitlines()
        except OSError:                                  # it loads nothing then, or `text` says so
            return
        for said in importline.imports(lines):
            to = importline.target("@" + said.replace(" ", "\\ "), path)
            what = self.found.holding(to)
            if what:
                self.leads.append("%s: %s loads %s, in %s" % (where, path, to, what))
            elif to not in seen and len(seen) < 5 and os.path.isfile(to):
                self.page(where, to, seen + (to,))

    def text(self, where, path, top=None):
        """One file read for a closed path."""
        import never_served
        if never_served.secret_name(os.path.basename(path)):
            self.blind.append("%s: %s is not opened: it may hold a secret" % (where, path))
            return
        try:
            if not os.path.isfile(path):
                return
            if os.path.getsize(path) > BIG:
                self.blind.append("%s: %s is not read: it is over 1 MB" % (where, path))
                return
            with open(path, "rb") as h:
                raw = h.read()
        except OSError as problem:
            self.blind.append("%s: %s cannot be read (%s)" % (where, path, problem.strerror))
            return
        if b"\0" in raw:
            self.compiled += 1
            return
        text = raw.decode("utf-8", "replace")
        if re.search(r"/\.claude/settings[\w.-]*\.json$", path):
            text = without_denied(text)
        text = at_home(text, self.home)
        for line in text.splitlines() if path.endswith((".pth", ".egg-link")) else []:
            if line.strip() and not line.startswith(("import ", "import\t", "#")):
                self.beyond(where, path, os.path.join(os.path.dirname(path), line.strip()))
        for port, whose in self.found.ports.items():
            for m in re.finditer(r":%d(?!\d)" % port, text):
                host = re.search(r"(?:[\w.-]{1,200}|\[[0-9a-fA-F:.]{1,60}\])$", text[max(0, m.start() - 200):m.start()])
                if host and not host.group(0).isdigit() and reaching.is_here(host.group(0)):        # s[0:9000] calls nobody
                    self.leads.append("%s: %s:%d calls port %d, %s" % (where, path, text.count("\n", 0, m.start()) + 1, port, whose))
        bases, d = [], os.path.dirname(path)
        while top and reaching.under(d, top):               # a relative one: from the file's folder, or one it may be run from
            bases.append(d)
            d = os.path.dirname(d)
        self.words(where, path, text, bases, self.found, str)
        plainly = reaching.Plainly(self.found)
        said = plainly.text(text)
        if said != text:                                    # a closed folder's odd name in it, my store, s[1]: once more, as one word
            self.words(where, path, said, [plainly.path(b) for b in bases], plainly.reach, plainly.back)

    def words(self, where, path, text, bases, found, back):
        """The closed paths a file's text names, whole or from one of `bases`."""
        for line, closed, what in names(found, text):
            self.add(self.leads, back("%s: %s:%d names %s, %s" % (where, path, line, closed, what)))
        for m in re.finditer(r"(?:\.\.?/)*\.\.(?:/[\w.\- ]+)*", text) if bases else []:
            words = dict.fromkeys((m.group(0), m.group(0).split(" ")[0]))
            said = text[max(0, m.start() - 300):m.start()]              # what stands before it, written out too: /srv/toys/../old, a/../../old
            whole = [f.group(1) for f in (re.search(r"(?:^|[^\w.$})~/-])(/?(?:[\w-][\w.-]*/)+)$", said), re.search(r"(?:^|[^\w.$})~/-])(/[\w./ -]*/)$", said)) if f]
            if whole:
                words = dict.fromkeys([p + w for p in whole for w in words] + (list(words) if " " in whole[-1] else []))
            got = [(b, w, g) for b in bases for w in words for g in [found.holding(os.path.normpath(os.path.join(b, w)))] if g][:1]
            for b, word, what in got:
                at = "%s: %s:%d" % (where, path, text.count("\n", 0, m.start()) + 1)
                if b == bases[0]:
                    self.add(self.leads, back("%s leads to %s, by %s" % (at, what, word)))
                else:                                  # an import of its own room's, as often as not
                    self.add(self.blind, back("%s would lead to %s, by %s, were it run from %s" % (at, what, word, b)))

    @staticmethod
    def add(lines, line):
        if line not in lines:
            lines.append(line)

    def folder(self, where, top, wanted):
        """A folder's links, and the files `wanted` picks; what is closed in it is not opened."""
        paths, blind, more = walk(top, {p for p, _ in self.found.paths if reaching.under(p, top)})
        self.compiled = unread = 0
        for path in paths:
            if GIT_CONFIG.search(path):              # git's objects are not walked: whose others it reads is
                borrowed = os.path.join(os.path.dirname(path), "objects", "info", "alternates")
                self.borrows(where, borrowed)
            if os.path.islink(path):
                what = leads(self.found, path, top)
                if what:
                    self.leads.append("%s: the link %s leads to %s, %s %s" % (
                        where, path, os.path.realpath(path), "in" if self.found.holding(os.path.realpath(path)) else "which holds", what))
                    continue
                self.beyond(where, path, path)
            if os.path.basename(path) in ("CLAUDE.md", "CLAUDE.local.md") or "/.claude/" in path and path.endswith(".md"):
                self.page(where, path)
            if path.lower().endswith(COMPILED):
                self.compiled += 1
            elif wanted(path):
                self.text(where, path, top)
            elif not os.path.islink(path) and "/.git/" not in path:
                unread += 1
        self.blind += ["%s: the folder %s cannot be read" % (where, b) for b in blind]
        if more:
            self.blind.append("%s: %s holds over %d files: the rest are not looked at" % (where, top, WALK))
        if unread:
            self.blind.append("%s: %d other files in %s (text, tables, pictures, libraries) are not read" % (where, unread, top))
        if self.compiled:
            self.blind.append("%s: %d compiled files in %s are not read" % (where, self.compiled, top))


def of_environment(prefix):
    """What in an environment is read: what puts a folder on its path, its settings and its scripts."""
    def wanted(path):
        name, folder = os.path.basename(path), os.path.dirname(path)
        return name.endswith((".pth", ".egg-link")) or name in ("direct_url.json", "pyvenv.cfg", "sitecustomize.py", "usercustomize.py",
                                                                "state") or \
            name.startswith("__editable__") or folder == os.path.join(prefix, "bin") or folder.startswith(
                (os.path.join(prefix, "etc", "conda"), os.path.join(prefix, "etc", "pip")))
    return wanted


def cron_lines():
    """The owner's cron lines, or None: they cannot be read."""
    try:
        r = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode and "no crontab" not in r.stderr.lower():
        return None
    return [ln for ln in r.stdout.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]


def started_in(line, home):
    """(the folder, the command) of a cron line: at home, where cron starts it, or where the cd that it begins with goes."""
    folder, command = home, re.sub(r"^\s*(?:@\w+\s|(?:\S+\s+){5})", "", line)
    while True:
        m = re.match(r"""\s*cd\s+((?:'[^']*'|"[^"]*"|\\.|[^\s;&|'"\\])+)\s*(?:&&|;)\s*""", command)
        try:
            to = re.sub(r"^(?:~|\$HOME|\$\{HOME\})(?=/|$)", lambda _: home, shlex.split(m.group(1))[0]) if m else "$"
        except (ValueError, IndexError):
            to = "$"
        if "$" in to:
            return folder, command
        folder, command = os.path.normpath(os.path.join(folder, to)), command[m.end():]


def scanner(folder, home):
    """The fence's own reader of a command that runs in a folder."""
    def scan(text):
        try:
            return bash_scan.scan_command(text, folder, home)
        except bash_scan.Unparsable:
            return None
    return scan


def look(config, kit=None, home=None, cron=cron_lines):
    """-> (what leads there, what cannot be proved), each a list of lines."""
    import fleetagent
    kit = kit or os.path.dirname(BIN)
    home = home or os.path.expanduser("~")
    seen = Seen(reaching.of(config, kit), home)
    rooms = [s for s, a in config.agents.items() if a["type"] == "room"]
    lines = cron()
    if lines is None:
        seen.blind.append("the owner's cron lines cannot be read")
    seen.own = [os.path.realpath(config.at_root(d)) for s in rooms for d in [config.agents[s]["dir"]] + config.agents[s]["also_dirs"]]
    copies = {s: [] for s in rooms}                       # each order's own copy, where its work and its tests are
    for name, s in config.spaces.items():
        top = os.path.join(order_copies.top(config), name)
        copies.setdefault(s["room"], []).extend(sorted(e.path for e in os.scandir(top) if e.is_dir(follow_symlinks=False)) if os.path.isdir(top) else [])
    seen.own += [c for some in copies.values() for c in some]
    done = set()
    for stem in rooms:
        a = config.agents[stem]
        tops = [os.path.realpath(config.at_root(d)) for d in [a["dir"]] + a["also_dirs"]]
        for top in [t for t in tops if os.path.isdir(t)]:
            seen.folder("the room %s" % stem, top, runs)
        for top in copies[stem]:
            seen.folder("the room %s" % stem, top, runs)
        env = config.env_name(stem)
        if env and env not in done:
            done.add(env)
            prefix = a["env"] != "auto" and fleetagent.conda_folders().get(env) or os.path.join(config.at_root(config.ops["conda_envs_dir"]), env)
            where = "the environment %s" % env
            if not os.path.isdir(prefix):
                seen.blind.append("%s is not there: nothing in it is looked at (%s)" % (where, prefix))
            else:
                what = seen.found.holding(os.path.realpath(prefix))
                if what:
                    seen.leads.append("%s is in %s" % (where, what))
                seen.own.append(os.path.realpath(prefix))
                seen.folder(where, prefix, of_environment(prefix))
        plainly = reaching.Plainly(seen.found)
        for n, line in enumerate(lines or [], 1):
            whole, said = (at_home(re.sub(QUOTES, "", at), home) for at in (line, plainly.text(line)))
            theirs = names(seen.found, whole) or names(plainly.reach, said)
            named = [os.path.realpath(os.path.join(home, w)) for w in re.split(r"[\s;&|()<>=:]+", whole) if "/" in w and "\0" not in w]     # cron starts it at home
            of_it = any(re.search(re.escape(re.sub(QUOTES, "", top)) + reaching.END, whole) or any(reaching.under(p, top) for p in named) for top in tops)
            if of_it and theirs:
                seen.leads.append("the room %s: line %d of the owner's cron lines names it and %s" % (stem, n, plainly.back(theirs[0][1])))
            elif of_it and (seen.found.paths or seen.found.ports):
                folder, command = started_in(line, home)
                why = reaching.text_refusal(seen.found, command, [folder], home, scanner(folder, home), bash_scan.brace_expand)
                if why:
                    (seen.blind if reaching.UNSURE.search(why) else seen.leads).append("the room %s: line %d of the owner's cron lines: %s" % (stem, n, why))
    for name, s in config.spaces.items():
        what = s["remote"] and s["remote"].startswith("/") and (seen.found.holding(s["remote"]) or seen.found.holding(os.path.realpath(s["remote"])))
        if what:
            seen.leads.append("the space %s: what is merged is pushed to its remote %s, in %s" % (name, s["remote"], what))
        if s["test"] is None:
            seen.blind.append("the space %s has no test command: nobody can say what its tests open" % name)
            continue
        if not seen.found.paths and not seen.found.ports:
            continue
        for at in [s["dir"]] + ([os.path.join(order_copies.top(config), name, "order")] if order_copies.on(config, name) else []):      # any copy's: one is as deep as another
            why = reaching.text_refusal(seen.found, s["test"], [at], home, scanner(at, home), bash_scan.brace_expand)
            if why:                                    # one only the shell can tell is not proved to lead there
                (seen.blind if reaching.UNSURE.search(why) else seen.leads).append("the space %s: its test command: %s" % (name, why))
    seen.blind.append("a path or an address a program works out as it runs, or gets from the network, from a database or from the "
                      "environment it is started in, is on no disk to be read")
    return list(dict.fromkeys(seen.leads)), list(dict.fromkeys(seen.blind))


def main(out, err):
    import factory_config
    try:
        config = factory_config.load()
        led, blind = look(config)
    except (factory_config.ConfigError, OSError, ValueError, KeyError, TypeError) as problem:
        print("factory check reach: %s" % problem, file=err)
        return 2
    found = reaching.of(config, os.path.dirname(BIN))
    out.write("out of reach: %s\n" % ("; ".join("%s (%s)" % p for p in found.paths) or "nothing: no path is closed, and no other "
                                      "factory is on this machine"))
    for line in led:
        out.write("leads there: %s\n" % line)
    out.write("%s\ncannot be proved:\n" % ("%d lead there" % len(led) if led else "nothing found that leads there"))
    for line in blind:
        out.write("  %s\n" % line)
    return 1 if led else 0
