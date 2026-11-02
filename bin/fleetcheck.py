"""fleetcheck.py -- `factory check vault [path ...] [--json]`: a vault checked against method/spec-system.md (v12).

Read-only: it reads the vault, the names of the files in the mail folder (for holds, never a letter) and the factory's
settings, and it prints. The inspector runs it to prove a vault chore (`check:: vault` on a requirement), the vault
before reporting one, the owner any time. The notes are parsed by bin/vaultnotes.py, the monitor's parser.

What it checks, each failure one line: the note's path in the vault, the line, the rule, what was found.
  layout.*      the kit's pages and folders exist (factory_config.VAULT_PAGES, VAULT_FOLDERS); nothing else at the top
                but the roots folder, .git, .obsidian, .gitignore, and the vault agent's own CLAUDE.md and .claude when
                its directory is the vault's (and vault.rules_page, may_do_page or index_page when they name a page
                there); no folder in Specs/ but Interfaces/, none in Questions/
  spec.*        a spec page has `type` and `tags` and no `status`, `version` or `source`; every `##` section has a
                `state:: planned|built|pending ... ^block-id` line directly under its heading; a pending section has a
                `> [!pending] [[<task>]]` callout naming a task on the board, a planned or built one none; a built or
                pending section names its tasks (`tasks::`), each on the board and done
  block.duplicate  a block ID is on one line of the whole vault
  board.*       a goal or task note reads as the monitor reads it (its reasons); a requirement line is `- <one
                sentence> ^<note id>-r<n>`; a task's builds name sections that exist, and a chore has none; goal,
                waits_for, replaces, after and spec resolve; a `check:: vault · <path> ...` line names notes of the
                vault; no `after:` loop; at most one goal working or ready for
                review
  decision.*    a note in Decisions/ is named `D-<nnnn> <Title>` and has `type: decision`
  question.type a note in Questions/ has `type: question`
  link.*        every wikilink resolves, to a note by title and to a block on it by `#^block`; a link names a block,
                never a heading; a title names one note (a board ID names its board note, not its conformance
                note, which takes the same name by design); no link into Design/ from outside it; a task's `holds:` link
                names a file in the mail folder, not in a handled/ folder
  cap           capcheck's caps (hooks/capcheck/capcheck.py)
  note.missing  a path given on the command line is no note of the vault
With paths, only the failures in those notes are reported; the whole vault is still read, so their links resolve.
Text inside code (``` fences and `spans`) is not read as links, headings or block IDs.

Exit 0 when everything passes, 1 when anything fails, 2 when the settings cannot be read or a path lies outside the
vault. Standard library only.
"""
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
AGENT_OWN = ("CLAUDE.md", ".claude")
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


class Refused(Exception):
    """The check cannot run as asked (a path outside the vault); nothing is read past it."""


def shown(text):
    """What was found, written out so a note's text never reaches a terminal raw, and cut short."""
    import fleetruns
    out = fleetruns.shown(text)
    return out if len(out) <= MAX_FOUND else out[:MAX_FOUND - 1] + "…"


class Note:
    """One .md file of the vault: its lines, the lines with code blanked out, and its front matter's lines."""

    def __init__(self, rel, path):
        self.rel, self.path, self.title = rel, path, os.path.basename(rel)[:-3]
        self.error = None
        try:
            self.text = vn.read_note(path)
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


