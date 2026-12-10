#!/usr/bin/env python3
"""v19.7, step 2: the charters, method pages and protocol rewritten from the owner's signed table only.

The owner signed on pull request 50, 2026-12-10: "signed as defaulted, table.md at fc8fca9, sha256 c2d61bf0...". The
commit and the hash are recorded in docs/build/v19.7/signed.sha256 (rulings of 2026-12-10, ruling 3), and this test
reads table.md at that commit, so a row reworded afterwards fails here, at the same length or not. The one edit step 2
makes to table.md is ruling 2's sentence in its header, made after the hash was recorded: the working table less that
sentence must hash to the signed value. Where the history is not here (a shallow checkout), the tests that read the
signed commit or the base skip and say so; CI's history job runs them.

Then the table's outcomes, file by file: every signed row is where the table says; a "to code" rule is said nowhere
in agents/, method/ or mail/, and a test names the code refusing it; a refused row's words are unchanged; each file's
words are the table's "As marked", with what a stopped row keeps and without what a stopped reason would add, and
every capped file is strictly under its cap; and no path or command those folders name is missing. A row step 2 could
not apply as written, or that alone takes a file past a limit a test of the kit holds it to, is in STOPPED, with what
applying it would leave: the owner rules on each.

Step 1's guard (tests/test_v19_7_step1.py) is turned into step 2's here: the three folders were held to the hash
each file had when step 1 began (docs/build/v19.7/frozen.sha256); now a file differs from that record only where a
signed row was applied to it, or it is agents/README.md (C7) or a skill rendered from a changed page, and the record is
still the base's tree.

    python3 -m unittest discover -s tests -p test_v19_7_step2.py
"""
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v19_7_table as T  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V197 = os.path.join(KIT, "docs", "build", "v19.7")
TABLE = os.path.join(V197, "table.md")
SIGNED = os.path.join(V197, "signed.sha256")

# The owner's signing comment, word for word in its two values; a reviewer checks these against the comment.
OWNER_SIGNED = ("fc8fca9", "c2d61bf054e5231df02c705ae36e688c418a364a6aeaf8fa544792ec150cbad8")

# Ruling 2: the one sentence step 2 adds to table.md's header, after the hash is recorded.
RULING_2 = ("\n\nA cap row signed A overrides the A of each reason row it refuses: the 18 reasons K1-K4 refuse (R0286, "
            "R0533 and R0592 among them) are read as not added (rulings of 2026-12-10, ruling 2; written after the "
            "signed hash was recorded in `signed.sha256`).")


def git(*args):
    return subprocess.run(["git", "-C", KIT] + list(args), capture_output=True)


