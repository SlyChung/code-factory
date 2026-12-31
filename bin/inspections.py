#!/usr/bin/env python3
"""inspections.py -- v22.2 (K1, K3, K4, K5): one subagent inspects a report; the inspector files what it answers.
Standard library only.

  factory board brief <wo>                  what the order-inspector reads first: the order, how strict it is judged,
                                            which look this is, what earlier rulings said, and the form of its answer
  factory board brief <wo> --check <file>   its own check of its answer, before it returns: the refusals of `rule`
  factory board rule <wo> --answer <file>   the inspector files the answer as the ruling; one that is missing, not in
                                            the form, or of another order or commit is refused and nothing is ruled
  factory board fault <wo> ...              a fault found later in work that was confirmed

The answer is one JSON object (FORM). The kit works out what it can itself, and refuses an answer that says otherwise:
how strict the order is (K3: the planner's mark, the setting's paths, an earlier raise; an answer may raise it, never
lower it), which look this is (K4: a fault in a part that did not change, and that no earlier denial named, does not
deny again but by one of the four exceptions; it is filed once as a task for the planner), and how many words it may
be. What only a reader can judge (whether a wrong build is one the requirement's words rule out) is method/inspection.md's.

The record of each ruling (K5) is <tools_dir>/floor/rulings.jsonl: {"what": "brief" | "ruling" | "found later", ...}.
"""
import datetime
import functools
import json
import os
import re
import shlex
import time

import board
import copies
import specreqs
import names as naming  # noqa: E402  (hooks/, on the path from vaultnotes)

# K3: the three things that make an order strict, by the words the planner and the answer mark them with
RISKS = {
    "data": "stored data",
    "access": "keys, sign-in or permissions",
    "contract": "a contract other repositories depend on",
}
# K3: each question an inspection asks: (the kinds of order it is asked of, strict only, its words). The page's
# checklists carry the same names.
TESTS, CODE, MET = "tests", "code", "met"
QUESTIONS = {
    "tagged": ((TESTS,), False, "a requirement with no test tagged with its ID; of one removed from the spec, a test that is still"),
    "exercises": ((TESTS,), False, "a test that exercises something easier than its requirement"),
    "fails now": ((TESTS,), False, "a new test that does not fail on the current code"),
    "can pass": ((TESTS,), False, "a test that cannot pass, or pins more than its requirement"),
    "testable": ((TESTS,), False, "a requirement that cannot be tested as written"),
    "replaces": ((TESTS,), False, "a frozen test changed whose requirement the spec did not change, nor `replaces:` names"),
    "not built": ((TESTS,), False, "the tests pass with the requirement not built"),
    "opposite": ((TESTS,), False, "the tests pass with the requirement's opposite built"),
    "limit": ((TESTS,), False, "the tests pass past a limit the requirement itself states"),
    "own words": ((TESTS,), False, "the tests pass on a wrong build the requirement's own words rule out"),
    "pending": ((CODE,), False, "a requirement still on the pending list"),
    "frozen": ((CODE,), False, "a frozen test changed since its commit was accepted"),
    "passes": ((CODE,), False, "a test that fails, or that did not run"),
    "matches": ((CODE,), False, "code that does not do what the requirement says"),
    "generated file": ((TESTS, CODE), False, "a generated file `factory table check` refuses"),
    "page false": ((TESTS, CODE), False, "the space's page says what this commit made untrue; one that could say more is no fault, nor is a change that waits on a filed `a rules edit`"),
    "met": ((MET,), False, "the place named does not meet the requirement"),
    "failed write": ((TESTS, CODE), True, "a write that fails half way"),
    "two at once": ((TESTS, CODE), True, "two of them at once"),
    "wrong permission": ((TESTS, CODE), True, "a caller without the permission"),
}
# K4: what a second look's fault stands on: an earlier denial named it, the part changed since, or one of the four
# exceptions (board.second_look_denies), which deny in a part that did not change too
NAMED, CHANGED = "named", "changed"
EXCEPTIONS = {
    "loses data": "it loses data",
    "records something false": "it records something false",
    "stops for good": "it stops a running part for good",
    "security hole": "it opens a security hole",
}
FORM = """{"order": "<wo>", "commit": "<the commit you judged>", "verdict": "confirm" or "deny",
 "risk": "light" or "strict", "touches": [any of %(risks)s; empty for light], "why": "<why light or strict>",
 "faults": [{"requirement": "<id>", "question": "<a question below>", "where": "<path:line>", "what": "<the fault>",
             "on": "named", "changed" or an exception; a second look's only,
             "overturns": {"look": <n>, "why": "<why that ruling was wrong>"}; where it contradicts an earlier ruling}],
 "later": [a second look's new faults in parts that did not change: requirement, question, where, what],
 "rows": [{"requirement": "<id>", "test": "<test>", "result": %(results)s,
           "run": {"command": "<it>", "cwd": "<the folder>", "user": "<the user>"}; an `owner run` row's only}],
 "vault": ["<what to tell the vault: drift, a requirement that cannot be tested as written>"]}"""
KEYS = ("order", "commit", "verdict", "risk", "touches", "why", "faults", "later", "rows", "vault")
RESULTS = ("passing", "failing", "pending", "owner run")       # the conformance note's (vaultnotes)
OWNER_RUN = "owner run"
PROVED = ("passing", OWNER_RUN)        # what a code order's confirmed requirement reads: proved, or the owner's to run


class Wrong(board.Refused):
    """An answer that is not ruled on: missing, not in the form, or of another order, commit or look."""


# ---------------------------------------------------------------- the record's folder

def record_path(config):
    import floor
    return os.path.join(floor.folder(config), "rulings.jsonl")


