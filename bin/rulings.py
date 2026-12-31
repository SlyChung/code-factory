"""rulings.py -- the owner's answer to a design question as one letter to the vault (v18.7, K4; v2.0.0, part 5, K3).

A question note in the vault's Questions/, or a gap escalated to the owner, is settled by a ruling: one letter, `a vault
update`, in the form of mail/templates/ruling.md, which the vault applies as written. The dashboard files it for him
(answers.py). Until v2.0.0 the factory's MCP server wrote it for a design session; that server only reads now, and uses
the reading half of this file.
"""
import datetime
import os
import re

import letterfile
import mailnames                     # hooks/, on the path once letterfile is read
import names as naming

LINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
FIELD_RE = re.compile(r"^([a-z_]+)::[ \t]*(.*)$", re.M)        # a blank field is blank, not the next line
D_RE = re.compile(r"^D-(\d+)\b")
PLACE_RE = re.compile(r"^\*\*Place:\*\* Decisions/D-(\d+)\b", re.M)
NOTE_RE = re.compile(r"^\*\*Place:\*\* (.+?)\s*$\n+(`{3,})markdown\n(.*?)\n\2[ \t]*$", re.M | re.S)
RULES_RE = re.compile(r"^\*\*Rules:\*\* \[\[([^\]]+)\]\]", re.M)
SETTLES_RE = re.compile(r"^\*\*(?:Confirms|Overturns):\*\* \[\[([^\]]+)\]\]", re.M)
FROM_RE = re.compile(r"^\*\*From:\*\*[ \t]*`?([A-Za-z0-9_-]+)", re.M)
FENCED_RE = re.compile(r"^(`{3,})[^\n]*\n.*?^\1[ \t]*$", re.M | re.S)          # the note a ruling carries: words, not its form
ASKING = "a vault update"
MAX_ANSWER = 8000         # characters in a ruling's answer


class Refused(Exception):
    """A ruling that cannot be made, with the reason to read."""


# ---------------------------------------------------------------- reading

def notes(config, folder):
    if folder in ("Board/Tasks", "Board/Goals"):        # v19.1 (K7): the board as its record holds it, once converted
        import board
        if board.exists(config.vault_dir):
            return sorted((rel, os.path.join(config.vault_dir, rel)) for rel, _ in board.note_texts(
                config.vault_dir, folder.split("/")[1]))
    base = os.path.join(config.vault_dir, folder)
    out = []
    for d, _, files in os.walk(base):
        for f in sorted(files):
            if f.endswith(".md") and not f.startswith("."):          # an editor's lock (.#x.md) is no note
                out.append((os.path.relpath(os.path.join(d, f), config.vault_dir).replace(os.sep, "/"),
                            os.path.join(d, f)))
    return sorted(out)


def read(path):
    import vaultnotes
    if vaultnotes._board_place(path):                  # v19.1 (K7): a board note is read from the record
        return vaultnotes.read_note(path)
    with open(path, encoding="utf-8", errors="replace") as h:
        return h.read()


def front(text):
    import vaultnotes
    try:
        props, body = vaultnotes.front_matter(text)
    except vaultnotes.Malformed:
        return {}, text
    return props, "\n".join(body) if isinstance(body, list) else body


def questions(config):
    """[{title, rel, goal, kind, found, settled, default, undo, options, touches}] of every question note."""
    import vaultnotes
    out = []
    for rel, path in notes(config, "Questions"):
        try:
            text = read(path)
        except OSError:                          # moved since the walk, or a link to nothing: the other notes still show
            continue
        props, body = front(text)
        if props.get("type") != "question":
            continue
        fields = {k: v.strip() for k, v in FIELD_RE.findall(body)}
        parts = rel.split("/")
        title = os.path.splitext(parts[-1])[0]
        folder = parts[1] if len(parts) > 2 and vaultnotes.ID_RE.fullmatch(parts[1]) else None       # a goal's; Later is none
        prose = "\n".join(l for l in body.splitlines() if l.strip() and not l.startswith("#")
                          and not FIELD_RE.match(l) and not l.startswith("Concerns "))
        out.append({"title": title, "rel": rel, "goal": folder,
                    "kind": props.get("kind"), "found": props.get("found"),
                    "settled": fields.get("settled") if LINK_RE.search(fields.get("settled") or "") else None,
                    "default": fields.get("default") or None, "undo": fields.get("undo") or None, "options": prose.strip(),
                    "touches": sorted({m.group(1).strip() for m in LINK_RE.finditer(body)})})
    return out


def waiting(config):
    """What a letter of the owner's still waiting in the vault's mailbox settles: {"questions": titles, "decisions":
    titles, "gaps": ids}. An answer on its way is not asked for again; another's letter takes no question from him."""
    out = {"questions": set(), "decisions": set(), "gaps": set()}
    import board
    import changeorder
    import desk
    gaps = lambda text: {g.strip() for g in (changeorder.headers(text).get("gap") or "").split(",") if g.strip()}  # noqa: E731
    known = board.names_now(config.vault_dir)          # a goal or a task renamed since he wrote took its pages' titles with it: both are his
    his = (config.owner_mailbox.lower(), "owner")
    for name, text in _letters(config):               # his by its name, which the fence holds to the writer, and by From:
        brought = desk.document_of(config, name)           # v2.0.0 (part 5, K4): a document of his, or the vault's order from one
        given = changeorder.headers(text) if changeorder.is_change_order(text) else {}
        if brought is not None or given.get("delivery") and desk.owners_words(config, "%s/%s" % (
                config.mailbox(config.vault_stem), name), given["delivery"], given.get("from")):
            text = text if brought is None else brought
            out["gaps"].update(gaps(text) if changeorder.is_change_order(text) else ())
            continue
        if (mailnames.parse(name) or {}).get("sender") not in his or str((FROM_RE.search(text) or [None, ""])[1]).lower() not in his:
            continue
        if changeorder.is_change_order(text):              # its gaps, as the vault's command reads them
            out["gaps"].update(gaps(text))
            continue
        text = FENCED_RE.sub("", text)
        out["questions"].update(n for t in RULES_RE.findall(text) for n in (t, _title_now(known, t)))
        out["decisions"].update(n for t in SETTLES_RE.findall(text) for n in (t, _title_now(known, t)))
    return out


