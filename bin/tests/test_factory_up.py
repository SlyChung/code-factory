#!/usr/bin/env python3
"""Tests for factory-up. Standard library only.

Every case builds a sandbox: a factory.toml naming a temporary root, agent directories, and fake `tmux`,
`conda` and `claude` first on PATH. The fake tmux keeps its sessions in a file and runs the command text
sent to a session with bash, so the fake claude logs exactly the arguments and variables a real one would
get. Nothing real is started.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import textwrap
import unittest

BIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FACTORY_UP = os.path.join(BIN, "factory-up")

FAKE_TMUX = r'''#!/usr/bin/env python3
import json, os, subprocess, sys, time
sb = os.environ["FAKE_SB"]
def out(line):
    # FAKE_DRIP: one write per line with a pause, as a busy tmux may deliver its list
    print(line, flush=True)
    if os.environ.get("FAKE_DRIP"):
        time.sleep(0.05)
sessions_file = os.path.join(sb, "sessions")
log = os.path.join(sb, "tmux.log")
def sessions():
    return open(sessions_file).read().split() if os.path.exists(sessions_file) else []
def save(names):
    open(sessions_file, "w").write("".join(n + "\n" for n in names))
args = sys.argv[1:]
open(log, "a").write(json.dumps(args) + "\n")
cmd = args[0] if args else ""
def target():
    return args[args.index("-t") + 1].rstrip(":").lstrip("=")
if cmd == "list-sessions":
    for n in sessions():
        out(n)
elif cmd == "new-session":
    save(sessions() + [args[args.index("-s") + 1]])
elif cmd == "send-keys":
    # v20.3 (K1): the kit types through typist.py: a line's text (-l), then its Enter apart; a key (Escape) alone
    name, rest = target(), args[args.index("-t") + 2:]
    pending = os.path.join(sb, "typed-" + name)
    if rest[:1] == ["-l"]:
        open(pending, "w").write(rest[1])
        sys.exit(0)
    if rest[:1] in (["Enter"], ["C-m"]):
        text = open(pending).read() if os.path.exists(pending) else ""
        if os.path.exists(pending):
            os.remove(pending)
    else:
        text = rest[0]
    behaviour = os.environ.get("FAKE_EXIT", "clean")
    if text == "/exit":
        if behaviour == "clean":
            save([n for n in sessions() if n != name])
    elif text != "Escape":
        subprocess.run(["bash", "-c", text], env=dict(os.environ, FAKE_SESSION=name))
elif cmd == "display-message":
    print(os.environ.get("FAKE_PANE", "claude"))
elif cmd == "kill-session":
    save([n for n in sessions() if n != target().lstrip("=")])
elif cmd == "list-panes" and "-a" in args:
    pass                                  # v21.8: no pane of its own to name, so what runs in a session cannot be read
elif cmd == "list-panes":                 # the first-day faults brief (K6): a live pane for each session up
    if target().lstrip("=") in sessions():
        out("0")
    else:
        sys.exit(1)
'''

FAKE_CONDA = r'''#!/usr/bin/env python3
import json, os, sys
sb = os.environ["FAKE_SB"]
envs = os.path.join(sb, "envs")
args = sys.argv[1:]
open(os.path.join(sb, "conda.log"), "a").write(json.dumps(args) + "\n")
def name():
    return args[args.index("-n") + 1]
if args[:2] == ["info", "--base"]:
    print(os.path.join(sb, "condabase"))
elif args[:2] == ["env", "list"]:
    for n in sorted(os.listdir(envs)):
        print(n + "  " + os.path.join(envs, n))
    # FAKE_PAD_ENVS: that many more envs listed after the real ones, more than a pipe holds once awk has cut them
    for i in range(int(os.environ.get("FAKE_PAD_ENVS", "0"))):
        print("zz_pad_%06d  /nowhere" % i)
elif args[:1] == ["run"] and "printenv" in args:
    print(os.path.join(envs, name()))
elif args[:1] == ["create"]:                # v2.0.0 (part 2, K2): by its folder; a python that says it holds nothing
    at = args[args.index("-p") + 1]
    if os.path.exists(os.path.join(sb, "conda-broken")):
        sys.exit("no such python")
    os.makedirs(os.path.join(at, "bin"))
    with open(os.path.join(at, "bin", "python"), "w") as h:
        h.write("#!/bin/sh\necho '[]'\n")
    os.chmod(os.path.join(at, "bin", "python"), 0o755)
'''

FAKE_CLAUDE = r'''#!/usr/bin/env python3
import json, os, sys
var = os.environ.get("FAKE_AGENT_VAR", "FACTORY_AGENT")
open(os.path.join(os.environ["FAKE_SB"], "claude.log"), "a").write(json.dumps({
    "argv": sys.argv[1:], "cwd": os.getcwd(), "agent": os.environ.get(var),
    "plugins": os.environ.get("CLAUDE_CODE_PLUGIN_DIRS"), "socket": os.environ.get("FACTORY_MONITOR_SOCKET"),
    "activity": os.environ.get("FACTORY_ACTIVITY_PATHS"), "path": os.environ.get("PATH")}) + "\n")
'''

ROSTER = """
[agents.vault]
type = "vault"
dir = "docs/vault"

