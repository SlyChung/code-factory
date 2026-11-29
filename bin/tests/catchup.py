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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetkit as T  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures")

CORE = {"keeper": "vault", "conductor": "orchestrator", "assessor": "inspector", "wright": "millwright"}
TRADES = ["builders", "readers", "carvers", "weavers", "smiths", "tanners", "dyers"]
KINDS = {"carvers": "memory", "weavers": "memory", "tanners": "daemon"}
TYPES = dict(CORE, **{t: "trade" for t in TRADES})
DIRS = {"keeper": "vault"}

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
    return "\n" + "\n".join(out)


class Factory(T.Kit):
    """The kit and the factory as they stand the day before the install."""

    FROM = "v18"
    POINTS = ["v18.%d" % n for n in range(1, 8)]
    TARGET = "v19"
    BEFORE = ["v16", "v17"]                 # whole releases installed before FROM, as the installs record has them

    @property
    def walk(self):
        return self.POINTS + [self.TARGET]

    def setUp(self):
        super().setUp()
        with open(self.toml, "w") as h:
            h.write(TOML.format(root=self.root, release=self.FROM, python=sys.executable) + agents_toml())
        for stem in TYPES:
            os.makedirs(self.P(DIRS.get(stem, stem)), exist_ok=True)
        for part in ("method", "mail", "factory_mcp"):      # the pages a skill or a page block renders from; the server
            shutil.copytree(os.path.join(T.KIT, part), os.path.join(self.kit, part),
                            ignore=shutil.ignore_patterns("tests", "__pycache__"))
        shutil.copyfile(os.path.join(T.KIT, "CHANGELOG.md"), os.path.join(self.kit, "CHANGELOG.md"))
        with open(os.path.join(self.kit, ".gitignore"), "w") as h:     # the readers run from the toy kit write these
            h.write("__pycache__/\n")
        # FROM's templates and files over the current kit's, for the commits up to FROM
        current = self.swap_in(os.path.join(FIXTURES, self.FROM))
        for release in self.BEFORE + [self.FROM]:
            self.commit(release)
        self.render_from()
        self.swap_back(current)
        for release in self.walk:
            manifest = os.path.join(T.KIT, "upgrades", release + ".toml")
            if os.path.isfile(manifest):
                with open(manifest) as h:
                    self.commit(release, manifest=True, text=h.read())
            else:
                self.commit(release)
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
                with open(dest, "rb") as h:
                    saved[rel] = h.read()
                shutil.copyfile(src, dest)
        return saved

    def swap_back(self, saved):
        for rel, data in saved.items():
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
            "    want = fleetsettings.desired(config, stem)\n"
            "    path = fleetsettings.settings_path(config, stem)\n"
            "    open(path, 'w').write(fleetsettings.text_of(want))\n"
            "    fleetsettings.write_record(config, stem, want)\n"
            "fleetagent.render_pages(config, apply=True)\n")

    def installs_record(self):
        """installs.jsonl and applied.json as FROM's verify left them."""
        os.makedirs(self.P("_tools/fleet"), exist_ok=True)
        lines, prev = [], "v15"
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