def signed():
    """(commit, sha256) from docs/build/v19.7/signed.sha256."""
    commit = digest = None
    with open(SIGNED, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("commit "):
                commit = line.split()[1]
            m = re.fullmatch(r"([0-9a-f]{64})  docs/build/v19\.7/table\.md\n?", line)
            if m:
                digest = m.group(1)
    return commit, digest


def signed_table():
    """table.md's bytes at the signed commit, or None where the history is not here."""
    commit, _ = signed()
    if git("cat-file", "-e", commit + "^{commit}").returncode != 0:
        return None
    return git("show", "%s:docs/build/v19.7/table.md" % commit).stdout


class TheSignedTable(unittest.TestCase):
    def test_the_record_names_the_owner_s_commit_and_hash(self):
        commit, digest = signed()
        self.assertRegex(commit or "", r"^[0-9a-f]{40}$")
        self.assertTrue(commit.startswith(OWNER_SIGNED[0]), commit)
        self.assertEqual(digest, OWNER_SIGNED[1])

    def test_the_working_table_is_the_signed_one_and_ruling_2_s_sentence(self):
        with open(TABLE, "rb") as fh:
            text = fh.read().decode("utf-8")
        self.assertEqual(text.count(RULING_2), 1, "ruling 2's sentence, once, in the header")
        self.assertLess(text.index(RULING_2), text.index("\n## Counts"))
        self.assertEqual(hashlib.sha256(text.replace(RULING_2, "").encode("utf-8")).hexdigest(), signed()[1])

    def test_the_signed_commit_holds_that_table(self):
        blob = signed_table()
        if blob is None:
            self.skipTest("no history in this checkout (shallow): CI's history job runs this")
        self.assertEqual(hashlib.sha256(blob).hexdigest(), signed()[1])
        head = os.environ.get("V19_7_HEAD") or "HEAD"
        self.assertEqual(git("merge-base", "--is-ancestor", signed()[0], head).returncode, 0,
                         "the signed commit is in " + head)


FOLDERS = ("agents", "method", "mail")
FROZEN = os.path.join(V197, "frozen.sha256")
BASE = os.path.join(V197, "base")
OWN_WORK = "No subagent re-checks what you wrote or ruled this order."

# Rows step 2 did not apply: what the signed words, applied exactly, would leave. The owner rules on each.
STOPPED = {
    "R0504": "agents/vault/charter.md:72: the words left, 'except planned to open.', would join 'you set, edit and rank "
             "them' and say the opposite",
    "R1139": "method/spec-system.md:83: leaves 'refusing one out of the form (spec.requirement_form, or \"warn\");', "
             "with no subject",
    "R1140": "method/spec-system.md:84: the same sentence as R1139",
    "R0583": "agents/vault/scribe.md:29: leaves '- the kit sets those. The fence refuses them', naming nothing",
    "R0697": "method/board.md:57: leaves '- by name.'",
    "R0759": "method/change-orders.md:154: leaves 'and is put in the form when it is next changed.'",
    "R0953": "method/how-the-factory-works.md:40: leaves 'which freezes them.'",
    "R0967": "method/how-the-factory-works.md:64: leaves 'and refuses one that cannot run, with the fix;'",
    "R1403": "method/working-with-the-owner.md:115: leaves 'unless it asks an emergency, and a vault letter to the owner "
             "dated any day but today.'",
    "R1404": "method/working-with-the-owner.md:118: leaves 'toward the vault, once per letter.'",
    # A reason that alone would take a file past the limit a test of the kit holds it to: which reason of the file to
    # leave out is not the table's to say, so none is added.
    "R0069": "agents/inspector/test-inspector.md:22: alone, 506 words, over the 500 bin/tests/test_v19_4_inspector.py "
             "holds a subagent definition to (all three: 523)",
    "R0083": "agents/inspector/test-inspector.md:50: alone, 503 words, over the same 500",
    "R0085": "agents/inspector/test-inspector.md:51: alone, 504 words, over the same 500",
    # A label row whose bold span a correction or a to-code row took off the page, or reworded: its words are not there
    # to take the bold off (table.md, line 9: a label row signed A has its bold taken off as its own row says).
    "R0907": "method/handoff.md:27: C19 took the inspector's bullet, and '**The inspector:**' with it",
    "R0941": "method/how-the-factory-works.md:14: C6 put 'its subagents (its charter names them)' for the four names",
    "R0942": "method/how-the-factory-works.md:14: the same correction, C6",
    "R0943": "method/how-the-factory-works.md:14: the same correction, C6",
    "R0944": "method/how-the-factory-works.md:14: the same correction, C6",
    "R1041": "method/may-do-without-asking.md:17: C46 took the whole table row",
    "R1042": "method/may-do-without-asking.md:17: the same row, C46",
    "R1332": "method/vault-workers.md:51: C60 took the second reader's section",
    "R1380": "method/working-with-the-owner.md:82: C70 reworded the span; '**Still waits:**' is not this row's words",
    "R1397": "method/working-with-the-owner.md:101: C69 reworded the span ('with the owner'); not this row's words",
    "R1400": "method/working-with-the-owner.md:109: C70 reworded the span; '**Run requests are not mail:**' is not "
             "this row's words",
}
# A file none of whose rows were applied: without its stopped row it would be at or over its cap, and which of its
# other rows to leave out is not the table's to say.
STOPPED_FILES = {"agents/vault/charter.md": ("R0504",), "method/spec-system.md": ("R1139", "R1140")}
# A bullet a "to code" row empties goes whole: the "-" the table's As marked still counts is not left.
EMPTIED = {"agents/trade/charter.md": (("R0339",), 1), "method/board.md": (("R0701", "R0706"), 2)}
# Named in these folders before v19.7, and no signed row changes the words (ruling 6): reported to the owner.
NAMED_BEFORE = {("method/planning.md", "factory install")}
# The words of a correction whose Old is a span of lines, found by a phrase of it.
SPAN_OLD = {"C19": "an inspection in hand is finished first", "C30": "## The conversion",
            "C43": "A spec amendment has no route into a frozen artefact",
            "C46": "Re-point your import at a page that was renamed", "C60": "## The second reader"}

# For each "to code" row applied, the tests that show the code its Held by names refusing it (path, test or case).
SHOWN = {
    "R0042": [("bin/tests/test_v19_7_to_code.py", "test_the_planner_neither_picks_reports_nor_rules_an_order"),
              ("bin/tests/test_v19_7_to_code.py", "test_a_code_order_is_not_picked_before_its_tests_order_is_done")],
    "R0194": [("bin/tests/test_v19_7_to_code.py", "test_the_kit_numbers_an_order_and_takes_no_number_given")],
    "R0221": [("bin/tests/test_v19_7_to_code.py", "test_the_planner_neither_picks_reports_nor_rules_an_order"),
              ("tests/test_v19_7_step2.py", "test_each_type_s_settings_allow_its_own_subagents_only")],
    "R0222": [("bin/tests/test_v19_7_to_code.py", "test_the_planner_neither_picks_reports_nor_rules_an_order")],
    "R0250": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes"),
              ("hooks/write_fence/tests/run_suite.py", "v19.3 the planner's %s writes nothing")],
    "R0261": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes")],
    "R0266": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes")],
    "R0273": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes"),
              ("hooks/write_fence/tests/run_suite.py", "v19.3 nor runs a board command (%s)")],
    "R0339": [("bin/tests/test_v19_7_to_code.py", "test_a_code_order_is_not_picked_before_its_tests_order_is_done")],
    "R0392": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes")],
    "R0403": [("tests/test_agents.py", "test_review_and_triage_cannot_write")],
    "R0456": [("tests/test_agents.py", "test_review_and_triage_cannot_write")],
    "R0558": [("hooks/write_fence/tests/run_suite.py", "v18.3 never an edit of a letter [vault mail-clerk Edit]"),
              ("hooks/write_fence/tests/run_suite.py", "v18.3 nor a shell write")],
    "R0566": [("hooks/read_fence/tests/test_read_fence.py", "test_v17_6_its_subagents_are_held_as_the_vault")],
    "R0567": [("tests/test_v19_7_step2.py", "test_a_read_only_subagent_has_no_tool_that_writes")],
    "R0701": [("bin/tests/test_v19_7_to_code.py", "test_no_agent_type_signs_a_phase")],
    "R0705": [("bin/tests/test_v19_1_commands.py", "test_a_bad_value_is_refused_with_its_fix")],
    "R1530": [("bin/tests/test_review43_set.py", "test_an_order_is_refused_naming_its_commands"),
              ("bin/tests/test_review43_set.py", "test_a_task_s_kit_fields_are_refused_for_the_vault")],
    "R0706": [("bin/tests/test_v19_1_commands.py", "test_the_vault_opens_a_goal_only_where_the_kit_would"),
              ("bin/tests/test_review43_set.py", "test_planned_to_open_still_goes_through_the_opening_gate")],
    "R0708": [("bin/tests/test_v19_1_commands.py", "test_the_wrong_type_is_refused_by_name"),
              ("hooks/write_fence/tests/run_suite.py", "v19.3 board: the planner sets no priority (the vault's)")],
    "R0741": [("bin/tests/test_v19_3_change_orders.py",
               "test_an_old_that_does_not_match_refuses_the_whole_change_order")],
    "R0758": [("bin/tests/test_v19_3_requirement_form.py", "test_an_unfitting_one_is_refused")],
    "R0912": [("bin/tests/test_v19_4_housekeeping.py", "test_the_first_does_not_run_in_every_repository_in_one_pass")],
    "R1047": [("tests/test_v19_7_step2.py", "test_each_type_s_settings_allow_its_own_subagents_only")],
    "R1109": [("bin/tests/test_v19_1_commands.py", "test_the_vault_opens_a_goal_only_where_the_kit_would")],
    "R1251": [("bin/tests/test_v19_2_loop.py", "test_held_on_a_link_it_filed_clears_the_session_and_names_the_list")],
    "R1253": [("bin/tests/test_v19_7_to_code.py", "test_a_second_pick_in_one_session_is_refused")],
    "R1260": [("bin/tests/test_v19_2_review44_second.py", "test_idle_is_refused_while_an_order_is_picked")],
    "R1620": [("bin/tests/test_v19_2_run_form.py", "test_a_request_the_console_would_refuse_writes_nothing")],
    "R0966": [("bin/tests/test_v19_2_run_form.py",
               "test_the_form_whole_writes_the_request_the_console_reads_and_holds_the_order")],
    "R1413": [("bin/tests/test_fleetruns_batches.py", "test_a_block_that_reports_its_exit_code_is_refused")],
    "R1659": [("bin/tests/test_fleetruns_batches.py", "test_a_block_that_reports_its_exit_code_is_refused")],
}
READ_ONLY = ("planner/order-writer", "planner/second-reader", "planner/spec-reader", "planner/task-drafter",
             "trade/log-reader", "trade/review", "trade/triage", "vault/reader")


