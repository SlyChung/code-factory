#!/usr/bin/env python3
"""v19.3 (K6): a change order is a list of deltas. For each spec section it names (page and block ID): the requirements
added, changed (old and new) and removed, and any prose. It arrives in the vault's mailbox and is an order on the
vault's list at once, not after watch.mail_minutes. `factory spec apply <change-order>` applies it whole or changes
nothing: an "old" that does not match the spec refuses the whole change order with the reason; applied, it is committed
alone in the vault's repository, and the commit's trailers list the requirements that moved (`method/change-orders.md`).
The design tool `propose` writes the same form; a change order may be longer than a letter's cap.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_change_orders.py'
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(KIT, "factory_mcp"), os.path.join(KIT, "hooks", "capcheck")]
import test_v19_1_commands as C  # noqa: E402
import test_v19_2_loop as L  # noqa: E402

W = C.W
FACTORY = C.FACTORY
PAGE_REL = "Specs/The Tick Clock.md"
SENDER = "claude_design"

PAGE = """---
type: spec
tags: [spec]
---

# The Tick Clock

## The store commits each tick
state:: built · tasks:: [[p1-t2-builders]] ^clock-store-commits

The store commits once per tick, batching whatever arrived since the last one.

- When a tick has observations, the store shall make exactly one commit. ^clock-store-commits-r1
  example:: when a tick has three observations, then the store makes one commit holding all three
- When a tick has no observations, the store shall make no commit. ^clock-store-commits-r2
  example:: when a tick passes with nothing observed, then the store's history has no new commit
- The store loses at most one tick on a crash. ^clock-store-commits-r3

> [!pending] [[p1-t5-builders]]
> The store posts a still checkpoint every 30 seconds instead of every minute.

## The bell rings each hour
state:: planned ^clock-bell

The bell rings on the hour.

- When the hour turns, the bell shall ring once. ^clock-bell-r1
  example:: when the clock reads 14:00, then the bell rings once
