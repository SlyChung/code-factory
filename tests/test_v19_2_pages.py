"""v19.2 (K1, K4, K6, K7, K9): the charters say the loop in place of the letter and stage procedures. Each type that works
orders (trade, inspector, vault, millwright) works from its job list by method/the-loop.md and keeps no handoff note;
the trade's piece of a task is two orders, tests then code, each reported by the done form; the orchestrator writes
orders from its own job list and the kit claims nothing for it; nobody writes a status in a letter.

Every bold rule of each page as v19.1 shipped it (tests/fixtures/v19_1_bold.json) is still on the page, word for
word, or is listed below with what replaced it. Each page stays under its cap.

    python3 -m unittest tests.test_v19_2_pages
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BEFORE = json.loads((ROOT / "tests" / "fixtures" / "v19_1_bold.json").read_text())
LIST_TYPES = ("trade", "inspector", "vault", "millwright")

# what replaced a rule in v19.2; nothing else may leave a page. v19.7 adds what the owner's signed table
# (docs/build/v19.7/table.md) took off a page: a rule moved to code (the code refuses it, and the words go), a rule
# dropped, and a label a correction's words replaced. A rule a correction reworded, or whose reason changed its last
# mark, is in tests/fixtures/v19_1_bold.json in its new words. v20.5 adds the millwright's rules the repair window
# changed: its jobs are five, and it authors a kit change inside the owner's window (bin/tests/test_v20_5_repair.py
# holds the new words).
WHY = ("the loop", "the forms", "two orders", "clean starts", "mail without status", "the job list", "the board",
       "to code (v19.7)", "dropped (v19.7)", "corrected (v19.7)", "the repair window (v20.5)", "the names (v2.0.0)",
       "the kit's repair (v2.0.0)", "the server only reads (v2.0.0)", "the spec's requirements (v2.0.0)", "own copies (v2.0.0)")
REMOVED = {
    "agents/trade/charter.md": {
        "Commit on the branch the repository is on.": "own copies (v2.0.0)",
        "For an order with `replaces:`, the replaced IDs and the frozen tests tagged with them.": "the spec's requirements (v2.0.0)",
        "An order that carries `replaces:` changes built behaviour.": "the spec's requirements (v2.0.0)",
        "Your work arrives as work orders from the orchestrator, each carrying the requirements it must satisfy, word "
        "for word;": "the job list",
        "The orchestrator releases the tests stage; the kit releases the code stage once the inspector accepts your "
        "tests.": "two orders",
        "Never start the code before the code stage is released.": "two orders",
        'with one line per new test: "passes when …",': "the forms",
        "For the code stage, the frozen test files.": "two orders",
        "Report each stage by `mail/templates/done.md`, its `Order`, `Stage` and `Commit` lines exactly:": "the forms",
        "When a step needs a command you are not allowed to run (CI, an install, anything as root), file a run request; "
        "never a script.": "the forms",
        "put the task ID and the order's number in the filename:": "the forms",
        "To change a waiting request, file the new one with `refiles:` naming it; the kit withdraws the old one;":
            "the forms",
        "Steps that must run in order are separate requests, each naming the one before it in `after:`;": "the forms",
        "Several requests of one shape: file the first alone and the rest `after:` it.": "the forms",
        "A question that holds an order goes to whoever owns the answer:": "the forms",
        "Put the task ID and the order's number in the filename.": "the forms",
        "Start a code stage the kit hasn't released.": "two orders",
        "filed with the Write tool,": "the forms",
        "File a letter once acted on, or once read if it asks for nothing; when a task or work order closes, file every "
        "letter about it, answered one by one or not.": "mail without status",
        "When a line asks for your handoff note, and when you start, follow `method/handoff.md`.": "clean starts",
    },
    "mail/PROTOCOL.md": {
        'Design sessions and the owner send decisions and goals to the vault under any stem but `a work package`, `an inspection` or `an emergency`;':
            "the server only reads (v2.0.0)",
        "File it in the recipient's mailbox as `YYYY-MM-DD-<sender>[-<task>][-wo-<n>]-<slug>.md`:":
            "the names (v2.0.0)",
        "No word of a slug looks like `t<n>` or `g<n>`":
            "the names (v2.0.0)",
        "Name a run request by its number, `R-57`, once it has one,":
            "the names (v2.0.0)",
        "Write only when you are blocked or done. No acknowledgements, status updates or thanks. 400 words at most":
            "mail without status",
        "work to be done:": "mail without status",
        "the orchestrator only": "mail without status",
        "a request for a verdict,": "mail without status",
        "It never blocks a merge": "mail without status",
        "the kit (`factory`),": "mail without status",
        "The kit sets a task's state;": "the board",
        "Every merged commit is reported in one letter to the orchestrator, with a poke,": "the forms",
        "Use `mail/templates/done.md`.": "the forms",
        "The vault learns what landed from the orchestrator's reports and the inspector's verdicts, not from done "
        "letters.": "the job list",
    },
    "method/how-the-factory-works.md": {
        "Every request gets a number, `R-57`, the first time the owner's console sees it:":
            "the names (v2.0.0)",
        "A letter about a task carries its ID in the filename, and a work order's number after it:":
            "the names (v2.0.0)",
        "A letter about neither carries neither, and never a made-up one.":
            "the names (v2.0.0)",
        "Every order runs in two stages.": "two orders",
        "The code stage starts only when the kit releases it,": "two orders",
        "Tell the orchestrator the order is held on it.": "the forms",
        "File it with the Write tool:": "the forms",
        "A request that replaces a waiting one names it in `refiles:`": "the forms",
        "Never wait on a hold with a free order in hand.": "the loop",
        "Write only when you are blocked or done. No acknowledgements, no status updates, no thanks. 400 words at "
        "most.": "mail without status",
        # C6 (v19.7): "Builds through its subagents (its charter names them)." in place of the four names
        "test-maker": "corrected (v19.7)",
        "implementation": "corrected (v19.7)",
        "review": "corrected (v19.7)",
        "triage": "corrected (v19.7)",
    },
    "method/testing.md": {
        "One done letter, To: orchestrator, with the commit SHA": "the forms",
    },
    "agents/orchestrator/charter.md": {
        "You take open tasks off the board, ground each against the code, then write, number and dispatch the work "
        "orders to the owning trade.": "the job list",
        "The kit starts you, fresh, for the next open task in the board's order, which it marks claimed and names in "
        "your first prompt, or for a letter its pass left you; you end once you have dispatched and your inbox is "
        "empty.": "the job list",
        "You write the order text. You take its number from the kit, `factory board add order <task> <trade>`. You "
        "dispatch it.": "two orders",
        "The kit holds each order's stages, a task's holds and its proposed done:": "the board",
        "Claim": "the job list",
        "Ground and dispatch": "two orders",
        "File a letter once acted on, or once read if it asks for nothing; when a task or work order closes, file every "
        "letter about it, answered one by one or not.": "mail without status",
        "Started per task, you keep no handoff note:": "the job list",
    },
    "agents/vault/charter.md": {
        'If two decisions collide, tell both sessions rather than writing around it.':
            "the server only reads (v2.0.0)",
        "The shared rules are the kit's `method/how-the-factory-works.md`; how the spec and the board are written, "
        "`method/spec-system.md`; where each note lives, `method/vault-layout.md`; working with the owner, "
        "`method/working-with-the-owner.md`; hunting a goal's gaps before it opens, `method/gap-hunt.md`; your handoff "
        "note, `method/handoff.md`.": "clean starts",
        "Write only when you are blocked or done. No acknowledgements, no status updates, no thanks.":
            "mail without status",
        "File a letter once acted on, or once read if it asks for nothing; when a task or work order closes, file every "
        "letter about it, answered one by one or not.": "mail without status",
        # v19.7, applied on the owner's rulings of 2026-12-11: the read hook, the fence and the page-cap hook hold these
        "You never read component code;": "to code (v19.7)",                                            # R0472
        "The kit sets a task's state, orders, holds and log,": "to code (v19.7)",                       # R0504, whole
        "The vault, except its conformance folder, and the factory's mail folder. Nothing else.": "to code (v19.7)",
        "Write to no component repository, no agent's directory and no part of the kit.": "to code (v19.7)",
        "Caps, checked by the page-cap hook on every commit:": "to code (v19.7)",                       # R0521
        "2,000 words": "to code (v19.7)", "1,500": "to code (v19.7)", "4,000": "to code (v19.7)",      # R0522-R0524
        "400": "corrected (v19.7)",                     # C11: "A letter is 400 words at most (`caps.letter`)."
    },
    "agents/millwright/charter.md": {
        "The factory's own maintenance agent: a standing session, idle until a letter arrives.": "the job list",
        "Your inbox is the factory's `issues` mailbox;": "the job list",
        "One letter is one job.": "the job list",
        "File a letter once acted on, or once read if it asks for nothing; when a task or work order closes, file every "
        "letter about it, answered one by one or not.": "the job list",
        "When a step needs what you may not do, file one run request, `batch: fix`, with `letter:` naming the `issues` "
        "letter the job came from,": "the forms",
        "To change a waiting request, file the new one with `refiles:` naming it; the kit withdraws the old one.":
            "the forms",
        "Steps that must run in order are separate requests, each naming the one before it in `after:`;": "the forms",
        "You have four jobs, and only these:": "the repair window (v20.5)",
        "You never author a change to the kit,": "the repair window (v20.5)",
        "never make it.": "the repair window (v20.5)",
        "Edit the kit, or push to its repository.": "the repair window (v20.5)",
    },
    "agents/inspector/charter.md": {
        "A changed or deleted frozen test is accepted only if every requirement tagged on it is in the task's `replaces:`;":
            "the spec's requirements (v2.0.0)",
        "Accept a task's tests commit only if": "two orders",
        "Tell the orchestrator accepted or rejected, with your reasons.": "the board",
        "Every ruling letter, by `mail/templates/verdict.md`, carries `": "mail without status",
        "tests accepted | tests rejected | done accepted | done not accepted`;": "mail without status",
        "Then send the orchestrator your verdict, done accepted or not, with why.": "the board",
        "To change a waiting request, file the new one with `refiles:` naming it; the kit withdraws the old one.":
            "the forms",
        "Steps that must run in order are separate requests, each naming the one before it in `after:`;": "the forms",
        "The vault's conformance folder, which is its own repository and yours to commit, your own directory, run "
        "requests, and letters. Nothing else:": "the forms",
        "File a letter once acted on, or once read if it asks for nothing; when a task or work order closes, file every "
        "letter about it, answered one by one or not.": "mail without status",
        "When a line asks for your handoff note, and when you start, follow `method/handoff.md`.": "clean starts",
        # R0042 (v19.7): the planner has no rule, and a code order waits on the tests order the inspector freezes
        "It cannot release code past tests you haven't accepted, and it cannot call a task done.": "to code (v19.7)",
    },
    "method/working-with-the-owner.md": {
        'One letter a day to each design session,':
            "the server only reads (v2.0.0)",
        "A design session's ruling reaches you as one letter,":
            "the server only reads (v2.0.0)",
        # R1413 (v19.7): the run-request form refuses a block that ends by reporting `$?`
        "Never end a block by reporting `$?`": "to code (v19.7)",
        # R1403, R1404 (v19.7; each sentence cut whole, ruled 2026-12-11): the fence and the drain hook hold them
        "The write fence refuses a second vault letter to the owner on the same day": "to code (v19.7)",
        "The drain hook nudges any other agent that files in the owner's mailbox": "to code (v19.7)",
    },
}


# v19.7: a bold rule the signed table reworded, by a correction or by the reason that follows it (its last mark gives
# way), as {page: {words as v19.1 shipped them: (the words now, the row)}}. tests/fixtures/v19_1_bold.json holds the
# words now; an earlier release's fixture finds the rule here, and only while the words now are bold on the page.
IMPORT = "An import that names a renamed page is an `issues` letter asking `a rules edit`."
REPOINT = "Re-pointing an import at a renamed page is not a rule change: do it, commit it, say so."
REWORDED = {
    "agents/trade/charter.md": {REPOINT: (IMPORT, "C1")},
    "agents/vault/charter.md": {
        "Only you edit the vault, and only on a decision from the owner or a design session.":
            ("Only you edit the vault, and only on a decision from the owner or a design session, or your own "
             "provisional one under \"A gap\".", "C10"),
        "An underspecified decision gets said so, not filled in.":
            ("An underspecified decision gets said so, not filled in,", "R0479"),
        "Goals are phases on one line, and the owner signs each one off.":
            ("A goal belongs to one phase, and the owner signs each one off.", "C88"),
        "Never edit or delete a letter you did not write.": ("Never edit or delete a letter, yours included.", "C12"),
        "A dirty tree after a worker is the first thing you act on.":
            ("A dirty tree after a worker is the first thing you act on:", "R0535"),
        "One scribe at a time, and never name a model when you send one.":
            ("One scribe at a time, and never name a model when you send one:", "R0536"),
        REPOINT: (IMPORT, "C1"),
    },
    "method/spec-system.md": {         # not in v19.1's fixture: v18.1's holds it
        "A goal is a phase:": ("A goal is an outcome later work builds on, inside one phase.", "C56"),
        "The vault writes it; the kit moves a task's state.":
            ("The planner writes it; the kit works out a task's state.", "C52"),
    },
    "agents/inspector/charter.md": {
        "Block, gate or hold a merge.": ("Block, gate or hold a merge:", "R0036"),
        "Install anything.": ("Install anything:", "R0040"),
        REPOINT: (IMPORT, "C17"),
    },
    "agents/millwright/charter.md": {
        "Put anything personal or secret in a report.": ("Put anything personal or secret in a report:", "R0155"),
    },
    "mail/PROTOCOL.md": {
        "Never write to another agent's repository or to the vault:":
            ("Never write to another agent's repository or to the vault (the inspector's `Conformance/` is its own):",
             "C83"),
        "No agent but the vault writes to the owner.":
            ("No agent but the vault writes to the owner, save the millwright's two letters "
             "(`method/working-with-the-owner.md`).", "C75"),
        "Never edit a letter you did not write,": ("Never edit a letter, your own included,", "C76"),
        "A new item is shown once per session; a finished one at every stop:":
            ("A new item is shown once, and again after `drain.resurface_minutes`; a finished one at every stop:", "C73"),
        "Editing one wakes every agent.": ("Editing one shows it again to every agent.", "C79"),
        "Retiring a broadcast or a mailbox is the vault's, announced.":
            ("Retiring a broadcast or a mailbox is the owner's (a mailbox by `factory retire`), announced.", "C77"),
    },
    "method/how-the-factory-works.md": {
        "An order is done when its trade has committed it green.":
            ("An order is reported when its trade has committed it green, and done when the inspector confirms it.",
             "C32"),
        "A task is done only when the inspector confirms it to the vault:":
            ("A task is done only when the inspector confirms it on the board:", "C33"),
        "Do not ask.": ("Do not ask:", "R0971"),
    },
    "method/testing.md": {
        "That is the whole proof: nobody re-verifies it before the merge.":
            ("Green and merged is what the trade reports; the inspector's run at that commit confirms it.", "C64"),
        "If the working tree is dirty, report it and stop.": ("If the working tree is dirty, report it and stop,", "R1225"),
        "A test that needs root, a network or real data is marked `run:: owner`;":
            ("A test that needs root, a network or real data: its requirement is marked `run:: owner` and the test "
             "`run=\"owner\"`;", "C65"),
    },
    "method/working-with-the-owner.md": {
        "Only an emergency reaches him at once:": ("Only an emergency reaches the owner at once:", "C69"),
        "The vault never answers its own.": ("The vault never answers its own,", "R1383"),
        "A goal is not accomplished while one of its decisions is provisional.":
            ("A goal is not accomplished while one of its decisions is provisional,", "R1384"),
        "`YYYY-MM-DD-vault-daily-digest.md`, from the vault to the owner,":
            ("`<date>-<vault stem>-daily-digest.md`, from the vault to the owner,", "C68"),
    },
}


# v19.7: a bold label the signed table takes the bold off (table.md, line 9: a label row signed A has its bold taken
# off as its own row says), as {page: {the bold words as a fixture holds them: the row}}. Each is "label, bold off
# (v19.7)": its words stay on the page, not bold. tests/fixtures/v19_1_bold.json no longer lists them; the v18
# fixtures find them here, and only while the words are on the page and not bold.
LABEL_OFF = {
    "agents/inspector/charter.md": {
        "One exception:": "R0025",
        "These are your rules for being an inspector, the same in every factory.": "R0007",
    },
    "agents/millwright/charter.md": {
        "A letter in `issues` asking `a rules edit`:": "R0127",
        "A release that closes issues:": "R0124",
        "Never": "R0141",
        "The charters": "R0112",
        "The window closes": "R0123",
        "These are your rules for being the millwright, the same in every factory.": "R0105",
        "ask the vault": "R0133",
        "update window": "R0114",
    },
    "agents/trade/charter.md": {
        "A generated file in the order's package:": "R0302",
        "Green first:": "R0323",
        "One you no longer need at all:": "R0333",
        "The repositories in your directory, each with its own `CLAUDE.md`.": "R0289",
        "The repository, its branch and whether its tree should be clean.": "R0316",
        "These are your rules for being a trade, the same in every factory.": "R0283",
    },
    "agents/vault/charter.md": {
        "A factory upgrade": "R0507",
        "A goal's `started:` and `accomplished:`": "R0506",
        "These are your rules for being a vault, the same in every factory.": "R0466",
        "Write for Obsidian:": "R0501",
        "inspector": "R0483",
        "the kit": "R0482",
    },
    "mail/PROTOCOL.md": {
        "Mail between the agents of a factory: one folder per mailbox, one file per letter.": "R0590",
        "Recipient not running:": "R0653",
        "Recipient running, idle or busy:": "R0652",
        "The file is the letter and the record; the poke is the delivery:": "R0651",
        "`issues`": "R0673",
        "that agent.": "R0672",
        "the vault": "R0674",
    },
    "mail/README.md": {
        "Not a letter:": "R0685",
    },
    "method/how-the-factory-works.md": {
        "A trade with an order held": "R0974",
        "How the spec, the board, requirements and tests are written is `method/spec-system.md`. What no "
            "change may break is `method/foundations.md`; how the factory works with the owner, design first and "
            "one letter a day, is `method/working-with-the-owner.md`.":
            "R0947",
        "Tests follow the spec:": "R0954",
        "The shared rules for every agent in every factory.": "R0925",
        "three triggers:": "R0936",
    },
    "method/spec-system.md": {
        "A chore": "R1192",
        "A requirement left out of `replaces:`": "R1161",
        "A requirement that breaks after done,": "R1194",
        "A result is one of": "R1164",
        "Generated files: `method/generated-files.md`.": "R1116",
        "Git is the history:": "R1119",
        "How a factory's vault writes what it is aiming at and how it gets there.": "R1113",
        "States:": "R1176",
        "The commit": "R1165",
        "The conformance record": "R1162",
        "The log": "R1190",
        "The pending list,": "R1154",
        "When the task is done,": "R1160",
        "Where each note lives: `method/vault-layout.md`.": "R1115",
        "Who reads what:": "R1118",
        "`Home.md`": "R1200",
        "`accomplished:`": "R1174",
        "`after`": "R1170",
        "`builds`": "R1183",
        "`component`": "R1184",
        "`holds`": "R1189",
        "`orders`": "R1188",
        "`phase`": "R1172",
        "`rank`": "R1185",
        "`replaces`": "R1191",
        "`setup::`": "R1178",
        "`started:`": "R1173",
        "`state:: built`": "R1130",
        "`state:: pending`": "R1132",
        "`state:: planned`": "R1128",
        "`target`": "R1171",
        "an untagged test": "R1195",
        "drift": "R1196",
        "failure and recovery": "R1126",
        "how it works": "R1123",
        "interfaces": "R1124",
        "operating it": "R1125",
        "or retires": "R1158",
        "purpose": "R1122",
    },
    "method/testing.md": {
        "A copy is a disclosure even when it never reaches git.": "R1222",
        "A corpus that cannot produce them is not evidence they work.": "R1214",
        "A demonstration against real data tests the paths that data happens to take, and the paths worth "
            "guarding are the rare ones:":
            "R1213",
        "A fabricated sample teaches whatever is written against it to expect something that does not occur.": "R1216",
        "A red you can construct is evidence; a red you predict is a guess.": "R1210",
        "A rewritten test": "R1245",
        "A suite that stays green when you remove the thing it is meant to check is not testing it.": "R1212",
        "A task's `replaces:`": "R1231",
        "A total nobody stated is a total nobody can check.": "R1207",
        "What the inspector refuses": "R1234",
    },
    "method/working-with-the-owner.md": {
        "A package": "R1390",
        "A section is ready when:": "R1359",
        "An owner step": "R1409",
        "The mechanics:": "R1402",
        "Still waits:": "R1380",
        "It is written for a design session to read with the owner:": "R1397",
        "Run requests are not mail:": "R1400",
        "When the goal opens,": "R1406",
        "When the goal's tasks are done,": "R1407",
        "`## Operations`": "R1373",
        "`## Survey`": "R1374",
    },
}


def bold(text):
    text = re.sub(r"\n>? ?", " ", text)
    return [re.sub(r"\s+", " ", m).strip() for m in re.findall(r"\*\*(.+?)\*\*", text)]


def flat(rel):
    return " ".join((ROOT / rel).read_text().split())


def not_bold_on_the_page(page, s):
    """A bold-off label's words are on the page (bold marks out) and are not a bold span of it."""
    text = (ROOT / page).read_text()
    return " ".join(s.split()) in " ".join(re.sub(r"\n>? ?", " ", text).replace("**", "").split()) \
        and " ".join(s.split()) not in bold(text)


