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

# where: path::Class::name. tags: {(requirement, existing, run)}. body: what the test does, its tags apart. line: its first.
# A class has the tests it runs, its own and those it takes from a class of its file. For a taken one, origin: where it is written,
# written: the tags it bears there, and adds: what the class that takes it puts on it, as text
Test = collections.namedtuple("Test", "where tags body line written adds origin", defaults=(frozenset(), "", None))
FILE_RE = re.compile(r"(?:^|/)(?:test_[^/]*|[^/]*_test)\.py$")
TAG_RE = re.compile(rb"\bmark\.req\b|\breq\s*\(")        # in a file of another name (`tests.py`): a repository says which it runs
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


DEFINES = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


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


def _name(n):
    return getattr(n, "name", None)


def _always(body):
    """The names some statements define whichever way their conditions go."""
    got = {_name(n) for n in body} - {None}
    for n in body:
        if isinstance(n, ast.If):
            got |= _always(n.body) & _always(n.orelse)
    return got


def _classes(n):
    """The classes a statement defines where it stands: itself, or those under a condition; not one inside a class or a function."""
    return [n] if isinstance(n, ast.ClassDef) else [x for y in _outside(n) for x in ast.iter_child_nodes(y) if isinstance(x, ast.ClassDef)]


def _again(body):
    """The names of the classes that some statements define twice, once under a condition: the one that is read last takes the other's place."""
    made = [{x.name for x in _classes(n)} for n in body]
    return {c for i, n in enumerate(body) if not isinstance(n, ast.ClassDef) for c in made[i] & set().union(*made[:i], *made[i + 1:])}


def _fixture(node):
    """Whether a decorator makes a function a fixture, which is no test whatever its name (`test_client`)."""
    f = node.func if isinstance(node, ast.Call) else node
    return getattr(f, "attr", getattr(f, "id", None)) == "fixture"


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


def _rebound(body, on=()):
    """{a name a file gives a value under a condition: that condition and the statement, as text}."""
    out = {}
    for n in body:
        if on and isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Import, ast.ImportFrom)):
            given = {x.id for x in ast.walk(n) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)} | {
                a.asname or a.name for a in getattr(n, "names", [])}
            for name in given:
                out.setdefault(name, []).append(" ".join(on) + " " + ast.dump(n))
        elif not isinstance(n, DEFINES):
            for part in ("body", "handlers", "orelse", "finalbody"):
                inner = getattr(n, part, None) or []
                for x in [h.body for h in inner] if part == "handlers" else [inner]:
                    for name, texts in _rebound(x, (*on, type(n).__name__, ast.dump(getattr(n, "test", None) or ast.Pass()), part)).items():
                        out.setdefault(name, []).extend(texts)
    return out


