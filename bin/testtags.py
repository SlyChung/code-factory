#!/usr/bin/env python3
"""testtags.py -- v2.0.0 (K4): the requirement each test of a repository is tagged with, read from its Python at a commit, with
nothing run. Standard library only.

`tests` reads one file's; `changes` says what a commit did to the tests that were frozen before it, and which tests it wrote.
A tag is `@pytest.mark.req("<id>")` on the test, on its class, or in the file's `pytestmark`, as testing/factory_req.py
takes it. A test in another language, a helper or a fixture is read by nobody here: the inspector's own reading holds there.
"""
import ast
import collections
import re

import board

# where: path::Class::name. tags: {(requirement, existing, run)}. body: what the test does, its tags apart. line: its first
Test = collections.namedtuple("Test", "where tags body line")
FILE_RE = re.compile(r"(?:^|/)(?:test_[^/]*|[^/]*_test)\.py$")
UNREAD = "?"                                              # a tag that is no plain text in the file


def _req(node, names):
    """The tag a call is, or None: `pytest.mark.req("t2-r1", existing=True)`, whatever `pytest.mark` or `req` is called there."""
    if not isinstance(node, ast.Call):
        return None
    f = node.func
    if not (isinstance(f, ast.Attribute) and f.attr == "req" or isinstance(f, ast.Name) and f.id in names):
        return None
    args = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
    kw = {k.arg: k.value.value if isinstance(k.value, ast.Constant) else UNREAD for k in node.keywords}
    return (args[0] if len(args) == 1 == len(node.args) else UNREAD, bool(kw.get("existing", False)), kw.get("run"))


def _tags(nodes, names):
    return {t for n in nodes for x in ast.walk(n) for t in [_req(x, names)] if t}


class _Untagged(ast.NodeTransformer):
    """A test with its tags taken out, so that one more tag on it is no change of what it does."""

    def __init__(self, names):
        self.names = names

    def _strip(self, node):
        node.decorator_list = [d for d in node.decorator_list if _req(d, self.names) is None]
        return self.generic_visit(node)
    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _strip