[agents.planner]
type = "planner"

[agents.builders]
type = "trade"

[agents.store]
type = "trade"
env = "-"
model = "opus"

[agents.millwright]
type = "millwright"
dir = "kit"
"""


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.sb = tempfile.mkdtemp(prefix="factory_up_")
        self.addCleanup(shutil.rmtree, self.sb, True)
        self.root = os.path.join(self.sb, "root")
        for d in ("docs/vault", "builders", "store", "kit"):
            os.makedirs(os.path.join(self.root, d))
        for d in ("planner", "inspector"):  # core agents default to the folder holding factory.toml
            os.makedirs(os.path.join(self.sb, d))
        os.makedirs(os.path.join(self.sb, "envs"))
        os.makedirs(os.path.join(self.sb, "condabase", "etc", "profile.d"))
        open(os.path.join(self.sb, "condabase", "etc", "profile.d", "conda.sh"), "w").write(
            'conda() { if [ "$1" = activate ]; then export FAKE_ENV="$2"; else command conda "$@"; fi; }\n')
        fakes = os.path.join(self.sb, "fakebin")
        os.makedirs(fakes)
        for name, text in (("tmux", FAKE_TMUX), ("conda", FAKE_CONDA), ("claude", FAKE_CLAUDE)):
            path = os.path.join(fakes, name)
            open(path, "w").write(text)
            os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        self.path = fakes + os.pathsep + os.environ["PATH"]
        self.toml = os.path.join(self.sb, "factory.toml")
        self.write_toml()

    def write_toml(self, launcher="", roster=ROSTER, extra=""):
        with open(self.toml, "w") as h:
            h.write(textwrap.dedent('''\
                [project]
                name = "Toy"
                root = "%s"

                [owner]
                name = "Owner"

                [layout]
                vault = "docs/vault"
                correspondence = "correspondence"

                [ops]
                conda_envs_dir = "%s"

                [launcher]
                stagger_seconds = 0
                stop_timeout_seconds = 1
                %s
                ''') % (self.root, os.path.join(self.sb, "envs"), launcher) + extra + roster)

    def make_env(self, name):
        d = os.path.join(self.sb, "envs", name)
        os.makedirs(os.path.join(d, "bin"))
        open(os.path.join(d, "bin", "python"), "w").close()

    def run_up(self, *args, **env):
        e = dict(os.environ, PATH=self.path, FAKE_SB=self.sb, FACTORY_TOML=self.toml, TMPDIR=self.sb)
        for inherited in ("CLAUDE_ARGS", "CLAUDE_CODE_PLUGIN_DIRS", "FACTORY_MONITOR_SOCKET", "FACTORY_ACTIVITY_PATHS"):
            e.pop(inherited, None)
        e.update(env)
        r = subprocess.run(["bash", FACTORY_UP] + list(args), capture_output=True, text=True, env=e, timeout=120)
        return r.returncode, r.stdout, r.stderr

    def lines(self, name):
        path = os.path.join(self.sb, name)
        return [json.loads(l) for l in open(path)] if os.path.exists(path) else []

    def sessions(self):
        path = os.path.join(self.sb, "sessions")
        return open(path).read().split() if os.path.exists(path) else []

    def launched(self):
        return {c["agent"]: c for c in self.lines("claude.log")}


class TestUp(Sandbox):
    def setUp(self):
        super().setUp()
        self.make_env("toy_builders")

    def test_bare_up_starts_the_roster_in_table_order_the_millwright_too(self):
        # v14, K2: the millwright is a standing session, idle until a letter in issues; a bare up starts it with the rest
        # v18.2 (K7): the orchestrator ran on demand; v19.3 (K1): the planner does, started for a job: a bare up leaves it
        code, out, err = self.run_up("up")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.sessions(), ["toy-inspector", "toy-vault", "toy-builders", "toy-store",
                                           "toy-millwright", "toy-usage-check",  # v21.6 (K1): the usage check's session
                                           "toy-watch",      # v16.8 (K1): and the watcher
                                       "toy-monitor"])                     # first-day faults (K6): and the monitor
        self.assertEqual([c["agent"] for c in self.lines("claude.log")],
                         ["inspector", "vault", "builders", "store", "millwright"])
        self.assertIn("planner: on demand", out)

    def test_an_on_demand_agent_named_is_started_with_its_first_prompt(self):
        # v18.2 (K7): the floor pass starts it so, `factory-up up <stem>` with CLAUDE_ARGS its first prompt; v19.3 (K1):
        # the planner, for its job
        code, out, err = self.run_up("up", "planner", CLAUDE_ARGS="'The kit started you for orders@p1-t2-builders.'")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.sessions(), ["toy-planner"])
        self.assertEqual(self.launched()["planner"]["argv"][-1], "The kit started you for orders@p1-t2-builders.")

    def test_standing_true_is_refused_for_the_planner(self):
        # v19.3 (K1): retargeted from "a standing orchestrator is started with the rest": the planner is never standing
        self.write_toml(roster=ROSTER.replace('type = "planner"\n', 'type = "planner"\nstanding = true\n', 1))
        code, out, err = self.run_up("up")
        self.assertNotEqual(code, 0)
        self.assertIn("standing", out + err)
        self.assertNotIn("toy-planner", self.sessions())

    def test_bare_up_starts_the_watcher_in_its_own_session_once(self):
        # v16.7 (K3), v16.8 (K1): `factory watch` (its fresh, mail and open passes), given to tmux as the session's
        # command (never typed into it)
        self.run_up("up")
        self.assertIn("toy-watch", self.sessions())
        made = [a for a in self.lines("tmux.log") if a[:1] == ["new-session"] and "toy-watch" in a]
        self.assertEqual(len(made), 1)
        self.assertTrue(made[0][-1].endswith("factory watch"), made[0][-1])
        self.run_up("up")
        self.assertEqual(self.sessions().count("toy-watch"), 1, "already up: not started twice")

    def test_naming_agents_or_every_pass_off_starts_no_watcher(self):
        self.run_up("up", "store")
        self.assertNotIn("toy-watch", self.sessions())
        self.write_toml(extra="[fresh]\nenabled = false\n[watch]\nmail_enabled = false\nopen_enabled = false\n")
        self.run_up("up")
        self.assertNotIn("toy-watch", self.sessions())
        self.write_toml(extra="[fresh]\nenabled = false\n")
        self.run_up("up")
        self.assertIn("toy-watch", self.sessions(), "one pass on is enough")

    def test_a_leftover_v16_7_fresh_session_is_stopped_not_doubled(self):
        # v17 (K1): a factory that ran v16.7 has its watcher in <prefix>fresh; v16.8 renamed it <prefix>watch. A bare up
        # stops the old one before it starts the new, so one loop pokes and restarts, never two.
        with open(os.path.join(self.sb, "sessions"), "w") as h:
            h.write("toy-fresh\n")
        code, out, err = self.run_up("up")
        self.assertEqual(code, 0, err)
        self.assertNotIn("toy-fresh", self.sessions())
        self.assertEqual(self.sessions().count("toy-watch"), 1)
        self.assertIn("watcher stopped (toy-fresh)", out)

    def test_bare_down_stops_the_watcher(self):
        self.run_up("up")
        self.run_up("down")
        self.assertNotIn("toy-watch", self.sessions())

    def test_the_session_prefix_is_a_setting_and_may_be_empty(self):
        self.write_toml('session_prefix = ""\n')
        self.run_up("up", "store")
        self.assertEqual(self.sessions(), ["store"])
        self.assertEqual(self.launched()["store"]["argv"][:2], ["-n", "store"])
        self.write_toml('session_prefix = "lab_"\n')
        self.run_up("up", "builders")
        self.assertEqual(self.sessions(), ["store", "lab_builders"])
        self.assertEqual(self.launched()["builders"]["agent"], "builders")
        self.assertIn("builders", self.run_up("status", "builders")[1].splitlines()[1])
        self.assertEqual(self.run_up("status", "builders")[1].splitlines()[1].split()[1], "up")

    def test_the_millwright_starts_by_name(self):
        self.run_up("up", "millwright")
        self.assertEqual(self.sessions(), ["toy-millwright"])

    def test_each_agent_runs_in_its_dir_with_its_name_and_model(self):
        self.run_up("up")
        got = self.launched()
        self.assertEqual(got["vault"]["cwd"], os.path.join(os.path.realpath(self.root), "docs", "vault"))
        self.assertEqual(got["vault"]["argv"][:4], ["-n", "toy-vault", "--model", "opus"])
        self.assertEqual(got["builders"]["argv"][:4], ["-n", "toy-builders", "--model", "sonnet"])
        self.assertEqual(got["store"]["argv"][:4], ["-n", "toy-store", "--model", "opus"])

    def test_the_env_is_activated_for_an_agent_that_has_one(self):
        self.run_up("up", "builders", "store")
        sent = []                                 # v21.8 (K1): the launch line is in a file, and its name is typed
        for name in ("builders", "store"):
            with open(os.path.join(self.root, "_tools", "launch", name + ".sh")) as h:
                sent.append(h.read())
        self.assertIn("conda activate %s" % os.path.join(self.sb, "envs", "toy_builders"), sent[0])
        self.assertIn("PYTHONNOUSERSITE=1", sent[0])         # as the kit builds and tests it
        self.assertNotIn("conda activate", sent[1])

    def test_agent_variable_and_plugin_dirs_are_injected(self):
        self.write_toml('agent_env_var = "TOY_AGENT"\nplugin_dirs = ["<kit>/monitor/mod", "plugins/extra"]\n')
        self.run_up("up", "builders", FAKE_AGENT_VAR="TOY_AGENT")
        got = self.launched()["builders"]
        kit = os.path.dirname(BIN)
        self.assertEqual(got["plugins"], os.path.join(kit, "monitor", "mod") + ":" + os.path.join(os.path.realpath(self.root), "plugins", "extra"))

    def test_the_monitor_socket_is_injected_expanded(self):
        self.run_up("up", "builders", XDG_RUNTIME_DIR=os.path.join(self.sb, "run"))
        self.assertEqual(self.launched()["builders"]["socket"], os.path.join(self.sb, "run", "toy-monitor", "mod.sock"))
        self.write_toml(extra='[monitor]\nsocket = "~/sockets/$TOY_SOCK.sock"\n\n')
        self.run_up("up", "planner", HOME=os.path.join(self.sb, "home"), TOY_SOCK="mod")      # v19.3: the planner
        self.assertEqual(self.launched()["planner"]["socket"], os.path.join(self.sb, "home", "sockets", "mod.sock"))

    def test_the_activity_map_is_injected_from_the_factory_s_layout(self):
        # v15, K2: the mod works out each call's category from these folders; one variable, a JSON object of paths
        os.makedirs(os.path.join(self.root, "builders", "parser", ".git"))     # a space of the room
        with open(self.toml, "a") as h:
            h.write('\n[spaces.parser]\nroom = "builders"\n')
        self.run_up("up", "builders", "planner")                  # v19.3 (K1): the planner in the orchestrator's place
        root, kit = os.path.realpath(self.root), os.path.dirname(BIN)
        got = json.loads(self.launched()["builders"]["activity"])
        self.assertEqual(got, {"type": "trade", "dir": os.path.join(root, "builders"), "kit": kit,
                               "mail": os.path.join(root, "correspondence"), "runs": os.path.join(root, "correspondence", "runs"),
                               "vault": os.path.join(root, "docs", "vault"), "repos": [os.path.join(root, "builders", "parser"), os.path.join(root, "_copies")],
                               "rules": [os.path.join(root, "builders", "CLAUDE.md"),
                                         os.path.join(root, "docs", "vault", "_roots", "builders.md")]})
        orch = json.loads(self.launched()["planner"]["activity"])
        self.assertEqual((orch["type"], orch["rules"][1]), ("planner", os.path.join(root, "docs", "vault", "_roots", "planner.md")))

    def test_no_monitor_socket_when_the_monitor_is_off(self):
        self.write_toml(extra='[monitor]\nenabled = false\n\n')
        self.run_up("up", "builders")
        self.assertIsNone(self.launched()["builders"]["socket"])
        self.assertEqual(self.launched()["builders"]["agent"], "builders")

    def test_an_unset_plugin_dirs_loads_the_kit_s_mod_when_the_monitor_is_on(self):
        # the review of #4, item 4: the doc's default (factory.toml.md), which the code did not keep; the first converted
        # factory's agents all read "no heartbeat"
        self.run_up("up", "builders")
        kit = os.path.dirname(BIN)
        self.assertEqual(self.launched()["builders"]["plugins"], os.path.join(kit, "monitor", "mod"))
        self.assertEqual(self.launched()["builders"]["agent"], "builders")

    def test_an_empty_plugin_dirs_loads_none(self):
        self.write_toml("plugin_dirs = []\n")
        self.run_up("up", "builders")
        self.assertIsNone(self.launched()["builders"]["plugins"])

    def test_no_mod_when_the_monitor_is_off(self):
        self.write_toml(extra='[monitor]\nenabled = false\n\n')
        self.run_up("up", "builders")
        self.assertIsNone(self.launched()["builders"]["plugins"])

    def test_claude_args_setting_then_continue_then_the_environment_override(self):
        self.write_toml('claude_args = "--verbose"\n')
        self.run_up("up", "-c", "store", CLAUDE_ARGS="'do the job, then stop'")
        self.assertEqual(self.launched()["store"]["argv"],
                         ["-n", "toy-store", "--model", "opus", "--verbose", "-c", "do the job, then stop"])

    def test_a_quoted_prompt_reaches_claude_as_one_argument(self):
        self.run_up("up", "millwright", CLAUDE_ARGS="'install release 9; read upgrade.toml'")
        self.assertEqual(self.launched()["millwright"]["argv"][-1], "install release 9; read upgrade.toml")

    def at_a_terminal(self, line, **env):
        """The line typed in a shell that was started with these in its environment, at a terminal of its own, as a tmux
        window's is."""
        e = dict(os.environ, PATH=self.path, FAKE_SB=self.sb, FACTORY_TOML=self.toml, TMPDIR=self.sb, **env)
        ours, theirs = os.openpty()
        try:
            os.write(ours, (line + "\nexit $?\n").encode())
            r = subprocess.run(["bash", "--norc", "--noprofile"], stdin=theirs, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, env=e, timeout=120, start_new_session=True)
        finally:
            os.close(ours)
            os.close(theirs)
        return r.returncode, r.stdout, r.stderr

    def left_over(self, *args, **env):
        return self.at_a_terminal(" ".join(["bash", FACTORY_UP] + list(args)), **env)

    def test_a_first_prompt_left_over_in_the_shell_is_given_to_no_agent(self):
        # v21.11 (K1): an install's prompt, kept by the tmux server its start had started, was given to the planner
        code, out, err = self.left_over("up", "store", CLAUDE_ARGS="'install release 9'", FACTORY_START_MODEL="haiku")
        self.assertEqual(code, 0, err)
        self.assertIn("CLAUDE_ARGS is left over", err)
        self.assertEqual(self.launched()["store"]["argv"], ["-n", "toy-store", "--model", "opus"])

    def test_one_given_to_the_command_or_said_to_be_the_kit_s_job_is_used(self):
        self.left_over("up", "--job", "store", CLAUDE_ARGS="'the job'", FACTORY_START_MODEL="haiku")
        self.assertEqual(self.launched()["store"]["argv"], ["-n", "toy-store", "--model", "haiku", "the job"])
        self.at_a_terminal("CLAUDE_ARGS=\"'typed now'\" bash %s up millwright" % FACTORY_UP, CLAUDE_ARGS="'old'")
        self.assertEqual(self.launched()["millwright"]["argv"][-1], "typed now")

    def test_one_typed_in_front_of_a_wrapper_is_used(self):
        # the review of v21.11: timeout, or a script, is started with it too, and is no shell it was left over in
        e = dict(os.environ, PATH=self.path, FAKE_SB=self.sb, FACTORY_TOML=self.toml, TMPDIR=self.sb)
        e.pop("CLAUDE_ARGS", None)
        subprocess.run(["bash", "-c", "CLAUDE_ARGS=\"'typed now'\" timeout 100 bash -c 'bash %s up store; exit $?'; exit $?"
                        % FACTORY_UP], env=e, capture_output=True, timeout=120, start_new_session=True)
        self.assertEqual(self.launched()["store"]["argv"][-1], "typed now")

    def test_one_left_over_is_dropped_behind_a_wrapper_too(self):
        code, out, err = self.at_a_terminal("timeout 100 bash %s up vault" % FACTORY_UP, CLAUDE_ARGS="'old'")
        self.assertIn("CLAUDE_ARGS is left over", err)
        self.assertNotIn("old", self.launched()["vault"]["argv"])

    def test_one_given_to_a_script_that_cron_or_ssh_runs_is_used(self):
        # the review of v21.11: the script is its session's first process, and was started with it on purpose
        script = os.path.join(self.sb, "start.sh")
        with open(script, "w") as h:
            h.write("bash %s up store\nexit $?\n" % FACTORY_UP)
        e = dict(os.environ, PATH=self.path, FAKE_SB=self.sb, FACTORY_TOML=self.toml, TMPDIR=self.sb, CLAUDE_ARGS="'the job'")
        subprocess.run(["bash", script], env=e, capture_output=True, timeout=120, start_new_session=True)
        self.assertEqual(self.launched()["store"]["argv"][-1], "the job")
        with open(script) as h:                            # and one a shell reads from its input
            text = h.read().replace("up store", "up vault")
        subprocess.run(["bash", "-s"], input=text, text=True, env=e, capture_output=True, timeout=120, start_new_session=True)
        self.assertEqual(self.launched()["vault"]["argv"][-1], "the job")

    def test_already_up_is_skipped(self):
        open(os.path.join(self.sb, "sessions"), "w").write("toy-store\n")
        code, out, err = self.run_up("up", "store")
        self.assertIn("=  store already up", out)
        self.assertEqual(self.lines("claude.log"), [])

    def test_a_missing_directory_is_loud(self):
        shutil.rmtree(os.path.join(self.root, "store"))
        code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 1)
        self.assertIn("store: directory does not exist", err)

    def test_an_unknown_name_is_refused(self):
        code, out, err = self.run_up("up", "nobody")
        self.assertEqual(code, 1)
        self.assertIn("no agent in", err)