def read(rel):
    with open(os.path.join(KIT, rel), encoding="utf-8") as fh:
        return fh.read()


def flat(rel):
    """The file as one line, bold and code marks off; a paragraph, list item or table row starts with a pilcrow."""
    return T.flat(read(rel))


def whole(rel):
    """The whole file as one line, front matter included, bold and code marks off."""
    return T.norm(read(rel))


def still_said(r, t):
    """Whether a row's words are in its file, or a correction signed A rewrote them and its words are there (C75 on
    R0629: the table's own note)."""
    if words(r["words"]) in flat(r["file"]):
        return True
    rule = words(r["words"]).rstrip(".")
    return any(applied_edit(e, t) and e["file"] == r["file"] and words(e["old"]).rstrip(".") == rule
               and words(e["new"]) in flat(r["file"]) for e in t["edits"])


def words(s):
    return T.norm(T.unescape(s).replace(" > ", " "))


def table():
    """The signed table, read once: rows by file, the marks, the corrections' words, additions, cap rows, Words."""
    with open(TABLE, encoding="utf-8") as fh:
        text = fh.read()
    marks = {rid: c[-1][:1] for rid, (k, c) in T.marked_rows(text).items()}
    notes = {rid: c[4] for rid, (k, c) in T.marked_rows(text).items() if k == "R"}
    rows = [dict(file=f, id=rid, line=line, words=w, held=held, proposal=p, mark=marks[rid], why=notes[rid])
            for f, rid, line, w, held, p in T.rows_with_cells()]
    refused = {r: k for k, (kind, c) in T.marked_rows(text).items() if kind == "K" and marks[k] == "A"
               for r in re.findall(r"R\d{4}", c[5])}
    edits = []
    for line in T.section(text, "Correction words").split("\n"):
        c = T.cells(line)
        if c and re.fullmatch(r"C\d+", c[0]):
            m = re.fullmatch(r"`([^`]+)`:(\d+)", c[1])
            if m:
                edits.append(dict(id=c[0], file=m.group(1), line=int(m.group(2)), old=T.unescape(c[2]),
                                  new=T.unescape(c[3]), mark=marks[c[0]]))
    head, figures = None, {}
    for line in T.section(text, "Words").split("\n"):
        c = T.cells(line)
        if c and c[0] == "File":
            head = c
        elif c and c[0].startswith("`") and head:
            d = dict(zip(head, c))
            figures[c[0].strip("`")] = dict(now=int(d["Now"]), cap=int(d["Cap"]) if d["Cap"].isdigit() else None,
                                            marked=int(d["As marked"]))
    cuts = []
    for line in T.section(text, "Cap rows").split("\n### ", 1)[1].split("\n"):
        c = T.cells(line)
        if c and re.fullmatch(r"K\d+", c[0]):
            cuts.append((c[0], c[1].split("`")[1], T.unescape(c[2])))
    placed = [T.cells(line) for line in text.split("### Where each addition goes", 1)[1].split("\n## ", 1)[0]
              .split("\n") if re.match(r"\| A\d ", line)]
    additions = {k: c[1] for k, (kind, c) in T.marked_rows(text).items() if kind == "A"}
    return dict(rows=rows, marks=marks, refused=refused, edits=edits, figures=figures, cuts=cuts, placed=placed,
                additions=additions)


