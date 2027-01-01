#!/usr/bin/env python3
"""Tests for fleet-agent-new and fleet-agent-retire.

Each test builds a throwaway factory tree with its own factory.toml ($FACTORY_TOML), fake `tmux` and `conda` first on
PATH (they log their calls and report what the test sets), and runs the commands as the owner would, with CLAUDECODE
cleared. Nothing live is touched.

    python3 -m unittest discover -s bin/tests -p 'test_fleet_agent.py'
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)

FAKE_TMUX = """#!/bin/sh
echo "tmux $*" >> "$FAKE_CALLS"
case "$1" in
  list-sessions) [ -f "$FAKE_SESSIONS" ] && cat "$FAKE_SESSIONS" || exit 1 ;;
  capture-pane) printf '%s\\n' '\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500' '\u276f ' '\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500' ;;   # v20.3 (K1): an empty input box
esac
"""

FAKE_CONDA = """#!/bin/sh
echo "conda $*" >> "$FAKE_CALLS"
case "$1 $2" in
  "env list") printf '{"envs": ['; [ -f "$FAKE_ENVS" ] && sed 's/.*/"&"/' "$FAKE_ENVS" | paste -sd, - | tr -d '\\n'; printf ']}' ;;
  "create -y") echo "/envs/$4" >> "$FAKE_ENVS" ;;
esac
"""

CONFIG = """[project]
name = "Toyworks"
root = "{root}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "correspondence"

[vault]
rules_page = "rules.md"
may_do_page = "may-do.md"

[agents.keeper]
type = "vault"
dir = "vault"

[agents.boss]
type = "planner"
dir = "boss"