def tests(text, path):
    """{where: Test} of one file; None when it cannot be read as Python."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return None
    names = {t.id for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Attribute) and n.value.attr == "req"
             for t in n.targets if isinstance(t, ast.Name)}
    marked = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    out = {}

    def of(nodes):
        """The tags of some decorators, one that is a name in the file by what the name stands for."""
        return _tags([marked.get(n.id, n) if isinstance(n, ast.Name) else n for n in nodes], names)

    def marks(nodes):
        """What else is on a class or a file for all its tests (a skip), as text: a part of what each does."""
        return [ast.dump(_Untagged(names).visit(n)) for n in nodes if _req(n, names) is None]

    def walk(body, prefix, tags, above):
        for n in body:
            if isinstance(n, ast.ClassDef) and (n.name.startswith("Test") or any(
                    ast.unparse(b).endswith("TestCase") for b in n.bases)):
                walk(n.body, prefix + [n.name], tags | of(n.decorator_list) | _tags_in(n.body, of), above + marks(n.decorator_list)
                     + marks(_pytestmark(n.body)))
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
                where, line = "::".join([path] + prefix + [n.name]), n.lineno
                got = tags | of(n.decorator_list)
                n = _Untagged(names).visit(n)
                out[where] = Test(where, frozenset(got), "\n".join(above + [ast.dump(n)]), line)
            elif isinstance(n, (ast.If, ast.Try)):
                walk(n.body + n.orelse, prefix, tags, above)
    walk(tree.body, [], _tags_in(tree.body, of), marks(_pytestmark(tree.body)))
    return out


def _pytestmark(body):
    """The marks a file or a class puts on all its tests: `pytestmark = <a mark>`, or a list of them."""
    got = [n.value for n in body if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None and any(
        isinstance(t, ast.Name) and t.id == "pytestmark" for t in (n.targets if isinstance(n, ast.Assign) else [n.target]))]
    return [x for n in got for x in (n.elts if isinstance(n, (ast.List, ast.Tuple)) else [n])]


def _tags_in(body, of):
    return of(_pytestmark(body))


def _git(repo, *args):
    got = board.git(repo, *args)
    return got.stdout if got.returncode == 0 else None


def at(repo, sha, path):
    """The tests of one file at a commit; {} where there is none."""
    text = _git(repo, "show", "%s:%s" % (sha, path))
    return {} if text is None else tests(text, path)


def _files(repo, *args):
    out = _git(repo, *args)
    return None if out is None else [p for p in out.split("\0") if FILE_RE.search(p)]


def bases(repo, sha, commits):
    """The newest of the commits given that sha stands on: those no other of them holds. [] for none."""
    under = set((_git(repo, "rev-list", sha) or "").split())
    full = {c: (_git(repo, "rev-parse", "--verify", "--quiet", c + "^{commit}") or "").strip() for c in dict.fromkeys(commits)}
    own = (_git(repo, "rev-parse", "--verify", "--quiet", sha + "^{commit}") or "").strip()
    held = [c for c in dict.fromkeys(full.values()) if c in under and c != own]
    return (_git(repo, "merge-base", "--independent", *held) or "").split() if len(held) > 1 else held


def changes(repo, sha, commits):
    """What a commit did to the tests, against each of the commits whose tests stand accepted (`commits`) that it stands on, or its
    own parent where it stands on none. -> {"frozen": [(Test as it was, as it is now or None)], "wrote": [Test], "unread": [path]},
    or None when git cannot tell. A frozen test that reads as another accepted commit has it was changed there, and a test moved to
    another file, or given one more tag, is not changed."""
    stand = bases(repo, sha, commits)
    if not stand:
        parent = (_git(repo, "rev-parse", "--verify", "--quiet", sha + "^") or "").strip()
        stand = [parent] if parent else []
    if not stand:                                             # a repository's first commit
        files = _files(repo, "ls-tree", "-r", "-z", "--name-only", sha)
        if files is None:
            return None
        got = {f: at(repo, sha, f) for f in files}
        return {"frozen": [], "wrote": [t for f in got.values() for t in (f or {}).values()], "unread": [f for f in got if got[f] is None]}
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
    under = set((_git(repo, "rev-list", *stand) or "").split())
    full = [(_git(repo, "rev-parse", "--verify", "--quiet", c + "^{commit}") or "").strip() for c in dict.fromkeys(commits)]
    others = stand + [c for c in dict.fromkeys(full) if c and c not in under]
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
        new = {w for w, t in now.items() if w not in was or t.body != was[w].body or t.tags != was[w].tags}
        moved = [(w.split("::", 1)[1], t) for w, t in now.items() if w not in was]
        for w, t in was.items():
            if not t.tags:
                continue
            n = now.get(w)
            if n is not None and n.body == t.body and n.tags >= t.tags:
                continue
            to = next((m for m in moved if m[0] == w.split("::", 1)[1] and m[1].body == t.body and m[1].tags >= t.tags), None)
            if n is None and to:
                moved.remove(to)
                continue
            path = w.split("::", 1)[0]
            if any(there(base, c, path, w, n) for c in others if c != base):
                continue
            frozen[w] = (t, n)
        seen = new if seen is None else seen & new
        wrote.update({w: now[w] for w in new})
    return {"frozen": [frozen[w] for w in sorted(frozen)], "wrote": [wrote[w] for w in sorted(seen or ())], "unread": sorted(unread)}


def _same(a, b):
    return a is None and b is None or a is not None and b is not None and (a.body, a.tags) == (b.body, b.tags)


def tagged(repo, ref):
    """[Test] of every tagged test of a repository at a commit or a branch, or None when git cannot tell."""
    if _git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}") is None:
        return None
    files = [p.split(":", 1)[1] for p in (_git(repo, "grep", "-lz", "-w", "req", ref, "--", "*.py") or "").split("\0") if ":" in p]
    return [t for f in files if FILE_RE.search(f) for t in (at(repo, ref, f) or {}).values() if t.tags]