TABLE_READ = None


def signed_table_read():
    global TABLE_READ
    if TABLE_READ is None:
        TABLE_READ = table()
    return TABLE_READ


def applied_row(r, t):
    """Whether step 2 applied a row: marked A, a change, not refused by a cap row, not stopped, its file not stopped."""
    return (r["mark"] == "A" and r["proposal"].split(":")[0] in ("reason", "to code", "drop")
            and r["id"] not in t["refused"] and r["id"] not in STOPPED and r["file"] not in STOPPED_FILES)


def applied_edit(e, t):
    return e["mark"] == "A" and e["file"] not in STOPPED_FILES


def bold_off(r):
    """A label row whose own note says its bold comes off (table.md, line 9; signed A by the block mark)."""
    return (r["proposal"] == "label" and "bold off" in r["why"] and "(has none)" not in r["why"]
            and "no bold to change" not in r["why"])


def bold_span(w):
    """A row's bold span, '**...**', as a pattern: the words may wrap, and a wrapped quote line starts with '>'."""
    inner = T.unescape(w)[2:-2].split()
    return re.compile(r"\*\*" + r"(?:[ \t]*\n[ \t]*(?:>[ \t]*)?|[ \t]+)".join(map(re.escape, inner)) + r"\*\*")


def bold_taken_off(text, f, t):
    """The text with the bold off every applied bold-off label row of file f."""
    for r in t["rows"]:
        if r["file"] == f and bold_off(r) and r["id"] not in STOPPED:
            text = bold_span(r["words"]).sub(lambda m: m.group(0)[2:-2], text)
    return text