def note(config, line):
    """One line of the record. A line that cannot be written is lost, never the ruling."""
    try:
        path = record_path(config)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as h:
            h.write(json.dumps(line, ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False


def lines(config):
    """The record's lines, oldest first; one that does not read is left out."""
    out = []
    try:
        with open(record_path(config), encoding="utf-8") as h:
            for raw in h:
                try:
                    got = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(got, dict) and isinstance(got.get("t"), (int, float)):
                    out.append(got)
    except OSError:
        pass
    return out


# ---------------------------------------------------------------- the order, as the kit knows it

def kind_of(o):
    """The questions an order is asked: a tests order's, a code order's (a chore's too) or a check order's."""
    if o.get("kind") == "met":
        return MET
    return TESTS if o.get("kind") == "tests" or board.phase_of(o) == "tests" else CODE


def earlier(o):
    """The rulings on what this order is reported for now, oldest first: its denials since it was last confirmed
    (an order of two phases confirms its tests, then starts again on its code)."""
    out = []
    for r in o.get("rulings") or []:
        out = [] if r.get("verdict") == "confirm" else out + [r]
    return out


def look(o):
    return len(earlier(o)) + 1


def repository(config, rec, o):
    """-> (the repository's name, its path or None)."""
    import places
    import spaces
    name = places.repo_of(rec, o)
    if name == "vault":
        return name, config.vault_dir
    got = [(n, s["dir"]) for n, s in spaces.found(config) if name is None or n == name]
    sha = (o.get("report") or {}).get("commit")
    if sha and (name is None or not got):                 # its task names none of them: the commit tells
        got = [(n, s["dir"]) for n, s in spaces.found(config) if _holds(s["dir"], sha)]
    return got[0] if len(got) == 1 else (name, None)


def _no_repository(config, rec, o):
    """[why nothing of an order can be accepted]: what it did to the tests is read in a repository, and none is known (v2.0.0, K4). []
    for a check, which has no commit, and in a factory that names no space and has no repository in any room."""
    import spaces
    if kind_of(o) == MET or not config.spaces and not spaces.unlisted(config):
        return []
    return ["the kit finds no one repository of the crews' that holds that commit: the order is reported again at the commit its work is in"]


def _git(path, *args):
    """git in a space's repository, whose settings may name programs: with nobody's rights then (copies.raw). What is no UTF-8 raises."""
    return copies.raw(path, *args, text=True, encoding="utf-8")


def _holds(path, sha):
    try:
        return _git(path, "cat-file", "-e", sha + "^{commit}").returncode == 0
    except OSError:
        return False


def _branch(config, path):
    """The branch the kit goes by there: its crew's, whatever is checked out; the vault's is the one it is on."""
    import fleetkit
    return next(("refs/heads/" + b for p, b in fleetkit.crew_repositories(config) if p == path), "HEAD")


def _newest(config, path):
    try:
        got = _git(path, "rev-parse", "--verify", "--quiet", _branch(config, path) + "^{commit}") if path else None
    except OSError:
        got = None
    return ", " + got.stdout.strip() if got is not None and got.returncode == 0 else ""


def _merged(config, path, sha):
    try:
        return _git(path, "merge-base", "--is-ancestor", sha, _branch(config, path)).returncode == 0
    except OSError:
        return False


def _is_file(path, sha, name):
    try:
        return _git(path, "cat-file", "-e", "%s:%s" % (sha, name)).returncode == 0
    except OSError:
        return False


def _from_the_top(config, rec, o, what, f):
    """The fault's place, its path written from the repository's top as git writes it. A path elsewhere (a throwaway
    copy's) is no place in the work judged."""
    name, _ = _place(f["where"])
    if not name.startswith(("/", "~", "../")):
        return
    _, path = repository(config, rec, o)
    inside = os.path.relpath(os.path.realpath(name), os.path.realpath(path)) if path and name.startswith("/") else ".."
    if inside == "." or inside.split(os.sep)[0] == "..":
        raise Wrong("%s: %s is no path in the repository: write it from the repository's top, like store/clock.py:12" % (
            what, name))
    f["where"] = f["where"].replace(name, inside, 1)


def _where_to_look(config, o):
    """For a repository the kit cannot tell: the folders of the room that reported, where its commit is."""
    agent = config.agents.get(o.get("agent")) or {}
    dirs = [config.at_root(d) for d in [agent.get("dir")] + list(agent.get("also_dirs") or []) if d]
    return ": find the one that holds the commit, in %s" % (" or ".join(dirs) or "the rooms' folders")


def _names(path, *args):
    """The paths a git command names, or None when it cannot be told: each as it is written (-z: git quotes a name past
    ASCII otherwise), a file moved by both its names."""
    try:
        got = _git(path, *(args[:1] + ("--name-only", "--no-renames", "-z") + args[1:]))
    except (OSError, UnicodeDecodeError):
        return None
    return sorted({l for l in got.stdout.replace("\n", "\0").split("\0") if l}) if got.returncode == 0 else None


def commits(o):
    """-> (the commit reported, the first commit reported to these looks)."""
    now = (o.get("report") or {}).get("commit")
    before = [r.get("commit") for r in earlier(o)]
    return now, (before[0] if before else now)


@functools.lru_cache(maxsize=None)
def _by_hand():
    """git's option for what was put right by hand in a merge. Before 2.35: what the result has as neither side did."""
    said = re.search(r"([0-9]+)\.([0-9]+)", board.git(".", "--version").stdout)
    return "--remerge-diff" if said and (int(said.group(1)), int(said.group(2))) >= (2, 36) else "-c"


def _its_own(config, o, path, now, *seen):
    """v2.0.0 (part 3): the paths the commits of an order's own branch changed, `seen` and before left out: not what its space's branch
    brought into it, whose merge counts only for what was put right by hand."""
    return _names(path, "log", "--format=", _by_hand(), now, "--not", _theirs(config, o), *seen)


def _theirs(config, o):
    """What its space's branch holds without the order."""
    s, merge = config.spaces.get(o["copy"]["space"]) or {}, o.get("merge") or {}
    return merge["before"] if merge.get("commit") else "refs/heads/%s" % s.get("branch")


def touched(config, rec, o):
    """The paths the order's work changed, or None when it cannot be told: a code order's from the commit its tests were
    accepted at; any other's own commit (a merge by what it brought in) and every one since its pick, and on a second look
    every commit since the first."""
    _, path = repository(config, rec, o)
    now, first = commits(o)
    if path is None or not now or not first:
        return None
    frozen = (o.get("frozen") or {}).get("commit") if kind_of(o) == CODE else None
    if o.get("copy"):
        return _its_own(config, o, path, now, *filter(None, [frozen]))
    if frozen:
        return _names(path, "diff", frozen, now)
    if not isinstance(o.get("picked_at"), (int, float)):
        return None                                       # how far back its work goes cannot be told
    got = [_names(path, "show", "--format=", "-m", "--first-parent", first),
           _names(path, "log", "--format=", "-m", "--first-parent", "--since=@%d" % o["picked_at"], first),
           _names(path, "diff", first, now) if first != now else []]
    return None if None in got else sorted(set(sum(got, [])))


def changed_since(config, rec, o):
    """K4: the paths changed since the last look, or None when it cannot be told (a ruling before v22.2 has no commit)."""
    before = earlier(o)
    _, path = repository(config, rec, o)
    now, last = (o.get("report") or {}).get("commit"), before[-1].get("commit") if before else None
    if path is None or not now or not last:
        return None
    return _its_own(config, o, path, now, last) if o.get("copy") else _names(path, "diff", last, now)


def _on_changed_line(config, rec, o, where):
    """Whether `store/clock.py:12`, or any line of `store/clock.py:10-20`, was written since the last look; one that names
    no line, whether anything in the file was. False when it cannot be told."""
    named = _place(where)[1]
    if o.get("copy") and _path(where) not in (changed_since(config, rec, o) or ()):
        return False                                      # v2.0.0 (part 3): or the space's branch brought it
    _, path = repository(config, rec, o)
    now, last = (o.get("report") or {}).get("commit"), earlier(o)[-1].get("commit")
    if path is None or not now or not last:
        return False
    def written(since):
        got = _git(path, "diff", "-U0", "--no-renames", since, now, "--", _path(where))
        hunks = re.findall(r"^@@ -\S+ \+([0-9]+)(?:,([0-9]+))? @@", got.stdout, re.M) if got.returncode == 0 else []
        # lines taken away leave none of their own: the line before the cut and the one after stand for them
        return [(int(at), int(at) + (1 if n == "0" else int(n or 1) - 1)) for at, n in hunks]
    try:
        spans = written(last)
        if o.get("copy"):                                 # nor a line of the file that the space's branch brought: it is as the branch has it
            base = _git(path, "merge-base", _theirs(config, o), now).stdout.strip()
            spans = [(max(a, c), min(b, d)) for a, b in spans for c, d in (written(base) if base else ()) if max(a, c) <= min(b, d)]
    except (OSError, UnicodeDecodeError):
        return False
    if spans and not _is_file(path, now, _path(where)):
        return True                                       # the file itself is gone: whatever line it is cited at
    return bool(spans) if not named else any(lo <= last and first <= hi for first, last in spans for lo, hi in named)


def _under(path, pattern):
    """A setting's path: a folder (`store/`, `store`, `*/migrations/`) and all in it, or a pattern (`*.sql`). `**/` is
    any depth, none too; `./` is the whole repository."""
    import fnmatch
    pattern = re.sub(r"^(?:\./+)+", "", pattern.strip())
    folder = pattern.rstrip("/")
    if folder in ("", ".") or any(_under(path, folder[:m.start()] + folder[m.end():])
                                  for m in re.finditer(r"(?:^|(?<=/))\*\*/", folder)):
        return True
    return path == folder or path.startswith(folder + "/") or any(
        fnmatch.fnmatchcase(path, p) for p in (folder, folder + "/*"))


def strict_why(config, rec, o):
    """K3: why the kit itself holds the order strict: [(the risk or None, words)]; [] leaves it to the inspection. The
    planner's mark, a path the setting always counts, and an earlier inspection's raise, which nothing takes back."""
    out = [(r, "the planner marked %s" % RISKS.get(r, r)) for r in o.get("risk") or []]
    out += [(r, "an earlier inspection found it touches %s" % RISKS.get(r, r)) for r in o.get("raised") or []]
    name, _ = repository(config, rec, o)
    known = name == "vault" or name in config.spaces
    paths = config.board["vault_strict"] if name == "vault" else config.spaces[name]["strict"] if known else []
    where = "board.vault_strict" if name == "vault" else "spaces.%s.strict" % name
    if not known and kind_of(o) != MET and (name or config.board["vault_strict"] or any(s["strict"] for s in config.spaces.values())):       # never in silence
        out.append((None, "%s is no space of this factory, so its `strict` cannot be told" % name if name else
                    "a `strict` or `board.vault_strict` is set, and the order's space is not known"))
    if paths and kind_of(o) != MET:
        changed = touched(config, rec, o)
        if changed is None:
            out.append((None, "%s names paths, and what the order changed cannot be told" % where))
        else:
            hit = [p for p in changed if any(_under(p, s) for s in paths)]
            if hit:
                out.append((None, "it changes %s, which %s always counts" % (", ".join(hit[:3]), where)))
    return out


def filed_before(rec, o):
    """The new faults of earlier looks, already tasks: [{"task", "requirement", "question", "where", "what"}]."""
    return [f for r in o.get("rulings") or [] for f in r.get("filed") or []]


# ---------------------------------------------------------------- the answer

def answer_path(config, oid, n):
    """Where an order-inspector writes its answer: a folder of the factory's own in the system temp folder, the one place
    beside its scratchpad the fence lets it write."""
    return os.path.join(config.fence["system_temp"], "%s-rulings" % re.sub(r"[^a-z0-9-]+", "-", config.slug),
                        "%s-look-%d.json" % (oid, n))


def _text(value, what, need=True):
    if value is None and not need:
        return ""
    if not isinstance(value, str) or (need and not value.strip()):
        raise Wrong("%s is %s" % (what, "missing" if value in (None, "") or isinstance(value, str) else "not words"))
    return " ".join(value.split())


def _list(doc, key):
    got = doc.get(key)
    if got is None:
        return []
    if not isinstance(got, list):
        raise Wrong("`%s` is a list" % key)
    return got


def parse(raw):
    """The answer's text -> its fields, each of its kind and nothing it does not take. Judged against the order in judge."""
    try:
        doc = json.loads(raw)
    except ValueError as e:
        raise Wrong("it is no JSON object (%s)" % e)
    if not isinstance(doc, dict):
        raise Wrong("it is no JSON object")
    extra = sorted(set(doc) - set(KEYS))
    if extra:
        raise Wrong("%s: no field of the answer (%s)" % (", ".join(extra), ", ".join(KEYS)))
    out = {k: _text(doc.get(k), "`%s`" % k) for k in ("order", "verdict", "risk", "why")}
    out["commit"] = _text(doc.get("commit"), "`commit`", need=False)
    if out["verdict"] not in ("confirm", "deny"):
        raise Wrong("`verdict` is confirm or deny, not %r" % out["verdict"])
    if out["risk"] not in ("light", "strict"):
        raise Wrong("`risk` is light or strict, not %r" % out["risk"])
    out["touches"] = [_text(t, "a risk in `touches`") for t in _list(doc, "touches")]
    unknown = [t for t in out["touches"] if t not in RISKS]
    if unknown:
        raise Wrong("`touches`: %s; the three are %s" % (", ".join(unknown), ", ".join(RISKS)))
    for key in ("faults", "later"):
        out[key] = [_fault(f, "%s %d" % ("fault" if key == "faults" else "`later` fault", n), key == "faults")
                    for n, f in enumerate(_list(doc, key), 1)]
    out["rows"] = []
    for n, r in enumerate(_list(doc, "rows"), 1):
        if not isinstance(r, dict):
            raise Wrong("row %d is not an object" % n)
        row = {"requirement": _text(r.get("requirement"), "row %d's `requirement`" % n).lstrip("^"),
               "test": _text(r.get("test"), "row %d's `test`" % n, need=False),
               "result": _text(r.get("result"), "row %d's `result`" % n)}
        if row["result"] not in RESULTS:
            raise Wrong("row %d's `result` is one of %s, not %r" % (n, ", ".join(RESULTS), row["result"]))
        if r.get("existing") is True:
            row["existing"] = True
        run = r.get("run")
        if row["result"] == OWNER_RUN:
            if not isinstance(run, dict) or set(run) != {"command", "cwd", "user"}:
                raise Wrong("row %d is the owner's to run: `run` holds its command, cwd and user, for the run request" % n)
            row["run"] = {k: _text(run[k], "row %d's `run` %s" % (n, k)) for k in ("command", "cwd", "user")}
        out["rows"].append(row)
    out["vault"] = [_text(v, "a line of `vault`") for v in _list(doc, "vault")]
    return out


def _fault(f, what, may_stand):
    if not isinstance(f, dict):
        raise Wrong("%s is not an object" % what)
    takes = ("requirement", "question", "where", "what") + (("on", "overturns") if may_stand else ())
    extra = sorted(set(f) - set(takes))
    if extra:
        raise Wrong("%s: %s: no field of it (%s)" % (what, ", ".join(extra), ", ".join(takes)))
    out = {"requirement": _text(f.get("requirement"), "%s's `requirement`" % what, need=False).lstrip("^")}
    for k in ("question", "where", "what"):
        out[k] = _text(f.get(k), "%s's `%s`" % (what, k))
    if out["question"] not in QUESTIONS:
        raise Wrong("%s: %r is no question (%s)" % (what, out["question"], ", ".join(QUESTIONS)))
    if f.get("on") is not None:
        out["on"] = _text(f["on"], "%s's `on`" % what)
    if f.get("overturns") is not None:
        o = f["overturns"]
        if not isinstance(o, dict) or type(o.get("look")) is not int or set(o) - {"look", "why"}:
            raise Wrong("%s's `overturns` is {\"look\": <n>, \"why\": \"<why that ruling was wrong>\"}" % what)
        out["overturns"] = {"look": o["look"], "why": _text(o.get("why"), "%s's `overturns` why" % what)}
    return out


def words(answer):
    """The words the inspector reads: every sentence of the answer; the IDs and the rows are not counted."""
    said = [answer["why"]] + answer["vault"]
    for f in answer["faults"] + answer["later"]:
        said += [f["what"], (f.get("overturns") or {}).get("why") or ""]
    return sum(len(s.split()) for s in said)


def same_commit(a, b):
    a, b = (a or "").lower(), (b or "").lower()
    return all(re.fullmatch(r"[0-9a-f]{7,64}", x) for x in (a, b)) and (a.startswith(b) or b.startswith(a))


def judge(config, rec, o, answer):
    """The answer against the order as it stands: raises Wrong with the first thing that makes it no ruling. ->
    {"raised": the risks this inspection adds, "why": the kit's own reasons it is strict}."""
    oid, asked, n = o["id"], kind_of(o), look(o)
    if answer["order"] != oid:
        raise Wrong("it is the answer for %s, not %s" % (answer["order"], oid))
    if o.get("status") != "reported":
        raise board.Refused("%s is %s: only a reported order is ruled on" % (oid, o.get("status")))
    now = (o.get("report") or {}).get("commit")
    if now and not same_commit(answer["commit"], now):
        raise Wrong("it judged commit %s, and %s was reported at %s" % (answer["commit"] or "(none named)", oid, now))
    at = repository(config, rec, o)[1]
    if not now and (not same_commit(answer["commit"], answer["commit"]) or at and not _merged(config, at, answer["commit"])):
        raise Wrong("%s was reported with no commit, so the answer names the one it was read at, and %s" % (
            oid, "%r is none of the repository's branch" % answer["commit"] if answer["commit"] else "it names none"))
    cap, have = config.board["answer_words"], words(answer)
    if have > cap:
        raise Wrong("it is %d words, over board.answer_words (%d): say each fault in fewer" % (have, cap))
    why = strict_why(config, rec, o)
    if answer["risk"] == "light" and answer["touches"]:
        raise Wrong("it says light and that the order touches %s, which makes it strict" % ", ".join(answer["touches"]))
    if answer["risk"] == "light" and why:
        raise Wrong("it says light, and the order is strict: %s; an inspection raises an order, never lowers it" % why[0][1])
    left = [r for r, _ in why if r and r not in answer["touches"]]
    if left:
        raise Wrong("`touches` leaves out %s: %s" % (left[0], next(w for r, w in why if r == left[0])))
    if answer["risk"] == "strict" and not answer["touches"] and not why:
        raise Wrong("it says strict and `touches` names none of the three (%s): nothing else makes an order strict"
                    % ", ".join(RISKS))
    if answer["verdict"] == "confirm" and answer["faults"]:
        raise Wrong("it confirms and names %d fault%s" % (len(answer["faults"]), "" if len(answer["faults"]) == 1 else "s"))
    if answer["verdict"] == "deny" and not answer["faults"]:
        raise Wrong("it denies and names no fault")
    may = board.coverable(rec, o)
    before = earlier(o)
    changed = changed_since(config, rec, o) if n > 1 else None
    for what, faults in (("fault", answer["faults"]), ("`later` fault", answer["later"])):
        for i, f in enumerate(faults, 1):
            _judge_fault(config, "%s %d" % (what, i), f, asked, answer["risk"], may, oid)
            _from_the_top(config, rec, o, "%s %d" % (what, i), f)
    if n == 1:
        for i, f in enumerate(answer["faults"], 1):
            if f.get("on") or f.get("overturns"):
                raise Wrong("fault %d: `on` and `overturns` are a second look's, and this is %s's first" % (i, oid))
        if answer["later"]:
            raise Wrong("`later` is a second look's: on the first look every fault found denies")
    else:
        for i, f in enumerate(answer["faults"], 1):
            _judge_second(config, i, f, before, changed, lambda: now and at and asked != MET and tests_wrong(config, rec, o, asked, now, at)[1])
        for i, f in enumerate(answer["later"], 1):
            if at and now and not any(_is_file(at, c, _path(f["where"])) for c in (now, before[-1].get("commit")) if c):
                raise Wrong("`later` fault %d: the repository holds no %s: write its place as store/clock.py:12" % (
                    i, _path(f["where"])))
            if any(_same_fault(x, f) and _place(x["where"]) == _place(f["where"]) for r in before for x in r.get("faults") or []):
                raise Wrong("`later` fault %d: an earlier denial named it: if it still stands it denies, `on` named" % i)
            if _on_changed_line(config, rec, o, f["where"]):
                raise Wrong("`later` fault %d: %s changed since the last look: a fault there denies, `on` changed" % (
                    i, f["where"]))
    if answer["later"] and not (o.get("task") and (rec.tasks.get(o["task"]) or {}).get("front")):
        raise Wrong("`later`: %s has no task to file beside; say it in `vault`" % oid)
    gone = {r["id"] for r in board.requirements(rec.tasks.get(o.get("task") or "") or {}) if specreqs.is_removed(r)}
    retired = [r["requirement"] for r in answer["rows"] if r["requirement"] in gone]
    if retired:
        raise Wrong("a row names %s, which the spec dropped: its tests are retired, and it has no row" % retired[0])
    unknown = [r["requirement"] for r in answer["rows"] if may and r["requirement"] not in may]
    if unknown:
        raise Wrong("a row names %s, no requirement %s covers (%s)" % (unknown[0], oid, ", ".join(may)))
    built = [r for r in answer["rows"] if r["result"] != "pending" and not (
        r["result"] == "passing" and r.get("existing"))] if asked == TESTS else []
    if built:                                             # whatever the verdict: each row goes in the conformance note
        raise Wrong("these are tests, and its row for %s reads %s: its code is not written, so it is `pending`; "
                    "`passing` takes \"existing\": true, for a test marked as covering what the code does already" % (
                        built[0]["requirement"], built[0]["result"]))
    denied = {f["requirement"] for f in answer["faults"]}
    proved = [r for r in answer["rows"] if r["requirement"] in denied and r["result"] in PROVED]
    if proved:
        raise Wrong("it denies %s, and its row reads %s: a requirement denied is proved by nothing" % (
            proved[0]["requirement"], proved[0]["result"]))
    if answer["verdict"] == "deny":                       # nothing is run by the owner of work that comes back changed
        for r in answer["rows"]:
            r.pop("run", None)
    if answer["verdict"] == "confirm":
        rows = {r["requirement"] for r in answer["rows"]}
        missing = [r for r in may if r not in rows and r not in gone]
        if missing:
            raise Wrong("it confirms with no row for %s: every requirement has its row" % ", ".join(missing))
        unproved = [] if asked == TESTS else [r for r in answer["rows"] if r["result"] not in PROVED]
        if unproved:
            raise Wrong("it confirms, and its row for %s reads %s: a requirement confirmed is %s" % (
                unproved[0]["requirement"], unproved[0]["result"], " or ".join(PROVED)))
        wrong = tests_wrong(config, rec, o, asked, now, at)[1] if now and at and asked != MET else _no_repository(config, rec, o) if now else []
        if wrong:
            raise Wrong("it confirms, and at %s %s" % (now, "; ".join(wrong)))
    had = set(o.get("risk") or []) | set(o.get("raised") or [])
    answer["commit"] = now or answer["commit"]             # as it was reported, whatever length the answer gave it in
    return {"raised": [r for r in answer["touches"] if r not in had], "why": [w for _, w in why]}


def _elsewhere(theirs, name, crews):
    """Whether an order works in another repository than name: by a name some crew's repository has. crews: those names."""
    return theirs != name and theirs in crews


def accepted_at(rec, o, name, crews=()):
    """The commits of a repository whose tests stand accepted: each tests and code order's that was confirmed; a merge he only checked
    accepts none, for a crew's branch holds the work he denied too; o's own tests, where it is the code order of them."""
    import places
    out, own = [(o.get("frozen") or {}).get("commit")], {r.get("commit") for r in o.get("rulings") or []}
    for x in rec.orders.values():
        if x["id"] == o["id"] or name is not None and _elsewhere(places.repo_of(rec, x), name, crews):
            continue
        out += [c for c in _taken(x) if c not in own]         # its own tests, frozen for the code order after it, and back from the merge since
    return [c for c in dict.fromkeys(out) if c]


def _taken(x):
    """The commits of an order that were confirmed."""
    done = x.get("status") == "done" and x.get("kind") not in ("built", "merge")
    return [c for c in [(x.get("frozen") or {}).get("commit")] + ([(x.get("report") or {}).get("commit")] if done else []) if c]


def may_change(rec, spec, o, asked, until=None):
    """{requirement: why}: those whose frozen tests a report of this order may have changed, as it stood then (until). A code order
    changes none."""
    if asked != TESTS:
        return {}
    out = {r: "its task replaces it" for r in ((rec.tasks.get(o.get("task") or "") or {}).get("front") or {}).get("replaces") or []}
    out.update({r: "the spec %s it" % ("changed" if how == "changed" else "drops") for r, how in specreqs.may_change(rec, spec, o, until).items()})
    return out


def may_lines(rec, spec, o, asked):
    """What an order's agent and its inspector are told of the frozen tests it may change, [line]."""
    return ["frozen tests it may change: %s" % ("; ".join("those of ^%s (%s)" % kv for kv in sorted(may_change(rec, spec, o, asked).items()))
                                                or "none")]


def _here(rec, name, crews):
    """The orders that work in one repository, or may."""
    import places
    return [x for x in rec.orders.values() if x.get("kind") != "built" and (name is None or not _elsewhere(places.repo_of(rec, x), name, crews))]


def beside(rec, o, name, crews=()):
    """The commits the other orders of the repository were reported at: a test one of them wrote is theirs to answer for."""
    return [c for x in _here(rec, name, crews) if x["id"] != o["id"] and x.get("status") != "withdrawn"
            for c in [(x.get("report") or {}).get("commit")] + [r.get("commit") for r in x.get("rulings") or []] if c]


def in_change(rec, spec, o, path, commit, name, crews):
    """The requirements whose frozen tests other orders may be changing beneath this one: those each open tests order picked here may
    change, or one confirmed since whose accepted commit this one does not stand on. Whoever of the two wrote the change, that order's own
    inspection reads it; a withdrawn order has none, so its change is taken out again."""
    import testtags
    below, out = testtags.under(path, commit), set()
    for y in _here(rec, name, crews):
        if y["id"] != o["id"] and y.get("picked_at") and y.get("status") != "withdrawn" and (
                y.get("kind") == "tests" or board.phase_of(y) is not None) and not any(testtags.full(path, c) in below for c in _taken(y)):
            out |= set(may_change(rec, spec, y, TESTS, y.get("said_at")))
    return out


def _never_taken(rec, here, path, was, of):
    """Whether no one took a test (of: the requirements it is tagged with): no order for one of them was confirmed with it there; nor,
    with none at work for them, any order by the owner, who takes his own change of a test that way."""
    import testtags
    at_work = any(z.get("picked_at") and z.get("status") not in ("done", "withdrawn") and not _taken(z) and of & set(board.coverable(rec, z)) for z in here)
    return not any(testtags.holds(path, c, was) for z in here for c in _taken(z) if of & set(board.coverable(rec, z)) or not at_work and any(
        r.get("verdict") == "confirm" and r.get("by") == "owner" for r in z.get("rulings") or []))


def tests_wrong(config, rec, o, asked, commit, path):
    """v2.0.0 (K4): what the kit reads itself of the tests a report changed. -> ([what the brief says], [what no confirm passes])."""
    import testtags
    spec = specreqs.read(config.vault_dir)
    may, name = may_change(rec, spec, o, asked), repository(config, rec, o)[0]
    crews = set(config.spaces) | {"vault"}
    said = may_lines(rec, spec, o, asked)
    stand, here = accepted_at(rec, o, name, crews), _here(rec, name, crews)
    # its first tests or code order: a task that names no repository counts (_here), another's chore of the owner's does not
    first = min((x["picked_at"] for x in here if x.get("picked_at") and x.get("kind") in ("tests", "code", "one", None) and (x["id"] == o["id"] or (
        (rec.tasks.get(x.get("task") or "") or {}).get("front") or {}).get("component") != "owner")), default=None)
    got = testtags.changes(path, commit, stand, beside(rec, o, name, crews), first)
    if got is None:
        why = "the kit could not read what it did to the tests" if _holds(path, commit) else "the repository holds no such commit"
        return said + ["refused as it stands: " + why], [why + ": the order is reported again at the commit its work is in"]
    known, wrong = specreqs.known(rec, spec), []
    mine = (o.get("frozen") or {}).get("commit") if asked == CODE else None
    if mine and testtags.full(path, mine) not in testtags.under(path, commit):          # nor where the repository has lost it
        wrong.append("the commit does not stand on the one its tests were accepted at, %s: a branch that holds accepted tests is never rebased or "
                     "squashed; the work is put back on top of that commit" % mine[:12])
    old = specreqs.old_tags(config.vault_dir, known, specreqs.dropped(rec))

    changing = in_change(rec, spec, o, path, commit, name, crews) | set(may) if got["frozen"] else set()
    before = testtags.before(path, commit, first)
    for was, now in got["frozen"]:
        tags = specreqs.meant(was.tags, old)
        of, written = {t[0] for t in tags}, {t[0] for t in specreqs.meant(was.written, old)}
        after, kept = specreqs.meant(now.tags, old) if now else set(), {t for t in tags if t[0] not in changing}
        if of <= changing or now is not None and now.body == was.body and testtags.only_more(tags, after) and kept <= after:
            continue                                      # an old tag may give way to what it proves
        if written and written <= changing and (now.adds == was.adds and kept <= after and testtags.only_more(kept, {
                t for t in after if t[0] not in changing}) if now else was.origin not in (testtags.at(path, commit, was.origin.split("::")[0]) or {})):
            continue                                      # its class takes it from one where it may change, and puts on it what it did
        if not (before and testtags.holds(path, before, was)) and _never_taken(rec, here, path, was, of):
            continue                                      # no inspector took it yet: it came in under a confirm of something else
        wrong.append("the frozen test %s (%s) is %s, here or in a commit this stands on, which this order may not do" % (
            was.where, ", ".join(sorted(of)), "changed" if now is not None else "deleted" if was.where.split("::")[0] not in got["unread"]
            else "in a file that does not read as Python"))
    own = {r["id"] for r in board.requirements(rec.tasks.get(o.get("task") or "") or {}) if not specreqs.is_removed(r)} & set(board.coverable(rec, o))
    for t in got["wrote"]:                                # own: off the spec's page, its task not told yet: the order goes on as it was
        if not t.tags:
            wrong.append("the test %s is tagged with no requirement" % t.where)
        for rid in sorted({x[0] for x in specreqs.meant(t.tags, old)} - known - own):
            wrong.append("the test %s is tagged %s, which is %s" % (t.where, rid if rid != testtags.UNREAD else "with no plain ID",
                         "in neither the spec, nor a task, nor the old tags" if rid != testtags.UNREAD else "read by nobody: write the ID out"))
    gone = {r for r, why in may.items() if why == "the spec drops it"}
    found = testtags.tagged(path, commit) if gone else ([], [])
    if found is None:
        wrong.append("the kit could not list its tagged tests, and the spec drops %s" % ", ".join(sorted(gone)))
    tagged, unread = found or ([], [])
    left = [t for t in tagged if gone & {x[0] for x in specreqs.meant(t.tags, old)}]
    wrong += ["the test %s still names %s, which the spec drops" % (t.where, ", ".join(sorted(gone & {x[0] for x in specreqs.meant(t.tags, old)}))) for t in left]
    said += ["tests tagged %s count for ^%s (%s)" % (", ".join(sorted(t for t in old if r in old[t])), r, specreqs.OLD_TAGS)
             for r in sorted(board.coverable(rec, o)) if any(r in x for x in old.values())]
    said += ["refused as it stands: " + w for w in wrong]
    if wrong and earlier(o):
        said.append("a denial for what is refused so says `on`: %s, whatever changed since the last look" % CHANGED)
    said += ["the kit could not read %s: judge its tests yourself" % f for f in sorted(set(got["unread"]) | set(unread))]
    return said + ["the kit reads the tests' own text; a helper or a fixture they use is yours to read in the diff"], wrong


def _judge_fault(config, what, f, asked, risk, may, oid):
    if may and f["requirement"] not in may:
        raise Wrong("%s: %s is no requirement %s covers (%s)" % (what, f["requirement"] or "(none)", oid, ", ".join(may)))
    if not may and f["requirement"]:
        raise Wrong("%s: %s is no requirement %s covers (it covers none: leave it out)" % (what, f["requirement"], oid))
    kinds, strict, _ = QUESTIONS[f["question"]]
    if asked not in kinds:
        raise Wrong("%s: %r is no question of a %s order" % (what, f["question"], {MET: "check"}.get(asked, asked)))
    if strict and risk != "strict":
        raise Wrong("%s: %r is asked of a strict order only, and this answer says light" % (what, f["question"]))


def _judge_second(config, i, f, before, changed, refused):
    exceptions = config.board["second_look_denies"]
    on, over = f.get("on"), f.get("overturns")
    if on not in (NAMED, CHANGED) and on not in EXCEPTIONS:
        raise Wrong("fault %d: a second look's fault says what it stands on: `on` is %s, or an exception (%s); a new "
                    "fault in a part that did not change goes in `later`" % (i, " or ".join((NAMED, CHANGED)),
                                                                            ", ".join(exceptions)))
    if on in EXCEPTIONS and on not in exceptions:
        raise Wrong("fault %d: %r is not among board.second_look_denies: put it in `later`" % (i, on))
    if over and not 1 <= over["look"] <= len(before):
        raise Wrong("fault %d overturns look %d, and there %s %d before this one" % (
            i, over["look"], "was" if len(before) == 1 else "were", len(before)))
    if on == NAMED and not any(_names_it(r, f) for r in before):
        raise Wrong("fault %d: no earlier denial named %s for %r in %s: it is `changed`, an exception, or goes in "
                    "`later`" % (i, f["requirement"] or "this", f["question"], _path(f["where"])))
    if on == CHANGED and changed is not None and _path(f["where"]) not in changed and not refused():      # the kit's own refusal stands anywhere
        raise Wrong("fault %d: %s did not change since the last look: name the changed line it comes from, or put it in "
                    "`later`" % (i, _path(f["where"])))
    if on in EXCEPTIONS and not over:
        raise Wrong("fault %d denies in a part an earlier look passed: `overturns` names that look and why it was wrong" % i)


def _same_fault(a, b):
    """One fault said twice: its requirement, its question and its file."""
    return all(a.get(k) == b.get(k) for k in ("requirement", "question")) and _path(a["where"]) == _path(b["where"])


def _names_it(ruling, f):
    """Whether an earlier denial named this fault: its requirement, its question and its file; one from before v22.2
    recorded the requirement alone."""
    if ruling.get("faults"):
        return any(_same_fault(x, f) for x in ruling["faults"])
    return not f["requirement"] or f["requirement"] in (ruling.get("failed") or [])


def _place(where):                                       # (`tests/test_clock.py::test_tick:12` too: its file, line 12)
    """`store/clock.py:10-12,20 the write` -> ("store/clock.py", [(10, 12), (20, 20)]); no line named: (its path, []). A
    path may hold a space: it ends at its first line number, or at the first word that ends as a file's name does; `#L12` is
    line 12, and another `#` a page's heading."""
    where = re.sub(r"#L([0-9]+)(?:-L?([0-9]+))?", lambda m: ":" + "-".join(g for g in m.groups() if g),
                   where.strip().lstrip("`("))
    m = re.match(r"(.+?):([0-9]+(?:-[0-9]+)?(?:, ?[0-9]+(?:-[0-9]+)?)*)", where)
    if m:
        spans = [[int(x) for x in s.split("-")] for s in m.group(2).split(",")]
        return re.split("::|#", m.group(1))[0].strip("`").removeprefix("./"), [(min(s), max(s)) for s in spans]
    m = re.match(r"(.*?\.[A-Za-z0-9_]+)(?=[\s`(),;:#]|$)", where)
    return (m.group(1) if m else where.split()[0].strip("`(),;")).removeprefix("./"), []


def _path(where):
    return _place(where)[0]


def notes_of(answer):
    """The denial's notes: every fault, each with its question and its line."""
    out = []
    for n, f in enumerate(answer["faults"], 1):
        out.append("%d. %s%s, at %s: %s%s" % (
            n, (f["requirement"] + ", ") if f["requirement"] else "", f["question"], f["where"], f["what"],
            " (overturns look %d: %s)" % (f["overturns"]["look"], f["overturns"]["why"]) if f.get("overturns") else ""))
    return " ".join(out)


def _task_for(rec, o, f, taken, repo=None):
    """K4: a new fault in a part that did not change, as a task of the same goal and repository, for the planner. repo: where
    the order's commit is, for a chore of the owner's (v2.0.0), whose component is no repository."""
    of = rec.tasks[o["task"]]["front"]
    import closing
    st = closing.of(rec)
    goal = st.homes.get(o["task"])                 # v22.3 (K7): one carried on is the receiving goal's
    whose = o["agent"] if of.get("component") == "owner" else naming.owner(o["task"])
    tid = naming.task(naming.filed_in(goal), board.next_number(rec, "tasks", taken), whose)
    plain = board.one_line
    title = " ".join(plain(f["what"]).split()[:12])
    kind, vaults = "chore", of.get("type") == "chore" and of.get("component") == "vault"      # no section of the spec behind it
    front = {"type": kind, "id": tid, "goal": "[[%s]]" % goal, "builds": [], "component": (repo if of.get("component") == "owner" else of.get("component")) or "",
             "waits_for": [], "rank": str(of.get("rank") or 0),
             "state": "open" if vaults else "planned",      # the loop orders the vault's from there: nobody plans it
             "orders": [], "replaces": [], "holds": [], "tags": [kind]}
    body = "\n\n## Found by the inspector\n\nFound ruling on %s, in a part that did not change since its first look. For " \
           "%s, %s, at %s: %s\n" % (o["id"], f["requirement"] or "no requirement", f["question"], plain(f["where"]),
                                    plain(f["what"]))
    r = next((r for r in board.requirements(rec.tasks[o["task"]]) if r["id"] == f["requirement"]), {})
    if kind_of(o) == TESTS and specreqs.is_spec(r):        # v2.0.0 (K4): no order of this task may change its test
        body += "\nThe tests of ^%s are frozen: one changes only once the spec changes its words, by a change order, or by the owner's own " \
                "commit. Ask the vault for the change.\n" % r["id"]
    item = board._note_item("tasks", tid, front, title, body)
    item["from_order"] = o["id"]
    if st.brought(o["task"]):                     # found on what came from another goal: brought along as that was
        item["brought"] = o["task"]
        if closing.from_a_close(rec.tasks[o["task"]]):
            item["list"] = {"on": closing.PUNCH, "for": [], "because": None, "by": "kit", "at": o.get("since")}
    return item


def load_answer(path):
    try:
        with open(path, encoding="utf-8") as h:
            return parse(h.read())
    except (OSError, UnicodeDecodeError) as e:
        raise Wrong("no answer can be read at %s (%s)" % (path, getattr(e, "strerror", None) or "not text"))


AGAIN = "; nothing was ruled: brief the order-inspector again once, then report the order stuck (method/inspection.md)"


def rule(config, oid, path, who, now, reopen=False):
    """File the answer at `path` as the ruling on oid. -> (the answer, [the tasks filed]). Raises Refused; nothing is
    ruled then."""
    filed, seen = [], {}
    try:
        answer = load_answer(path)

        def answered(rec, o):
            extra, had = [], filed_before(rec, o)
            got = judge(config, rec, o, answer)
            for f in answer["later"]:
                if any(f["requirement"] == h.get("requirement") and f["question"] == h.get("question")
                       and (f["where"] == h.get("where") or _same_fault(f, h) and f["what"] == h.get("what")) for h in had):
                    continue                                  # filed at an earlier look, or twice in this answer
                item = _task_for(rec, o, f, [t["id"] for _, t in extra], repository(config, rec, o)[0])
                extra.append(("tasks", item))
                had.append(dict(f, task=item["id"]))
                filed.append(dict(f, task=item["id"]))
            seen.update(look=look(o), kind=kind_of(o), order=json.loads(json.dumps(o)))
            if got["raised"]:
                o["raised"] = (o.get("raised") or []) + got["raised"]
            why = answer["why"] if not got["why"] else "%s (%s)" % (answer["why"], "; ".join(got["why"]))
            ruling = {"look": seen["look"], "risk": answer["risk"], "touches": answer["touches"], "why": why,
                      "commit": answer["commit"]}
            ruling.update({k: v for k, v in (
                ("faults", answer["faults"]), ("filed", list(filed)),
                ("runs", [r["requirement"] for r in answer["rows"] if r.get("run")])) if v})
            name, held = repository(config, rec, o)
            return {"repo": name if held else None,          # the task may be given another component since
                    "failed": sorted({f["requirement"] for f in answer["faults"] if f["requirement"]}), "notes": notes_of(answer), "ruling": ruling, "extra": extra}
        board.rule(config.vault_dir, oid, answer["verdict"], None, who, now, reopen=reopen,
                   denials_before_stuck=config.board["denials_before_stuck"], answered=answered)
    except Wrong as problem:
        raise board.Refused("rule: %s: %s%s" % (oid, problem, AGAIN))
    record(config, oid, answer, seen, filed, who, now)
    return answer, filed


def after(answer, rec, oid):
    """What the inspector still does with a ruling filed: the conformance rows, the requirements a code order's confirm
    replaces, and what to tell the vault, [lines]."""
    out = ["row: ^%s · %s · %s · %s" % (r["requirement"], r["test"] or "-", r["result"], answer["commit"])
           for r in answer["rows"]]
    out += ["run request to file, where the goal's close batch has none for it, factory board run %s: ^%s, in %s as %s: %s" % (
        oid, r["requirement"], r["run"]["cwd"], r["run"]["user"], r["run"]["command"]) for r in answer["rows"] if r.get("run")]
    o = rec.orders.get(oid) or {}
    task = rec.tasks.get(o.get("task") or "") or {}
    import copy
    then = copy.copy(rec)                       # v2.0.0 (part 3): as it is once the kit has merged what is confirmed
    then.orders = {k: dict(x, status="done") if x.get("status") == "confirmed" and x.get("task") == o.get("task") else x for k, x in rec.orders.items()}
    if o.get("status") in ("done", "confirmed") and board.task_state(then, o.get("task")) == "done":     # the task's last
        gone = (task.get("front") or {}).get("replaces") or []
        if gone:
            out.append("close, each in its own task's note: %s, replaced by %s" % (
                ", ".join("^" + g for g in gone), ", ".join("^" + r["id"] for r in board.requirements(task))))
    return out + ["tell the vault: " + v for v in answer["vault"]]


# ---------------------------------------------------------------- K5: the record

def _starts(line, oid, reported):
    """Whether a line of the record is the start of the ruling on this report of the order."""
    return line.get("what") == "brief" and line.get("order") == oid and line.get("reported") == reported


def _reported_at(o):
    """Since when it waits for this ruling: its report, or the owner freeing it, where it was stuck between."""
    return o.get("since") or (o.get("report") or {}).get("at")


def record(config, oid, answer, seen, filed, who, now):
    """One line for the ruling: what it was, how long it waited and took (the halted time left out), and what it found."""
    import halt
    import places
    o = seen["order"]
    reported = _reported_at(o)
    start = next((l["t"] for l in lines(config) if _starts(l, oid, reported)), None)
    try:
        rec = board.load(config.vault_dir)
        repo = places.repo_of(rec, o)
    except (board.Unreadable, OSError, ValueError):
        repo = None
    return note(config, {
        "what": "ruling", "t": now, "order": oid, "kind": seen["kind"], "agent": o.get("agent"), "repo": repo, "by": who,
        "verdict": answer["verdict"], "risk": answer["risk"], "touches": answer["touches"], "look": seen["look"],
        "reported": reported, "began": start,
        "waited": halt.elapsed(config, reported, start) if reported is not None and start is not None else None,
        "took": halt.elapsed(config, start, now) if start is not None else None,
        "faults": [{k: f[k] for k in ("requirement", "question", "on") if f.get(k)} for f in answer["faults"]],
        "filed": [f["task"] for f in filed]})


def found_later(config, oid, f, who, now):
    """K5: a fault found in work an inspection confirmed: kept on the order and in the record, so lighter inspection is
    judged by what it lets through. It moves nothing: how it is put right is the finder's to file as before."""
    def apply(rec, o):
        confirmed = [r for r in o.get("rulings") or [] if r.get("verdict") == "confirm"]
        if not confirmed:
            raise board.Refused("fault: %s was never confirmed: a fault in work not confirmed is its ruling's" % oid)
        may = board.coverable(rec, o)
        if may and f["requirement"] not in may:
            raise board.Refused("fault: %s is no requirement %s covers (%s)" % (f["requirement"], oid, ", ".join(may)))
        had = o.get("found_later") or []
        if any(h.get("requirement") == f["requirement"] and h.get("where") == f["where"] for h in had):
            raise board.Refused("fault: %s at %s is recorded on %s already" % (f["requirement"], f["where"], oid))
        o["found_later"] = had + [dict(f, by=who, at=now)]
        risk.append(confirmed[-1].get("risk"))
    risk = []
    board._order_change(config.vault_dir, oid, who, now, "fault", apply)
    note(config, {"what": "found later", "t": now, "order": oid, "by": who, "requirement": f["requirement"],
                  "risk": risk[0]})


# ---------------------------------------------------------------- the brief

def began(config, oid, o, now):
    """The ruling's start, stamped by the first brief of a look that the inspector's own session or subagent reads."""
    reported = _reported_at(o)
    if not any(_starts(l, oid, reported) for l in lines(config)):
        note(config, {"what": "brief", "t": now, "order": oid, "look": look(o), "reported": reported})


def _met_at(r, report):
    """Where a check order's requirement is said met: by the owner's run it was filed on, else as its task says now, which may be since."""
    now = [l.strip()[len("met::"):].strip() for l in r.get("lines") or [] if l.strip().startswith("met::")]
    return report["met"][r["id"]] if report.get("ran") else now[-1] if now else (
        report["met"][r["id"]] if specreqs.is_removed(r) else "nowhere: the claim was taken back, as the spec changed")


def brief(config, oid, now=None, start=False):
    """What the order-inspector is given: [lines]. Everything the board and the kit know of the report, once."""
    rec = board.load(config.vault_dir)
    o = rec.orders.get(oid)
    if o is None:
        raise board.Refused("%s is no work order of the board" % oid)
    if o.get("status") == "picked" and _is_work(o):
        return work_brief(config, rec, o)
    if o.get("status") != "reported":
        raise board.Refused("brief: %s is %s: only an order in work, or a reported one, has a brief" % (oid, o.get("status")))
    if start:
        began(config, oid, o, time.time() if now is None else now)
    asked, n, why = kind_of(o), look(o), strict_why(config, rec, o)
    name, path = repository(config, rec, o)
    report, frozen = o.get("report") or {}, o.get("frozen") or {}
    task = rec.tasks.get(o.get("task") or "")
    out = ["%s: %s order of %s, reported by %s, look %d" % (
        oid, {MET: "a check", TESTS: "a tests", CODE: "a code"}[asked], o.get("task") or "no task", o.get("agent"), n),
        "repository: %s%s" % (name or "not named", " at %s" % path if path else _where_to_look(config, o))]
    if o.get("env"):                                      # v2.0.0 (part 2, K2): the versions it was built and tested on
        import versions
        out.append("environment: %s (run its tests with PYTHONNOUSERSITE=1 %s)" % (o["env"], versions.python(config, o["env"])))
    if o.get("copy") and (config.spaces.get(o["copy"]["space"]) or {}).get("test"):
        out.append("its tests: `factory copy test %s [arguments]`, in a throwaway copy at the commit reported: it says whether the run counts, "
                   "which one by hand never does" % oid)
    if report.get("commit"):
        out.append("commit: %s" % report["commit"])
    else:                                                 # a check order's: the kit made it, and reported no commit
        out.append("commit: none was reported: read it at the repository's newest%s, and name that commit" % _newest(config, path))
    if o.get("copy"):
        out += _confirmed_before(config, o)
    if frozen.get("commit"):
        out.append("tests accepted at: %s" % frozen["commit"])
    tests = dict(frozen.get("tests") or {}, **(report.get("tests") or {}))
    out.append("helpers: at most %d at once" % config.subagent_limits["inspector"]["concurrent"])
    out.append("procedure: skill %s" % ("inspect-a-tests-order" if asked == TESTS else "inspect-a-code-order"))
    may, spec = set(board.coverable(rec, o)), specreqs.read(config.vault_dir)
    out.append("requirements:")
    ran = ["%s (%s, %s)" % (x["id"], ", ".join(x.get("orders") or []), datetime.datetime.fromtimestamp(
        board.ended(x), datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")) for x in board.runs_ended_well(rec, o.get("task"))]
    for r in board.requirements(task) if task else []:
        if r["id"] in may:
            if specreqs.is_removed(r) and asked != TESTS:
                out.append("- ^%s %s: it has no row" % (r["id"], specreqs.said(r, spec) if specreqs.settled(r) else specreqs.NO_ROW))
                continue
            out.append("- ^%s %s%s%s" % (r["id"], specreqs.said(r, spec), " [test: %s]" % tests[r["id"]] if tests.get(r["id"]) else "",
                                         " [met at: %s]" % _met_at(r, report) if (report.get("met") or {}).get(r["id"])
                                         else ""))
            if asked == CODE and specreqs.judged_by_its_tests(rec, o, r["id"], spec):
                out.append("  the spec changed it since its tests were accepted: judge the code by those tests; its task owes an order for the rest")
            out += [] if specreqs.is_removed(r) else _marks(r, asked, report.get("ran"), ran, r["id"] in (report.get("met") or {})) + [
                "  " + l for l in specreqs.under(r, spec)] + _section(config, r, spec)
    if not may:
        out.append("- none: a chore; its text is what it is judged by")
        out += _said(task or {})
    out += page_lines(config, rec, o, report.get("commit"))
    if report.get("commit") and path and asked != MET:
        out += tests_wrong(config, rec, o, asked, report["commit"], path)[0]
    else:
        out += ["refused as it stands: " + w for w in _no_repository(config, rec, o)] if report.get("commit") else []
        out += may_lines(rec, spec, o, asked)
    if o.get("text"):
        out.append("the order's text: %s" % o["text"])
    if o.get("traps"):                                    # v2.0.0 (part 4, K2)
        out.append("known traps: %s" % o["traps"])
    if why:
        out.append("strict: %s. Judge it by the strict column; `touches` holds %s" % (
            "; ".join(w for _, w in why), ", ".join(sorted({r for r, _ in why if r})) or "any of the three it touches"))
    else:
        marked = o.get("risk") is not None
        out.append("%s Judge whether it touches %s: if it does it is strict, and you say which; else it is light." % (
            "the planner marked it light." if marked else "not marked.",
            "; ".join("%s (%s)" % (w, r) for r, w in RISKS.items())))
    if n > 1:
        out += _second(config, rec, o)
    if asked == TESTS:
        out.append("rows: each reads `pending`, its code not written (one the spec dropped has none); `passing` only with \"existing\": true, for a test "
                   "marked as covering what the code does already")
    out += ["questions: " + "; ".join("%s (%s%s)" % (q, w, ", strict only" if strict else "")
                                      for q, (kinds, strict, w) in QUESTIONS.items() if asked in kinds),
            "answer: write this JSON to %s, at most %d words, then run `factory board brief %s --check <that file>` and "
            "put right what it refuses:" % (answer_path(config, oid, n), config.board["answer_words"], oid),
            FORM % {"risks": ", ".join('"%s"' % r for r in RISKS), "results": " or ".join('"%s"' % r for r in RESULTS)}]
    return out


def _is_work(o):
    import places
    return places.is_work(o)


def page_lines(config, rec, o, commit=None):
    """v2.0.0 (part 2, K3): the page of the order's space, whole, as the commit has it: [lines]; [] for work in no space."""
    import spaces
    name, _ = repository(config, rec, o)
    if name not in config.spaces:
        return []
    text = spaces.page(config, name, commit, copies.path(config, o))            # as the order's own work has it
    if text is None:
        return ["its page: none: say so in your report"]
    return ["its page, %s%s, between the two lines:" % (spaces.PAGE, " at %s" % commit if commit else ""), "-" * 20] + text.split("\n") + [
        "-" * 20]


def work_brief(config, rec, o):
    """v2.0.0 (part 2, K3): what a subagent sent to work an order is given, [lines]: the order, its requirements with where each
    one's section is, and its space's page. It needs nothing from the agent that sends it."""
    task = rec.tasks.get(o.get("task") or "")
    name, path = repository(config, rec, o)
    space = config.spaces.get(name) or {}
    frozen = o.get("frozen") or {}
    asked = kind_of(o)
    out = ["%s: %s order of %s, in work by %s" % (o["id"], {MET: "a check", TESTS: "a tests", CODE: "a code"}[asked],
                                                  o.get("task") or "no task", o.get("agent")),
           "repository: %s%s" % (name or "not named", " at %s" % path if path else "")]
    copy = copies.path(config, o)
    if copy:                                              # v2.0.0 (part 3, K1)
        out.append("work only in: %s, on the branch %s: the order's own copy. Never in %s itself: only the kit writes there" % (
            copy, o["copy"]["name"], path or name))
        out.append("its tests: `factory copy test %s [arguments]`, which says whether the run counts%s" % (
            o["id"], "" if space.get("test") else "; it has no test command yet: as its page says"))
        out += _came_back(config, o)
    elif space:
        out.append("branch: %s. Its tests: %s" % (space["branch"], space["test"] or "as its page says"))
    if o.get("env"):
        import versions
        out.append("environment: %s (run its tests with PYTHONNOUSERSITE=1 %s); install nothing" % (o["env"], versions.python(config, o["env"])))
    may, tests, spec = set(board.coverable(rec, o)), frozen.get("tests") or {}, specreqs.read(config.vault_dir)
    out.append("requirements:")
    for r in board.requirements(task) if task else []:
        if r["id"] in may:
            if specreqs.is_removed(r) and asked != TESTS and not specreqs.settled(r):
                out.append("- ^%s %s" % (r["id"], specreqs.NO_ROW))
                continue
            out.append("- ^%s %s%s" % (r["id"], specreqs.said(r, spec), " [test: %s]" % tests[r["id"]] if tests.get(r["id"]) else ""))
            if specreqs.is_removed(r):
                continue
            if asked == CODE and specreqs.judged_by_its_tests(rec, o, r["id"], spec):
                out.append("  the spec changed it since its tests were accepted: build to those tests; its task owes an order for the rest")
            out += ["  " + l for l in specreqs.under(r, spec)] + _section(config, r, spec)
            for line in _marks(r, TESTS):
                out.append(line.replace("nobody here runs its test", "its test is marked `run=\"owner\"`, and nobody here runs it"))
    if not may:
        out.append("- none: a chore; its text is what it is judged by")
        out += _said(task or {})
    if frozen.get("commit"):
        out.append("tests accepted at: %s. They are frozen: nobody edits them" % frozen["commit"])
    out += may_lines(rec, spec, o, asked)
    if o.get("text"):
        out.append("the order's text: %s" % o["text"])
    if o.get("traps"):
        out.append("known traps: %s" % o["traps"])
    for n in o.get("notes") or []:
        out.append("denied before: %s" % n)
    out += page_lines(config, rec, o)
    if space:
        out.append("What you change that the page states, change on the page in the same commit; add nothing else to it.")
    return out


def _came_back(config, o):
    """What its merge sent an order back for, for the one who puts it right, [line]."""
    import score
    m = o.get("merge") or {}
    if m.get("kind") == "scan" and score.came_back(o):
        return ["the scan before its merge found what must not enter git: %s. Unless the owner allows it, take it out of every commit of its "
                "branch, not only the last" % m["why"]]
    if not score.came_back(o):                    # nor once it is reported again: a denial since is what counts
        return []
    times = m["back"] - (m.get("from") or 0)
    branch = (config.spaces.get(o["copy"]["space"]) or {}).get("branch")
    return ["came back from its merge%s: %s. %s, and change no more than it takes to fit: only that is inspected again" % (
        " (%d of %d)" % (times, config.board["merges_before_stuck"]) if times else ", and was stuck there", m["why"], "%s is merged into its branch already: put it right there" % branch if m.get("result")
        else "Merge %s into its branch, in its copy, and put it right there" % branch)]


def _confirmed_before(config, o):
    """v2.0.0 (part 3, K2): what is inspected of an order its merge sent back: only what its room changed since, [line]."""
    m = o.get("merge") or {}
    if not m.get("back") or not m.get("confirmed"):
        return []
    was, branch = m.get("result") or m["confirmed"], (config.spaces.get(o["copy"]["space"]) or {}).get("branch")
    return ["confirmed before, at %s, and sent back by its merge: %s" % (m["confirmed"][:12], m["why"]),
            "inspect only what changed since: `git log -p %s %s..%s --not %s` in the repository. The rest is confirmed, and what %s "
            "brought in was judged on its own order" % (_by_hand(), was[:12], (o.get("report") or {}).get("commit", "")[:12], branch, branch)]


def _said(task):
    """What the task's note says, its title and its prose, [lines]: all a chore with no requirement is judged by."""
    text = [l.strip() for b in task.get("body") or [] for l in b.get("text") or []]
    return ["  " + l for l in text if l and l not in ("## Requirements", "## Log")]


def _marks(r, asked=CODE, ran=None, others=(), met=False):
    """What a requirement's own marks ask of the inspection, [lines]: the owner's to run, or the vault's check. ran: the
    owner's runs the kit saw pass, on the check order it made of a task held for them. others: those its orders asked for
    that passed, which may be this one or another's: the inspector says. met: the planner recorded it met."""
    import vaultnotes
    out = []
    for line in r.get("lines") or []:
        if re.match(r"^\s*run::\s*owner\b", line):
            out.append("  the owner's to run: nobody here runs its test" + (
                "" if asked == TESTS else "; the owner has, with exit 0: its row is `passing`" if ran else "; its row is `%s`, with its `run`%s%s" % (
                    OWNER_RUN, ", or `passing` where one that ended with exit 0 is that run, made on the code as it is now: %s" % ", ".join(others) if others else "",
                    "; but its row is `passing` where the place it is met at shows that he ran it, with exit 0" if met else "")))
        m = vaultnotes.CHECK_RE.match(line)
        if m:
            try:
                paths = vaultnotes.check_paths(m.group(1)) or []
            except vaultnotes.Malformed:
                paths = []
            out.append("  no test: `%s` decides it, at the vault's commit" % " ".join(
                ["factory check vault"] + [shlex.quote(p) for p in paths]))
    return out


def _section(config, r, spec):
    """Where the spec section a requirement proves is read, [a line]: the code-checker is briefed with it, as text."""
    if not specreqs.is_spec(r) or specreqs.is_removed(r):
        return []
    if r["id"] not in spec:
        return ["  its section: ^%s, on no spec page: say it in `vault`" % r["id"]]
    got = spec[r["id"]]
    return ["  its section: the one holding ^%s in %s%s" % (r["id"], os.path.join(config.vault_dir, got.path),
                                                          ", in a pending callout" if got.how else "")]


def _second(config, rec, o):
    out = ["earlier rulings on it:"]
    for i, r in enumerate(earlier(o), 1):
        faults = r.get("faults")
        if faults:
            out += ["- look %d, at %s: %s, %s, at %s: %s" % (i, r.get("commit") or "?", f.get("requirement") or "-",
                                                           f["question"], f["where"], f["what"]) for f in faults]
        else:                                 # a ruling from before v22.2, its notes at the same place in the list
            notes = [x for x in o.get("notes") or []]
            denied = [x for x in o.get("rulings") or [] if x.get("verdict") == "deny"]
            at = denied.index(r) if r in denied else -1
            out.append("- look %d: failed %s: %s" % (i, ", ".join(r.get("failed") or []) or "-",
                                                     notes[at] if 0 <= at < len(notes) else "no notes"))
    changed = changed_since(config, rec, o)
    out.append("changed since the last look: %s" % (
        "it cannot be told; find it yourself" if changed is None else ", ".join(changed) or "nothing"))
    filed = filed_before(rec, o)
    if filed:
        out.append("filed already as tasks, not to be named again: " + "; ".join(
            "%s (%s, at %s)" % (f["task"], f["question"], f["where"]) for f in filed))
    out.append("a second look: judge what those rulings named and what changed since. Another fault, in a part that did "
               "not change, goes in `later` and does not deny, unless %s: then `on` is that exception, and `overturns` "
               "names the look that passed it" % ", or ".join(
                   "%s (%s)" % (EXCEPTIONS[e], e) for e in config.board["second_look_denies"]))
    return out


def check(config, oid, path):
    """`brief --check`: the refusal `rule` would give the answer now, or None."""
    rec = board.load(config.vault_dir)
    o = rec.orders.get(oid)
    if o is None:
        raise board.Refused("%s is no work order of the board" % oid)
    try:
        judge(config, rec, o, load_answer(path))
    except Wrong as problem:
        return str(problem)
    return None
