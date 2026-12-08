#!/usr/bin/env python3
"""v19.7, step 1: the table of every rule (docs/build/v19.7/table.md) has a row for every sentence a test holds.

The first table took a plain sentence only where a test's string constant held it whole, and missed the rules a test
holds by a phrase it looks for or a regex it asserts (package 10, finding 1: "you never commit" in five trade
subagents among them). Here every phrase constant (12 characters or more, two words or more) and every regex the
kit's tests assert or search with is matched against the files the table covers, and the sentence each match falls in
must have a row: one whose words lie in that sentence, at its place in the file. Step 2 replaces this test with the
table's outcomes.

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
    for f in sorted(rows):
        if f.startswith("mail/templates/"):        # outside the brief's folders: the one row there is the review's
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
        self.assertEqual(["%s:%d %s (%s)" % m for m in self.missing], [])


def rows_with_cells():
    """[(file, row id, line, words, held by, proposal)] for every row of the table's sections by file."""
    out, cur = [], None
    with open(TABLE, encoding="utf-8") as fh:
        for line in fh:
            h = re.match(r"### `(.+)`$", line.strip())
            if h:
                cur = h.group(1)
                continue
            c = [x.strip() for x in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
            if cur and c and re.fullmatch(r"R\d{4}", c[0]):
                m = re.match(r":(\d+) (.+)$", c[1])
                out.append((cur, c[0], int(m.group(1)), m.group(2), c[2], c[3]))
    return out


def section(text, title):
    """The lines of the table.md section whose heading starts with title."""
    return text.split("\n## " + title, 1)[1].split("\n## ", 1)[0]


class RulesTheSecondReviewNamed(unittest.TestCase):
    def test_three_held_rule_sentences_have_rows_of_their_own(self):
        """Package 11, finding 5: each lay in a sentence that had a row, so the test above counted it covered."""
        rows = table_rows()
        for f, line, words in (("agents/inspector/charter.md", 58, "--refiles replaces a waiting one, --after orders steps"),
                               ("agents/trade/charter.md", 78, "Give what it found to the test-maker and the implementation "
                                                               "subagent in their brief."),
                               ("agents/vault/charter.md", 51, "a provisional decision naming it (gap: <gap-n>)")):
            with self.subTest(file=f, line=line):
                with open(os.path.join(KIT, f), encoding="utf-8") as fh:
                    self.assertIn(words, flat(fh.read()))
                self.assertTrue(any(words in w and abs(rl - line) <= 1 for _, w, rl in rows[f]), words)


class ToCodeOnlyWhereTheCodeHoldsIt(unittest.TestCase):
    """Package 11, finding 2: a "to code" row takes its sentence out of the prose, so the code it names must hold the
    rule for every reader. The write fence and the read hook judge a Bash command by its text (enforce.md's header):
    a program the command runs is not judged. So where a reader has Bash beyond the vault's allow-list, a fence or a
    read-hook entry holds nothing whole, unless it binds the vault or its subagents only; code that judges the act
    itself (board.py, the vault's pre-commit, the settings, the kit's passes) does."""
    ENFORCE = os.path.join(KIT, "docs", "build", "v19.7", "enforce.md")

    def setUp(self):
        with open(self.ENFORCE, encoding="utf-8") as fh:
            self.entries = {m.group(1): (m.group(2).strip(), m.group(3)) for m in re.finditer(
                r"^- `([A-Z0-9-]+)` · [^·]*· ([^·]*) · (.*)$", fh.read(), re.M)}

    def holds(self, rid):
        who, what = self.entries.get(rid, ("", ""))
        if rid.startswith(("FENCE-", "READ-")):
            return bool(re.match(r"(vault\b(?!.*\ball\b)|scribe$|mail-clerk$)", who))
        return not rid.startswith(("SCAN-", "TOOLS-")) and "[text]" not in what

    @staticmethod
    def bash_beyond_the_list(f):
        """Whether an agent or subagent whose Bash is not the vault's allow-list (READ-VAULT-BASH) reads the file."""
        if f.startswith("agents/vault/"):
            return False
        if f.endswith("/charter.md"):
            return True
        with open(os.path.join(KIT, f), encoding="utf-8") as fh:
            fm = re.match(r"---\n(.*?)\n---\n", fh.read(), re.S)
        if fm and re.search(r"^name:", fm.group(1), re.M):          # a subagent: its tools line, or every tool
            tools = re.search(r"^tools:(.*(?:\n[ -].*)*)", fm.group(1), re.M)
            return tools is None or "Bash" in tools.group(1)
        return True                                                  # a method page, the protocol: every type

    def test_no_to_code_row_rests_on_command_text_alone(self):
        wrong = []
        for f, rid, _, words, held, proposal in rows_with_cells():
            if proposal.startswith("to code") and self.bash_beyond_the_list(f):
                ids = re.findall(r"\b[A-Z]+(?:-[A-Z0-9]+)+\b", held.split("; test")[0])
                if not any(self.holds(i) for i in ids):
                    wrong.append("%s %s %s (%s)" % (rid, f, words, ", ".join(ids)))
        self.assertEqual(wrong, [])


def located(f, rows):
    """[(start, end, row id, proposal)]: where each row's quoted words lie in the file (bold and code marks aside), the
    match nearest the row's line where the words occur more than once."""
    with open(os.path.join(KIT, f), encoding="utf-8") as fh:
        raw = re.sub(r"\*\*|`", "", fh.read())
    out = []
    for rid, line, words, proposal in rows:
        toks = [x for x in norm(words.replace("\\|", "|").replace(" > ", " ")).split() if x != ">"]
        rx = re.compile(r"(?<![\w])" + r"[\s>]+".join(re.escape(x) for x in toks))
        ms = list(rx.finditer(raw))
        if ms:
            m = min(ms, key=lambda m: abs(raw.count("\n", 0, m.start()) + 1 - line))
            out.append((m.start(), m.end(), rid, proposal))
    return sorted(out)


class RulesTheThirdReviewNamed(unittest.TestCase):
    # Two rows of one file whose quotes overlap, both changing no word: a bolded span and the plain sentence a test
    # holds it in, or a block and a line of it (review 3, finding 4: every other overlap fails).
    SAME_WORDS = {("R0135", "R0136"), ("R0488", "R1481"), ("R0502", "R0503"), ("R0592", "R0594"), ("R0596", "R0598"),
                  ("R0724", "R1535"), ("R0725", "R1535"), ("R0725", "R1537"), ("R0726", "R1540"), ("R0899", "R1560"),
                  ("R1015", "R1016"), ("R1100", "R1101"), ("R1162", "R1163"), ("R1181", "R1608"), ("R1295", "R1624"),
                  ("R1344", "R1632"), ("R1345", "R1632"), ("R1346", "R1632"), ("R1347", "R1632"), ("R1348", "R1632"),
                  ("R1349", "R1632"), ("R0492", "R1667")}

    def test_no_two_quotes_of_one_file_overlap(self):
        """Review 3, finding 4: R0707 (drop) quoted the whole bullet, R0706's rule words (to code) among them, so the
        Words table took them out twice, and refusing R0706 while accepting R0707 took the rule's words anyway."""
        by = collections.defaultdict(list)
        for f, rid, line, words, _, proposal in rows_with_cells():
            by[f].append((rid, line, words, proposal))
        wrong = []
        for f, rows in sorted(by.items()):
            spans = located(f, rows)
            for i, (s1, e1, r1, p1) in enumerate(spans):
                for s2, e2, r2, p2 in spans[i + 1:]:
                    if s2 < e1:
                        pair = tuple(sorted((r1, r2)))
                        if pair not in self.SAME_WORDS or {p1.split(":")[0], p2.split(":")[0]} & {"to code", "drop"}:
                            wrong.append("%s %s (%s) %s (%s)" % (f, r1, p1[:20], r2, p2[:20]))
        self.assertEqual(wrong, [])

    def test_no_reason_names_the_way_round_a_check(self):
        """Review 3, finding 2: R0885 kept the clause the other eleven lost ("not what a program you run writes"), and
        R0006 told the agent that `factory board done` does not see an edited frozen test."""
        wrong = [rid for _, rid, _, _, _, p in rows_with_cells() if p.startswith("reason:")
                 and re.search(r"program you run|does not see|not what .* writes|cannot see", p)]
        self.assertEqual(wrong, [])

    def test_a_drop_on_one_models_evidence_is_in_a_file_only_it_reads(self):
        """Review 3, finding 5: the planner's charter is read by sonnet for order jobs (bin/floor.py starts it on
        `planner.orders_model`), so a drop resting on the guidance for Opus 5 cannot stand there. A charter is read
        by its type's model, and the planner's by each of its job models; any other file by more than one type."""
        import sys
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        def models(f):
            m = re.match(r"agents/(\w+)/charter\.md$", f)
            if not m or m.group(1) not in factory_config.TYPE_DEFAULTS:
                return {"opus", "sonnet"}
            if m.group(1) == "planner":
                return {factory_config.DEFAULTS["planner"][k] for k in ("spec_model", "orders_model")}
            return {factory_config.TYPE_DEFAULTS[m.group(1)][0]}
        wrong = []
        with open(TABLE, encoding="utf-8") as fh:
            whys = {c[0]: c[4] for c in ([x.strip() for x in re.split(r"(?<!\\)\|", l.strip())[1:-1]] for l in fh)
                    if c and re.fullmatch(r"R\d{4}", c[0])}
        for f, rid, _, _, _, p in rows_with_cells():
            if p.split(":")[0] == "drop" and "guidance written for Opus 5" in whys[rid] and models(f) != {"opus"}:
                wrong.append("%s %s %s" % (rid, f, sorted(models(f))))
        self.assertEqual(wrong, [])


class WordsAndCaps(unittest.TestCase):
    """Package 11, finding 1: "to code" and "drop" take out the quoted words only, and what a Why keeps stays. The
    Words table holds each file's figures on that reading (now; applied, with each reason clause added and each
    quoted span of a "to code" or "drop" row taken out), and a file over its cap with its additions has a cap row
    that saves at least what it is over by."""

    def setUp(self):
        with open(TABLE, encoding="utf-8") as fh:
            self.text = fh.read()
        self.words = {}
        for line in section(self.text, "Words").split("\n"):
            m = re.match(r"\| `([^`]+)` \| (\d+) \| (\d+) \| (\d+)[^|]*\| ?(\d*) ?\|", line)
            if m:
                self.words[m.group(1)] = tuple(int(x) if x else None for x in m.groups()[1:])
        self.caps = {}
        for line in section(self.text, "Cap rows").split("\n"):
            c = [x.strip() for x in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
            if c and re.fullmatch(r"K\d+", c[0]):
                self.caps.setdefault(c[1].strip("`"), []).append((c[0], int(c[2]), int(c[3]), int(c[4]), int(c[6])))

    def test_every_file_is_counted_on_the_quoted_words(self):
        rows = rows_with_cells()
        for f in sorted({r[0] for r in rows}):
            with self.subTest(file=f):
                with open(os.path.join(KIT, f), encoding="utf-8") as fh:
                    now = len(fh.read().split())
                add = sum(len(p.split(":", 1)[1].split()) for g, _, _, _, _, p in rows if g == f and p.startswith("reason:"))
                cut = sum(len(norm(w.replace("\\|", "|").replace(" > ", " ")).split()) for g, _, _, w, _, p in rows
                          if g == f and p.split(":")[0] in ("to code", "drop"))
                self.assertIn(f, self.words)
                self.assertEqual(self.words[f][:2], (now, now + add - cut))

    def test_with_additions_is_applied_and_each_addition_placed(self):
        """Review 3, finding 9: A5 is placed in method/planning.md too, and was not counted there. Each placement
        is a line of "Where each addition goes", its words the addition's own (or a part of it), and With additions
        is Applied and those words."""
        adds = {}
        for line in section(self.text, "The additions, as rows").split("\n### ")[0].split("\n"):
            c = [x.strip() for x in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
            if c and re.fullmatch(r"A\d+", c[0]):
                adds[c[0]] = norm(c[1])
        placed = collections.Counter()
        part = self.text.split("\n### Where each addition goes", 1)[1].split("\n## ", 1)[0]
        for line in part.split("\n"):
            c = [x.strip() for x in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
            if c and re.fullmatch(r"A\d+", c[0]):
                with self.subTest(addition=c[0], file=c[1]):
                    self.assertIn(norm(c[2]), adds[c[0]])
                    self.assertEqual(int(c[3]), len(norm(c[2]).split()))
                    placed[c[1].strip("`")] += int(c[3])
        for f, (_, applied, added, _) in sorted(self.words.items()):
            with self.subTest(file=f):
                self.assertEqual(added, applied + placed[f])

    def test_a_file_over_its_cap_has_a_cap_row(self):
        for f, (_, applied, added, cap) in sorted(self.words.items()):
            if cap and added > cap:
                with self.subTest(file=f):
                    self.assertIn(f, self.caps)
                    _, total, kcap, over, saves = self.caps[f][0]
                    self.assertEqual((total, kcap, over), (added, cap, added - cap))
                    self.assertGreaterEqual(saves, over)


if __name__ == "__main__":
    unittest.main()
