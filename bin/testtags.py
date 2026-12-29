#!/usr/bin/env python3
"""testtags.py -- v2.0.0 (K4): the requirement each test of a repository is tagged with, read from its Python at a commit, with
nothing run. Standard library only.

`tests` reads one file's; `changes` says what a commit did to the tests that were frozen before it, and which tests it wrote.
A tag is `@pytest.mark.req("<id>")` on the test, on its class, or in the file's `pytestmark`, as testing/factory_req.py
takes it. A test in another language, a helper or a fixture is read by nobody here: the inspector's own reading holds there.
"""
import ast
import collections
import copy
import re
import subprocess

# where: path::Class::name. tags: {(requirement, existing, run)}. body: what the test does, its tags apart. line: its first
Test = collections.namedtuple("Test", "where tags body line")
FILE_RE = re.compile(r"(?:^|/)(?:test_[^/]*|[^/]*_test)\.py$")
PLAIN = ("object", "dict", "list", "set", "tuple", "str", "int", "Exception", "ValueError", "RuntimeError")     # a base that is no case
UNREAD = "?"                                              # a tag that is no plain text in the file


def _req(node, names):
    """The tag a call is, or None: `pytest.mark.req("t2-r1", existing=True)`, whatever `pytest.mark` or `req` is called there."""
    if not isinstance(node, ast.Call):
        return None
    f = node.func
    if not (isinstance(f, ast.Attribute) and f.attr == "req" or isinstance(f, ast.Name) and f.id in names):
        return None
    args = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
    kw = {k.arg: k.value.value for k in node.keywords if k.arg and isinstance(k.value, ast.Constant)}
    if len(args) != 1 or len(node.args) != 1 or len(kw) != len(node.keywords):          # part of it is worked out when it runs
        return UNREAD, False, None
    return args[0], bool(kw.get("existing", False)), kw.get("run")


def _tags(nodes, names):
    return {t for n in nodes for x in ast.walk(n) for t in [_req(x, names)] if t}


def _meant(node, marked):
    """A mark that is a name in the file (`@clock`), as what the name stands for there."""
    for _ in marked:
        if not (isinstance(node, ast.Name) and node.id in marked):
            break
        node = marked[node.id]
    return node


STOPS = ("skip", "importorskip", "exit", "fail", "xfail", "SkipTest")


def _outside(node):
    """A statement and what is in it, the functions and classes in it left out: what runs as the file is read."""
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
        yield node
        for x in ast.iter_child_nodes(node):
            yield from _outside(x)


def _stops(f):
    """Whether what is called stops the file (`pytest.skip`), and does not make a mark (`pytest.mark.skip`), which stops only what bears it."""
    return getattr(f, "attr", getattr(f, "id", None)) in STOPS and getattr(getattr(f, "value", None), "attr", getattr(
        getattr(f, "value", None), "id", None)) != "mark"