class Check:
    def __init__(self, config):
        self.config = config
        self.vault = os.path.realpath(config.vault_dir)
        self.failures = []
        self.notes = {}                        # rel -> Note
        self.files = {}                        # a file's name (not a note) -> [rel]
        self.titles = {}                       # title -> [rel]
        self.goals, self.tasks = {}, {}        # id -> parsed, as the monitor parses them
        self.requirement_ids = set()

    def fail(self, path, line, rule, found):
        self.failures.append({"path": path, "line": line, "rule": rule, "found": shown(found)})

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
                    note = self.notes[rel] = Note(rel, path)
                    self.titles.setdefault(note.title, []).append(rel)
                    if note.error:
                        self.fail(rel, 1, "note.unreadable", note.error)
                else:
                    self.files.setdefault(f, []).append(rel)

    def under(self, folder):
        prefix = folder.rstrip("/") + "/"
        return [n for rel, n in sorted(self.notes.items()) if rel.startswith(prefix)]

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
        for folder, keep in (("Specs", {"Interfaces"}), ("Specs/Interfaces", set()), ("Questions", set())):
            where = os.path.join(self.vault, folder)
            if not os.path.isdir(where):
                continue
            for name in sorted(os.listdir(where)):
                if os.path.isdir(os.path.join(where, name)) and name not in keep and not name.startswith("."):
                    self.fail("%s/%s/" % (folder, name), 0, "layout.folder",
                              "a folder in %s/: folder names are plain, with no numbers or audiences" % folder)

    # ------------------------------------------------------------------ 3. the board, read as the monitor reads it
    def board(self):
        for folder, parse, into in ((vn.GOALS, vn.parse_goal, self.goals), (vn.TASKS, vn.parse_task, self.tasks)):
            for note in self.under(folder.replace(os.sep, "/")):
                if "/" in note.rel[len(folder) + 1:] or note.error:
                    continue
                nid = note.title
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
        for tid, t in sorted(self.tasks.items()):
            note = self.notes["Board/Tasks/%s.md" % tid]
            if t["goal"] not in self.goals:
                self.fail(note.rel, note.key_line("goal"), "board.resolve", "its goal %s is not on the board" % t["goal"])
            for w in t["waits_for"]:
                if w not in self.tasks:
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
            note = self.notes["Board/Goals/%s.md" % gid]
            for a in g["after"]:
                if a not in self.goals:
                    self.fail(note.rel, note.key_line("after"), "board.resolve", "after %s: no such goal" % a)
            for s in g["spec"]:
                if s not in specs:
                    self.fail(note.rel, note.key_line("spec"), "board.resolve", "spec %s: no such spec page" % s)
        self.after_loops()
        current = sorted(gid for gid, g in self.goals.items() if g["state"] in CURRENT)
        if len(current) > 1:
            for gid in current:
                note = self.notes["Board/Goals/%s.md" % gid]
                self.fail(note.rel, note.key_line("state"), "board.current",
                          "%d goals are working or ready for review: %s" % (len(current), ", ".join(current)))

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
                note = self.notes["Board/Goals/%s.md" % gid]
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
            named = re.findall(r"\[\[([^\]|#]+)", nxt.split("tasks::", 1)[1]) if "tasks::" in nxt else []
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
        self.spec_pages()
        self.blocks()
        self.decisions_and_questions()
        self.links()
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


def check_vault(config, paths=None):
    """-> the failures, each {path, line, rule, found}; with paths, only those in the named notes."""
    wanted = named(config, paths) if paths else None    # refused before anything is read
    check = Check(config)
    failures = check.run()
    if not paths:
        return failures
    kept = [f for f in failures if f["path"] in wanted]
    for rel in wanted:
        if rel not in check.notes:
            kept.append({"path": rel, "line": 0, "rule": "note.missing", "found": shown("%s is no note of the vault" % rel)})
    return kept


USAGE = "usage: factory check vault [path ...] [--json]"


def main(argv, out=sys.stdout, err=sys.stderr):
    """`factory check vault [path ...] [--json]` -> 0 passes, 1 fails, 2 refused (settings, a path, the usage)."""
    import factory_config
    if argv[:1] != ["vault"] or any(a.startswith("-") and a != "--json" for a in argv[1:]):
        print(USAGE, file=err)
        return 2
    as_json = "--json" in argv
    paths = [a for a in argv[1:] if a != "--json"]
    try:
        config = factory_config.load()
    except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
        print("factory check vault: cannot read the factory's settings: %s" % problem, file=err)
        return 2
    try:
        failures = check_vault(config, paths or None)
    except Refused as problem:
        print("factory check vault: %s" % problem, file=err)
        return 2
    if as_json:
        json.dump({"vault": config.vault_dir, "paths": named(config, paths) if paths else None, "ok": not failures,
                   "failures": failures}, out, indent=1, ensure_ascii=False)
        out.write("\n")
    else:
        for f in failures:
            out.write("%(path)s:%(line)d: %(rule)s: %(found)s\n" % f)
        if failures:
            out.write("%d failure%s in %d note%s\n" % (len(failures), "" if len(failures) == 1 else "s",
                                                       len({f["path"] for f in failures}),
                                                       "" if len({f["path"] for f in failures}) == 1 else "s"))
        else:
            out.write("the vault passes%s\n" % (" for " + ", ".join(named(config, paths)) if paths else ""))
    return 1 if failures else 0
