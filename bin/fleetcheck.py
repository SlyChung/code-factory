"""fleetcheck.py -- `factory check vault [path ...] [--json]`: a vault checked against method/spec-system.md (v12); and
`factory check vault --ready <goal> [--json]` (v14): whether a goal may open (method/working-with-the-owner.md).

Read-only: it reads the vault, the names of the files in the mail folder (for holds, never a letter) and the factory's
settings, and it prints. The inspector runs it to prove a vault chore (`check:: vault` on a requirement), the vault
before reporting one, the owner any time. The notes are parsed by bin/vaultnotes.py, the monitor's parser.

What it checks, each failure one line: the note's path in the vault, the line, the rule, what was found.
  layout.*      the kit's pages and folders exist (factory_config.VAULT_PAGES, VAULT_FOLDERS); nothing else at the top
                but the roots folder, .git, .obsidian, .gitignore, and the vault agent's own CLAUDE.md and .claude when
                its directory is the vault's (and vault.rules_page, may_do_page or index_page when they name a page
                there). v15.2 (method/vault-layout.md): one level of folders, a goal's ID in Board/Tasks/, Conformance/,
                Questions/ (or Later) and Decisions/ (or Before phases), a system area in Specs/ (no number for order),
                none in Board/Goals/ or Specs/Interfaces/ (layout.folder); a task or conformance note filed under its
                goal (layout.goal); a decision under a goal that had started on the day it was first committed
                (layout.decision-goal, from the vault's git history)
  spec.*        a spec page has `type` and `tags` and no `status`, `version` or `source`; every `##` section has a
                `state:: planned|built|pending ... ^block-id` line directly under its heading; a pending section has a
                `> [!pending] [[<task>]]` callout naming a task on the board, a planned or built one none; a built or
                pending section names its tasks (`tasks::`), each on the board and done
  block.duplicate  a block ID is on one line of the whole vault
  board.*       a goal or task note reads as the monitor reads it (its reasons); a requirement line is `- <one
                sentence> ^<note id>-r<n>`; a task's builds name sections that exist, and a chore has none; goal,
                waits_for, replaces, after and spec resolve; a `check:: vault · <path> ...` line names notes of the
                vault; no `after:` loop; at most one goal working or ready for
                review; a goal's `setup::` block has the shape spec-system.md gives (board.setup, v14)
  decision.*    a note in Decisions/ is named `D-<nnnn> <Title>` and has `type: decision`
  question.type a note in Questions/ has `type: question`
  link.*        every wikilink resolves, to a note by title and to a block on it by `#^block`; a link names a block,
                never a heading; a title names one note (a board ID names its board note, not its conformance
                note, which takes the same name by design); no link into Design/ from outside it; a task's `holds:` link
                names a file in the mail folder, not in a handled/ folder
  cap           capcheck's caps (hooks/capcheck/capcheck.py)
Findings (v15.2), reported but never failing: a note not filed in a folder yet (layout.ungrouped), a link by path
(layout.path-link). v16.2: a decision note with no `by:` (decision.by; `by: vault` with `by_default: true` is the
marked default), an interface page without sections headed Shapes, Examples and Failure behaviour, each with a body
(interface.contract), a spec section linking an open question (section.question), and a section outside
Specs/Interfaces/ linking an interface page its `contracts::` does not name (section.contracts). A board note is found by its ID flat or in its goal's folder, so a vault part-way through its
move checks as it did before.
  note.missing  a path given on the command line is no note of the vault
--ready <goal>: its readiness review (Design/<goal> readiness review.md) settled and signed off, and every section its
tasks build, every section the review lists (v16.2: a checkbox item, or an item under a heading that starts
"Sections"), and every contract those sections name ready: ready.goal, ready.after, ready.reviewed, ready.setup,
ready.requirements, ready.contract, ready.question (a link to an open question, or an open question in
Questions/<goal>/; a question with a `settled::` line is settled), ready.approved, ready.review, ready.item, ready.listed,
ready.gaphunt (v17.1: a review with no `## Gap hunt`, while its goal is planned: once working, none is asked). The write fence runs it on the vault's edit that would open the
goal or one of its tasks, and refuses while it reports anything. With paths, only the failures in those notes are
reported; the whole vault is still read, so their links resolve.
Text inside code (``` fences and `spans`) is not read as links, headings or block IDs.

Exit 0 when everything passes, 1 when anything fails, 2 when the settings cannot be read or a path lies outside the
vault. Standard library only.
"""
import datetime
import json
import os
import re
import sys