def _switches(body, tests=(), plain=False):
    """The statements of a file or a class, apart from its tests, that can keep a test in it from running, as text: a skip of the whole
    file, `__test__ = False`, a test's name given to something else. They are part of what each of its tests does. tests: the names a
    class has from another; plain: a class that is no unittest case, which pytest leaves out once it has a constructor."""
    out, defined = [], {x.name for n in body for x in ast.walk(n) if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    out += [ast.dump(n) for n in body if plain and getattr(n, "name", None) in ("__init__", "__new__")]
    defined |= set(tests)
    for n in body:
        inside = list(_outside(n))
        if _pytestmark([n]) or isinstance(n, ast.If) and any(isinstance(x, ast.Name) and x.id == "__name__" for x in ast.walk(n.test)):
            continue                              # read as a mark; and what runs only when the file is run by itself
        bound = {x.id for x in inside if isinstance(x, ast.Name) and not isinstance(x.ctx, ast.Load)} | {
            a.asname or a.name for x in inside if isinstance(x, (ast.Import, ast.ImportFrom)) for a in x.names}
        bound |= {name for x in inside if isinstance(x, ast.Attribute) and not isinstance(x.ctx, ast.Load)          # test_a.__test__ = False
                  for name in (x.attr, getattr(x.value, "id", ""))}
        used = {y.id for x in inside if isinstance(x, ast.Expr) for y in ast.walk(x) if isinstance(y, ast.Name)}          # pytestmark.append(...)
        if (bound | used) & {"__test__", "pytestmark"} or any(b.lower().startswith("test") for b in (bound | used) & defined) or any(
                isinstance(x, ast.Raise) or isinstance(x, ast.Call) and _stops(x.func) for x in inside):
            out.append(ast.dump(n))
    return out


class _Untagged(ast.NodeTransformer):
    """A test with its tags taken out, so that one more tag on it is no change of what it does."""

    def __init__(self, names, marked):
        self.names, self.marked = names, marked

    def _strip(self, node):
        node.decorator_list = [d for d in (_meant(x, self.marked) for x in node.decorator_list) if _req(d, self.names) is None]
        return self.generic_visit(node)
    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _strip


def tests(text, path):
    """{where: Test} of one file; None when it cannot be read as Python, or holds an expression too deep to walk."""
    try:
        return _tests(ast.parse(text), path)
    except (SyntaxError, ValueError, RecursionError):
        return None


def _tests(tree, path):
    names = {t.id for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Attribute) and n.value.attr == "req"
             for t in n.targets if isinstance(t, ast.Name)}
    marked = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    out = {}

    def of(nodes):
        """The tags of some decorators, one that is a name in the file by what the name stands for."""
        return _tags([_meant(n, marked) for n in nodes], names)

    def marks(nodes):
        """What else is on a class or a file for all its tests (a skip), as text: a part of what each does."""
        return [ast.dump(n) for n in (_meant(x, marked) for x in nodes) if _req(n, names) is None]

    classes = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}

    def held(n, seen=()):
        """The classes of this file a class takes tests from, itself first."""
        return [n] + [c for b in n.bases if isinstance(b, ast.Name) and b.id in classes and b.id not in seen + (n.name,)
                      for c in held(classes[b.id], seen + (n.name,))]

    def cased(n):
        """Whether it may be a unittest case, through a class of this file or one from elsewhere."""
        return any(not (isinstance(b, ast.Name) and (b.id in classes or b.id in PLAIN)) for c in held(n) for b in c.bases)

    def testcase(n):
        """Whether it is a unittest case by the name of a base, which may have a constructor."""
        return any(getattr(b, "attr", getattr(b, "id", "")).endswith("TestCase") for c in held(n) for b in c.bases)

    def collected(n):
        """Whether its tests are run: named Test*, or a case."""
        return n.name.startswith("Test") or cased(n)

    def put(where, t):
        """A name defined twice, in the two branches of an `if`: one test that does what each says, and tagged only where both are."""
        had = out.get(where)
        none = frozenset() if had is None or bool(had.tags) == bool(t.tags) else frozenset([(UNREAD, False, None)])
        out[where] = t if had is None else Test(where, had.tags | t.tags | none, had.body + "\n" + t.body, had.line)

    def walk(body, prefix, tags, above):
        last = {n.name: n for n in body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))}
        for n in body:
            if last.get(getattr(n, "name", None), n) is not n:                # defined again below: this one never runs
                continue
            if isinstance(n, ast.ClassDef) and collected(n):
                for c in held(n):                 # what it takes from a class that is run by itself too is read there
                    if c is n or not collected(c):
                        walk([x for x in c.body if c is n or "::".join([path] + prefix + [n.name, getattr(x, "name", "")]) not in out],
                             prefix + [n.name], tags.union(*[of(x.decorator_list) | _tags_in(x.body, of) for x in held(n)]),
                             above + [m for x in held(n) for m in marks(x.decorator_list) + marks(_pytestmark(x.body)) + _switches(
                                 x.body, {getattr(y, "name", "") for z in held(n) for y in z.body}, not testcase(n))])
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
                where, line = "::".join([path] + prefix + [n.name]), n.lineno
                got = tags | of(n.decorator_list)
                n = _Untagged(names, marked).visit(copy.deepcopy(n))        # a class may share it with another
                put(where, Test(where, frozenset(got), "\n".join(above + [ast.dump(n)]), line))
            elif not isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):          # under a condition, a `try`, a `with` or a loop: which, and where in it, is its own
                on = [type(n).__name__] + [ast.dump(x) for x in (getattr(n, "test", None), getattr(n, "iter", None)) if x is not None] + [
                    ast.dump(x.context_expr) for x in getattr(n, "items", []) if isinstance(x, ast.withitem)]
                for part in ("body", "handlers", "orelse", "finalbody", "cases"):
                    for x in [getattr(n, part, None)] if part not in ("handlers", "cases") else [h.body for h in getattr(n, part, [])]:
                        if isinstance(x, list):
                            walk(x, prefix, tags, above + [" ".join(on + [part])])
    walk(tree.body, [], _tags_in(tree.body, of), marks(_pytestmark(tree.body)) + _switches(tree.body))
    return out


def _pytestmark(body):
    """The marks a file or a class puts on all its tests: `pytestmark = <a mark>`, or a list of them."""
    got = [n.value for n in body if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None and any(
        isinstance(t, ast.Name) and t.id == "pytestmark" for t in (n.targets if isinstance(n, ast.Assign) else [n.target]))]
    return [x for n in got for x in (n.elts if isinstance(n, (ast.List, ast.Tuple)) else [n])]


