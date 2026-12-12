#!/usr/bin/env python3
"""v19.7, step 1: the table of every rule (docs/build/v19.7/table.md) has a row for every sentence a test holds.

The first table took a plain sentence only where a test's string constant held it whole, and missed the rules a test
holds by a phrase it looks for or a regex it asserts (package 10, finding 1: "you never commit" in five trade
subagents among them). Here every phrase constant (12 characters or more, two words or more) and every regex the
kit's tests assert or search with is matched against the files the table covers, and the sentence each match falls in
must have a row: one whose words lie in that sentence, at its place in the file. Step 2 tests the table's outcomes
(tests/test_v19_7_step2.py); this test now reads the files and the tests the table was made from at the commit the
owner signed (docs/build/v19.7/signed.sha256), so step 2's rewrite does not unmake the record it was made from. A
checkout without that history (a shallow one, or one git refuses) skips the tests that read them and says why, and
CI's history job runs them.

    python3 -m unittest tests.test_v19_7_table
"""
import ast
import collections
import functools
import io
import os
import re
import subprocess
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(KIT, "docs", "build", "v19.7", "table.md")
SIGNED = os.path.join(KIT, "docs", "build", "v19.7", "signed.sha256")
SENT_END = re.compile(r"[.!?:;]\s+(?=[A-Z`(*_¶\"])|¶")


def signed_commit():
    with open(SIGNED, encoding="utf-8") as fh:
        return re.search(r"^commit ([0-9a-f]{40})$", fh.read(), re.M).group(1)


def _git(*args):
    return subprocess.run(["git", "-C", KIT] + list(args), capture_output=True)


def no_history(commit):
    """Why a commit is not readable here, for a skip: git refuses the checkout (none, or not the user's), the checkout
    is shallow, or its history does not hold the commit."""
    top = _git("rev-parse", "--git-dir")
    if top.returncode != 0:
        why = (top.stderr.decode("utf-8", "replace").strip().splitlines() or ["no repository"])[0]
        return "no history: git cannot read this checkout (%s): CI's history job runs this" % why
    if _git("rev-parse", "--is-shallow-repository").stdout.strip() == b"true":
        return "no history in this checkout (shallow): CI's history job runs this"
    return "%s is not in this checkout's history: CI's history job runs this" % commit[:7]


@functools.lru_cache(maxsize=None)
def signed_tree():
    """Every path at the signed commit; SkipTest where the history is not here."""
    commit = signed_commit()
    if _git("cat-file", "-e", commit + "^{commit}").returncode != 0:
        raise unittest.SkipTest(no_history(commit))
    return tuple(_git("ls-tree", "-r", "--name-only", commit).stdout.decode("utf-8").split("\n"))


@functools.lru_cache(maxsize=None)
def signed_text(rel):
    """A kit file as it was at the commit the owner signed."""
    signed_tree()
    return _git("show", "%s:%s" % (signed_commit(), rel)).stdout.decode("utf-8")


def kit_open(rel):
    return io.StringIO(signed_text(rel))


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
    here = "tests/test_v19_7_table.py"
    for path in sorted(p for p in signed_tree() if re.fullmatch(r"(tests|bin/tests|hooks/(.+/)?tests)/[^/]+\.py", p)):
        if path == here:
            continue
        with kit_open(path) as fh:
            try:
                tree = ast.parse(fh.read())
            except SyntaxError:
                continue
        src = path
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
        with kit_open(f) as fh:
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
    """The lines of the table.md section whose heading starts with title ("" when there is none)."""
    return text.split("\n## " + title, 1)[1].split("\n## ", 1)[0] if "\n## " + title in text else ""


class RulesTheSecondReviewNamed(unittest.TestCase):
    def test_three_held_rule_sentences_have_rows_of_their_own(self):
        """Package 11, finding 5: each lay in a sentence that had a row, so the test above counted it covered."""
        rows = table_rows()
        for f, line, words in (("agents/inspector/charter.md", 58, "--refiles replaces a waiting one, --after orders steps"),
                               ("agents/trade/charter.md", 78, "Give what it found to the test-maker and the implementation "
                                                               "subagent in their brief."),
                               ("agents/vault/charter.md", 51, "a provisional decision naming it (gap: <gap-n>)")):
            with self.subTest(file=f, line=line):
                with kit_open(f) as fh:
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
        with kit_open(f) as fh:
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
    with kit_open(f) as fh:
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