def removed_by_v19_2(page, sentence):
    """For the earlier releases' "every rule stays" tests: the reason v19.2 replaced a rule of the page, found by the
    rule's text or by a part of it (a test that pins a phrase of a sentence); None if v19.2 did not replace it."""
    gone = REMOVED.get(page, {})
    flat_s = " ".join(sentence.replace("**", "").split())
    import test_v19_3_k9_pages as K9                    # and v19.3 (K9), which lists the rules the review took with it
    import test_v19_3_planner_pages as K10              # and v19.3 (K10), the orchestrator's
    import test_v19_4_inspection as V194               # and v19.4 (K1, K2), the inspector's procedures
    import test_v19_3_review45_third_pages as R3        # and the owner's rulings on the third review of #45
    reworded = next(("reworded (v19.7, %s)" % row for old, (new, row) in REWORDED.get(page, {}).items()
                     if flat_s and flat_s in old and new in bold((ROOT / page).read_text())), None)
    label = next(("label, bold off (v19.7, %s)" % row for s, row in LABEL_OFF.get(page, {}).items()
                  if flat_s and flat_s in s and not_bold_on_the_page(page, s)), None)
    return (gone.get(sentence) or next((why for s, why in gone.items() if flat_s and flat_s in s), None) or reworded
            or label
            or K9.removed_by_k9(page, sentence) or K10.removed_by_k10(page, sentence)
            or V194.removed_by_v19_4(page, sentence) or R3.removed_by_ruling(page, sentence))