def _tests(tree, path):
    names = {t.id for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Attribute) and n.value.attr == "req"
             for t in n.targets if isinstance(t, ast.Name)}
    marked = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    rebound = _rebound(tree.body)
    out, borne, real = {}, set(), set()           # borne: read in a class that is not run by itself. real: a test, not only a fixture

    def of(nodes):
        """The tags of some decorators, one that is a name in the file by what the name stands for."""
        return _tags([_meant(n, marked) for n in nodes], names)

    def marks(nodes):
        """What else is on a class or a file for all its tests (a skip), as text: a part of what each does."""
        return again_by(nodes) + [ast.dump(n) for n in (_meant(x, marked) for x in nodes) if _req(n, names) is None]

    def again_by(nodes):
        """What gives the name of a mark (`@needs_db`) under a condition, as text."""
        return [text for x in nodes if isinstance(x, ast.Name) for text in rebound.get(x.id, ())]

    classes = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    classes.update({c.name: c for n in tree.body for c in _classes(n)})        # before one of the same name inside a test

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
        both = had is not None and had.origin is not None and had.origin == t.origin
        out[where] = t if had is None else Test(where, had.tags | t.tags | none, had.body + "\n" + t.body, had.line, *(
            (had.written | t.written, had.adds if had.adds == t.adds else had.adds + "\n" + t.adds, t.origin) if both else ()))

    def holds(c):
        return any(isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) and x.name.startswith("test") for x in ast.walk(c))

    def tags_on(cs):
        """The tags some classes put on every test in them."""
        return frozenset().union(*[of(x.decorator_list) | _tags_in(x.body, of) for x in cs])

    def walk(body, prefix, tags, above, lent=False, again=(), given=(), taken=None):
        """lent: in a class that is not run by itself, whose tests a class of another file may take: the tagged ones are read, under
        its own name. again: the classes given twice where this stands, which is a part of what each of their tests does. given: the
        tests and classes the class has already, from itself or a base before this one. taken: (the tags of the base this is, what the
        class adds to it as text, where the base is)."""
        again = _again(body).union(again)
        last = {n.name: n for n in body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))}
        for n in body:
            if last.get(getattr(n, "name", None), n) is not n:                # defined again below: this one never runs
                continue
            if _name(n) in given:
                continue
            if isinstance(n, ast.ClassDef):
                every, had = held(n), set()
                named = {getattr(y, "name", "") for z in every for y in z.body}

                def on(cs):
                    """What some of the classes put on their tests, as text."""
                    return above + ["class %s, again under a condition" % x.name for x in cs if x.name in again and (x is n or holds(x))] + [
                        m for x in cs for m in marks(x.decorator_list) + marks(_pytestmark(x.body)) + _switches(x.body, named, not testcase(n))]
                for c in every if collected(n) else [n]:
                    walk(c.body, prefix + [n.name], tags | tags_on(every), on(every), lent or not collected(n), given=frozenset(had),
                         taken=(tags | tags_on(held(c)), on([x for x in every if x not in held(c)]), [path, c.name]) if c is not n else taken and (
                             taken[0] | tags_on(every), taken[1], taken[2] + [n.name]))
                    had |= _always(c.body)        # one under a condition leaves the base's for when it is false
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
                where, line, bears = "::".join([path] + prefix + [n.name]), n.lineno, of(n.decorator_list)
                named_marks = again_by(n.decorator_list)
                if not any(_fixture(_meant(d, marked)) for d in n.decorator_list):          # a fixture may take a test's place
                    real.add(where)
                if lent:
                    borne.add(where)
                n = _Untagged(names, marked).visit(copy.deepcopy(n))        # a class may share it with another
                put(where, Test(where, frozenset(tags | bears), "\n".join(above + named_marks + [ast.dump(n)]), line, *(
                    (frozenset(taken[0] | bears), "\n".join(taken[1]), "::".join(taken[2] + [n.name])) if taken else ())))
            elif not isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):          # under a condition, a `try`, a `with` or a loop: which, and where in it, is its own
                on = [type(n).__name__] + [ast.dump(x) for x in (getattr(n, "test", None), getattr(n, "iter", None)) if x is not None] + [
                    ast.dump(x.context_expr) for x in getattr(n, "items", []) if isinstance(x, ast.withitem)]
                for part in ("body", "handlers", "orelse", "finalbody", "cases"):
                    for x in [getattr(n, part, None)] if part not in ("handlers", "cases") else [h.body for h in getattr(n, part, [])]:
                        if isinstance(x, list):
                            walk(x, prefix, tags, above + [" ".join(on + [part])], lent, again, given, taken)
    walk(tree.body, [], _tags_in(tree.body, of), marks(_pytestmark(tree.body)) + _switches(tree.body))
    return {w: t for w, t in out.items() if w in real and (t.tags or w not in borne)}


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


def _is_tests(repo, path, commits):
    """Whether a file holds tests: by its name, or because a test in it is tagged at one of the commits, or may be: it cannot be read."""
    def tag(c):
        if not TAG_RE.search(_run(repo, "show", "%s:%s" % (c, path)) or b""):
            return False
        got = at(repo, c, path)
        return got is None or any(t.tags for t in got.values())
    return bool(FILE_RE.search(path) or path.endswith(".py") and any(tag(c) for c in commits))


def _run_there(was, now):
    """Whether pytest looks in a file a test was moved to: named as a test file is, or as the one it was in."""
    return bool(FILE_RE.search(now)) or was.rsplit("/", 1)[-1] == now.rsplit("/", 1)[-1]


def _files(repo, commits, *args):
    out = _git(repo, *args)
    return None if out is None else [p for p in out.split("\0") if _is_tests(repo, p, commits)]


def bases(repo, sha, commits):
    """The newest of the commits given that sha stands on, itself among them: those no other of them holds. [] for none."""
    below = under(repo, sha)
    held = [c for c in dict.fromkeys(full(repo, c) for c in commits) if c and c in below]
    return (_git(repo, "merge-base", "--independent", *held) or "").split() if len(held) > 1 else held


def before(repo, sha, since):
    """The commit work begun at `since` started from: the newest under sha from before it; None for none. With no time, or where
    sha itself is older, its parent."""
    parent = (_git(repo, "rev-parse", "--verify", "--quiet", sha + "^") or "").strip() or None
    if since is None:
        return parent
    got = (_git(repo, "rev-list", "-1", "--before=%d" % since, sha) or "").strip() or None
    return parent if got == full(repo, sha) else got


def under(repo, sha):
    """Every commit that sha stands on, itself among them."""
    return set((_git(repo, "rev-list", sha) or "").split())


def full(repo, sha):
    return (_git(repo, "rev-parse", "--verify", "--quiet", sha + "^{commit}") or "").strip()


def holds(repo, sha, test):
    """Whether a commit has this test: one of its name in its file, whatever it says, or it unchanged in another."""
    path, name = test.where.split("::", 1)
    return bool((at(repo, sha, path) or {}).get(test.where)) or any(
        t.where.split("::", 1)[1] == name and stands(t, test) for t in (tagged(repo, sha) or ([], []))[0])


