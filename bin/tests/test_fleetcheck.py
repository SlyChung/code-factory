#!/usr/bin/env python3
"""Tests for `factory check vault` (bin/fleetcheck.py, v12): a vault checked against method/spec-system.md.

Every case copies the toy vault (bin/tests/vaults/toy/) and its mail folder (vaults/toy-mail/) into a throwaway
factory. The toy vault passes; each broken fixture is the toy vault with one thing wrong, and the check must name it:
the note's path, the line, the rule. Nothing outside the throwaway factory is read.

    python3 -m unittest discover -s bin/tests -p 'test_fleetcheck.py'
"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
TOY = os.path.join(HERE, "vaults", "toy")
TOY_MAIL = os.path.join(HERE, "vaults", "toy-mail")
sys.path[:0] = [BIN, os.path.join(KIT, "hooks")]

CONFIG = """[project]
name = "Toyworks"
root = "{root}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[agents.builders]
type = "trade"
{extra}"""


class Vault(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="fleet-check-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "toyworks")
        self.vault = os.path.join(self.root, "vault")
        shutil.copytree(TOY, self.vault)
        shutil.copytree(TOY_MAIL, os.path.join(self.root, "mail"))
        self.toml = os.path.join(self.root, "factory.toml")
        self.settings()

    def settings(self, extra=""):
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root, extra=extra))

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def P(self, rel):
        return os.path.join(self.vault, rel)

    def write(self, rel, text):
        os.makedirs(os.path.dirname(self.P(rel)), exist_ok=True)
        with open(self.P(rel), "w") as h:
            h.write(text)

    def edit(self, rel, old, new):
        with open(self.P(rel)) as h:
            text = h.read()
        self.assertEqual(text.count(old), 1, "the fixture edit %r must match once in %s" % (old, rel))
        self.write(rel, text.replace(old, new))

    def failures(self, *paths):
        import fleetcheck
        return fleetcheck.check_vault(self.config(), list(paths) or None)

    def assertFails(self, rule, path, line=None, found=None, paths=()):
        got = self.failures(*paths)
        hits = [f for f in got if f["rule"] == rule and f["path"] == path and (line is None or f["line"] == line)]
        self.assertTrue(hits, "expected %s at %s:%s, got %r" % (rule, path, line, got))
        if found is not None:
            self.assertTrue(any(found in f["found"] for f in hits), hits)
        return got


class TheToyVault(Vault):
    def test_the_toy_vault_passes(self):
        self.assertEqual(self.failures(), [])


class Layout(Vault):
    def test_a_missing_page_or_folder(self):
        os.remove(self.P("Glossary.md"))
        shutil.rmtree(self.P("Questions"))
        got = self.assertFails("layout.missing", "Glossary.md")
        self.assertTrue(any(f["rule"] == "layout.missing" and f["path"] == "Questions/" for f in got), got)

    def test_nothing_else_at_the_top(self):
        self.write("Notes.md", "---\ntype: note\ntags: [note]\n---\n\n# Notes\n")
        os.makedirs(self.P("99 Archive"))
        got = self.assertFails("layout.unknown", "Notes.md")
        self.assertTrue(any(f["rule"] == "layout.unknown" and f["path"] == "99 Archive/" for f in got), got)

    def test_the_agent_s_own_files_and_the_allowed_extras_pass(self):
        for name in (".obsidian", ".git", ".claude"):
            os.makedirs(self.P(name))
        self.write(".gitignore", "Conformance/\n")
        self.assertEqual(self.failures(), [])

    def test_a_numbered_or_audience_folder_in_specs_or_questions(self):
        self.write("Specs/02 Specs/Old.md", "---\ntype: spec\ntags: [spec]\n---\n\n# Old\n")
        self.write("Questions/shared/Q.md", "---\ntype: question\ntags: [question]\n---\n\n# Q\n")
        got = self.assertFails("layout.folder", "Specs/02 Specs/")
        self.assertTrue(any(f["rule"] == "layout.folder" and f["path"] == "Questions/shared/" for f in got), got)


class SpecPages(Vault):
    SPEC = "Specs/The Tick Clock.md"

    def test_type_and_tags(self):
        self.edit(self.SPEC, "tags: [spec]\n", "")
        self.assertFails("spec.property", self.SPEC, 1, "tags")

    def test_no_status_version_or_source(self):
        self.edit(self.SPEC, "tags: [spec]\n", "tags: [spec]\nversion: 3\n")
        self.assertFails("spec.retired-key", self.SPEC, 4, "version")

    def test_every_section_has_a_state_line_directly_under_it(self):
        self.edit(self.SPEC, "## Purpose\nstate:: built", "## Purpose\n\nstate:: built")
        self.assertFails("spec.state-line", self.SPEC, 8)

    def test_a_state_line_ends_in_a_block_id(self):
        self.edit(self.SPEC, "state:: built · tasks:: [[p1-t1-builders]] ^clock-purpose", "state:: built · tasks:: [[p1-t1-builders]]")
        self.assertFails("spec.state-line", self.SPEC, 9)

    def test_a_state_is_planned_built_or_pending(self):
        self.edit(self.SPEC, "state:: built · tasks:: [[p1-t1-builders]]", "state:: drafted · tasks:: [[p1-t1-builders]]")
        self.assertFails("spec.state-line", self.SPEC, 9)

    def test_block_ids_are_unique_across_the_vault(self):
        self.edit("Glossary.md", "^glossary-tick", "^clock-purpose")
        got = self.failures()
        self.assertTrue(any(f["rule"] == "block.duplicate" and f["path"] in ("Glossary.md", self.SPEC) for f in got), got)

    def test_a_pending_section_names_its_task_in_a_callout(self):
        self.edit(self.SPEC, "> [!pending] [[p1-t5-builders]]\n> The store posts", "> The store posts")
        self.assertFails("spec.pending", self.SPEC, 14)

    def test_a_pending_callout_names_a_task_that_exists(self):
        self.edit(self.SPEC, "> [!pending] [[p1-t5-builders]]", "> [!pending] [[p1-t99-builders]]")
        self.assertFails("spec.pending", self.SPEC, 19, "p1-t99-builders")

    def test_a_planned_or_built_section_has_no_pending_callout(self):
        self.edit(self.SPEC, "^clock-ledger-posts\n", "^clock-ledger-posts\n\n> [!pending] [[p1-t5-builders]]\n> More.\n")
        self.assertFails("spec.pending", self.SPEC, 25)

    def test_a_built_section_s_tasks_exist_and_are_done(self):
        self.edit("Board/Tasks/p1-t1-builders.md", "state: done", "state: claimed")
        self.assertFails("spec.built", self.SPEC, 9, "p1-t1-builders")

    def test_a_built_section_names_a_task(self):
        self.edit(self.SPEC, "state:: built · tasks:: [[p1-t1-builders]] ^clock-purpose", "state:: built ^clock-purpose")
        self.assertFails("spec.built", self.SPEC, 9)

    def test_a_pending_section_s_own_tasks_are_done_too(self):
        # a pending section is a built one with a change on the way (spec-system.md)
        self.edit("Board/Tasks/p1-t2-builders.md", "state: done", "state: proposed done")
        self.assertFails("spec.built", self.SPEC, 14, "p1-t2-builders")


class BoardNotes(Vault):
    T2 = "Board/Tasks/p1-t2-builders.md"

    def test_a_note_the_monitor_cannot_read_is_named_with_the_monitor_s_reason(self):
        self.edit(self.T2, "rank: 2", "rank: second")
        self.assertFails("board.malformed", self.T2, found="rank is not a number")

    def test_a_goal_s_phase_is_a_number_and_may_take_a_letter(self):
        # v14.2, K2: the optional phase: the Roadmap shows, PHASE <n>
        g1 = "Board/Goals/p1-clock1.md"
        for good in ("1", "2b", "8b", "12", "0"):
            with self.subTest(good=good):
                self.write(g1, self.original(g1).replace("state: accomplished", "phase: %s\nstate: accomplished" % good))
                self.assertEqual(self.failures(), [])
        for bad in ("one", "-1", "1/2", "2.5", ".5", "1.", "1,5", "2bb", "b2", "1000"):
            with self.subTest(bad=bad):
                self.write(g1, self.original(g1).replace("state: accomplished", "phase: %s\nstate: accomplished" % bad))
                self.assertFails("board.malformed", g1, found="phase is not a number")

    def original(self, rel):
        with open(os.path.join(TOY, rel)) as h:
            return h.read()

    def test_a_requirement_id_is_the_task_s_plus_r_n(self):
        self.edit(self.T2, "^t2-r2", "^t3-r2")
        self.assertFails("board.requirement", self.T2, 20, "t3-r2")

    def test_a_requirement_is_one_sentence(self):
        self.edit(self.T2, "no observations. ^t2-r2", "no observations. It logs the skip. ^t2-r2")
        self.assertFails("board.requirement", self.T2, 20)

    def test_every_requirement_line_has_an_id(self):
        self.edit(self.T2, "no observations. ^t2-r2", "no observations.")
        self.assertFails("board.requirement", self.T2, 20)

    def test_builds_resolve_to_a_section(self):
        self.edit(self.T2, "#^clock-store-commits", "#^clock-store-commit")
        self.assertFails("board.builds", self.T2, 5, "clock-store-commit")

    def test_a_chore_has_no_builds(self):
        self.edit("Board/Tasks/p1-t4-builders.md", "component: store", 'builds: ["[[The Tick Clock#^clock-purpose]]"]\ncomponent: store')
        self.assertFails("board.builds", "Board/Tasks/p1-t4-builders.md", 5)

    def test_a_task_has_builds(self):
        self.edit("Board/Tasks/p1-t3-builders.md",
                  'builds: ["[[The Tick Clock#^clock-ledger-posts]]", "[[Store to Ledger#^iface-hand-off]]"]\n', "")
        self.assertFails("board.builds", "Board/Tasks/p1-t3-builders.md", 1)

    def test_goal_waits_for_and_replaces_resolve(self):
        self.edit(self.T2, 'waits_for: ["[[p1-t1-builders]]"]', 'waits_for: ["[[p1-t50-builders]]"]')
        self.edit("Board/Tasks/p1-t5-builders.md", "replaces: [t2-r1]", "replaces: [t2-r9]")
        self.assertFails("board.resolve", self.T2, 7, "p1-t50-builders")
        self.assertFails("board.resolve", "Board/Tasks/p1-t5-builders.md", 11, "t2-r9")

    def test_a_task_whose_goal_is_not_on_the_board(self):
        self.edit(self.T2, 'goal: "[[p1-clock1]]"', 'goal: "[[p1-clock9]]"')
        self.assertFails("board.resolve", self.T2, 4, "p1-clock9")

    def test_no_after_loop(self):
        self.edit("Board/Goals/p1-clock1.md", "after: []", 'after: ["[[p1-clock2]]"]')
        got = self.failures()
        self.assertTrue(any(f["rule"] == "board.after-loop" for f in got), got)

    def test_two_goals_working_or_ready_for_review_pass(self):
        # v19.3 (K9): board.current retired; the kit opens every goal that is planned, two in a phase among them
        self.edit("Board/Goals/p1-clock1.md", "state: accomplished", "state: ready for review")
        self.assertEqual([f for f in self.failures() if f["rule"] == "board.current"], [])


class VaultChecks(Vault):
    """v12, K4: a vault chore's requirement names the check, `check:: vault · <path> ...`, in place of a test."""
    T6 = "Board/Tasks/p1-t6-builders.md"

    def test_the_paths_a_check_names_are_notes_of_the_vault(self):
        self.edit(self.T6, "check:: vault · Specs/The Tick Clock.md\n- Both", "check:: vault · Specs/The Tock Clock.md\n- Both")
        self.assertFails("board.check", self.T6, 18, "The Tock Clock")

    def test_a_check_of_another_kind_is_malformed(self):
        self.edit(self.T6, "check:: vault · Specs/The Tick Clock.md\n- Both", "check:: lint · Specs/The Tick Clock.md\n- Both")
        self.assertFails("board.malformed", self.T6, found="check::")

    def test_a_bare_check_is_the_whole_vault(self):
        # v13, the review of #4, item 5: it was malformed in v12; the command with no path checks the whole vault
        self.edit("Board/Goals/p1-clock2.md", "within one tick. ^p1-clock2-r1\n",
                  "within one tick. ^p1-clock2-r1\n- The whole vault passes the vault check. ^p1-clock2-r2\n  check:: vault\n")
        self.assertEqual(self.failures(), [], "the goal reads, and the toy vault passes")
        import fleetcheck
        self.assertEqual(fleetcheck.prove(self.config(), []), [], "proven: nothing failed")
        self.edit("Home.md", "[[Glossary]]", "[[Glosary]]")
        self.assertTrue(any(f["rule"] == "link.unresolved" for f in fleetcheck.prove(self.config(), [])))
        self.assertEqual(fleetcheck.prove(self.config(), ["Glossary.md"]), [], "with paths, those notes only")


