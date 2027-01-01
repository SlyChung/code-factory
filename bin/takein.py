#!/usr/bin/env python3
"""takein.py -- v2.0.0 (part 6, K3): a project under way taken in from an older factory's vault and board. Standard library only.

**It only reads there.** The older board and vault are read from the vault's last commit, by git's commands that write nothing, and its
conformance notes from the disk; no lock is taken and no file opened to write. Then, in the new vault:

  whole       the spec, its decisions and its glossary, with their history: the older vault's last commit becomes a parent of the new one's
  renamed     phases and goals, by today's names (hooks/names.py). A finished one stays finished, with its dates; the rest have no tasks
  a record    Board/record/before.json: every requirement of the spec, whether it is proven, by which tests and at which commit; and
              Board/Old tags.md, each older test's tag beside the requirement it proves (bin/specreqs.py)
  to sort     before.json's `pile`: each unfinished task that may be about something already built, for the planner (K4)
  the vault's before.json's `vault`: each older requirement that names none of the spec's
  stays       every other task, the orders, questions, requests, gaps and pages: `factory board before <name>` reads them from the commit
              taken in. The letters and the old figures stay in the older factory's folders

Everything there is counted by what became of it; one thing with no fate stops the intake before a line is written. Then each space's
suite is run once (`suites`), and what it says goes into the same record: a starting line, not a gate.
"""
import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import names as naming  # noqa: E402

REF = "refs/factory/before"                              # the older vault's commit, in the new vault's repository
BEFORE = os.path.join("Board", "record", "before.json")
WHOLE = ("Specs/", "Decisions/", "Glossary.md")
OLD_RECORD = "Board/record/"
KINDS = {"phases": "phases", "goals": "goals", "tasks": "tasks", "orders": "orders", "questions": "questions", "runs": "run requests",
         "gaps": "gaps"}
SPEC_LINE_RE = re.compile(r"^\s*spec::\s*(.*)$")
SPEC_ID_RE = re.compile(r"(?<![a-z0-9-])\^?([a-z0-9]+(?:-[a-z0-9]+)*-r[0-9]+)(?![a-z0-9-])")
MERGED_RE = re.compile(r"^\s*(?:-\s+)?(?:[0-9][0-9:T.-]*\s+)*(?:·\s*)?merged into (?:\[\[)?([a-z0-9]+(?:-[a-z0-9]+)*-t[0-9]+)", re.I)     # a line that says so of its own task
CARRIED_RE = re.compile(r"^\s*(?:-\s+)?carried forward::\s*\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]\s*-?\s*(?:`((?:[a-z0-9]+(?:-[a-z0-9]+)*-)?r[0-9]+)`)?")
SAID_RE = re.compile(r"^\s*(?:-\s+)?[0-9][0-9-]*\s+(open|claimed|picked|done not accepted|proposed done|done|accepted)\b(:?)")          # a line of an older task's log
TO_RE = re.compile(r"·\s*to\s+\[\[([^\]|#]+)")
BLOCK_RE = re.compile(r"\[\[([^\[\]|#\n]+#\^[A-Za-z0-9-]+)")
BLOCK_ID_RE = re.compile(r"(?m)\s\^([A-Za-z0-9-]+)[ \t\r]*$")
ID_RE = re.compile(r"(?<![A-Za-z0-9])(?:[A-Za-z0-9]+(?:-+[A-Za-z0-9]+)+|(?<=\^)[A-Za-z0-9]+)(?![A-Za-z0-9])")
LOOSE_RE = re.compile(r"^\s*[-*]\s+(.*?)\s*\^([a-z0-9]+(?:-[a-z0-9]+)*-r[0-9]+)\s*$")
STATE_RE = re.compile(r"^state::\s*([a-z ]+?)\s*(?:·.*?)?\s\^([A-Za-z0-9-]+)\s*$")
BESIDE = ("task", "goal", "order", "gap", "question", "run request", "decision")          # the items that hold what they speak of (Intake.touched)
NOT_PICKED = ("new", "open", "held")                     # an order nobody has, and nobody had unless it says so (Intake.begun)
SUITE_SECONDS = 3600
GIT_SECONDS = 600                                       # git's reading of one folder takes longer only where a command of its settings hangs
LOOK = 5                                                # seconds between two looks at whether the owner stopped the factory
MADE = ("node_modules", "site-packages", "build", "dist", "__pycache__")          # what no commit holds, and nobody wrote
MARKED = ("htmlcov", ".hypothesis", ".pytest_cache", ".ruff_cache", ".mypy_cache")          # a tool's own, with a .gitignore it writes there
ORDER_RE = re.compile(r"(?i)^[\s*-]*(?:it |this )?(?:is |can |must |may )?(?:comes? |starts? |begins? |goes )?(?:after|waits? for|once|needs|follows|depends on|blocked by|builds on)\b:*"
                      r"(?:[\s,]+(?:and|\[\[[a-z0-9]+(?:-[a-z0-9]+)*-(?!r)[a-z]?[0-9]+(?:\|[^\[\]]*)?\]\]|[a-z0-9]+(?:-[a-z0-9]+)*-(?!r)[a-z]?[0-9]+))+(?:\s+(?:is|are)\s+(?:done|finished|built|merged))?[\s.]*$")          # a line that gives an order of work, and nothing else
NO_TEST = "no test of the older factory proves it"
UNBUILT = "a change of the spec waits to be built"
LEFT_OUT = "its run did not come to every test that proves something"
STANDING = ("state", "why", "tests", "check")            # how a requirement stands
OWED = {"failing": "failing", "owner run": "waiting on the owner's run", "pending": "pending",         # what a finished task left
        "replaced since": "replaced by a later task, which has no result of it"}
WORST = ("left", "passed", "skipped", "pending", "failed")


class Wrong(Exception):
    """What stops the intake, a line each. Nothing was written."""


class Stopped(Wrong):
    """The owner stopped the factory meanwhile: what was being done is done again after it."""


# ---------------------------------------------------------------- the older vault, read

def git(repo, *args, data=None, env=None):
    r = subprocess.run(["git", "-C", repo, "-c", "core.fsmonitor=false", "-c", "core.quotepath=off"] + list(args), input=data, capture_output=True,
                       env=dict(os.environ, GIT_OPTIONAL_LOCKS="0", **(env or {})))
    if r.returncode:
        raise Wrong("git %s in %s: %s" % (args[0], repo, r.stderr.decode("utf-8", "replace").strip()[:200]))
    return r.stdout