class TestEnvs(Sandbox):
    """v2.0.0 (part 2, K2): a room's environment is built whole from the list of versions, or not at all."""

    def test_a_missing_env_is_built_from_the_list_at_the_floor(self):
        code, out, err = self.run_up("up", "builders")
        self.assertEqual(code, 0, err)
        creates = [a for a in self.lines("conda.log") if a[:1] == ["create"]]
        at = os.path.join(self.sb, "envs", "toy_builders__1")
        self.assertEqual(creates, [["create", "-y", "-q", "--copy", "-p", at, "python=3.10"]])
        with open(os.path.join(self.root, "_tools", "launch", "builders.sh")) as h:
            self.assertIn("conda activate %s" % at, h.read())
        with open(os.path.join(self.root, "_tools", "launch", "builders.runs-on")) as h:
            self.assertEqual(h.read().strip(), at)
        self.run_up("restart", "builders")
        self.assertEqual(len([a for a in self.lines("conda.log") if a[:1] == ["create"]]), 1, "built once")

    def test_an_env_that_cannot_be_built_refuses_to_start(self):
        open(os.path.join(self.sb, "conda-broken"), "w").close()
        code, out, err = self.run_up("up", "builders")
        self.assertEqual(code, 1)
        said = re.search(r"!! builders: its environment could not be built: .* as (\S+) says", err)
        self.assertTrue(said, err)
        with open(said.group(1), encoding="utf-8") as h:
            self.assertIn("no such python", h.read(), "what conda printed is in the log")
        self.assertIn("builders: not started", err)
        self.assertEqual(self.sessions(), [])
        self.assertEqual(os.listdir(os.path.join(self.sb, "envs")), [], "nothing half made is left")

    def test_an_env_the_owner_names_only_has_to_be_there(self):
        self.write_toml(roster=ROSTER.replace('env = "-"', 'env = "his_own"'))
        code, out, err = self.run_up("up", "store")
        self.assertEqual((code, "no conda environment of that name" in err), (1, True), err)
        self.make_env("his_own")
        self.assertEqual(self.run_up("up", "store")[0], 0)

    def test_envs_reports_each_and_no_env(self):
        self.make_env("toy_builders")                       # nothing the kit built, so none of a room's
        self.write_toml(roster=ROSTER + '\n[agents.readers]\ntype = "trade"\n')
        os.makedirs(os.path.join(self.root, "readers"))
        rows = lambda *a: {l.split()[0]: l.split()[-1] for l in self.run_up("envs", *a)[1].splitlines()[1:]}  # noqa: E731
        got = rows()
        self.assertEqual((got["builders"], got["readers"], got["store"]), ("missing", "missing", "env)"))
        got = rows("--create")
        self.assertEqual((got["builders"], got["readers"]), ("complete", "complete"))