class DecisionsAndQuestions(Vault):
    def test_a_decision_is_named_d_n_title(self):
        os.rename(self.P("Decisions/D-0001 Ticks Are UTC.md"), self.P("Decisions/Ticks Are UTC.md"))
        self.edit("Rules.md", "[[D-0001 Ticks Are UTC]]", "[[Ticks Are UTC]]")
        self.edit("Specs/The Tick Clock.md", "[[D-0001 Ticks Are UTC]]", "[[Ticks Are UTC]]")
        self.assertFails("decision.name", "Decisions/Ticks Are UTC.md")

    def test_a_decision_s_number_has_four_digits(self):
        # the review of #3: spec-system.md shows D-0042; four digits keep Decisions/ in order
        os.rename(self.P("Decisions/D-0001 Ticks Are UTC.md"), self.P("Decisions/D-1 Ticks Are UTC.md"))
        self.edit("Rules.md", "[[D-0001 Ticks Are UTC]]", "[[D-1 Ticks Are UTC]]")
        self.edit("Specs/The Tick Clock.md", "[[D-0001 Ticks Are UTC]]", "[[D-1 Ticks Are UTC]]")
        self.assertFails("decision.name", "Decisions/D-1 Ticks Are UTC.md")

    def test_a_decision_has_type_decision(self):
        self.edit("Decisions/D-0001 Ticks Are UTC.md", "type: decision", "type: note")
        self.assertFails("decision.type", "Decisions/D-0001 Ticks Are UTC.md", 2)

    def test_a_question_has_type_question(self):
        self.edit("Questions/How Far May the Ledger Lag.md", "type: question", "type: note")
        self.assertFails("question.type", "Questions/How Far May the Ledger Lag.md", 2)