def head(repo):
    """An older vault's last commit. Raises Wrong for a folder that is no vault this reads."""
    if not os.path.isdir(os.path.join(repo, ".git")):
        raise Wrong("%s is no vault with a git repository of its own: name the older factory's vault folder" % repo)
    if git(repo, "rev-parse", "--is-shallow-repository").strip() == b"true":
        raise Wrong("%s is a clone with part of its history alone, and the spec comes in with its history: `git fetch --unshallow` there, or name the "
                    "vault it was cloned from" % repo)
    return git(repo, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()


def files_of(repo, sha):
    """{path: (mode, blob)} of a commit."""
    out = {}
    for line in git(repo, "ls-tree", "-r", "-z", sha).decode("utf-8", "surrogateescape").split("\0"):
        if line:
            meta, path = line.split("\t", 1)
            mode, _, blob = meta.split()
            out[path] = (mode, blob)
    return out


def blobs(repo, wanted):
    """{blob: its bytes}, asked of git at once."""
    wanted = list(dict.fromkeys(wanted))
    if not wanted:
        return {}
    said, at, out = git(repo, "cat-file", "--batch", data=("\n".join(wanted) + "\n").encode()), 0, {}
    for blob in wanted:
        end = said.index(b"\n", at)
        size = int(said[at:end].split()[2])
        out[blob] = said[end + 1:end + 1 + size]
        at = end + 1 + size + 1
    return out


def linked_files(text):
    """Every file or page a page links to or shows, by the name the link says."""
    return [m.split("|")[0].split("#")[0].rstrip("\\") for m in re.findall(r"\[\[([^\[\]\n]+)\]\]", text)] + [
        os.path.basename(urllib.parse.unquote(re.split("[#?]", a or b)[0])) for a, b in re.findall(r"\]\((?:<([^<>\n]+)>|((?:[^()\s<>]|\([^()\s]*\))+))", text)]


def is_record(path):
    parts = path.split("/")
    return path.startswith(OLD_RECORD) and parts[2] in KINDS and path.endswith(".json") and len(parts) == (5 if parts[2] == "tasks" else 4)


class Older:
    """An older vault as its last commit has it. record: {kind: {name: item}}; pages: {path: bytes} of what comes in whole; by_hand:
    {path: bytes} of those whose file on the disk says otherwise, or is in no commit; gone: those whose file is gone. moved: it has commits after
    the one that is taken in, so what stands on its disk is of those, and is not read."""

    def __init__(self, vault, sha=None):
        self.vault, self.sha, self.wrong = os.path.realpath(vault), sha or head(vault), []
        self.moved, self.later = bool(sha) and sha != head(vault), []          # later: the notes of what was proven since
        self.files = files_of(self.vault, self.sha)
        if OLD_RECORD + "board.json" not in self.files:
            raise Wrong("%s has no board record (Board/record/board.json): only a factory that kept one, v19.1 or later, is taken in" % self.vault)
        if BEFORE in self.files or "Board/Old tags.md" in self.files:
            raise Wrong("%s is the vault of a factory of v2.0.0 or later: this takes in one of v19.1 to v21" % self.vault)
        whole = [p for p in self.files if p.startswith(WHOLE[:2]) or p == WHOLE[2]]
        for p in self.files:
            if (p + "/").startswith(WHOLE[:2] + (WHOLE[2] + "/",)) and not self.is_page(p):
                self.wrong.append("%s is a link, or a repository of its own, and what it leads to would stay behind: put the file or the folder itself "
                                  "there, and commit it" % p)
        got = blobs(self.vault, [self.files[p][1] for p in self.files if is_record(p)] + [self.files[p][1] for p in whole if self.is_page(p)])
        self.record = {k: {} for k in KINDS}
        for path in self.files:
            if is_record(path):
                kind, name = path.split("/")[2], os.path.basename(path)[:-5]
                try:
                    item = json.loads(got[self.files[path][1]].decode("utf-8"))
                    if not isinstance(item, dict) or item.get("id", name) != name:
                        raise ValueError
                except ValueError:
                    self.wrong.append("%s cannot be read as an item of the older board" % path)
                    continue
                if name in self.record[kind]:
                    self.wrong.append("%s is on the older board twice" % name)
                self.record[kind][name] = canonical(item)
        if any(r.get("spec") for t in self.record["tasks"].values() for r in requirements_of(t)):
            raise Wrong("the tasks of %s list the spec's requirements by their own IDs, as a factory of v2.0.0 or later writes them: this takes in one of "
                        "v19.1 to v21" % self.vault)
        self.pages = {p: got[self.files[p][1]] for p in whole if self.is_page(p)}
        self.by_hand, self.gone = {}, []
        for p in sorted(self.pages) if not self.moved else ():
            there = self.on_disk(p)
            if there is None:
                self.gone.append(p)
            elif there != self.pages[p] and there.replace(b"\r\n", b"\n") != self.pages[p]:
                self.by_hand[p] = there
        for p in self.new_pages():
            self.by_hand[p] = self.on_disk(p)
            blocks = set(BLOCK_ID_RE.findall(self.text(p)))
            old = next((g for g in self.gone if g.startswith(p.split("/")[0]) and (
                os.path.basename(g) == os.path.basename(p) or g.startswith("Decisions/") and self._most(blocks, g))), None)
            if old:                              # it is that page, moved: not both
                self.gone.remove(old)
                self.pages[p], self.files[p] = self.pages.pop(old), self.files[old]
        self._shapes()
        said = {w.strip() for p in set(self.pages) | set(self.by_hand) for w in linked_files(self.text(p))}
        held = [p for p in self.files if self.is_page(p) and p not in self.pages and not p.endswith(".md") and not p.startswith((".", "Board/"))
                and (os.path.basename(p) in said or p in said)]
        for p, data in self.settling().items():
            if p in self.files:
                held.append(p)
            if data is not None:
                self.by_hand[p] = data
        got = blobs(self.vault, [self.files[p][1] for p in held])
        self.held = {p: got[self.files[p][1]] for p in held}              # the pictures and files those pages show
        loose = [] if self.moved else git(self.vault, "ls-files", "-o", "-z").decode("utf-8", "surrogateescape").split("\0")
        self.edited = sorted(p for p in self.held if not p.endswith(".md") and self.on_disk(p) not in (None, self.held[p]))           # come in as committed: named
        self.lost = sorted(p for p in loose if p and not p.endswith(".md") and (os.path.basename(p) in said or p in said))        # in no commit: named
        for p, data in self.by_hand.items():
            try:
                data.decode("utf-8")
                self.pages.get(p, self.held.get(p, b"")).decode("utf-8")
            except UnicodeDecodeError:
                self.wrong.append("%s was changed by hand, that is in no commit, and it is not UTF-8 text, or was not: commit it as such there" % p)

    def _shapes(self):
        """Stops a spec that a hand arranged anew in no commit: which section or requirement went where, and which change was built, cannot be told
        from two texts that disagree. New words of a requirement, and new prose, come in as they read."""
        then, now = {}, {}
        for p in set(self.pages) | set(self.by_hand):
            if p.startswith("Specs/") and p.endswith(".md"):
                for out, there, data in (then, p in self.pages, self.pages.get(p)), (now, p not in self.gone, self.by_hand.get(p, self.pages.get(p))):
                    shape = shape_of(data.decode("utf-8", "replace")) if there else []
                    if shape:
                        out.setdefault(os.path.basename(p)[:-3], []).append(shape)
        odd = sorted(x for x in set(then) | set(now) if sorted(then.get(x, [])) != sorted(now.get(x, [])))
        if odd:
            self.wrong.append("the sections, the requirements' places or the pending changes of %s were changed by hand, in no commit: put them back as "
                              "committed, and make the change in the new vault once it is there. Commit it in the older one only where all it says is built: "
                              "what was proven there counts for the words of its last commit" % ", ".join("the spec page %s" % x for x in odd))

    def _most(self, blocks, gone):
        """Whether most of a deleted page's blocks, two at the least, are these."""
        had = set(BLOCK_ID_RE.findall(self.pages[gone].decode("utf-8", "replace")))
        return len(had & blocks) >= 2 and len(had & blocks) * 2 > len(had)

    def is_page(self, path):
        return self.files[path][0] in ("100644", "100755")               # no link, and no repository in it

    def on_disk(self, path):
        whole = os.path.join(self.vault, path)
        if self.moved or os.path.islink(whole) or not os.path.isfile(whole) or not os.path.realpath(whole).startswith(self.vault + os.sep):
            return None
        with open(whole, "rb") as h:
            return h.read()

    def settling(self):
        """The questions that a provisional decision settles: the decision stands on what they say (bin/provisional.py). -> {path: its bytes where
        the disk says otherwise than the commit, or has it alone}"""
        import provisional
        asked = [p for p in self.files if p.startswith("Questions/") and p.endswith(".md") and self.is_page(p)]
        texts, by_hand = blobs(self.vault, [self.files[p][1] for p in asked]), {}
        texts = {p: texts[self.files[p][1]] for p in asked}
        for p in set(asked) | set(self.loose("Questions")):
            there = self.on_disk(p)
            if there is not None and there.replace(b"\r\n", b"\n") != texts.get(p):
                texts[p] = by_hand[p] = there
        got = provisional.from_texts([(p, t.decode("utf-8", "replace")) for p, t in sorted(texts.items())] + [
            (p, self.text(p)) for p in set(self.pages) | set(self.by_hand) if p.startswith("Decisions/") and p.endswith(".md")])
        told = {os.path.basename(p)[:-3]: [t.decode("utf-8", "replace"), *p.split("/")[1:-1]] for p, t in texts.items()}          # the folder is its goal's
        self.provisional = [(d["title"], [t for q in d["questions"] for t in told.get(q, [])] + [self.text(d["rel"]), *d["rel"].split("/")[1:-1]]) for _, d in sorted(got["decisions"].items()) if d["provisional"] in ("true", "overturned")]
        self.overturned = {d["title"] for d in got["decisions"].values() if d["provisional"] == "overturned"}          # its page is all that tells: the older kit had the task done again by its old orders
        named = {q for d in got["decisions"].values() for q in d["questions"]}
        return {p: by_hand.get(p) for p in sorted(texts) if os.path.basename(p)[:-3] in named}

    def _link(self, rel):
        """A link on the disk, in no commit, also in the place of a page that is in one."""
        if not self.moved and self.files.get(rel, ("",))[0] != "120000":
            self.wrong.append("%s is a link, in no commit, and what it leads to would stay behind: put the file or the folder itself there, or take it away" % rel)

    def loose(self, top):
        """The pages under a folder that stand on the disk alone. A link among the spec's pages or the decisions stops the intake, as a committed one does."""
        out, whole = [], os.path.join(self.vault, top)
        for base, folders, names in os.walk(whole):
            for p in [os.path.join(base, n) for n in folders + names if os.path.islink(os.path.join(base, n))] + [whole] * (base == whole and os.path.islink(whole)):
                rel = os.path.relpath(p, self.vault)
                if (rel + "/").startswith(WHOLE[:2]):
                    self._link(rel)
            folders[:] = [f for f in folders if not f.startswith(".")]
            rels = [os.path.relpath(os.path.join(base, n), self.vault) for n in names if n.endswith(".md") and not n.startswith(".")]
            out += [r for r in rels if r not in self.files and self.on_disk(r) is not None]
        return out

    def new_pages(self):
        """What comes in whole and stands on the disk alone, in no commit."""
        out = [p for top in WHOLE[:2] for p in self.loose(top.rstrip("/"))]
        if os.path.islink(os.path.join(self.vault, WHOLE[2])):
            self._link(WHOLE[2])
        return sorted(out + [p for p in WHOLE[2:] if p not in self.files and self.on_disk(p) is not None])

    def text(self, path):
        return self.by_hand.get(path, self.pages.get(path, b"")).decode("utf-8", "replace")

    def conformance(self):
        """{task or goal: {requirement: its row}}: the inspector's own notes, which the vault's repository leaves out. With commits after the one
        that is taken in, those written since then are named in `later`: Intake leaves out what is of the work that came later."""
        import vaultnotes
        self.later, self.unread = [], {}          # unread: {one of those: why it cannot be read}
        out, until = {}, int(git(self.vault, "show", "-s", "--format=%ct", self.sha)) if self.moved else None
        found = vaultnotes._notes(os.path.join(self.vault, "Conformance"), recursive=True, vault=self.vault)          # every one: the older factory read one of a name
        if not isinstance(found, list):
            self.wrong.append("%s is not there, or leads out of the vault: it holds what the older factory proved, and git does not keep it. Put it back "
                              "from the older factory's own folder; where there never was one, make it, empty" % os.path.join(self.vault, "Conformance"))
            found = []
        first = {}
        for rel, path in found:
            nid = os.path.basename(rel)[:-3]
            if rel.count(os.sep) > 1:             # put away: the older factory read none of these (vaultnotes.grouped_notes)
                continue
            if nid in first:
                with open(first[nid][1], "rb") as a, open(path, "rb") as b:
                    if a.read() != b.read():
                        self.wrong.append("Conformance/%s and Conformance/%s are of one task and say two things: keep the one that holds" % (first[nid][0], rel))
                continue
            first[nid] = rel, path
            if until is not None and int(os.stat(path).st_mtime) > until:
                self.later.append(nid)
            try:
                text, rows = vaultnotes.read_note(path), {}
                out[nid] = vaultnotes.parse_conformance(text, nid)["rows"]
                for cells in ([c.strip() for c in l.strip().strip("|").split("|")] for l in text.splitlines() if l.strip().startswith("|")):
                    if cells[0].strip("`") in out[nid] and rows.setdefault(cells[0].strip("`"), cells) != cells:
                        raise vaultnotes.Malformed("it has two rows of %s that differ" % cells[0].strip("`"))
            except vaultnotes.Malformed as problem:
                why = "Conformance/%s cannot be read (%s): what it proves would be lost" % (rel, problem)
                if nid in self.later:
                    self.unread[nid] = why
                else:
                    self.wrong.append(why)
        return out


# ---------------------------------------------------------------- the older board's names, as today's

def phase_names(numbers, wrong):
    """{an older phase's number: today's}: 8.5, between 8 and 9, is 8b."""
    out, between = {}, {}
    for n in numbers:
        m = re.fullmatch(r"0*([0-9]{1,3})\.([0-9]+)", n)
        if m and int(m.group(2)):
            between.setdefault(int(m.group(1)), []).append(n)
        elif naming.phase_number(m.group(1) if m else n):
            out[n] = naming.phase_number(m.group(1) if m else n)
        else:
            wrong.append("the older phase %r is no number" % n)
    for whole, found in between.items():
        for letter, n in zip("bcdefghijklmnopqrstuvwxyz", sorted(found, key=float)):
            out[n] = "%d%s" % (whole, letter)
    for name in {v for v in out.values() if list(out.values()).count(v) > 1}:
        wrong.append("the older phases %s would both be %s" % (" and ".join(sorted(k for k, v in out.items() if v == name)), name))
    return out


def goal_names(phase_of, wrong):
    """{an older goal: today's name}: clock-g1 of phase 3 is p3-clock; where two would begin alike, its number too."""
    def words(gid, more=()):
        m = re.fullmatch(r"(.*?)-?g([0-9]+)", gid)
        base = re.sub(r"[^a-z0-9]+", "-", (m.group(1) if m else gid).lower()).strip("-")
        said = [w for w in [naming.split_identities(base)] if w] or ["goal"]
        return "-".join(said + [{"n": m.group(2) if m else "0", "goal": "goal"}[w] for w in more])
    step = {g: 0 for g in phase_of}
    forms = ((), ("n",), ("goal", "n"))
    while True:
        out = {g: "p%s-%s" % (phase_of[g], words(g, forms[step[g]])) for g in phase_of}
        alike = set()
        for a, b in zip(*(lambda s: (s, s[1:]))(sorted(out, key=lambda g: out[g] + "-"))):
            if (out[b] + "-").startswith(out[a] + "-"):
                alike |= {a, b}
        # one that begins several stands apart from the next in order only: go on from each until none is left
        more = {g for g in alike if step[g] < len(forms) - 1}
        if not alike:
            break
        if not more:
            wrong.append("the older goals %s would have names that begin alike" % ", ".join(sorted(alike)))
            break
        low = min(step[g] for g in more)
        for g in more:
            step[g] += step[g] == low
    for g, name in out.items():
        if not naming.GOAL_RE.fullmatch(name):
            wrong.append("the older goal %s gives no name (%s)" % (g, name))
    return out


# ---------------------------------------------------------------- what becomes of each thing

def lines_of(item):
    """Every line of an older note's body, its log too."""
    return [l for b in item.get("body") or [] for l in b.get("text") or []] + [r["raw"] for b in item.get("body") or []
                                                                             for r in b.get("requirements") or [] if "raw" in r] + list(item.get("log") or [])


def texts_of(x):
    """Every text of a record, past the names of what it is of or waits for."""
    if isinstance(x, dict):
        return [t for k, y in x.items() if k not in ("id", "task", "after", "links", "holds", "orders", "replaced_by") for t in texts_of(y)]
    return [t for y in x for t in texts_of(y)] if isinstance(x, list) else [x] if isinstance(x, str) else []


def canonical(item):
    """An older item with each requirement read as one, also where its line was written by hand, with a space too many: the board kept that one as it
    stood, and the lines under it."""
    for b in item.get("body") or []:
        out = []
        for r in b.get("requirements") or []:
            m = LOOSE_RE.match(r["raw"]) if isinstance(r.get("raw"), str) else None
            if m:
                out.append({"id": m.group(2), "text": m.group(1), "lines": []})
            elif "raw" in r and out and "id" in out[-1] and r["raw"].strip() and r["raw"][:1].isspace():
                out[-1]["lines"] = list(out[-1].get("lines") or []) + [r["raw"]]
            else:
                out.append(r)
        if "requirements" in b:
            b["requirements"] = out
    return item


def requirements_of(item):
    return [r for b in item.get("body") or [] for r in b.get("requirements") or [] if "id" in r]


def spec_ids(r):
    return list(dict.fromkeys(i for l in r.get("lines") or [] for m in [SPEC_LINE_RE.match(l)] if m for i in SPEC_ID_RE.findall(m.group(1))))


def one_of(q, rid):
    """Whether a line that names q (whole, or its last part; None: all of a task's) is about the requirement rid."""
    return q is None or q.rsplit("-", 1)[-1] == rid.rsplit("-", 1)[-1]


def linked(text):
    m = re.match(r"\s*\"?\[\[([^\]|#]+)(?:#\^?([^\]|]+))?", str(text or ""))
    return (m.group(1).strip(), (m.group(2) or "").strip() or None) if m else (str(text or "").strip(), None)


def shape_of(text):
    """What a spec page holds, past its words: its sections with their states and tasks, its requirements in their places, its pending changes."""
    import reqform
    import specreqs
    lines, out, inside = text.splitlines(), [], False
    code = reqform.fenced(lines)
    begins = {it["start"]: rid for rid, it in reqform.items(text).items()}
    for i, line in enumerate(lines):
        if i in code:
            inside = False
            continue
        inside = bool(specreqs.CALLOUT_RE.match(line)) or inside and line.startswith(">")
        if inside or STATE_RE.match(line.strip()):
            out.append(line.strip())
        elif line.startswith("## "):
            out.append("##")                      # it ends the section before it (sections_of)
        elif i in begins and not line.startswith(">"):
            out.append(begins[i])                 # as the spec is read (specreqs.of_page)
    return out


def sections_of(text, page):
    """-> ({(page, block): its state}, {(page, block): the tasks its line names}, [[the tasks a pending callout names, whether it says more than which
    requirements it changes, the section it stands in or None, the blocks of those requirements]], {a requirement: the tasks named by the callout
    that gives it its words}, {a requirement: the section it stands in, or None}) of one spec page."""
    import reqform
    import specreqs
    sections, named, each, changers, stands = {}, {}, [], {}, {}
    begins = {it["start"]: rid for rid, it in reqform.items(text).items()}
    at = callout = None
    bare = False                                  # whether the callout has named no requirement so far
    lines = text.splitlines()
    code = reqform.fenced(lines)
    for i, line in enumerate(lines):
        if i in code:
            callout = None
            continue
        m = STATE_RE.match(line.strip())
        if i in begins and not line.startswith(">"):
            stands[begins[i]] = at
        if line.startswith("## "):
            at = None
        if specreqs.CALLOUT_RE.match(line) or not line.startswith(">"):
            callout = re.findall(r"\[\[([^\]|#]+)", line) if line.startswith(">") else None
        if callout is not None and specreqs.CALLOUT_RE.match(line):
            bare = True
            each.append([callout, False, at, []])
        elif callout is not None:
            says = specreqs.SAYS_RE.match(re.sub(r"^> ?", "", line))
            rid = says and (says.group("a") or says.group("c"))
            if rid:
                changers[rid] = callout           # the last one's words are kept (specreqs.of_page)
            if rid or says and says.group("r"):
                bare = False
                each[-1][3].append(re.sub(r"-r[0-9]+$", "", rid or says.group("r")))
            elif says or bare and line.strip("> \t"):
                each[-1][1] = True
        if m:
            at = page, m.group(2)
            sections[at], named[at] = m.group(1), re.findall(r"\[\[([^\]|#]+)", line)
    return sections, named, each, changers, stands


def blocks_in(text, page):
    """{a block that is no section: the (page, block) of the section it stands in}, as a marked table's."""
    import reqform
    lines, out, at = text.splitlines(), {}, None
    code = reqform.fenced(lines)
    for i, line in enumerate(lines):
        m = None if i in code else STATE_RE.match(line.strip())
        b = BLOCK_ID_RE.search(" " + line)
        if line.startswith("## ") and i not in code:
            at = None
        if m:
            at = page, m.group(2)
        elif b and at:
            out[b.group(1)] = at
    return out


class Intake:
    """What of an older vault comes in as what. wrong: what stops it. Nothing is written by this."""

    def __init__(self, older, phases=None, tagged=()):
        """phases: {an older goal that says no phase: the phase it is of}, the plan's. tagged: tags seen on the tests of the new spaces."""
        import specreqs
        self.older, self.wrong, rec = older, list(older.wrong), older.record
        self.rows = older.conformance()
        self.wrong = list(older.wrong)
        self.fate = {}                            # {(kind, name): what became of it}
        self.spec = {}
        self.sections, self.named = {}, {}        # {(page, block): state}, and the tasks its line names
        self.stands = {}                          # {a requirement: the (page, block) of the section it stands in, whatever its name says; None: in none}
        self.blocks = {}                          # {a block that is no section, a marked table's: [the sections it stands in]}
        self.waits_for, each = {}, []             # {(page, block): [[the tasks of a pending callout that stands in it, or names a requirement of it; whether it says more]]}
        self.loose = []                           # [(a page, the tasks of a callout there that stands in no section, and says more or names nothing of any)]
        self.prose = []                           # [((page, block), the tasks of a change of it in prose)]
        self.changers = {}                        # {a requirement: the tasks named by the callout that gives it its words}
        for path in sorted(set(older.pages) | set(older.by_hand), key=lambda p: (p not in older.by_hand, p)):          # what stands on two is as the hand left it
            if path.startswith("Specs/") and path.endswith(".md"):
                page, text = os.path.basename(path)[:-3], older.text(path)
                for rid, s in specreqs.of_page(text, page, path).items():
                    had = self.spec.setdefault(rid, s)
                    if had is not s and (had.how or s.how):
                        self.wrong.append("a change of %s is kept on one page of the spec, and it stands on another (%s, %s): every reader takes a requirement from one page. "
                                          "Put the change beside it there, and commit it" % (rid, had.path, s.path))
                sections, named, callouts, changers, stands = sections_of(text, page)
                self.stands.update({i: at for i, at in stands.items() if i not in self.stands})
                self.sections.update(sections)
                for b, at in blocks_in(text, page).items():
                    self.blocks.setdefault(b, []).append(at)
                self.named.update(named)
                each += [[page] + x for x in callouts]
                self.changers.update(changers)
        for page, tasks, more, home, blocks in each:
            of = [x for b in dict.fromkeys(blocks) for x in ([(page, b)] if (page, b) in self.sections else [x for x in self.sections if x[1] == b])]
            for x in dict.fromkeys([home] * bool(home) + of):
                self.waits_for.setdefault(x, []).append([tasks, more and x == home])
            if home and more:
                self.prose.append((home, tasks))
            if not home and (more or not of):
                self.loose.append((page, tasks))
        self.reworded = set()                     # what a hand changed since the older factory proved it
        by_hand, was = {r: x for r, x in self.spec.items() if x.path in older.by_hand}, {}
        for path in sorted(older.pages) if by_hand else ():
            if path.startswith("Specs/") and path.endswith(".md"):
                for r, x in specreqs.of_page(older.pages[path].decode("utf-8", "replace"), os.path.basename(path)[:-3], path).items():
                    if r not in was or r in by_hand and by_hand[r].path == path:          # on its own page first, else wherever it stood
                        was[r] = x
        for r, x in by_hand.items():
            if r in was and specreqs.digest(was[r]) != specreqs.digest(x):
                self.reworded.add(r)
        self._names(rec, phases or {})
        if self.wrong:                            # no name, no more to say
            return
        self._tasks(rec)
        self._requirements(rec, set(tagged))
        self._rest(rec)
        self._count()

    def _names(self, rec, said):
        numbers, phase_of = [], {}
        for pid, p in rec["phases"].items():
            numbers.append(str(p.get("number") if p.get("number") is not None else re.sub(r"^p(hase-)?", "", pid)))
        for gid, g in rec["goals"].items():
            n = str(said.get(gid) or (g.get("front") or {}).get("phase") or "")
            if not n:
                self.wrong.append("the older goal %s says no phase: the plan does, `%s = \"<phase>\"` under [take_in.phases]" % (gid, gid))
                continue
            phase_of[gid] = n
        self.phases = phase_names(list(dict.fromkeys(numbers + list(phase_of.values()))), self.wrong)
        if self.wrong:
            return
        self.goals = goal_names({g: self.phases[n] for g, n in phase_of.items()}, self.wrong)

    def ats(self, b):
        """[(page, block)] of a section that a task builds: where its page has it no more, each other page's of that name."""
        page, block = linked(b)
        return [(page, block)] if (page, block) in self.sections else [x for x in self.sections if x[1] == block] or [(page, block)]

    def at(self, b):
        """The one section that a task builds, as far as that can be told."""
        got = self.ats(b)
        return got[0] if len(got) == 1 else linked(b)

    def of(self, at):
        """The requirements of a section: by their names, also those that stand on a page with no such section; and any other that stands in it."""
        return [i for i, x in self.spec.items() if at[1] and (self.stands.get(i) == at or re.fullmatch(re.escape(at[1]) + r"-r[0-9]+", i) and (
            x.page == at[0] or (x.page, at[1]) not in self.sections))]

    def within(self, rid):
        """The sections that a requirement is of (of)."""
        if rid not in self.spec:                  # a goal's own
            return []
        at = self.spec[rid].page, re.sub(r"-r[0-9]+$", "", rid)
        here = self.stands.get(rid)
        return ([at] if at in self.sections else [x for x in self.sections if x[1] == at[1]]) + [here] * (here not in (None, at))

    def live(self, tid):
        """Whether an older task has an order that goes on."""
        return any(o.get("status") not in ("done", "withdrawn") for o in self.orders_of.get(tid, []))

    def finished(self, tid):
        """Whether an older task was done: as it was recorded, or by its orders."""
        t = self.older.record["tasks"][tid]
        if self.live(tid):                                     # one written after it was done: the note may not say so yet
            return False
        if (t.get("front") or {}).get("state") == "done":
            return True
        if t.get("aside") or t.get("gained") or reopened(t):                  # its orders are over, and it is not: one ended for nothing, or it was given more
            return False
        got = [o for o in self.orders_of.get(tid, []) if o.get("status") != "withdrawn"]
        return bool(got) and all(o.get("status") == "done" for o in got)

    def over(self, tid):
        """Whether an older task's work was done: a merged one's by the task it went into. A dropped one reads done, and nobody did it."""
        return self.finished(self._merged_to(tid) or tid) and not self.dropped(tid)

    def dropped(self, tid):
        """Whether nobody is to do an older task's work: it left its list for no other task, or was merged into one that did."""
        return bool(self.older.record["tasks"][self._merged_to(tid) or tid].get("left"))

    def began(self, tid):
        """When an older task's first order was picked; None where the board does not say."""
        at = [o.get("picked_at") for o in self.orders_of.get(tid, []) if self.begun(o)]
        return min(at) if at and all(isinstance(x, (int, float)) for x in at) else None

    def ended(self, tid):
        """When the last of an older task's orders ended; None where the board does not say, or one goes on. One nobody took up is no work; of one
        withdrawn with no pick written down that cannot be told."""
        at = [o.get("since") if o.get("status") == "done" or o.get("status") == "withdrawn" and o.get("picked_at") else None
              for o in self.orders_of.get(tid, []) if self.begun(o)]
        return max(at) if at and all(isinstance(x, (int, float)) for x in at) else None

    def after(self, n, when):
        """Whether the older task n began its work after that time, so that what it proved is later than what was left then. By its beginning alone:
        what it ended with may be for something else. Where the board does not say, it is not, and the planner looks at it."""
        began = self.began(n)
        return None not in (began, when) and began > when

    def sent_on(self, tid, rid):
        """When the last goal that carried a requirement of an older task on was signed off; None where one does not say."""
        at = [((self.older.record["goals"][g].get("front") or {}).get("accomplished")) for g, q in self.carried.get(tid, []) if one_of(q, rid)]
        try:
            return max(time.mktime(time.strptime(str(x), "%Y-%m-%d")) for x in at) + 24 * 3600
        except ValueError:                            # no such line, or a goal with no such day
            return None

    def of_new_words(self, rid, n, by, passing):
        """Whether what the older task n says of a requirement is said of the words a built change gave it. by: the tasks its callout names. An added
        one had no others. What a task proves of a changed one is of the new words where it is one of those that built it, or began once they
        had ended; what it fails is, unless it had ended before they began. Who built it: those tasks, and what each was merged into. What the board does not say goes to the planner."""
        how = self.spec[rid].how
        if how != "changed":
            return how == "added"
        worked = lambda t: bool(self.orders_of.get(t)) or t not in self.into          # noqa: E731   the others were merged before anybody worked them
        built = [t for t in dict.fromkeys(x for t in by for x in self._way(t)) if worked(t)]
        if n in by or n in built and not passing:
            return True
        if passing:
            ended = [self.ended(t) for t in built if t != n]
            return n in built if not ended else None not in ended and self.after(n, max(ended))
        began, mine = [self.began(t) for t in built], self.ended(n)
        return not began or None in began or mine is None or mine > min(began)

    def begun(self, o):
        """Whether an older order was ever taken up: one goes back to open with its question answered, and ends withdrawn once replaced. A board
        that wrote down no pick at all (v19.1, v19.2) cannot say, and a withdrawn one may have been: both count as begun."""
        return o.get("status") not in NOT_PICKED or any(o.get(k) for k in ("picked_at", "rulings", "report", "stuck", "stuck_by")) or any(
            l.get("kind") in ("question", "run") for l in o.get("links") or []) or self.unsaid and o.get("status") != "held"

    def _tasks(self, rec):
        self.asked = {}                           # {a requirement touched: the unfinished tasks that are for it, or change it}: the others are spoken of alone
        self.orders_of, self.pile, self.touched, self.about = {}, [], {}, {}          # about: {a section (one): the unfinished tasks that build it}
        for o in (o for o in rec["orders"].values() if o.get("kind") != "built"):          # the vault's mark, made after the task was done (board.task_orders)
            self.orders_of.setdefault(o.get("task"), []).append(o)
        self.unsaid = any(o.get("status") == "done" for o in rec["orders"].values()) and not any(o.get("picked_at") for o in rec["orders"].values())
        self.carried, own, received = {}, {}, {}          # received: {a task carried on: the goals that took it}
        after = {}
        for gid, g in rec["goals"].items():
            for x in (g.get("front") or {}).get("after") or []:
                after.setdefault(linked(x)[0], []).append(gid)
        for gid, g in rec["goals"].items():
            for l in lines_of(g):
                m = CARRIED_RE.match(l)
                if m:
                    self.carried.setdefault(m.group(1).strip(), []).append((gid, m.group(2)))
                    received.setdefault(m.group(1).strip(), []).extend([x.strip() for x in TO_RE.findall(l)] or after.get(gid, []))
        for tid, t in rec["tasks"].items():
            for r in requirements_of(t):
                own[r["id"]] = r
        of_goals = {r["id"]: r for g in rec["goals"].values() for r in requirements_of(g)}
        own_name = {r["id"]: naming.requirement(self.goals[gid], n) for gid, g in rec["goals"].items() for n, r in enumerate(requirements_of(g), 1)}
        owner = {r["id"]: nid for kind in ("tasks", "goals") for nid, x in rec[kind].items() for r in requirements_of(x)}
        self.into = {}
        for tid, t in rec["tasks"].items():
            left = t.get("left") or {}
            to = left.get("to") or left.get("into") if isinstance(left, dict) else None
            to = to or next((m.group(1) for l in lines_of(t) for m in [MERGED_RE.search(l)] if m), None)
            if to and to != tid and to in rec["tasks"] and not self.live(tid):          # one with an order that goes on is not merged yet, whatever its line says
                self.into[tid] = to
        for nid in list(self.older.later):         # one written since that commit, but of what was done by then: the inspector writes it after the ruling
            if self.over(nid) or self.dropped(nid) if nid in rec["tasks"] else ((rec["goals"].get(nid) or {}).get("front") or {}).get("state") == "accomplished":
                self.older.later.remove(nid)
                self.wrong += [self.older.unread[nid]] if nid in self.older.unread else []
            else:
                self.rows.pop(nid, None)
        bad = lambda row: {None: -1, "passing": 0, "replaced": 0.5, "failing": 2}.get(row.get("result"), 1)          # noqa: E731
        for nid, rid, row in [(nid, rid, row) for nid, rows in self.rows.items() for rid, row in rows.items() if owner.get(rid, nid) != nid]:
            mine = self.rows.setdefault(owner[rid], {})          # a result in another's note holds the requirement back all the same, and proves nothing of it: of whose work it is, and when, is not told
            was = mine.get(rid) or {}
            if 0 < bad(row) >= bad(was):
                mine[rid] = dict(row, moved=True, **{"by": []} if was.get("result") == row["result"] and was.get("by") != row.get("by") else {})          # two that differ: neither settles it
        self.owner = owner
        self.unmarked = {}                        # {(page, block): the finished task that built it}: the vault had not said so on its page yet
        for tid in sorted(rec["tasks"], key=naming_key):
            for b in (rec["tasks"][tid].get("front") or {}).get("builds") or []:
                if self.sections.get(self.at(b)) == "planned" and self.over(tid) and not rec["tasks"][tid].get("left") and all(
                        self.over(t) or self.dropped(t) for t in self.named[self.at(b)] if t in rec["tasks"]):
                    self.unmarked.setdefault(self.at(b), tid)
                    self.sections[self.at(b)] = "built"
        self.folded = {}                          # {(page, block): the finished tasks that built the change its callouts still keep apart}
        built_by = lambda ts: bool(ts) and all(t in rec["tasks"] and self.over(t) for t in ts)          # noqa: E731
        self.beside = {page: sorted(set(ts), key=naming_key) for page, ts in self.loose if built_by(ts)}          # a change built, and kept apart in no section
        self.loose = sorted({page for page, ts in self.loose if not built_by(ts)})
        for at, each in self.waits_for.items():
            if at[0] not in self.loose and self.sections.get(at) == "pending" and all(built_by(ts) for ts, _ in each):
                self.folded[at] = sorted({t for ts, _ in each for t in ts}, key=naming_key)
                self.sections[at] = "built"
        proved = {(rid, tid) for tid, rows in self.rows.items() for old, row in rows.items() if row["result"] == "passing" and (old in own or old in of_goals) for rid in spec_ids(own.get(old) or of_goals[old])}
        built = {rid for rid, _ in proved} | {rid for kind in ("tasks", "goals") for nid, x in rec[kind].items() if (
            kind == "tasks" and self.over(nid) or self.rows.get(nid)) for r in requirements_of(x) if kind == "tasks" and self.over(nid) or r["id"] in self.rows[nid] for rid in spec_ids(r)}
        self.prose = {at for at, ts in self.prose if not built_by(ts)} | {at for at in self.sections if at[0] in self.loose}          # what nobody built
        for at, state in self.sections.items():
            if at in self.prose and (state == "built" or any(i in built for i in self.of(at))):
                self.sections[at] = "pending"
        blocks = {b: list(ats) for b, ats in self.blocks.items() if b not in self.spec}          # {a block's name: the sections it is, or stands in}
        for at in self.sections:
            blocks.setdefault(at[1], []).append(at)
        vague, of_at = set(), {at: set(self.of(at)) for at in self.sections}          # worked on by a task that is done, and does not say which of it
        for tid, t in rec["tasks"].items():
            if self.over(tid):
                says = [set(spec_ids(r)) for r in requirements_of(t)] or [set()]
                for at in [at for b in (t.get("front") or {}).get("builds") or [] for at in self.ats(b)] + [at for at, ts in self.named.items() if tid in ts] + [
                        at for b in (t.get("front") or {}).get("tables") or [] for at in blocks.get(linked(b)[1], [])]:
                    if not all(says) or not set().union(*says) & of_at.get(at, set()):
                        vague.add(at)
        tasks_of, group = {}, {}
        same = {oid: [o.get("task")] for oid, o in rec["orders"].items()}          # {an order, a question, a run or a gap: the tasks it is of}
        for kind in ("questions", "runs", "gaps"):
            for y in rec[kind].values():
                same[y.get("id")] = [t for k in ("holds", "orders") for i in y.get(k) or [] for t in same.get(i, [str(i)])] + [
                    o.get("task") for o in rec["orders"].values() if any(l.get("id") == y.get("id") for l in o.get("links") or [])]
        for tid, t in rec["tasks"].items():
            for gid in dict.fromkeys([linked((t.get("front") or {}).get("goal"))[0]] + [g for g, _ in self.carried.get(tid, [])] + received.get(tid, [])):
                tasks_of.setdefault(gid, []).append(tid)
            group.setdefault(self._merged_to(tid) or tid, []).append(tid)

        known = {}                                # {a name in lower case: the names it is, however a hand wrote it}
        for name in {*self.spec, *owner, *blocks, *same, *rec["tasks"], *rec["goals"]}:
            known.setdefault(str(name).lower(), []).append(name)

        def of_it(word):
            """The names that a word is, or that stand in it between two hyphens (`clock-t2-era`), what an order or a question is of in place of it."""
            got, parts = known.get(word.lower()), word.lower().split("-")
            if got is None:
                at = [(n, m) for n in range(len(parts)) for m in range(n + 2, len(parts) + 1) if "-".join(parts[n:m]) in known]
                got = [y for n, m in at if not any(a <= n and m <= b and (a, b) != (n, m) for a, b in at) for y in known["-".join(parts[n:m])]]
            return sorted({y for i in got for y in same.get(i, [i]) if y})

        worked = lambda at: self.sections.get(at) in ("built", "pending") or at in vague or any(i in built for i in self.of(at))          # noqa: E731

        def meant(name, one=False):
            """(the requirements that a name stands for, whether it is of older work done): a requirement of the spec, a section, or an older
            requirement, task or goal: what that names, and each section that its task built and names no requirement of: all of them, where one of its requirements names nothing. A task
            stands for those merged with it too, and a goal for its tasks and those carried into it."""
            got = [name] * (name in self.spec) + [i for at in blocks.get(name, []) for i in self.of(at)]
            section = any(worked(at) for at in blocks.get(name, []))          # with no requirement to hold, perhaps: of built work all the same
            nid = owner.get(name, name)
            if name in rec["tasks"] and not one:
                each = [meant(x, one=True) for x in group.get(self._merged_to(name) or name, [name])]
                return got + [i for ids, _ in each for i in ids], section or any(done for _, done in each)
            if nid in rec["tasks"]:
                t = rec["tasks"][nid]
                each = [spec_ids(r) for r in requirements_of(t) if name in (nid, r["id"])]
                mine, whole = [i for ids in each for i in ids], not each or not all(each)
                got += mine
                if name == nid or whole:
                    for at in [at for b in (t.get("front") or {}).get("builds") or [] for at in self.ats(b)] + [at for at, ts in self.named.items() if nid in ts] + [
                            at for b in (t.get("front") or {}).get("tables") or [] for at in blocks.get(linked(b)[1], [])]:
                        of = self.of(at)
                        got += of if whole or not set(of) & set(mine) else []
                return got, section or self.over(nid) or bool(self.rows.get(nid))
            if nid in rec["goals"]:
                g = rec["goals"][nid]
                got += [i for r in requirements_of(g) if name in (nid, r["id"]) for i in spec_ids(r) + [own_name[r["id"]]]]
                under = [meant(x)[0] for x in tasks_of.get(nid, []) if name == nid and (self.over(x) or self.rows.get(x))]
                return got + [i for ids in under for i in ids], section or bool(under) or (g.get("front") or {}).get("state") == "accomplished" or bool(self.rows.get(nid))
            return got, section

        def words(texts, but=()):
            """(the built requirements of the spec that some texts name, the older work done that they name, all that it stands for), past the lines
            that give an order of work alone, and the older tasks of but."""
            told, past, hold = [], [], []
            text = "\n".join(l for s in texts for l in str(s).splitlines() if not ORDER_RE.match(l))
            for i in dict.fromkeys(y for i in ID_RE.findall(text) for y in of_it(i)):
                if owner.get(i, i) not in but:
                    got, done = meant(i)
                    told, past, hold = told + got, past + [i] * done, hold + got * done
            return [i for i in dict.fromkeys(told) if i in self.spec and (i in built or any(
                self.sections[at] in ("built", "pending") or at in vague for at in self.within(i)))], past, hold

        for tid in sorted(rec["tasks"], key=naming_key):
            t = rec["tasks"][tid]
            front = t.get("front") or {}
            merged = self._merged_to(tid)
            if merged and not self.over(tid):         # what it asks goes with the one it went into
                self.fate["tasks", tid] = "stays"
                continue
            if merged or self.finished(tid) or t.get("left"):
                owed = [] if self.dropped(tid) else [r for r in requirements_of(t) if any(one_of(q, r["id"]) for _, q in self.carried.get(tid, []))
                        and (self.rows.get(tid, {}).get(r["id"]) or {}).get("result") not in ("passing", "replaced")
                        and not (spec_ids(r) and all(any(i == x and self.after(n, self.sent_on(tid, r["id"])) for x, n in proved if n not in rec["tasks"] or self.finished(self._merged_to(n) or n)) for i in spec_ids(r)))]
                self.fate["tasks", tid] = "to the planner" if owed else "stays"
                if owed:                              # done, but for what was sent on from it
                    about = [i for i in dict.fromkeys(i for r in owed for i in spec_ids(r)) if i in self.spec]
                    for rid in about:
                        self.touched.setdefault(rid, []).append(tid)
                    self._asked(about, tid)
                    self.pile.append({"id": tid, "kind": "task", "title": title_of(t), "goal": self.goals.get(linked(front.get("goal"))[0]),
                                      "space": front.get("component") or None, "requirements": about, "why": "%s of it carried from %s, and not proven" % (
                                          ", ".join(r["id"] for r in owed), ", ".join(sorted({g for g, _ in self.carried[tid]})))})
                continue
            brought = [t] + [rec["tasks"][x] for x in self.into if self._merged_to(x) == tid]
            ids, states, old, about, sections, half, unsaid = [], [], [], [], [], [], False
            for x in brought:                         # each says what it is about by itself: by the spec's names, else by the sections it builds
                mine = [i for r in requirements_of(x) for i in spec_ids(r)]
                builds = list(dict.fromkeys([at for b in (x.get("front") or {}).get("builds") or [] for at in self.ats(b)] + [
                    at for at, ts in self.named.items() if x["id"] in ts]))          # and where the section's own line names it
                was = [str(y).strip("\"' ") for y in (x.get("front") or {}).get("replaces") or []]
                gone = [i for y in was for i in ([y] if y in self.spec else meant(y)[0])]
                about += [i for i in mine + gone if i in self.spec or i in own_name.values()]
                for page, block in builds:            # each built section it names no requirement of
                    of = self.of((page, block))
                    if self.sections.get((page, block)) in ("built", "pending") and not set(of) & set(mine + gone):
                        about += of
                    elif self.sections.get((page, block)) == "planned" and (page, block) in vague:
                        half, unsaid = half + of, True
                    elif self.sections.get((page, block)) == "planned" and not set(of) & set(mine + gone):          # which of it, it does not say
                        half += [i for i in of if i in built]
                if any(at in vague and self.sections[at] == "planned" for i in mine + gone if i in self.spec for at in self.within(i)):
                    unsaid = True
                ids, states, old = ids + mine, states + [self.sections.get(b) for b in builds], old + was
                sections += [at for b in (x.get("front") or {}).get("builds") or [] for at in [self.at(b)] if at in self.sections]          # of several it is about none for sure
            told, past, hold = words([l for x in brought for l in lines_of(x) + [s for y in self._beside(rec, x["id"]) for s in texts_of(y)] + [str(y) for y in (x.get("front") or {}).get(
                "tables") or []] + [l for r in requirements_of(x) for l in [r.get("text", "")] + list(r.get("lines") or [])]], {x["id"] for x in brought})
            told = [i for i in told if i not in about + half + ids]
            own_part = about + half               # what it is for, or changes
            about = list(dict.fromkeys(about + half + told + [i for i in hold if i in self.spec or i in own_name.values()]))
            why = []
            if told or past:
                why.append("its words name %s, built already" % ", ".join(dict.fromkeys(told + past)))
            carried = sorted({g for x in brought for g, _ in self.carried.get(x["id"], [])})
            if carried:
                why.append("carried from %s" % ", ".join(carried))
            if old:
                why.append("it changes %s" % ", ".join(old))
            if any(s in ("built", "pending") for s in states):
                why.append("it is about a section already built")
            if not any(s in ("built", "pending") for s in states) and any(self.sections[at] in ("built", "pending") for i in about for at in self.within(i)):
                why.append("it names a requirement of a section already built")
            if any((x.get("list") or {}).get("on") == "punch" for x in brought):
                why.append("it is on a punch list")
            if set(ids) & built or half or unsaid:
                why.append("it asks for something proven already" if (set(ids) | set(half)) & {rid for rid, _ in proved} else "it asks for something worked on already")
            if any(not self.orders_of.get(x["id"]) and (x.get("front") or {}).get("state") not in (None, "", "planned") for x in brought) or any(self.begun(o) for x in brought for o in self.orders_of.get(x["id"], [])) or any(self.rows.get(x["id"]) for x in brought):
                why.append("its work had begun")
            if not why and (any((x.get("front") or {}).get("type") == "chore" or not (x.get("front") or {}).get("builds") for x in brought) or None in states):
                why.append("it does not say what it builds")
            of = rec["goals"].get(linked(front.get("goal"))[0])
            if of is None or (of.get("front") or {}).get("state") == "accomplished":           # nobody plans that goal again
                why.append("its goal was signed off without it" if of else "no goal of the older board has it")
            if not why:
                self.fate["tasks", tid] = "stays"         # clearly a plan of what is not built: the goal is planned anew
                continue
            self._asked(own_part, tid)
            self.fate["tasks", tid] = "to the planner"
            for at in dict.fromkeys(at for at in sections if at[1]):
                self.about.setdefault(at, []).append(tid)
            for rid in about:
                self.touched.setdefault(rid, []).append(tid)
            self.pile.append({"id": tid, "kind": "task", "title": title_of(t), "goal": self.goals.get(linked(front.get("goal"))[0]),
                              "space": front.get("component") or None, "why": "; ".join(why), "requirements": about})
        def left_open(name, kind, title, why, texts, goal=None):
            """What is no task, and speaks of built work: an item of its own, which holds that as an unfinished task's would."""
            told, past, hold = words(texts, {name})
            if told or past:
                about = [i for i in dict.fromkeys(told + hold) if i in self.spec or i in own_name.values()]
                for i in about:
                    self.touched.setdefault(i, []).append(name)
                self.pile.append({"id": name, "kind": kind, "title": title, "goal": goal, "space": None, "requirements": about, "why": why % ", ".join(dict.fromkeys(past or told))})
            return bool(told or past)

        for kind, one in (("gaps", "gap"), ("questions", "question"), ("runs", "run request")):
            for name, y in sorted(rec[kind].items()):
                if not any(y.get(k) for k in ("closed", "answer", "result")) and left_open(
                        name, one, "An open %s of the older board" % one, "it is open, and about %s, built already", texts_of(y) + same.get(name, [])):
                    self.fate[kind, name] = "to the planner"
        for name, y in sorted(rec["orders"].items()):                # a letter's, a fault's or a merge's; or a goal's, or of a task the board has not
            if y.get("task") not in rec["tasks"] and y.get("status") not in ("done", "withdrawn") and left_open(
                    name, "order", "An order of no task", "it was not done, and is about %s, built already", texts_of(y) + [str(y.get("task") or "")]):
                self.fate["orders", name] = "to the planner"
        import provisional
        for d, texts in self.older.provisional:
            over = d in self.older.overturned
            if left_open(provisional.plain(d), "decision", d, "it %s, and %%s was built on it" % ("was overturned" if over else "is provisional"), texts) and over:
                self.pile[-1]["overturned"] = True          # sorted once: the kit does not put it back (sorting.overturned)
        for gid, g in rec["goals"].items():
            state, n = (g.get("front") or {}).get("state"), self._phase(g, gid)
            if state == "accomplished":
                continue
            closed = "its phase was closed and it was not signed off; " * self._closed(rec, n)
            if not left_open(gid, "goal", title_of(g), closed + "it is not signed off, and its words name %s, built already", [title_of(g)] + prose_of(g) + [
                    l for r in requirements_of(g) for l in [r.get("text", "")] + [l for l in r.get("lines") or [] if not l.strip().startswith("spec::")]] + [l for l in g.get("log") or [] if not CARRIED_RE.match(l)], self.goals[gid]) and closed:
                self.pile.append({"id": gid, "kind": "goal", "title": title_of(g), "goal": self.goals[gid], "space": None, "requirements": [],
                                  "why": "its phase was closed and it was not signed off"})

    def _beside(self, rec, tid):
        """What the older board keeps of a task beside its note: its orders, and the questions, runs and gaps that they or it wait for."""
        orders = self.orders_of.get(tid, [])      # one withdrawn too: what stopped it is written there
        mine, linked_to = {tid} | {o.get("id") for o in orders}, {l.get("id") for o in orders for l in o.get("links") or []}
        kept = [y for kind in ("questions", "runs", "gaps") for y in rec[kind].values() if y.get("id") in linked_to or mine & {
            str(i) for k in ("holds", "orders") for i in y.get(k) or []}]
        return orders + kept + [str(i) for y in kept for i in y.get("holds") or [] if i not in rec["tasks"] and i not in rec["goals"]]          # a requirement or a section, held by its ID

    def _maybe(self, block):
        """The finished tasks on a section's own line, one of which may have built the change that its page keeps apart: a callout that names its change
        order does not say."""
        done = [t for (_, b), ts in self.named.items() if b == block for t in ts if t in self.older.record["tasks"] and self.over(t)]
        return "; %s, on its line, %s finished: one may have built it" % (", ".join(done), "is" if len(done) == 1 else "are") if done else ""

    def _way(self, tid):
        """An older task, what it was merged into, what that was, and so on."""
        way = [tid]
        while self.into.get(tid) and self.into[tid] not in way:
            tid = self.into[tid]
            way.append(tid)
        return way

    def _merged_to(self, tid):
        seen = {tid}
        while tid in self.into:
            tid = self.into[tid]
            if tid in seen:
                return None
            seen.add(tid)
        return tid if len(seen) > 1 else None

    def _phase(self, g, gid):
        return naming.filed_in(self.goals[gid])

    def _closed(self, rec, number):
        return any(p.get("closed") and self.phases.get(str(p.get("number"))) == number for p in rec["phases"].values())

    def _requirements(self, rec, tagged):
        """The record of each requirement, the list of old tags, and those the vault settles."""
        import specreqs
        self.tags, self.vault, provers, checked, waits, prose = [], [], {}, set(), {}, set()
        goal_ids = {r["id"]: naming.requirement(self.goals[g], n) for g, item in rec["goals"].items()
                    for n, r in enumerate(requirements_of(item), 1)}
        self.goal_ids = goal_ids
        self.vault += [{"id": block, "text": "", "task": tid, "title": title_of(rec["tasks"][tid]), "test": None,
                        "why": "the section on %s still reads planned, and this task built it" % page} for (page, block), tid in self.unmarked.items()]
        self.vault += [{"id": block, "text": "", "task": ts[0], "title": title_of(rec["tasks"][ts[0]]), "test": None,
                        "why": "the section on %s still keeps a change in a callout, and %s built it" % (page, ", ".join(ts))} for (page, block), ts in self.folded.items()]
        self.vault += [{"id": page, "text": "", "task": ts[0], "title": title_of(rec["tasks"][ts[0]]), "test": None,
                        "why": "%s still keeps a change in a callout of no section, and %s built it" % (page, ", ".join(ts))} for page, ts in self.beside.items()]
        folded = {rid: self.changers.get(rid, self.folded[at]) for rid, x in self.spec.items() for at in [(x.page, re.sub(r"-r[0-9]+$", "", rid))] if x.how and at in self.folded}
        known = set(self.spec) | set(goal_ids.values())
        self.old, self.clash = 0, []              # clash: the older requirements whose tag is another's own name now
        self.proves = {}                          # {an older requirement no test is known of: those of the spec it proves}; the others are on the page of old tags
        for kind in ("tasks", "goals"):
            for nid in sorted(rec[kind], key=naming_key):
                rows = self.rows.get(nid, {})
                for r in requirements_of(rec[kind][nid]):
                    rid, row = r["id"], rows.get(r["id"]) or {}
                    self.old += 1
                    if ("requirements", rid) in self.fate:
                        self.wrong.append("the requirement %s is on the older board twice" % rid)
                        continue
                    said = ([goal_ids[rid]] if kind == "goals" else []) + spec_ids(r)
                    proves = [i for i in said if i in known]
                    if rid in known and set(proves) != {rid}:
                        self.clash.append(rid)
                    if row.get("result") == "replaced":
                        self.fate["requirements", rid] = "stays"
                        for i in proves:
                            provers.setdefault(i, []).append((rid, nid, row, kind == "goals" or self.finished(self._merged_to(nid) or nid)))
                        continue
                    if not proves and any(l.strip().startswith("check::") for l in r.get("lines") or []):
                        if row.get("result") == "passing" or not self.over(nid):
                            self.fate["requirements", rid] = "stays"          # the vault's own check proved it, or it was never done
                            continue
                        self.fate["requirements", rid] = "to the vault"
                        self.vault.append({"id": rid, "text": r.get("text", ""), "task": nid, "title": title_of(rec[kind][nid]), "test": None,
                                           "why": "the vault's own check proves it, and it %s" % ("was %s" % row["result"] if row.get("result") else "has no result")})
                        continue
                    if not proves or rid in known and set(proves) != {rid}:
                        self.fate["requirements", rid] = "to the vault"
                        self.vault.append({"id": rid, "text": r.get("text", ""), "task": nid, "title": title_of(rec[kind][nid]), "test": row.get("test"),
                                           "why": "its tag is a requirement's own name now, for something else" if proves else
                                           "it names %s, which is on no page of the spec" % ", ".join(said) if said else "it names none of the spec's"})
                        if row.get("result") in OWED and (kind == "goals" or self.over(nid)):
                            self.vault[-1]["why"] += "; it was %s" % OWED[row["result"]]
                            self.pile.append(dict(requirement_item(rid, "it was %s, and it names no requirement of the spec" % OWED[row["result"]]),
                                                  kind="older requirement", requirements=[]))
                        continue
                    lost = [i for i in said if i not in known]
                    if lost:
                        self.vault.append({"id": rid, "text": r.get("text", ""), "task": nid, "title": title_of(rec[kind][nid]), "test": row.get("test"),
                                           "why": "it names %s too, which is on no page of the spec" % ", ".join(lost)})
                    self.fate["requirements", rid] = "as a record"
                    if rid not in known and (row.get("test") or rid in tagged):
                        self.tags += [(rid, i) for i in proves]
                    elif rid not in known:
                        self.proves[rid] = proves
                    for i in proves:
                        provers.setdefault(i, []).append((rid, nid, row, kind == "goals" or self.finished(self._merged_to(nid) or nid)))
                    if any(l.strip().startswith("check::") for l in r.get("lines") or []):
                        checked.add(rid)
        for nid, rows in sorted(self.rows.items()):          # a result of something the board has no line for: nobody loses it unseen
            for rid, row in sorted(rows.items()):
                if ("requirements", rid) not in self.fate and rid in known:
                    self.clash.append(rid)
                if ("requirements", rid) not in self.fate and row.get("result") != "replaced":
                    self.vault.append({"id": rid, "text": "", "task": nid, "title": "", "test": row.get("test"),
                                       "why": "Conformance/ has a result of it (%s), and the older board has no such requirement" % row.get("result")})
        over = {self.goal_ids[r["id"]] for g in rec["goals"].values() if (g.get("front") or {}).get("state") == "accomplished" for r in requirements_of(g)}
        self.requirements, self.paged, replaced = {}, {}, {}          # replaced: {a requirement: the finished tasks that replaced it}
        for t, x in rec["tasks"].items():
            for y in (x.get("front") or {}).get("replaces") or [] if self.over(t) else ():
                replaced.setdefault(str(y).strip("\"' "), []).append(t)
        for rid in list(self.spec) + sorted(goal_ids.values(), key=naming_key):
            got = self._replaced(rid, provers.get(rid, []), folded)
            stale = {o for o, n, _, _ in got if rid in folded and not self.of_new_words(rid, n, folded[rid], True)}          # its words are the change's: what was said of the words before says nothing of them
            if rid in folded:
                got = [(o, n, row if self.of_new_words(rid, n, folded[rid], row.get("result") == "passing") else {}, over) for o, n, row, over in got]
            proof = {n for _, n, row, over in got if row.get("result") == "passing" and over}
            words, older = bool(stale), set(stale)
            since = lambda o, n: [t for t in replaced.get(o, []) + replaced.get(rid, []) if t != n and not self.after(n, self.ended(t))]          # noqa: E731, B023
            stale |= {o for o, n, _, _ in got if since(o, n)}
            got = [(o, n, dict(row, result="replaced since", heirs=sorted({x for x, m, _, _ in got if m in since(o, n)})) if row.get("result") == "passing" and set(since(o, n)) - proof else row, over) for o, n, row, over in got]
            good = [(o, n, row) for o, n, row, over in got if row.get("result") == "passing" and over]
            # another proved it since, or nobody is to mend it. What fails is written down at each merge, also long after its task: when, nobody can say
            spent = lambda n, row: n in rec["tasks"] and any(x[1] != n and self.dropped(n) or row["result"] != "failing" and not row.get("moved") and self.after(x[1], self.ended(n)) for x in good)          # noqa: E731, B023
            silent = [o for o, n, row, over in got if over and not row.get("result") and n in rec["tasks"] and self.over(n) and o not in older and not (
                set(since(o, n)) and set(since(o, n)) <= proof) and not any(
                x[1] != n and (self.after(x[1], self.ended(n)) or n in self._way(x[1]) and not self.orders_of.get(n)) for x in good)]          # nor one that only took over work that was done
            got = [(o, n, {} if row.get("result") not in (None, "passing", "replaced since") and spent(n, row) else row, over) for o, n, row, over in got]
            bad = ["%s was %s" % (o, OWED.get(row["result"], row["result"])) for o, _, row, over in got
                   if over and row.get("result") not in (None, "passing")]          # an unfinished task holds it by itself
            unproven = rid in folded and self.spec[rid].how != "removed" and not good           # built, and no result of its new words: the older tests are of the old
            change = rid in self.reworded or unproven or rid in self.spec and self.spec[rid].how and rid not in folded           # a pending callout's: the page reads as it is to be, and nothing has built that
            proven = bool(good) and not bad and not silent and not change
            entry = {"state": "proven" if proven else "not proven", "by": [o for o, _, _, _ in got],
                     "tests": sorted({row["test"] for _, _, row in good if row.get("test")}),
                     "commits": sorted({row["commit"] for _, _, row in good if row.get("commit")})}
            if rid in over:
                entry["over"] = True
            if rid in self.spec:
                entry["says"] = specreqs.digest(self.spec[rid])          # as the spec says it now
            waiting = None if not change else "its words were changed by hand, in no commit" if rid in self.reworded else (
                "%s built a change of it, and nothing proves the new words" % ", ".join(folded[rid])) if unproven else UNBUILT
            if not proven:
                entry["why"] = waiting or "; ".join(bad + ["%s, done there, has no result of it" % ", ".join(silent)] * bool(silent)) or (
                    "a change that is built took it out" if rid in folded and self.spec[rid].how == "removed" else NO_TEST)
                entry["open"] = []
            elif all(o in checked for o, _, _ in good):
                entry["check"] = True                                  # by the vault's own check: no test carries its tag
            if rid in folded and self.spec[rid].how == "removed":
                entry["out"] = True                                    # whatever a test of it says (judge)
            needs = sorted(o for o, _, row in good if row.get("test") and o not in checked and o not in stale)
            if needs:
                entry["needs"] = needs                                 # each was proof of it there, in whatever language: each is asked for here
            owed = sorted(o for o, _, row, over in got if over and row.get("result") in OWED and row["result"] != "replaced since" or o in silent)          # an unfinished task holds it by itself, until it is closed
            if owed:
                entry["owed"] = owed                                   # a test of another task's passing here settles none of them
            gone = [row["heirs"] for _, _, row, over in got if over and row.get("result") == "replaced since"]
            if gone:
                entry["gone"] = gone                                   # of each proof that was replaced: the requirements that took it over, one of whose tests is to pass here
            if words and self.spec[rid].how == "changed":
                entry["callout"] = True                                # by a callout that is built: its older tests are of the words beside it (specreqs.Pages.before)
            if stale and not entry.get("out"):
                entry["stale"] = sorted(stale)                 # a test with one of these tags alone proves nothing: it is of what was replaced
            item = entry["why"] if not proven and any(row.get("result") in OWED and over for _, _, row, over in got) or silent and not entry.get("out") and not proven else None
            if rid in self.touched:
                beside(entry, self.touched[rid], waiting, item)
                self._for(rid, entry)
                if rid not in self.asked:         # judged as if nothing spoke of it, its own item with it (judge). Spoken of, and no task is for it: what it waits for is on the list by itself too
                    entry["spoken"], entry["free"]["item"] = True, None
                    if change:
                        waits.setdefault(re.sub(r"-r[0-9]+$", "", rid), []).append(rid)
                    elif item:
                        self.pile.append(requirement_item(rid, item))
            elif change:
                entry["waits"] = True
                waits.setdefault(re.sub(r"-r[0-9]+$", "", rid), []).append(rid)
            elif item:
                self.pile.append(requirement_item(rid, item))
            self.requirements[rid] = entry
        for (page, block), state in self.sections.items():       # one whose change is prose: it says of no requirement what it does to it
            at = page, block
            mine = self.of(at)
            if state != "pending" or any(self.spec[i].how for i in mine) and at not in self.prose:
                continue
            mine = [i for i in mine if not self.spec[i].how]
            for i in mine:
                if i not in self.asked and at in self.about:
                    self._asked([i], *self.about[at])
                    spoken = self.touched.get(i, [])
                    self.touched[i] = list(dict.fromkeys(self.about[at] + spoken))              # that builds the change, whatever it says of the requirement
                    for x in self.pile:
                        if x["kind"] == "task" and x["id"] in self.about[at]:
                            x["requirements"] = list(dict.fromkeys(x["requirements"] + [i]))
                    if spoken:
                        self.requirements[i].pop("spoken", None)
                        self.requirements[i].update(open=self.touched[i], why="%s says otherwise" % ", ".join(self.touched[i]))
                    else:
                        beside(self.requirements[i], self.touched[i], UNBUILT, None)
                    self._for(i, self.requirements[i])
                if i in self.touched:
                    self._held(i)
            alone = [i for i in mine if i not in self.asked]
            if at not in self.about or not self.of(at):          # with no requirement to bring it back, once that task is closed; also where unfinished tasks name all of its requirements: none of them builds this
                new = [i for i in alone if i not in waits.get(block, ())]          # one reworded by hand too is there already
                prose.add(block)
                waits[block] = waits.get(block, []) + new
                for i in new:
                    self._held(i)
                self.paged.setdefault(block, []).append(page)
        for page in self.loose:                   # one no section of its page has on the list
            bare = [i for i, x in self.spec.items() if x.page == page and not x.how and not any(at[0] == page for at in self.within(i))]
            for i in bare:
                self._held(i)
            alone = [i for i in bare if i not in self.asked]
            if alone or not any(at[0] == page and state == "pending" and at not in self.about for at, state in self.sections.items()):
                self.pile.append({"id": "page " + " ".join(page.replace(",", " ").split()), "kind": "change", "title": "A change of " + page, "goal": None, "space": None,
                                  "why": UNBUILT + ", and it stands in no section of its page", "requirements": alone})
        for block, rids in waits.items():
            why = "; ".join(dict.fromkeys([self.requirements[i].get("free", self.requirements[i])["why"] for i in rids] + [UNBUILT] * (block in prose)))
            self.pile.append({"id": block, "kind": "change", "title": "A change of %s" % ", ".join(dict.fromkeys([self.spec[i].page for i in rids] + self.paged.get(block, []))), "goal": None, "space": None,
                              "why": "%s, and no unfinished task is about it%s" % (why, self._maybe(block)), "requirements": rids})

    def _replaced(self, rid, got, folded):
        """What is said of a requirement, with each row `replaced by <ids>` read: left out where what replaced it, or what replaced that, proved
        this requirement too, or where it was said of other words; else it is what nothing proves since."""
        proof = {o for o, _, row, over in got if row.get("result") == "passing" and over}
        out = []
        for o, n, row, over in got:
            if row.get("result") == "replaced":
                seen, todo = set(), list(row.get("by") or [])
                while todo:
                    x = todo.pop()
                    if x not in seen:
                        seen.add(x)
                        todo += (self.rows.get(self.owner.get(x), {}).get(x) or {}).get("by") or []
                if seen & proof or rid in folded and not self.of_new_words(rid, n, folded[rid], True):
                    continue
                row = dict(row, result="replaced since", heirs=sorted(seen & {x for x, _, _, _ in got}))
            out.append((o, n, row, over))
        return out

    def _asked(self, rids, *tids):
        for rid in rids:
            self.asked[rid] = list(dict.fromkeys(self.asked.get(rid, []) + list(tids)))

    def _for(self, rid, entry):
        """for: those of `open` that are for the requirement, where others only speak of it (set_aside)."""
        entry.pop("for", None)
        if rid in self.asked and set(self.asked[rid]) != set(entry["open"]):
            entry["for"] = self.asked[rid]

    def _held(self, rid):
        """A requirement that a change nobody built may be about, whatever was proven of it."""
        entry = self.requirements[rid]
        if rid in self.touched:
            entry["free"].update(state="not proven", why=UNBUILT, changed=UNBUILT, item=UNBUILT if rid in self.asked else None)
            entry = entry["free"]
        else:
            entry.update(state="not proven", why=UNBUILT, waits=True)
        entry.pop("check", None)

    def _rest(self, rec):
        for kind in ("orders", "questions", "runs", "gaps"):
            for name in rec[kind]:
                self.fate.setdefault((kind, name), "stays")
        for kind in ("phases", "goals"):
            for name in rec[kind]:
                self.fate[kind, name] = "renamed"
        for path in self.older.files:
            if is_record(path):
                continue
            whole = path in self.older.pages or path in self.older.held
            self.fate["pages", path] = "whole" if whole else "stays"
        for path in self.older.by_hand:
            self.fate["pages", path] = "whole"

    def _count(self):
        """What was there, by its own count of the commit's files, beside what became of it."""
        there = {k: 0 for k in list(KINDS) + ["requirements", "pages"]}
        for path in self.older.files:
            there[path.split("/")[2] if is_record(path) else "pages"] += 1
        there["pages"] += len([p for p in self.older.by_hand if p not in self.older.files])
        there["requirements"] = self.old
        self.counts = {}
        for kind, n in there.items():
            fates = [f for (k, _), f in self.fate.items() if k == kind]
            self.counts[kind] = {"there": n, **{f: fates.count(f) for f in dict.fromkeys(fates)}}
            if len(fates) != n:
                self.wrong.append("%d of the %d older %s would become nothing: the intake stops" % (n - len(fates), n, KINDS.get(kind, kind)))

    # ---- what is written

    def items(self):
        """[(kind, item)] of the new board: the phases and the goals."""
        import board
        out, rec = [], self.older.record
        phases = {n: {"id": "p" + n, "number": n, "opened": None, "closed": None} for n in self.phases.values()}
        for pid, p in rec["phases"].items():
            old = str(p.get("number") if p.get("number") is not None else re.sub(r"^p(hase-)?", "", pid))
            now = phases[self.phases[old]]
            now["before"] = {"id": pid, "opened": p.get("opened"), "closed": p.get("closed")}
            if p.get("closed"):
                now.update(opened=p.get("opened"), closed=p["closed"], signed_by=p.get("signed_by"))
        out += [("phases", phases[n]) for n in sorted(phases, key=naming.phase_key)]
        for gid in sorted(self.goals, key=lambda g: naming.sort_key(self.goals[g])):
            g, name = rec["goals"][gid], self.goals[gid]
            was = g.get("front") or {}
            over = was.get("state") == "accomplished"
            front = {"type": "goal", "id": name, "phase": naming.filed_in(name)}
            front["after"] = ["[[%s]]" % self.goals[a] for a in (linked(x)[0] for x in was.get("after") or []) if a in self.goals]
            front["spec"] = list(was.get("spec") or [])
            front["state"] = "accomplished" if over else "planned"
            front.update({k: was[k] for k in ("target",) + (("started", "accomplished") if over else ()) if was.get(k)})
            front["tags"] = ["goal"]
            item = board._note_item("goals", name, front, title_of(g))
            entries = [{"id": self.goal_ids[r["id"]], "text": r["text"], "lines": [l if not l.strip().startswith("spec::") else re.sub(r"(?<![#\w])\^", "", l) for l in r.get("lines") or [] if l.strip().startswith(("run::", "check::")) or not over and not l.strip().startswith("met::")] + (
                ["  met:: signed off in the older factory"] if over else [])}
                       for r in requirements_of(g)]
            prose = [] if over else prose_of(g)
            if prose:                              # its setup steps, and what was said of it
                item["body"][0]["text"] = [x for l in item["body"][0]["text"] for x in ([l] if l != "## Requirements" else prose + ["", l])]
            if entries:
                n = next(i for i, b in enumerate(item["body"]) if "requirements" in b)
                item["body"][n]["requirements"] = [{"raw": ""}] + entries
            item["former"] = [gid]
            out.append(("goals", item))
        return out

    def old_tags(self):
        rows = ["| `%s` | `%s` |" % pair for pair in sorted(set(self.tags))]
        return "\n".join(["---", "type: old-tags", "tags: [tests]", "---", "", "# Old tags", "",
                          "The tags of the tests written before this factory, each beside the requirement it proves. A test keeps its tag.", "",
                          "| Old tag | Requirement |", "| --- | --- |"] + rows) + "\n"

    def told(self):
        """before.json."""
        return {"schema": 1, "from": {"vault": self.older.vault, "commit": self.older.sha}, "counts": self.counts,
                "names": dict({"phase %s" % k: "p" + v for k, v in self.phases.items()}, **self.goals),
                "requirements": self.requirements, "pile": self.pile, "vault": self.vault,
                "proves": self.proves, "clash": self.clash,
                "by_hand": sorted(self.older.by_hand), "gone": self.older.gone, "lost": self.older.lost, "edited": self.older.edited,
                **({"later": self.older.later} if self.older.later else {})}


def beside(entry, tasks, waiting, item):
    """An unfinished task names the requirement, so it is not proven, whatever else. free: how it stands but for that, which is judged as any
    other's is (judge) and is what it says once each of those tasks is closed (set_aside): its state, why, waiting: the change of it that nobody
    built, whose tests are of the words before, item: why it is then on the planner's list by itself, or None, and suites: those whose items it
    is under instead, as they did not come to its tests."""
    entry["free"] = dict({k: entry.pop(k) for k in STANDING if k in entry}, item=waiting or item, **({"changed": waiting} if waiting else {}))
    entry.update(state="not proven", why="%s says otherwise" % ", ".join(tasks), open=tasks, tests=entry["free"]["tests"])


def suite_item(name, why, mark=None):
    """mark: the same with nothing that differs from run to run, where why has such a thing (sorting.says)."""
    return {**({"mark": mark} if mark not in (None, why) else {}), "id": "suite of %s" % name, "kind": "suite", "title": "The suite of %s" % name, "goal": None, "space": name, "why": why, "requirements": []}


def requirement_item(rid, why):
    return {"id": rid, "kind": "requirement", "title": rid, "goal": None, "space": None, "why": why, "requirements": [rid]}


def naming_key(name):
    """What sorts names of any shape by the numbers in them: clock-t2 before clock-t10."""
    return [(1, int(p), "") if p.isdigit() else (0, 0, p) for p in re.split(r"([0-9]+)", name) if p]


def reopened(task):
    """Whether an older task says that it was opened again: for a decision overturned, a finish not accepted, or by hand, which its log does not
    say: there it was done, and its state is not. Its orders are as they ended."""
    if (task.get("front") or {}).get("state") not in ("open", "claimed", "held", "proposed done"):
        return False
    said = [m.groups() for l in lines_of(task) for m in [SAID_RE.match(l)] if m]
    return any(what in ("done", "accepted", "done not accepted") or what == "open" and (bool(why) or any(x != "open" for x, _ in said[:n])) for n, (what, why) in enumerate(said))


def prose_of(item):
    """What an older goal's note says besides its title and its requirements; no line that sent a task on, as its tasks are not here."""
    text = [l for b in item.get("body") or [] for l in (b.get("text") or []) + [""] * ("requirements" in b) + [
        r["raw"] for r in b.get("requirements") or [] if "raw" in r] if not re.match(r"#\s|##\s+(Requirements|Log)\s*$|\s*reviewed::", l) and not CARRIED_RE.match(l)]
    return "\n".join(text).strip("\n").split("\n") if any(l.strip() for l in text) else []


def title_of(item):
    for l in lines_of(item):
        m = re.match(r"^#\s+\S+\s+·\s+(.+?)\s*$", l)
        if m:
            return m.group(1)
    return item.get("id") or ""


# ---------------------------------------------------------------- written into the new vault

def read(vault):
    """before.json of a vault, or None: no project was taken in."""
    if not os.path.lexists(os.path.join(vault, BEFORE)):       # the watcher asks at every turn: a look, no file opened
        return None
    try:
        with open(os.path.join(vault, BEFORE), encoding="utf-8") as h:
            return json.load(h)
    except FileNotFoundError:
        return None


def older_tasks(vault):
    """{an older task that was done} and {one that was not}, by its older name: a page of the spec names either."""
    got = read(vault)
    return set() if got is None else set(got.get("done") or []), set() if got is None else set(got.get("left") or [])


def older_names(vault):
    """Every older task, goal and page that stayed there, by its name."""
    got = read(vault)
    return set() if got is None else {n for k in ("done", "left", "titles", "files") for n in got[k]} | set(got["names"])


def older_goals(vault):
    """Every older goal's name: the folders its decisions came in by."""
    return {n for n in (read(vault) or {}).get("names") or {} if not n.startswith("phase ")}


def older_blocks(vault):
    """Every link to a block, `Rules#^r-one`, that the pages taken in had when they came."""
    return set((read(vault) or {}).get("blocks") or [])


def _dump(told):
    """A file's name that is no UTF-8 is written with a mark in its place."""
    return (json.dumps(told, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def take(config, vault, phases=None, now=None):
    """The intake, into config's vault, once. Raises Wrong with nothing of the board written. -> what it says, a line each."""
    import board
    now = time.time() if now is None else now
    new = config.vault_dir
    done = read(new)
    if done is not None:
        if done["from"]["vault"] != os.path.realpath(vault):
            raise Wrong("%s was taken in already, on %s: a second project is not" % (done["from"]["vault"], done["day"]))
        return lines(done) + _since(done)
    if not board.exists(new):
        raise Wrong("the vault has no board record yet: `factory apply kit` makes it")
    rec = board.load(new)
    if rec.goals or rec.tasks:
        raise Wrong("the new board has goals or tasks already: a project is taken in onto an empty one")
    if any(p.get("opened") or p.get("closed") for p in rec.phases.values()):
        raise Wrong("a phase of the new board is signed already: a project is taken in before the first")
    older = Older(vault, _joined(new))
    got = Intake(older, phases, _tags(config))
    if got.wrong:
        raise Wrong("; ".join(got.wrong[:8]) + ("; and %d more" % (len(got.wrong) - 8) if got.wrong[8:] else ""))
    with board.locked(new):
        for path, data in older.by_hand.items():
            here = _read(os.path.join(new, path))
            if here not in (None, data, older.pages.get(path), older.held.get(path)) and not (path == WHOLE[2] and _empty_page(here.decode("utf-8", "replace"))):
                raise Wrong("%s is in the new vault already, and says something else than the older one's" % path)
        _history(new, older)
        rec = board.load(new)
        files = {}
        files.update({path: data.decode("utf-8") for path, data in older.by_hand.items()})
        for kind, item in got.items():
            files[board.item_rel(kind, item)] = board._dump(item)
            files.update(board._notes_of(kind, item))
        told = dict(got.told(), t=now, day=time.strftime("%Y-%m-%d", time.localtime(now)),
                    done=sorted(t for t in older.record["tasks"] if got.over(t) or got.dropped(t)),
                    titles=sorted(os.path.basename(p)[:-3] for (kind, p), fate in got.fate.items() if kind == "pages" and fate == "stays" and p.endswith(".md")),
                    files=sorted({os.path.basename(p) for (kind, p), fate in got.fate.items() if kind == "pages" and fate == "stays" and not p.endswith(".md")}),
                    blocks=sorted({b for p in set(older.pages) | set(older.by_hand) for b in BLOCK_RE.findall(older.text(p))} | {
                        b for g in older.record["goals"].values() for b in BLOCK_RE.findall("\n".join(lines_of(g) + [x for r in requirements_of(g) for x in [r.get("text", "")] + list(r.get("lines") or [])]))}))
        for path in sorted(p for p in {*older.pages, *older.by_hand, *older.held} if p.startswith("Questions/") and p.count("/") == 2):
            goal = path.split("/")[1]
            if goal in got.goals and path.endswith(".md"):                     # a goal's questions stand in the folder of its name, which is another now (fleetcheck.provisional_decisions)
                with contextlib.suppress(UnicodeDecodeError):          # one that is no text stays as it came, where it came
                    files["Questions/%s/%s" % (got.goals[goal], path.split("/")[2])] = files.get(path) or _read(os.path.join(new, path)).decode("utf-8")
                    files[path] = None
        told["left"] = sorted(set(older.record["tasks"]) - set(told["done"]))
        files["Board/Old tags.md"] = got.old_tags()
        if older.by_hand:                             # first, beside the words those tests proved (specreqs.Pages.before)
            board.write_files(new, {"Board/Old tags.md": files["Board/Old tags.md"]}, "board: the older tests, and what each proves")
        files[BEFORE] = _dump(told)
        told = json.loads(files[BEFORE])
        rel, text = board._log_line(new, now, {"what": "take in", "kind": "board", "id": "board", "who": "kit", "fields": {
            "goals": len(got.goals), "to sort": len(got.pile), "requirements": len(got.requirements)}})
        files[rel] = text
        board.write_files(new, files, "board: a project under way taken in (%d goals, %d requirements, %d tasks to sort)" % (
            len(got.goals), len(got.requirements), len(got.pile)))
    return lines(told) + (_since(told) if older.moved else [])


def _joined(new):
    """The older commit whose pages are in the new vault already, where an intake stopped between its two halves: it goes on with that one."""
    r = subprocess.run(["git", "-C", new, "rev-parse", "--verify", "--quiet", REF], capture_output=True, text=True)
    sha = r.stdout.strip()
    joined = sha and subprocess.run(["git", "-C", new, "merge-base", "--is-ancestor", sha, "HEAD"], capture_output=True).returncode == 0
    return sha if joined else None


def has(vault, sha):
    """Whether a vault has that commit."""
    return subprocess.run(["git", "-C", vault, "cat-file", "-e", sha + "^{commit}"], capture_output=True).returncode == 0


def _tags(config, only=None):
    """{a tag: [each test that has it, file::name]} of the spaces, or of one."""
    import spaces
    import testtags
    out = {}
    for name, s in spaces.found(config):
        if only not in (None, name):
            continue
        found = testtags.tagged(s["dir"], "refs/heads/" + s["branch"])
        for x in (found or ([],))[0]:
            for t in x.tags:
                out.setdefault(t[0], []).append(x.where)
    return {t: sorted(set(where)) for t, where in sorted(out.items())}


def _read(path):
    try:
        with open(path, "rb") as h:
            return h.read()
    except FileNotFoundError:
        return None


def _unread(config, only):
    """The files of a space with a tag that is no plain text there: which requirement it proves is known once it is run, and not before."""
    import spaces
    import testtags
    s = dict(spaces.found(config)).get(only)
    tests, files = (testtags.tagged(s["dir"], "refs/heads/" + s["branch"]) if s else None) or ([], [])
    return sorted(set(files) | {x.where.split("::")[0] for x in tests for t in x.tags if t[0] == testtags.UNREAD})


def _empty_page(text):
    """Whether a page is the kit's own, with no row or line written in it yet."""
    return text.rstrip().endswith("| --- | --- |")


def _history(new, older):
    """The older vault's last commit made a parent of the new one's, with its pages in the commit that joins them, so each page's history reads
    on. The new vault's own pages stay as they are."""
    whole = dict(older.pages, **older.held)
    pages = {p: older.files[p] for p in whole}
    if _joined(new) is None:
        for p in pages:
            there = os.path.join(new, p)
            if os.path.lexists(there):
                with open(there, "rb") as h:
                    text = h.read()
                if text != whole[p] and not (p == WHOLE[2] and _empty_page(text.decode("utf-8", "replace"))):
                    raise Wrong("%s is in the new vault already, and says something else than the older one's" % p)
        git(new, "-c", "gc.auto=0", "fetch", "-q", "--no-tags", "--no-write-fetch-head", older.vault, "+%s:%s" % (older.sha, REF))
        git(new, "rev-list", "--quiet", "--objects", REF)                 # all of it is here, or this says what is not
        at = git(new, "rev-parse", "HEAD").decode().strip()
        folder = tempfile.mkdtemp(prefix="takein-")
        try:
            env = {"GIT_INDEX_FILE": os.path.join(folder, "index")}
            git(new, "read-tree", at, env=env)
            git(new, "update-index", "-z", "--index-info", env=env, data=b"".join(
                b"%s %s\t%s\0" % (mode.encode(), blob.encode(), p.encode("utf-8", "surrogateescape")) for p, (mode, blob) in pages.items()))
            tree = git(new, "write-tree", env=env).decode().strip()
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        sha = git(new, "-c", "user.name=factory", "-c", "user.email=factory@localhost", "commit-tree", tree, "-p", at, "-p", older.sha, "-m",
                  "vault: the spec, its decisions and its glossary, with their history").decode().strip()
        git(new, "update-ref", "HEAD", sha, at)
    listed = b"\0".join((":(literal)" + p).encode("utf-8", "surrogateescape") for p in pages)
    if pages:                                    # git's own list of them first, whatever stands on the disk: one stopped half way had not got to it
        git(new, "reset", "-q", "HEAD", "--pathspec-from-file=-", "--pathspec-file-nul", data=listed)
    missing = [p for p, data in whole.items() if _read(os.path.join(new, p)) != data]           # or written in part, where one was stopped
    if missing:                                  # the files, as the commit has them
        git(new, "checkout", "-q", "HEAD", "--pathspec-from-file=-", "--pathspec-file-nul", data=b"\0".join(
            (":(literal)" + p).encode("utf-8", "surrogateescape") for p in missing))


def _since(done):
    """What changed over there since."""
    try:
        now = head(done["from"]["vault"])
    except (Wrong, OSError):
        return ["the older vault is not there any more"]
    return [] if now == done["from"]["commit"] else ["the older vault has changed since: what came later is not here"]


def untold(r):
    """Whether a requirement is of a goal signed off there that no test proved: that word stands, and nobody is to prove it."""
    return bool(r.get("over")) and r["state"] != "proven" and r.get("why") == NO_TEST


def lines(done):
    """What was taken in, in the order the brief counts it."""
    out = []
    for kind, c in sorted(done["counts"].items(), key=lambda k: (list(KINDS) + ["requirements", "pages"]).index(k[0])):
        rest = ", ".join("%d %s" % (n, f) for f, n in c.items() if f != "there")
        out.append("%s: %d there%s" % (KINDS.get(kind, kind), c["there"], ": " + rest if rest else ""))
    states = ["over" if untold(r) else r["state"] for r in done["requirements"].values()]
    over = states.count("over")
    out.append("requirements now: %d, %d proven, %d not%s" % (len(states), states.count("proven"), len(states) - over - states.count("proven"),
                                                              ", %d of goals signed off there, which no test showed" % over if over else ""))
    if done["by_hand"]:
        out.append("changed by hand there and in no commit, taken as they read: %s" % ", ".join(done["by_hand"]))
    if done["lost"]:
        out.append("shown by those pages and in no commit there, left there: %s" % ", ".join(done["lost"]))
    if done.get("later"):
        out.append("proven there after the commit that is taken in, so not read: Conformance/%s" % ", ".join(done["later"]))
    if done["edited"]:
        out.append("files changed by hand there and in no commit, taken as committed: %s" % ", ".join(done["edited"]))
    if done["gone"]:
        out.append("deleted there and the deletion in no commit, taken as committed: %s" % ", ".join(done["gone"]))
    return out


# ---------------------------------------------------------------- the starting line: every space's suite, once

def environment(config, stem):
    """What a room's own commands run with: its environment first on the path, and nothing of the factory's."""
    import fleetagent
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "FACTORY", "PYTHON", "PYTEST", "CONDA"))}
    name = config.env_name(stem)
    if name:
        made = os.path.join(config.at_root(config.ops["conda_envs_dir"]), name)          # the kit builds its own by folder (bin/versions.py)
        prefix = made if config.agents[stem]["env"] == "auto" else fleetagent.conda_folders().get(name) or made
        env.update(CONDA_PREFIX=prefix, CONDA_DEFAULT_ENV=name, PATH=os.path.join(prefix, "bin") + os.pathsep + env.get("PATH", ""))
    return env