class EverySignedRowIsWhereTheTableSays(unittest.TestCase):
    def setUp(self):
        self.t = signed_table_read()

    def test_a_reason_follows_its_rule_in_the_same_sentence_or_item(self):
        wrong = []
        for r in self.t["rows"]:
            if applied_row(r, self.t) and r["proposal"].startswith("reason:"):
                text, clause = flat(r["file"]), words(r["proposal"].split(":", 1)[1])
                rule = words(r["words"]).rstrip(".:,;")     # a rule's last mark gives way to the clause's
                i = text.find(rule)
                j = text.find(clause, i + 1) if i >= 0 else -1
                if i < 0 or j < 0 or "¶" in text[i:j]:
                    wrong.append("%s %s" % (r["id"], r["file"]))
        self.assertEqual(wrong, [])

    def test_a_rule_moved_to_code_or_dropped_is_said_nowhere_in_the_three_folders(self):
        every = {os.path.relpath(p, KIT): T.flat(open(p, encoding="utf-8").read())
                 for d in FOLDERS for p in glob.glob(os.path.join(KIT, d, "**", "*.md"), recursive=True)}
        own = {(r["file"], words(r["words"])) for r in self.t["rows"] if r["proposal"] in ("keep", "label")}
        wrong = []
        for r in self.t["rows"]:
            if applied_row(r, self.t) and r["proposal"].split(":")[0] in ("to code", "drop"):
                wrong += ["%s %s" % (r["id"], f) for f, text in sorted(every.items())
                          if words(r["words"]) in text and (f, words(r["words"])) not in own]
        self.assertEqual(wrong, [])

    def test_each_rule_moved_to_code_names_a_test_of_the_code_refusing_it(self):
        moved = {r["id"] for r in self.t["rows"] if applied_row(r, self.t) and r["proposal"] == "to code"}
        self.assertEqual(sorted(moved), sorted(SHOWN))
        for rid, shown in sorted(SHOWN.items()):
            for path, name in shown:
                with self.subTest(row=rid, test=name):
                    src = read(path)
                    self.assertTrue(("def %s(" % name) in src or ('"%s"' % name) in src, "%s in %s" % (name, path))

    def test_a_read_only_subagent_has_no_tool_that_writes(self):
        for name in READ_ONLY:
            fm = re.match(r"---\n(.*?)\n---\n", read("agents/%s.md" % name), re.S).group(1)
            tools = re.search(r"^tools:(.*)$", fm, re.M)
            with self.subTest(subagent=name):
                self.assertIsNotNone(tools, "an explicit tools list")
                self.assertEqual({x.strip() for x in tools.group(1).split(",")} - {"Read", "Grep", "Glob"}, set())

    def test_each_type_s_settings_allow_its_own_subagents_only(self):
        for kind in ("planner", "trade"):
            allow = json.loads(read("agents/%s/settings.template.json" % kind))["permissions"]["allow"]
            named = {m.group(1) for a in allow for m in [re.fullmatch(r"Agent\(([\w-]+)\)", a)] if m}
            own = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(KIT, "agents", kind, "*.md"))
                   if re.search(r"^name:", read(os.path.relpath(p, KIT)), re.M)}
            with self.subTest(type=kind):
                self.assertTrue(named)
                self.assertLessEqual(named, own | {"scout"} if kind == "trade" else own)
                self.assertLessEqual(own, named)

    def test_each_correction_signed_a_is_written_and_its_old_words_gone(self):
        wrong = []
        for e in self.t["edits"]:
            if not applied_edit(e, self.t) or e["id"] in ("C72", "C82"):
                continue
            text = flat(e["file"]) + " " + whole(e["file"])         # a description is in the front matter
            if e["new"] != "—" and words(e["new"]) not in text:
                wrong.append("%s %s: new words missing" % (e["id"], e["file"]))
            old = SPAN_OLD.get(e["id"]) if e["old"].startswith("lines ") else e["old"]
            if old != "—" and words(old) not in words(e["new"]) and words(old) in text:
                wrong.append("%s %s: old words still there" % (e["id"], e["file"]))
        self.assertEqual(wrong, [])

    def test_each_addition_is_placed_once_after_its_sentence(self):
        for c in self.t["placed"]:
            aid, f, placed_words = c[0], c[1].strip("`"), words(c[2]).lower()    # a half sentence takes a capital
            text = flat(f).lower()
            with self.subTest(addition=aid, file=f):
                if f in STOPPED_FILES or "moves it out of this file" in c[4]:
                    self.assertNotIn(placed_words, text)
                    continue
                self.assertEqual(text.count(placed_words), 1)
                after = re.findall(r"'([^']+\.)'", c[4])
                if after:
                    self.assertIn(words(after[-1]).lower() + " " + placed_words, text)
                else:
                    self.assertIn(placed_words, T.flat(read(f).split("## Reporting", 1)[1]).lower())

    def test_a4_is_not_proposed_and_nothing_is_added_for_it(self):
        self.assertNotIn(words(self.t["additions"]["A4"]), flat("agents/millwright/charter.md"))
        self.assertNotIn(OWN_WORK, flat("agents/millwright/charter.md"))

    def test_the_cap_rows_cut_their_description_lines(self):
        self.assertEqual(len(self.t["cuts"]), 3)
        for k, f, cut in self.t["cuts"]:
            with self.subTest(row=k, file=f):
                self.assertNotIn(words(cut), flat(f))


