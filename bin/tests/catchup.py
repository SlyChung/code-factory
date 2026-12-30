#!/usr/bin/env python3
"""v19 (K1): the catch-up a factory runs from one whole release to the next, as a test fixture, built to be reused.

A toy factory on a whole release (FROM), shaped as the first factory stands before it installs the next one (TARGET),
with its kit checkout left at FROM; the kit holds FROM, every point release since (POINTS, each with its own manifest
where it has one) and TARGET, tagged. A later whole version subclasses this with its own FROM, POINTS and TARGET, and
the same tests walk further.

The factory's files are the kit's own shapes, written as the kit writes them: each agent's settings rendered from FROM's
templates (kept beside this file, `fixtures/<FROM>/`) by `fleetsettings`, with the record `factory apply settings` keeps;
the pages with FROM's block; the subagents and skills FROM installed. Every name and value is invented.
"""
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shapes  # noqa: E402
import test_fleetkit as T  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures")

CORE = {"keeper": "vault", "conductor": "orchestrator", "assessor": "inspector", "wright": "millwright"}
TRADES = ["builders", "readers", "carvers", "weavers", "smiths", "tanners", "dyers"]
KINDS = {"carvers": "memory", "weavers": "memory", "tanners": "daemon"}
TYPES = dict(CORE, **{t: "trade" for t in TRADES})
# v19.3 (K1): the agents the kit reads: an orchestrator's table is read as retired (factory_config.RETIRED_TYPES), and the
# kit writes nothing for it, starts it never and sends it nothing; its folder and mailbox stay
LIVE = {s: k for s, k in TYPES.items() if k != "orchestrator"}
DIRS = {"keeper": "vault"}
SPACES = ("store", "ledger")

# what each type had installed at FROM besides its settings: (the kit's file, the agent's file)
INSTALLED = {
    "vault": [("agents/vault/reader.md", ".claude/agents/reader.md"),
              ("agents/vault/second-reader.md", ".claude/agents/second-reader.md"),
              ("agents/vault/skills/gap-hunt/SKILL.md", ".claude/skills/gap-hunt/SKILL.md")],
    "trade": [("agents/trade/scout.md", ".claude/agents/scout.md"),
              ("agents/trade/test-maker.md", ".claude/agents/test-maker.md"),
              ("agents/trade/skills/tests-stage/SKILL.md", ".claude/skills/tests-stage/SKILL.md")],
    "inspector": [("agents/trade/scout.md", ".claude/agents/scout.md")],
}

TOML = """# the toy factory, as it stands on {release}
[project]
name = "Toyworks"
root = "{root}"
kit_release = "{release}"
timezone = "Europe/Paris"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "correspondence"

[mail]
wo_prefix = "wo"

[gate]
meter_file = "{root}/usage/meter.json"

[ops]
managed_settings = "{root}/etc/managed-settings.json"
dispatch_dir = "{root}/lib/code-factory"
seal_bin = "{root}/sbin/fleet-seal"
system_python = "{python}"
"""


def agents_toml():
    out = []
    for stem, kind in TYPES.items():
        out.append('[agents.%s]\ntype = "%s"\ndir = "%s"\n' % (stem, kind, DIRS.get(stem, stem)))
        if kind == "trade":
            out.append("context = 150000\n")
        if stem in KINDS:
            out.append('kind = "%s"\n' % KINDS[stem])
    # v2.0.0 (part 2, K1): the two spaces the board's tasks name, in the room of the agent every one of them is of
    # part 3: these factories were begun before orders had copies of their own; a day with them is test_v2_0_0_merging's
    out += ['[spaces.%s]\nroom = "builders"\nown_copies = false\n' % name for name in SPACES]
    return "\n" + "\n".join(out)


def real_kit_path():
    """In-process readers come from this repository's bin/ and hooks/, the same code as the toy kit's TARGET: a toy kit
    is deleted with its test, and a module imported from it would stay cached for the next."""
    for p in (os.path.join(T.KIT, "hooks"), os.path.join(T.KIT, "bin")):
        if p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)


real_kit_path()
import names  # noqa: E402