def cells(line):
    return [x.strip() for x in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def unescape(s):
    return s.replace("\\|", "|")


def stripped(f):
    """The file with bold and code marks out (line breaks kept, so a line number still points at its line)."""
    with kit_open(f) as fh:
        return re.sub(r"\*\*|`", "", fh.read())


def span_of_lines(raw, a, b):
    starts = [0] + [m.end() for m in re.finditer(r"\n", raw)]
    return starts[a - 1], (starts[b] - 1 if b < len(starts) else len(raw))


class WordsAndCaps(unittest.TestCase):
    """Package 11, finding 1: "to code" and "drop" take out the quoted words only, and what a Why keeps stays. The
    Words table holds each file's figures on that reading (now; applied, with each reason clause added and each
    quoted span of a "to code" or "drop" row taken out). Review 3, finding 1: and with what each correction and
    behaviour change writes by default ("Correction words"), so that a file over its cap once they are counted has a
    cap row that saves at least what it is over by, refusing only reason clauses and description lines."""
    GUARDED = {"R0603", "R0613"}    # the clauses guarding letters and data (mail/PROTOCOL.md), never refused for room

    def setUp(self):
        with open(TABLE, encoding="utf-8") as fh:
            self.text = fh.read()
        self.words = {}
        for line in section(self.text, "Words").split("\n"):
            m = re.match(r"\| `([^`]+)` \| (\d+) \| (\d+) \| (\d+) \| (\d+)[^|]*\| ?(\d*) ?\|", line)
            if m:
                self.words[m.group(1)] = tuple(int(x) if x else None for x in m.groups()[1:])
        self.caps = {}
        for line in section(self.text, "Cap rows").split("\n### ")[0].split("\n"):
            c = cells(line)
            if c and re.fullmatch(r"K\d+", c[0]):
                num = [int(x) if x.isdigit() else -1 for x in c[2:5] + c[7:8]] + [-1]
                self.caps.setdefault(c[1].strip("`"), []).append(dict(
                    id=c[0], total=num[0], cap=num[1], over=num[2], reasons=re.findall(r"R\d{4}", c[5]),
                    move=c[6], saves=num[3]))
        self.cuts = collections.defaultdict(list)
        for line in (section(self.text, "Cap rows").split("\n### ", 1) + [""])[1].split("\n"):
            c = cells(line)
            if c and re.fullmatch(r"K\d+", c[0]):
                m = re.fullmatch(r"`([^`]+)`:(\d+)", c[1])
                self.cuts[c[0]].append((m.group(1), int(m.group(2)), unescape(c[2]), int(c[3])))
        self.fixes = {}
        for line in section(self.text, "Corrections and behaviour changes").split("\n"):
            c = cells(line)
            if c and re.fullmatch(r"C\d+", c[0]):
                self.fixes[c[0]] = (c[1], c[5])
        self.edits = [cells(line) for line in section(self.text, "Correction words").split("\n")
                      if cells(line) and re.fullmatch(r"C\d+", cells(line)[0])]

    def test_every_file_is_counted_on_the_quoted_words(self):
        rows = rows_with_cells()
        for f in sorted({r[0] for r in rows}):
            with self.subTest(file=f):
                with kit_open(f) as fh:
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
        adds, marked = {}, {}
        for line in section(self.text, "The additions, as rows").split("\n### ")[0].split("\n"):
            c = cells(line)
            if c and re.fullmatch(r"A\d+", c[0]):
                adds[c[0]] = norm(c[1])
                m = MARK.fullmatch(c[-1])
                if m and m.group(2):
                    marked[c[0]] = norm(m.group(2))
        placed = collections.Counter()
        part = self.text.split("\n### Where each addition goes", 1)[1].split("\n## ", 1)[0]
        for line in part.split("\n"):
            c = cells(line)
            if c and re.fullmatch(r"A\d+", c[0]):
                with self.subTest(addition=c[0], file=c[1]):
                    # an addition marked C is placed in its mark's words (review 4, finding 2), whole
                    if c[0] in marked:
                        self.assertEqual(norm(c[2]), marked[c[0]])
                    else:
                        self.assertIn(norm(c[2]), adds[c[0]])
                    self.assertEqual(int(c[3]), len(norm(c[2]).split()))
                    placed[c[1].strip("`")] += int(c[3])
        for f, (_, applied, added, _, _) in sorted(self.words.items()):
            with self.subTest(file=f):
                self.assertEqual(added, applied + placed[f])

    def edit_words(self):
        """{file: words} from "Correction words", each line checked: its old words are in the file at its line (or are
        its whole lines), its new words are in the correction's Fix, and its count is the new words less the old ones
        still there once the "to code" and "drop" rows inside them are out. No two lines of one file touch the same
        words, and a line that touches a "to code" or "drop" row's words holds all of them."""
        rows = collections.defaultdict(list)
        for f, rid, line, words, _, proposal in rows_with_cells():
            rows[f].append((rid, line, words, proposal))
        total, spans, wrong = collections.Counter(), collections.defaultdict(list), []
        for c in self.edits:
            rid, where, old, new, count, note = c
            self.assertIn(rid, self.fixes, rid)
            if where == "—":
                if (old, new, count) != ("—", "—", "0") or not note:
                    wrong.append("%s: a line with no file changes no counted words and says why" % rid)
                continue
            m = re.fullmatch(r"`([^`]+)`:(\d+)", where)
            f, line = m.group(1), int(m.group(2))
            if f not in self.words:
                wrong.append("%s: %s is not in the Words table" % (rid, f))
                continue
            raw = stripped(f)
            nn = 0 if new == "—" else len(norm(unescape(new)).split())
            if new != "—" and norm(unescape(new)) not in norm(unescape(self.fixes[rid][1])):
                wrong.append("%s %s: its new words are not in its Fix: %s" % (rid, f, new[:60]))
            span = None
            lm = re.fullmatch(r"lines (\d+)-(\d+)", old)
            if old == "—":
                on = 0
            elif lm:
                a, b = int(lm.group(1)), int(lm.group(2))
                on = len(" ".join(raw.split("\n")[a - 1:b]).split())
                span = span_of_lines(raw, a, b)
            else:
                hit = located(f, [(rid, line, unescape(old), "")])
                if not hit or abs(raw.count("\n", 0, hit[0][0]) + 1 - line) > 2:
                    wrong.append("%s %s:%d: old words not found at their line: %s" % (rid, f, line, old[:60]))
                    continue
                on = len(norm(unescape(old)).split())
                span = hit[0][:2]
            inside = 0
            if span:
                for s, e, r, p in located(f, rows[f]):
                    if p.split(":")[0] in ("to code", "drop") and s < span[1] and span[0] < e:
                        if not (span[0] <= s and e <= span[1]):
                            wrong.append("%s %s: touches part of %s's quoted words" % (rid, f, r))
                        inside += len(norm(next(w for x, _, w, _ in rows[f] if x == r)).split())
                for s, e, r in spans[f]:
                    if s < span[1] and span[0] < e:
                        wrong.append("%s and %s: both touch the same words of %s" % (r, rid, f))
                spans[f].append((span[0], span[1], rid))
            n = nn - (on - inside)
            if int(count) != n:
                wrong.append("%s %s:%d: counted %s, the words give %d" % (rid, f, line, count, n))
            total[f] += n
        return total, spans, wrong

    def test_every_correction_has_its_words_counted(self):
        """Review 3, finding 1: a correction's or behaviour change's default words are counted in the file they go in,
        and a Fix reworded later changes a count this test checks."""
        total, _, wrong = self.edit_words()
        self.assertEqual(wrong, [])
        self.assertEqual(sorted(set(self.fixes) - {c[0] for c in self.edits}), [])
        for f, (_, _, added, withc, _) in sorted(self.words.items()):
            with self.subTest(file=f):
                self.assertEqual(withc, added + total[f])

    def test_each_correction_has_one_default(self):
        """Review 3, finding 3: no Fix leaves the choice open, or points at a way that no longer exists."""
        wrong = [k for k, (_, fix) in sorted(self.fixes.items())
                 if re.search(r"owner to pick|owner's call|owner decides|\bor leave it\b|or drop it|\boptional\b", fix, re.I)]
        self.assertEqual(wrong, [])

    def as_marked(self):
        """{file: words} once every row is applied as its Owner cell marks it (review 4): With corrections, then a
        "to code" or "drop" row marked R keeps its quoted words, a reason marked R adds no clause, an addition marked R
        places nothing, a correction or behaviour change marked R writes nothing, and a cap row marked A saves what it
        saves. An addition marked C is already placed in its words. A C mark on any other row is not counted here:
        the test fails until its words are."""
        rows = marked_rows(self.text)
        mark = {r: (MARK.fullmatch(c[-1]).group(1) if MARK.fullmatch(c[-1]) else "R") for r, (_, c) in rows.items()}
        out = {f: w[3] for f, w in self.words.items()}
        wrong = []
        for f, rid, _, words, _, p in rows_with_cells():
            if p in ("keep", "label") or mark[rid] == "A":
                continue
            if mark[rid] != "R":
                wrong.append("%s: mark %s not counted" % (rid, mark[rid]))
            elif p.split(":")[0] in ("to code", "drop"):
                out[f] += len(norm(unescape(words).replace(" > ", " ")).split())
            elif p.startswith("reason:") and not any(rid in k["reasons"] for ks in self.caps.values() for k in ks):
                out[f] -= len(p.split(":", 1)[1].split())
        # an addition's placement that a cap row signed A moves out of its file is in that row's Saves (ruling 4)
        moved = {(f, a) for f, ks in self.caps.items() for k in ks if mark[k["id"]] == "A"
                 for a in re.findall(r"\bA\d+\b", k["move"])}
        part = self.text.split("\n### Where each addition goes", 1)[1].split("\n## ", 1)[0]
        for line in part.split("\n"):
            c = cells(line)
            if c and re.fullmatch(r"A\d+", c[0]) and mark[c[0]][0] == "R" and (c[1].strip("`"), c[0]) not in moved:
                out[c[1].strip("`")] -= int(c[3])
        for c in self.edits:
            if mark[c[0]][0] == "R" and c[1] != "—":
                out[re.fullmatch(r"`([^`]+)`:\d+", c[1]).group(1)] -= int(c[4])
            elif mark[c[0]][0] == "C":
                wrong.append("%s: mark C not counted" % c[0])
        for f, ks in self.caps.items():
            for k in ks:
                if mark[k["id"]] == "A":
                    out[f] -= k["saves"]
                elif mark[k["id"]] != "R":
                    wrong.append("%s: mark %s not counted" % (k["id"], mark[k["id"]]))
        return out, wrong

    def marked_columns(self):
        got = {}
        for line in section(self.text, "Words").split("\n"):
            c = cells(line)
            if len(c) >= 8 and c[0].startswith("`"):
                got[c[0].strip("`")] = (int(c[6]), int(c[7]) if c[7] else None)
        return got

    def test_as_marked_is_recounted_and_every_file_is_under_its_cap(self):
        """Review 4: recounted under the marks (R1323 and R0543 kept, the C words of A2, A3, A5 and A6 placed, C72 and
        C82 not applied, the cap rows signed), and no file at or over its cap: the caps are held with assertLess."""
        want, wrong = self.as_marked()
        self.assertEqual(wrong, [])
        got = self.marked_columns()
        self.assertEqual(sorted(got), sorted(self.words))
        for f, (_, _, _, _, cap) in sorted(self.words.items()):
            with self.subTest(file=f):
                self.assertEqual(got[f][0], want[f])
                if cap:
                    self.assertLess(want[f], cap)
                    self.assertEqual(got[f][1], cap - want[f])
                else:
                    self.assertIsNone(got[f][1])

    def test_an_addition_a_cap_row_moves_is_not_taken_off_twice(self):
        """Rulings of 2026-12-10, ruling 4 (the fifth review, finding 4): with A1 refused and K1 accepted, the recount
        took A1's 17 words off the trade's charter twice, once as A1's placement there and once in K1's Saves, which
        counts the move; it read 1476 where the charter is 1493. A placement a signed cap row moves is skipped."""
        a1 = next(l for l in self.text.split("\n") if l.startswith("| A1 |"))
        self.text = self.text.replace(a1, a1.rsplit("|", 2)[0] + "| R (default, claude_code_dev) |")
        want, wrong = self.as_marked()
        self.assertEqual(wrong, [])
        got = self.marked_columns()
        self.assertEqual(want["agents/trade/charter.md"], got["agents/trade/charter.md"][0])
        self.assertEqual(want["agents/trade/implementation.md"], got["agents/trade/implementation.md"][0] - 7)

    def test_each_cap_row_states_the_margin_it_leaves(self):
        """Review 4, finding 7: beside each cap row, the file as marked, the words it leaves under the cap, and the file
        if the row were refused, which is at or over the cap."""
        want, _ = self.as_marked()
        for line in section(self.text, "Cap rows").split("\n### ")[0].split("\n"):
            c = cells(line)
            if c and re.fullmatch(r"K\d+", c[0]):
                with self.subTest(row=c[0]):
                    f, cap, saves = c[1].strip("`"), int(c[3]), int(c[7])
                    self.assertEqual(len(c), 12)
                    self.assertEqual((int(c[8]), int(c[9])), (want[f], cap - want[f]))
                    m = re.fullmatch(r"(\d+), over", c[10])
                    self.assertTrue(m, c[10])
                    self.assertEqual(int(m.group(1)), want[f] + saves)
                    self.assertGreaterEqual(int(m.group(1)), cap)
                    with open(CHANGES, encoding="utf-8") as fh:
                        line = next(l for l in fh if l.startswith("| %s |" % c[0]))
                    self.assertIn("%d: %d under %s; refused, %d, over" % (want[f], cap - want[f], format(cap, ","),
                                                                         want[f] + saves), line)

    def test_caps_are_stated_as_strictly_under(self):
        words = section(self.text, "Words").split("\n|", 1)[0]
        self.assertIn("under 1,500", words)
        self.assertIn("under 2,000", words)
        self.assertNotIn("Caps: a charter 1,500", words)

    def test_a_file_over_its_cap_has_a_cap_row(self):
        rows = {r[1]: r for r in rows_with_cells()}
        _, spans, _ = self.edit_words()
        phrases, regexes = what_tests_hold()
        for f, (_, _, _, withc, cap) in sorted(self.words.items()):
            if cap and withc >= cap:
                with self.subTest(file=f):
                    self.assertIn(f, self.caps)
                    k = self.caps[f][0]
                    self.assertEqual((k["total"], k["cap"], k["over"]), (withc, cap, withc - cap))
                    self.assertGreaterEqual(k["saves"], k["over"])
                    saves = 0
                    for rid in k["reasons"]:
                        g, _, _, _, _, p = rows[rid]
                        self.assertEqual(g, f, rid)
                        self.assertTrue(p.startswith("reason:"), rid)
                        self.assertNotIn(rid, self.GUARDED)
                        saves += len(p.split(":", 1)[1].split())
                    m = re.search(r"(\d+) words", k["move"])
                    saves += int(m.group(1)) if m else 0
                    for g, line, words, count in self.cuts[k["id"]]:
                        self.assertEqual(g, f)
                        hit = located(f, [("D", line, words, "")])
                        self.assertTrue(hit, words)
                        s, e = hit[0][:2]
                        self.assertEqual(count, len(norm(words).split()))
                        for s2, e2, r, _ in located(f, [(r[1], r[2], r[3], r[5]) for r in rows.values() if r[0] == f]):
                            self.assertFalse(s2 < e and s < e2, "%s cuts words of %s" % (k["id"], r))
                        for s2, e2, r in spans[f]:
                            self.assertFalse(s2 < e and s < e2, "%s cuts words %s rewrites" % (k["id"], r))
                        held = [p for p in phrases if p in norm(words)] + [x for x in regexes if re.search(x, norm(words))]
                        self.assertEqual(held, [], words)
                        saves += count
                    self.assertEqual(saves, k["saves"])


# Review 4 (the rulings of 2026-12-08, evening): the build fills the Owner column with claude_code_dev's default marks,
# so that the owner can sign with one answer, "signed as defaulted", or name the rows he changes.
MARK = re.compile(r'(A|R|R: no change|C "([^"]+)") \(default, claude_code_dev\)')
OWN_WORK = "No subagent re-checks what you wrote or ruled this order."
CHANGES = os.path.join(KIT, "docs", "build", "v19.7", "changes.md")
README = os.path.join(KIT, "docs", "build", "v19.7", "README.md")


def marked_rows(text):
    """{row id: (kind, its cells)} for every R row (sections by file), C row (corrections), A row (additions) and K row
    (cap rows) of table.md, the Owner cell last."""
    out, cur = {}, None
    for line in text.split("\n"):
        if line.startswith("## ") or line.startswith("### "):
            cur = line.lstrip("# ").strip()
            continue
        c = cells(line)
        if not c or not re.fullmatch(r"[RCAK]\d+", c[0]) or cur is None:
            continue
        k = c[0][0]
        if (k == "R" and cur.startswith("`")) or (k == "C" and cur.startswith("Corrections and behaviour")) \
                or (k == "A" and cur.startswith("The additions")) or (k == "K" and cur.startswith("Cap rows")):
            out[c[0]] = (k, c)
    return out


def changing(rows):
    """The ids of the rows that would change something: R rows not keep or label, every C and K row, and every
    addition that is proposed (A4's Where says it is not)."""
    return sorted(r for r, (k, c) in rows.items()
                  if (k == "R" and c[3] not in ("keep", "label")) or k in "CK"
                  or (k == "A" and "not proposed" not in c[2]))


class TheOwnersDefaultMarks(unittest.TestCase):
    """Review 4, finding 1: no Owner cell was filled, and an unmarked row is refused. Every changing row now holds
    claude_code_dev's default mark, `A`, `R`, `R: no change` or `C "<words>"`, then "(default, claude_code_dev)", and
    changes.md shows the same marks. A mark the owner changes is no longer a default: the row is recounted then."""

    def setUp(self):
        with open(TABLE, encoding="utf-8") as fh:
            self.text = fh.read()
        self.rows = marked_rows(self.text)
        self.owner = {r: c[-1] for r, (_, c) in self.rows.items()}

    def test_every_changing_row_holds_a_default_mark(self):
        ids = changing(self.rows)
        self.assertEqual(len(ids), 245)
        self.assertEqual(["%s: %r" % (r, self.owner[r]) for r in ids if not MARK.fullmatch(self.owner[r])], [])
        self.assertEqual([r for r in self.rows if r not in ids and self.owner[r]], [])

    def test_the_two_blocks_are_signed_and_say_what_that_means(self):
        head = self.text.split("\n## ", 1)[0]
        line = next(l for l in head.split("\n") if l.startswith("To sign the unchanging rows"))
        self.assertIn("all **keep** rows **A (default, claude_code_dev)**", line)
        self.assertIn("all **label** rows (bold off or kept as each row says) **A (default, claude_code_dev)**", line)
        self.assertIn("A row marked on its own overrides its block", line)
        self.assertNotIn("____", line)

    def test_the_ruled_marks(self):
        want = {"R1323": "R", "R0543": "R", "C72": "R", "C82": "R: no change",
                "A2": 'C "%s"' % OWN_WORK, "A3": 'C "%s"' % OWN_WORK, "A5": 'C "%s"' % OWN_WORK,
                "A6": 'C "%s"' % OWN_WORK, "K1": "A", "K2": "A", "K3": "A", "K4": "A"}
        got = {r: MARK.fullmatch(self.owner[r]).group(1) if MARK.fullmatch(self.owner[r]) else self.owner[r]
               for r in changing(self.rows)}
        self.assertEqual({r: got.get(r) for r in want}, want)
        for r in ("C2", "C18", "C27", "C38", "C39"):
            self.assertIn(got.get(r), ("A", "R: no change"), r)
        self.assertEqual(sorted(r for r, m in got.items() if r not in want and r not in
                                ("C2", "C18", "C27", "C38", "C39") and m != "A"), [])
        self.assertEqual(len(OWN_WORK.split()), 10)

    def test_c82_says_whose_the_order_becomes_and_c94_is_fixed_on_v20(self):
        _, c82 = self.rows["C82"]
        self.assertIn("the owner's to free", c82[4])
        _, c94 = self.rows["C94"]
        self.assertIn("fixed on the v20 branch", c94[5])
        self.assertNotIn("lower release", c94[5])

    def test_changes_md_shows_the_same_marks(self):
        with open(CHANGES, encoding="utf-8") as fh:
            ctext = fh.read()
        seen, wrong = {}, []
        header = None
        for line in ctext.split("\n"):
            c = cells(line)
            if c and c[0] == "Row":
                header = c
                continue
            if c and re.fullmatch(r"[RCAK]\d+", c[0]):
                if not header or header[-1] != "Owner":
                    wrong.append("%s: its table has no Owner column" % c[0])
                    continue
                seen[c[0]] = c[-1]
        ids = changing(self.rows) + ["A4"]
        self.assertEqual(sorted(seen), sorted(ids))
        wrong += ["%s: %r, table.md %r" % (r, seen[r], self.owner[r]) for r in ids if seen.get(r) != self.owner[r]]
        self.assertEqual(wrong, [])

    def test_what_the_owner_is_signing_heads_changes_md(self):
        """At the top of changes.md, at most twelve plain lines: how many rows change, of what kinds, what is refused
        by default (each such row named) and the one answer."""
        with open(CHANGES, encoding="utf-8") as fh:
            ctext = fh.read()
        self.assertTrue(ctext.split("\n## ", 1)[1].startswith("What you are signing\n"))
        part = ctext.split("\n## What you are signing\n", 1)[1].split("\n## ", 1)[0]
        lines = [l for l in part.split("\n") if l.strip()]
        self.assertLessEqual(len(lines), 12)
        ids = changing(self.rows)
        kinds = collections.Counter(r[0] for r in ids)
        # ruling 5 of 2026-12-10: 245 rows and 5 additions (A4 is not proposed and changes nothing); under the marks
        # 49 to code and 1 drop; and where the owner signs
        for figure in ("%d rows" % len(ids), "%d rules" % kinds["R"], "%d corrections" % kinds["C"],
                       "%d additions" % kinds["A"], "%d cap rows" % kinds["K"]):
            self.assertIn(figure, part)
        moved = [r for r in ids if r[0] == "R" and self.rows[r][1][3].split(":")[0] == "to code"]
        dropped = [r for r in ids if r[0] == "R" and self.rows[r][1][3].split(":")[0] == "drop"]
        self.assertIn("%d under the marks" % sum(MARK.fullmatch(self.owner[r]).group(1) == "A" for r in moved), part)
        self.assertIn("%d under the marks" % sum(MARK.fullmatch(self.owner[r]).group(1) == "A" for r in dropped), part)
        self.assertIn("as a comment on pull request 50", part)
        self.assertIn("fc8fca9", part)
        refused = [r for r in ids if MARK.fullmatch(self.owner[r]) and MARK.fullmatch(self.owner[r]).group(1)[0] == "R"]
        self.assertEqual([r for r in refused if r not in part], [])
        self.assertIn("signed as defaulted", part)


class TheHashIsTakenAtSigning(unittest.TestCase):
    """Review 4, finding 3: a hash "committed with step 2" lets step 2's builder hash whatever table.md it then has.
    The sha256 of table.md as signed is recorded in the pull request with the signature, and step 2's first test
    compares the file with that recorded value."""

    def test_readme_and_table_say_so(self):
        for path in (README, TABLE):
            with open(path, encoding="utf-8") as fh:
                text = re.sub(r"\s+", " ", fh.read())
            with self.subTest(path=os.path.basename(path)):
                self.assertIn("recorded in the pull request with the signature", text)
                self.assertIn("step 2's first test compares", text)
                self.assertNotIn("committed with step 2", text)


if __name__ == "__main__":
    unittest.main()