def changes(repo, sha, commits, beside=(), since=None):
    """What a commit did to the tests, against each of the commits whose tests stand accepted (`commits`) that it stands on; where it
    stands on none, against what the repository had before any order's work (since: the first pick). beside: the commits other orders
    were reported at: a test one of them wrote is not this one's. -> {"frozen": [(Test as it was, as it is now or None)], "wrote": [Test],
    "unread": [path]}, or None when git cannot tell. A tagged test that reads as another accepted commit has it was changed there, and a
    test moved to another file named as a test file is, or given one more tag, is not changed."""
    stand, own = bases(repo, sha, commits), full(repo, sha)
    beside = [c for c in beside if not own.startswith(c)]      # another order's report at this same commit excuses nothing
    if not stand:
        first = before(repo, sha, since)
        stand = [first] if first else []
    if not stand:                                             # a repository's first work
        files = _files(repo, [sha], "ls-tree", "-r", "-z", "--name-only", sha)
        if files is None:
            return None
        got = {f: at(repo, sha, f) for f in files}
        theirs = [at(repo, c, f) or {} for c in bases(repo, sha, beside) for f in files]
        return {"frozen": [], "wrote": [t for f in got.values() for t in (f or {}).values() if not any(
            _same(t, x.get(t.where)) for x in theirs)], "unread": [f for f in got if got[f] is None]}
    frozen, wrote, unread, kept = {}, {}, set(), {}

    def read(commit, path):
        if (commit, path) not in kept:
            kept[(commit, path)] = at(repo, commit, path)
        return kept[(commit, path)]
    def there(base, c, path, w, n):
        """Whether another accepted commit made this change: it reads so there, and did not where the two parted."""
        parted = (_git(repo, "merge-base", base, c) or "").strip()
        then = (read(c, path) or {}).get(w)
        return bool(parted) and _same(then, n) and not _same((read(parted, path) or {}).get(w), then)
    held = set().union(*(under(repo, c) for c in stand))
    others = stand + [c for c in dict.fromkeys(full(repo, c) for c in commits)
                      if c and c not in held and _run(repo, "merge-base", "--is-ancestor", sha, c) is None]
    theirs = [c for c in bases(repo, sha, beside) if c not in held]
    seen = None
    for base in stand:
        files = _files(repo, [base, sha], "diff", "--no-renames", "--name-only", "-z", base, sha)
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
            to = next((m for m in moved if m[0] == w.split("::", 1)[1] and stands(t, m[1]) and _run_there(
                w.split("::", 1)[0], m[1].where.split("::", 1)[0])), None)
            if n is None and to:
                moved.remove(to)
                continue
            path = w.split("::", 1)[0]
            if any(there(base, c, path, w, n) for c in others if c != base):
                continue
            frozen[w] = (t, n)
        new = {w for w in new if not any(_same(now[w], (read(c, w.split("::", 1)[0]) or {}).get(w)) for c in theirs)}
        seen = new if seen is None else seen & new
        wrote.update({w: now[w] for w in new})
    return {"frozen": [frozen[w] for w in sorted(frozen)], "wrote": [wrote[w] for w in sorted(seen or ())], "unread": sorted(unread)}


def stands(was, now):
    """Whether a frozen test proves what it did: it does the same, keeps its tags, and has at most a tag more that covers what the
    code does already. Any other tag more could keep it from running: `run="owner"`, or one on the pending list."""
    return now.body == was.body and now.tags >= was.tags and only_more(was.tags, now.tags)


def only_more(before, after):
    """Whether the tags after add to those before none that could keep the test from running."""
    return all(existing and run is None for _, existing, run in after - before)


def _same(a, b):
    return a is None and b is None or a is not None and b is not None and (a.body, a.tags) == (b.body, b.tags)


def empty(repo):
    """Whether a repository has no commit yet, on any branch."""
    return _git(repo, "rev-list", "-n1", "--all") == ""


def tagged(repo, ref):
    """([Test] of every tagged test of a repository at a commit or a branch, [each file with a tag that could not be read]), or
    None when git cannot tell."""
    if _git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}") is None:
        return None
    found = subprocess.run(["git", "-C", repo, "-c", "color.ui=false", "-c", "color.grep=false", "-c", "grep.fullName=true", "grep", "-lz", "-w",
                            "-e", "req", ref, "--", "*.py"], capture_output=True)
    if found.returncode not in (0, 1):                        # 1: no file says it
        return None
    files = [p.split(":", 1)[1] for p in found.stdout.decode("utf-8", "surrogateescape").split("\0") if ":" in p]
    got = {f: at(repo, ref, f) for f in files if _is_tests(repo, f, [ref])}
    return [t for x in got.values() for t in (x or {}).values() if t.tags], sorted(f for f in got if got[f] is None)
