#!/usr/bin/env python3
"""mailclosed.py -- v17.1 (K4): is a letter finished? One test, shared by the drain hook ("finished, file these"), the
monitor (Health's counts, the waiting graph) and `factory mail sweep`.

A letter is **about a closed task** when it names at least one task, goal or work order, and every one it names is
closed on the board:
  - what it names: the `**Task:**` header's board IDs; a board ID in its file name (mailnames) or its subject; a work
    order, in either form (wo27), in its name or its subject (hooks/names.py);
  - closed: a task `done`, a goal `accomplished`; a work order, when the task whose `orders:` lists it is done (the
    board is the record of which task a work order belongs to).
Anything the board does not know (no such task, a work order no task lists) is not closed: nothing is filed on a guess.

A letter is a **notice** when its `Asking for:` asks nothing (is_notice: v17.3's openings, the first clause deciding):
it is filed once read (mail/PROTOCOL.md, "Finishing with a letter").

Only a letter's header block is read (the lines before its first blank line), never its body. Standard library and
the kit's own vaultnotes and mailnames.

    mailclosed.py list <folder> --vault <dir> [--notice-days 1] [--skip-sender <stem>] [--owner <mailbox>]
        one line per finished letter at the folder's top: <rule><TAB><name><TAB><reason>; exit 0 (nothing, or an
        unreadable vault, prints nothing)
"""
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(os.path.dirname(HERE), "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import mailnames  # noqa: E402
import names  # noqa: E402
import vaultnotes as vn  # noqa: E402

HEAD_BYTES = 8192
HEADER_RE = re.compile(r"^\*\*([A-Za-z][A-Za-z ]{0,40}):\*\*\s*(.*)$")
CLOSED = {"task": "done", "goal": "accomplished"}
NOTICE_OPENINGS = ("nothing", "none", "awareness", "no action", "for the record", "for your information", "fyi")   # v17.3
CLAUSE_RE = re.compile(r"\s*[,;:\u2014\u2013]\s*|\s+-\s+|\.(?:\s+|$)")   # a full stop too (#24's review)
# a later clause that asks for something: the ask continues past its opening, so it is not a notice (v17.3, K2)
ASKS_RE = re.compile(r"\b(decisions?|decide|reply|replies|answer|fix|approv\w*|sign[- ]?off|review|please|request\w*|"
                     r"needs?|asks?|by (?:mon|tue|wed|thu|fri|sat|sun)\w*|by tomorrow|by today|"
                     r"settle\w*|wanted|questions?|rulings?|confirm\w*|"
                     # v17.8 (K4): a letter that releases, opens, unblocks or permits anything is not a notice
                     r"releas(?:ed|es|ing)|release\s+(?:the|your|its|it|them|hold)|unblock\w*|permi(?:t|ts|tted|ssion)|"
                     r"lift(?:ed|s)?|you may|may (?:now )?(?:open|start|proceed|merge)|opens?\s+(?:the|it|task|goal)|"
                     r"go ahead)\b")   # the review of #24 (item 4)
# the review of #25 (item 1): a question or a ruling the same clause says is answered, settled, ruled or closed asks nothing
ANSWERED_WORDS = re.compile(r"^(questions?|rulings?)$")
ANSWERED_RE = re.compile(r"\b(answered|settled|ruled|closed)\b")
# the review of #26 (item 3): right after the ask word, "is", "was", "are", "been" or "now" between at most
ANSWERED_AFTER_RE = re.compile(r"\s+(?:(?:is|was|are|were|has|have|been|now|all)\s+)*(?:answered|settled|ruled|closed)\b")


def asks(clause):
    """Does this clause ask for something? "your question answered" does not; "one question for you" does. The review of
    #26 (item 3): the answered word must come after the ask word ("a question on the closed task" still asks), and a
    clause with a question mark always asks."""
    if "?" in clause:
        return True
    found = [m for m in ASKS_RE.finditer(clause) if not ANSWERED_RE.fullmatch(m.group(0))]
    if found and all(ANSWERED_WORDS.match(m.group(0)) and ANSWERED_AFTER_RE.match(clause, m.end()) for m in found):
        return False
    return bool(found)


def board(vault):
    """v22.1 (K3): _board, its every note read in one look at the record."""
    with vn.one_look(vault):
        return _board(vault)


def _board(vault):
    """-> {"states": {board ID: state}, "orders": {number: (order, task ID)}, "goals": {any name of a goal, a former one too: the
    one it has}, "requirements": {one of the spec's: [the tasks that list it]}} from the vault's goals and tasks (flat or grouped); empty when the vault cannot be read."""
    states, orders, reqs = {}, {}, {}
    for folder, parse in ((vn.GOALS, vn.parse_goal), (vn.TASKS, vn.parse_task)):
        found = vn.grouped_notes(os.path.join(vault, folder), vault=vault)
        if not found or found == vn.OUTSIDE:
            continue
        for rel, path in found:
            nid = vn.note_id(rel)
            try:
                note = parse(vn.read_note(path), nid)
            except vn.Malformed:
                continue
            states[nid] = note["state"]
            for r in note.get("requirements") or [] if parse is vn.parse_task else []:
                if r.get("spec"):
                    reqs.setdefault(r["id"], []).append(nid)
            for o in note.get("orders") or []:
                n = names.number_in("orders", vn.board_id(str(o)))
                if n:
                    orders[n] = (vn.board_id(str(o)), nid)
    return {"states": states, "orders": orders, "goals": vn.goal_names(vault), "requirements": reqs}


class Cached:
    """board(vault), read again at most every `seconds` (the monitor asks at every scan and request)."""

    def __init__(self, vault, seconds=60.0, clock=time.time):
        self.vault, self.seconds, self.clock, self.at, self.value = vault, seconds, clock, None, None

    def get(self):
        now = self.clock()
        if self.value is None or self.at is None or now - self.at >= self.seconds or now < self.at:
            self.value, self.at = board(self.vault), now
        return self.value


def head(path):
    """A letter's header block -> {label (lower case): value}: the `**Label:** value` lines before the first blank line
    that follows one. A symlink or a file that cannot be read gives {}."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return {}
    try:
        data = os.read(fd, HEAD_BYTES)
    except OSError:
        return {}
    finally:
        os.close(fd)
    out, started = {}, False
    for line in data.decode("utf-8", "replace").split("\n"):
        line = line.rstrip("\r")
        if not line.strip():
            if started:
                break
            continue
        m = HEADER_RE.match(line.strip())
        if not m:
            if started:
                break
            continue
        started = True
        out.setdefault(" ".join(m.group(1).split()).lower(), m.group(2).strip())
    return out


SPEC_REQ_RE = re.compile(r"(?<![A-Za-z0-9_-])[a-z0-9]+(?:-[a-z0-9]+)*-r[0-9]+(?![A-Za-z0-9_-])")


def settles(hd, owner=None):
    """v2.0.0 (part 5, K3): a ruling, or a vault update of the owner's (a change order): it settles something, so it is never
    finished before the vault applied it, whatever done task its subject names. owner: his mailbox's name."""
    ask = _bare(hd.get("asking for", "")).lower()
    return ask.startswith("a vault update: ruling:") or (ask.startswith("a vault update") and (
        _bare(hd.get("from", "")).lower() in ("owner", (owner or "owner").lower()) or bool(_bare(hd.get("delivery", "")))))       # K4: written from a document of his


def named(name, hd, owner=None):
    """-> (the tasks by number and the goals by name, the work orders' numbers) a letter names: its Task header, its name, its
    subject; a requirement of the spec's as ^clock-store-commits-r2. A goal the letter's name may begin with is said as p3-clock-ready*: which goal it is, if any, only the board says."""
    ids, wos = set(), set()
    if settles(hd, owner):
        return ids, wos
    parsed = mailnames.parse(name) or {}
    said = re.sub(r"[A-Za-z0-9]+", lambda m: m.group(0).lower() if names.kind_of(m.group(0).lower()) == "orders" else m.group(0),
                  _bare(hd.get("subject", "")))                   # a subject's WO7 is an order; its T1 is no task, but a part or a type
    text = _bare(hd.get("task", "")).lower() + " " + said
    for n in names.in_text(text) + names.owners_in(text) + [parsed.get("task")]:
        kind = names.kind_of(n)
        if kind == "orders":
            wos.add(names.number_in(kind, n))
        elif kind in ("tasks", "goals"):
            ids.add(names.short(n))
    ids |= {"^" + r for r in SPEC_REQ_RE.findall(text) if not names.requirement_of(r) and not names.begins_with_a_task(r)}       # v2.0.0 (K4): the spec's
    if names.goal_at(parsed.get("slug")) and not (parsed.get("task") or parsed.get("wo")):       # a number says it (mailnames.about)
        ids.add(parsed["slug"] + "*")
    if parsed.get("wo"):
        wos.add(parsed["wo"])
    return ids, wos


def closed(name, hd, brd, owner=None):
    """-> why a letter is about a closed task ("p1-t2-builders done", "p1-t2-wo7-keep-old-store done"), or None: it names nothing,
    names something open, or something the board does not know."""
    ids, wos = named(name, hd, owner)
    return closed_named(ids, wos, brd)


def closed_named(ids, wos, brd):
    """closed(), from what named() found (a reader that keeps it per letter asks again as the board changes)."""
    if not ids and not wos:
        return None
    states = brd.get("states") or {}
    by_number, tasks = brd.get("orders") or {}, {names.short(i): i for i in states}
    tasks.update((former, g) for former, g in (brd.get("goals") or {}).items() if g in states)
    why = []
    for i in sorted(ids):
        if i.startswith("^"):                                     # it closes nothing: it keeps a letter while a task that lists it is open
            lists = (brd.get("requirements") or {}).get(i[1:]) or []
            if not lists or any(states.get(t) != CLOSED["task"] for t in lists):
                return None
            continue
        if i.endswith("*"):                                       # a slug's first words: the goal they begin with, if any
            nid = tasks.get(max((g for g in tasks if (i[:-1] + "-").startswith(g + "-")), key=len, default=None))
            if nid is None:
                continue
        else:
            nid = tasks.get(i)
        st = states.get(nid)
        if st is None or st != CLOSED["goal" if names.kind_of(nid) == "goals" else "task"]:
            return None
        why.append("%s %s" % (nid, st))
    for n in sorted(wos):
        order, tid = by_number.get(n) or (None, None)
        if tid is None or states.get(tid) != "done":
            return None
        if names.short(tid) not in ids:
            why.append("%s done" % order)
    return ", ".join(why) or None


def is_notice(ask):
    """v17.3 (K2): an `Asking for:` that asks nothing. Case and markup (`*`, `_`, backticks) ignored, its first clause
    begins with an opening (nothing, none, awareness, no action, for the record, for your information, fyi) as whole
    words, and no later clause asks for something (a decision, a reply, a fix, an answer, an approval, a sign-off, a
    review, a request, "by Friday"): "awareness, no action: the release is out" is a notice; "awareness; the owner's
    decision on the zone" continues, and is not. The monitor, the watcher, the drain and the sweep all ask this."""
    v = re.sub(r"[`*_]", "", str(ask or "")).strip().lower()
    clauses = [c.strip(" .!") for c in CLAUSE_RE.split(v)]
    clauses = [c for c in clauses if c]
    if not clauses:
        return False
    first = clauses[0]
    if not any(first == o or first.startswith(o + " ") for o in NOTICE_OPENINGS):
        return False
    return not any(asks(c) for c in [first[len(o):] for o in NOTICE_OPENINGS if first.startswith(o)][:1] + clauses[1:])


def finished(path, brd, notice_seconds, now=None, owner=None):
    """-> ("closed task", why) at any age; ("notice", its ask) once its file is older than notice_seconds; else None."""
    hd = head(path)
    why = closed(os.path.basename(path), hd, brd, owner)
    if why:
        return ("closed task", why)
    if is_notice(hd.get("asking for")):
        try:
            age = (now if now is not None else time.time()) - os.lstat(path).st_mtime
        except OSError:
            return None
        if age > notice_seconds:
            return ("notice", _bare(hd["asking for"]))
    return None


def is_package(name):
    """The review of #22 (item 4): a folder named like a letter (mail/PROTOCOL.md's package: its cover letter of the same
    name, with .md, at the mailbox's top)."""
    return not name.startswith(".") and mailnames.parse(name + ".md") is not None


def has_package(folder, name):
    """A cover letter: its package folder sits beside it, so it stays with it, finished or not."""
    path = os.path.join(folder, name[:-3])
    return name.endswith(".md") and os.path.isdir(path) and not os.path.islink(path)


def letters(folder):
    """The letters at a folder's top: [(name, path)] of its regular .md files, a README left out, sorted."""
    out = []
    try:
        with os.scandir(folder) as it:
            for e in it:
                if (e.name.endswith(".md") and not e.name.startswith(".") and not e.name.lower().startswith("readme")
                        and e.is_file(follow_symlinks=False)):
                    out.append((e.name, e.path))
    except OSError:
        return []
    return sorted(out)


def _bare(v):
    return str(v).replace("`", "").replace("*", "").strip()


def main(argv):
    import argparse
    p = argparse.ArgumentParser(prog="mailclosed.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("folder")
    ls.add_argument("--vault", required=True)
    ls.add_argument("--notice-days", type=float, default=1.0)
    ls.add_argument("--skip-sender", default="")
    ls.add_argument("--owner", default="", help="the owner's mailbox: what a vault update of his settles is never finished")
    a = p.parse_args(argv)
    brd = board(a.vault)
    for name, path in letters(a.folder):
        if has_package(a.folder, name):
            continue                      # a cover letter stays beside its package (the review of #22, item 4)
        parsed = mailnames.parse(name)
        if a.skip_sender and parsed and parsed["sender"] == a.skip_sender:
            continue
        got = finished(path, brd, a.notice_days * 86400, owner=a.owner)
        if got:
            print("%s\t%s\t%s" % (got[0], name, " ".join(got[1].split())[:120]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