class Links(Vault):
    def test_a_link_to_no_note(self):
        self.edit("Home.md", "[[Glossary]]", "[[Glosary]]")
        self.assertFails("link.unresolved", "Home.md", 12, "Glosary")

    def test_a_link_to_no_block_on_the_note(self):
        self.edit("Decisions/D-0001 Ticks Are UTC.md", "#^clock-store-commits", "#^clock-store-commitz")
        self.assertFails("link.unresolved", "Decisions/D-0001 Ticks Are UTC.md", 10, "clock-store-commitz")

    def test_a_link_to_a_heading_not_a_block(self):
        self.edit("Decisions/D-0001 Ticks Are UTC.md", "#^clock-store-commits", "#The store commits each tick")
        self.assertFails("link.heading", "Decisions/D-0001 Ticks Are UTC.md", 10)

    def test_a_link_into_design_from_outside_it(self):
        self.edit("Home.md", "[[Glossary]]", "[[Glossary]] · [[A Second Clock]]")
        self.assertFails("link.design", "Home.md", 12, "A Second Clock")

    def test_a_title_that_names_two_notes(self):
        self.write("Design/Glossary.md", "---\ntype: design\ntags: [design]\n---\n\n# Glossary, again\n")
        self.assertFails("link.ambiguous", "Home.md", 12, "Glossary")

    def test_a_link_in_code_is_not_a_link(self):
        self.edit("Glossary.md", "one beat of the clock.", "one beat of the clock, as `[[Nowhere]]` would say.")
        self.assertEqual(self.failures(), [])

    def test_a_hold_resolves_to_a_file_in_the_mail_folder_by_name(self):
        self.edit("Board/Tasks/p1-t5-builders.md", "wo9-checkpoint-interval]]", "wo9-checkpoint-intervals]]")
        self.assertFails("link.hold", "Board/Tasks/p1-t5-builders.md", 12, "checkpoint-intervals")

    def test_a_hold_whose_file_is_handled_is_stale(self):
        name = "2026-10-30-store-wo9-checkpoint-interval.md"
        mail = os.path.join(self.root, "mail", "owner")
        os.rename(os.path.join(mail, name), os.path.join(mail, "handled", name))
        self.assertFails("link.hold", "Board/Tasks/p1-t5-builders.md", 12, "handled")

    def test_a_hold_on_a_request_being_run_resolves(self):
        # the review of #4: a request is claimed into the queue's running/ while it runs
        name = "2026-10-30-store-t5-job-9-run-the-crash-test"
        os.makedirs(os.path.join(self.root, "mail", "runs", "running"))
        with open(os.path.join(self.root, "mail", "runs", "running", name + ".md"), "w") as h:
            h.write("an invented request\n")
        self.edit("Board/Tasks/p1-t5-builders.md", "checkpoint-interval]]\"]", "checkpoint-interval]]\", \"[[%s]]\"]" % name)
        self.assertEqual(self.failures(), [])

    def test_a_hold_on_a_run_request_resolves_in_the_queue(self):
        name = "2026-10-30-store-t5-job-9-run-the-crash-test"
        with open(os.path.join(self.root, "mail", "runs", name + ".md"), "w") as h:
            h.write("an invented request\n")
        self.edit("Board/Tasks/p1-t5-builders.md", "checkpoint-interval]]\"]", "checkpoint-interval]]\", \"[[%s]]\"]" % name)
        self.assertEqual(self.failures(), [])


