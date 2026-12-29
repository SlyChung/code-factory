"""citations.py -- `factory check citations [--json]` (v16.2, K4): the vault's citations in every crew repository.

A repository cites the vault to say where a behaviour is specified. A citation by path or by section number breaks when
the vault moves or renumbers a page, and finding them by hand has cost per-repository chores twice. The one accepted
form is a note name and a block ID, `[[Page#^block]]`, which survives every move (method/spec-system.md).

What is read: the names `git ls-files` gives for each crew repository (bin/fleetkit.crew_repositories: never the vault),
and those files' text, each at most MAX_BYTES, a regular file inside its repository (a link is never followed, in or
out); a file git does not track is never read. The vault's note titles and block IDs, through the vault check's reader
(bin/fleetcheck.py). Nothing is written.

Each finding, `<repository>/<file>:<line>: <rule>: <what>`:
  citation.path     a path into the vault: the vault's own folder, or a vault folder's path to a .md
                    (Specs/, Decisions/, Questions/, Board/Goals/, Board/Tasks/, Conformance/), that is no tracked file
                    of the repository itself
  citation.section  a section number (`§3`), or a link to a heading (`[[Page#Heading]]`) in place of a block
  citation.missing  a `[[Page#^block]]` whose page or block the vault does not have; in prose (.md, .txt, .rst), a
                    `[[Page]]` whose page it does not have. In code, a `[[...]]` with no `#` is not read as a citation
A bare `[[Page]]` that exists is accepted: it names a page, which a move keeps.

Findings never fail (v15.2): exit 0 with or without them, 2 when the settings cannot be read or the usage is wrong. The
inspector runs it with its readings; the monitor's Health shows the count. Standard library only.
"""
import json
import os
import re
import stat
import subprocess
import sys

BIN = os.path.dirname(os.path.realpath(__file__))
if BIN not in sys.path:
    sys.path.insert(0, BIN)

MAX_BYTES = 1024 * 1024
PROSE = (".md", ".markdown", ".txt", ".rst")
VAULT_TOPS = ("Specs", "Decisions", "Questions", "Board/Goals", "Board/Tasks", "Conformance")
WIKILINK_RE = re.compile(r"\[\[([^\[\]\n]+?)\]\]")
SECTION_RE = re.compile(r"§\s*\d")
TOP_PATH_RE = re.compile(r"(?<![\w.-])((?:[\w.~-]+/)*?(?:%s)/[^\n`\"'()\[\]<>|*]*?\.md)(?![\w])"
                         % "|".join(re.escape(t) for t in VAULT_TOPS))
USAGE = "usage: factory check citations [--json]"


def shown(text):
    import fleetcheck
    return fleetcheck.shown(text)


