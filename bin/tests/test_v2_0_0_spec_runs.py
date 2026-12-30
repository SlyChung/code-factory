#!/usr/bin/env python3
"""v2.0.0 (part 1, K4): the kit reads a test's text (bin/testtags.py); here that reading is held against what Python makes of the
same file. Invented test files, each with one edit, are run under both answers of their conditions: whenever a tagged test does
something else after the edit, is skipped or is gone, the kit must say that some frozen test changed.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_spec_runs.py'
"""
import copy
import inspect
import os
import random
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "hooks"))
import testtags  # noqa: E402

FILES = 3000


def marked(what):
    def mark(thing):
        thing.marks = [what] + list(thing.__dict__.get("marks", []))
        return thing
    return mark


PYTEST = types.SimpleNamespace(fixture=marked("fixture"), mark=types.SimpleNamespace(skip=marked("skip"), req=lambda rid: marked(rid)))


class File:
    """An invented file: functions, classes of different names that take from those above them, and conditions."""

    def __init__(self, r):
        self.r, self.names = r, ["Base", "TestA", "TestB", "Mix"]
        r.shuffle(self.names)
        self.items, above = [], []
        for _ in range(r.randint(2, 5)):
            self.items.append(self.either(self.case) if r.random() < .12 else self.case() if r.random() < .85 else self.test())
            for c in [x for x in self.of(self.items[-1]) if x["kind"] == "class" and "bases" in x]:
                c["bases"] = r.sample(above, min(len(above), r.choice([0, 1, 1, 2])))
            above += [x["name"] for x in self.of(self.items[-1]) if "bases" in x]

    def of(self, item):
        return [item] + [y for part in ("body", "orelse") for x in item.get(part, []) for y in self.of(x)]

    def test(self):
        r = self.r
        return {"kind": "test", "name": r.choice(["test_a", "test_b", "helper"]), "value": r.randrange(3), "tag": r.random() < .75,
                "skip": r.random() < .08, "fixture": r.random() < .06}

    def either(self, make):
        return {"kind": "if", "on": self.r.choice("AB"), "body": [make()], "orelse": [make() for _ in range(self.r.randint(0, 1))]}

    def case(self, inner=False):
        r = self.r
        if not inner and not self.names:
            return self.test()
        body = [self.either(self.test) if r.random() < .12 else self.case(True) if not inner and r.random() < .1 else self.test()
                for _ in range(r.randint(0, 3))]
        return dict({"kind": "class", "name": "TestIn" if inner else self.names.pop(), "body": body, "tag": r.random() < .3,
                     "skip": r.random() < .08, "off": r.random() < .05}, **({} if inner else {"bases": []}))

    def edited(self):
        """The file after one edit: something taken out, put in, or changed."""
        new = copy.copy(self)
        new.items = copy.deepcopy(self.items)
        lists = [new.items] + [x[p] for i in new.items for x in self.of(i) for p in ("body", "orelse") if p in x]
        there = self.r.choice([l for l in lists if l])
        x, how = self.r.choice(there), self.r.random()
        if how < .25:
            there.remove(x)
        elif how < .5:
            there.insert(self.r.randint(0, len(there)), self.either(self.test) if self.r.random() < .3 else self.test())
        elif x["kind"] == "test":
            x[self.r.choice(["value", "skip", "fixture"])] = 1
        elif x["kind"] == "class":
            x.update(self.r.choice([{"skip": not x["skip"]}, {"off": not x["off"]}, {"bases": x.get("bases", [])[1:]}]))
        return new

    def text(self, items=None, by=""):
        out = []
        for x in self.items if items is None else items:
            if x["kind"] == "if":
                out += ["%sif %s:" % (by, x["on"]), self.text(x["body"], by + "    ") or by + "    pass"]
                out += ["%selse:" % by, self.text(x["orelse"], by + "    ")] if x["orelse"] else []
                continue
            out += [by + "@pytest.mark.req('a-r%d')" % (1 if x["kind"] == "test" else 2)] if x["tag"] else []
            out += [by + "@pytest.mark.skip"] if x["skip"] else []
            if x["kind"] == "test":
                out += [by + "@pytest.fixture"] if x["fixture"] else []
                out += ["%sdef %s(self=None):" % (by, x["name"]), "%s    return %d" % (by, x["value"])]
            else:
                out += ["%sclass %s%s:" % (by, x["name"], "(%s)" % ", ".join(x["bases"]) if x.get("bases") else ""),
                        self.text(x["body"], by + "    ") or by + "    pass"] + ([by + "    __test__ = False"] if x["off"] else [])
        return "\n".join(out)


def runs(text):
    """[{test: (what it does, whether it is skipped, whether it is tagged)}], one for each answer of the conditions."""
    out = []
    for a in (False, True):
        for b in (False, True):
            space, got = {"pytest": PYTEST, "A": a, "B": b, "__name__": "tests"}, {}
            exec(compile(text, "tests", "exec"), space)

            def test(f, name, marks):
                marks = marks + getattr(f, "marks", [])
                if "fixture" not in marks:
                    got[name] = (f(), "skip" in marks, any(m.startswith("a-r") for m in marks))

            def case(c, name):
                if getattr(c, "__test__", True):
                    for k in dir(c):
                        if k.startswith("test"):
                            test(inspect.getattr_static(c, k), name + k, [m for z in c.__mro__ for m in z.__dict__.get("marks", [])])
                        elif k.startswith("Test"):
                            case(getattr(c, k), name + k + "::")
            for k, v in list(space.items()):
                if k.startswith("Test"):
                    case(v, k + "::")
                elif k.startswith("test"):
                    test(v, k, [])
            out.append(got)
    return out


class ReadAsRun(unittest.TestCase):
    def test_what_changes_a_tagged_test_is_seen(self):
        seen, changed = 0, 0
        for seed in range(FILES):
            file = File(random.Random(seed))
            was, now = file.text(), file.edited().text()
            try:
                before, after = runs(was), runs(now)
            except (NameError, TypeError):                # a base under a condition, or in an order Python refuses
                continue
            seen += 1
            old, new = testtags.tests(was, "t.py"), testtags.tests(now, "t.py")
            tagged = {k for x in before for k, v in x.items() if v[2]}
            self.assertLessEqual({"t.py::" + k for k in tagged}, {w for w, t in old.items() if t.tags}, was)
            if any(x[k][:2] != y.get(k, ())[:2] for x, y in zip(before, after) for k in tagged & set(x)):
                changed += 1
                self.assertTrue([w for w, t in old.items() if t.tags and not (w in new and testtags.stands(t, new[w]))],
                                "seed %d\n%s\n-----\n%s" % (seed, was, now))
        self.assertGreater(seen, FILES * .7)
        self.assertGreater(changed, FILES * .1)


if __name__ == "__main__":
    unittest.main()