class Factory(T.Kit):
    """The kit and the factory as they stand the day before the install."""

    FROM = "v2.18.0"
    POINTS = ["v2.18.%d" % n for n in range(1, 8)]
    TARGET = "v2.19.0"
    BEFORE = ["v2.16.0", "v2.17.0"]                 # whole releases installed before FROM, as the installs record has them

    @property
    def walk(self):
        return self.POINTS + [self.TARGET]

    @shapes.built_once("tmp")
    def setUp(self):
        super().setUp()
        with open(self.toml, "w") as h:
            h.write(TOML.format(root=self.root, release=self.FROM, python=sys.executable) + agents_toml())
        for stem in TYPES:
            os.makedirs(self.P(DIRS.get(stem, stem)), exist_ok=True)
        for name in SPACES:                 # a repository with no commit yet
            for part in ("objects", "refs/heads"):
                os.makedirs(self.P("builders/%s/.git/%s" % (name, part)), exist_ok=True)
            with open(self.P("builders/%s/.git/HEAD" % name), "w") as h:
                h.write("ref: refs/heads/main\n")
        # the pages a skill or a page block renders from; the server; the monitor's letter sources, which the install's
        # holds read when it converts the board (v19.1)
        for part in ("method", "mail", "factory_mcp", "monitor"):
            shutil.copytree(os.path.join(T.KIT, part), os.path.join(self.kit, part),
                            ignore=shutil.ignore_patterns("tests", "test", "__pycache__", "node_modules", "sample*"))
        with open(os.path.join(self.kit, "CHANGELOG.md"), "w", encoding="utf-8") as h:
            h.write(T.toy_changelog())
        with open(os.path.join(self.kit, ".gitignore"), "w") as h:     # the readers run from the toy kit write these
            h.write("__pycache__/\n")
        # FROM's templates and files over the current kit's, for the commits up to FROM
        current = self.swap_in(os.path.join(FIXTURES, self.FROM))
        for release in self.BEFORE + [self.FROM]:
            self.commit(release)
        self.render_from()
        self.swap_back(current)
        for release in self.walk:
            manifest = os.path.join(T.HERE, "fixtures", "upgrades", release + ".toml")
            if os.path.isfile(manifest):
                with open(manifest) as h:
                    self.commit(release, manifest=True, text=h.read())
            else:
                self.commit(release)
        # the planner's folder, as `factory init` made it (its table is the kit's own: the settings name none)
        self.run_kit("import fleetagent\n"
                     "a = config.agents[config.planner]\n"
                     "for _, do, _ in fleetagent.plan_new(config, 'planner', config.planner, config.at_root(a['dir']), False,"
                     " a['model'], a['context']):\n"
                     "    do()\n")
        self.git("checkout", "-q", "--detach", self.FROM)          # where the factory's checkout stands
        self.installs_record()

    # ------------------------------------------------------------ FROM's kit in the toy checkout
    def swap_in(self, fixture):
        """Copy fixture's files over the toy kit's; -> {rel: the bytes they replaced} to put back."""
        saved = {}
        for d, _, files in os.walk(fixture):
            for n in files:
                src = os.path.join(d, n)
                rel = os.path.relpath(src, fixture)
                dest = os.path.join(self.kit, rel)
                try:                            # v19.3: a file the kit has since retired is FROM's alone, then gone
                    with open(dest, "rb") as h:
                        saved[rel] = h.read()
                except FileNotFoundError:
                    saved[rel] = None
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(src, dest)
        return saved

    def swap_back(self, saved):
        for rel, data in saved.items():
            if data is None:
                os.remove(os.path.join(self.kit, rel))
                continue
            with open(os.path.join(self.kit, rel), "wb") as h:
                h.write(data)

    def run_kit(self, code):
        """Run code with the toy kit's bin/ and hooks/ on the path and this factory's settings: the kit's own readers."""
        prelude = ("import json, os, sys; sys.path[:0] = [%r, %r]\nimport factory_config\nconfig = factory_config.load(%r)\n"
                   % (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks"), self.toml))
        r = subprocess.run([sys.executable, "-c", prelude + code], capture_output=True, text=True,
                           env=dict({k: v for k, v in os.environ.items() if k != "CLAUDECODE"}, FACTORY_TOML=self.toml,
                                    PYTHONDONTWRITEBYTECODE="1"),
                           timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def render_from(self):
        """Each agent as FROM left it: its one import, its settings as `factory apply settings` wrote them with the
        record it keeps, the subagents and skills FROM installed, and its page with FROM's block."""
        for stem, kind in TYPES.items():
            d = self.P(DIRS.get(stem, stem))
            os.makedirs(os.path.join(d, ".claude"), exist_ok=True)
            with open(os.path.join(d, "CLAUDE.md"), "w") as h:
                h.write("@%s/%s.md\n" % (self.P("vault/_roots"), stem))
            with open(self.P("vault/_roots/%s.md" % stem), "w") as h:
                h.write("# %s\n\n## This factory\n\n| | |\n| --- | --- |\n| **Kit** | `kit` |\n\n"
                        "## What you own\n\nThe %s's own work.\n" % (stem, kind))
            for src, dest in INSTALLED.get(kind, []):
                os.makedirs(os.path.dirname(os.path.join(d, dest)), exist_ok=True)
                shutil.copyfile(os.path.join(self.kit, src), os.path.join(d, dest))
        self.run_kit(
            "import fleetsettings, fleetagent\n"
            "for stem in config.agents:\n"
            "    if stem not in %r: continue   # FROM's agents alone (a later kit implies one FROM never had)\n"
            "    want = fleetsettings.desired(config, stem)\n"
            "    path = fleetsettings.settings_path(config, stem)\n"
            "    open(path, 'w').write(fleetsettings.text_of(want))\n"
            "    fleetsettings.write_record(config, stem, want)\n"
            "fleetagent.render_pages(config, apply=True)\n" % sorted(TYPES))

    def installs_record(self):
        """installs.jsonl and applied.json as FROM's verify left them."""
        os.makedirs(self.P("_tools/fleet"), exist_ok=True)
        lines, prev = [], "v2.15.0"
        for i, release in enumerate(self.BEFORE + [self.FROM]):
            lines.append({"at": "2026-11-%02dT09:00:00+01:00" % (7 + 7 * i), "day": "2026-11-%02d" % (7 + 7 * i),
                          "from": prev, "release": release, "releases": [release], "commit": str(i) * 12,
                          "downgrade": False})
            prev = release
        with open(self.P("_tools/fleet/installs.jsonl"), "w") as h:
            for line in lines:
                h.write(json.dumps(line) + "\n")
        with open(self.P("_tools/fleet/applied.json"), "w") as h:
            json.dump({"release": self.FROM, "releases": [self.FROM], "from": self.BEFORE[-1], "commit": "2" * 12,
                       "downgrade": False, "pending": False, "pages": []}, h)

    # ------------------------------------------------------------ reading what happened
    def records(self):
        with open(self.P("_tools/fleet/installs.jsonl")) as h:
            return [json.loads(l) for l in h if l.strip()]

    def plan_lines(self, out):
        """The plan's window and already-in-place lines: [(stem, path relative to the root, what, already in place)]."""
        found = []
        for line in out.splitlines():
            parts = line.split()
            if line.startswith("    ") and len(parts) >= 3 and parts[1].startswith(self.root) and parts[0] in TYPES:
                found.append((parts[0], os.path.relpath(parts[1], self.root),
                              line.split("  (", 1)[-1] if "  (" in line else line.split("already as asked", 1)[-1],
                              "already as asked" in line))
        return found

    def settings_of(self, stem):
        with open(os.path.join(self.P(DIRS.get(stem, stem)), ".claude", "settings.json")) as h:
            return json.load(h)

    def do_the_window(self, out):
        """What the millwright does inside the window: each file the window lists that the kit gives whole (same_as),
        copied from the kit. The settings are never its: the install wrote them."""
        import tomllib
        for release in self.walk:
            path = os.path.join(self.kit, "upgrades", release + ".toml")
            if not os.path.isfile(path):
                continue
            with open(path, "rb") as h:
                manifest = tomllib.load(h)
            for c in manifest.get("change", []):
                if c["check"] != "same_as":
                    continue
                kind = c["agents"].split(":", 1)[1]
                for stem, k in TYPES.items():
                    if k != kind:
                        continue
                    dest = c["path"].replace("{dir}", self.P(DIRS.get(stem, stem)))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    shutil.copyfile(os.path.join(self.kit, c["expect"]), dest)


# ---------------------------------------------------------------- a running factory: the board, the mail, the records
TOY_VAULT = os.path.join(HERE, "vaults", "toy")
HOUR, DAY = 3600.0, 86400.0
CHATS = ["claude_%s" % n for n in ("alpha", "beta", "gamma", "delta", "sigma", "omega", "kappa", "lambda", "theta",
                                     "zeta", "iota")] + ["claude_design"]
SCRIPT = "claude_nightly"            # a project's own script, signing under a chat-shaped name: no agent, not the owner
WORKING = 112                        # the working goal's tasks the kit generates, besides the toy's own
TOP = 566                            # the newest work order's number
WORKING_GOAL = "p1-relay2"            # the working goal: another prefix than its tasks' (the clock's)
RERUN = "wo%d" % TOP                # F's order, which the rerun names


def note(kind, tid, goal, state, rank, extra="", title=None, waits=(), component="store"):
    return ("---\ntype: %s\nid: %s\ngoal: \"[[%s]]\"\ncomponent: %s\nwaits_for: [%s]\nrank: %d\nstate: %s\n%s"
            "replaces: []\ntags: [%s]\n---\n\n# %s · %s\n\n## Requirements\n\n- %s holds. ^%s-r1\n"
            % (kind, tid, goal, component, ", ".join('"[[%s]]"' % w for w in waits), rank, state, extra, kind, tid,
               title or "Step %s" % tid, title or tid, names.short(tid)))


class Running(Factory):
    """The factory on the day it installs: its board, work in flight, mail, run queue and records, then the install.
    Orders in flight (each a work order the orchestrator filed in its trade's mailbox):

      A  TOP-5  p1-t20-builders  builders  nothing back yet                                    -> tests out
      G  TOP-6  p1-t19-builders  weavers   nothing back yet: weavers' free order               -> tests out
      B  TOP-4  p1-t21-builders  readers   tests reported (its Order line in capitals), accepted -> code out
      C  TOP-3  p1-t22-builders  carvers   tests reported, with the inspector                  -> tests with the inspector
      D  TOP-2  p1-t23-builders  smiths    a done letter from before the typed lines           -> the orchestrator's to place
      E  TOP-1  p1-t24-builders  weavers   tests out; the trade's question to the inspector, owed, names it
      F  TOP    p1-t25-builders  tanners   tests out; the rerun the inspector asked for waits on the owner
      old orders under ten, finished long ago (their tasks done): no record
    """

    @shapes.built_once("tmp")
    def setUp(self):
        super().setUp()
        self.T0 = __import__("time").time()
        os.makedirs(self.P("usage"), exist_ok=True)              # the meter the monitor keeps: the gate open
        with open(self.P("usage/meter.json"), "w") as h:
            json.dump({"used_percentage": 42.0, "resets_at": self.T0 + 4 * DAY, "observed_at": self.T0 - 60}, h)
        self.shape_vault()
        self.shape_mail()
        self.shape_runs()
        self.shape_records()

    def at(self, hours_ago):
        return self.T0 - hours_ago * HOUR

    def put(self, rel, text, hours_ago=1.0):
        path = self.P(rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(text)
        os.utime(path, (self.at(hours_ago), self.at(hours_ago)))
        return path

    def letter(self, box, name, header, body="Body.\n", hours_ago=1.0):
        return self.put("correspondence/%s/%s" % (box, name), "".join("**%s:** %s\n" % kv for kv in header) + "\n" + body,
                        hours_ago)

    def vnote(self, rel, text):
        self.put("vault/" + rel, text, hours_ago=48)

    # ------------------------------------------------------------ the board
    def shape_vault(self):
        for name in os.listdir(TOY_VAULT):
            if name in ("_roots", "CLAUDE.md"):           # the vault agent's own import stays
                continue
            src, dest = os.path.join(TOY_VAULT, name), self.P("vault/" + name)
            (shutil.copytree if os.path.isdir(src) else shutil.copyfile)(src, dest)
        # each goal its own prefix, every task the clock's: a task's goal is its goal: line alone, never its ID
        os.rename(self.P("vault/Board/Goals/p1-clock2.md"), self.P("vault/Board/Goals/%s.md" % WORKING_GOAL))
        for d, _, files in os.walk(self.P("vault")):
            for n in files:
                if n.endswith(".md"):
                    path = os.path.join(d, n)
                    with open(path) as h:
                        text = h.read()
                    if "p1-clock2" in text:
                        with open(path, "w") as h:
                            h.write(text.replace("p1-clock2", WORKING_GOAL))
        def g(rel):
            with open(self.P("vault/" + rel)) as h:
                return h.read()
        t5 = g("Board/Tasks/p1-t5-builders.md").replace("2026-10-30-store-wo9-checkpoint-interval",
                                                  "2026-11-22-builders-t5-checkpoint-interval")
        self.vnote("Board/Tasks/p1-t5-builders.md", t5)
        # the accomplished goal: nothing left undone. Its two carried forward:: lines each name a requirement that
        # exists: one on a task now the working goal's (done; its ID keeps the old goal's prefix), one on an open task
        # of a planned goal
        g1 = g("Board/Goals/p1-clock1.md").replace(
            "## Tasks\n",
            "carried forward:: [[p1-t7-builders]]-`r1`, the side-by-side run\n"
            "carried forward:: [[p1-t40-builders]]-`r1`, waits on the gauge\n\n## Tasks\n")
        self.vnote("Board/Goals/p1-clock1.md", g1)
        self.vnote("Board/Tasks/p1-t7-builders.md", note("chore", "p1-t7-builders", WORKING_GOAL, "done", 3))
        # the working goal: the toy's tasks, the orders in flight, a claimed task with no order, a held one, one
        # proposed done by rulings alone, the owner's two chores, and over a hundred more waiting on them
        flight = {"p1-t19-builders": 560, "p1-t20-builders": 561, "p1-t21-builders": 562, "p1-t22-builders": 563, "p1-t23-builders": 564,
                  "p1-t24-builders": 565, "p1-t25-builders": 566}
        tasks = ["p1-t3-builders", "p1-t4-builders", "p1-t5-builders", "p1-t6-builders", "p1-t7-builders"]
        for i, (tid, n) in enumerate(sorted(flight.items())):
            self.vnote("Board/Tasks/%s.md" % tid, note("chore", tid, WORKING_GOAL, "claimed", 10 + i,
                                                        extra="orders: [WO-%d]\n" % n))
            tasks.append(tid)
        self.vnote("Board/Tasks/p1-t26-builders.md", note("chore", "p1-t26-builders", WORKING_GOAL, "claimed", 20))
        self.vnote("Board/Tasks/p1-t27-builders.md", note(
            "chore", "p1-t27-builders", WORKING_GOAL, "held", 21,
            extra='orders: []\nholds: ["[[2026-11-25-conductor-t27-ruling]]"]\n'))
        self.vnote("Board/Tasks/p1-t28-builders.md", note("chore", "p1-t28-builders", WORKING_GOAL, "proposed done", 22,
                                                    extra="orders: []\n"))
        # the owner's chores: open, waiting on a task not done and ranked before the open tasks; and held
        self.vnote("Board/Tasks/p1-t30-builders.md", note("chore", "p1-t30-builders", WORKING_GOAL, "open", 0, extra="orders: []\n",
                                                    component="owner", waits=["p1-t20-builders"]))
        self.vnote("Board/Tasks/p1-t31-builders.md", note(
            "chore", "p1-t31-builders", WORKING_GOAL, "held", 23, component="owner",
            extra='orders: []\nholds: ["[[2026-11-26-conductor-t31-the-signing-key]]"]\n'))
        tasks += ["p1-t30-builders", "p1-t31-builders"]
        # an open task ranked first whose only wait is the owner's step, ticked (the review of #41)
        self.vnote("Board/Tasks/p1-t32-builders.md", note("chore", "p1-t32-builders", WORKING_GOAL, "open", 0,
                                                    waits=["setup:fence-key"]))
        tasks.append("p1-t32-builders")
        tasks += ["p1-t26-builders", "p1-t27-builders", "p1-t28-builders"]
        for k in range(WORKING):
            tid = "p1-t%d-builders" % (100 + k)
            self.vnote("Board/Tasks/%s.md" % tid, note("chore", tid, WORKING_GOAL, "planned", 100 + k,
                                                        waits=[sorted(flight)[k % len(flight)]]))
            tasks.append(tid)
        g2 = g("Board/Goals/%s.md" % WORKING_GOAL).replace("- [[p1-t3-builders]] · [[p1-t4-builders]] · [[p1-t5-builders]]",
                                                            "- " + " · ".join("[[%s]]" % t for t in tasks))
        g2 = g2.replace("## Tasks", "setup::\n  - owner: install the fence key · fence-key · done 2026-11-20\n\n## Tasks", 1)
        self.vnote("Board/Goals/%s.md" % WORKING_GOAL, g2)
        # the planned goals, one of whose tasks the accomplished goal's line names
        for gid, after, first in (("p1-gauge3", WORKING_GOAL, 40), ("p1-gauge4", "p1-gauge3", 50)):
            self.vnote("Board/Goals/%s.md" % gid, g2.replace(WORKING_GOAL, gid).replace("state: working", "state: planned")
                       .replace('after: ["[[p1-clock1]]"]', 'after: ["[[%s]]"]' % after)
                       .replace("started: 2026-10-21\n", "")
                       .replace("setup::\n  - owner: install the fence key · fence-key · done 2026-11-20\n\n", "")
                       .split("## Tasks")[0] + "## Tasks\n\n- " + " · ".join("[[p1-t%d-builders]]" % (first + i) for i in range(3)) + "\n")
            for i in range(3):
                tid = "p1-t%d-builders" % (first + i)
                self.vnote("Board/Tasks/%s.md" % tid, note("chore", tid, gid, "open" if tid == "p1-t40-builders" else "planned",
                                                            i + 1))
        subprocess.run(["git", "-C", self.P("vault"), "init", "-q"], check=True)
        subprocess.run(["git", "-C", self.P("vault"), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A"],
                       check=True)
        subprocess.run(["git", "-C", self.P("vault"), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit",
                        "-q", "-m", "the vault"], check=True)

    # ------------------------------------------------------------ the mail
    def shape_mail(self):
        for stem in TYPES:
            box = "issues" if stem == "wright" else stem
            os.makedirs(self.P("correspondence/%s/handled" % box), exist_ok=True)
        for box in ["owner", "masons"] + CHATS:          # masons: carvers' old name, beside the new one
            os.makedirs(self.P("correspondence/%s/handled" % box), exist_ok=True)
        wo = lambda n: "wo%d" % n          # noqa: E731
        orders = {560: ("p1-t19-builders", "weavers"), 561: ("p1-t20-builders", "builders"), 562: ("p1-t21-builders", "readers"), 563: ("p1-t22-builders", "carvers"),
                  564: ("p1-t23-builders", "smiths"), 565: ("p1-t24-builders", "weavers"), 566: ("p1-t25-builders", "tanners")}
        for n, (task, trade) in orders.items():
            where = trade if n in (560, 561, 565, 566) else trade + "/handled"
            self.letter(where, "2026-11-2%d-conductor-%s-the-work.md" % (n % 7, wo(n)),
                        [("From", "conductor"), ("To", trade), ("Asking for", "a work package: the tests stage"),
                         ("Task", task)], hours_ago=60 - (n - 561) * 4)
        # B: tests in, its Order line in capitals, and accepted; the verdict still in the orchestrator's inbox
        self.letter("conductor/handled", "2026-11-26-readers-%s-done-tests.md" % wo(562),
                    [("From", "readers"), ("To", "conductor"), ("Asking for", "awareness, no action"), ("Task", "p1-t21-builders"),
                     ("Order", wo(562).upper()), ("Stage", "tests"), ("Commit", "b2b2b2b")], hours_ago=30)
        self.letter("conductor", "2026-11-26-assessor-t21-tests-accepted.md",
                    [("From", "assessor"), ("To", "conductor"), ("Asking for", "awareness, no action"),
                     ("Task", "p1-t21-builders"), ("Verdict", "tests accepted"), ("Commit", "b2b2b2b")], hours_ago=28)
        # C: tests in, with the inspector; D: a done letter before the typed lines
        self.letter("conductor/handled", "2026-11-27-carvers-%s-done-tests.md" % wo(563),
                    [("From", "carvers"), ("To", "conductor"), ("Asking for", "awareness, no action"), ("Task", "p1-t22-builders"),
                     ("Order", wo(563)), ("Stage", "tests"), ("Commit", "c3c3c3c")], hours_ago=20)
        self.letter("conductor/handled", "2026-11-27-smiths-%s-done.md" % wo(564),
                    [("From", "smiths"), ("To", "conductor"), ("Asking for", "awareness, no action")], "Tests in.\n",
                    hours_ago=18)
        # E: the trade's question to the inspector, owed a reply, naming its order
        self.letter("assessor", "2026-11-28-weavers-%s-which-fixture.md" % wo(565),
                    [("From", "weavers"), ("To", "assessor"), ("Asking for", "a reply"), ("Task", "p1-t24-builders")], hours_ago=6)
        # old orders, finished long ago: their work orders and done letters in handled/, their tasks done (the toy's)
        for n, task in ((3, "p1-t1-builders"), (7, "p1-t2-builders"), (8, "p1-t2-builders")):
            self.letter("builders/handled", "2026-10-0%d-conductor-%s-the-old-work.md" % (n, wo(n)),
                        [("From", "conductor"), ("To", "builders"), ("Asking for", "a work package: the tests stage"),
                         ("Task", task)], hours_ago=1200 - n)
        # done reports and verdicts from the last days, in mailboxes and handled/ (twenty to fifty a day)
        for i in range(40):
            box = "conductor" if i % 2 else "conductor/handled"
            self.letter(box, "2026-11-2%d-assessor-t%d-done-accepted-%d.md" % (i % 8, 1 + i % 2, i),
                        [("From", "assessor"), ("To", "conductor"), ("Asking for", "awareness, no action"),
                         ("Task", "p1-t%d-builders" % (1 + i % 2)), ("Verdict", "done accepted"), ("Commit", "a%06d" % i)],
                        hours_ago=24 + i)
        # a letter under the old name; the script's letters to agents, one naming an order in flight
        self.letter("masons", "2026-11-20-conductor-old-name-letter.md",
                    [("From", "conductor"), ("To", "masons"), ("Asking for", "awareness, no action")], hours_ago=200)
        self.letter("assessor", "2026-11-28-%s-%s-nightly-run.md" % (SCRIPT, wo(561)),
                    [("From", SCRIPT), ("To", "assessor"), ("Asking for", "a reply"), ("Task", "p1-t20-builders")], hours_ago=5)
        self.letter("conductor", "2026-11-28-%s-%s-nightly-report.md" % (SCRIPT, wo(561)),
                    [("From", SCRIPT), ("To", "conductor"), ("Asking for", "awareness, no action"), ("Task", "p1-t20-builders")],
                    "The nightly run passed.\n", hours_ago=5)
        # the rest of the fifty waiting in the orchestrator's mailbox: the trades' notes
        waiting = len(self.box("conductor"))
        for i in range(50 - waiting):
            trade = TRADES[i % len(TRADES)]
            self.letter("conductor", "2026-11-28-%s-a-note-%02d.md" % (trade, i),
                        [("From", trade), ("To", "conductor"), ("Asking for", "awareness, no action")], hours_ago=2 + i)
        # ten package folders from two months ago in the inspector's mailbox, no cover letter
        for i in range(10):
            folder = self.P("correspondence/assessor/2026-09-%02d-conductor-package-%d" % (10 + i, i))
            os.makedirs(folder)
            self.put(os.path.relpath(os.path.join(folder, "page.md"), self.root), "# a page\n", hours_ago=24 * 60)
        # questions waiting on a design session, whose mailbox has unread letters days old
        for i in range(3):
            self.letter("claude_design", "2026-11-2%d-keeper-question-%d.md" % (i, i),
                        [("From", "keeper"), ("To", "claude_design"), ("Asking for", "a decision")], hours_ago=72 + i)
        # the letters holding p1-t27-builders and the owner's held chore, p1-t31-builders
        self.letter("owner", "2026-11-26-conductor-t31-the-signing-key.md",
                    [("From", "conductor"), ("To", "owner"), ("Asking for", "a decision"), ("Task", "p1-t31-builders")],
                    hours_ago=80)
        self.letter("owner", "2026-11-22-builders-t5-checkpoint-interval.md",
                    [("From", "builders"), ("To", "owner"), ("Asking for", "a decision: the checkpoint interval"),
                     ("Task", "p1-t5-builders")], hours_ago=150)
        self.letter("owner", "2026-11-25-conductor-t27-ruling.md",
                    [("From", "conductor"), ("To", "owner"), ("Asking for", "a decision"), ("Task", "p1-t27-builders")],
                    hours_ago=90)

    def box(self, rel):
        d = self.P("correspondence/" + rel)
        return sorted(n for n in os.listdir(d) if n.endswith(".md")) if os.path.isdir(d) else []

    # ------------------------------------------------------------ the run queue
    def shape_runs(self):
        """Requests numbered past 200, their verdicts in handled/; F's rerun waiting on the owner."""
        queue = self.P("correspondence/runs")
        os.makedirs(os.path.join(queue, "handled"), exist_ok=True)
        lines = []
        for n in range(1, 205):
            rid = "2026-11-%02d-tanners-%s-run-%03d" % (1 + n % 27, RERUN, n)
            self.put("correspondence/runs/handled/%s.md" % rid, self.request("tanners", "p1-t25-builders", "the suite",
                                                                             wo="566"), 24 * 30 - n)
            self.put("correspondence/runs/handled/%s.verdict.md" % rid,
                     "**Verdict:** ran, exit 0\n**When:** %s\n**By:** owner\n**Fingerprint:** %s\n**Number:** run%d\n"
                     % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.at(24 * 30 - n) + 600)), "f" * 16, n),
                     24 * 30 - n)
            lines.append({"n": n, "id": rid, "seen": self.at(24 * 30 - n), "batch": None})
        rid = "2026-11-28-tanners-%s-the-rerun" % RERUN
        self.put("correspondence/runs/%s.md" % rid, self.request("tanners", "p1-t25-builders", "the rerun the inspector asked for",
                                                              wo="566"), 3)
        lines.append({"n": 205, "id": rid, "seen": self.at(3), "batch": None})
        os.makedirs(self.P("_tools/fleet"), exist_ok=True)
        with open(self.P("_tools/fleet/run-numbers.jsonl"), "w") as h:
            for line in lines:
                h.write(json.dumps(line) + "\n")

    def request(self, sender, task, purpose, wo=None):
        """A run request as a trade writes it (test_fleetruns' own shape), from that trade's folder."""
        import getpass
        import test_fleetruns as R
        return R.request(task=task, wo=wo if wo is not None else "none", sender=sender, purpose=purpose,
                         cwd=self.P(sender), user=getpass.getuser())

    # ------------------------------------------------------------ the watch record
    def shape_records(self):
        """A poke log of about 3 MB, about 7,000 first reads, a few hundred compactions; all before the install."""
        watch = self.P("_tools/watch")
        os.makedirs(watch, exist_ok=True)
        with open(os.path.join(watch, "pokes.jsonl"), "w") as h:
            size, i = 0, 0
            while size < 3 * 1024 * 1024:
                line = json.dumps({"kind": "poke", "agent": TRADES[i % len(TRADES)], "letter": "2026-10-%02d-x-%d.md"
                                   % (1 + i % 28, i), "t": self.at(24 * 30) + i}) + "\n"
                h.write(line)
                size, i = size + len(line), i + 1
        with open(os.path.join(watch, "reads.jsonl"), "w") as h:
            for i in range(7000):
                h.write(json.dumps({"agent": TRADES[i % len(TRADES)], "letter": "2026-10-%02d-x-%d.md" % (1 + i % 28, i),
                                    "first_read": "2026-10-%02dT10:00:00Z" % (1 + i % 28)}) + "\n")
        with open(os.path.join(watch, "compactions.jsonl"), "w") as h:
            for i in range(300):
                h.write(json.dumps({"t": self.at(24 * 20) + i * 600, "agent": TRADES[i % len(TRADES)], "type": "trade",
                                    "trigger": "auto", "inbox": i % 3, "running": 0}) + "\n")

    # ------------------------------------------------------------ the install, and `factory up` with fakes
    def install(self):
        """`factory apply kit TARGET --yes`, the window's work, `factory verify`. -> the install's output."""
        code, out = self.kit_cmd(self.TARGET, "--yes")
        self.assertEqual(code, 0, out)
        self.do_the_window(out)
        code, said = self.kit_cmd("verify")
        self.assertEqual(code, 0, "\n".join(l for l in said.splitlines() if "FAIL" in l)[-2000:])
        return out

    def up_fakes(self):
        """tmux, conda and claude as test_factory_up has them (a session is a line in a file), and the launcher's own
        settings for a test; tmux also opens a listener at the server's address when FAKE_LISTEN is set."""
        import test_factory_up as U
        self.sb = os.path.join(self.tmp, "sb")
        bin_ = os.path.join(self.sb, "fakebin")
        for d in (bin_, os.path.join(self.sb, "envs"), os.path.join(self.sb, "condabase", "etc", "profile.d")):
            os.makedirs(d, exist_ok=True)
        with open(os.path.join(self.sb, "condabase", "etc", "profile.d", "conda.sh"), "w") as h:
            h.write('conda() { if [ "$1" = activate ]; then export FAKE_ENV="$2"; else command conda "$@"; fi; }\n')
        for name, text in (("tmux", U.FAKE_TMUX), ("conda", U.FAKE_CONDA), ("claude", U.FAKE_CLAUDE)):
            with open(os.path.join(bin_, name), "w") as h:
                h.write(text)
            os.chmod(os.path.join(bin_, name), 0o755)
        listen = os.path.join(self.sb, "listen")
        os.makedirs(listen)
        with open(os.path.join(listen, "tmux"), "w") as h:
            h.write('#!/bin/sh\n'
                    'if [ "$1" = new-session ] && [ -n "$FAKE_LISTEN" ]; then\n'
                    '  case "$*" in *-mcp\\ *) python3 -c "import socket,sys,time\n'
                    's=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)\n'
                    "s.bind(('127.0.0.1', int(sys.argv[1]))); s.listen(5); time.sleep(6)\" \"$FAKE_LISTEN\" "
                    '>/dev/null 2>&1 & ;; esac\nfi\nexec %s "$@"\n' % os.path.join(bin_, "tmux"))
        os.chmod(os.path.join(listen, "tmux"), 0o755)
        self.up_path = os.pathsep.join([listen, bin_, os.environ["PATH"]])
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace("\n[ops]\n", '\n[ops]\nconda_envs_dir = "%s"\n' % os.path.join(self.sb, "envs"))
                    + "\n[launcher]\nstagger_seconds = 0\nstop_timeout_seconds = 1\n")

    def factory_up(self, *args, **env):
        """The kit's own `factory up` (bin/factory-up), on this factory, with the fakes. -> (code, stdout, stderr)."""
        e = dict(os.environ, PATH=self.up_path, FAKE_SB=self.sb, FACTORY_TOML=self.toml, TMPDIR=self.sb)
        for inherited in ("CLAUDE_ARGS", "CLAUDE_CODE_PLUGIN_DIRS", "FACTORY_MONITOR_SOCKET",
                          "FACTORY_ACTIVITY_PATHS"):
            e.pop(inherited, None)
        e.update(env)
        r = subprocess.run(["bash", os.path.join(T.KIT, "bin", "factory-up")] + list(args), capture_output=True,
                           text=True, env=e, timeout=180)
        return r.returncode, r.stdout, r.stderr

    def sessions(self):
        path = os.path.join(self.sb, "sessions")
        if not os.path.exists(path):
            return []
        with open(path) as h:
            return h.read().split()