class TestDownAndStatus(Sandbox):
    def up(self, *names):
        open(os.path.join(self.sb, "sessions"), "w").write("".join("toy-" + n + "\n" for n in names))

    def test_down_clean(self):
        self.up("store")
        code, out, err = self.run_up("down", "store")
        self.assertEqual(code, 0)
        self.assertIn("x  store stopped (clean)", out)

    def test_down_killed_is_reported_and_exits_2(self):
        self.up("store")
        code, out, err = self.run_up("down", "store", FAKE_EXIT="stuck")
        self.assertEqual(code, 2)
        self.assertIn("X  store KILLED after 1s", out)
        self.assertIn("killed rather than exiting cleanly", err)
        self.assertEqual(self.sessions(), [])

    def test_down_already_down(self):
        self.assertIn("=  store already down", self.run_up("down", "store")[1])

    def test_status_states(self):
        self.up("vault", "store")
        shutil.rmtree(os.path.join(self.sb, "planner"))          # v19.3 (K1): the planner, the on-demand agent
        code, out, err = self.run_up("status")
        rows = {l.split()[0]: l for l in out.splitlines()[1:]}
        self.assertEqual(rows["vault"].split()[1], "up")
        self.assertEqual(rows["builders"].split()[1], "down")
        self.assertIn("<MISSING>", rows["planner"])
        self.assertIn("millwright", rows)
        os.makedirs(os.path.join(self.sb, "planner"))
        code, out, err = self.run_up("status")
        rows = {l.split()[0]: l for l in out.splitlines()[1:]}
        self.assertEqual(rows["planner"].split()[1:3], ["on", "demand"], "v18.2 (K7): stopped on demand, never down")
        code, out, err = self.run_up("status", "store", FAKE_PANE="bash")
        self.assertEqual(out.splitlines()[1].split()[1], "shell(!)")