class ARefusedRowIsUnchanged(unittest.TestCase):
    def setUp(self):
        self.t = signed_table_read()

    def test_rows_marked_r_keep_their_words(self):
        marked_r = [r for r in self.t["rows"] if r["mark"] == "R"]
        self.assertEqual(sorted(r["id"] for r in marked_r), ["R0543", "R1323"])
        for r in marked_r:
            self.assertIn(words(r["words"]), flat(r["file"]), r["id"])

    def test_the_reasons_the_cap_rows_refuse_are_not_added(self):
        self.assertEqual(len(self.t["refused"]), 18)
        for r in self.t["rows"]:
            if r["id"] in self.t["refused"]:
                with self.subTest(row=r["id"]):
                    self.assertTrue(still_said(r, self.t))
                    self.assertNotIn(words(r["proposal"].split(":", 1)[1]), flat(r["file"]))

    def test_c72_and_c82_change_nothing(self):
        for e in self.t["edits"]:
            if e["id"] in ("C72", "C82"):
                self.assertIn(words(e["old"]), flat(e["file"]), e["id"])
                self.assertNotIn(words(e["new"]), flat(e["file"]), e["id"])

    def test_new_hook_rows_keep_their_words(self):
        rows = [r for r in self.t["rows"] if r["proposal"] == "new hook"]
        self.assertEqual(len(rows), 18)
        for r in rows:
            self.assertIn(words(r["words"]), flat(r["file"]), r["id"])

    def test_a_stopped_row_keeps_its_words_and_says_what_applying_it_would_leave(self):
        ids = {r["id"]: r for r in self.t["rows"]}
        for rid, why in STOPPED.items():
            with self.subTest(row=rid):
                r = ids[rid]
                self.assertTrue(why.startswith(r["file"] + ":"), why)
                if bold_off(r):     # its span is not on the page: a correction signed A on that file took it
                    self.assertIsNone(bold_span(r["words"]).search(read(r["file"])))
                    named = re.search(r"\bC\d+\b", why).group(0)
                    self.assertIn((named, r["file"]), {(e["id"], e["file"]) for e in self.t["edits"]
                                                       if applied_edit(e, self.t)})
                    continue
                self.assertEqual(r["mark"], "A")
                self.assertIn(words(r["words"]), flat(r["file"]))
                if r["proposal"].startswith("reason:"):
                    self.assertNotIn(words(r["proposal"].split(":", 1)[1]), flat(r["file"]))
                else:
                    self.assertEqual(r["proposal"], "to code")

    def test_a_stopped_file_is_as_it_was_signed_but_for_its_label_rows_bold(self):
        frozen, t = TheGuard.frozen(), signed_table_read()
        for f, rows in STOPPED_FILES.items():
            then = T.signed_text(f)
            self.assertEqual(hashlib.sha256(then.encode("utf-8")).hexdigest(), frozen[f], f)
            self.assertEqual(read(f), bold_taken_off(then, f, t), f)
            self.assertLessEqual(set(rows), set(STOPPED))


