#!/usr/bin/env python3
"""v19.7, step 1: the table of every rule (docs/build/v19.7/table.md) has a row for every sentence a test holds.

The first table took a plain sentence only where a test's string constant held it whole, and missed the rules a test
holds by a phrase it looks for or a regex it asserts (package 10, finding 1: "you never commit" in five trade
subagents among them). Here every phrase constant (12 characters or more, two words or more) and every regex the
kit's tests assert or search with is matched against the files the table covers, and the sentence each match falls in
must have a row: one whose words lie in that sentence, at its place in the file. Step 2 replaces this test with the
table's outcomes. A file a later release changed after the freeze (docs/build/v19.7/later.sha256, on v20's rollup
only) is left out: the table judged v19.7's text of it, not the later one. A sentence only a later release's own
test holds (docs/build/v19.7/later-held.tsv: file, test, sentence) is listed there for step 2, which needs its row on
top of that release; any other sentence without a row fails.

    python3 -m unittest tests.test_v19_7_table
"""
import ast
import collections
import glob
import os
import re
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(KIT, "docs", "build", "v19.7", "table.md")
LATER = os.path.join(KIT, "docs", "build", "v19.7", "later.sha256")
LATER_HELD = os.path.join(KIT, "docs", "build", "v19.7", "later-held.tsv")
SENT_END = re.compile(r"[.!?:;]\s+(?=[A-Z`(*_¶\"])|¶")


def norm(s):
    return re.sub(r"\s+", " ", s.replace("**", "").replace("`", "")).strip()


def flat(text):
    """The file as one line: front matter off, quote marks off, a paragraph, list item or table row a sentence end."""
    t = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    t = re.sub(r"\n\s*>\s?", "\n", t)
    t = re.sub(r"\n\s*\n", " ¶ ", t)
    t = re.sub(r"\n\s*([-*]|\d+\.|\|)\s", r" ¶ \1 ", t)
    return norm(t)


def table_rows():
    """{file: [(row id, words, line)]}, from the table's sections by file."""
    rows, cur = collections.defaultdict(list), None
    with open(TABLE, encoding="utf-8") as fh:
        for line in fh:
            h = re.match(r"### `(.+)`$", line.strip())
            if h:
                cur = h.group(1)
                continue
            m = re.match(r"\| (R\d{4}) \| :(\d+) (.+?) \| ", line)
            if m and cur:
                rows[cur].append((m.group(1), norm(m.group(3).replace("\\|", "|").replace(" > ", " ")), int(m.group(2))))
    return rows


def what_tests_hold():
    """Phrase constants and regexes from the kit's tests, each with the test files that hold it."""
    phrases, regexes = collections.defaultdict(set), collections.defaultdict(set)
    here = os.path.abspath(__file__)
    for path in sorted(glob.glob(os.path.join(KIT, "tests", "*.py")) + glob.glob(os.path.join(KIT, "bin", "tests", "*.py"))
                       + glob.glob(os.path.join(KIT, "hooks", "**", "tests", "*.py"), recursive=True)):
        if os.path.abspath(path) == here:
            continue
        with open(path, encoding="utf-8") as fh:
            try:
                tree = ast.parse(fh.read())
            except SyntaxError:
                continue
        src = os.path.relpath(path, KIT)
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                v = norm(n.value)
                if len(v) >= 12 and " " in v:
                    phrases[v].add(src)
            if isinstance(n, ast.Call):
                name = getattr(n.func, "attr", getattr(n.func, "id", ""))
                arg = (n.args[1] if name == "assertRegex" and len(n.args) >= 2 else
                       n.args[0] if name in ("search", "findall", "match", "compile") and n.args else None)
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and len(arg.value) >= 6:
                    regexes[arg.value].add(src)
    return phrases, regexes


def line_of(lines, sentence):
    head = norm(sentence.lstrip("|-#> "))[:40]
    for n in range(len(lines)):
        if head and head in norm(" ".join(x.lstrip("> ") for x in lines[n:n + 4])) \
                and head[:15] in norm(lines[n].lstrip("> ")) + " ":
            return n + 1
    for n in range(len(lines)):
        if head[:20] in norm(" ".join(lines[n:n + 3])):
            return n + 1
    return 0


def held_without_a_row():
    """[(file, line, sentence, a test that holds it)] for each held sentence no row lies in."""
    rows = table_rows()
    phrases, regexes = what_tests_hold()
    out = {}
    later = set()
    if os.path.exists(LATER):
        with open(LATER, encoding="utf-8") as fh:
            later = {line.rstrip("\n").split("  ", 1)[1] for line in fh if line.strip()}
    for f in sorted(rows):
        if f.startswith("mail/templates/") or f in later:   # outside the brief's folders, or a later release's text
            continue
        with open(os.path.join(KIT, f), encoding="utf-8") as fh:
            raw = fh.read().split("\n")
        t = flat("\n".join(raw))
        spans = []
        for p, srcs in phrases.items():
            j = t.find(p)
            while j >= 0:
                spans.append((j, j + len(p), srcs))
                j = t.find(p, j + 1)
        for pat, srcs in regexes.items():
            try:
                rx = re.compile(pat)
            except re.error:
                continue
            spans += [(m.start(), m.end(), srcs) for m in rx.finditer(t) if m.end() - m.start() >= 6]
        for i, j, srcs in spans:
            st = 0
            for s in SENT_END.finditer(t, 0, i):
                st = s.end()
            e = SENT_END.search(t, j)
            sentence = t[st:(e.start() + 1 if e else len(t))].strip(" ¶").replace(" > ", " ")
            if len(sentence) < (12 if sentence[:1] in "-|" or re.match(r"\d+\. ", sentence) else 25):
                continue
            if (f, sentence) in out:
                continue
            ln = line_of(raw, sentence)
            if not any(w and (w in sentence or sentence in w) and (len(w) >= 40 or abs(rl - ln) <= 4)
                       for _, w, rl in rows[f]):
                out[(f, sentence)] = (f, ln, sentence, sorted(srcs)[0])
    return sorted(out.values())


class EveryHeldSentenceHasARow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.missing = held_without_a_row()

    def test_the_trade_subagents_never_commit(self):
        """The review's first case: implementation.md:12, held by test_agents.py's "never commit" regex."""
        self.assertEqual([m for m in self.missing if m[0] == "agents/trade/implementation.md" and m[1] == 12], [])

    def test_every_sentence_a_test_holds(self):
        listed = set()
        if os.path.exists(LATER_HELD):
            with open(LATER_HELD, encoding="utf-8") as fh:
                listed = {tuple(line.rstrip("\n").split("\t", 2)) for line in fh if line.strip()}
        self.assertTrue(all(t.startswith(("tests/test_v20", "bin/tests/test_v20")) for _, t, _ in listed),
                        "later-held.tsv lists only a later release's own tests")
        self.assertEqual(["%s:%d %s (%s)" % m for m in self.missing if (m[0], m[3], m[2]) not in listed], [])


if __name__ == "__main__":
    unittest.main()