"""

# The owner's ruling (2026-12-04): a built section's change waits in a pending callout (test_v19_3_review45_third's
# BuiltSection), so the deltas themselves are tested where they apply in place: the same page, its section planned.
PLANNED = PAGE.replace("state:: built · tasks:: [[p1-t2-builders]] ^clock-store-commits", "state:: planned ^clock-store-commits")

R1 = ("- When a tick has observations, the store shall make exactly one commit. ^clock-store-commits-r1\n"
      "  example:: when a tick has three observations, then the store makes one commit holding all three")
R2 = ("- When a tick has no observations, the store shall make no commit. ^clock-store-commits-r2\n"
      "  example:: when a tick passes with nothing observed, then the store's history has no new commit")
R1_NEW = ("- When a tick has observations, the store shall make exactly one commit within a second. "
          "^clock-store-commits-r1\n"
          "  example:: when a tick has three observations, then the store makes one commit within a second")
ADDED = ("- When the store restarts, the store shall read its last commit first. ^clock-store-commits-r4\n"
         "  example:: when the store starts after a stop, then its first read is the last commit")
PROSE_OLD = "The store commits once per tick, batching whatever arrived since the last one."
PROSE_NEW = "The store commits once per tick, batching whatever arrived since the last one, and only then."


def letter(sections, subject="The store commits once a tick", sender=SENDER, intro="Why: the tick is the unit."):
    return ("**From:** %s\n**To:** keeper\n**Date:** 2026-12-03 10:00 +00:00\n**Subject:** %s\n"
            "**Asking for:** a vault update: a change order, applied with factory spec apply\n\n"
            "# Change order\n\n%s\n\n%s\n" % (sender, subject, intro, sections))


def section(block="clock-store-commits", page="The Tick Clock", added=(), changed=(), removed=(), prose=(), new=None):
    out = ["## %s#^%s%s" % (page, block, " (new)" if new else ""), ""]
    if new:
        out += ["### Heading", "", new, ""]
    if added:
        out += ["### Added", ""] + list(added) + [""]
    if changed:
        out += ["### Changed", ""]
        for old, new_item in changed:
            out += ["Old:", "", old, "", "New:", "", new_item, ""]
    if removed:
        out += ["### Removed", ""] + list(removed) + [""]
    if prose:
        out += ["### Prose", ""]
        for old, new_text in prose:
            if old is not None:
                out += ["Old:", "", old, ""]
            out += ["New:", "", new_text, ""]
    return "\n".join(out)


def CO():
    import changeorder
    return changeorder


class ChangeOrders(C.Board):
    PAGE = PAGE

    def setUp(self):
        super().setUp()
        path = os.path.join(self.vault, PAGE_REL)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as h:
            h.write(self.PAGE)
        self.git("add", PAGE_REL)
        self.git("commit", "-q", "-m", "the spec page")
        os.makedirs(os.path.join(self.root, "mail", SENDER, "handled"), exist_ok=True)

    def git(self, *args):
        return subprocess.run(["git", "-C", self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
                              + list(args), capture_output=True, text=True)

    def head(self):
        return self.git("rev-parse", "HEAD").stdout.strip()

    def page(self):
        with open(os.path.join(self.vault, PAGE_REL), encoding="utf-8") as h:
            return h.read()

    def file(self, text, name="2026-12-03-claude_design-the-store-commits.md"):
        path = os.path.join(self.root, "mail", "keeper", name)
        with open(path, "w", encoding="utf-8") as h:
            h.write(text)
        return "keeper/" + name

    def apply(self, text, **kw):
        return CO().apply(self.config(), self.file(text), now=W.NOW, **kw)

    def run_spec(self, *args, where="vault", session=True):
        env = dict(os.environ, FACTORY_TOML=self.toml)
        env.pop("CLAUDECODE", None)
        env.pop("CLAUDE_PROJECT_DIR", None)
        if session:
            env["CLAUDECODE"] = "1"
        return subprocess.run([sys.executable, FACTORY, "spec"] + list(args), capture_output=True, text=True, env=env,
                              cwd=os.path.join(self.root, where))


class EachDelta(ChangeOrders):
    PAGE = PLANNED                     # the ruling of 2026-12-04: deltas apply in place to a planned section

    def test_a_requirement_added_goes_after_the_section_s_last_one(self):
        got = self.apply(letter(section(added=[ADDED])))
        text = self.page()
        self.assertIn(ADDED + "\n", text)
        self.assertLess(text.index("^clock-store-commits-r3"), text.index("^clock-store-commits-r4"))
        self.assertLess(text.index("^clock-store-commits-r4"), text.index("> [!pending]"))
        self.assertEqual(got["added"], ["clock-store-commits-r4"])

    def test_an_added_requirement_with_no_id_takes_the_next_number(self):
        got = self.apply(letter(section(added=[ADDED.replace(" ^clock-store-commits-r4", "")])))
        self.assertEqual(got["added"], ["clock-store-commits-r4"])
        self.assertIn("read its last commit first. ^clock-store-commits-r4\n", self.page())

    def test_a_requirement_changed_old_for_new(self):
        got = self.apply(letter(section(changed=[(R1, R1_NEW)])))
        self.assertIn(R1_NEW, self.page())
        self.assertNotIn(R1, self.page())
        self.assertEqual(got["changed"], ["clock-store-commits-r1"])

    def test_a_requirement_removed(self):
        got = self.apply(letter(section(removed=[R2])))
        self.assertNotIn("^clock-store-commits-r2", self.page())
        self.assertIn("^clock-store-commits-r1", self.page())
        self.assertEqual(got["removed"], ["clock-store-commits-r2"])

    def test_prose_changed_and_added(self):
        got = self.apply(letter(section(prose=[(PROSE_OLD, PROSE_NEW), (None, "A tick is one minute.")])))
        text = self.page()
        self.assertIn(PROSE_NEW, text)
        self.assertNotIn(PROSE_OLD + "\n", text)
        self.assertIn("A tick is one minute.", text)
        self.assertLess(text.index("A tick is one minute."), text.index("^clock-store-commits-r1"))
        self.assertEqual(got["moved"], [], "prose moves no requirement")
        self.assertEqual(got["sections"], ["clock-store-commits"])

    def test_a_new_section(self):
        got = self.apply(letter(section(block="clock-chime", new="The chime marks the half hour",
                                        prose=[(None, "A chime sounds at half past.")],
                                        added=["- When the half hour turns, the chime shall sound once.\n"
                                               "  example:: when the clock reads 14:30, then the chime sounds once"])))
        text = self.page()
        self.assertIn("## The chime marks the half hour\nstate:: planned ^clock-chime\n", text)
        self.assertIn("the chime shall sound once. ^clock-chime-r1", text)
        self.assertEqual(got["added"], ["clock-chime-r1"])

    def test_committed_alone_with_the_list_in_its_trailers(self):
        with open(os.path.join(self.vault, "Glossary.md"), "w") as h:
            h.write("an edit in progress\n")
        self.git("add", "Glossary.md")
        before = self.head()
        got = self.apply(letter(section(added=[ADDED], removed=[R2])))
        self.assertNotEqual(self.head(), before)
        self.assertEqual(got["commit"], self.head())
        names = self.git("show", "--name-only", "--format=", "HEAD").stdout.split("\n")
        self.assertEqual([n for n in names if n], [PAGE_REL], "the spec page alone")
        body = self.git("log", "-1", "--format=%B").stdout
        self.assertIn("Added: clock-store-commits-r4", body)
        self.assertIn("Removed: clock-store-commits-r2", body)
        self.assertIn("Change-order: keeper/2026-12-03-claude_design-the-store-commits.md", body)
        self.assertEqual(self.git("diff", "--cached", "--name-only").stdout.split(), ["Glossary.md"],
                         "what was staged before stays staged")


class Whole(ChangeOrders):
    def test_an_old_that_does_not_match_refuses_the_whole_change_order(self):
        before, text = self.head(), self.page()
        wrong = R1.replace("exactly one commit", "one commit")
        with self.assertRaises(CO().Refused) as got:
            self.apply(letter(section(added=[ADDED], changed=[(wrong, R1_NEW)], removed=[R2])))
        why = str(got.exception)
        self.assertIn("clock-store-commits-r1", why)
        self.assertIn("nothing in the spec changed", why)
        self.assertIn("exactly one commit", why, "the refusal shows what the spec holds")
        self.assertEqual((self.head(), self.page()), (before, text), "nothing applied, nothing committed")

    def test_a_removed_requirement_that_differs_or_a_missing_section_refuses_it_whole(self):
        before, text = self.head(), self.page()
        for body in (section(removed=[R2.replace("no commit", "nothing")]),
                     section(block="clock-nowhere", added=[ADDED.replace(" ^clock-store-commits-r4", "")]),
                     section(prose=[("A sentence the section does not hold.", "Anything.")]),
                     section(page="No Such Page", block="clock-bell", added=[ADDED.replace(" ^clock-store-commits-r4", "")])):
            with self.subTest(body=body.splitlines()[0]):
                with self.assertRaises(CO().Refused):
                    self.apply(letter(section(added=[ADDED]) + "\n" + body))
                self.assertEqual((self.head(), self.page()), (before, text))

    def test_a_page_with_an_edit_not_committed_is_refused(self):
        with open(os.path.join(self.vault, PAGE_REL), "a") as h:
            h.write("\nAn edit not committed.\n")
        with self.assertRaises(CO().Refused) as got:
            self.apply(letter(section(added=[ADDED])))
        self.assertIn("not committed", str(got.exception))

    def test_the_refusal_is_a_reply_the_vault_can_forward(self):
        r = self.run_spec("apply", self.file(letter(section(removed=[R2.replace("no commit", "nothing")]))))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("2026-12-03-claude_design-the-store-commits.md", r.stderr)
        self.assertIn("send it again", r.stderr)


class Moved(ChangeOrders):
    def test_the_list_names_exactly_the_requirements_that_moved(self):
        got = self.apply(letter(section(added=[ADDED], changed=[(R1, R1_NEW)], removed=[R2],
                                        prose=[(PROSE_OLD, PROSE_NEW)])))
        self.assertEqual(got["moved"], ["clock-store-commits-r1", "clock-store-commits-r2", "clock-store-commits-r4"])
        read = CO().moved(self.vault, "HEAD")
        self.assertEqual(read["moved"], got["moved"])
        self.assertEqual((read["added"], read["changed"], read["removed"]),
                         (["clock-store-commits-r4"], ["clock-store-commits-r1"], ["clock-store-commits-r2"]))
        self.assertNotIn("clock-store-commits-r3", read["moved"])
        self.assertNotIn("clock-bell-r1", read["moved"])

    def test_a_commit_that_is_no_change_order_carries_no_list(self):
        self.assertIsNone(CO().moved(self.vault, "HEAD"))


class TheCommand(ChangeOrders):
    PAGE = PLANNED                     # the ruling of 2026-12-04: deltas apply in place to a planned section

    def test_the_vault_runs_it_in_its_session(self):
        r = self.run_spec("apply", self.file(letter(section(added=[ADDED]))))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("moved: clock-store-commits-r4", r.stdout)
        self.assertIn("^clock-store-commits-r4", self.page())

    def test_a_trade_may_not(self):
        r = self.run_spec("apply", self.file(letter(section(added=[ADDED]))), where="builders")
        self.assertEqual(r.returncode, 2)
        self.assertIn("vault", r.stderr)
        self.assertNotIn("^clock-store-commits-r4", self.page())

    def test_the_owner_may_and_a_dry_run_changes_nothing(self):
        name = self.file(letter(section(added=[ADDED])))
        before = self.head()
        r = self.run_spec("apply", name, "--dry-run", where=".", session=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("clock-store-commits-r4", r.stdout)
        self.assertEqual(self.head(), before)
        r = self.run_spec("apply", name, where=".", session=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotEqual(self.head(), before)

    def test_a_file_outside_the_mail_folder_is_refused(self):
        path = os.path.join(self.root, "elsewhere.md")
        with open(path, "w") as h:
            h.write(letter(section(added=[ADDED])))
        r = self.run_spec("apply", path)
        self.assertEqual(r.returncode, 2)
        self.assertIn("mail folder", r.stderr)


class Propose(ChangeOrders):
    def test_propose_takes_the_same_form_and_the_vault_applies_it(self):
        import design_tools as D
        sent = D.propose(self.config(), SENDER, "The store reads first", "Why: a restart must not lose a tick.", [],
                         sections=[{"page": "The Tick Clock", "block": "clock-store-commits", "added": [ADDED],
                                    "changed": [{"old": R1, "new": R1_NEW}], "removed": [R2]}])
        with open(os.path.join(self.root, "mail", sent["file"])) as h:
            text = h.read()
        self.assertTrue(CO().is_change_order(text))
        got = CO().apply(self.config(), sent["file"], now=W.NOW)
        self.assertEqual(got["moved"], ["clock-store-commits-r1", "clock-store-commits-r2", "clock-store-commits-r4"])

    def test_a_whole_spec_page_is_refused_and_points_at_the_form(self):
        import design_tools as D
        with self.assertRaises(D.Refused) as got:
            D.propose(self.config(), SENDER, "Bell", "x", [{"page": PAGE_REL, "text": "The bell rings."}])
        self.assertIn("change order", str(got.exception))

    def test_a_malformed_change_order_is_refused_before_anything_is_filed(self):
        import design_tools as D
        box = os.path.join(self.root, "mail", "keeper")
        before = sorted(os.listdir(box))
        with self.assertRaises(D.Refused):
            D.propose(self.config(), SENDER, "Nothing", "x", [], sections=[{"page": "The Tick Clock"}])
        self.assertEqual(sorted(os.listdir(box)), before)


class LongerThanALetter(ChangeOrders):
    def test_capcheck_lets_a_change_order_past_the_letter_cap(self):
        many = "\n".join(ADDED.replace("-r4", "-r%d" % n) for n in range(4, 40))
        self.file(letter(section(added=[many])), name="2026-12-03-claude_design-long-change.md")
        self.file("**From:** claude_design\n**To:** keeper\n**Subject:** long\n**Asking for:** a reply\n\n" +
                  "word " * 600, name="2026-12-03-claude_design-long-letter.md")
        r = subprocess.run([sys.executable, os.path.join(KIT, "hooks", "capcheck", "capcheck.py"), "--letters",
                            "--config", self.toml], capture_output=True, text=True)
        self.assertIn("long-letter.md", r.stdout)
        self.assertNotIn("long-change.md", r.stdout)


class AtOnce(L.Loop):
    """A change order in the vault's mailbox is an order on its list at the first pass; another letter waits."""

    def put(self, name, text):
        path = os.path.join(self.root, "mail", "keeper", name)
        with open(path, "w") as h:
            h.write(text)
        os.utime(path, (L.NOW, L.NOW))

    def test_a_change_order_is_an_order_at_once(self):
        self.run_pass(L.NOW - 3600)
        self.put("2026-12-03-claude_design-the-store.md", letter(section(added=[ADDED])))
        self.put("2026-12-03-claude_design-a-question.md",
                 "**From:** claude_design\n**To:** keeper\n**Asking for:** a reply: which clock?\n\nWhich?\n")
        self.run_pass(L.NOW)
        orders = [o for o in self.board.load(self.vault).orders.values()
                  if o.get("agent") == "keeper" and o.get("kind") == "mail"]
        self.assertEqual([(o["letter"], o.get("change")) for o in orders],
                         [("keeper/2026-12-03-claude_design-the-store.md", True)])

    def test_one_already_filed_is_never_replayed(self):
        """The brief's first run: a change order in handled/ makes no order (a check, green on arrival)."""
        os.makedirs(os.path.join(self.root, "mail", "keeper", "handled"), exist_ok=True)
        self.put("handled/2026-12-01-claude_design-the-store.md", letter(section(added=[ADDED])))
        self.run_pass(L.NOW - 3600)
        self.run_pass(L.NOW)
        self.assertEqual([o for o in self.board.load(self.vault).orders.values() if o.get("agent") == "keeper"], [])


if __name__ == "__main__":
    unittest.main()