BIN = os.path.dirname(os.path.realpath(__file__))
KIT = os.path.dirname(BIN)
for _p in (BIN, os.path.join(KIT, "hooks"), os.path.join(KIT, "hooks", "capcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import vaultnotes as vn  # noqa: E402

TOP_ALWAYS = (".git", ".obsidian", ".gitignore")
AGENT_OWN = ("CLAUDE.md", ".claude", ".factory")   # v17.8: .factory/ holds the agent's own handoff note
RETIRED_KEYS = ("status", "version", "source")
CURRENT = ("working", "ready for review")
WIKILINK_RE = re.compile(r"!?\[\[([^\[\]\n]*?)\]\]")
BLOCK_RE = re.compile(r"(?:^|\s)\^([A-Za-z0-9-]+)\s*$")
HEADING2_RE = re.compile(r"^##\s+\S")
HEADING_RE = re.compile(r"^#{1,2}\s+\S")
CALLOUT_RE = re.compile(r"^>\s*\[!pending\]")
ITEM_RE = re.compile(r"^-\s+")
DECISION_RE = re.compile(r"D-[0-9]{4} \S.*")
SENTENCE_BREAK_RE = re.compile(r"[.?!]\s+[A-Z0-9]")
MAX_FOUND = 120
# v15.2 (method/vault-layout.md): the folders a goal's notes are filed in, and the other names allowed there
GROUPED = {"Board/Tasks": (), "Conformance": (), "Questions": ("Later",), "Decisions": ("Before phases",)}
UNGROUPED_TOPS = ("Board/Tasks", "Conformance", "Questions", "Decisions", "Specs")
SETTLED_RE = re.compile(r"^settled::\s*\[\[")


class Refused(Exception):
    """The check cannot run as asked (a path outside the vault); nothing is read past it."""


def shown(text):
    """What was found, written out so a note's text never reaches a terminal raw, and cut short."""
    import fleetruns
    out = fleetruns.shown(text)
    return out if len(out) <= MAX_FOUND else out[:MAX_FOUND - 1] + "…"


class Note:
    """One .md file of the vault: its lines, the lines with code blanked out, and its front matter's lines."""

    def __init__(self, rel, path, text=None):
        self.rel, self.path, self.title = rel, path, os.path.basename(rel)[:-3]
        self.error = None
        try:
            self.text = vn.read_note(path) if text is None else text      # text: a write not yet made (the fence's gate)
        except vn.Malformed as e:
            self.text, self.error = "", str(e)
        self.lines = self.text.split("\n")
        self.plain = plain_lines(self.lines)
        self.fm_end = None                     # the index of the closing `---`, or None when there is no front matter
        if self.lines and self.lines[0].strip() == "---":
            self.fm_end = next((i for i in range(1, len(self.lines)) if self.lines[i].strip() == "---"), None)
        self.blocks = {}                       # block id -> line number
        for i, line in enumerate(self.plain):
            if self.in_front_matter(i):
                continue
            m = BLOCK_RE.search(line)
            if m:
                self.blocks.setdefault(m.group(1), i + 1)

    def in_front_matter(self, i):
        return self.fm_end is not None and i <= self.fm_end

    def key_line(self, key):
        """The line number of a front-matter key, or 1."""
        if self.fm_end is not None:
            for i in range(1, self.fm_end):
                if re.match(r"^%s\s*:" % re.escape(key), self.lines[i]):
                    return i + 1
        return 1

    def props(self):
        """-> the front matter, or raises vn.Malformed."""
        return vn.front_matter(self.text)[0]


def plain_lines(lines):
    """The lines with fenced code blanked and inline code spans removed."""
    out, fence = [], None
    for line in lines:
        s = line.strip()
        if fence:
            out.append("")
            if s.startswith(fence):
                fence = None
            continue
        if s.startswith("```") or s.startswith("~~~"):
            fence = s[:3]
            out.append("")
            continue
        out.append(re.sub(r"`[^`]*`", "", line))
    return out


def field_links(line, key):
    """The link targets of one `key::` field of a state line, up to the next field or the block ID."""
    if key + "::" not in line:
        return []
    part = re.split(r"\s·\s|\s\^", line.split(key + "::", 1)[1], maxsplit=1)[0]
    return [m.group(1).split("|")[0].strip() for m in WIKILINK_RE.finditer(part)]


class Check:
    def __init__(self, config, overrides=None):
        self.config = config
        self.overrides = dict(overrides or {})   # {rel: text}: notes as a write would leave them (v14, the fence's gate)
        self.vault = os.path.realpath(config.vault_dir)
        self.failures = []
        self.findings = []                     # v15.2: reported, never failing (layout.ungrouped, layout.path-link)
        self.board_rel = {}                    # a goal's or task's ID -> the rel of its note, flat or in its goal's folder
        self.notes = {}                        # rel -> Note
        self.files = {}                        # a file's name (not a note) -> [rel]
        self.titles = {}                       # title -> [rel]
        self.goals, self.tasks = {}, {}        # id -> parsed, as the monitor parses them
        self.marks, self.generated = {}, {}     # v17.7: page title -> {block: mark}; a generated name -> (rel, line)
        self.requirement_ids = set()

    def fail(self, path, line, rule, found):
        self.failures.append({"path": path, "line": line, "rule": rule, "found": shown(found)})

    def find(self, path, line, rule, found):
        self.findings.append({"path": path, "line": line, "rule": rule, "found": shown(found)})

    # ------------------------------------------------------------------ reading
    def read(self):
        for top, dirs, files in os.walk(self.vault, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for f in sorted(files):
                if f.startswith("."):
                    continue
                path = os.path.join(top, f)
                rel = os.path.relpath(path, self.vault).replace(os.sep, "/")
                if f.endswith(".md"):
                    note = self.notes[rel] = Note(rel, path, self.overrides.pop(rel, None))
                    self.titles.setdefault(note.title, []).append(rel)
                    if note.error:
                        self.fail(rel, 1, "note.unreadable", note.error)
                else:
                    self.files.setdefault(f, []).append(rel)
        for rel, text in sorted(self.overrides.items()):          # a note the write would create
            note = self.notes[rel] = Note(rel, os.path.join(self.vault, rel), text)
            self.titles.setdefault(note.title, []).append(rel)
        self.overrides = {}

    def under(self, folder):
        prefix = folder.rstrip("/") + "/"
        return [n for rel, n in sorted(self.notes.items()) if rel.startswith(prefix)]

    def resolve(self, name):
        """A link's note: the rel of the one note of that title (a board note before its conformance note), or None."""
        where = self.titles.get(name) or [r for r in self.notes if r[:-3] == name]
        board = [r for r in where if r.startswith(("Board/Goals/", "Board/Tasks/"))]
        if len(where) > 1 and len(board) == 1:
            where = board
        return where[0] if len(where) == 1 else None

    @staticmethod
    def settled(note):
        """v15.2: a question with a `settled::` line naming the decision that settled it is settled; any other, open."""
        return any(SETTLED_RE.match(line) for line in note.plain)

    @staticmethod
    def links_in(note, start, end):
        """[(line, name, fragment)] of the wikilinks on note's lines start to end (code left out)."""
        out = []
        for i in range(start, end):
            for m in WIKILINK_RE.finditer(note.plain[i]):
                name, _, frag = m.group(1).split("|")[0].partition("#")
                out.append((i + 1, name.strip(), frag.strip()))
        return out

    def spec_sections(self, note):
        """[(block, heading index, end index, state line)] of a page's sections that have a state line."""
        out = []
        for block, line in sorted(self.state_blocks(note).items(), key=lambda kv: kv[1]):
            h = line - 2
            end = next((j for j in range(h + 1, len(note.plain)) if HEADING_RE.match(note.plain[j])), len(note.plain))
            out.append((block, h, end, note.plain[h + 1]))
        return out

    # ------------------------------------------------------------------ 1. layout
    def layout(self):
        import factory_config
        cfg = self.config
        for page in factory_config.VAULT_PAGES:
            if not os.path.isfile(os.path.join(self.vault, page)):
                self.fail(page, 0, "layout.missing", "the kit's page %s is missing" % page)
        for folder in factory_config.VAULT_FOLDERS:
            if not os.path.isdir(os.path.join(self.vault, folder)):
                self.fail(folder + "/", 0, "layout.missing", "the kit's folder %s/ is missing" % folder)
        allowed = set(factory_config.VAULT_PAGES) | {f.split("/")[0] for f in factory_config.VAULT_FOLDERS}
        allowed |= {cfg.layout["roots_dir"]} | set(TOP_ALWAYS)
        for key in ("rules_page", "may_do_page", "index_page"):
            page = cfg.vault.get(key)
            if page and "/" not in page:
                allowed.add(page)
        keeper = cfg.agents[cfg.vault_stem]
        if os.path.realpath(cfg.at_root(keeper["dir"])) == self.vault:
            allowed |= set(AGENT_OWN)
        for name in sorted(os.listdir(self.vault)):
            if name not in allowed:
                shown_name = name + ("/" if os.path.isdir(os.path.join(self.vault, name)) else "")
                self.fail(shown_name, 0, "layout.unknown", "%s is not part of the vault's layout" % shown_name)

    def folders(self, top):
        where = os.path.join(self.vault, top)
        try:
            return [n for n in sorted(os.listdir(where)) if not n.startswith(".") and os.path.isdir(os.path.join(where, n))]
        except OSError:
            return []

    def grouped(self):
        """v15.2 (method/vault-layout.md): at most one level of folders, each a goal's ID (or Later, Before phases) or a
        system area; a task and its conformance note under the task's goal; a decision under a goal that had started."""
        tops = dict(GROUPED, **{"Specs": None, "Board/Goals": False})
        for top, also in sorted(tops.items()):
            for name in self.folders(top):
                if also is False:
                    ok = False
                elif also is None:             # a system area: plain words, no number standing for order
                    ok = not name[:1].isdigit()
                else:
                    ok = name in self.goals or name in also
                if not ok:
                    self.fail("%s/%s/" % (top, name), 0, "layout.folder",
                              "a folder in %s/ that the layout has no place for: %s" % (top, LAYOUT_SAYS[top]))
                    continue
                for inner in self.folders("%s/%s" % (top, name)):     # Specs/Interfaces/ included: contracts are flat
                    self.fail("%s/%s/%s/" % (top, name, inner), 0, "layout.folder",
                              "a folder inside %s/%s/: at most one level of folders" % (top, name))
        for top in UNGROUPED_TOPS:
            for note in self.under(top):
                if "/" not in note.rel[len(top) + 1:]:
                    self.find(note.rel, 0, "layout.ungrouped", "%s is not filed in a folder yet (method/vault-layout.md)"
                              % note.rel)
        for top in ("Board/Tasks", "Conformance"):
            for note in self.under(top):
                parts = note.rel[len(top) + 1:].split("/")
                if len(parts) != 2 or parts[0] not in self.goals:
                    continue
                nid = note.title
                goal = nid if nid in self.goals else self.tasks[nid]["goal"] if nid in self.tasks else None
                if goal is not None and goal != parts[0]:
                    self.fail(note.rel, 0, "layout.goal", "%s belongs to %s, filed under %s" % (nid, goal, parts[0]))
        made = None
        for note in self.under("Decisions"):
            parts = note.rel[len("Decisions/"):].split("/")
            if len(parts) != 2 or parts[0] not in self.goals:
                continue
            started = self.goals[parts[0]].get("started")
            if not started:
                continue
            if made is None:
                made = self.first_committed("Decisions")
            day = made.get(note.rel)
            if day is not None and day < started:
                self.fail(note.rel, 0, "layout.decision-goal", "made on %s, before %s started on %s"
                          % (day, parts[0], started))

    def first_committed(self, folder):
        """-> {rel: the day (the project's) its note was first committed}, following moves; {} without a repository."""
        try:
            from zoneinfo import ZoneInfo
            zone = ZoneInfo(self.config.timezone)
        except Exception:
            zone = datetime.timezone.utc
        return {rel: datetime.datetime.fromtimestamp(t, zone).date().isoformat()
                for rel, t in vn.first_added(self.vault, folder).items()}

    # ------------------------------------------------------------------ 3. the board, read as the monitor reads it
    def board(self):
        for folder, parse, into, depth in ((vn.GOALS, vn.parse_goal, self.goals, 0), (vn.TASKS, vn.parse_task, self.tasks, 1)):
            for note in self.under(folder.replace(os.sep, "/")):
                if note.rel[len(folder) + 1:].count("/") > depth or note.error:
                    continue                   # v15.2: a task flat or in its goal's folder; a goal flat
                nid = note.title
                if nid in self.board_rel:
                    self.fail(note.rel, 1, "board.duplicate", "%s is also %s" % (nid, self.board_rel[nid]))
                    continue
                self.board_rel[nid] = note.rel
                if not vn.ID_RE.fullmatch(nid):
                    self.fail(note.rel, 1, "board.malformed", "the name is not a board ID")
                    continue
                try:
                    into[nid] = parse(note.text, nid)
                except vn.Malformed as e:
                    self.fail(note.rel, 1, "board.malformed", str(e))
                    continue
                for r in into[nid]["requirements"]:
                    self.requirement_ids.add(r["id"])
        for note in self.under("Board/Goals") + self.under("Board/Tasks"):
            if note.title in self.goals or note.title in self.tasks:
                self.requirement_lines(note)
        specs = {n.title: n for n in self.under("Specs")}
        sections = {title: self.state_blocks(n) for title, n in specs.items()}
        owner_steps = {i["id"]: i for g in self.goals.values() for i in (g.get("setup") or []) if i["part"] == "owner"}
        for tid, t in sorted(self.tasks.items()):
            note = self.notes[self.board_rel[tid]]
            if t["goal"] not in self.goals:
                self.fail(note.rel, note.key_line("goal"), "board.resolve", "its goal %s is not on the board" % t["goal"])
            for w in t["waits_for"]:
                if w.startswith("setup:"):           # v17.6 (K4): an owner step in a goal's setup:: block
                    step = owner_steps.get(w[len("setup:"):])
                    if step is None:
                        self.fail(note.rel, note.key_line("waits_for"), "board.resolve",
                                  "waits_for %s: no such owner step in any goal's setup::" % w)
                    elif step["done"] is None and t["state"] != "planned":
                        self.fail(note.rel, note.key_line("state"), "board.waiting",
                                  "is %s, but waits on the owner's step %s, not ticked: a task stays planned until it is"
                                  % (t["state"], step["id"]))
                elif w not in self.tasks:
                    self.fail(note.rel, note.key_line("waits_for"), "board.resolve", "waits_for %s: no such task" % w)
            for r in t["replaces"]:
                if r not in self.requirement_ids:
                    self.fail(note.rel, note.key_line("replaces"), "board.resolve", "replaces %s: no such requirement" % r)
            if t["type"] == "chore" and t["builds"]:
                self.fail(note.rel, note.key_line("builds"), "board.builds", "a chore builds no section")
            elif t["type"] == "task" and not t["builds"]:
                self.fail(note.rel, 1, "board.builds", "a task with no builds: a task with no section behind it is a chore")
            for b in t["builds"] if t["type"] == "task" else []:
                target = "%s#^%s" % (b["page"], b["block"]) if b["block"] else b["page"]
                if b["page"] not in specs:
                    self.fail(note.rel, note.key_line("builds"), "board.builds", "builds %s: no such spec page" % target)
                elif not b["block"]:
                    self.fail(note.rel, note.key_line("builds"), "board.builds", "builds %s: a page, not a section" % target)
                elif b["block"] not in sections[b["page"]]:
                    self.fail(note.rel, note.key_line("builds"), "board.builds", "builds %s: no such section" % target)
        for gid, g in sorted(self.goals.items()):
            note = self.notes[self.board_rel[gid]]
            body_start = (note.fm_end or 0) + 1
            for line, problem in vn.parse_setup(note.lines[body_start:])[1]:
                self.fail(note.rel, body_start + line, "board.setup", problem)
            for a in g["after"]:
                if a not in self.goals:
                    self.fail(note.rel, note.key_line("after"), "board.resolve", "after %s: no such goal" % a)
            for s in g["spec"]:
                if s not in specs:
                    self.fail(note.rel, note.key_line("spec"), "board.resolve", "spec %s: no such spec page" % s)
        self.after_loops()
        self.carried_lines()
        self.owner_runs()
        self.accomplished_tasks()
        self.provisional_decisions()
        current = sorted(gid for gid, g in self.goals.items() if g["state"] in CURRENT)
        if len(current) > 1:
            for gid in current:
                note = self.notes[self.board_rel[gid]]
                self.fail(note.rel, note.key_line("state"), "board.current",
                          "%d goals are working or ready for review: %s" % (len(current), ", ".join(current)))

    def carried_lines(self):
        """v18.5 (K6): each goal's `carried forward::` lines in the first factory's form, naming a task that exists (one
        of another goal carries into that goal, where it lives: the review of #39), a requirement of that task when one
        is named, and a receiving goal that exists."""
        self.chains = vn.carried_chain(self.goals, {tid: t["goal"] for tid, t in self.tasks.items()})
        for gid, g in sorted(self.goals.items()):
            note = self.notes[self.board_rel[gid]]
            start = (note.fm_end or 0) + 1
            items, problems = vn.parse_carried(note.lines[start:])
            for line, problem in problems:
                self.fail(note.rel, start + line, "board.carried", problem)
            for it in items:
                line, task = start + it["line"], it["task"]
                t = self.tasks.get(task)
                if t is None:
                    self.fail(note.rel, line, "board.carried", "carries %s: no such task" % task)
                    continue
                if it["requirement"] and it["requirement"] not in [r["id"] for r in t["requirements"]]:
                    self.fail(note.rel, line, "board.carried", "carries %s, which is not a requirement of %s"
                              % (it["requirement"], task))
                to = vn.receiver(self.goals, gid, it, {tid: t["goal"] for tid, t in self.tasks.items()})
                if to is None:
                    self.fail(note.rel, line, "board.carried", "carries %s to no goal: no one goal's after: names %s; end "
                              "the line `· to [[<goal>]]`" % (task, gid))
                elif to not in self.goals:
                    self.fail(note.rel, line, "board.carried", "carries %s to %s: no such goal" % (task, to))

    def provisional_decisions(self):
        """v18.5 (K1): what the check can see of a provisional decision (bin/provisional.py), and a goal accomplished
        while a decision of its questions, or its tasks' questions, is still provisional (board.provisional)."""
        import provisional
        notes = [n for n in self.under("Questions") + self.under("Decisions") if not n.error]
        got = provisional.from_texts([(n.rel, n.text) for n in notes])
        linked = {}
        for note in self.under(INTERFACES):
            if note.error:
                continue
            for _, name, _ in self.links_in(note, 0, len(note.plain)):
                title = (name or "").split("#")[0].strip()
                if title in got["decisions"]:
                    linked.setdefault(title, note.title)
        enabled = bool((getattr(self.config, "questions", None) or {}).get("provisional", True))
        for rel, field, text in provisional.problems(got, linked, enabled):
            note = self.notes.get(rel)
            self.fail(rel, note.key_line(field) if note else 1, "decision.provisional", text)
        for gid, g in sorted(self.goals.items()):
            if g["state"] != "accomplished":
                continue
            mine = {t for t, task in self.tasks.items() if task["goal"] == gid}
            open_ = sorted(d["title"] for d in got["decisions"].values() if d["provisional"] == "true"
                           and (gid in d["goals"] or mine & set(d["tasks"])))
            if open_:
                note = self.notes[self.board_rel[gid]]
                self.fail(note.rel, note.key_line("state"), "board.provisional",
                          "is accomplished while %s %s provisional: a design session confirms or overturns it first"
                          % (", ".join(open_), "is" if len(open_) == 1 else "are"))

    def received_by(self, gid):
        """{task: the goal it came from} for each task carried into gid."""
        return {task: giver for task, chain in getattr(self, "chains", {}).items() for giver, to, _ in chain if to == gid}

    def carried_from(self, gid, task, requirement=None):
        """True when gid carries the task on (any of its requirements, or the one named)."""
        for giver, _, item in getattr(self, "chains", {}).get(task, []):
            if giver == gid and (requirement is None or item["requirement"] in (None, requirement)):
                return True
        return False

    def accomplished_tasks(self):
        """v18.5 (K6): a goal is accomplished only when each of its tasks, and each it received, is done or carried on
        (`carried forward::`)."""
        for gid, g in sorted(self.goals.items()):
            if g["state"] != "accomplished":
                continue
            got = self.received_by(gid)
            mine = sorted(tid for tid, t in self.tasks.items() if t["goal"] == gid)
            undone = ["%s%s" % (tid, " (received from %s)" % got[tid] if tid in got else "")
                      for tid in mine + sorted(set(got) - set(mine))
                      if tid in self.tasks and self.tasks[tid]["state"] != "done" and not self.carried_from(gid, tid)]
            if undone:
                note = self.notes[self.board_rel[gid]]
                self.fail(note.rel, note.key_line("state"), "board.accomplished",
                          "is accomplished while %s %s not done: carry each to the goal that receives it "
                          "(`carried forward:: [[<task>]] - <why>`) or keep the goal open"
                          % (", ".join(undone), "is" if len(undone) == 1 else "are"))

    def owner_runs(self):
        """v17.6 (K4): a goal is accomplished only when no requirement of it or its tasks waits on the owner (`owner run`
        in its conformance note). A task may be done with one waiting; its goal may not be accomplished."""
        rows = {}
        for note in self.under("Conformance"):
            if note.error:
                continue
            try:
                conf = vn.parse_conformance(note.text, note.title)
            except vn.Malformed:
                continue                                # its own failure is the conformance check's
            rows[note.title] = conf["rows"]
        for gid, g in sorted(self.goals.items()):
            if g["state"] != "accomplished":
                continue
            ids = [gid] + sorted(set(tid for tid, t in self.tasks.items() if t["goal"] == gid) | set(self.received_by(gid)))
            waiting = sorted(r for i in ids for r, row in (rows.get(i) or {}).items() if row.get("result") == "owner run"
                             and not self.carried_from(gid, i, r))          # v18.5 (K6): a carried row waits elsewhere
            if waiting:
                note = self.notes[self.board_rel[gid]]
                self.fail(note.rel, note.key_line("state"), "board.owner_run",
                          "is accomplished while %s wait%s on the owner's run: a goal is accomplished only when none "
                          "waits" % (", ".join(waiting), "s" if len(waiting) == 1 else ""))

    def requirement_lines(self, note):
        """Every top-level item under `## Requirements` is `- <one sentence> ^<note id>-r<n>`."""
        inside = False
        for i, line in enumerate(note.plain):
            if note.in_front_matter(i):
                continue
            if HEADING_RE.match(line):
                inside = line.strip() == "## Requirements"
                continue
            if inside and note.title in self.tasks and vn.CHECK_RE.match(line):
                for path in vn.check_paths(vn.CHECK_RE.match(line).group(1)):
                    if path not in self.notes:
                        self.fail(note.rel, i + 1, "board.check", "check:: vault names %s, no note of the vault" % path)
                continue
            if not inside or not ITEM_RE.match(line):
                continue
            m = vn.REQ_LINE_RE.match(line)
            if not m or not vn.REQ_ID_RE.fullmatch(m.group(2)):
                self.fail(note.rel, i + 1, "board.requirement", "a requirement with no `^%s-r<n>` ID" % note.title)
                continue
            rid, text = m.group(2), m.group(1)
            if not re.fullmatch(re.escape(note.title) + r"-r[0-9]+", rid):
                self.fail(note.rel, i + 1, "board.requirement", "%s is not %s-r<n>" % (rid, note.title))
            if not text.rstrip().endswith((".", "?", "!")) or SENTENCE_BREAK_RE.search(text.rstrip()[:-1]):
                self.fail(note.rel, i + 1, "board.requirement", "%s is not one sentence" % rid)

    def after_loops(self):
        seen, done = [], set()

        def visit(gid):
            if gid in done or gid not in self.goals:
                return
            if gid in seen:
                loop = seen[seen.index(gid):] + [gid]
                note = self.notes[self.board_rel[gid]]
                self.fail(note.rel, note.key_line("after"), "board.after-loop", "after: loops: %s" % " -> ".join(loop))
                return
            seen.append(gid)
            for a in self.goals[gid]["after"]:
                visit(a)
            seen.pop()
            done.add(gid)

        for gid in sorted(self.goals):
            visit(gid)

    # ------------------------------------------------------------------ 2. spec pages
    def state_blocks(self, note):
        """-> {block id: line} of the page's state lines."""
        out = {}
        for i, line in enumerate(note.plain):
            m = vn.STATE_LINE_RE.match(line.strip()) if line.startswith("state::") else None
            if m:
                out[m.group(2)] = i + 1
        return out

    def spec_pages(self):
        for note in self.under("Specs"):
            if note.error:
                continue
            try:
                props = note.props()
            except vn.Malformed as e:
                self.fail(note.rel, 1, "spec.property", str(e))
                props = {}
            for key in ("type", "tags"):
                if props and not props.get(key):
                    self.fail(note.rel, 1, "spec.property", "no `%s` property" % key)
            for key in RETIRED_KEYS:
                if key in props:
                    self.fail(note.rel, note.key_line(key), "spec.retired-key",
                              "`%s` in the front matter: git is the history" % key)
            self.sections(note)
            self.generates(note)

    def generates(self, note):
        """v17.7 (K1): each `generates::` mark has a usable table directly above it and a plain file name ending .json,
        unique in the vault (so an installed file leads back to one mark)."""
        import spectables
        for line, text in spectables.malformed(note.plain):
            self.fail(note.rel, line, "spec.generates", "not `generates:: <name>.json ^block-id`: %s" % text)
        for m in spectables.marks(note.plain):
            self.marks.setdefault(note.title, {})[m["block"]] = m
            if not spectables.name_ok(m["name"]):
                self.fail(note.rel, m["line"], "spec.generates",
                          "generates:: %s: not a plain file name ending .json" % m["name"])
            elif m["name"] in self.generated:
                self.fail(note.rel, m["line"], "spec.generates",
                          "generates:: %s: %s is also generated by %s:%d" % ((m["name"], m["name"]) + self.generated[m["name"]]))
            else:
                self.generated[m["name"]] = (note.rel, m["line"])
            try:
                spectables.table_above(note.plain, m)
            except spectables.NoTable:
                self.fail(note.rel, m["line"], "spec.generates", "generates:: %s: no table directly above it" % m["name"])
            except spectables.Unusable as e:
                self.fail(note.rel, e.line, "spec.generates", "the table generating %s: %s" % (m["name"], e.why))

    def stale_copies(self):
        """v17.7 (K6): each marked table against the kit's record of installed copies: a table whose digest today
        differs from a copy's fails, naming each stale copy's repository, unless a task that is not done names the mark
        (the vault opens it in the change that edits the table). No record, or no marks: nothing."""
        if not self.marks:
            return
        import generated_record
        import spectables
        try:
            installed = generated_record.current(self.config)
        except generated_record.Unreadable as e:
            first = sorted((note.rel, m["line"]) for title, ms in self.marks.items() for m in ms.values()
                           for note in [self.titled_spec(title)] if note)[:1]
            for rel, line in first:
                self.fail(rel, line, "spec.stale", "the kit's record of installed generated files cannot be read (%s), so "
                          "no copy can be compared" % e)
            return
        if not installed:
            return
        open_tables = {(r["page"], r["block"]) for t in self.tasks.values() if t["state"] != "done"
                       for r in t.get("tables") or []}
        for title, ms in sorted(self.marks.items()):
            note = self.titled_spec(title)
            for block, m in sorted(ms.items()):
                try:
                    today = spectables.digest(spectables.canonical(*spectables.table_above(note.plain, m)))
                except (spectables.NoTable, spectables.Unusable):
                    continue                    # already a spec.generates failure
                stale = sorted({os.path.relpath(r["repository"], self.config.root) for r in installed.values()
                                if r["file"] == m["name"] and r["source_digest"] != today})
                if stale and (title, block) not in open_tables:
                    self.fail(note.rel, m["line"], "spec.stale",
                              "the table generating %s (^%s) has changed; stale copies in %s: open a task naming "
                              "[[%s#^%s]] in its tables: for each, in the same change" % (m["name"], block, ", ".join(stale),
                                                                                          title, block))

    def titled_spec(self, title):
        return next((n for n in self.under("Specs") if n.title == title), None)

    def task_tables(self):
        """v17.7 (K1): a task's `tables:` names a mark by link, [[Page#^block]]; one that reaches no mark fails."""
        for tid, t in sorted(self.tasks.items()):
            note = self.notes[self.board_rel[tid]]
            for ref in t.get("tables") or []:
                if ref["block"] not in self.marks.get(ref["page"], {}):
                    self.fail(note.rel, note.key_line("tables"), "board.tables",
                              "tables [[%s#^%s]]: no generates:: mark there" % (ref["page"], ref["block"] or ""))

    def sections(self, note):
        heads = [i for i, line in enumerate(note.plain) if not note.in_front_matter(i) and HEADING2_RE.match(line)]
        for n, h in enumerate(heads):
            end = next((j for j in range(h + 1, len(note.plain)) if HEADING_RE.match(note.plain[j])), len(note.plain))
            nxt = note.plain[h + 1] if h + 1 < len(note.plain) else ""
            if not nxt.startswith("state::"):
                self.fail(note.rel, h + 1, "spec.state-line", "no `state::` line directly under %s" % note.lines[h].strip())
                continue
            m = vn.STATE_LINE_RE.match(nxt.strip())
            if not m or m.group(1) not in vn.SECTION_STATES:
                self.fail(note.rel, h + 2, "spec.state-line", "not `state:: planned|built|pending ... ^block-id`: %s" % nxt.strip())
                continue
            state = m.group(1)
            named = [t.split("#")[0] for t in field_links(nxt, "tasks")]
            callouts = [j for j in range(h + 2, end) if CALLOUT_RE.match(note.plain[j])]
            if state == "pending" and not callouts:
                self.fail(note.rel, h + 2, "spec.pending", "a pending section with no `> [!pending] [[<task>]]` callout")
            for j in callouts:
                if state != "pending":
                    self.fail(note.rel, j + 1, "spec.pending", "a pending callout in a %s section" % state)
                    continue
                task = re.findall(r"\[\[([^\]|#]+)", note.plain[j])
                if not task:
                    self.fail(note.rel, j + 1, "spec.pending", "a pending callout that names no task")
                elif task[0].strip() not in self.tasks:
                    self.fail(note.rel, j + 1, "spec.pending", "the callout's task %s is not on the board" % task[0].strip())
            if state in ("built", "pending"):
                if not named:
                    self.fail(note.rel, h + 2, "spec.built", "a %s section that names no task (`tasks::`)" % state)
                for t in (x.strip() for x in named):
                    if t not in self.tasks:
                        self.fail(note.rel, h + 2, "spec.built", "its task %s is not on the board" % t)
                    elif self.tasks[t]["state"] != "done":
                        self.fail(note.rel, h + 2, "spec.built", "its task %s is %s, not done" % (t, self.tasks[t]["state"]))

    # ------------------------------------------------------------------ block IDs, unique in the vault
    def blocks(self):
        first = {}
        for rel, note in sorted(self.notes.items()):
            for block, line in sorted(note.blocks.items(), key=lambda kv: kv[1]):
                if block in first:
                    self.fail(rel, line, "block.duplicate", "^%s is also on %s:%d" % ((block,) + first[block]))
                else:
                    first[block] = (rel, line)

    # ------------------------------------------------------------------ 4. decisions and questions
    def decisions_and_questions(self):
        for note in self.under("Decisions"):
            if note.error:
                continue                       # named once, as note.unreadable
            if not DECISION_RE.fullmatch(note.title):
                self.fail(note.rel, 1, "decision.name", "%s is not named `D-<nnnn> <Title>`, four digits" % note.title)
            self.typed(note, "decision")
        for note in self.under("Questions"):
            if not note.error:
                self.typed(note, "question")
        self.design_gaps()

    def design_gaps(self):
        """v17.1 (K1): a question note in a working goal's folder is a design gap: `found:` (build or review) and `kind:`
        (vn.GAP_KINDS), each a finding when missing or unknown; a `found: build` gap its goal's review's `## Misses`
        does not list is review.misses."""
        for gid, g in sorted(self.goals.items()):
            if g.get("state") != "working":
                continue
            review = self.notes.get(review_rel(gid))
            listed = {n for _, _, names in vn.misses_items(review.plain) for n in names} if review is not None else set()
            for note in self.under("Questions/%s" % gid):
                if note.error:
                    continue
                try:
                    q = vn.parse_question(note.text)
                except vn.Malformed:
                    continue                   # named once, as question.type
                if q["found"] not in vn.GAP_FOUND:
                    self.find(note.rel, note.key_line("found") or 1, "question.found",
                              "found: is %r; a gap in a working goal's folder says found: build or found: review"
                              % (q["found"] or ""))
                if q["kind"] not in vn.GAP_KINDS:
                    self.find(note.rel, note.key_line("kind") or 1, "question.kind",
                              "kind: is %r, not one of %s" % (q["kind"] or "", ", ".join(vn.GAP_KINDS)))
                if q["found"] == "build" and note.title not in listed:
                    self.find(note.rel, 1, "review.misses", "%s does not list it under ## Misses (factory check vault "
                              "--misses %s prints the section)" % (review_rel(gid) if review is not None else
                                                                   "no readiness review (%s)" % review_rel(gid), gid))

    def typed(self, note, kind):
        try:
            props = note.props()
        except vn.Malformed as e:
            self.fail(note.rel, 1, "%s.type" % kind, str(e))
            return
        if props.get("type") != kind:
            self.fail(note.rel, note.key_line("type"), "%s.type" % kind, "type is %r, not %s" % (props.get("type", ""), kind))

    # ------------------------------------------------------------------ 5. links
    def mail_names(self):
        """-> ({name: [mailbox]} live, {name: [mailbox]} handled): the mail folder's file names, never their text."""
        live, handled = {}, {}
        root = self.config.correspondence
        try:
            boxes = sorted(os.listdir(root))
        except OSError:
            return live, handled
        for box in boxes:
            where = os.path.join(root, box)
            if box.startswith(".") or not os.path.isdir(where) or os.path.islink(where):
                continue
            # a run request claimed in the queue's running/ while it runs is still live (v13)
            for into, folder in ((live, where), (live, os.path.join(where, "running")),
                                 (handled, os.path.join(where, "handled"))):
                try:
                    names = os.listdir(folder)
                except OSError:
                    continue
                for f in names:
                    if f.endswith(".md"):
                        into.setdefault(f[:-3], []).append(box)
        return live, handled

    def links(self):
        live, handled = self.mail_names()
        for rel, note in sorted(self.notes.items()):
            board = rel.startswith(("Board/Goals/", "Board/Tasks/"))
            for i, line in enumerate(note.plain):
                fm = note.in_front_matter(i)
                if fm and board:
                    if re.match(r"^holds\s*:", line):
                        for m in WIKILINK_RE.finditer(line):
                            self.hold(rel, i + 1, m.group(1).split("|")[0].strip(), live, handled)
                    continue                   # the rest of a board note's front matter is resolved by the board check
                for m in WIKILINK_RE.finditer(line):
                    self.link(note, i + 1, m.group(1))

    def hold(self, rel, line, name, live, handled):
        if name in live:
            return
        if name in handled:
            self.fail(rel, line, "link.hold", "%s is in %s/handled/: a stale hold" % (name, handled[name][0]))
        else:
            self.fail(rel, line, "link.hold", "%s: no letter or run request of that name in the mail folder" % name)

    def link(self, note, line, inner):
        target = inner.split("|", 1)[0]
        name, _, frag = target.partition("#")
        name, frag = name.strip(), frag.strip()
        if "/" in name:
            self.find(note.rel, line, "layout.path-link", "[[%s]] links by path: links are by note name" % target)
        if name:
            where = self.titles.get(name) or [r for r in self.notes if r[:-3] == name]
            if not where and name in self.files:
                return                         # an attachment, by its file name
            if not where:
                self.fail(note.rel, line, "link.unresolved", "[[%s]]: no note of that title" % target)
                return
            if len(where) > 1:
                # a conformance note takes its task's or goal's name by design (spec-system.md): the board note wins
                board = [r for r in where if r.startswith(("Board/Goals/", "Board/Tasks/"))]
                if len(board) == 1 and all(r == board[0] or r.startswith("Conformance/") for r in where):
                    where = board
            if len(where) > 1:
                self.fail(note.rel, line, "link.ambiguous", "[[%s]] names %d notes: %s" % (target, len(where), ", ".join(sorted(where))))
                return
            dest = self.notes[where[0]]
        else:
            dest = note
        if dest.rel.startswith("Design/") and not note.rel.startswith("Design/"):
            self.fail(note.rel, line, "link.design", "[[%s]] links into Design/, which is never binding" % target)
        if frag and not frag.startswith("^"):
            self.fail(note.rel, line, "link.heading", "[[%s]] links a heading: links point at block IDs" % target)
        elif frag and frag[1:] not in dest.blocks:
            self.fail(note.rel, line, "link.unresolved", "[[%s]]: no block %s on %s" % (target, frag, dest.rel))

    # ------------------------------------------------------------------ 5. v16.2: the readiness review's mechanical items
    def everyday(self):
        """Findings, never failures (v16.2, K1 and K3): what a readiness review found by hand, found when it is written."""
        for note in self.under("Decisions"):
            if note.error:
                continue
            try:
                props = note.props()
            except vn.Malformed:
                continue                       # named once, as decision.type
            by = props.get("by")
            by = by.strip() if isinstance(by, str) else by
            default = str(props.get("by_default", "")).strip().lower() == "true"
            if not by:
                self.find(note.rel, note.key_line("by"), "decision.by", "%s says not who decided (`by:` owner, vault, a "
                          "design session or an agent; `by: vault` with `by_default: true` where its body names no one)"
                          % note.title)
            elif default and by != "vault":
                self.find(note.rel, note.key_line("by_default"), "decision.by", "%s: a marked default is `by: vault` with "
                          "`by_default: true`, not by: %s" % (note.title, by))
        for note in self.under(INTERFACES):
            if not note.error:
                for line, problem in contract_problems(note):
                    self.find(note.rel, line, "interface.contract", problem)
        for note in self.under("Specs"):
            if note.error:
                continue
            for block, h, end, state in self.spec_sections(note):
                target = "%s#^%s" % (note.title, block)
                named = {n.split("#")[0].strip() for n in field_links(state, "contracts")}
                for line, name, _ in self.links_in(note, h + 2, end):
                    rel = self.resolve(name) if name else None
                    if rel is None:
                        continue                   # the link check names it
                    if rel.startswith("Questions/") and not self.settled(self.notes[rel]):
                        self.find(note.rel, line, "section.question", "%s links the open question %s: the question "
                                  "links the section, never the other way" % (target, name))
                    elif (rel.startswith(INTERFACES) and not note.rel.startswith(INTERFACES) and name not in named):
                        self.find(note.rel, line, "section.contracts", "%s links the interface %s and its `contracts::` "
                                  "does not name it" % (target, name))

    # ------------------------------------------------------------------ 6. caps
    def caps(self):
        import capcheck
        records = []
        capcheck.check(self.config, records=records)
        for rel, line in records:
            self.fail(rel.replace(os.sep, "/"), 0, "cap", line.strip())

    # ------------------------------------------------------------------
    def run(self):
        self.read()
        self.layout()
        self.board()
        self.grouped()
        self.spec_pages()
        self.task_tables()
        self.stale_copies()
        self.blocks()
        self.decisions_and_questions()
        self.links()
        self.everyday()
        self.caps()
        return self.failures


def named(config, paths):
    """-> the vault-relative paths the command was given. A path outside the vault is refused."""
    vault = os.path.realpath(config.vault_dir)
    out = []
    for p in paths:
        full = os.path.realpath(p if os.path.isabs(p) else os.path.join(vault, p))
        if full != vault and not full.startswith(vault + os.sep):
            raise Refused("%s is outside the vault; the check reads the vault only" % shown(p))
        out.append(os.path.relpath(full, vault).replace(os.sep, "/"))
    return out


def prove(config, paths):
    """A `check:: vault` requirement, as the inspector proves it: the failures of `factory check vault <paths>`, the
    whole vault for none (a bare check). Proven when this is empty."""
    return check_vault(config, list(paths) or None)


def check_vault(config, paths=None, findings=None):
    """-> the failures, each {path, line, rule, found}; with paths, only those in the named notes. findings: a list the
    findings are added to (v15.2: reported, never failing)."""
    wanted = named(config, paths) if paths else None    # refused before anything is read
    check = Check(config)
    failures = check.run()
    if findings is not None:
        findings.extend(f for f in check.findings if wanted is None or f["path"] in wanted)
    if not paths:
        return failures
    kept = [f for f in failures if f["path"] in wanted]
    for rel in wanted:
        if rel not in check.notes:
            kept.append({"path": rel, "line": 0, "rule": "note.missing", "found": shown("%s is no note of the vault" % rel)})
    return kept


LAYOUT_SAYS = {"Board/Tasks": "a goal's ID", "Conformance": "a goal's ID", "Questions": "a goal's ID or Later",
               "Decisions": "a goal's ID or Before phases", "Specs": "a system area, with no number for order",
               "Board/Goals": "goals are flat"}


# ---------------------------------------------------------------------- v14, K3: the readiness review is the phase gate
INTERFACES = "Specs/Interfaces/"
CONTRACT_PARTS = ("Shapes", "Examples", "Failure behaviour")
ANY_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
CHECKBOX_RE = re.compile(r"^\s*-\s+\[([ xX])\]\s")
APPROVED_RE = re.compile(r"^approved::\s*(.*)$")


review_rel = vn.review_rel


def misses(config, goal):
    """v17.1 (K1): a goal's readiness review's `## Misses`, built from its `found: build` question notes, one line each
    with its kind, in title order, then the hand-written items already there that link none of them, kept as written.
    -> the section's lines; the vault writes them into the review."""
    check = Check(config)
    check.read()
    built, titles = [], set()
    for note in check.under("Questions/%s" % goal):
        if note.error:
            continue
        try:
            q = vn.parse_question(note.text)
        except vn.Malformed:
            continue
        if q["found"] == "build":
            titles.add(note.title)
            built.append(vn.misses_line(note.title, q["kind"], q["backfilled"]))
    review = check.notes.get(review_rel(goal))
    kept = ["- " + text for _, text, names in vn.misses_items(review.plain if review is not None else [])
            if not any(n in titles for n in names)]
    return ["## Misses", ""] + sorted(built) + kept


def contract_problems(note):
    """[(line, problem)]: an interface page is a contract when it has sections headed Shapes, Examples and Failure
    behaviour, each with a body (v14 K3's test; v16.2 K3 runs it every day)."""
    heads, out = [], []
    for i, line in enumerate(note.plain):
        m = ANY_HEADING_RE.match(line) if not note.in_front_matter(i) else None
        if m:
            heads.append((i, m.group(2)))
    for part in CONTRACT_PARTS:
        at = next(((n, i) for n, (i, text) in enumerate(heads) if text.lower().startswith(part.lower())), None)
        if at is None:
            out.append((1, "the contract %s has no section headed %s" % (note.title, part)))
            continue
        n, i = at
        end = heads[n + 1][0] if n + 1 < len(heads) else len(note.plain)
        body = [l for l in note.plain[i + 1:end] if l.strip() and not l.startswith("state::")]
        if not body:
            out.append((i + 1, "the contract %s's %s section is empty" % (note.title, part)))
    return out


class Readiness:
    """`factory check vault --ready <goal>` (method/working-with-the-owner.md): the goal's readiness review settled and
    signed off, and every section it builds and every contract its tasks rely on ready. Each failure as the vault
    check's, with a ready.* rule."""

    def __init__(self, config, goal, overrides=None):
        self.goal = goal
        self.check = Check(config, overrides)
        self.check.read()
        self.check.board()
        self.failures = []

    def fail(self, path, line, rule, found):
        self.failures.append({"path": path, "line": line, "rule": rule, "found": shown(found)})

    def resolve(self, name):
        return self.check.resolve(name)

    def section(self, page, block):
        """-> (note, heading index, end index, state line) of the section with that block, or None."""
        rel = self.resolve(page)
        note = self.check.notes.get(rel) if rel else None
        if note is None:
            return None
        lines = self.check.state_blocks(note)
        if block not in lines:
            return None
        h = lines[block] - 2
        end = next((j for j in range(h + 1, len(note.plain)) if HEADING_RE.match(note.plain[j])), len(note.plain))
        return note, h, end, note.plain[h + 1]

    settled = staticmethod(Check.settled)
    links_in = staticmethod(Check.links_in)

    def run(self):
        c, gid = self.check, self.goal
        g = c.goals.get(gid)
        if g is None:
            self.fail("Board/Goals/%s.md" % gid, 0, "ready.goal", "%s is not a goal on the board" % gid)
            return self.failures
        gnote = c.notes[c.board_rel[gid]]
        for a in g["after"]:
            state = c.goals[a]["state"] if a in c.goals else "not on the board"
            if state != "accomplished":
                self.fail(gnote.rel, gnote.key_line("after"), "ready.after", "the phase before, %s, is %s, not accomplished"
                          % (a, state))
        if not g["reviewed"]:
            self.fail(gnote.rel, 1, "ready.reviewed", "no `reviewed:: <date>`: the owner has not signed the review off")
        body_start = (gnote.fm_end or 0) + 1
        setup, problems = vn.parse_setup(gnote.lines[body_start:])
        if setup is None:
            self.fail(gnote.rel, 1, "ready.setup", "the goal states no setup (`setup::`, or `setup:: none`)")
        for line, problem in problems:
            self.fail(gnote.rel, body_start + line, "ready.setup", problem)
        tasks = [(tid, t) for tid, t in sorted(c.tasks.items()) if t["goal"] == gid]
        if not tasks:
            self.fail(gnote.rel, 1, "ready.requirements", "the goal has no tasks")
        sections = []
        for tid, t in tasks:
            if not t["requirements"]:
                self.fail(c.board_rel[tid], 1, "ready.requirements", "%s carries no requirement" % tid)
            for b in t["builds"]:
                key = (b["page"], b["block"])
                if b["block"] and key not in sections:
                    sections.append(key)
        for key in self.review_sections():                  # v16.2 (K2): every section the review lists, too
            if key not in sections:
                sections.append(key)
        for note in c.under("Questions/%s" % gid):         # v15.2: the goal's own questions, by their folder
            if not note.error and not self.settled(note):
                self.fail(note.rel, 1, "ready.question", "an open question in Questions/%s/: %s" % (gid, note.title))
        contracts = []
        for page, block in sections:
            found = self.section(page, block)
            if found is None:
                continue                       # the vault check names a build of no section (board.builds)
            for name in self.ready_section(found):
                if name not in contracts:
                    contracts.append(name)
        for name in contracts:
            self.ready_contract(name)
        self.ready_review(sections, contracts)
        return self.failures

    def review_sections(self):
        """v16.2 (K2): [(page, block)] of the spec sections the readiness review lists: every checkbox item's, and every
        list item's under a heading that starts "Sections" ("Sections the goal builds", "... leans on"). `## Misses` is
        a record of the build, not the goal's list."""
        note = self.check.notes.get(review_rel(self.goal))
        if note is None:
            return []
        out, under = [], None
        for i, line in enumerate(note.plain):
            if note.in_front_matter(i):
                continue
            m = ANY_HEADING_RE.match(line)
            if m:
                under = m.group(2).strip().lower()
                continue
            if not (CHECKBOX_RE.match(line) or (ITEM_RE.match(line.strip()) and (under or "").startswith("sections"))):
                continue
            if (under or "").startswith("misses"):
                continue
            for _, name, frag in self.links_in(note, i, i + 1):
                key = (name, frag[1:])
                if frag.startswith("^") and key not in out and self.section(*key) is not None:
                    out.append(key)
        return out

    def ready_section(self, found):
        """One section's conditions; -> the contracts it names that exist in Specs/Interfaces/."""
        c = self.check
        note, h, end, state = found
        block = vn.STATE_LINE_RE.match(state.strip()).group(2)
        target = "%s#^%s" % (note.title, block)
        named = []
        for name in field_links(state, "contracts"):
            name = name.split("#")[0].strip()
            rel = self.resolve(name)
            if rel is None:
                self.fail(note.rel, h + 2, "ready.contract", "%s names the contract %s, which does not exist" % (target, name))
            elif not rel.startswith(INTERFACES):
                self.fail(note.rel, h + 2, "ready.contract", "%s names the contract %s, which is not in %s" % (target, name, INTERFACES))
            else:
                named.append(name)
        linked = self.links_in(note, h, end)
        for line, name, _ in linked:
            rel = self.resolve(name)
            if rel and rel.startswith("Questions/") and not self.settled(c.notes[rel]):
                self.fail(note.rel, line, "ready.question", "%s links the open question %s" % (target, name))
        approved = {}
        for i in range(h, end):
            m = APPROVED_RE.match(note.plain[i])
            if m:
                for a in WIKILINK_RE.finditer(m.group(1)):
                    approved[a.group(1).split("|")[0].split("#")[0].strip()] = i + 1
        decisions = {self.resolve(name) for _, name, _ in linked}
        for rel, d in c.notes.items():
            if rel.startswith("Decisions/") and any(n == note.title and f == "^" + block
                                                    for _, n, f in self.links_in(d, 0, len(d.plain))):
                decisions.add(rel)
        for rel in sorted(r for r in decisions if r and r.startswith("Decisions/")):
            d = c.notes[rel]
            try:
                by = d.props().get("by")
            except vn.Malformed:
                by = None
            if not by:
                self.fail(rel, 1, "ready.approved", "%s shapes %s and says not who decided (`by:`)" % (d.title, target))
            elif by == "owner" and d.title not in approved:
                self.fail(note.rel, h + 1, "ready.approved", "%s is the owner's call and %s does not record it "
                          "(`approved:: [[%s]]`)" % (d.title, target, d.title))
        for name, line in sorted(approved.items()):
            rel = self.resolve(name)
            by = None
            if rel and rel.startswith("Decisions/"):
                try:
                    by = c.notes[rel].props().get("by")
                except vn.Malformed:
                    pass
            if by != "owner":
                self.fail(note.rel, line, "ready.approved", "approved:: %s, which is not the owner's decision" % name)
        return named

    def ready_contract(self, name):
        note = self.check.notes[self.resolve(name)]
        for line, problem in contract_problems(note):
            self.fail(note.rel, line, "ready.contract", problem)

    def state_on_disk(self, gid):
        """The goal's state as its note now stands, before the write the fence is judging (its overrides show the goal as
        the write would leave it, working when the write opens it). None when it cannot be read: then the hunt is asked."""
        rel = self.check.board_rel.get(gid)
        note = self.check.notes.get(rel) if rel else None
        try:
            with open(note.path, encoding="utf-8") as handle:
                return vn.parse_goal(handle.read(), gid)["state"]
        except (OSError, AttributeError, TypeError, vn.Malformed):
            return None

    def ready_review(self, sections, contracts):
        c, gid, rel = self.check, self.goal, review_rel(self.goal)
        note = c.notes.get(rel)
        if note is None:
            self.fail(rel, 0, "ready.review", "no readiness review: the vault writes %s before the goal opens" % rel)
            return
        try:
            props = note.props()
        except vn.Malformed as e:
            props = {}
            self.fail(rel, 1, "ready.review", str(e))
        try:
            of = vn.board_id(props.get("goal", "")) if props.get("goal") else None
        except vn.Malformed:
            of = None
        if props.get("type") != "review" or of != gid:
            self.fail(rel, 1, "ready.review", "not a review of %s (`type: review`, `goal: \"[[%s]]\"`)" % (gid, gid))
        # v17.1 (K2), and the review of #22 (item 1): the hunt is a step before a goal opens, so only a goal not yet working
        # needs it; one already working (opened before v17.1) keeps opening its tasks, its signed review untouched
        not_open = self.state_on_disk(gid) in (None, "planned")
        if not_open and not any(re.match(r"^##\s+gap hunt\s*$", line.strip(), re.I) for line in note.plain):
            self.fail(rel, 0, "ready.gaphunt", "no ## Gap hunt: the steps of method/gap-hunt.md run, and the gaps "
                      "found per kind")
        # v18.4 (K5): what the goal will need run on the machine, and the read-only questions its tasks depend on,
        # planned before it opens ("None." is an answer); a goal already working keeps its signed review
        for heading, what in (("Operations", "each move, switchover and library release, its steps in order and who "
                               "files each"), ("Survey", "the read-only questions about the machine, filed in the "
                               "goal's opening batch")):
            if not_open and not any(re.match(r"^##\s+%s\s*$" % heading, line.strip(), re.I) for line in note.plain):
                self.fail(rel, 0, "ready.operations", "no ## %s: %s (method/gap-hunt.md, step 6)" % (heading, what))
        listed = set()
        for i, line in enumerate(note.plain):
            m = CHECKBOX_RE.match(line)
            if not m:
                continue
            if m.group(1) == " ":
                self.fail(rel, i + 1, "ready.item", "an open item: %s" % line.strip())
            for _, name, frag in self.links_in(note, i, i + 1):
                listed.add(name)
                listed.add("%s#%s" % (name, frag) if frag else name)
        listed |= {"%s#^%s" % key for key in self.review_sections()}     # v16.2: an item under "Sections ..." too
        for page, block in sections:
            if "%s#^%s" % (page, block) not in listed:
                self.fail(rel, 0, "ready.listed", "the review leaves out the section %s#^%s" % (page, block))
        for name in contracts:
            if name not in listed:
                self.fail(rel, 0, "ready.listed", "the review leaves out the contract %s" % name)


def receives(config, goal):
    """v18.5 (K6): what a goal receives, carried from the goal before: [{task, from, requirement, why}]."""
    c = Check(config)
    c.read()
    c.board()
    out = []
    for task, chain in sorted(getattr(c, "chains", {}).items()):
        for giver, to, item in chain:
            if to == goal:
                out.append({"task": task, "from": giver, "requirement": item["requirement"], "why": item["why"]})
    return out


def provisional_list(config):
    """v18.5 (K1): {design session: [line]}, the provisional decisions each is to confirm: the vault's day's letter."""
    import provisional
    return provisional.day_list(config.vault_dir)


def ready(config, goal, overrides=None):
    """-> the failures of `factory check vault --ready <goal>`; empty when the goal may open. overrides: {rel: text},
    the notes as a write would leave them (the write fence's gate on the vault's opening of a goal)."""
    return Readiness(config, goal, overrides).run()


USAGE = ("usage: factory check vault [path ...] [--json]\n       factory check vault --ready <goal> [--json]\n"
         "       factory check vault --misses <goal>\n       factory check vault --provisional\n       factory check [mail]")


def check_mail(config):
    """v17.3 (K4): the mail folder's folders nobody owns. -> [(rule, line)]: mail.old-name for an agent's old name (its
    aliases, the millwright's stem) still holding letters at its top, with the count; mail.unknown for a folder that is no
    agent's mailbox, no design session's (mail.design_sessions), not the owner's and not one the kit makes (issues, the
    run queue, the broadcast folder, the retired folder), nor a retired agent's or its old names' (v19.3). Names only;
    hidden folders and files are left out."""
    import fnmatch
    import mailclosed
    known = {config.mailbox(s) for s in config.agents} | {config.owner_mailbox, "issues", config.layout["runs"],
                                                          config.layout["broadcast"], config.layout["frozen"]}
    for stem, a in (getattr(config, "retired", None) or {}).items():   # v19.3 (K10): a retired agent's folders stay
        known |= {stem} | set(a.get("aliases") or [])
    sessions = list(config.mail.get("design_sessions", ["claude_*"]) or [])     # the documented default
    old = config.old_names()
    out = []
    try:
        names = sorted(os.listdir(config.correspondence))
    except OSError:
        return [("mail.folder", "%s: the mail folder cannot be read" % config.correspondence)]
    for name in names:
        path = os.path.join(config.correspondence, name)
        if name.startswith(".") or os.path.islink(path) or not os.path.isdir(path) or name in known:
            continue
        if name in old:
            n = len(mailclosed.letters(path))
            if n:
                out.append(("mail.old-name", "%s/: an old name of %s, %d letter%s at its top: factory mail sweep "
                            "--old-names delivers them" % (name, old[name], n, "" if n == 1 else "s")))
            continue
        if any(fnmatch.fnmatchcase(name, p) for p in sessions):
            continue
        out.append(("mail.unknown", "%s/: no agent's, no design session's, not the owner's, not the kit's" % name))
    return out


def check_pages(config):
    """v17.4 (K1): every agent's page against the block the kit renders. -> [(rule, line)]: page.no-block, page.differs,
    page.bad-markers."""
    import fleetagent
    return [("page." + what.replace(" ", "-"), "%s (%s): %s" % (page, stem, fleetagent.FINDING_WORDS[what]))
            for stem, page, what in fleetagent.block_findings(config)]


def check_ignored(config):
    """v19.2 (K6): the settings a list-working type no longer reads, each named: [fresh] and [idle_compaction] for a
    trade, the inspector, the vault and the millwright, which the kit clears at every order's end. -> [(rule, line)]"""
    import theloop
    out = []
    why = "it works from its job list, and the kit clears its session at each order's end (v19.2)"
    given = getattr(config, "fresh_given", {}) or {}
    if "trade" in theloop.LIST_TYPES and any(k in given for k in ("threshold", "idle_minutes")):
        out.append(("settings.ignored", "[fresh] threshold and idle_minutes are ignored for a trade: " + why))
    for kind in theloop.LIST_TYPES:
        if isinstance(given.get(kind), dict):
            out.append(("settings.ignored", "[fresh.%s] is ignored: %s" % (kind, why)))
        if config.idle_compaction_types.get(kind):
            out.append(("settings.ignored", "[idle_compaction.%s] is ignored: %s" % (kind, why)))
    for stem, a in sorted(config.agents.items()):
        if a["type"] in theloop.LIST_TYPES:
            for key in ("fresh", "idle_compaction"):
                if a.get(key):
                    out.append(("settings.ignored", "agents.%s.%s is ignored: %s" % (stem, key, why)))
    return out


def main_mail(out, err, pages=False):
    import factory_config
    try:
        config = factory_config.load()
    except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
        print("factory check mail: cannot read the factory's settings: %s" % problem, file=err)
        return 2
    found = check_mail(config) + (check_pages(config) + check_ignored(config) if pages else [])
    for rule, line in found:
        out.write("%s: %s\n" % (rule, line))
    where = "in the mail folder and the agents' pages" if pages else "in the mail folder"
    out.write("%d finding%s %s\n" % (len(found), "" if len(found) == 1 else "s", where) if found
              else ("the mail folder: every folder is someone's; every page has the kit's block\n" if pages
                    else "the mail folder: every folder is someone's\n"))
    return 1 if found else 0


def main(argv, out=sys.stdout, err=sys.stderr):
    """`factory check vault [path ...] [--json]` -> 0 passes, 1 fails, 2 refused (settings, a path, the usage).
    v17.3 (K4): `factory check mail`, and a bare `factory check`: the mail folder's folders nobody owns."""
    import factory_config
    if argv in ([], ["mail"]):          # v17.4 (K1): a bare check reads the agents' pages too
        return main_mail(out, err, pages=argv == [])
    if argv[:1] != ["vault"] or any(a.startswith("-") and a not in ("--json", "--ready", "--misses", "--provisional") for a in argv[1:]):
        print(USAGE, file=err)
        return 2
    if argv[1:] == ["--provisional"]:         # v18.5 (K1): each design session's list for the vault's day's letter
        try:
            config = factory_config.load()
        except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
            print("factory check vault: cannot read the factory's settings: %s" % problem, file=err)
            return 2
        for session, lines in sorted(provisional_list(config).items()):
            out.write("## %s\n%s\n" % (session, "\n".join(lines)))
        return 0
    if "--misses" in argv:                    # v17.1 (K1): one goal's ## Misses, built from its notes
        rest = [a for a in argv[1:] if a != "--misses"]
        if argv.count("--misses") != 1 or len(rest) != 1 or not vn.ID_RE.fullmatch(rest[0]):
            print(USAGE, file=err)
            return 2
        try:
            config = factory_config.load()
        except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
            print("factory check vault: cannot read the factory's settings: %s" % problem, file=err)
            return 2
        out.write("\n".join(misses(config, rest[0])) + "\n")
        return 0
    as_json = "--json" in argv
    paths = [a for a in argv[1:] if a != "--json"]
    goal = None
    if "--ready" in paths:                    # v14: one goal, no paths
        rest = [a for a in paths if a != "--ready"]
        if paths.count("--ready") != 1 or len(rest) != 1 or not vn.ID_RE.fullmatch(rest[0]):
            print(USAGE, file=err)
            return 2
        goal, paths = rest[0], []
    try:
        config = factory_config.load()
    except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
        print("factory check vault: cannot read the factory's settings: %s" % problem, file=err)
        return 2
    if goal is not None:
        failures = ready(config, goal)
        got = receives(config, goal)               # v18.5 (K6): what the goal receives, carried from the goal before
        if as_json:
            json.dump({"vault": config.vault_dir, "ready": goal, "ok": not failures, "failures": failures,
                       "receives": got}, out, indent=1, ensure_ascii=False)
            out.write("\n")
        else:
            for f in failures:
                out.write("%(path)s:%(line)d: %(rule)s: %(found)s\n" % f)
            for r in got:
                out.write("%s receives %s%s from %s: %s\n" % (goal, r["task"], " (`%s`)" % r["requirement"]
                                                             if r["requirement"] else "", r["from"], shown(r["why"])))
            out.write("%s is ready\n" % goal if not failures else "%s is not ready: %d failure%s\n"
                      % (goal, len(failures), "" if len(failures) == 1 else "s"))
        return 1 if failures else 0
    findings = []
    try:
        failures = check_vault(config, paths or None, findings=findings)
    except Refused as problem:
        print("factory check vault: %s" % problem, file=err)
        return 2
    if as_json:
        json.dump({"vault": config.vault_dir, "paths": named(config, paths) if paths else None, "ok": not failures,
                   "failures": failures, "findings": findings}, out, indent=1, ensure_ascii=False)
        out.write("\n")
    else:
        for f in failures:
            out.write("%(path)s:%(line)d: %(rule)s: %(found)s\n" % f)
        for f in findings:
            out.write("%(path)s:%(line)d: %(rule)s (a finding): %(found)s\n" % f)
        more = (", with %d finding%s" % (len(findings), "" if len(findings) == 1 else "s")) if findings else ""
        if failures:
            out.write("%d failure%s in %d note%s\n" % (len(failures), "" if len(failures) == 1 else "s",
                                                       len({f["path"] for f in failures}),
                                                       "" if len({f["path"] for f in failures}) == 1 else "s"))
        else:
            out.write("the vault passes%s%s\n" % (" for " + ", ".join(named(config, paths)) if paths else "", more))
    return 1 if failures else 0