class TestAListReadInPieces(Sandbox):
    # the re-review of #2: `grep -q` under pipefail stopped reading at its first match, the writer took SIGPIPE, and a
    # session or env that existed read as missing. FAKE_DRIP writes the list a line at a time; the match is the first.
    def up(self, *names):
        open(os.path.join(self.sb, "sessions"), "w").write("".join("toy-" + n + "\n" for n in names))

    def test_status_sees_a_session_listed_first(self):
        self.up("vault", "store")
        code, out, err = self.run_up("status", "vault", FAKE_DRIP="1")
        self.assertEqual(out.splitlines()[1].split()[1], "up", out)

    def test_down_stops_a_session_listed_first(self):
        self.up("store", "vault")
        code, out, err = self.run_up("down", "store", FAKE_DRIP="1")
        self.assertEqual(code, 0, err)
        self.assertIn("x  store stopped (clean)", out)
        self.assertEqual(self.sessions(), ["toy-vault"])

    def test_up_skips_a_session_listed_first(self):
        self.up("store", "vault")
        code, out, err = self.run_up("up", "store", FAKE_DRIP="1")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.sessions(), ["toy-store", "toy-vault"], "no second new-session")
        self.assertEqual(self.lines("claude.log"), [])

    def test_envs_sees_an_env_listed_first(self):
        # awk buffers what it passes on, so a slow list reaches grep whole; a long one does not. Only an env that is
        # not complete is looked up in the list.
        self.make_env("his_own")
        self.write_toml(roster=ROSTER.replace('env = "-"', 'env = "his_own"'))
        code, out, err = self.run_up("envs", FAKE_PAD_ENVS="60000")
        rows = {l.split()[0]: l.split()[-1] for l in out.splitlines()[1:]}
        self.assertEqual(rows["store"], "there", out)


class TestSettings(Sandbox):
    def test_unreadable_settings_exit_1_with_the_reason(self):
        open(self.toml, "w").write("[project\n")
        code, out, err = self.run_up("status")
        self.assertEqual(code, 1)
        self.assertIn("cannot read the factory's settings", err)

    def test_a_missing_factory_toml_exits_1(self):
        code, out, err = self.run_up("status", FACTORY_TOML=os.path.join(self.sb, "absent.toml"))
        self.assertEqual(code, 1)

    def test_help_works_without_settings(self):
        code, out, err = self.run_up("--help", FACTORY_TOML=os.path.join(self.sb, "absent.toml"))
        self.assertEqual(code, 0)
        self.assertIn("usage: factory-up", out)


if __name__ == "__main__":
    unittest.main()