def command(said, activate=""):
    """A space's test command, with the kit's plugin found and loaded also where the command names those two of its own."""
    for name, ours in (("PYTHONPATH", shlex.quote(os.path.join(KIT, "testing")) + ":"), ("PYTEST_PLUGINS", "factory_outcomes,")):
        said = re.sub(r"(?<![\w$])%s=(?=[^\s;|&])" % name, lambda m: m.group(0) + ours, said)
    return activate + said


def user_base(folder, own=False):
    """A user's Python folder that has the kit's plugin beside the user's own packages, for a command that sets PYTHONPATH where the kit cannot
    reach it: a Makefile, a script, the environment itself. own: the room has an environment, and never sees the user's packages (factory-up)."""
    home = os.path.expanduser("~")
    for v in ["python3.%d" % n for n in range(8, 20)] + ["python"]:
        there = os.path.join(folder, "lib", v, "site-packages")
        os.makedirs(there)
        with open(os.path.join(there, "factory.pth"), "w", encoding="utf-8") as h:
            h.write(os.path.join(KIT, "testing") + "\n" + "".join("import site; site.addsitedir(%r)\n" % p for p in (() if own else (         # what is in it too
                os.path.join(home, ".local", "lib", v, "site-packages"),
                os.path.join(home, "Library", "Python", v.replace("python", ""), "lib", "python", "site-packages")))))
    return folder