# v19.3 (K10): a page that left the kit with its agent type. Its rules went with it or moved to the planner's charter
# (agents/planner/charter.md), which test_agents and test_v19_3_* hold; the CHANGELOG lists them.
RETIRED_PAGES = {"agents/orchestrator/charter.md": "v19.3 (K10): the orchestrator retires; the planner writes the orders"}


def retired(case, page):
    """True for a page that left the kit, after checking it has."""
    if page not in RETIRED_PAGES:
        return False
    case.assertFalse((ROOT / page).exists(), "%s is retired: %s" % (page, RETIRED_PAGES[page]))
    return True


class TheRulesStay(unittest.TestCase):
    def test_every_bold_sentence_survives_or_is_listed(self):
        for page, sentences in BEFORE.items():
            if retired(self, page):
                continue
            now = set(bold((ROOT / page).read_text()))
            for s in sentences:
                with self.subTest(page=page, sentence=s[:60]):
                    if s not in now and not removed_by_v19_2(page, s):     # v19.3 (K9) lists its own
                        self.assertIn(REMOVED.get(page, {}).get(s), WHY, "a rule left the page")

    def test_the_list_names_only_what_left(self):
        for page, gone in REMOVED.items():
            if retired(self, page):
                continue
            now = set(bold((ROOT / page).read_text()))
            for s, why in gone.items():
                with self.subTest(page=page, sentence=s[:60]):
                    self.assertIn(why, WHY)
                    self.assertIn(s, BEFORE[page])
                    self.assertNotIn(s, now)

    def test_a_reworded_rule_is_in_the_fixture_in_its_words_now_and_once(self):
        for page, rules in REWORDED.items():
            now = bold((ROOT / page).read_text())
            for old, (new, row) in rules.items():
                with self.subTest(page=page, row=row, sentence=old[:60]):
                    if page in BEFORE:                  # spec-system.md is in v18.1's fixture only
                        self.assertIn(new, BEFORE[page])
                        self.assertNotIn(old, BEFORE[page])
                    self.assertEqual(now.count(new), 1)
                    self.assertNotIn(old, now)
                    self.assertNotIn(old, REMOVED.get(page, {}))

    def test_a_label_the_table_took_the_bold_off_is_on_the_page_not_bold_and_out_of_the_fixture(self):
        import test_v19_7_step2 as S2
        t = S2.signed_table_read()
        rows = {r["id"]: r for r in t["rows"] if S2.bold_off(r) and r["id"] not in S2.STOPPED}
        for page, labels in LABEL_OFF.items():
            for s, ids in labels.items():
                with self.subTest(page=page, sentence=s[:60]):
                    self.assertTrue(not_bold_on_the_page(page, s))
                    self.assertNotIn(s, BEFORE.get(page, []))
                    for rid in ids.split(","):     # amendment 1: a span a correction reworded, in its words now
                        self.assertEqual((rows[rid]["file"], " ".join(S2.label_span(rows[rid])[2:-2].split())),
                                         (page, " ".join(s.split())))

    def test_each_page_under_its_cap(self):
        for page in BEFORE:
            if retired(self, page):
                continue
            cap = 1500 if page.startswith("agents/") else 2000
            with self.subTest(page=page):
                self.assertLess(len((ROOT / page).read_text().split()), cap)


