#!/usr/bin/env python3
"""Tests for the `factory` command (bin/factory, factorycli.py), `factory init` and install.sh.

Each test runs in a throwaway project folder with its own HOME, no git identity but the one it sets, and stdin holding
exactly what is typed at the questions (none: closed). Nothing live is touched.

    python3 -m unittest discover -s bin/tests -p 'test_factory_cli.py'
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
FACTORY = os.path.join(BIN, "factory")


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="factory-cli-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home = os.path.join(self.tmp, "home")
        self.root = os.path.join(self.tmp, "Toyworks")
        os.makedirs(self.home)
        os.makedirs(self.root)

    def env(self, **extra):
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML", "FACTORY_BIN_DIR")}
        env.update(HOME=self.home, USER="Pat Example", TZ="Asia/Tokyo", GIT_CONFIG_NOSYSTEM="1",
                   GIT_CONFIG_GLOBAL=os.path.join(self.home, "gitconfig"), XDG_CONFIG_HOME=os.path.join(self.home, ".config"))
        env.update(extra)
        return env

    def run_factory(self, *args, answers="", cwd=None, command=FACTORY, **extra):
        r = subprocess.run([command] + list(args), capture_output=True, text=True, input=answers, cwd=cwd or self.root,
                           env=self.env(**extra), timeout=120)
        return r.returncode, r.stdout + r.stderr

    def P(self, *rel):
        return os.path.join(self.root, *rel)

    def toml(self):
        with open(self.P("factory", "factory.toml"), "rb") as h:
            return tomllib.load(h)


class InitTests(Project):
    def test_yes_takes_every_default(self):
        code, out = self.run_factory("init", "--yes")
        self.assertEqual(code, 0, out)
        data = self.toml()
        self.assertEqual(data["project"], {"name": "Toyworks", "root": "..", "timezone": "Asia/Tokyo"})
        self.assertEqual(data["owner"], {"name": "Pat Example", "mailbox": "pat_example"})
        self.assertEqual(data["layout"], {"vault": "vault", "factory": "factory", "correspondence": "mail"})
        self.assertNotIn("agents", data)
        # v19.3 (K1): the core three are the vault, the planner and the inspector
        for stem, directory in (("vault", "vault"), ("planner", "factory/planner"), ("inspector", "factory/inspector")):
            with open(self.P(directory, "CLAUDE.md")) as h:
                self.assertEqual(h.readline().strip(), "@" + self.P("vault", "_roots", stem + ".md"))
            with open(self.P(directory, ".claude", "settings.json")) as h:
                settings = json.load(h)
            self.assertEqual(settings["env"]["FACTORY_TOML"], self.P("factory", "factory.toml"))
            self.assertTrue(os.path.isdir(self.P("mail", stem, "handled")), stem)
        self.assertTrue(os.path.isdir(self.P("mail", "pat_example")))
        self.assertTrue(os.path.isdir(self.P("mail", "everybody")))
        self.assertNotIn("Create?", out)

    def test_git_user_name_is_the_owner_default(self):
        with open(os.path.join(self.home, "gitconfig"), "w") as h:
            h.write("[user]\n\tname = Sam Sample\n")
        code, out = self.run_factory("init", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.toml()["owner"], {"name": "Sam Sample", "mailbox": "sam_sample"})

    def test_every_question_shows_its_default_and_takes_an_answer(self):
        answers = "\n".join(["Toy Works", "", "ow", "docs/vault", "ops", "letters", "Nowhere/Land", "UTC", "y"]) + "\n"
        code, out = self.run_factory("init", answers=answers)
        self.assertEqual(code, 0, out)
        for prompt in ("Project name [Toyworks]:", "Owner name [Pat Example]:", "Owner mailbox [pat_example]:",
                       "Vault folder [vault]:", "Factory folder [factory]:", "Mail folder [mail]:", "Timezone [Asia/Tokyo]:",
                       "that will not do: a zone name", "Create? [Y/n]"):
            self.assertIn(prompt, out)
        with open(self.P("ops", "factory.toml"), "rb") as h:
            data = tomllib.load(h)
        self.assertEqual(data["project"], {"name": "Toy Works", "slug": "toy_works", "root": "..", "timezone": "UTC"})
        self.assertEqual(data["owner"], {"name": "Pat Example", "mailbox": "ow"})
        self.assertEqual(data["layout"], {"vault": "docs/vault", "factory": "ops", "correspondence": "letters"})
        self.assertTrue(os.path.isfile(self.P("ops", "planner", "CLAUDE.md")))       # v19.3 (K1): the planner's
        self.assertFalse(os.path.exists(self.P("ops", "orchestrator")), "v19.3 (K1): no orchestrator is made")
        self.assertTrue(os.path.isdir(self.P("letters", "ow")))

    def test_the_plan_is_shown_and_no_creates_nothing(self):
        code, out = self.run_factory("init", answers="\n" * 7 + "n\n")
        self.assertEqual(code, 0, out)
        self.assertIn("factory.toml in %s" % self.P("factory"), out)
        self.assertIn("planner: CLAUDE.md", out)                  # v19.3 (K1): the planner where the orchestrator was
        self.assertNotIn("orchestrator", out)
        self.assertIn("nothing created", out)
        self.assertEqual(os.listdir(self.root), [])

    def test_no_terminal_and_no_yes_is_refused(self):
        code, out = self.run_factory("init")
        self.assertEqual(code, 2, out)
        self.assertIn("pass --yes", out)
        self.assertEqual(os.listdir(self.root), [])

    def test_dry_run_and_the_old_name(self):
        code, out = self.run_factory("init", "--yes", "--dry-run")
        self.assertEqual((code, "dry run" in out), (0, True), out)
        code, out = self.run_factory(command=os.path.join(BIN, "factory-init"))
        self.assertEqual((code, "dry run" in out), (0, True), out)
        self.assertEqual(os.listdir(self.root), [])
        code, out = self.run_factory("--apply", command=os.path.join(BIN, "factory-init"))
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(self.P("factory", "factory.toml")))

    def test_a_second_init_asks_nothing_and_overwrites_nothing(self):
        self.assertEqual(self.run_factory("init", "--yes")[0], 0)
        with open(self.P("factory", "factory.toml"), "a") as h:
            h.write("# the owner's own line\n")
        os.remove(self.P("factory", "inspector", "CLAUDE.md"))
        code, out = self.run_factory("init", answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertIn("its settings are used, nothing is asked", out)
        self.assertNotIn("Project name", out)
        self.assertIn("inspector: CLAUDE.md", out)
        self.assertTrue(os.path.isfile(self.P("factory", "inspector", "CLAUDE.md")))
        with open(self.P("factory", "factory.toml")) as h:
            self.assertTrue(h.read().endswith("# the owner's own line\n"))
        code, out = self.run_factory("init", "--yes")
        self.assertEqual((code, "nothing to do" in out), (0, True), out)

    def test_init_writes_the_vault_skeleton(self):
        code, out = self.run_factory("init", "--yes")
        self.assertEqual(code, 0, out)
        vault = self.P("vault")
        for page in ("Home.md", "Rules.md", "Components.md", "Glossary.md"):
            with open(os.path.join(vault, page)) as h:
                text = h.read()
            with self.subTest(page=page):
                self.assertTrue(text.startswith("---\ntype: "), "every page has properties")
                self.assertNotIn("{{", text)
                self.assertNotIn("{", text.split("---", 2)[2].replace("{}", ""))
        for folder in ("Specs", "Specs/Interfaces", "Board/Goals", "Board/Tasks", "Decisions", "Questions", "Design",
                       "_roots"):
            self.assertTrue(os.path.isdir(os.path.join(vault, folder)), folder)
        # Conformance is the inspector's: its own repository, which the vault's repository ignores.
        r = subprocess.run(["git", "-C", os.path.join(vault, "Conformance"), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), os.path.realpath(os.path.join(vault, "Conformance")), r.stderr)
        with open(os.path.join(vault, ".gitignore")) as h:
            self.assertIn("/Conformance/\n", h.read())
        self.assertIn("Rules.md", open(self.P("vault", "_roots", "inspector.md")).read())

    def test_init_keeps_every_vault_page_and_adds_the_ignore_line_once(self):
        os.makedirs(self.P("vault"))
        with open(self.P("vault", "Home.md"), "w") as h:
            h.write("the owner's own home page\n")
        with open(self.P("vault", ".gitignore"), "w") as h:
            h.write(".obsidian/\n")
        for _ in range(2):
            code, out = self.run_factory("init", "--yes")
            self.assertEqual(code, 0, out)
        with open(self.P("vault", "Home.md")) as h:
            self.assertEqual(h.read(), "the owner's own home page\n")
        with open(self.P("vault", ".gitignore")) as h:
            self.assertEqual(h.read(), ".obsidian/\n/Conformance/\n")

    def test_a_first_init_with_a_folder_already_there_writes_factory_toml(self):
        # v9 wrote factory.toml to the last folder it kept (a loop reused the writer's variable) and crashed.
        os.makedirs(self.P("mail", "everybody"))
        code, out = self.run_factory("init", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("kept %s" % self.P("mail", "everybody"), out)
        self.assertEqual(self.toml()["project"]["name"], "Toyworks")

    def test_init_gives_a_listed_trade_its_four_subagents(self):
        self.assertEqual(self.run_factory("init", "--yes")[0], 0)
        os.makedirs(self.P("shop"))
        with open(self.P("factory", "factory.toml"), "a") as h:
            h.write('\n[agents.shop]\ntype = "trade"\ndir = "shop"\n')
        code, out = self.run_factory("init", "--yes")
        self.assertEqual(code, 0, out)
        for name in ("test-maker", "implementation", "review", "triage"):
            self.assertTrue(os.path.isfile(self.P("shop", ".claude", "agents", name + ".md")), out)
        self.assertFalse(os.path.exists(self.P("shop", ".claude", "agents", "crew.md")))

    def test_init_gives_the_millwright_the_issues_mailbox_and_a_standing_session_s_settings(self):
        # v14, K2: the millwright reads the factory's issues mailbox, runs the drain and is poked like the others
        self.assertEqual(self.run_factory("init", "--yes")[0], 0)
        with open(self.P("factory", "factory.toml"), "a") as h:
            h.write('\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n')
        code, out = self.run_factory("init", "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isdir(self.P("mail", "issues", "handled")), out)
        self.assertFalse(os.path.exists(self.P("mail", "wright")))
        with open(self.P("wright", ".claude", "settings.json")) as h:
            settings = json.load(h)
        stop = settings["hooks"]["Stop"][0]["hooks"][0]["command"]
        self.assertIn("drain_inbox/drain-inbox.sh", stop)
        self.assertTrue(stop.endswith(" wright"), stop)
        self.assertEqual(settings["crossSessionInbound"], "accept")
        self.assertIn(self.P("mail"), settings["permissions"]["additionalDirectories"])

    def test_refused_inside_an_agent_session(self):
        code, out = self.run_factory("init", "--yes", CLAUDECODE="1")
        self.assertEqual(code, 2, out)
        self.assertEqual(os.listdir(self.root), [])

    def test_a_space_in_the_project_path_is_refused(self):
        spaced = os.path.join(self.tmp, "Toy works")
        os.makedirs(spaced)
        code, out = self.run_factory("init", "--yes", cwd=spaced)
        self.assertEqual((code, "space" in out), (2, True), out)
        self.assertEqual(os.listdir(spaced), [])

    def test_a_folder_outside_the_project_is_asked_again(self):
        answers = "\n\n\n../elsewhere\n\n\n\n\ny\n"
        code, out = self.run_factory("init", answers=answers)
        self.assertEqual(code, 0, out)
        self.assertIn("a folder inside the project", out)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "elsewhere")))


class DispatchTests(Project):
    def test_help_and_unknown(self):
        code, out = self.run_factory("help")
        self.assertEqual((code, "init [--yes]" in out), (0, True), out)
        code, out = self.run_factory("bogus")
        self.assertEqual((code, "unknown command" in out), (2, True), out)
        self.assertEqual(self.run_factory()[0], 2)

    def test_commands_find_the_factory_from_any_folder_inside_it(self):
        self.assertEqual(self.run_factory("init", "--yes")[0], 0)
        os.makedirs(self.P("work", "deep"))
        code, out = self.run_factory("verify", cwd=self.P("work", "deep"), CLAUDECODE="1")
        self.assertEqual(code, 2, out)
        with open(self.P("data", "primary", "fleet-ops", "fleet-ops.log")) as h:
            line = h.read().strip().split("\t")
        self.assertEqual(line[1:3], ["fleet-apply", json.dumps(["kit", "verify"])])

    def test_two_factories_in_one_folder_is_an_error(self):
        self.assertEqual(self.run_factory("init", "--yes")[0], 0)
        os.makedirs(self.P("other"))
        shutil.copy(self.P("factory", "factory.toml"), self.P("other", "factory.toml"))
        code, out = self.run_factory("retire", "nobody")
        self.assertEqual((code, "more than one factory" in out), (1, True), out)


class InstallTests(Project):
    def test_install_links_one_command(self):
        dest = os.path.join(self.home, "bin")
        r = subprocess.run([os.path.join(KIT, "install.sh"), "--bin", dest], capture_output=True, text=True, env=self.env(), timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(os.listdir(dest), ["factory"])
        self.assertEqual(os.path.realpath(os.path.join(dest, "factory")), os.path.realpath(FACTORY))
        self.assertIn("not on your PATH", r.stdout)
        code, out = self.run_factory("help", command=os.path.join(dest, "factory"))
        self.assertEqual(code, 0, out)

    def test_default_folder_and_an_existing_file_is_left_alone(self):
        r = subprocess.run([os.path.join(KIT, "install.sh")], capture_output=True, text=True, env=self.env(), timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.islink(os.path.join(self.home, ".local", "bin", "factory")))
        dest = os.path.join(self.home, "other")
        os.makedirs(dest)
        with open(os.path.join(dest, "factory"), "w") as h:
            h.write("mine\n")
        r = subprocess.run([os.path.join(KIT, "install.sh")], capture_output=True, text=True,
                           env=self.env(FACTORY_BIN_DIR=dest), timeout=60)
        self.assertEqual(r.returncode, 1, r.stdout)
        with open(os.path.join(dest, "factory")) as h:
            self.assertEqual(h.read(), "mine\n")


if __name__ == "__main__":
    unittest.main()
