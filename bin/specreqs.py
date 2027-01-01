#!/usr/bin/env python3
"""specreqs.py -- v2.0.0 (K4): the spec's requirements, as the board reads them. Standard library only.

A task lists the spec requirement it is to meet by the spec's own ID (`- clock-store-commits-r2`); its words stay on the
spec's page, and every command that shows them reads them there. A requirement of a built section whose change waits in a
pending callout (changeorder.py) reads as it is to read; one the callout removes is `removed`.

K5: tests written before this factory keep the tags they carry. `Board/Old tags.md` in the vault says which spec requirement each
proves, a row a pair, so one tag may prove several and one requirement be proved by several:

  | Old tag | Requirement |
  | --- | --- |
  | p1-t2-r1 | clock-store-commits-r1 |

A test with an old tag counts for what its rows name. A tag that is a requirement's own name today too would be taken for the wrong
one, so a list that holds one is refused whole: it counts for nothing until it is put right.

A task's entry the spec dropped, or drops, carries `removed::`: what is left to do is to retire its tests.
"""
import collections
import hashlib
import os
import re
import subprocess
import sys

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (os.path.join(KIT, "hooks"), os.path.join(KIT, "hooks", "capcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import names as naming  # noqa: E402
import reqform  # noqa: E402

# text: the sentence. lines: its lines under it (the examples). how: None where it stands in the section; "added", "changed"
# or "removed" where a pending callout says so
Spec = collections.namedtuple("Spec", "id page path text lines how")
CALLOUT_RE = re.compile(r"^>\s*\[!pending\]")
SAYS_RE = re.compile(r"^(?:(?P<added>Added, as) (?P<a>[a-z0-9-]+-r[0-9]+):|(?P<changed>Changed,) (?P<c>[a-z0-9-]+-r[0-9]+), to read:"
                     r"|(?P<removed>Removed:) (?P<r>[a-z0-9-]+-r[0-9]+)|Prose(?: removed)?(?:, (?:to read|added))?:)\s*$")
REQ_ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*-r[0-9]+")
OLD_TAGS = "Board/Old tags.md"                            # K5: tests written before this factory, by the tags they carry
KEPT = ("says", "said_at", "past", "was", "was_at")        # what the record keeps of a task's entry and its note does not show
NO_ROW = "removed from the spec: its tests order retires its tests, and nothing of it is judged here"
SINCE = "not proven since the spec changed it"
NO_TESTS = "it had no test to retire"
SETTLED = "  removed:: the spec drops it: " + NO_TESTS
REMOVED = "  removed:: the spec drops it: its tests are retired"


def _said(lines):
    """A callout's item: `- <sentence>` and the lines under it. -> (its sentence, those lines)."""
    lines = [l for l in lines if l.strip()]
    return re.sub(r"^-\s+", "", lines[0]).strip() if lines else "", lines[1:]


def of_page(text, page, path=""):
    """{id: Spec} of one spec page."""
    out = {}
    for rid, it in reqform.items(text).items():
        if text.splitlines()[it["start"]].startswith(">"):
            continue
        m = reqform.ANY_ITEM_RE.match(it["lines"][0])
        out[rid] = Spec(rid, page, path, m.group("text").strip(), it["lines"][1:], None)
    lines, inside, taking = text.splitlines(), False, None
    code = reqform.fenced(lines)

    def put():
        if taking and taking[1] in ("added", "changed"):
            said, under = _said(taking[2])
            if said:
                out[taking[0]] = Spec(taking[0], page, path, said, under, taking[1])
        elif taking and taking[1] == "removed":
            was = out.get(taking[0])
            out[taking[0]] = Spec(taking[0], page, path, was.text if was else "", was.lines if was else [], "removed")
    for i, line in enumerate(lines):
        if i in code or not line.startswith(">"):
            put()
            inside, taking = False, None
            continue
        if CALLOUT_RE.match(line):
            put()
            inside, taking = True, None
            continue
        if not inside:
            continue
        said = re.sub(r"^> ?", "", line)
        m = SAYS_RE.match(said)
        if m:
            put()
            how = "added" if m.group("added") else "changed" if m.group("changed") else "removed" if m.group("removed") else None
            taking = (m.group("a") or m.group("c") or m.group("r"), how, []) if how else None
        elif taking:
            taking[2].append(said)
    put()
    return out


class Pages(dict):
    """{id: Spec} of a vault. before(rid): its words, short, when Board/Old tags.md took up the row that says older tests prove it, from
    the vault's history; None where that cannot be told."""
    def __init__(self, vault):
        super().__init__()
        self.vault, self._before = vault, {}

    def _git(self, *args):
        got = subprocess.run(["git", "-C", self.vault] + list(args), capture_output=True, encoding="utf-8", errors="replace")
        return got.stdout if got.returncode == 0 else ""

    def before(self, rid):
        if rid not in self._before:
            self._before[rid] = self._find(rid)
        return self._before[rid]

    def _find(self, rid):
        if rid not in self or rid not in proved_before(self.vault):
            return None
        rows, sha, at = [], "", 0
        for l in self._git("blame", "--line-porcelain", "--", OLD_TAGS).split("\n"):
            if re.match(r"[0-9a-f]{40} ", l):
                sha = l[:40]
            elif l.startswith("committer-time "):
                at = int(l.split()[1])
            elif l.startswith("\t|") and rid in [c.strip().strip("`").lstrip("^") for c in l.split("|")] and sha.strip("0"):
                rows.append((at, sha))
        if not rows:
            return None
        import takein
        sha, taken = min(rows)[1], ((takein.read(self.vault) or {}).get("requirements") or {}).get(rid) or {}
        waits = taken.get("waits") or (taken.get("free") or {}).get("changed") or taken.get("callout")          # a callout's words, which those tests are not of

        def on(path):
            text = self._git("show", "%s:./%s" % (sha, path))
            return of_page("\n".join(l for l in text.split("\n") if not (waits and l.startswith(">"))), os.path.basename(path)[:-3], path).get(rid)
        was = on(self[rid].path)
        if was is None:                           # a hand moved it to another page
            pages = [p for p in self._git("ls-tree", "-r", "-z", "--name-only", sha, "--", "Specs").split("\0") if p.endswith(".md")]
            was = next((x for x in map(on, pages) if x is not None), None)
        return digest(was) or None


def read(vault):
    """{id: Spec} of every spec page under Specs/, first page first where two hold one ID."""
    import changeorder
    out = Pages(vault)
    for rel in sorted(p for got in changeorder.spec_pages(vault).values() for p in got):
        try:                                                 # a byte that is no UTF-8 is `factory check vault`'s to name
            with open(os.path.join(vault, rel), encoding="utf-8", errors="replace") as h:
                text = h.read()
        except FileNotFoundError:
            continue
        for rid, s in of_page(text,
                              os.path.basename(rel)[:-3], rel).items():
            out.setdefault(rid, s)
    return out


def parse_old_tags(text, known, dropped=()):
    """The list, read. known: every requirement's own ID now. dropped: those the spec dropped and a task still lists, whose tests
    a row still names. -> ({old tag: {requirement}}, [(line, what is wrong)], whether it is
    refused whole). A row that names no requirement of today is wrong and counts for nothing; the others do."""
    out, wrong, refused, header = {}, [], False, False
    for n, line in enumerate(text.split("\n"), 1):
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip().strip("`").lstrip("^") for c in s.strip("|").split("|")]
        if not header:
            header = [c.lower() for c in cells] == ["old tag", "requirement"]
            if not header:
                return {}, [(n, "its table is not | Old tag | Requirement |")], True
            continue
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        if len(cells) != 2 or not all(cells):
            wrong.append((n, "a row is an old tag and one requirement it proves"))
            refused = True
        elif cells[0] in known:
            wrong.append((n, "%s is a requirement's own name now, and here an old tag for %s: a test tagged so cannot be told from a "
                          "new one, and the whole list is refused until this is put right" % (cells[0], cells[1])))
            refused = True
        elif not REQ_ID_RE.fullmatch(cells[0]):
            wrong.append((n, "%s is no tag testing/factory_req.py takes (like p1-t2-r1): tag its tests anew" % cells[0]))
            refused = True
        elif cells[1] not in known and cells[1] not in dropped:
            wrong.append((n, "%s is said to prove %s, which is in neither the spec nor a task" % (cells[0], cells[1])))
        else:
            out.setdefault(cells[0], set()).add(cells[1])
    if not header:
        return {}, [(1, "it holds no table | Old tag | Requirement |")], True
    return ({} if refused else out), wrong, refused


def dropped(rec):
    """The spec requirements a task of the board lists, whether the spec has them still or not."""
    import board
    return {r["id"] for t in rec.tasks.values() for r in board.requirements(t) if is_spec(r)}


def retiring_now(rec):
    """Those an open task lists to retire their tests, which stand until its order's commit is in."""
    import board
    return {r["id"] for i, t in rec.tasks.items() if not t.get("left") and (board.task_state(rec, i) or t["front"].get("state")) != "done"
            for r in board.requirements(t) if is_spec(r) and is_removed(r) and not settled(r)}


def old_tags(vault, known, dropped=()):
    """{old tag: {requirement}}: what the vault's list says, {} with no list or one that is refused."""
    import board
    text = board._read_text(os.path.join(vault, OLD_TAGS))
    return {} if text is None else parse_old_tags(text, known, dropped)[0]


def _rows(vault):
    """The list's rows as they are written, the header's with them."""
    import board
    return [[c.strip().strip("`").lstrip("^") for c in l.strip().strip("|").split("|")]
            for l in (board._read_text(os.path.join(vault, OLD_TAGS)) or "").split("\n") if l.strip().startswith("|")]


def listed_old(vault):
    """Every old tag the list names, whatever else is wrong with it: no new requirement takes one's name."""
    return {r[0] for r in _rows(vault) if r[0]}


def proved_before(vault):
    """The requirements the list's rows name: tests from before this factory prove them."""
    return {r[1] for r in _rows(vault) if len(r) == 2 and REQ_ID_RE.fullmatch(r[1])}


def gone(vault):
    """The requirements the spec dropped that a task lists still, whose tests were accepted once, or that a test from before proves: no
    new one takes such a name."""
    import board
    names = proved_before(vault)
    if board.exists(vault):
        rec = board.load(vault)
        names |= dropped(rec) | {r for o in rec.orders.values() for r in o.get("says") or {}}
    return names - set(read(vault))


def meant(tags, old):
    """A test's tags with each old one as the requirements it proves."""
    return {(rid, existing, run) for t, existing, run in tags for rid in old.get(t, (t,))}


def digest(spec):
    """What a requirement says, short, to tell whether the spec changed it since; "" for one the spec drops or lacks."""
    return "" if spec is None or spec.how == "removed" else words(spec)


def words(spec):
    """What tests were accepted on, short: the words, of one a waiting change removes too; "none" for one on no page."""
    if spec is None:
        return "none"
    said = "\n".join(reqform.normal([spec.text] + list(spec.lines)))
    return hashlib.sha256(said.encode("utf-8")).hexdigest()[:16]


def is_spec(r):
    """Whether a task's requirement is the spec's own, not one the task keeps."""
    return bool(r.get("spec"))


def is_removed(r):
    """Whether a task lists it to retire its tests: the spec dropped it."""
    return bool(r.get("removed")) or any(l.strip().startswith("removed::") for l in r.get("lines") or [])


def settled(r):
    """Whether the spec dropped it with no test to retire: nothing is left to do for it, and no order is asked for."""
    return bool(r.get("settled")) or any(l.strip().startswith("removed::") and l.rstrip().endswith(NO_TESTS) for l in r.get("lines") or [])


def drop(rec, item, r, tests=True):
    """Says on an entry of a task (item) that the spec dropped it. tests: whether any test of it is there to retire, which the task then
    owes; with none, nothing is."""
    r["lines"] = [l for l in r.get("lines") or [] if not l.strip().startswith(("met::", "removed::"))] + [REMOVED if tests else SETTLED]
    for k in KEPT:
        r.pop(k, None)
    owes = set(item.get("gained") or []) - {r["id"]}
    if tests:
        r["past"] = newest(rec, item["id"])
        owes.add(r["id"])                         # which may open it again, with no report refused
    if owes or item.get("gained"):
        item["gained"] = sorted(owes)


def newest(rec, task):
    """The number of a task's newest order. An entry's `past` is what it was when the entry became owed: the orders up to it settle
    nothing, as they were written, and some confirmed, before."""
    import board
    return max([board.order_number(o["id"]) for o in board.task_orders(rec, task)] or [0])


def retiring(rec, task, r):
    """The orders written to retire the tests of one the spec dropped: a tests order's confirm finds each test that still names it."""
    import board
    return [o for o in board.task_orders(rec, task) if o.get("kind") in ("tests", "one", None) and r["id"] in board.coverable(rec, o)
            and board.order_number(o["id"]) > r.get("past", 0)]


def said(r, spec):
    """A task's requirement word for word: its own text, or what the spec says. spec: read(vault)."""
    if not is_spec(r):
        return r["text"]
    got = spec.get(r["id"])
    if is_removed(r):
        return "removed from the spec%s: %s" % (" (it read: %s)" % got.text if got and got.text else "", NO_TESTS if settled(r) else "retire its tests")
    return got.text if got else "in no spec page"


def under(r, spec):
    """The lines under a task's requirement: the spec's examples, for one of the spec's."""
    got = spec.get(r["id"]) if is_spec(r) and not is_removed(r) else None
    return [l.strip() for l in got.lines] if got else []


def accepted(rec, rid, repo=None, besides=None, until=None):
    """The order whose tests of this requirement were accepted last, in one repository (None: in any), or None. Its `says`
    holds what the spec said then. besides: an order that does not count, the one being asked about; until: nor do those from then on."""
    import places
    held = [o for o in rec.orders.values() if o.get("kind") != "met" and rid in (o.get("says") or {}) and o["id"] != besides
            and (repo is None or places.repo_of(rec, o) in (repo, None)) and (until is None or (o.get("said_at") or 0) < until)]
    return max(held, key=lambda o: (o.get("said_at") or 0, o["id"]), default=None)


def tests_left(rec, rid, before):
    """The repositories that hold tests of a requirement still: {name}, None for one not known. There they were accepted, and retired
    by no order since. A code order accepts none, but may have come without a tests order, so its words count as older than any retiring;
    so do tests from before this factory (before: proved_before, Board/Old tags.md), wherever they are."""
    import places
    held, retired = {}, {}
    for o in rec.orders.values():
        repo, at = places.repo_of(rec, o), o.get("said_at") or 0
        if rid in (o.get("retired") or []):
            retired[repo] = max(retired.get(repo, 0), at)
        elif rid in (o.get("says") or {}):
            held[repo] = max(held.get(repo, 0), 0 if o.get("kind") == "code" else at)
    if rid in before:
        held.setdefault(None, 0)
    return {r for r, at in held.items() if at > max([t for x, t in retired.items() if r is None or x in (r, None)], default=-1)}


def to_retire(vault, rec, rid, item):
    """Whether a task (item) that lists a requirement the spec dropped has tests of it to retire: those of its own repository; for one of the
    owner's, which works in none, any."""
    left, name = tests_left(rec, rid, proved_before(vault)), (item.get("front") or {}).get("component")
    return bool(left & {name, None}) if name and name != "owner" else bool(left)


def met_before(r, spec):
    """Whether a task's requirement was said met on other words than the spec's now. One on no page may be on its way to another, and the
    check names it; one the spec drops needs nothing built, and is listed again as dropped."""
    return "says" in r and bool(digest(spec.get(r["id"]))) and r["says"] != digest(spec[r["id"]])


def unmet(r, changed=False):
    """An entry said met is so no more. changed: as the spec says otherwise since; what it was said met on stays then, as its older tests
    prove that (proved_on). A claim denied or taken back says nothing of them."""
    if changed and r.get("says"):
        r.update(was=r["says"], was_at=r.get("said_at") or 0)
    for k in ("says", "said_at"):
        r.pop(k, None)
    r["lines"] = [l for l in r.get("lines") or [] if not l.strip().startswith("met::")]


def judged_on(o):
    """{requirement: what the spec said, short, of what an order proved}: its tests' words, or a check's, one filed on the owner's run not yet
    confirmed too."""
    return o.get("says") or o.get("checked_on") or (((o.get("report") or {}).get("said") or {}) if o.get("kind") == "met" else {})


def behind(orders, r, spec):
    """Whether the spec says otherwise of a task's requirement than when the newest of these orders of it had its tests accepted, or was a check of it, and none
    was asked for since (`past`)."""
    import board
    with_words = [o for o in orders if judged_on(o).get(r["id"]) and board.order_number(o["id"]) > r.get("past", -1)]
    if not with_words or not is_spec(r) or is_removed(r) or not digest(spec.get(r["id"])):
        return False
    return judged_on(max(with_words, key=lambda o: (o.get("said_at") or 0, board.order_number(o["id"]))))[r["id"]] != digest(spec[r["id"]])


def proved_on(rec, r, spec, repo=None, until=None):
    """What the spec said, short, of a requirement no order's tests were accepted for, when its older tests were last known to prove it in this repository: at its
    last confirmed check, when it was said met, or when the list of old tags took it up. None: not known."""
    import board
    import places
    here = lambda o: repo is None or places.repo_of(rec, o) in (repo, None)  # noqa: E731
    met = [x for i, t in rec.tasks.items() for x in board.requirements(t) if x["id"] == r["id"] and here({"task": i})]      # on whichever task
    held = [(o.get("said_at") or 0, o["checked_on"][r["id"]]) for o in rec.orders.values() if (o.get("checked_on") or {}).get(r["id"]) and here(o)] + [
        (x.get(at) or 0, x[k]) for x in met for k, at in (("says", "said_at"), ("was", "was_at")) if x.get(k)]
    held = [h for h in held if until is None or h[0] < until]
    return max(held)[1] if held else spec.before(r["id"]) if hasattr(spec, "before") else None


def may_change(rec, spec, o, until=None):
    """The spec requirements whose frozen tests this order may change: those it is given whose words the spec changed since
    their tests were accepted in its repository, and those the spec drops; where no acceptance is on record, since its older tests were
    known to prove it (proved_on), and those a pending callout changes. until: as it stood then. -> {id: "changed" | "removed"}"""
    import board
    import places
    task, out = rec.tasks.get(o.get("task") or ""), {}
    may = set(board.coverable(rec, o))
    for r in board.requirements(task) if task else []:
        if not is_spec(r) or r["id"] not in may:
            continue
        now, last = spec.get(r["id"]), accepted(rec, r["id"], places.repo_of(rec, o), o["id"], until)
        if is_removed(r):
            if now is None or now.how == "removed":          # or the change that dropped it was taken back (board.unmeet)
                out[r["id"]] = "removed"
        elif now is not None and now.how != "removed" and (
                last["says"][r["id"]] != digest(now) if last else now.how == "changed" or proved_on(rec, r, spec, places.repo_of(rec, o), until) not in (None, digest(now))):
            out[r["id"]] = "changed"
    return out


def known(rec, spec):
    """Every requirement a test may be tagged with: the spec's, and those a task or a goal keeps of its own."""
    import board
    return set(spec) | {r["id"] for item in list(rec.tasks.values()) + list(rec.goals.values())
                        for r in board.requirements(item) if not is_spec(r)}


def conformance(vault, rec):
    """{task or goal, by the name it has now: {requirement: its row}} from the conformance notes; one that cannot be read has none."""
    import vaultnotes
    out, now = {}, rec.known().now
    found = vaultnotes.grouped_notes(os.path.join(vault, "Conformance"), vault=vault)
    for rel, path in sorted(found, key=lambda f: now(os.path.basename(f[0])[:-3]) == os.path.basename(f[0])[:-3]) if isinstance(
            found, list) else []:                                # a task given away has a note under each name: its own now is read last
        nid = os.path.basename(rel)[:-3]
        try:
            out.setdefault(now(nid), {}).update(vaultnotes.parse_conformance(vaultnotes.read_note(path), nid)["rows"])
        except vaultnotes.Malformed:
            continue
    return out


def judged_by_its_tests(rec, o, rid, spec):
    """Whether the spec changed a requirement since the tests a code order builds to were accepted, its own tests order's or older ones."""
    import places
    if not o.get("says") and any((rec.orders.get(a) or {}).get("kind") == "tests" and rec.orders[a]["status"] not in ("done", "withdrawn")
                                 for a in o.get("after") or []):
        return False                                             # its own tests are still being written
    then = (o if o.get("says") else accepted(rec, rid, places.repo_of(rec, o), o["id"]) or {}).get("says") or {}
    return then.get(rid) not in (None, words(spec.get(rid)))


def of_order(rec, o, spec):
    """What an order covers, word for word, [lines]: each requirement by its ID, the examples under it, and the frozen tests it
    may change, as the inspector is told them."""
    import board
    import inspections
    task, out, covers = rec.tasks.get(o.get("task") or ""), [], board.coverable(rec, o)
    for r in board.requirements(task) if task else []:
        if r["id"] in covers:
            gap = " (a gap: factory board gap add)" if is_spec(r) and not is_removed(r) and r["id"] not in spec else ""
            out.append("^%s %s%s" % (r["id"], said(r, spec) if inspections.kind_of(o) == inspections.TESTS or not is_removed(r) or settled(r) else NO_ROW, gap))
            if inspections.kind_of(o) == inspections.CODE and o.get("status") != "done" and not is_removed(r) and judged_by_its_tests(rec, o, r["id"], spec):
                out.append("  the spec changed it since its tests were accepted: build to those tests; its task owes an order for the rest")
            out += ["  " + l for l in under(r, spec)]
    return out + (inspections.may_lines(rec, spec, o, inspections.kind_of(o)) if out else [])


def record(rec, rid, spec, conf=None, before=()):
    """What the board knows of a requirement: {"id", "state", "tests", "tasks", "open", "orders"}, or None for one no task
    lists. It is `proven` only when a task has built it as the spec says it now, and every open task that lists it has. conf: {task: its conformance
    rows}: a row that reads failing or waits on the owner says so, that of the newest task that has one. before: proved_before(vault)."""
    import board
    import closing
    import places
    tasks = sorted((t for t in rec.tasks if any(r["id"] == rid for r in board.requirements(rec.tasks[t]))), key=naming.sort_key)
    if not tasks:
        return None
    entry = {t: next(r for r in board.requirements(rec.tasks[t]) if r["id"] == rid) for t in tasks}
    orders = sorted((o for o in rec.orders.values() if o.get("task") in entry and rid in board.coverable(rec, o)
                     and o.get("status") != "withdrawn"), key=lambda o: naming.sort_key(o["id"]))
    dropped_now = digest(spec.get(rid)) == "" and is_spec(entry[tasks[-1]])
    checked = {o["task"] for o in orders if o.get("kind") == "met" and o["status"] == "done"}          # one said met is, once it is confirmed
    built = [t for t in tasks if closing.finished(rec, t, entry[t]) and (dropped_now or not is_removed(entry[t])) and (
        is_removed(entry[t]) or t in checked or closing._built(rec, t, rid) or board.task_state(rec, t) == "done" or rec.tasks[t].get("left")
        or any(l.strip().startswith("met:: built by ") for l in entry[t].get("lines") or []))]
    left = [t for t in tasks if t not in built and not rec.tasks[t].get("left")
            and (board.task_state(rec, t) or rec.tasks[t]["front"].get("state")) != "done"]      # one closed with no order was no fault
    tests = {}
    for o in orders:
        for src in ((o.get("frozen") or {}).get("tests"), (o.get("report") or {}).get("tests")):
            if (src or {}).get(rid):
                tests[src[rid]] = o["id"]
    row = next((conf[t][rid] for t in reversed(tasks) if rid in (conf or {}).get(t, {})                # one that left without building
                and (not rec.tasks[t].get("left") or closing.finished(rec, t, entry[t]))), None)       # it says nothing of it
    state, now = "proven" if built and not left else "not proven", spec.get(rid)
    said_then = {}                                # {repository, None where not known: what each acceptance there had, by its tests, or met}
    for o in orders:
        if o["task"] in built and (o.get("says") or o.get("checked_on") or {}).get(rid):
            said_then.setdefault(places.repo_of(rec, o), []).append((o.get("said_at") or 0, (o.get("says") or o["checked_on"])[rid]))
    for t in built:
        if entry[t].get("says"):
            said_then.setdefault(places.repo_of(rec, {"task": t}), []).append((entry[t].get("said_at") or 0, entry[t]["says"]))
    anywhere = said_then.pop(None, [])            # one not known counts as every repository (places.repo_of)
    said_then = {r: had + anywhere for r, had in said_then.items()} or ({"": anywhere} if anywhere else {})
    old = [r for r, had in said_then.items() if max(had)[1] != digest(now)]
    if state == "proven" and old and now is not None and now.how != "removed":
        state = "not proven since the spec changed it" + (" in " + ", ".join(sorted(old)) if len(said_then) > 1 else "")
    held = tests_left(rec, rid, before)
    if state == "proven" and not dropped_now and not held and any(rid in (o.get("retired") or []) for o in rec.orders.values()):
        state = "not proven: its tests were retired"          # the spec dropped it, and has it again
    if dropped_now:
        gone = [t for t in built if is_removed(entry[t])]
        state, tests = ("removed", {}) if gone and not left and not held else ("dropped by the spec, its tests not retired yet%s" % (
            " in " + ", ".join(sorted(r for r in held if r)) if held - {None} else ""), tests)
    elif row and row["result"] == "replaced" and not is_spec(entry[tasks[-1]]):             # by the task that has it in `replaces:`; its tests bear the new IDs
        state, tests = "replaced by %s" % ", ".join(row["by"]), {}
    elif state == "proven" and row and row["result"] in ("failing", "owner run"):
        state = {"failing": "failing", "owner run": "waits on the owner's run"}[row["result"]]
    return {"id": rid, "state": state, "tests": sorted(tests), "tasks": tasks, "open": left, "orders": [o["id"] for o in orders],
            "commit": row["commit"] if row else None}


def retired(vault):
    """The requirements the spec dropped whose tests are gone, as `show` says of each: nothing fails or waits on a run of one, whatever a
    conformance note says."""
    import board
    if not board.exists(vault):
        return set()
    rec = board.load(vault)
    ids = {r["id"] for t in rec.tasks.values() for r in board.requirements(t) if is_spec(r) and is_removed(r)}
    spec, before = (read(vault), proved_before(vault)) if ids else ({}, set())
    return {r for r in ids if record(rec, r, spec, None, before)["state"] == "removed"}


def taken_in(vault, rid, now=None, rec=None):
    """What a project taken in says of a requirement no task lists (bin/takein.py), as `record` says it; None where it says nothing.
    now: the spec's own, as it says it today. rec: the board, whose tasks may have done since what older ones were to."""
    import takein
    r = ((takein.read(vault) or {}).get("requirements") or {}).get(rid) if vault else None
    if r is None:
        return None
    if rec is not None and r.get("free") and "held" not in r:
        import sorting
        if sorting.worked(vault, rec, r["open"]):              # the older tasks say nothing of it any more
            r = dict({k: v for k, v in r.items() if k not in takein.STANDING}, **{k: v for k, v in r["free"].items() if k in takein.STANDING})
    if now is None and (not r.get("over") or r.get("why") == takein.NO_TEST):          # a goal's: signed off there, and its tests say more; else the board says how it stands
        return None
    state = r["state"] + (": " + r["why"] if r.get("why") else "")
    if r["state"] == "proven" and "says" in r and r["says"] != digest(now):
        state = SINCE if digest(now) else "dropped by the spec, its tests not retired yet"
    elif takein.UNBUILT in (r.get("why") or "") and now is not None and now.how is None and digest(now) not in ("", r.get("says")):
        state = SINCE                             # the page says neither that change nor that one waits
    return {"id": rid, "state": state, "tests": r["tests"], "tasks": [], "open": [], "orders": [],
            "commit": ", ".join(r["commits"]) or None}


def left_all(rec, got):
    """Whether each task that lists a requirement has left the board, or was closed with no order: none built it and none is to, so it stands as it did before them
    (taken_in). One moved is still to be built, by the task it went to."""
    import closing
    import sorting
    st = closing.of(rec)

    def over(t):
        seen = set()
        while t not in seen and (rec.tasks.get(t) or {}).get("left"):
            seen.add(t)
            t = rec.tasks[t]["left"].get("to")
        return not t or bool(seen) and st.done(t) or t in rec.tasks and sorting.ended(rec, rec.tasks[t]) is not None
    return got["state"] == "not proven" and not got["open"] and all(over(t) for t in got["tasks"])


def stands_now(rec, vault, rid, spec, conf=None, before=()):
    """`record`, or what a project taken in says where the board has nothing of its own to say."""
    got = record(rec, rid, spec, conf, before)
    if got is None or left_all(rec, got):
        came = taken_in(vault, rid, spec.get(rid), rec)
        return got if came is None else dict(came, tasks=got["tasks"]) if got else came
    if vault and got["state"] == "proven":
        import sorting
        import takein
        r = ((takein.read(vault) or {}).get("requirements") or {}).get(rid) or {}
        still = [t for t in r.get("open") or [] if "held" not in r and not sorting.worked(vault, rec, [t])]
        if still:                                 # one new task did its part, and what others of the older factory ask of it is to be done yet
            return dict(got, state="not proven: %s, of the older factory, %s still to be done" % (", ".join(still), "is" if len(still) == 1 else "are"))
    return got


def show(rec, rid, spec, conf=None, before=(), vault=None):
    """`factory board show <requirement>`: its state, its words, its tests and what touched it, [lines]; [] for none known."""
    import board
    got, now = stands_now(rec, vault, rid, spec, conf, before), spec.get(rid)
    if got is None and now is None:
        return []
    got = got or {"state": "on no task", "tests": [], "tasks": [], "open": [], "orders": [], "commit": None}
    out = ["%s · %s" % (rid, got["state"] + (": open on %s" % ", ".join(got["open"]) if got["open"] else ""))]
    if now is not None:
        out.append("spec: %s%s · %s" % (now.page, ", %s by a change that waits to be built" % now.how if now.how else "", now.text))
    else:
        own = next((r for t in [rec.tasks[t] for t in got["tasks"]] or rec.goals.values() for r in board.requirements(t) if r["id"] == rid), {})
        out.append("its %s own: %s" % ("task's" if got["tasks"] else "goal's", own["text"]) if own and not is_spec(own) else "in no spec page")
    out += ["%s: %s" % (k, ", ".join(got[k])) for k in ("tests", "tasks", "orders") if got[k]]
    return out + (["read at: %s" % got["commit"]] if got["commit"] else [])