class TheLoop(unittest.TestCase):
    def test_each_list_working_charter_works_from_its_list_by_the_loop(self):
        for t in LIST_TYPES:
            text = flat("agents/%s/charter.md" % t)
            with self.subTest(type=t):
                self.assertIn("`method/the-loop.md`", text)
                self.assertIn("factory board jobs", text)
                self.assertIn("one order at a time", text)

    def test_none_keeps_a_handoff_note(self):
        for t in LIST_TYPES:
            with self.subTest(type=t):
                self.assertNotIn("method/handoff.md", flat("agents/%s/charter.md" % t))

    def test_the_trade_s_piece_is_two_orders_each_reported_by_the_done_form(self):
        text = flat("agents/trade/charter.md")
        self.assertIn("two orders: tests, then code", text)
        self.assertIn("factory board done", text)
        self.assertNotIn("`Order`, `Stage` and `Commit` lines", text)

    def test_the_planner_writes_orders_from_its_list_and_the_kit_claims_nothing(self):
        text = flat("agents/planner/charter.md")       # v19.3 (K1): the orchestrator's rule, now the planner's
        self.assertIn("factory board jobs", text)
        self.assertIn("factory board add order", text)
        self.assertNotIn("which it marks claimed", text)

    def test_no_page_tells_an_agent_to_write_a_status_in_a_letter(self):
        for page in BEFORE:
            if retired(self, page):
                continue
            text = flat(page)
            with self.subTest(page=page):
                self.assertNotIn("**Stage:**", text)
                self.assertNotIn("**Verdict:** tests accepted", text)