class Caps(Vault):
    def test_capcheck_s_caps_are_part_of_the_check(self):
        self.settings('\n[caps]\nlive_page = 20\n')
        self.assertFails("cap", "Specs/The Tick Clock.md")


class Paths(Vault):
    def test_with_paths_only_those_notes_are_reported(self):
        self.edit("Home.md", "[[Glossary]]", "[[Glosary]]")
        self.edit("Board/Tasks/p1-t2-builders.md", "rank: 2", "rank: second")
        got = self.failures("Home.md")
        self.assertEqual(sorted({f["path"] for f in got}), ["Home.md"], got)
        self.assertEqual(self.failures("Glossary.md"), [])

    def test_a_named_note_that_does_not_exist_fails(self):
        self.assertFails("note.missing", "Specs/The Tock Clock.md", paths=("Specs/The Tock Clock.md",))


class Unreadable(Vault):
    """The review of #3: a FIFO in the vault hung the check in capcheck's words(), and capcheck followed a note linked
    out of the vault. Each is named, and the check returns at once."""

    def test_a_fifo_is_named_and_the_check_returns(self):
        import subprocess
        os.mkfifo(self.P("Questions/Hang.md"))
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = %r\nimport factory_config, fleetcheck\n"
                            "fs = fleetcheck.check_vault(factory_config.load(%r))\n"
                            "print(sorted({(f['path'], f['rule']) for f in fs}))" % ([BIN, os.path.join(KIT, "hooks")], self.toml)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("('Questions/Hang.md', 'note.unreadable')", r.stdout)
        self.assertIn("('Questions/Hang.md', 'cap')", r.stdout)

    def test_a_note_linked_out_of_the_vault_is_named_and_not_followed(self):
        outside = os.path.join(self.tmp, "outside.md")
        with open(outside, "w") as h:
            h.write("secret " * 5000)
        os.symlink(outside, self.P("Questions/Linked.md"))
        got = self.failures()
        self.assertTrue(any(f["path"] == "Questions/Linked.md" and f["rule"] == "note.unreadable" for f in got), got)
        self.assertTrue(any(f["path"] == "Questions/Linked.md" and f["rule"] == "cap" for f in got), got)
        self.assertFalse(any("secret" in f["found"] or "5000" in f["found"] for f in got), got)