def activation(name):
    """name: an environment's, or its folder. What makes a room's environment the shell's own, as factory-up does it, its scripts and variables too; "" where there is no conda."""
    if not name:
        return ""
    try:
        base = subprocess.run(["conda", "info", "--base"], capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""
    there = os.path.join(base, "etc", "profile.d", "conda.sh")
    return "source %s && conda activate %s || exit 97\n" % (shlex.quote(there), shlex.quote(name)) if base and os.path.isfile(there) else ""


def _waited(p, seconds, config, what):
    """The exit code of a spacecode.py begun, or None: stopped at the limit. A halt, or the owner's down, ends it too (Stopped), and nothing it started is left."""
    import restarts
    import versions
    try:
        code, end = None, time.monotonic() + seconds
        while code is None and time.monotonic() < end:
            with contextlib.suppress(subprocess.TimeoutExpired):
                code = p.wait(timeout=min(LOOK, max(0.1, end - time.monotonic())))
            why = restarts.no_start(config) if code is None and config else None
            if why:
                raise Stopped("%s: %s was stopped, and is run again after it" % (why, what))
        return code
    finally:                                      # what it left in the background too
        versions.end(p)


def _named(folder, *each, env=None, data=b"", config=None):
    """The files that git names of a folder, a list for each command; one that is no UTF-8 as it can be written. As the space's own code
    (bin/spacecode.py): its repository's settings may name commands that git runs (core.fsmonitor, a filter). Raises Wrong where git cannot say."""
    import versions
    out = tempfile.mkdtemp(prefix="factory-git-")
    try:
        line = "\n".join("git -C %s -c core.fsmonitor=false %s > %s || exit" % (shlex.quote(folder), shlex.join(args), shlex.quote(os.path.join(out, str(n)))) for n, args in enumerate(each))
        with open(os.path.join(out, "in"), "wb") as h:
            h.write(data)
        with open(os.path.join(out, "in"), "rb") as h, open(os.path.join(out, "said"), "w+b") as err:
            code = _waited(subprocess.Popen([sys.executable, versions.SPACECODE, "bash", "-c", line], stdin=h, stdout=err, stderr=err, env=dict(os.environ, **env or {}),
                                            start_new_session=True), GIT_SECONDS, config, "git's reading of %s" % folder)
            err.seek(0)
            why = err.read().decode("utf-8", "replace").strip()[:200] if code is not None else "it took longer than %d minutes, and a command of its settings may hang" % (GIT_SECONDS // 60)
        if code != 0:
            raise Wrong("git cannot say what %s holds: %s" % (folder, why))
        said = []
        for n in range(len(each)):
            with open(os.path.join(out, str(n)), "rb") as h:
                said.append([p for p in h.read().decode("utf-8", "backslashreplace").split("\0") if p])
        return said
    finally:
        shutil.rmtree(out, ignore_errors=True)


def _compared(folder, config=None):
    """[(a repository: "" for the folder's own, or a submodule's path in it, its changed files, those in no commit, those it ignores)], as the disk
    stands against the commit: with a list of git's made for it, so that nothing it was told to overlook, or to leave out of a status, is. Ignored is
    what the repository itself says: what this user or this clone alone ignores is in no other."""
    index = tempfile.mkdtemp(prefix="factory-index-")
    try:
        env, own = {"GIT_INDEX_FILE": os.path.join(index, "index")}, ("--exclude-per-directory=.gitignore", "-z", "--", ".", ":(exclude).claude", ":(exclude).factory", ":(exclude)CLAUDE.md")
        _, changed, loose, ignored, kept = _named(
            folder, ("read-tree", "HEAD"), ("-c", "core.fileMode=true", "diff", "--name-only", "--ignore-submodules=dirty", "-z", "HEAD"),
            ("ls-files", "-o", *own), ("ls-files", "-o", "-i", *own), ("ls-files", "-s", "-z"), env=env, config=config)
        parts = [l.split("\t", 1)[1] for l in kept if l.startswith("160000 ")]
        out = [("", changed, *_by_its_own_word(folder, loose, ignored, {l.split("\t", 1)[1] for l in kept}, env, config))]
    finally:
        shutil.rmtree(index, ignore_errors=True)
    for p in parts:
        there = os.path.join(folder, p)
        if os.path.lexists(os.path.join(there, ".git")):
            out += [(os.path.join(p, sub) if sub else p, *rest) for sub, *rest in _compared(there, config)]
        elif os.path.isdir(there) and os.listdir(there):          # files, and no repository of theirs to hold them against
            out[0][1].append(p)
    return out


def _by_its_own_word(folder, loose, ignored, kept, env, config=None):
    """(the files in no commit, those ignored), each ignored by a .gitignore that is itself in no commit counted with the first, past what a tool
    made and marked so: no clone has that .gitignore either."""
    if not any(os.path.basename(p) == ".gitignore" for p in ignored):
        return loose, ignored
    said, = _named(folder, ("-c", "core.excludesFile=" + os.devnull, "check-ignore", "--no-index", "-v", "-z", "--stdin"), env=env, config=config,
                   data="".join(p + "\0" for p in ignored).encode("utf-8", "surrogateescape"))
    by = {}
    for where, _, _, p in zip(*[iter(said)] * 4):
        made = os.path.dirname(where)
        by[p] = where in kept or os.path.basename(where) == ".gitignore" and bool(made) and (os.path.basename(made) in MARKED or any(
            os.path.exists(os.path.join(folder, made, n)) for n in ("CACHEDIR.TAG", "pyvenv.cfg")))
    return loose + [p for p in ignored if not by.get(p)], [p for p in ignored if by.get(p)]


def ignored_code(s, config=None):
    """Python that stands in a space's folder and that its repository ignores, past environments and what a build leaves: what passes with it may not
    pass in a clone. A repository inside it, or a link to a folder, is named as one."""
    out = []
    try:
        got = _compared(s["dir"], config)
    except Stopped:
        raise
    except Wrong as problem:                      # what its suite did to it, an hour's run long: told, not lost
        return [str(problem)]
    for p in [os.path.join(sub, p) for sub, _, _, ignored in got for p in ignored]:
        whole, parts = os.path.join(s["dir"], p), p.rstrip("/").split("/")
        folder = os.path.isdir(whole)
        if (folder and any(n.endswith(".py") for _, _, names in os.walk(whole) for n in names) or not folder and p.endswith(".py")) and not any(
                x.startswith(".") or x in MADE for x in parts[:len(parts) - (not folder)]) and not any(
                os.path.exists(os.path.join(s["dir"], *parts[:n], "pyvenv.cfg")) for n in range(1, len(parts) + 1)):
            out.append(p)
    return sorted(out)[:3]


def not_its_branch(s, before=True, config=None):
    """Why what stands in a space's folder is not its branch as committed, or None. before: the suite has not run yet; what it leaves behind, past code, is its own."""
    import board
    on = board.git(s["dir"], "symbolic-ref", "--quiet", "--short", "HEAD").stdout.strip()
    if on != s["branch"]:
        return "its folder is on %s, not on its branch %s" % (on or "no branch", s["branch"])
    try:
        got = _compared(s["dir"], config)
    except Stopped:
        raise
    except Wrong as problem:
        return str(problem)
    changed = [os.path.join(sub, p) for sub, those, _, _ in got for p in those if sub or not p.startswith((".claude/", ".factory/"))]
    page = os.path.relpath(os.path.realpath(os.path.join(s["dir"], "CLAUDE.md")), os.path.realpath(s["dir"]))        # it may be a link to another
    if page in changed:                            # where a room is its own space, the kit's line stands on top of the page that was there
        was, now = board.git(s["dir"], "show", "HEAD:" + page).stdout, board._read_text(os.path.join(s["dir"], page)) or ""
        if was.strip() and now.endswith(was) and now[:-len(was)].lstrip().startswith("@"):
            changed.remove(page)
    if changed:
        return "its folder has changes in no commit: %s" % ", ".join(changed[:3])
    loose = [os.path.join(sub, p) for sub, _, those, _ in got for p in those if before or p.endswith(".py")]
    return "its folder has files in no commit, which its repository does not ignore: %s" % ", ".join(loose[:3]) if loose else None


def run_suite(config, name, s, seconds=SUITE_SECONDS, plugin=True):
    """One space's whole suite, run as a space's own code: it is nobody in the factory, and nothing it starts outlives it (bin/spacecode.py). -> {"commit", "exit" (None: stopped at the limit), "tests": {node: {"tags", "how"}}, "said": its last lines}"""
    import board
    import together
    import versions
    at = lambda: board.git(s["dir"], "rev-parse", "--short=12", "HEAD").stdout.strip() or None        # noqa: E731
    held, commit = not_its_branch(s, before=plugin, config=config), at()          # without the plugin: a second run, right after the first
    if held:                                      # what would pass there is in no commit of its branch
        return {"commit": commit, "exit": None, "tests": {}, "said": "", "held": held}
    folder = tempfile.mkdtemp(prefix="factory-suite-")
    out, log = os.path.join(folder, "outcomes"), os.path.join(folder, "log")
    env = dict(environment(config, s["room"]), KIT_OUTCOMES=out, PYTHONPATH=os.path.join(KIT, "testing"), PYTHONDONTWRITEBYTECODE="1",
               PYTEST_PLUGINS="factory_outcomes")
    if plugin:
        env["PYTHONUSERBASE"] = user_base(os.path.join(folder, "user"), own="CONDA_PREFIX" in env)
    else:
        env.pop("PYTEST_PLUGINS")
    try:
        with open(log, "wb") as h:
            p = subprocess.Popen([sys.executable, versions.SPACECODE, "bash", "-c", (command if plugin else lambda said, first: first + said)(s["test"], activation(env.get("CONDA_PREFIX") if config.agents[s["room"]]["env"] == "auto" else config.env_name(s["room"])))], cwd=s["dir"], env=env, stdin=subprocess.DEVNULL, stdout=h, stderr=h, start_new_session=True)
            code = _waited(p, seconds, config, "the suite of %s" % name)
        now = at()                                # the room may work there meanwhile: what passed is then no commit's. Before the factory's
        why = "it went from %s to %s" % (commit, now) if now != commit else None if together.alone(config) else not_its_branch(s, before=False, config=config)       # first start, a file changed is the suite's own doing
        if why:
            return {"commit": commit, "exit": None, "tests": {}, "said": "", "held": "its folder changed while its suite ran: %s" % why}
        tests, ends = {}, []
        for n in sorted(os.listdir(folder)):
            if n.startswith("outcomes."):
                found, runs = [], []              # one process may run pytest more than once: each run begins and ends with a line of its own
                with open(os.path.join(folder, n), encoding="utf-8") as h:
                    for line in h:
                        with contextlib.suppress(ValueError):               # the last one of a run that was stopped
                            t = json.loads(line)
                            if "test" in t:
                                found.append(((t["root"], t["test"]), t))
                            elif "began" in t:
                                runs.append(False)
                            elif runs:
                                runs[-1] = t.get("ended") in (0, 1, 5)        # to its own end, whatever the command around it says
                ends += runs or [False]
                here = os.path.realpath(s["dir"])
                for (root, node), t in found:         # a test's lines, in one run, two or two files: the worst counts
                    path, _, name = node.partition("::")
                    name = re.sub(r"@[^\[\]]*$", "", name)               # no group of pytest-xdist's; and named by its file from the space's folder, whatever pytest calls its root
                    file = os.path.normpath(t.get("file") or os.path.join(root, path))
                    if not file.startswith(here + os.sep):
                        continue                      # a pytest that a test started, on files of its own
                    was = tests.setdefault("%s::%s" % (os.path.relpath(file, here), name), {"tags": [], "how": "left"})
                    if t.get("at") and t["at"][0].startswith(here + os.sep):
                        at = "%s::%s" % (os.path.relpath(t["at"][0], here), t["at"][1])
                        if _own(at) != _own("%s::%s" % (os.path.relpath(file, here), name)):          # written elsewhere: in a base class, or a helper
                            was["at"] = at
                    was["tags"] = sorted(set(was["tags"]) | set(t["tags"]))
                    was["how"] = max(was["how"], t["how"], key=WORST.index)
        left = {n: tests.pop(n)["tags"] for n in [n for n, t in tests.items() if t["how"] == "left"]}         # tagged, found, and never run
        with open(log, "rb") as h:
            text = h.read().decode("utf-8", "replace")
        said = text[-4000:].strip().splitlines()[-3:]
        if plugin and code and not tests and "No module named 'factory_outcomes'" in text:
            got = run_suite(config, name, s, seconds, plugin=False)           # its own PYTHONPATH, set where the kit cannot reach
            return dict(got, blind=True)
        return {"commit": commit, "exit": code, "tests": tests, "left": left, "ended": code is not None and bool(ends) and all(ends), "ignored": ignored_code(s, config), "said": " / ".join(said)[:300]}
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def suites(config, now=None, run=run_suite):
    """Each space's suite, run once and written down as it ends; then what they say of each requirement. -> lines"""
    import board
    import restarts
    new = config.vault_dir
    done = read(new)
    if done is None:
        return ["nothing was taken in"]
    ran = done.setdefault("suites", {})
    for name, s in sorted(config.spaces.items()):
        if name in ran and told(ran[name]):              # one that was not is run each time the step is asked for
            continue
        why = restarts.no_start(config)          # a halt, or the owner's down
        if why:
            raise Wrong("%s: the suites go on after it, from %s" % (why, name))
        got = run(config, name, s) if s["test"] else {"commit": None, "exit": None, "tests": {}, "said": "", "none": True}
        got["tagged"], got["unread"] = _tags(config, name), _unread(config, name)
        with board.locked(new):
            done = read(new)                         # as it is now: an hour may have gone
            ran = done.setdefault("suites", {})
            if got.get("held") and (ran.get(name) or {}).get("tests"):          # what an earlier run of it proved is no less so
                got = dict(ran[name], again=got["held"])
            ran[name] = got
            done["judged"] = None
            board.write_files(new, {BEFORE: _dump(done)}, "board: the suite of %s run once (kit)" % name)
    if not done.get("judged"):
        with board.locked(new):
            done = read(new)
            done.setdefault("suites", {})
            came = done.setdefault("came", {k: done[k] for k in ("requirements", "pile")})          # as it was before any suite: judged from there each time
            done.update(json.loads(json.dumps(came)))
            judge(config, done)
            done["judged"] = time.time() if now is None else now
            import sorting
            page = {sorting.PAGE: sorting.page(board.load(new), done, sorting.read(new))} if os.path.exists(os.path.join(new, sorting.SORTED)) else {}
            board.write_files(new, dict(page, **{BEFORE: _dump(done)}), "board: what the suites prove (kit)")
    return suite_lines(done)


def _own(test):
    """A test's file and its name in it, its class with it: no parameters, no group."""
    path, _, name = test.partition("::")
    return path, re.split(r"[\[@]", name)[0]


def told(got):
    """Whether a suite ran to its end, and each of its tests said how it went."""
    return bool(got["tests"]) and got.get("ended", got["exit"] in (0, 1)) and not any(got.get(k) for k in ("held", "blind", "none"))


def judge(config, done):
    """What the suites say of each requirement the older record called proven, or not: proven here, by a test that passed; else not, and the
    planner's to sort. One an unfinished older task names stays not proven, whatever passes."""
    import specreqs
    new = config.vault_dir
    known = set(done["requirements"])
    old = dict(done.get("proves") or {}, **specreqs.old_tags(new, known))          # a tag that is computed is on no page: only the run says it
    clash, passed = set(done.get("clash") or []), set()          # a test with a tag of clash is of an older requirement, which the vault settles
    of = lambda tag: () if tag in clash else old.get(tag, (tag,))          # noqa: E731
    set_aside(done, ())                           # as it was before any was closed: judged from there
    how, tests = {}, {}
    for name, got in done["suites"].items():
        for node, t in got["tests"].items():
            passed |= set(t["tags"]) if t["how"] == "passed" else set()
            for tag in t["tags"]:
                for rid in of(tag):
                    if t["how"] != "failed" and tag in done["requirements"].get(rid, {}).get("stale", ()):
                        continue                  # of the words before
                    how.setdefault(rid, set()).add(t["how"])
                    if t["how"] == "passed":
                        tests.setdefault(rid, []).append((name, node, got["commit"]))
    seen = {name: {_own(x) for t, g in got["tests"].items() for x in (t, g.get("at") or t)} | {_own(t) for t in got.get("left") or {}} for name, got in done["suites"].items()}
    pile, short = done["pile"], []                 # short: the suites that did not run to their end
    for name, got in sorted(done["suites"].items()):
        failed = sorted(n for n, t in got["tests"].items() if t["how"] == "failed" and not any(r in known for tag in t["tags"] for r in of(tag)))
        if got.get("none"):
            why = "it has no test command: nothing of it is proven here"
        elif got.get("held"):
            why = "its suite was not run: %s" % got["held"]
        elif got.get("blind"):
            why = "its command ends with exit %s, and sets PYTHONPATH where the kit's plugin is not found: no test could be told apart, so none proves " \
                "anything here. Adding $PYTHONPATH to what it sets mends that: %s" % (got["exit"], got["said"])
        elif got["exit"] is None:
            why = "its suite was stopped at its time limit, %d tests done: %s" % (len(got["tests"]), got["said"])
        elif not got["tests"]:
            why = "its suite did not run (exit %d): %s" % (got["exit"], got["said"])
        elif not told(got):
            why = "its command ends with exit %d, %d tests done: %s" % (got["exit"], len(got["tests"]), got["said"])
        elif failed:
            why = "%d tests that prove no requirement fail: %s" % (len(failed), ", ".join(failed[:3]))
        elif got["exit"] and not any(t["how"] == "failed" for t in got["tests"].values()):
            why = "no test of it fails, and its command ends with exit %d: %s" % (got["exit"], got["said"])
        else:
            why = None
        blind = [f for f in got.get("unread") or [] if told(got) and f not in {p for p, _ in seen[name]}]
        if blind:
            why = (why + "; " if why else "") + "files whose tags are no plain text were not run, so what they prove is not known: %s" % ", ".join(blind[:3])
        if got.get("ignored") and got["tests"]:
            why = (why + "; " if why else "") + "it ran beside code that its repository ignores, so what passes may not pass in a clone: %s" % ", ".join(got["ignored"])
        if why is None:
            continue
        mark = why.replace(": " + got["said"], "") if got.get("said") else why
        pile.append(suite_item(name, why, re.sub(r", [0-9]+ tests done", "", mark)))
        if not told(got):
            short.append(pile[-1])
    fell = []                                      # [(an item of the pile, a requirement it is about that a test here fails)]
    for rid, r in done["requirements"].items():
        f = r.get("free") or r                    # beside an unfinished task: as it stands but for that
        alone = f is r or r.get("spoken")         # whose own item is on the pile, if it is to be
        waits, was, said = f.get("changed") or r.get("waits"), f["state"], how.get(rid, set())
        # the spaces with a test of it that was not run: past the end of a run that broke off, left out by the command, or in a run never begun
        there = [n for n, got in sorted(done["suites"].items()) if any(rid in of(t) for tags in (got.get("left") or {}).values() for t in tags) or any(
            _own(x) not in seen[n] for t, where in (got.get("tagged") or {}).items() if rid in of(t) for x in where)]
        if r.get("out"):                          # no test proves what the spec has no more
            if said or there:
                why = "%s, and %s" % (f["why"], "its tests are still here: %s" % ", ".join(sorted({"%s: %s" % (n, t) for n, t, _ in tests.get(rid, [])})[:3]) if rid in tests else
                                      "a test of it is still here" if said else "a test of it is still here, and was not run: %s" % ", ".join(there))
                if alone:
                    pile.append(requirement_item(rid, why))
                else:
                    f["item"] = why
            continue
        halfway = said and there
        lacks = sorted(set(r.get("needs") or ()) - passed)
        if "passed" in said and not halfway and not lacks and all(passed & set(x) for x in r.get("gone") or ()) and not set(r.get("owed") or ()) - passed and not said & {"failed", "pending", "skipped"}:
            r["here"] = sorted({"%s: %s" % (n, t) for n, t, _ in tests[rid]})
            r["commits"] = sorted({c for _, _, c in tests[rid] if c})
            if waits:
                continue                          # they are of the words before
            pile[:] = [x for x in pile if (x["kind"], x["id"]) != ("requirement", rid)]
            if f is not r:
                f["item"] = None
            f.update(state="proven", tests=sorted({t for _, t, _ in tests[rid]}))
            f.pop("why", None)
            continue
        if "failed" in said and (f is not r or waits):          # an older task, or a change, is on the list for it already, and says so
            r["why"] += "; a test of it fails here"
            fell += [(x, rid) for x in pile if rid in x["requirements"] and x["kind"] not in ("requirement", "suite")]
        if f.get("check") and not said and not there or r.get("over") and "failed" not in said:           # signed off there: only a test that fails says otherwise
            continue
        f["state"] = "not proven"
        if "failed" in said:
            why = "a test of it fails here"
        elif "skipped" in said:
            why = "a test of it waits for the owner's run, or is skipped"
        elif "pending" in said:
            why = "a test of it is on the pending list"
        elif halfway:
            why = "not every test of it was run"
        elif lacks and said:
            why = "it was proven there by %s too, and no test that ran here carries that tag" % ", ".join(lacks)
        elif was == "proven":
            why = "no test that ran here carries its tag"
        else:
            why = None
        if not alone:
            unseen = there or (sorted(x["space"] for x in short) if was == "proven" and not said else [])
            if unseen and "failed" not in said and not f.get("item"):         # those suites' items say it, for all of them
                f.update(why=waits or (why if said else "the run did not come to its tests"), suites=unseen)
                continue
            if why:
                f["why"] = "; ".join(w for w in (waits, why) if w)
                if f.get("item") or "failed" in said or there or was == "proven":
                    f["item"] = "; ".join(w for w in (f.get("item"), why) if w)
            continue
        if waits and ("failed" in said or not there):
            continue
        if why and not waits:
            f["why"] = why
        at = next((x for x in pile if (x["kind"], x["id"]) == ("requirement", rid)), None)
        if at:
            at["why"] += "; " + why if why else ""
        elif "failed" in said:
            pile.append(requirement_item(rid, why))
        elif there:                               # one thing for them all: the suite whose run left out a test of it
            for n in there:
                _under(pile, n)["requirements"].append(rid)
        elif was == "proven" and not said and short:         # its test may be there: that suite's own line says it, for all of them
            for x in short:
                x["requirements"].append(rid)
        elif was == "proven":
            pile.append(requirement_item(rid, why))
    for x in [x for x in pile if any(x is y for y, _ in fell)]:
        rids = [rid for y, rid in fell if y is x]
        x["fails"] = rids                         # new ones ask again of one that was sorted (sorting._settled)
        x["why"] += "; a test fails here of %s%s" % (", ".join(rids[:3]), " and %d more" % (len(rids) - 3) if rids[3:] else "")
    import board
    import sorting
    set_aside(done, sorting.closed_keys(board.load(new), sorting.read(new)))


def _under(pile, name):
    """The item of a suite, made where it has none."""
    x = next((x for x in pile if (x["kind"], x["space"]) == ("suite", name)), None)
    if x is None:
        x = suite_item(name, LEFT_OUT)
        pile.append(x)
    return x


def set_aside(done, closed):
    """closed: the names of the items of the pile that nobody works. A requirement that unfinished older tasks named stands as it does without
    them (beside) once each is closed, on the list by itself where it is to be. Once the owner puts one of those back, it is held again.
    -> whether anything changed."""
    changed, pile = False, done["pile"]
    kinds = {x["id"]: x["kind"] for x in pile if x["kind"] in BESIDE}
    for rid, r in done["requirements"].items():
        f = r.get("free")
        if not f:
            continue
        over = lambda names: {"%s %s" % (kinds.get(t, "task"), t) for t in names} <= set(closed)          # noqa: E731
        free = over(r["open"])
        if free != ("held" in r):
            now = f if free else r["held"]
            was = {k: r.pop(k) for k in STANDING if k in r}
            r.pop("held", None)
            r.update({k: now[k] for k in STANDING if k in now}, **({"held": was} if free else {}))
            changed = True
        alone = free or bool(r.get("for")) and over(r["for"])          # what only speaks of it goes on, and no task is for it: on the list by itself
        if alone == ("apart" in r):
            continue
        there = any((x["kind"], x["id"]) == ("requirement", rid) for x in pile)
        if alone:
            r["apart"] = bool(f.get("item")) and not there
            if r["apart"]:
                pile.append(requirement_item(rid, f["item"]))
            for n in f.get("suites") or []:
                _under(pile, n)["requirements"].append(rid)
        else:
            if r.pop("apart"):
                pile[:] = [x for x in pile if (x["kind"], x["id"]) != ("requirement", rid)]
            for x in [x for x in pile if x["kind"] == "suite" and x["space"] in (f.get("suites") or [])]:
                x["requirements"].remove(rid)
                if not x["requirements"] and x["why"] == LEFT_OUT:
                    pile.remove(x)
        changed = True
    return changed


def suite_lines(done):
    out = []
    for name, got in sorted(done["suites"].items()):
        n = [t["how"] for t in got["tests"].values()]
        out.append("%s: %s" % (name, "no test command" if got.get("none") else "not run, as %s; mended, `factory step suites` runs it" % got["held"] if got.get(
            "held") else "it did not run" if not n else "%d passed, %d failed, %d skipped or pending" % (
            n.count("passed"), n.count("failed"), len(n) - n.count("passed") - n.count("failed"))) + (
                "; not run again, as %s" % got["again"] if got.get("again") else ""))
    states = [r["state"] for r in done["requirements"].values()]
    return out + ["%d of %d requirements proven here" % (states.count("proven"), len(states)), "%d things for the planner to sort, %d for the vault" % (
        len(done["pile"]), len(done["vault"]))]


# ---------------------------------------------------------------- `factory board before`

def for_vault(done):
    """What only the vault can settle, a line each: the brief's third kind of older requirement."""
    if not done["vault"]:
        return []
    return ["for the vault to settle, each: it is one of the spec's, the spec lacks it, or it is dropped, with the reason:"] + ["  %s, of %s%s%s%s" % (
        x["id"], x["task"], " (%s)" % x["title"] if x.get("title") else "", ": " + x["text"] if x.get("text") else "", "; " + x["why"] if x.get("why") else "")
        for x in done["vault"]]


def show(vault, name=None):
    """What the older factory had by that name, read from the commit taken in; with no name, what was taken in. -> lines, [] for no such name."""
    done = read(vault)
    if done is None:
        return ["no project was taken in"]
    if name is None:
        return ["taken in on %s from %s, at %s" % (done["day"], done["from"]["vault"], done["from"]["commit"][:12])] + lines(done) + [
            "the letters and the old figures are in the older factory's own folders: the owner reads them there",
            "one older item: factory board before <its older name>, or a page's path"] + for_vault(done)
    files = files_of(vault, done["from"]["commit"])
    pages = [p for p in files if p.endswith(".md") and not any(w[0] in "_." for w in p.split("/"))]        # no agent's own page (_roots/)
    paths = [p for p in files if is_record(p) and os.path.basename(p)[:-5] == name] or [p for p in pages if p in (name, name + ".md")] or [
        p for p in pages if os.path.basename(p)[:-3] == name]
    if not paths:
        return []
    if len(paths) > 1:
        return ["the older factory had %d pages of that name; name one by its path:" % len(paths)] + sorted(paths)
    data = blobs(vault, [files[paths[0]][1]])[files[paths[0]][1]].decode("utf-8", "replace")
    if not is_record(paths[0]):
        return data.rstrip("\n").split("\n")
    item, kind = json.loads(data), paths[0].split("/")[2]
    out = ["%s, one of the older factory's %s" % (name, KINDS[kind])]
    if name in done["names"]:
        out.append("here it is %s" % done["names"][name])
    if item.get("body") is not None:
        out += ["%s: %s" % (k, v if isinstance(v, str) else ", ".join(map(str, v))) for k, v in (item.get("front") or {}).items() if v]
        for b in item["body"]:
            out += b.get("text") or []
            for r in b.get("requirements") or []:
                out += [r["raw"]] if "raw" in r else ["- %s ^%s" % (r["text"], r["id"])] + list(r.get("lines") or [])
        out += ["- " + l for l in item.get("log") or []]
        if kind == "tasks":
            recs = [p for p in files if p.startswith(OLD_RECORD + "orders/") and is_record(p)]
            got = blobs(vault, [files[p][1] for p in recs])
            mine = [o for o in (json.loads(got[files[p][1]]) for p in recs) if o.get("task") == name]
            out += ["order %s: %s, %s" % (o.get("id"), o.get("agent") or "-", o.get("status")) for o in sorted(mine, key=lambda o: naming_key(o.get("id") or ""))]
        return out
    return out + json.dumps(item, indent=1, ensure_ascii=False).split("\n")