class TheOwnersCommands(unittest.TestCase):
    """The owner's third review of #43, item 2: what no hook can enforce about the owner's identity is said on the
    board's page and under v19.2's "What no hook enforces"."""

    def test_the_board_page_says_an_agent_never_runs_an_owner_s_command_by_any_route(self):
        text = flat("method/board.md")
        self.assertIn("An agent never runs an owner's command, by any route", text)
        self.assertLess(len(text.split()), 2000)
        # item 3: a Claude Code process of any user among the parents refuses, so `sudo -u` alone is no longer past
        rule = text[text.index("An agent never runs an owner's command"):]
        self.assertNotIn("`sudo -u`", rule[:rule.index(" ## ")])

    def test_the_changelog_says_it_under_v19_2(self):
        log = (ROOT / "CHANGELOG.md").read_text()
        v192 = log[log.index("\n## v19.2"):log.index("\n## v19.1")]
        section = v192[v192.index("### What no hook enforces"):]
        section = " ".join(section[:section.index("\n### ", 5)].split())
        self.assertIn("An agent never runs an owner's command, by any route", section)
        for route in ("`setsid`", "`ssh localhost`", "`systemctl --user`"):
            self.assertIn(route, section)
        self.assertIn("`sudo -u` to another user is refused by the parent check", section)


if __name__ == "__main__":
    unittest.main()