class TheLabelRows(unittest.TestCase):
    """table.md, line 9: a label row signed A (the block mark) has its bold taken off or kept as its own row says.
    A bold-off row's words are on its page and not bold; a keep-bold row's span is bold still."""

    def setUp(self):
        self.t = signed_table_read()

    def test_a_bold_off_label_row_s_words_are_on_the_page_and_not_bold(self):
        rows = [r for r in self.t["rows"] if bold_off(r) and r["id"] not in STOPPED]
        self.assertEqual(len(rows), 305)
        for r in rows:
            with self.subTest(row=r["id"], file=r["file"]):
                self.assertIn(words(r["words"]), flat(r["file"]))
                self.assertIsNone(bold_span(r["words"]).search(read(r["file"])))

    def test_a_keep_bold_label_row_is_bold_still(self):
        for r in self.t["rows"]:
            if r["proposal"] == "label" and (r["why"].startswith("keep bold") or "; keep bold" in r["why"]):
                with self.subTest(row=r["id"], file=r["file"]):
                    self.assertIsNotNone(bold_span(r["words"]).search(read(r["file"])))


class WordsAgainstTheCaps(unittest.TestCase):
    """Each file's words (split on white space) against the table's As marked, less what a stopped row leaves in;
    every capped file strictly under its cap. The figures are logged in docs/build/PROGRESS.md and the CHANGELOG."""

    def expected(self, f, fig, t):
        if f in STOPPED_FILES:
            return fig["now"]
        n = fig["marked"]
        for r in t["rows"]:
            # a stopped to-code row's words stay; a stopped reason's are not added; a stopped label row changes none
            if r["file"] == f and r["id"] in STOPPED and not bold_off(r):
                n += (-len(words(r["proposal"].split(":", 1)[1]).split()) if r["proposal"].startswith("reason:")
                      else len(words(r["words"]).split()))
        return n - EMPTIED.get(f, (None, 0))[1]

    def test_each_file_s_words_and_cap(self):
        t = signed_table_read()
        self.assertEqual(len(t["figures"]), 51)
        for f, fig in sorted(t["figures"].items()):
            with self.subTest(file=f):
                n = len(read(f).split())
                self.assertEqual(n, self.expected(f, fig, t))
                if fig["cap"]:
                    self.assertLess(n, fig["cap"])

    def test_the_charters_and_the_protocol(self):
        caps = {"agents/%s/charter.md" % k: 1500 for k in ("inspector", "millwright", "planner", "trade", "vault")}
        caps.update({"mail/PROTOCOL.md": 2000})
        caps.update({os.path.relpath(p, KIT): 2000 for p in glob.glob(os.path.join(KIT, "method", "*.md"))})
        for f, cap in sorted(caps.items()):
            with self.subTest(file=f):
                self.assertLess(len(read(f).split()), cap)


class NothingNamedIsMissing(unittest.TestCase):
    """Every path the three folders name in code marks (one under a kit folder, or a page by its bare name) exists, and
    every `factory` command they name is one the kit runs, with its `board` command."""
    TOP = ("agents", "method", "mail", "bin", "hooks", "testing", "docs", "upgrades", "monitor", "factory_mcp", "tests")
    NOT_KIT_PAGES = ("CLAUDE.md", "Home.md", "Rules.md", "Components.md", "Glossary.md")

    def test_every_path_and_command_named(self):
        sys.path.insert(0, os.path.join(KIT, "bin"))
        import factorycli
        board = read("bin/board.py")
        files = sorted(os.path.relpath(p, KIT) for d in FOLDERS
                       for p in glob.glob(os.path.join(KIT, d, "**", "*.md"), recursive=True))
        names = {os.path.basename(f) for f in files}
        missing = set()
        for f in files:
            for m in re.finditer(r"`([^`\n]+)`", read(f)):
                s = m.group(1).strip()
                if not s or re.search(r"[<>{}*\[\]$]|\.\.\.", s):
                    continue
                tok = s.split()[0]
                path = re.fullmatch(r"((?:%s)/[\w./-]+)" % "|".join(self.TOP), tok)
                if path:
                    if not os.path.exists(os.path.join(KIT, path.group(1).rstrip(".,:;"))):
                        missing.add((f, path.group(1)))
                elif re.fullmatch(r"[\w-]+\.md", s):
                    if s not in names and s not in self.NOT_KIT_PAGES and not re.match(r"\d|YYYY", s):
                        missing.add((f, s))
                else:
                    cmd = re.match(r"factory ([a-z][a-z-]*)(?: ([a-z][a-z-]*))?(?: ([a-z][a-z-]*))?", s)
                    if not cmd:
                        continue
                    if cmd.group(1) not in factorycli.COMMANDS:
                        missing.add((f, " ".join(s.split()[:2])))
                    elif cmd.group(1) == "board" and cmd.group(2):
                        sub = cmd.group(2) + (" " + cmd.group(3) if cmd.group(2) in ("add", "gap") and cmd.group(3)
                                              else "")
                        if '"%s"' % sub not in board:
                            missing.add((f, "factory board " + sub))
        self.assertEqual(sorted(missing - NAMED_BEFORE), [])
        self.assertLessEqual(NAMED_BEFORE, missing, "a name reported is still there until the owner rules")