def _tags_in(body, of):
    return of(_pytestmark(body))


def _run(repo, *args):
    got = subprocess.run(["git", "-C", repo] + list(args), capture_output=True)
    return got.stdout if got.returncode == 0 else None


def _git(repo, *args):
    got = _run(repo, *args)                                   # a path need not be UTF-8, and goes back to git as it came
    return None if got is None else got.decode("utf-8", "surrogateescape")


def at(repo, sha, path):
    """The tests of one file at a commit; {} where there is none. Read as Python reads it, by its coding line."""
    text = _run(repo, "show", "%s:%s" % (sha, path))
    return {} if text is None else tests(text, path)


def _files(repo, *args):
    out = _git(repo, *args)
    return None if out is None else [p for p in out.split("\0") if FILE_RE.search(p)]


def bases(repo, sha, commits):
    """The newest of the commits given that sha stands on, itself among them: those no other of them holds. [] for none."""
    under = set((_git(repo, "rev-list", sha) or "").split())
    full = {c: (_git(repo, "rev-parse", "--verify", "--quiet", c + "^{commit}") or "").strip() for c in dict.fromkeys(commits)}
    held = [c for c in dict.fromkeys(full.values()) if c in under]
    return (_git(repo, "merge-base", "--independent", *held) or "").split() if len(held) > 1 else held


def _before(repo, sha, since):
    """The commit work picked at `since` started from: the newest under sha from before it; None for none. With no time, or
    where sha itself is older, its parent."""
    parent = (_git(repo, "rev-parse", "--verify", "--quiet", sha + "^") or "").strip() or None
    if since is None:
        return parent
    got = (_git(repo, "rev-list", "-1", "--before=%d" % since, sha) or "").strip() or None
    return parent if got == (_git(repo, "rev-parse", "--verify", "--quiet", sha + "^{commit}") or "").strip() else got


def holds(repo, sha, test):
    """Whether a commit has this test, in its file or moved to another."""
    path, name = test.where.split("::", 1)
    was = (at(repo, sha, path) or {}).get(test.where)
    return was is not None and stands(was, test) or any(
        t.where.split("::", 1)[1] == name and stands(t, test) for t in (tagged(repo, sha) or ([], []))[0])


def first_written(repo, test, reports, commits):
    """Whether some report wrote this test new, and that or a later one as it reads: neither what it stands on of the accepted commits nor,
    with none, what its work started from has it, there or in another file. reports: [(commit, when its order was picked)], oldest first."""
    path = test.where.split("::", 1)[0]
    its = [(c, since, t) for c, since, t in ((c, since, (at(repo, c, path) or {}).get(test.where)) for c, since in reports) if t]
    while its and not _same(its[-1][2], test):                # later than the text it has
        its.pop()
    return any(not any((at(repo, b, path) or {}).get(test.where) or holds(repo, b, t)
                       for b in bases(repo, c, commits) or [_before(repo, c, since)] if b) for c, since, t in its)


