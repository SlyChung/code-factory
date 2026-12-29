"""design_tools.py -- v18.7 (K4): tools for a design session, so it can see a phase's state and move it forward without
composing letters by hand. Read from the vault and the kit's own records; everything sent is one letter by the protocol
(mail/PROTOCOL.md), signed by the calling name, to the vault, as "a vault update". The session never writes the vault:
the vault (and its scribe) applies what the letter carries, in the form of mail/templates/ruling.md, as written.

  goal       one goal's state and, read from the unplanned board, what holds it from opening (v19.3, K9: the
             readiness check retired); its open questions, its gaps by kind
  unplanned  the unplanned board (v19.3, K3): every open gap and the kit check's rows, who has each and since when
  plan      the phase as rows: each task, what it waits for, its rank and its trade; the review's operations
  questions  what waits on the calling name, each as one packet; the provisional decisions it is to confirm
  rule       answer one question, confirm a list of provisional decisions, or overturn one with a ruling
  propose    changes to vault pages as one package with its cover letter, whole or not at all
"""
import datetime
import fnmatch
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
for _p in (HERE, os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import letterfile  # noqa: E402
import names as naming  # noqa: E402

LINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
FIELD_RE = re.compile(r"^([a-z_]+)::\s*(.*)$", re.M)
D_RE = re.compile(r"^D-(\d+)\b")
ASKING = "a vault update"
PLACE_RE = re.compile(r"^\*\*Place:\*\* Decisions/D-(\d+)\b", re.M)
NOTE_RE = re.compile(r"^\*\*Place:\*\* (.+?)\s*$\n+(`{3,})markdown\n(.*?)\n\2[ \t]*$", re.M | re.S)
BAD_NAME_RE = re.compile(r"[\x00-\x1f\x7f]")

# the review of #40: every answer and package has a size, each refused with its number
MAX_ANSWER = 8000         # characters in a ruling's answer
MAX_PAGE = 32768          # bytes in one page of a package
MAX_PAGES = 20            # pages in one package
MAX_PACKAGE = 262144      # bytes in one package, its pages together
PAGE = 20                 # questions answers this many at a time; offset pages
MAX_BYTES = 4096          # and at most this many bytes, as the figures tools
MAX_OPTIONS = 600         # characters of one question's options shown in its packet


class Refused(Exception):
    """A call the tool will not make, with the reason to read."""


# ---------------------------------------------------------------- reading the vault

def _notes(config, folder):
    if folder in ("Board/Tasks", "Board/Goals"):        # v19.1 (K7): the board as its record holds it, once converted
        import board
        if board.exists(config.vault_dir):
            return sorted((rel, os.path.join(config.vault_dir, rel)) for rel, _ in board.note_texts(
                config.vault_dir, folder.split("/")[1]))
    base = os.path.join(config.vault_dir, folder)
    out = []
    for d, _, files in os.walk(base):
        for f in sorted(files):
            if f.endswith(".md"):
                out.append((os.path.relpath(os.path.join(d, f), config.vault_dir).replace(os.sep, "/"),
                            os.path.join(d, f)))
    return sorted(out)


def _read(path):
    import vaultnotes
    if vaultnotes._board_place(path):                  # v19.1 (K7): a board note is read from the record
        return vaultnotes.read_note(path)
    with open(path, encoding="utf-8", errors="replace") as h:
        return h.read()


def _front(text):
    import vaultnotes
    try:
        props, body = vaultnotes.front_matter(text)
    except vaultnotes.Malformed:
        return {}, text
    return props, "\n".join(body) if isinstance(body, list) else body


def _questions(config):
    """[{title, rel, goal, kind, found, settled, default, undo, options, touches}] of every question note."""
    out = []
    for rel, path in _notes(config, "Questions"):
        props, body = _front(_read(path))
        if props.get("type") != "question":
            continue
        fields = {k: v.strip() for k, v in FIELD_RE.findall(body)}
        parts = rel.split("/")
        title = os.path.splitext(parts[-1])[0]
        prose = "\n".join(l for l in body.splitlines() if l.strip() and not l.startswith("#")
                          and not FIELD_RE.match(l) and not l.startswith("Concerns "))
        out.append({"title": title, "rel": rel, "goal": parts[1] if len(parts) > 2 else None,
                    "kind": props.get("kind"), "found": props.get("found"), "settled": fields.get("settled"),
                    "default": fields.get("default"), "undo": fields.get("undo"), "options": prose.strip(),
                    "touches": sorted({m.group(1).strip() for m in LINK_RE.finditer(body)})})
    return out


def _decisions(config):
    import provisional
    return provisional.read(config.vault_dir).get("decisions") or {}


def _letters_from(config, name):
    """The texts of the letters name has filed in the vault's mailbox that it has not yet handled."""
    box = os.path.join(config.correspondence, config.mailbox(config.vault_stem))
    out = []
    try:
        names = sorted(os.listdir(box))
    except OSError:
        return out
    for n in names:
        if n.endswith(".md") and "-%s-" % name in n:
            try:
                text = _read(os.path.join(box, n))
            except OSError:
                continue
            if re.search(r"^\*\*From:\*\*\s*%s\s*$" % re.escape(name), text, re.M):
                out.append(text)
    return out


def ruled(config, name):
    """{"questions": titles, "decisions": titles} name has already sent a ruling on, while its letter waits."""
    q, d = set(), set()
    for text in _letters_from(config, name):
        q.update(m.group(1) for m in re.finditer(r"^\*\*Rules:\*\* \[\[([^\]]+)\]\]", text, re.M))
        d.update(m.group(1) for m in re.finditer(r"^\*\*(?:Confirms|Overturns):\*\* \[\[([^\]]+)\]\]", text, re.M))
    return {"questions": q, "decisions": d}


# ---------------------------------------------------------------- the read tools

def goal(config, gid):
    """v19.3 (K9): a goal's state and what holds it from opening, read from the unplanned board (the readiness check
    retired); its open questions and gaps by kind, as before."""
    qs = [q for q in _questions(config) if q["goal"] == gid]
    kinds = {}
    for q in qs:
        kinds[q["kind"] or "none"] = kinds.get(q["kind"] or "none", 0) + 1
    out = {"goal": gid, "state": None, "opens": None, "held_by": [],
           "open_questions": sorted(q["title"] for q in qs if not q["settled"]), "gaps_by_kind": kinds}
    import board
    if board.exists(config.vault_dir):
        import unplanned
        rec = board.load(config.vault_dir)
        g = rec.goals.get(gid)
        out["state"] = (g or {}).get("front", {}).get("state")
        out["opens"] = out["state"] not in (None, "planned") or unplanned.opens(rec, gid)
        out["held_by"] = [] if out["state"] not in (None, "planned") else unplanned.why_not(rec, gid)
    return out


def unplanned(config, phase=None, closed=False, offset=0):
    """v19.3 (K3): the unplanned board as rows (bin/unplanned.py), PAGE at a time from offset and at most MAX_BYTES:
    every open gap (or closed, with how) and the kit check's rows: level, phase, kind, what is missing, what it holds,
    who has it and since when."""
    import board
    import unplanned as u
    if not board.exists(config.vault_dir):
        raise Refused("the vault has no board record yet: the unplanned board comes with it")
    rows = u.view(board.load(config.vault_dir), board.log_entries(config.vault_dir), phase=phase, closed=closed)
    out = {"total": len(rows), "offset": offset, "rows": []}
    for r in rows[offset:offset + PAGE]:
        row = dict(r, since=u.when(r["since"]), closed=u.when(r["closed"]) if r["closed"] else None)
        if _size(dict(out, rows=out["rows"] + [row])) > MAX_BYTES:
            out["cut"] = "at %d bytes: page on with offset %d" % (MAX_BYTES, offset + len(out["rows"]))
            break
        out["rows"].append(row)
    return out


def _review_operations(config, gid):
    """The goal note's `## Operations` (v19.3: the readiness review retired), else an old review's."""
    for rel, path in _notes(config, "Board/Goals"):
        if os.path.splitext(os.path.basename(rel))[0] == gid:
            body = _front(_read(path))[1]
            if "## Operations" in body:
                section = body.split("## Operations", 1)[1].split("\n## ", 1)[0]
                return [l.strip("- ").strip() for l in section.splitlines() if l.strip()]
    for rel, path in _notes(config, "Design"):
        props, body = _front(_read(path))
        if props.get("type") == "review" and gid in str(props.get("goal")):
            section = body.split("## Operations", 1)[1].split("\n## ", 1)[0] if "## Operations" in body else ""
            return [l.strip("- ").strip() for l in section.splitlines() if l.strip()]
    return []


def plan(config, gid):
    import vaultnotes
    try:
        import floor
        orders = floor.orders(config)
    except Exception:
        orders = {}
    trade_of = {}
    for o in orders.values():
        trade_of[o.get("task")] = o.get("trade")
    rows = []
    for rel, path in _notes(config, "Board/Tasks"):
        props, _ = _front(_read(path))
        if props.get("type") != "task" or vaultnotes.board_id(props.get("goal") or "") != gid:
            continue
        tid = props.get("id") or os.path.splitext(os.path.basename(path))[0]
        rows.append({"id": tid, "title": _title(path), "state": props.get("state"), "rank": props.get("rank"),
                     "waits_for": [vaultnotes.board_id(w) for w in props.get("waits_for") or []],
                     "component": props.get("component"), "trade": trade_of.get(tid),
                     "stream": None})          # a later release adds streams: the column is kept
    rows.sort(key=lambda r: (r["rank"] if isinstance(r["rank"], (int, float)) else 1e9, naming.sort_key(r["id"])))
    return {"goal": gid, "rows": rows, "operations": _review_operations(config, gid)}


def _title(path):
    for line in _read(path).splitlines():
        if line.startswith("# "):
            return line[2:].split(" · ", 1)[-1].strip()
    return None


def _size(obj):
    return len(json.dumps(obj, ensure_ascii=False).encode("utf-8"))      # as sent, spaces and all


def _short(text, limit=MAX_OPTIONS):
    text = text or ""
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "\u2026"


def _escalated(config):
    """The open gaps escalated to the owner (`factory board gap escalate`), from the unplanned board; none without a
    board record."""
    import board
    import unplanned as u
    if not board.exists(config.vault_dir):
        return []
    return [{"gap": r["gap"], "level": r["level"], "phase": r["phase"], "kind": r["kind"], "missing": r["missing"],
             "holds": r["holds"], "since": u.when(r["since"])}
            for r in u.gap_rows(board.load(config.vault_dir)) if r["who"] == "owner"]


def questions(config, name, goal=None, offset=0):
    """Every open question in the vault (of one goal when named) that name has not yet ruled on, PAGE at a time from
    offset and at most MAX_BYTES; the provisional decisions name is to confirm; and the gaps escalated to the owner."""
    done = ruled(config, name)
    packets = [{"question": q["title"], "goal": q["goal"], "kind": q["kind"], "options": _short(q["options"]),
                "default": q["default"], "undo": q["undo"], "touches": q["touches"][:5]}
               for q in _questions(config) if not q["settled"] and q["title"] not in done["questions"]
               and (goal is None or q["goal"] == goal)]
    provisional = [{"decision": t, "made": d.get("made")}
                   for t, d in sorted(_decisions(config).items())
                   if d.get("provisional") == "true" and d.get("confirm_by") == name and t not in done["decisions"]]
    escalated = _escalated(config)                    # the review of #45 (spec 6): the gaps that wait on the owner
    offset = max(0, int(offset or 0))
    out = {"name": name, "total": len(packets), "offset": offset, "provisional_total": len(provisional),
           "provisional": provisional[:PAGE], "escalated_total": len(escalated), "escalated": escalated[:PAGE]}
    shown = packets[offset:offset + PAGE]
    narrow = "goal" if goal is None else "offset"

    def whole(rows):
        return dict(out, questions=rows, cut={"of": len(packets), "shown": len(rows), "narrow": narrow})
    while out["escalated"] and _size(whole([])) > MAX_BYTES:
        out["escalated"].pop()
    while out["provisional"] and _size(whole([])) > MAX_BYTES:
        out["provisional"].pop()
    while shown and _size(whole(shown)) > MAX_BYTES:
        shown.pop()
    out["questions"] = shown
    if offset + len(shown) < len(packets):
        out["cut"] = {"of": len(packets), "shown": len(shown), "next_offset": offset + len(shown), "narrow": narrow}
    return out


# ---------------------------------------------------------------- sending

def may_sign(config, name):
    senders = config.mcp["senders"]
    if not any(fnmatch.fnmatchcase(name, p) for p in senders) or name in config.agents:
        raise Refused("%s may not sign here: the names that may are [mcp] senders (%s)" % (name, ", ".join(senders)))


def _promised(config):
    """The decision numbers that letters still waiting in the vault's mailbox carry to place, from any sender."""
    box = os.path.join(config.correspondence, config.mailbox(config.vault_stem))
    out = []
    try:
        names = sorted(os.listdir(box))
    except OSError:
        return out
    for n in names:
        if n.endswith(".md"):
            try:
                out += PLACE_RE.findall(_read(os.path.join(box, n)))
            except OSError:
                continue
    return out


def next_number(config):
    """One past the highest decision number in the vault or promised by a letter the vault has not yet handled, so
    rulings sent in a row take a number each."""
    width, top = 4, 0
    found = [D_RE.match(os.path.basename(rel)) for rel, _ in _notes(config, "Decisions")]
    for digits in [m.group(1) for m in found if m] + _promised(config):
        top, width = max(top, int(digits)), max(width, len(digits))
    return "D-%0*d" % (width, top + 1)


def fence(text):
    """A backtick fence longer than any run of backticks in text, so a fenced block inside it arrives whole."""
    runs = [len(r) for r in re.findall(r"`+", text)]
    return "`" * max(3, max(runs, default=0) + 1)


def title_of(text, limit=60):
    words = re.sub(r"[^\w' -]+", " ", text).split()
    out = ""
    for w in words:
        if len(out) + len(w) + 1 > limit:
            break
        out = (out + " " + w).strip()
    return out[:1].upper() + out[1:]


def _now(config):
    import zoneinfo
    try:
        return datetime.datetime.now(zoneinfo.ZoneInfo(config.timezone))
    except Exception:
        return datetime.datetime.now(datetime.timezone.utc)


def send(config, name, subject, body, slug=None):
    box = config.mailbox(config.vault_stem)
    try:
        filed = letterfile.write(config.correspondence, name, [box], subject, "%s: %s" % (ASKING, subject), body,
                                 _now(config), slug=slug)
    except letterfile.WriteError as e:
        raise Refused("the letter could not be filed: %s" % e)
    return {"file": "%s/%s" % filed[0]}


def _decision_note(config, name, title, answer, links, extra=""):
    number = next_number(config)
    full = "%s %s" % (number, title)
    note = ("---\ntype: decision\nby: %s\nmade: %s\n%stags: [decision]\n---\n\n# %s\n\n%s\n\n%s\n"
            % (name, _now(config).strftime("%Y-%m-%dT%H:%M"), extra, full, answer.strip(),
               " ".join("[[%s]]" % l for l in links)))
    return "Decisions/%s.md" % full, full, note


def note_in(letter):
    """(vault-relative path, note text) the letter carries for the vault to place: the `Place:` line and the fenced
    block after it."""
    m = NOTE_RE.search(letter)
    if not m:
        raise Refused("the letter carries no note to place")
    return m.group(1), m.group(3) + "\n"


def rule(config, name, question=None, confirm=None, overturn=None, answer=None):
    may_sign(config, name)
    given = [x for x in (question, confirm, overturn) if x]
    if len(given) != 1:
        raise Refused("one at a time: a question to answer, a list of provisional decisions to confirm, or one to "
                      "overturn")
    if answer is not None and len(answer) > MAX_ANSWER:
        raise Refused("an answer is at most %d characters; this one is %d: put the detail in a page and propose it"
                      % (MAX_ANSWER, len(answer)))
    lines = []
    if question:
        q = next((q for q in _questions(config) if q["title"] == question and not q["settled"]), None)
        if q is None:
            raise Refused("no open question %r" % question)
        if not (answer or "").strip():
            raise Refused("a ruling carries its answer")
        rel, full, note = _decision_note(config, name, question, answer, [question] + q["touches"][:3])
        f = fence(note)
        lines += ["**Rules:** [[%s]]" % question, "",
                  "Place the decision note below as written, and mark the question settled:: [[%s]]." % full, "",
                  "**Place:** %s" % rel, "", f + "markdown", note.rstrip("\n"), f]
        subject = "Ruling: %s" % question
    elif confirm:
        decisions = _decisions(config)
        missing = [t for t in confirm if t not in decisions or decisions[t].get("provisional") != "true"]
        if missing:
            raise Refused("not provisional decisions: %s" % ", ".join(missing))
        stamp = _now(config).strftime("%Y-%m-%dT%H:%M")
        for t in confirm:
            lines.append("**Confirms:** [[%s]]" % t)
        lines += ["", "In each, as written:", "", "```yaml", "provisional: confirmed", "answered: %s" % stamp,
                  "answered_by: %s" % name, "```"]
        subject = "Confirmed: %d provisional decision%s" % (len(confirm), "" if len(confirm) == 1 else "s")
    else:
        decisions = _decisions(config)
        if overturn not in decisions or decisions[overturn].get("provisional") != "true":
            raise Refused("not a provisional decision: %s" % overturn)
        if not (answer or "").strip():
            raise Refused("an overturn carries the ruling that replaces it")
        rel, full, note = _decision_note(config, name, title_of(answer), answer, [overturn])
        f = fence(note)
        stamp = _now(config).strftime("%Y-%m-%dT%H:%M")
        lines += ["**Overturns:** [[%s]]" % overturn, "", "In it, as written:", "", "```yaml",
                  "provisional: overturned", "answered: %s" % stamp, "answered_by: %s" % name,
                  'overturned_by: "[[%s]]"' % full, "```", "", "And place the ruling that replaces it:", "",
                  "**Place:** %s" % rel, "", f + "markdown", note.rstrip("\n"), f]
        subject = "Overturned: %s" % overturn
    return dict(send(config, name, subject, "\n".join(lines)), subject=subject)


def propose_change_order(config, name, subject, cover, sections):
    """v19.3 (K6): a change to the spec as a change order (method/change-orders.md): sections, each {page, block, new,
    heading, added, changed: [{old, new}], removed, prose: [{old, new}]}. Read back before it is filed: a form the vault
    could not apply is refused here, and nothing is filed."""
    import changeorder
    if not isinstance(sections, list) or not all(isinstance(s, dict) for s in sections):
        raise Refused("sections is a list of {page, block, added, changed, removed, prose}")
    body = changeorder.render(subject, sections, intro=cover or "")
    if len(body.encode("utf-8")) > MAX_PACKAGE:
        raise Refused("a change order is at most %d bytes; this one is %d: send it as more than one"
                      % (MAX_PACKAGE, len(body.encode("utf-8"))))
    try:
        changeorder.parse(body)
    except changeorder.Refused as why:
        problems = why.args[0] if isinstance(why.args[0], list) else [why.args[0]]
        raise Refused("the change order cannot be read, nothing was filed: %s" % "; ".join(problems))
    box = config.mailbox(config.vault_stem)
    try:
        filed = letterfile.write(config.correspondence, name, [box], subject, changeorder.ASKING, body, _now(config))
    except letterfile.WriteError as e:
        raise Refused("the change order could not be filed: %s" % e)
    return {"file": "%s/%s" % filed[0], "sections": [s.get("block") for s in sections]}


def propose(config, name, subject, cover, changes, sections=None):
    """changes: [{page, text}], each a vault page's whole new text. One package: a folder of the pages beside its cover
    letter, in the vault's mailbox; it arrives whole or not at all. v19.3 (K6): a spec page that exists changes by a
    change order instead (sections, propose_change_order)."""
    may_sign(config, name)
    if sections:
        if changes:
            raise Refused("one at a time: a change order (sections) or a package of whole pages (changes)")
        return propose_change_order(config, name, subject, cover, sections)
    for c in changes or []:
        page = str(c.get("page") or "").replace("\\", "/").lstrip("/") if isinstance(c, dict) else ""
        if page.startswith("Specs/") and os.path.lexists(os.path.join(config.vault_dir, page)):
            raise Refused("%s is a spec page: it changes by a change order, as deltas (sections: added, changed, "
                          "removed, prose; method/change-orders.md), never as its whole text" % page)
    if not changes or not all(isinstance(c, dict) and c.get("page") and isinstance(c.get("text"), str)
                              for c in changes):
        raise Refused("a package carries at least one change: {page, text}")
    if len(changes) > MAX_PAGES:
        raise Refused("a package holds at most %d pages; this one has %d: send it as more than one"
                      % (MAX_PAGES, len(changes)))
    total = 0
    for c in changes:
        size = len(c["text"].encode("utf-8"))
        if size > MAX_PAGE:
            raise Refused("a page is at most %d bytes; %s is %d" % (MAX_PAGE, c["page"], size))
        total += size
    if total > MAX_PACKAGE:
        raise Refused("a package is at most %d bytes; this one is %d: send it as more than one" % (MAX_PACKAGE, total))
    box = os.path.join(config.correspondence, config.mailbox(config.vault_stem))
    names = {}
    for c in changes:
        page = c["page"].replace("\\", "/").lstrip("/")
        if ".." in page.split("/"):
            raise Refused("a page inside the vault: %s" % c["page"])
        base = os.path.basename(page)
        if BAD_NAME_RE.search(page) or not base or base.startswith("."):
            raise Refused("not a page name: %r" % c["page"])
        names[page] = base if base not in names.values() else page.replace("/", " - ")
    stem = "-".join([_now(config).strftime("%Y-%m-%d"), name, letterfile.slugify(subject)])
    n = 2
    while os.path.lexists(os.path.join(box, stem)) or os.path.lexists(os.path.join(box, stem + ".md")):
        stem, n = "%s-%d" % (stem.rsplit("-", 1)[0] if n > 2 else stem, n), n + 1
    folder = os.path.join(box, stem)
    try:
        os.makedirs(folder)
        for c in changes:
            page = c["page"].replace("\\", "/").lstrip("/")
            with open(os.path.join(folder, names[page]), "x", encoding="utf-8") as h:
                h.write(c["text"])
        body = "\n".join([cover.strip(), "", "The package holds each page's whole new text:", ""] +
                         ["- `%s/%s` -> `%s`" % (stem, names[p], p) for p in names])
        sent = send(config, name, subject, body)
    except (OSError, Refused) as e:
        shutil.rmtree(folder, ignore_errors=True)
        raise Refused("the package was not filed: %s" % e)
    filed = sent["file"].split("/", 1)[1][:-3]
    if filed != stem:          # the writer took another name: the folder follows its cover letter
        os.rename(folder, os.path.join(box, filed))
    return dict(sent, pages=sorted(names))