[agents.builders]
type = "room"
dir = "builders"
"""


class Factory(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="fleet-agent-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "toyworks")
        self.fakes = os.path.join(self.tmp, "fakes")
        self.calls = os.path.join(self.tmp, "calls.txt")
        self.sessions = os.path.join(self.tmp, "sessions.txt")
        self.envs = os.path.join(self.tmp, "envs.txt")
        self.toml = os.path.join(self.root, "factory.toml")
        for d in ("vault/_roots", "vault/public/shared", "boss", "builders", "correspondence/keeper", "correspondence/boss",
                  "correspondence/owner", "data/primary/fleet-ops"):
            os.makedirs(os.path.join(self.root, d))
        open(os.path.join(self.root, "data/primary/fleet-ops/fleet-ops.log"), "w").close()
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root))
        os.makedirs(self.fakes)
        for name, text in (("tmux", FAKE_TMUX), ("conda", FAKE_CONDA)):
            path = os.path.join(self.fakes, name)
            with open(path, "w") as h:
                h.write(text)
            os.chmod(path, 0o755)

    def run_cmd(self, name, *args, cwd=None, answers="", toml=True):
        """Run a command in bin/ as the owner would, from the project root unless cwd says otherwise. answers is what is
        typed at its questions (none: stdin is closed). toml=False leaves $FACTORY_TOML unset, so it is found."""
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(FAKE_CALLS=self.calls, FAKE_SESSIONS=self.sessions, FAKE_ENVS=self.envs,
                   PATH=self.fakes + os.pathsep + env.get("PATH", "/usr/bin:/bin"))
        if toml:
            env["FACTORY_TOML"] = self.toml
        r = subprocess.run([sys.executable, os.path.join(BIN, name)] + list(args), capture_output=True, text=True, env=env,
                           cwd=cwd or self.root, input=answers, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def P(self, rel):
        return os.path.join(self.root, rel)

    def read(self, rel):
        with open(self.P(rel)) as h:
            return h.read()

    def read_kit(self, rel):
        with open(os.path.join(KIT, rel)) as h:
            return h.read()

    def agents(self):
        with open(self.toml, "rb") as h:
            return tomllib.load(h).get("agents", {})

    def log(self):
        return self.read("data/primary/fleet-ops/fleet-ops.log")


class NewTests(Factory):
    def test_dry_run_changes_nothing(self):
        code, out = self.run_cmd("fleet-agent-new", "room", "readers", "--dir", "readers")
        self.assertEqual(code, 0, out)
        self.assertIn("dry run", out)
        self.assertFalse(os.path.exists(self.P("readers")))
        self.assertNotIn("readers", self.agents())
        self.assertIn("\tfleet-agent-new\t", self.log())

    def test_apply_makes_every_part_and_reads_back(self):
        code, out = self.run_cmd("fleet-agent-new", "room", "readers", "--dir", "readers", "--apply")
        self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL", out)
        self.assertEqual(self.read("readers/CLAUDE.md").split("\n", 1)[0], "@%s/readers.md" % self.P("vault/_roots"))
        settings = json.loads(self.read("readers/.claude/settings.json"))
        self.assertEqual(settings["model"], "sonnet")
        self.assertEqual(settings["permissions"]["additionalDirectories"], [self.P("correspondence"), self.P("vault"), self.P("_copies")])
        self.assertNotIn("{{", json.dumps(settings))
        # v14 (K5): what the kit wrote is recorded, so verify can tell a hand edit from a change of factory.toml
        self.assertEqual(json.loads(self.read("_tools/fleet/settings/readers.json")), settings)
        for name in ("test-maker", "implementation", "review", "triage"):
            self.assertEqual(self.read("readers/.claude/agents/%s.md" % name), self.read_kit("agents/room/%s.md" % name))
        self.assertFalse(os.path.exists(self.P("readers/.claude/agents/crew.md")))
        self.assertTrue(os.path.isdir(self.P("correspondence/readers/handled")))
        overlay = self.read("vault/_roots/readers.md")
        self.assertEqual(overlay.split("\n", 1)[0], "@%s/agents/room/charter.md" % KIT)
        self.assertNotIn("{{", overlay)
        made = [os.path.relpath(os.path.join(d, n), self.P("vault")) for d, dirs, _ in os.walk(self.P("vault")) for n in dirs]
        self.assertEqual(sorted(made), ["_roots", "public", "public/shared"], "no per-agent vault folders since v10")
        self.assertEqual(self.agents()["readers"], {"type": "room", "dir": "readers"})
        # v19.3 (K10): the letter goes to the vault only; the planner (boss) reads the agents from factory.toml at each job
        letters = os.listdir(self.P("correspondence/keeper"))
        self.assertEqual(len(letters), 1)
        self.assertEqual(os.listdir(self.P("correspondence/boss")), [], "no letter to the planner")
        self.assertTrue(all(name.endswith("-owner-agent-new-readers.md") for name in letters), letters)
        self.assertIn("poke owed to keeper", out)
        self.assertIn("9  its environment: `factory up readers` builds it from the list of versions", out)

    def test_factory_toml_gains_only_the_agent_s_table(self):
        before = self.read("factory.toml")
        code, out = self.run_cmd("fleet-agent-new", "room", "readers", "--dir", "readers", "--apply")
        self.assertEqual(code, 0, out)
        after = self.read("factory.toml")
        self.assertTrue(after.startswith(before.rstrip("\n")), "nothing above the new table changes")
        with open(self.toml, "rb") as h:
            self.assertNotIn("audiences", tomllib.load(h)["vault"])

    def test_factory_new_defaults_to_here_and_asks_first(self):
        os.makedirs(self.P("readers"))
        code, out = self.run_cmd("factory", "new", "room", cwd=self.P("readers"), answers="n\n", toml=False)
        self.assertEqual(code, 2, out)
        self.assertIn("name       readers\n   directory  %s" % self.P("readers"), out)
        self.assertIn("Right? [Y/n]", out)
        self.assertNotIn("readers", self.agents())
        code, out = self.run_cmd("factory", "new", "room", cwd=self.P("readers"), answers="\n", toml=False)
        self.assertEqual(code, 0, out)
        self.assertIn("dry run", out)
        code, out = self.run_cmd("factory", "new", "room", "--yes", "--apply", cwd=self.P("readers"), toml=False)
        self.assertEqual(code, 0, out)
        self.assertNotIn("Right?", out)
        self.assertEqual(self.agents()["readers"], {"type": "room", "dir": "readers"})
        self.assertIn("\tfactory new\t", self.log())

    def test_a_named_dir_gives_the_name_and_explicit_ones_ask_nothing(self):
        code, out = self.run_cmd("factory", "new", "room", "--dir", "lib/store", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("new room store in %s" % self.P("lib/store"), out)
        code, out = self.run_cmd("factory", "new", "room", "shop", "--dir", "lib/store")
        self.assertEqual(code, 0, out)
        self.assertNotIn("Right?", out)

    def test_the_letters_name_no_task_even_for_a_task_shaped_stem(self):
        # V4: a letter's name may carry a task's ID after the sender; a slug never looks like one.
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import mailnames
        code, out = self.run_cmd("fleet-agent-new", "room", "t2_x", "--dir", "t2x", "--apply")
        self.assertEqual(code, 0, out)
        names = os.listdir(self.P("correspondence/keeper")) + os.listdir(self.P("correspondence/boss"))
        # v19.3 (K10): one letter, the vault's; none to the planner
        self.assertEqual(len([n for n in names if n.endswith(".md")]), 1, names)
        for name in names:
            if name.endswith(".md"):
                with self.subTest(name=name):
                    parsed = mailnames.parse(name)
                    self.assertIsNotNone(parsed)
                    self.assertEqual((parsed["sender"], parsed["task"]), ("owner", None))

    def repository(self, rel, branch="main", *more):
        """A repository on that branch, with a commit; more: other branches it has."""
        path = self.P(rel)
        os.makedirs(path)
        for args in (["init", "-q", "-b", branch], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q",
                                                    "--allow-empty", "-m", "first"], *(["branch", b] for b in more)):
            subprocess.run(["git", "-C", path, *args], check=True, capture_output=True)

    def test_a_space_factory_toml_would_refuse_is_refused_before_a_file_is_written(self):
        for rel, branch in (("store/t2", "main"), ("shop/parts", "fix#12")):
            with self.subTest(rel=rel):
                stem = rel.split("/")[0]
                self.repository(rel, branch)
                code, out = self.run_cmd("fleet-agent-new", "room", stem, "--dir", stem, "--apply")
                self.assertNotEqual(code, 0, out)
                self.assertFalse(os.path.exists(self.P("correspondence/" + stem)), out)
                self.assertFalse(os.path.exists(self.P(stem + "/CLAUDE.md")), out)

    def test_a_room_kept_in_git_gives_the_repositories_in_it(self):
        self.repository("store")
        self.repository("store/alpha")
        new = ("fleet-agent-new", "room", "store", "--dir", "store", "--apply")
        code, out = self.run_cmd(*new)                  # which of them is the product's, only the owner can say
        self.assertEqual((code, "it holds others: store/alpha" in out, "--repositories" in out), (2, True, True), out)
        self.assertFalse(os.path.exists(self.P("store/CLAUDE.md")))
        code, out = self.run_cmd(*new, "--repositories", "inside")
        self.assertEqual(code, 0, out)
        with open(self.toml, "rb") as h:
            self.assertEqual(list(tomllib.load(h)["spaces"]), ["alpha"])
        self.assertTrue(os.path.isfile(self.P("store/alpha/CLAUDE.md")))

    def test_a_room_kept_in_git_with_no_repository_in_it_yet_has_no_space(self):
        self.repository("store")
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply", "--repositories", "inside")
        self.assertEqual(code, 0, out)
        with open(self.toml, "rb") as h:
            self.assertEqual(tomllib.load(h).get("spaces", {}), {})

    def test_a_clone_deeper_in_is_left_alone_when_the_owner_says_so(self):
        self.repository("store/alpha")
        self.repository("store/env/src/somelib")
        new = ("fleet-agent-new", "room", "store", "--dir", "store", "--apply", "--repositories")
        code, out = self.run_cmd(*new, "itself")
        self.assertEqual((code, "is no repository" in out), (2, True), out)
        code, out = self.run_cmd(*new, "direct")
        self.assertEqual(code, 0, out)
        with open(self.toml, "rb") as h:
            self.assertEqual(list(tomllib.load(h)["spaces"]), ["alpha"])
        self.assertFalse(os.path.exists(self.P("store/env/src/somelib/CLAUDE.md")))

    def test_a_repository_that_holds_a_clone_is_the_space_when_the_owner_says_so(self):
        self.repository("store")
        self.repository("store/vendor/lib")
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply", "--repositories", "itself")
        self.assertEqual(code, 0, out)
        with open(self.toml, "rb") as h:
            self.assertEqual(list(tomllib.load(h)["spaces"]), ["store"])
        self.assertFalse(os.path.exists(self.P("store/vendor/lib/CLAUDE.md")))

    def test_a_repository_whose_path_no_install_would_take_is_refused(self):
        self.repository("store/front end/parts")
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply", "--repositories", "inside")
        self.assertEqual((code, "a path the merge trigger cannot carry" in out), (2, True), out)
        self.assertFalse(os.path.exists(self.P("store/CLAUDE.md")))

    def test_a_worktree_of_a_repository_is_no_space(self):
        self.repository("store/alpha")
        subprocess.run(["git", "-C", self.P("store/alpha"), "worktree", "add", "-q", "-b", "fix", self.P("store/alpha-fix")],
                       check=True, capture_output=True)
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply")
        self.assertEqual(code, 0, out)
        with open(self.toml, "rb") as h:
            self.assertEqual(list(tomllib.load(h)["spaces"]), ["alpha"])
        self.assertFalse(os.path.exists(self.P("store/alpha-fix/CLAUDE.md")))

    def test_a_room_s_folder_that_is_a_worktree_is_refused(self):
        self.repository("shop")
        subprocess.run(["git", "-C", self.P("shop"), "worktree", "add", "-q", "-b", "fix", self.P("store")], check=True, capture_output=True)
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply", "--repositories", "itself")
        self.assertEqual((code, "is a worktree of another repository, or a submodule" in out), (2, True), out)
        self.assertFalse(os.path.exists(self.P("store/CLAUDE.md")))

    def test_a_repository_on_no_branch_with_no_main_is_refused(self):
        self.repository("store/alpha", "master")
        subprocess.run(["git", "-C", self.P("store/alpha"), "checkout", "-q", "--detach"], check=True, capture_output=True)
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply")
        self.assertEqual((code, "is on none" in out), (2, True), out)

    def test_each_space_of_a_new_room_has_its_page_and_the_branch_its_merges_are_on(self):
        self.repository("store/alpha", "feature/parts", "main")
        self.repository("store/shelves/deep/gauge", "release")
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply")
        self.assertEqual((code, "store/shelves/deep/gauge" in out, "--repositories" in out), (2, True, True), out)   # deeper in: whose is it
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply", "--repositories", "inside")
        self.assertEqual(code, 0, out)
        self.assertIn("[spaces.gauge] (branch release)", out)
        with open(self.toml, "rb") as h:
            spaces = tomllib.load(h)["spaces"]
        self.assertEqual({n: s.get("branch") for n, s in spaces.items()}, {"alpha": None, "gauge": "release"})
        for rel in ("store/alpha", "store/shelves/deep/gauge"):
            self.assertTrue(os.path.isfile(self.P(rel + "/CLAUDE.md")), rel)

    def test_model_override_is_recorded(self):
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--model", "opus", "--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.agents()["store"], {"type": "room", "dir": "store", "model": "opus"})
        self.assertEqual(json.loads(self.read("store/.claude/settings.json"))["model"], "opus")

    def test_a_factory_toml_that_says_trade_is_told_what_to_write(self):
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        before = self.read("factory.toml")
        for more, says in (('[agents.gone]\ntype = "trade"\ndir = "gone"\n', 'write type = "room"'), ("[trade]\nlog_lines = 900\n", "write [room]")):
            with open(self.P("factory.toml"), "w") as h:
                h.write(before + "\n" + more)
            with self.assertRaises(factory_config.ConfigError) as e:
                factory_config.load(self.P("factory.toml"))
            self.assertIn(says, str(e.exception))

    def test_specialist_is_refused_and_points_at_a_room(self):
        for name in ("fleet-agent-new", "factory"):
            args = ("specialist", "store", "--dir", "store", "--apply")
            code, out = self.run_cmd(name, *((("new",) + args) if name == "factory" else args))
            with self.subTest(command=name):
                self.assertEqual(code, 2, out)
                self.assertIn("room", out)
                self.assertIn("one repository", out)
                self.assertFalse(os.path.exists(self.P("store")))
        self.assertNotIn("store", self.agents())

    def test_a_room_that_is_one_repository_carries_its_description(self):
        # A crew of one: the room's folder is the repository, so its CLAUDE.md is the import line, then the
        # repository's own description. No second CLAUDE.md is written below it.
        self.repository("store")
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply")
        self.assertEqual(code, 0, out)
        self.assertNotIn("FAIL", out)
        first, rest = self.read("store/CLAUDE.md").split("\n", 1)
        self.assertEqual(first, "@%s/store.md" % self.P("vault/_roots"))
        self.assertIn("# store\n", rest)
        self.assertIn("## How to test it", rest)
        self.assertNotIn("{{", rest)
        for name in ("test-maker", "implementation", "review", "triage"):
            self.assertTrue(os.path.isfile(self.P("store/.claude/agents/%s.md" % name)))

    def test_running_session_is_poked(self):
        with open(self.sessions, "w") as h:
            # v19.3 (K10): the letter's one recipient is the vault (keeper), so the keeper is the session poked
            h.write("keeper\nboss\n")  # another factory's bare-named keeper: not this factory's session
        code, out = self.run_cmd("fleet-agent-new", "room", "readers", "--dir", "readers", "--apply")
        self.assertEqual(code, 0, out)
        self.assertIn("poke owed to keeper", out)
        with open(self.sessions, "w") as h:
            h.write("toyworks-keeper\ntoyworks-boss\n")
        code, out = self.run_cmd("fleet-agent-new", "room", "writers", "--dir", "writers", "--apply")
        self.assertEqual(code, 0, out)
        self.assertIn("poked toyworks-keeper", out)
        with open(self.calls) as h:
            calls = h.read()
        self.assertIn("send-keys -t toyworks-keeper:", calls)
        self.assertNotIn("send-keys -t keeper:", calls)
        self.assertNotIn("send-keys -t toyworks-boss:", calls, "the planner is never typed to")

    def test_component_page_in_each_repository(self):
        self.repository("readers/alpha")
        self.repository("readers/beta")
        with open(self.P("readers/beta/CLAUDE.md"), "w") as h:
            h.write("kept\n")
        code, out = self.run_cmd("fleet-agent-new", "room", "readers", "--dir", "readers", "--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(self.read("readers/alpha/CLAUDE.md").startswith("# alpha\n"))
        self.assertEqual(self.read("readers/beta/CLAUDE.md"), "kept\n")

    def test_existing_claude_md_stops_without_adopt_and_is_kept_with_it(self):
        os.makedirs(self.P("readers"))
        with open(self.P("readers/CLAUDE.md"), "w") as h:
            h.write("old rules\n")
        code, out = self.run_cmd("fleet-agent-new", "room", "readers", "--dir", "readers", "--apply")
        self.assertEqual(code, 2, out)
        self.assertIn("old rules", out)
        self.assertNotIn("readers", self.agents())
        code, out = self.run_cmd("fleet-agent-new", "room", "readers", "--dir", "readers", "--adopt", "--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read("readers/CLAUDE.md"), "@%s/readers.md\n\nold rules\n" % self.P("vault/_roots"))

    def test_refusals_change_nothing(self):
        os.makedirs(self.P("correspondence/_frozen/ghost"))
        with open(self.sessions, "w") as h:
            h.write("toyworks-busy\nfree\n")
        with open(self.envs, "w") as h:
            h.write("/envs/toyworks_conda\n")
        before = self.read("factory.toml")
        for args, why in ((("room", "builders", "--dir", "elsewhere"), "already an agent"),
                          (("room", "ghost", "--dir", "ghost"), "taken"),
                          (("room", "busy", "--dir", "busy"), "tmux session"),
                          (("room", "conda", "--dir", "conda"), "conda environment"),
                          (("room", "everybody", "--dir", "x"), "reserved"),
                          (("room", "Bad-Name", "--dir", "x"), "not a stem"),
                          (("room", "inner", "--dir", "builders/inner"), "overlaps builders"),
                          (("room", "wide", "--dir", "."), "not inside the project root"),
                          (("room", "out", "--dir", "/tmp"), "not inside the project root"),
                          (("room", "vaulty", "--dir", "vault/x"), "overlaps"),
                          (("inspector", "x", "--dir", "x"), "usage"),
                          (("room", "nodir"), "no answer"),        # the directory defaults to here: asked, unanswered
                          (("room",), "no answer")):
            code, out = self.run_cmd("fleet-agent-new", *(args + ("--apply",)))
            self.assertEqual(code, 2, "%s: %s" % (args, out))
            self.assertIn(why, out, args)
        self.assertEqual(self.read("factory.toml"), before)

    def test_existing_settings_or_overlay_refused(self):
        os.makedirs(self.P("readers/.claude"))
        with open(self.P("readers/.claude/settings.json"), "w") as h:
            h.write("{}")
        code, out = self.run_cmd("fleet-agent-new", "room", "readers", "--dir", "readers", "--apply")
        self.assertEqual((code, "never merges" in out), (2, True), out)
        with open(self.P("vault/_roots/store.md"), "w") as h:
            h.write("x")
        code, out = self.run_cmd("fleet-agent-new", "room", "store", "--dir", "store", "--apply")
        self.assertEqual((code, "overlay" in out), (2, True), out)

    def test_refused_inside_an_agent_session(self):
        env = dict(os.environ, CLAUDECODE="1", FACTORY_TOML=self.toml)
        r = subprocess.run([sys.executable, os.path.join(BIN, "fleet-agent-new"), "room", "x", "--dir", "x", "--apply"],
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertFalse(os.path.exists(self.P("x")))


class PokeTests(Factory):
    def test_the_poke_names_only_the_path_never_the_subject(self):
        from unittest import mock
        sys.path.insert(0, BIN)
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        import fleetagent
        with open(self.sessions, "w") as h:
            h.write("toyworks-boss\ntoyworks-builders\n")
        path = self.P("correspondence/builders/2026-10-27-owner-x.md")
        env = dict(os.environ, FAKE_CALLS=self.calls, FAKE_SESSIONS=self.sessions,
                   PATH=self.fakes + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"))
        with mock.patch.dict(os.environ, env, clear=True):
            said = fleetagent.poke(factory_config.load(self.toml), "builders", "x $(touch /tmp/pwned); rm -rf ~\nEnter", path)
        self.assertEqual(said, "poked toyworks-builders")
        with open(self.calls) as h:
            typed = h.read()
        self.assertIn("send-keys -t toyworks-builders: -l New mail: %s\n" % path, typed)
        for fragment in ("touch", "rm -rf", "$(", "New mail from"):
            self.assertNotIn(fragment, typed)

    def test_the_planner_is_never_poked(self):
        # the review of #45 (planner 8): the planner is started for one job, never typed to; the test above poked it
        sys.path.insert(0, BIN)
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        import fleetagent
        said = fleetagent.poke(factory_config.load(self.toml), "boss", "x", self.P("correspondence/boss/x.md"))
        self.assertTrue(said.startswith("not poked: the planner"), said)


class RetireTests(Factory):
    def test_retire_freezes_and_comments_out(self):
        os.makedirs(self.P("correspondence/builders/handled"))
        code, out = self.run_cmd("fleet-agent-retire", "builders")
        self.assertEqual(code, 0, out)
        self.assertIn("dry run", out)
        self.assertIn("builders", self.agents())
        code, out = self.run_cmd("fleet-agent-retire", "builders", "--apply")
        self.assertEqual(code, 0, out)
        self.assertNotIn("builders", self.agents())
        self.assertTrue(os.path.isdir(self.P("correspondence/_frozen/builders/handled")))
        self.assertFalse(os.path.exists(self.P("correspondence/builders")))
        self.assertTrue(os.path.isdir(self.P("builders")), "the agent's directory is never deleted")
        self.assertRegex(self.read("factory.toml"), r"# retired \d{4}-\d\d-\d\d: \[agents\.builders\]")
        self.assertEqual(len(os.listdir(self.P("correspondence/keeper"))), 1)
        # v19.3 (K10): no letter to the planner, which reads the agents from factory.toml at each job
        self.assertEqual(os.listdir(self.P("correspondence/boss")), [])

    def test_a_space_it_cannot_comment_out_is_refused_before_a_step(self):
        os.makedirs(self.P("correspondence/builders"), exist_ok=True)
        with open(self.toml, "a") as h:
            h.write('\n[spaces]\nparts = { room = "builders" }\n')
        code, out = self.run_cmd("fleet-agent-retire", "builders", "--apply")
        self.assertEqual(code, 2, out)
        self.assertIn("under a header of its own", out)
        self.assertTrue(os.path.isdir(self.P("correspondence/builders")))

    def test_retire_refusals(self):
        with open(self.sessions, "w") as h:
            h.write("toyworks-builders\n")
        code, out = self.run_cmd("fleet-agent-retire", "builders", "--apply")
        self.assertEqual((code, "is running" in out), (2, True), out)
        code, out = self.run_cmd("fleet-agent-retire", "boss", "--apply")    # v19.3 (K1): boss is the planner
        self.assertEqual((code, "only rooms are retired" in out), (2, True), out)
        code, out = self.run_cmd("fleet-agent-retire", "nobody", "--apply")
        self.assertEqual(code, 2, out)
        self.assertIn("builders", self.agents())


if __name__ == "__main__":
    unittest.main()