def changes(repo, sha, commits, beside=None, since=None):
    """What a commit did to the tests, against each of the commits whose tests stand accepted (`commits`) that it stands on; where it
    stands on none, against the one its work started from (since: when it was picked). beside: {commit: (when
    its order was picked, whether that order still answers for it)} of other orders' reports that nobody confirmed: what one of them that this stands on did is that order's, read when it is ruled on. -> {"frozen": [(Test as it was, as it is now or None)], "wrote": [Test], "unread": [path],
    "beside": [(as it was, as it is now, the commit beside that changed it)]}, or None when git cannot tell. A frozen test that reads as another accepted commit has it was changed there, and a test moved to
    another file, or given one more tag, is not changed."""
    stand, own = bases(repo, sha, commits), (_git(repo, "rev-parse", "--verify", "--quiet", sha + "^{commit}") or "").strip()
    beside = {c: x for c, x in (beside or {}).items() if not own.startswith(c)}      # another order's report at this same commit excuses nothing
    answers = [c for c in beside if beside[c][1]]
    if not stand:                                             # behind the work of every order never confirmed, too: nobody took its tests
        under = set((_git(repo, "rev-list", sha) or "").split())
        picks = [t for c, (t, _) in beside.items() if t and (_git(repo, "rev-parse", "--verify", "--quiet", c + "^{commit}") or "").strip() in under]
        first = _before(repo, sha, min([since] + picks) if since is not None else None)
        stand = [first] if first else []
    if not stand:                                             # a repository's first work
        files = _files(repo, "ls-tree", "-r", "-z", "--name-only", sha)
        if files is None:
            return None
        got = {f: at(repo, sha, f) for f in files}
        theirs = [at(repo, c, f) or {} for c in bases(repo, sha, answers) for f in files]
        return {"frozen": [], "beside": [], "wrote": [t for f in got.values() for t in (f or {}).values() if not any(
            _same(t, x.get(t.where)) for x in theirs)], "unread": [f for f in got if got[f] is None]}
    frozen, by, wrote, unread, kept = {}, {}, {}, set(), {}

    def read(commit, path):
        if (commit, path) not in kept:
            kept[(commit, path)] = at(repo, commit, path)
        return kept[(commit, path)]
    def there(base, c, path, w, n):
        """Whether another accepted commit made this change: it reads so there, and did not where the two parted."""
        parted = (_git(repo, "merge-base", base, c) or "").strip()
        then = (read(c, path) or {}).get(w)
        return bool(parted) and _same(then, n) and not _same((read(parted, path) or {}).get(w), then)
    under = set((_git(repo, "rev-list", *stand) or "").split())
    full = [(_git(repo, "rev-parse", "--verify", "--quiet", c + "^{commit}") or "").strip() for c in dict.fromkeys(commits)]
    others = stand + [c for c in dict.fromkeys(full) if c and c not in under and _run(repo, "merge-base", "--is-ancestor", sha, c) is None]
    theirs = [c for c in bases(repo, sha, answers) if c not in under]
    unruled = {(_git(repo, "rev-parse", "--verify", "--quiet", c + "^{commit}") or "").strip() for c in beside} - under - {""}
    unruled = [c for c in (_git(repo, "rev-list", "--topo-order", "--reverse", sha) or "").split() if c in unruled] if unruled else []       # oldest first
    seen = None
    for base in stand:
        files = _files(repo, "diff", "--no-renames", "--name-only", "-z", base, sha)
        if files is None:
            return None
        now = {}
        for f in files:
            got = read(sha, f)
            if got is None:
                unread.add(f)
            now.update(got or {})
        was = {}
        for f in files:
            was.update(read(base, f) or {})
            if read(base, f) is None:                         # nothing to compare with
                unread.add(f)
        new = {w for w, t in now.items() if w not in was or t.body != was[w].body or t.tags != was[w].tags}
        moved = [(w.split("::", 1)[1], t) for w, t in now.items() if w not in was]
        for w, t in was.items():
            if not t.tags:
                continue
            n = now.get(w)
            if n is not None and stands(t, n):
                continue
            to = next((m for m in moved if m[0] == w.split("::", 1)[1] and stands(t, m[1])), None)
            if n is None and to:
                moved.remove(to)
                continue
            path = w.split("::", 1)[0]
            if any(there(base, c, path, w, n) for c in others if c != base):
                continue
            its = next((c for c in unruled if c != base and there(base, c, path, w, n)), None)
            if its:
                by[w] = (t, n, its)
                continue
            frozen[w] = (t, n)
        new = {w for w in new if not any(_same(now[w], (read(c, w.split("::", 1)[0]) or {}).get(w)) for c in theirs)}
        seen = new if seen is None else seen & new
        wrote.update({w: now[w] for w in new})
    return {"frozen": [frozen[w] for w in sorted(frozen)], "beside": [by[w] for w in sorted(by) if w not in frozen], "wrote": [wrote[w] for w in sorted(seen or ())], "unread": sorted(unread)}


def stands(was, now):
    """Whether a frozen test proves what it did: it does the same, keeps its tags, and has at most a tag more that covers what the
    code does already. Any other tag more could keep it from running: `run="owner"`, or one on the pending list."""
    return now.body == was.body and now.tags >= was.tags and only_more(was.tags, now.tags)


def only_more(before, after):
    """Whether the tags after add to those before none that could keep the test from running."""
    return all(existing and run is None for _, existing, run in after - before)


def _same(a, b):
    return a is None and b is None or a is not None and b is not None and (a.body, a.tags) == (b.body, b.tags)


def tagged(repo, ref):
    """([Test] of every tagged test of a repository at a commit or a branch, [each file with a tag that could not be read]), or
    None when git cannot tell."""
    if _git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}") is None:
        return None
    files = [p.split(":", 1)[1] for p in (_git(repo, "grep", "-lz", "-w", "req", ref, "--", "*.py") or "").split("\0") if ":" in p]
    got = {f: at(repo, ref, f) for f in files if FILE_RE.search(f)}
    return [t for x in got.values() for t in (x or {}).values() if t.tags], sorted(f for f in got if got[f] is None)