class TheGuard(unittest.TestCase):
    """Step 1's guard, turned into step 2's: a file under the three folders differs from its hash when step 1 began
    only where a signed row was applied to it, or it is agents/README.md (C7) or a skill rendered from a page."""

    @staticmethod
    def frozen():
        out = {}
        with open(FROZEN, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    digest, path = line.rstrip("\n").split("  ", 1)
                    out[path] = digest
        return out

    @staticmethod
    def tree():
        out = {}
        for folder in FOLDERS:
            for root, dirs, files in os.walk(os.path.join(KIT, folder)):
                dirs[:] = sorted(d for d in dirs if d != "__pycache__")
                for name in files:
                    path = os.path.join(root, name)
                    with open(path, "rb") as fh:
                        out[os.path.relpath(path, KIT).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
        return out

    def test_only_the_files_the_signed_table_changes_differ(self):
        t = signed_table_read()
        now, then = self.tree(), self.frozen()
        changed = {p for p in set(now) | set(then) if now.get(p) != then.get(p)}
        touched = ({r["file"] for r in t["rows"] if applied_row(r, t)}
                   | {e["file"] for e in t["edits"] if applied_edit(e, t) and e["id"] not in ("C72", "C82")}
                   | {f for _, f, _ in t["cuts"]} | {"agents/trade/implementation.md", "agents/README.md"}
                   | {r["file"] for r in t["rows"] if bold_off(r) and r["id"] not in STOPPED})
        skills = {p for p in changed if re.fullmatch(r"agents/\w+/skills/[\w-]+/SKILL\.md", p)}
        self.assertEqual(sorted(changed - skills), sorted(touched))
        self.assertEqual(set(now), set(then), "no file added or removed")

    def test_the_record_holds_every_file_of_the_three_folders(self):
        self.assertEqual({p.split("/", 1)[0] for p in self.frozen()}, set(FOLDERS))


class TheBase(unittest.TestCase):
    """From step 1: docs/build/v19.7/base names the commit of v19.6's branch last merged in; the record is that
    commit's tree, and that commit came in by a merge, not made on this branch. V19_7_HEAD names the branch's own head
    in CI's history job, where the checkout is the pull request's merge."""

    def setUp(self):
        with open(BASE, encoding="utf-8") as fh:
            self.base = fh.read().strip()
        self.assertRegex(self.base, r"^[0-9a-f]{40}$")
        if git("cat-file", "-e", self.base + "^{commit}").returncode != 0:
            self.skipTest("no history in this checkout (shallow): CI's history job runs this")

    def test_the_record_is_the_base_s_tree(self):
        listed = git("ls-tree", "-r", "--name-only", self.base, "--", *FOLDERS).stdout.decode().split()
        frozen = TheGuard.frozen()
        self.assertEqual(sorted(listed), sorted(frozen), "the record lists the base's files")
        for path, digest in frozen.items():
            blob = git("cat-file", "blob", "%s:%s" % (self.base, path)).stdout
            self.assertEqual(hashlib.sha256(blob).hexdigest(), digest, "%s differs from the base's" % path)

    def test_the_base_came_in_by_a_merge(self):
        head = os.environ.get("V19_7_HEAD") or "HEAD"
        self.assertEqual(git("merge-base", "--is-ancestor", self.base, head).returncode, 0, "the base is in " + head)
        own = git("rev-list", "--first-parent", head).stdout.decode().split()
        self.assertNotIn(self.base, own, "the base is a commit merged in, never one made on this branch")


if __name__ == "__main__":
    unittest.main()