def _title_now(known, title):
    """A page's title as the board's renaming left it: each goal and task it names by the name it has now."""
    moves = {f: g for f, g in known.goals.items() if f != g}
    moves.update((n, known.get("tasks", n) or n) for n in naming.in_text(title) if naming.TASK_RE.fullmatch(n))
    return naming.renamed(title, {f: g for f, g in moves.items() if f != g})


def in_his_change_order(config, rec):
    """The gaps a change order of the owner's, waiting for the vault, closes, by their names now: nothing more is asked of
    him there."""
    return {rec.known().now(g) for g in waiting(config)["gaps"]}


def _letters(config):
    box = os.path.join(config.correspondence, config.mailbox(config.vault_stem))
    out = []
    try:
        names = sorted(os.listdir(box))
    except OSError:
        return out
    for n in names:
        if n.endswith(".md"):
            try:
                out.append((n, read(os.path.join(box, n))))
            except OSError:
                continue
    return out


# ---------------------------------------------------------------- writing

def next_number(config):
    """One past the highest decision number in the vault or promised by a letter the vault has not yet handled, so
    rulings sent in a row take a number each."""
    width, top = 4, 0
    found = [D_RE.match(os.path.basename(rel)) for rel, _ in notes(config, "Decisions")]
    promised = [d for _, text in _letters(config) for d in PLACE_RE.findall(FENCED_RE.sub("", text))]
    for digits in [m.group(1) for m in found if m] + promised:
        top, width = max(top, int(digits)), max(width, len(digits))
    return "D-%0*d" % (width, top + 1)


def fence(text):
    """A backtick fence longer than any run of backticks in text, so a fenced block inside it arrives whole."""
    runs = [len(r) for r in re.findall(r"`+", text)]
    return "`" * max(3, max(runs, default=0) + 1)


def now(config):
    import zoneinfo
    try:
        return datetime.datetime.now(zoneinfo.ZoneInfo(config.timezone))
    except Exception:
        return datetime.datetime.now(datetime.timezone.utc)


def decision_note(config, by, title, answer, links):
    number = next_number(config)
    full = "%s %s" % (number, title)
    note = ("---\ntype: decision\nby: %s\nmade: %s\ntags: [decision]\n---\n\n# %s\n\n%s\n\n%s\n"
            % (by, now(config).strftime("%Y-%m-%dT%H:%M"), full, answer.strip(),
               " ".join("[[%s]]" % l for l in links)))
    return "Decisions/%s.md" % full, full, note


def note_in(letter):
    """(vault-relative path, note text) the letter carries for the vault to place: the `Place:` line and the fenced
    block after it."""
    m = NOTE_RE.search(letter)
    if not m:
        raise Refused("the letter carries no note to place")
    return m.group(1), m.group(3) + "\n"


def answer_question(config, title, text, name=None):
    """The owner's answer to an open question note, as one letter to the vault in the ruling's form. -> {"file":
    "<mailbox>/<name>"}. An answer on its way to the vault is one: a second is refused."""
    name = name or config.owner_mailbox
    asked = [q for q in questions(config) if q["title"] == title and not q["settled"]]
    if len(asked) > 1:                       # a letter names a note by its title: nothing says which this one would settle
        raise Refused("%d open questions are titled %r (%s): the vault gives each a title of its own first" % (
            len(asked), title, ", ".join(q["goal"] or "no goal" for q in asked)))
    q = asked[0] if asked else None
    if q is None:
        raise Refused("no open question %r" % title)
    if title in waiting(config)["questions"]:
        raise Refused("%r is answered already: the letter waits for the vault" % title)
    if not (text or "").strip():
        raise Refused("a ruling carries its answer")
    if len(text) > MAX_ANSWER:
        raise Refused("an answer is at most %d characters; this one is %d" % (MAX_ANSWER, len(text)))
    rel, full, note = decision_note(config, "owner" if name == config.owner_mailbox else name, title, text,
                                    [title] + q["touches"][:3])
    f = fence(note)
    body = "\n".join(["**Rules:** [[%s]]" % title, "",
                      "Place the decision note below as written, and mark the question settled:: [[%s]]. Each section it "
                      "shapes records it: approved:: [[%s]]." % (full, full), "",
                      "**Place:** %s" % rel, "", f + "markdown", note.rstrip("\n"), f])
    subject = "Ruling: %s" % title
    try:
        filed = letterfile.write(config.correspondence, name, [config.mailbox(config.vault_stem)], subject,
                                 "%s: %s" % (ASKING, subject), body, now(config), handled=config.layout["handled"])
    except letterfile.WriteError as e:
        raise Refused("the letter could not be filed: %s" % e)
    return {"file": "%s/%s" % filed[0]}