class TheCommand(Vault):
    """`factory check vault` as the owner, the vault and the inspector run it: a process, as the owner would."""

    def factory(self, *args, cwd=None, toml=True):
        import subprocess
        env = {k: v for k, v in os.environ.items() if k not in ("FACTORY_TOML", "CLAUDECODE")}
        env["HOME"] = os.path.join(self.tmp, "home")
        os.makedirs(env["HOME"], exist_ok=True)
        if toml:
            env["FACTORY_TOML"] = self.toml if toml is True else toml
        r = subprocess.run([os.path.join(BIN, "factory")] + list(args), capture_output=True, text=True, env=env,
                           cwd=cwd or self.root, timeout=120)
        return r.returncode, r.stdout, r.stderr

    def snapshot(self):
        out = {}
        for top, dirs, files in os.walk(self.tmp):
            for name in dirs + files:
                path = os.path.join(top, name)
                st = os.lstat(path)
                out[path] = (st.st_mtime_ns, st.st_size)
        return out

    def test_a_vault_that_passes_exits_0(self):
        code, out, err = self.factory("check", "vault")
        self.assertEqual(code, 0, out + err)
        self.assertIn("the vault passes", out)

    def test_each_failure_is_one_line_and_the_exit_is_1(self):
        self.edit("Home.md", "[[Glossary]]", "[[Glosary]]")
        code, out, err = self.factory("check", "vault")
        self.assertEqual(code, 1, out + err)
        self.assertIn("Home.md:12: link.unresolved: [[Glosary]]: no note of that title\n", out)
        self.assertIn("1 failure", out)

    def test_json(self):
        import json
        self.edit("Home.md", "[[Glossary]]", "[[Glosary]]")
        code, out, err = self.factory("check", "vault", "--json")
        self.assertEqual(code, 1, err)
        doc = json.loads(out)
        self.assertEqual(doc["ok"], False)
        self.assertEqual(doc["failures"], [{"path": "Home.md", "line": 12, "rule": "link.unresolved",
                                            "found": "[[Glosary]]: no note of that title"}])
        code, out, err = self.factory("check", "vault", "--json", "Glossary.md")
        self.assertEqual((code, json.loads(out)["ok"], json.loads(out)["paths"]), (0, True, ["Glossary.md"]))

    def test_a_path_is_the_vault_s_wherever_it_is_run(self):
        self.edit("Home.md", "[[Glossary]]", "[[Glosary]]")
        for cwd in (self.root, self.P("Specs"), self.tmp):
            with self.subTest(cwd=cwd):
                code, out, err = self.factory("check", "vault", "Home.md", cwd=cwd)
                self.assertEqual(code, 1, out + err)
                self.assertIn("Home.md:12: link.unresolved", out)

    def test_found_from_the_folder_it_is_run_in(self):
        code, out, err = self.factory("check", "vault", cwd=self.P("Specs"), toml=False)
        self.assertEqual(code, 0, out + err)

    def test_a_path_outside_the_vault_is_refused_with_exit_2(self):
        for path in ("../mail/owner", "/etc/passwd", os.path.join(self.root, "factory.toml")):
            with self.subTest(path=path):
                code, out, err = self.factory("check", "vault", path)
                self.assertEqual(code, 2, out + err)
                self.assertIn("outside the vault", err)

    def test_unreadable_settings_exit_2(self):
        bad = os.path.join(self.tmp, "bad.toml")
        with open(bad, "w") as h:
            h.write("[project\n")
        code, out, err = self.factory("check", "vault", toml=bad)
        self.assertEqual(code, 2, out + err)
        self.assertIn("settings", err)

    def test_only_check_vault_and_its_usage(self):
        # v17.3 (K4) changed this test: a bare `factory check` is now the mail check (test_check_mail.py)
        for args in (("check", "repo"), ("check", "vault", "--fix"), ("check", "mail", "x")):
            with self.subTest(args=args):
                code, out, err = self.factory(*args)
                self.assertEqual(code, 2, out + err)
                self.assertIn("factory check vault [path ...] [--json]", err)
        code, out, err = self.factory("help")
        self.assertIn("check vault [path ...] [--json]", out)

    def test_it_writes_nothing(self):
        self.edit("Home.md", "[[Glossary]]", "[[Glosary]]")
        self.factory("check", "vault")                 # once, so the interpreter's caches are not counted
        before = self.snapshot()
        for args in (("check", "vault"), ("check", "vault", "--json"), ("check", "vault", "Home.md")):
            self.factory(*args)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