def tracked(repo):
    """-> the repository's tracked files, by `git ls-files -z`; [] when git cannot say."""
    try:
        r = subprocess.run(["git", "-C", repo, "ls-files", "-z"], capture_output=True, timeout=60,
                           env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode != 0:
        return []
    return [p.decode("utf-8", "replace") for p in r.stdout.split(b"\0") if p]


def read_text(repo, rel):
    """A tracked file's text, or None: a regular file inside repo (no link followed), at most MAX_BYTES, not binary."""
    path = os.path.join(repo, rel)
    real = os.path.realpath(path)
    if not real.startswith(os.path.realpath(repo) + os.sep):
        return None
    fd = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_BYTES:
            return None
        data = os.read(fd, MAX_BYTES)
    except OSError:
        return None
    finally:
        if fd is not None:
            os.close(fd)
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", "replace")


class Citations:
    def __init__(self, config):
        import fleetcheck
        import fleetkit
        self.config = config
        self.vault = os.path.realpath(config.vault_dir)
        self.check = fleetcheck.Check(config)
        self.check.read()
        self.repos = [repo for repo, _ in fleetkit.crew_repositories(config)]
        self.findings, self.good = [], 0
        self.vault_names = {self.vault}
        rel = os.path.relpath(self.vault, config.root)
        if not rel.startswith(".."):
            self.vault_names.add(rel.replace(os.sep, "/"))

    def find(self, where, line, rule, found):
        self.findings.append({"path": where, "line": line, "rule": rule, "found": shown(found)})

    def run(self):
        import spaces
        for repo in self.repos:
            files = tracked(repo)
            own = set(files)
            name = spaces.name_of(self.config, repo)
            for rel in files:
                text = read_text(repo, rel)
                if text is not None:
                    self.read_file("%s/%s" % (name, rel), text, own, rel.lower().endswith(PROSE))
        return self.findings

    def into_vault(self, line):
        """The vault paths a line names: anything below the vault's absolute path; below its folder's name inside the
        project (`vault/`), a vault folder or a .md only, so another tool's `vault/` is not read as the factory's."""
        out = []
        for v in self.vault_names:
            for m in re.finditer(r"(?<![\w.-])%s/(?:[^\n`\"'()\[\]<>|*]*?\.md(?![\w])|[^\s`\"'()\[\]<>|]+)"
                                 % re.escape(v), line):
                p = m.group(0)
                if v == self.vault or p.endswith(".md") or p[len(v) + 1:].startswith(tuple(t + "/" for t in VAULT_TOPS)):
                    out.append(p)
        return out

    def read_file(self, where, text, own, prose):
        for n, line in enumerate(text.split("\n"), 1):
            named = self.into_vault(line) + [m.group(1) for m in TOP_PATH_RE.finditer(line) if m.group(1) not in own]
            paths = []
            for p in sorted(set(named), key=len, reverse=True):     # one path once: its longest reading
                if not any(p in q for q in paths):
                    paths.append(p)
            paths.sort(key=line.find)
            for p in paths:
                self.find(where, n, "citation.path", "%s is a path into the vault: cite [[Page#^block]], which a move "
                          "keeps" % p)
            if SECTION_RE.search(line):
                self.find(where, n, "citation.section", "%s: a section number breaks when the page changes; cite "
                          "[[Page#^block]]" % SECTION_RE.search(line).group(0))
            for m in WIKILINK_RE.finditer(line):
                self.link(where, n, m.group(1), prose)

    def link(self, where, n, inner, prose):
        target = inner.split("|", 1)[0].strip()
        page, hashed, frag = target.partition("#")
        page, frag = page.strip(), frag.strip()
        if not hashed and not prose:
            return                             # a[[i]] in code: not a citation
        rel = self.check.resolve(page) if page else None
        if hashed and not frag.startswith("^"):
            self.find(where, n, "citation.section", "[[%s]] links a heading: cite the section's block, [[%s#^...]]"
                      % (target, page))
            return
        if rel is None:
            self.find(where, n, "citation.missing", "[[%s]]: the vault has no page %s" % (target, page))
        elif frag and frag[1:] not in self.check.notes[rel].blocks:
            self.find(where, n, "citation.missing", "[[%s]]: %s has no block %s" % (target, page, frag))
        elif frag:
            self.good += 1


def check(config):
    """-> (findings, {repositories, good}): every crew repository's citations of the vault."""
    c = Citations(config)
    findings = c.run()
    return findings, {"repositories": len(c.repos), "good": c.good}


def count(config):
    """The number of findings (the monitor's Health)."""
    return len(check(config)[0])


def main(argv, out=sys.stdout, err=sys.stderr):
    """`factory check citations [--json]` -> 0 (findings never fail), 2 refused (settings, usage)."""
    import factory_config
    if argv[:1] != ["citations"] or any(a != "--json" for a in argv[1:]):
        print(USAGE, file=err)
        return 2
    try:
        config = factory_config.load()
    except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
        print("factory check citations: cannot read the factory's settings: %s" % problem, file=err)
        return 2
    findings, stats = check(config)
    if "--json" in argv:
        json.dump(dict(stats, findings=findings), out, indent=1, ensure_ascii=False)
        out.write("\n")
        return 0
    for f in findings:
        out.write("%(path)s:%(line)d: %(rule)s (a finding): %(found)s\n" % f)
    out.write("%d citation%s by block in %d repositor%s, %s\n" % (
        stats["good"], "" if stats["good"] == 1 else "s", stats["repositories"], "y" if stats["repositories"] == 1 else "ies",
        "%d finding%s" % (len(findings), "" if len(findings) == 1 else "s") if findings else "no finding"))
    return 0
