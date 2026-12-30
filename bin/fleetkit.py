"""fleetkit.py -- `fleet-apply kit vN` and `fleet-apply kit verify`: installing a kit release. Standard library only.

Called by fleet-apply inside fleetlib.run_script, so the CLAUDECODE refusal and the run log already apply:
    body(argv, ctx, config)   argv is everything after `kit`; config is a factory_config.Config.
Raises fleetlib.Refused (exit 2, nothing changed) or fleetlib.Failed (exit 1).

`kit vN`, in order; every check runs before anything changes:
  1. the kit is a git checkout with no tracked changes, and tag vN exists; when the checkout is not at vN, the run is
     handed to vN's own installer, exported from its tag, which does everything below (v16: an older installer never
     judges a newer release's manifest)
  2. the release's manifest, upgrades/vN.toml read from the tag (optional), parses, and every path it names
     expands inside the project root and outside what no window may open
  3. the plan is printed; `y` (or --yes) to go on
  4. the kit checks out vN (detached)
  5. the release's hooks/ are pinned for this factory (fence.pin_dir, <tools_dir>/hooks): the fence it runs, whatever
     release the kit checkout moves to later
  6. root-owned parts, each only if it differs from what is installed, by sudo: the dispatcher and the registry of
     factories in ops.dispatch_dir, the managed settings (one fixed entry for every factory on the machine: the
     dispatcher; and the refusal of the fleet commands), this factory's append-only seal command, and its merge
     trigger (V7): post-commit and post-merge in <dispatch_dir>/githooks/<slug>/, made core.hooksPath of every
     repository in every trade's crew (never the vault's) and read back. A repository with git hooks of its own, or a
     hook path that is not this factory's, is refused before anything changes
  7. when vN is a new release, the vault gets a letter (`a vault update`) carrying the upgrade's `factory:` line, from
     the release's CHANGELOG, to keep as a decision note (v11); then project.kit_release in factory.toml becomes vN. A
     letter that cannot be filed stops the run there, kit_release unchanged, so the next run sends it
  8. if the manifest lists changes not already in place: the update window opens (ops.update_window, for
     ops.update_window_hours) for those only, and the millwright is started with its job
  9. v17.3 (K3): the `issues` letters the walked releases close (`closes = [...]` in a manifest, or in the CHANGELOG
     entry of a release without one) go to the millwright: a step of the window's job, or a job of their own
`kit verify`: reads every listed change back, checks the managed settings, this factory's registry entry and every
crew repository's hook path, closes the window. The manifest format is docs/upgrade-toml.md.

The registry (factories.json) maps each factory's slug to its root, its factory.toml and its pinned fence. A run adds
or updates its own entry and copies every other entry as it found it. It refuses a second factory with the same slug,
a root that overlaps another's, and a seal command another factory installed.
"""
import contextlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib

BIN = os.path.dirname(os.path.abspath(__file__))
HOOKS_DIR = os.path.join(os.path.dirname(BIN), "hooks")
if HOOKS_DIR not in sys.path:
    sys.path.insert(0, HOOKS_DIR)
import importline  # noqa: E402  v18.1 (K2): one reading of an import line, the whole kit's
# v16 (K1): run handed over, this code is the target release's, exported from its tag to a temporary folder; the kit
# it installs, and every path a setting or a manifest names, is still the checkout it was handed over from
HOLD_SECONDS = 60                # an install waits this long for a repair's tests to stop
HANDOVER, CHECKOUT = "FACTORY_KIT_HANDOVER", "FACTORY_KIT_CHECKOUT"
KIT = os.environ[CHECKOUT] if os.environ.get(HANDOVER) and os.environ.get(CHECKOUT) else os.path.dirname(BIN)
# a release is vN or vN.M (v14.2), each part 1 to 4 digits; \Z, so a name with a newline after it is no release
RELEASE = re.compile(r"^v([0-9]{1,4})(?:\.([0-9]{1,4}))?\Z")
CHECKS = ("first_line", "contains", "settings_hook", "exists", "same_as", "settings_value")
FLEET_COMMANDS = ("fleet-apply", "fleet-repo-new", "fleet-env-promote", "fleet-seal")
# the same commands under `factory` (factorycli.py): the owner's alone, refused like their old names
FACTORY_SUBCOMMANDS = ("apply", "verify", "repo-new", "env-promote", "runs", "run", "deny", "floor",   # v18.2: floor
                       "rehearsal",              # the owner's rulings of 2026-12-05 on #48 (3)
                       "halt", "resume",         # V20, the halt addendum (H1)
                       "put-together")           # v2.0.0 (part 6, K2)
# the dispatcher's bound and the harness's: a factory's fence.timeout_seconds must stay under the first
DISPATCH_TIMEOUT = 25
HARNESS_TIMEOUT = 30
PLAIN_PATH = re.compile(r"^/[A-Za-z0-9_./-]+$")


def lib():
    import fleetlib
    return fleetlib


# ---------------------------------------------------------------- the manifest

def placeholders(config, stem):
    agent = config.agents[stem]
    return {
        "stem": stem,
        "type": agent["type"],
        "dir": config.at_root(agent["dir"]),
        "root": config.root,
        "config": config.path,
        "kit": KIT,
        "hooks": os.path.join(KIT, "hooks"),
        "python": config.ops["system_python"],       # v20.6: the interpreter every hook command names
        "roots": config.roots,
        "vault": config.vault_dir,
        "correspondence": config.correspondence,
        "model": agent["model"],
        "context": str(agent["context"]),
    }


def fill(text, values):
    """{name} placeholders; an unknown one is an error, never left in place."""
    def one(match):
        name = match.group(1)
        if name not in values:
            raise KeyError(name)
        return str(values[name])
    return re.sub(r"\{([a-z_]+)\}", one, text)


def selected(config, spec):
    """The agents a change applies to: "*", a stem, or "type:<type>"; a list of those."""
    picks = spec if isinstance(spec, list) else [spec]
    out = []
    for pick in picks:
        if pick == "*":
            out += list(config.agents)
        elif isinstance(pick, str) and pick.startswith("type:"):
            out += [s for s, a in config.agents.items() if a["type"] == pick[5:]]
        elif pick in config.agents:
            out.append(pick)
        else:
            lib().refuse("manifest: no agent or type matches %r" % (pick,))
    seen = []
    for s in out:
        if s not in seen:
            seen.append(s)
    return seen


def forbidden(config):
    """What no update window may open: the factory's settings, the window itself, the kit, its pinned hooks, the owner's
    data."""
    return [config.path, config.at_root(config.ops["update_window"]), os.path.realpath(KIT), pin_dir(config),
            config.at_root(config.data_dir)]


def kit_file(release, rel):
    """A kit file's bytes as the release has them (`git show <tag>:<path>`), or the checkout's when release is None."""
    if release is None:
        with open(os.path.join(KIT, rel), "rb") as handle:
            return handle.read()
    r = subprocess.run(["git", "-C", KIT, "show", "%s:%s" % (release, rel)], capture_output=True)
    if r.returncode != 0:
        raise FileNotFoundError(rel)
    return r.stdout


def expand(config, manifest, release=None):
    """-> list of (path, check, expect, what). Refuses a malformed manifest or a path no window may open. A same_as change's
    expect is a kit file (agents/trade/review.md), read as the release has it: the file must be byte for byte that one."""
    refuse = lib().refuse
    changes = manifest.get("change", [])
    if not isinstance(changes, list):
        refuse("manifest: [[change]] must be a list of tables")
    out = []
    for n, change in enumerate(changes, 1):
        if not isinstance(change, dict):
            refuse("manifest: change %d is not a table" % n)
        check = change.get("check")
        if check not in CHECKS:
            refuse("manifest: change %d: check must be one of %s" % (n, ", ".join(CHECKS)))
        for key in ("path", "what") + (() if check == "exists" else ("expect",)):
            if not isinstance(change.get(key), str) or not change[key]:
                refuse("manifest: change %d has no %s" % (n, key))
        if check == "settings_value":
            if not isinstance(change.get("key"), str) or not change["key"]:
                refuse("manifest: change %d: settings_value needs a key" % n)
        if check == "settings_hook" and change.get("event") not in ("PreToolUse", "PostToolUse", "Stop", "SessionStart", "UserPromptSubmit",
                                                             "SubagentStop", "PreCompact", "PostCompact",
                                                             "PermissionDenied", "Notification", "SessionEnd"):   # v17.8, v17.9, v18.5
            refuse("manifest: change %d: settings_hook needs an event" % n)
        for stem in selected(config, change.get("agents", "*")):
            values = placeholders(config, stem)
            try:
                path = os.path.normpath(fill(change["path"], values))
                expect = fill(change.get("expect", ""), values)
            except KeyError as name:
                refuse("manifest: change %d uses an unknown placeholder {%s}" % (n, name.args[0]))
            if not os.path.isabs(path) or not (path + os.sep).startswith(config.root + os.sep):
                refuse("manifest: change %d: %s is outside the project root" % (n, path))
            real = os.path.realpath(path)
            for bad in forbidden(config):
                bad = os.path.realpath(bad)
                if real == bad or real.startswith(bad + os.sep):
                    refuse("manifest: change %d: %s is never opened by an update window" % (n, path))
            item = {"path": path, "check": check, "expect": expect, "event": change.get("event"), "what": change["what"], "agent": stem}
            if check == "settings_hook":
                item["python"] = values["python"]          # v20.6: an older release's bare python3 reads as this
            if check == "settings_value":
                try:
                    item["want"] = json.loads(expect)
                except ValueError:
                    refuse("manifest: change %d: settings_value's expect %r is not a JSON value" % (n, expect))
                item["key"] = change["key"]
            if check == "same_as":
                if os.path.isabs(expect) or ".." in expect.split("/"):
                    refuse("manifest: change %d: same_as names a kit file by its path in the kit, not %r" % (n, expect))
                try:
                    item["want"] = wanted_bytes(config, path, kit_file(release, expect))
                except (OSError, FileNotFoundError):
                    refuse("manifest: change %d: the kit has no %s" % (n, expect))
            out.append(item)
    return out


def read_manifest_at(release):
    """upgrades/<release>.toml as committed at the tag, or None when the release has none."""
    r = subprocess.run(["git", "-C", KIT, "show", "%s:upgrades/%s.toml" % (release, release)], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        manifest = tomllib.loads(r.stdout)
    except tomllib.TOMLDecodeError as problem:
        lib().refuse("manifest upgrades/%s.toml does not parse: %s" % (release, problem))
    if manifest.get("release") != release:
        lib().refuse("manifest upgrades/%s.toml says release %r" % (release, manifest.get("release")))
    return manifest


CLOSES_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
CLOSES_LINE = re.compile(r"^closes\s*=\s*\[.*\]\s*$")


def closes_list(value, where):
    """v17.3 (K3): a `closes` value -> the slugs it names, in order. Refuses anything but a list of `issues` letter slugs
    (lower-case words and hyphens, as a letter's name carries them after its sender), so a project's name or a path is
    never handed over by accident of format."""
    if not isinstance(value, list) or not all(isinstance(v, str) and len(v) <= 80 and CLOSES_SLUG.fullmatch(v)
                                              for v in value):
        lib().refuse("%s: closes must be a list of issues letter slugs (lower-case words and hyphens), not %r" % (where, value))
    return list(dict.fromkeys(value))


def closes_at(release, manifest):
    """The `issues` letters a release closes: its manifest's `closes`, or, when it has no manifest, a `closes = [...]`
    line in its own CHANGELOG entry (the `## <release>` section at its tag). [] when it names none."""
    if manifest is not None:
        return closes_list(manifest["closes"], "upgrades/%s.toml" % release) if "closes" in manifest else []
    r = subprocess.run(["git", "-C", KIT, "show", "%s:CHANGELOG.md" % release], capture_output=True, text=True)
    inside = False
    for line in (r.stdout if r.returncode == 0 else "").splitlines():
        if line.startswith("## "):
            inside = line[3:].split()[0:1] == [release]
            continue
        if inside and CLOSES_LINE.match(line.strip()):
            try:
                value = tomllib.loads(line.strip())["closes"]
            except tomllib.TOMLDecodeError as problem:
                lib().refuse("the CHANGELOG's %s entry: its closes line does not parse: %s" % (release, problem))
            return closes_list(value, "the CHANGELOG's %s entry" % release)
    return []


def at_the_top(config, slugs):
    """How many of the named letters wait at the top of `issues` or in issues/waiting/ (v17.4, K3: a kit defect the
    millwright diagnosed and reported, which only a release closes); a letter's slug is its name after the sender."""
    import mailnames
    box = os.path.join(config.correspondence, "issues")
    names = []
    for folder in (box, os.path.join(box, "waiting")):
        try:
            names += [n for n in os.listdir(folder) if n.endswith(".md")]
        except OSError:
            continue
    found = 0
    for n in names:
        parsed = mailnames.parse(n)
        slug = parsed["slug"] if parsed else ""
        if any(slug == s or re.fullmatch(re.escape(s) + r"-[0-9]+", slug) for s in slugs):
            found += 1
    return found


def closes_job(release, slugs):
    """The millwright's words for closing them (its charter's rule, said again with the list)."""
    return ("Release %s closes these issues letters, named by slug: %s. For each still in issues, at its top or in "
            "issues/waiting/, reply to its sender in one line, \"fixed in %s: <what changed>\", then file it. A letter it "
            "does not name stays."
            % (release, ", ".join(slugs), release))


def wanted_bytes(config, path, raw):
    """v15 (K6): a trade's subagent definition is the release's file with the model in force on its one `model:` line
    (agents.<stem>.subagent_models, or a running trial), and (v19.6, K3) its `effort:` line from factory.toml; any
    other file is the release's, byte for byte."""
    import fleetmodels
    name = fleetmodels.definition_of(path)
    if name is None:
        return raw
    real = os.path.realpath(path)
    import factory_config
    for stem, a in config.agents.items():                    # v17.6: every type's subagents, not only a trade's
        if name in factory_config.subagents_of(a["type"]) and real == os.path.realpath(
                os.path.join(config.at_root(a["dir"]), ".claude", "agents", name + ".md")):
            text = raw.decode("utf-8")              # v19.6 (K3): and the effort factory.toml gives it
            want = fleetmodels.rendered(config, stem, name, text)
            return raw if want == text else want.encode("utf-8")
    return raw


def read_back(change, text=None):
    """None when the change is in place, else what is wrong. text: the file as it will be (v18.1, K3: the settings an
    install writes itself, read back before they are written)."""
    path = change["path"]
    if text is None and not os.path.isfile(path):
        return "missing"
    if change["check"] == "exists":
        return None
    if change["check"] == "same_as":
        if text is not None:
            return None if text.encode("utf-8") == change["want"] else "differs from the kit's %s" % change["expect"]
        with open(path, "rb") as handle:
            return None if handle.read() == change["want"] else "differs from the kit's %s" % change["expect"]
    if text is None:
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    if change["check"] == "first_line":            # v18.1 (K2): an import of the same real file, however spelled
        first = text.split("\n", 1)[0]
        return None if importline.same(path, first, change["expect"]) else "first line is %r" % first[:80]
    if change["check"] == "contains":
        return None if change["expect"] in text else "does not contain the expected text"
    if change["check"] == "settings_value":       # v15.4: the value and its JSON type, so "400000" is not 400000
        try:
            got = json.loads(text).get(change["key"], None)
        except (ValueError, AttributeError):
            return "not settings JSON"
        same = got == change["want"] and type(got) is type(change["want"])
        return None if same else "%s is %s, not %s" % (change["key"], json.dumps(got), json.dumps(change["want"]))
    try:
        settings = json.loads(text)
        entries = settings.get("hooks", {}).get(change["event"], [])
        commands = [h.get("command") for e in entries for h in e.get("hooks", [])]
    except (ValueError, AttributeError, TypeError):
        return "not settings JSON"
    return None if any(c in commands for c in hook_forms(change)) else "no %s hook runs the expected command" % change["event"]


DRAIN = "/drain_inbox/drain-inbox.sh "


def hook_forms(change):
    """v20.6: the commands that hold a settings_hook change. Every hook now runs under the factory's own interpreter
    (`{python}`, ops.system_python), and the drain is given it as --python; a release before v20.6 expected a bare
    `python3 ...` or a drain with no --python. That release's hook is in place when the command is the same but for the
    interpreter, so a walk across those releases reads them back against what v20.6 writes."""
    expect, python = change["expect"], change.get("python")
    forms = [expect]
    if python and expect.startswith("python3 "):
        forms.append(python + expect[len("python3"):])
    if python and DRAIN in expect and " --python " not in expect:
        at = expect.index(DRAIN) + len(DRAIN)
        forms.append(expect[:at] + "--python %s " % python + expect[at:])
    return forms


# ---------------------------------------------------------------- root-owned parts

def dispatch_dir(config):
    return os.path.normpath(os.path.expanduser(config.ops["dispatch_dir"]))


def registry_path(config):
    return os.path.join(dispatch_dir(config), "factories.json")


def pin_dir(config):
    return config.at_root(config.fence["pin_dir"])


def managed_settings(config):
    """The managed settings every session on the machine loads, the same for every factory on it (they name only
    ops.dispatch_dir): the dispatcher, which finds the session's factory in the registry and runs that factory's own
    fence; and the refusal of the fleet commands, which are the owner's alone. Any fleet-seal* name is refused, so every
    factory's seal command is covered without naming it."""
    dispatcher = os.path.join(dispatch_dir(config), "dispatch.py")
    fence = ("sh -c 'timeout %d python3 %s; rc=$?; [ \"$rc\" -eq 0 ] && exit 0; [ \"$rc\" -eq 2 ] || echo \"REFUSED by the "
             "factory fence dispatcher  [FAIL_CLOSED]: it did not run cleanly (status $rc: 124 timeout, 127 missing "
             "interpreter or script, else a crash)\" >&2; exit 2'" % (DISPATCH_TIMEOUT, dispatcher))
    deny = []
    for name in FLEET_COMMANDS:
        deny += ["Bash(%s)" % name, "Bash(%s:*)" % name]
    for sub in FACTORY_SUBCOMMANDS:
        deny += ["Bash(factory %s)" % sub, "Bash(factory %s:*)" % sub]
    deny += ["Bash(sudo fleet-seal:*)"]
    pattern = (r"fleet-(apply|repo-new|env-promote)(?![A-Za-z0-9_-])|fleet-seal"
               r"|(?<![A-Za-z0-9_.-])factory\s+(%s)(?![A-Za-z0-9_-])" % "|".join(FACTORY_SUBCOMMANDS))
    refusal = ("python3 -c 'import sys,json,re;d=json.load(sys.stdin);c=str((d.get(\"tool_input\") or {}).get(\"command\",\"\"));"
               "sys.exit(2 if d.get(\"tool_name\")==\"Bash\" and re.search(r\"%s\",c) else 0)' || "
               "{ echo 'REFUSED: no agent may run a fleet command (%s). They are for the owner alone.' >&2; exit 2; }"
               % (pattern, ", ".join(FLEET_COMMANDS + tuple("factory " + s for s in FACTORY_SUBCOMMANDS))))
    return {
        "permissions": {"deny": deny},
        "hooks": {
            "PreToolUse": [
                {"hooks": [{"type": "command", "command": fence, "timeout": HARNESS_TIMEOUT}]},
                {"matcher": "Bash", "hooks": [{"type": "command", "command": refusal, "timeout": 10}]},
            ]
        },
    }


def foreign_dispatcher(installed, ours):
    """The dispatcher the installed managed settings run, when it is not `ours`; else None (ours, or none at all: the
    fence entry of a single factory before the registry, which the first run replaces)."""
    try:
        entries = json.loads(installed).get("hooks", {}).get("PreToolUse", [])
        commands = [h.get("command", "") for e in entries for h in e.get("hooks", [])]
    except (ValueError, AttributeError, TypeError):
        return None
    for command in commands:
        found = re.search(r"python3 (/\S*/dispatch\.py)", str(command))
        if found and found.group(1) != ours:
            return found.group(1)
    return None


# ---------------------------------------------------------------- the registry and the pinned hooks

def read_registry(path):
    """{"dispatcher": release, "factories": {slug: entry}}; empty when there is none yet. An unreadable one is refused:
    it is rewritten only from what was read."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return {"factories": {}}
    except (OSError, ValueError) as problem:
        lib().refuse("the factory registry %s cannot be read (%s); nothing was changed" % (path, problem))
    if not isinstance(data, dict) or not isinstance(data.get("factories"), dict):
        lib().refuse("the factory registry %s has no factories table; nothing was changed" % path)
    return data


def registry_entry(config, release, read):
    """This factory's entry in the registry. read: the release pins a read hook, so the dispatcher must run it (V5)."""
    return {"root": config.root, "config": config.path, "fence": pin_dir(config), "kit": os.path.realpath(KIT),
            "python": config.ops["system_python"], "timeout": int(config.fence["timeout_seconds"]),
            "seal_bin": config.ops["seal_bin"], "release": release, "read": bool(read)}


def nested(a, b):
    a, b = os.path.realpath(a), os.path.realpath(b)
    return a == b or a.startswith(b + os.sep) or b.startswith(a + os.sep)


def check_registry(registry, config):
    """Refuses this factory beside the others: its slug is another root's, its root nests with another's, or its seal
    command is another's."""
    refuse = lib().refuse
    for slug, entry in registry["factories"].items():
        root = entry.get("root") if isinstance(entry, dict) else None
        if not isinstance(root, str):
            refuse("the factory registry's entry %s has no root; nothing was changed" % slug)
        if slug == config.slug:
            if os.path.realpath(root) != config.root:
                refuse("another factory is registered as %s, at %s: give this one its own project.slug" % (slug, root))
            continue
        if nested(root, config.root):
            refuse("this factory's root %s overlaps %s's, %s: two factories' roots never hold one another" % (config.root, slug, root))
        if entry.get("seal_bin") == config.ops["seal_bin"]:
            refuse("%s's seal command is %s too: set ops.seal_bin" % (slug, config.ops["seal_bin"]))


# ---------------------------------------------------------------- the merge trigger (V7)

def trigger_dir(config):
    return os.path.join(dispatch_dir(config), "githooks", config.slug)


def crew_repositories(config):
    """[(repository, branch)] for every space's repository."""
    return [(repo, branch) for repo, branch, _ in crew(config)]


def crew(config):
    """[(repository, branch, room)]: every space whose folder is a repository (v2.0.0, part 2: bin/spaces.py)."""
    import spaces
    return [(s["dir"], s["branch"], s["room"]) for _, s in spaces.found(config)]


def trigger_read_back(config, release):
    """The review of #46 (9): each hook in the trigger's folder is the text this release fills in, and the folders it
    writes into are there (a missing merges folder drops every merge unseen). -> the failures."""
    import housekeep
    import theloop
    repos = crew_repositories(config)
    want = {}
    trigger = os.path.join(KIT, "hooks", "merge_trigger", "hook.sh.in")
    if os.path.isfile(trigger):
        with open(trigger, encoding="utf-8") as h:
            text = trigger_text(config, h.read(), repos)
        want = {n: text for n in ("post-commit", "post-merge")}
        commit_msg = os.path.join(KIT, "hooks", "merge_trigger", "commit-msg.sh.in")
        if os.path.isfile(commit_msg):
            with open(commit_msg, encoding="utf-8") as h:
                want["commit-msg"] = commit_msg_text(config, h.read(), repos)
    failures = []
    for name, text in sorted(want.items()):
        if installed_text(os.path.join(trigger_dir(config), name)) != text:
            print("  FAIL merge trigger hook %s is not this release's  -> %s" % (name, OWNER_RELEASE % release))
            failures.append("hook " + name)
    for folder, what in ((theloop.merges_dir(config), "every merge is dropped unseen"),
                         (housekeep.open_dir(config), "no housekeeping run can be marked")):
        if not os.path.isdir(folder):
            print("  FAIL the %s folder %s is missing: %s  -> %s" % (
                "merges" if folder == theloop.merges_dir(config) else "housekeeping", folder, what, OWNER_RELEASE % release))
            failures.append(folder)
    return failures


def hooks_path_of(repo):
    r = subprocess.run(["git", "-C", repo, "config", "--local", "--get", "core.hooksPath"], capture_output=True, text=True)
    return r.stdout.strip() or None


def check_repositories(config, repos):
    """Refuses, before anything changes, a repository the trigger cannot take: a path a hook cannot carry, git hooks of
    its own (they would stop running), or a hook path that is not this factory's."""
    ours = trigger_dir(config)
    for repo, _ in repos:
        if not PLAIN_PATH.match(repo):
            lib().refuse("the repository %r has a path the merge trigger cannot carry (letters, digits and _ . / - only)" % repo)
        own = os.path.join(repo, ".git", "hooks")
        planted = sorted(n for n in os.listdir(own) if not n.endswith(".sample")) if os.path.isdir(own) else []
        if planted:
            lib().refuse("%s has git hooks of its own (%s): core.hooksPath would stop them running. Move them into the "
                         "repository's own tooling, or retire them, then apply again" % (repo, ", ".join(planted)))
        current = hooks_path_of(repo)
        if current not in (None, ours):
            lib().refuse("%s's core.hooksPath is %s, not this factory's: unset it, then apply again" % (repo, current))


def trigger_text(config, template, repos):
    import theloop
    records = theloop.merges_dir(config)              # v19.4 (K4): the hook records each merge there; it types nothing
    if not PLAIN_PATH.match(records):
        lib().refuse("the merges folder %r cannot be written into the merge trigger (letters, digits and _ . / - only)"
                     % records)
    cases = "\n".join("  %s) want=%s key=%s ;;" % (repo, branch, record_name(repo)) for repo, branch in repos)
    return template.replace("@SLUG@", config.slug).replace("@CASES@", cases) \
        .replace("@RECORDS@", records)


def commit_msg_text(config, template, repos):
    """v19.4 (K5): the commit-msg hook, filled in: each crew repository's marker name, the folder the markers are in
    (housekeep.open_dir), and how an order's name reads (v2.0.0, K3: hooks/names.py)."""
    import housekeep
    markers = housekeep.open_dir(config)
    if not PLAIN_PATH.match(markers):
        lib().refuse("the housekeeping folder %r cannot be written into the commit-msg hook (letters, digits and "
                     "_ . / - only)" % markers)
    cases = "\n".join("  %s) key=%s ;;" % (repo, record_name(repo)) for repo, _ in repos)
    import names
    order, bare = names.shell_order()
    return template.replace("@SLUG@", config.slug).replace("@CASES@", cases).replace("@OPEN@", markers) \
        .replace("@ORDER@", order).replace("@BARE@", bare)


def record_name(repo):
    """v19.4 (K4): a repository's record file in the merges folder: its path with each / as ~, which no path the
    trigger carries has (PLAIN_PATH), so two repositories never share one."""
    return repo.replace("/", "~")


def set_hooks_paths(config, repos):
    """Each repository's core.hooksPath to the trigger's folder, read back. -> the repositories that did not read back."""
    ours, failed = trigger_dir(config), []
    for repo, _ in repos:
        if hooks_path_of(repo) != ours:
            subprocess.run(["git", "-C", repo, "config", "--local", "core.hooksPath", ours], capture_output=True, text=True)
        ok = hooks_path_of(repo) == ours
        print("  %-4s merge trigger %s" % ("ok" if ok else "FAIL", repo))
        if not ok:
            failed.append(repo)
    return failed


def number(release):
    """A release's place in the order: the one comparison every walk, plan and check uses. Numeric by part (v14.2):
    v9 (9,) < v14 (14,) < v14.2 (14, 2) < v14.10 (14, 10) < v15 (15,). A name that is no release sorts first."""
    m = RELEASE.match(release) if isinstance(release, str) else None
    if not m:
        return (-1,)
    return tuple(int(part) for part in m.groups() if part is not None)


# ---------------------------------------------------------------- v14 (K6): catching up across several releases

def tags(kit=None):
    """The kit checkout's releases, from its tags, in release order. Nothing is fetched: the owner fetches."""
    r = subprocess.run(["git", "-C", kit or KIT, "tag", "--list", "v*"], capture_output=True, text=True)
    found = [t for t in r.stdout.split() if RELEASE.match(t)] if r.returncode == 0 else []
    return sorted(set(found), key=number)


def upgrade_files_at(release):
    """The releases with an upgrade file in release's own tree (upgrades/<r>.toml at its tag), in release order."""
    r = subprocess.run(["git", "-C", KIT, "ls-tree", "--name-only", "%s:upgrades" % release], capture_output=True, text=True)
    names = [n[:-5] for n in r.stdout.split() if n.endswith(".toml")] if r.returncode == 0 else []
    return sorted((n for n in names if RELEASE.match(n)), key=number)


def unread_releases(config, target, releases, manifests):
    """Package 21 (I-1, b): a release between the installed one and the target that has an upgrade file in the target's
    tree, but whose manifest the walk does not read (no tag, or a tag on a commit without the file) and no manifest in
    the walk carries. The walk comes from tags; this is what it would otherwise skip without a word."""
    current = config.kit_release
    if not RELEASE.match(current or "") or number(target) <= number(current):
        return []
    read = {r for r in releases if manifests.get(r)}
    carried = {c for r in releases for c in ((manifests.get(r) or {}).get("carries") or [])}
    return [r for r in upgrade_files_at(target)
            if number(current) < number(r) < number(target) and r not in read and r not in carried]


def walk(config, target):
    """The releases a run to target applies, in order: every tagged release after kit_release up to target; the target
    alone for the same release, a factory with no release yet, or a downgrade."""
    current = config.kit_release
    if not RELEASE.match(current or "") or number(target) <= number(current):
        return [target]
    between = [t for t in tags() if number(current) < number(t) < number(target)]
    return between + [target]


WHOLE_FILE = ("first_line", "same_as", "exists")     # v18 (K1): a check that holds the file as a whole


def change_key(c):
    """v18 (K1): what a change holds. A whole-file check (an import line, a file the kit ships) holds its path; a check
    that adds to a file holds only its own item: the text it contains, the setting's key, the hook's event and command.
    Two releases' changes to one settings file then both stay: v17.6's deny list, v17.8's window and PreCompact hook and
    v17.9's PostCompact hook are each checked, where the path alone kept v17.9's only."""
    if c["check"] in WHOLE_FILE:
        return (c["path"],)
    if c["check"] == "settings_value":
        return (c["path"], "value", c.get("key"))
    if c["check"] == "settings_hook":
        return (c["path"], "hook", c.get("event"), c.get("expect"))
    return (c["path"], c["check"], c.get("expect"))


def merge(releases, changes_of, say=None):
    """One list from several releases' changes; where a later release changes it again, the later release's change
    wins and the earlier one is left out (say is told so). A whole-file change gives way to any later change on its
    path; a change that adds to a file, only to a later change of the same item (change_key) or a later whole-file one.
    changes_of(release) -> its expanded changes."""
    every, last, whole, touched = [], {}, {}, {}
    for i, r in enumerate(releases):
        for c in changes_of(r):
            every.append(dict(c, release=r))
            last[change_key(c)] = i
            touched[c["path"]] = i
            if c["check"] in WHOLE_FILE:
                whole[c["path"]] = i
    order = {r: i for i, r in enumerate(releases)}
    kept, told = [], set()
    for c in every:
        mine = order[c["release"]]
        later = touched[c["path"]] if c["check"] in WHOLE_FILE else max(last[change_key(c)], whole.get(c["path"], -1))
        if later <= mine:
            kept.append(c)
        elif say and (c["release"], c["path"]) not in told:
            told.add((c["release"], c["path"]))
            say("%s's change to %s is left out: %s changes it too" % (c["release"], c["path"], releases[later]))
    return kept


def progress_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "catch-up.json"))


def applied_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "applied.json"))


def installs_path(config):
    """v15.3 (K1): the record of every install, one JSON line each; the owner's, in tools_dir, never an agent's."""
    return config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "installs.jsonl"))


def read_installs(config):
    """The record's lines, oldest first; a line that is not a JSON object naming a release is left out."""
    out = []
    try:
        with open(installs_path(config), encoding="utf-8") as handle:
            for line in handle:
                try:
                    item = json.loads(line)
                except ValueError:
                    continue
                if isinstance(item, dict) and RELEASE.match(str(item.get("release") or "")):
                    out.append(item)
    except OSError:
        pass
    return out


def installed(config):
    """-> the last install's line, or None when there is no record (a factory that installed before v15.3)."""
    found = read_installs(config)
    return found[-1] if found else None


def append_install(config, line):
    path = installs_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(line) + "\n")


def local_now(config):
    """-> (the time as UTC ISO, the factory's day)."""
    import datetime
    now = datetime.datetime.now(datetime.timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        day = now.astimezone(ZoneInfo(config.timezone)).date().isoformat()
    except Exception:
        day = now.date().isoformat()
    return now.strftime("%Y-%m-%dT%H:%M:%SZ"), day


def note_day(config, release):
    """The day of the vault's decision note whose factory: line names release (Decisions/, flat or one folder deep, as
    method/vault-layout.md files them), or None."""
    folder = os.path.join(config.vault_dir, config.vault.get("decisions") or "Decisions")
    line = re.compile(r"(\d{4}-\d\d-\d\d)[^\n]*?factory:\s*[*`_]*%s[*`_]*\s*\|" % re.escape(release), re.I)
    paths = []
    try:
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if name.endswith(".md"):
                paths.append(path)
            elif os.path.isdir(path) and not os.path.islink(path) and not name.startswith("."):
                paths += [os.path.join(path, n) for n in sorted(os.listdir(path)) if n.endswith(".md")]
    except OSError:
        return None
    for path in paths:
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                m = line.search(handle.read(2 * 1024 * 1024))
        except OSError:
            continue
        if m:
            return m.group(1)
    return None


def backfill(config):
    """v15.3 (K1): a factory with no record yet gets one line, from kit_release and applied.json, marked backfilled and
    dated from the vault's note for that release, else now. Nothing when the record exists or no release is set."""
    if os.path.exists(installs_path(config)):
        return None
    release = config.kit_release
    if not RELEASE.match(release or ""):
        return None
    applied = read_json(applied_path(config), {})
    releases = applied.get("releases") if applied.get("release") == release and isinstance(applied.get("releases"), list) \
        else [release]
    at, day = local_now(config)
    noted = note_day(config, release)
    line = {"at": at, "day": noted or day, "from": None, "release": release, "releases": releases,
            "commit": applied.get("commit"), "downgrade": False, "backfilled": True, "dated": "note" if noted else "now"}
    append_install(config, line)
    return line


def record_install(config):
    """After a read-back that passed: the install apply left pending in applied.json becomes the record's next line; with
    nothing pending, the record is backfilled if it is missing."""
    applied = read_json(applied_path(config), {})
    if not applied.get("pending") or applied.get("release") != config.kit_release:
        backfill(config)
        return None
    now_at, now_day = local_now(config)
    # v21 (K8): dated by the install, which apply wrote down; a verify run the next day once dated it by its own day
    at, day = applied.get("installed_at") or now_at, applied.get("installed_day") or now_day
    line = {"at": at, "day": day, "from": applied.get("from"), "release": applied["release"],
            "releases": applied.get("releases") or [applied["release"]], "commit": applied.get("commit"),
            "downgrade": bool(applied.get("downgrade"))}
    if day != now_day:
        line["verified_day"] = now_day
    append_install(config, line)
    write_json(applied_path(config), {k: v for k, v in applied.items() if k != "pending"})
    print("recorded: %s installed (%s)" % (line["release"], installs_path(config)))
    return line


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else default
    except (OSError, ValueError):
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)
        handle.write("\n")
    os.replace(path + ".tmp", path)


def title_of(release, kit=None):
    """A release's one line, its Upgrade cell in the CHANGELOG at its tag; its name when it has no row."""
    r = subprocess.run(["git", "-C", kit or KIT, "show", "%s:CHANGELOG.md" % release], capture_output=True, text=True)
    for line in (r.stdout if r.returncode == 0 else "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and cells[0] == release:
            return cells[2] or release
    return release


def behind(config, kit=None):
    """How far the factory is behind the kit checkout's newest tag: {release, latest, behind, missed: [{release,
    title}]}. `factory status` and the monitor's Health show it."""
    found = tags(kit)
    last = installed(config)                     # v15.3: the release the record says is installed, else kit_release
    current = last["release"] if last else config.kit_release
    missed = [t for t in found if number(t) > number(current)]
    return {"release": current, "installed_on": last.get("day") if last else None,
            "latest": found[-1] if found else None, "behind": len(missed),
            "missed": [{"release": t, "title": title_of(t, kit)} for t in missed]}


def behind_line(b):
    return "kit %s · latest %s · %d behind" % (b["release"] or "none", b["latest"] or "none", b["behind"])


def release_hooks(release):
    """{path inside hooks/: (bytes, mode)} of the release, read from its tag; tests and caches left out."""
    r = subprocess.run(["git", "-C", KIT, "archive", "--format=tar", release, "hooks"], capture_output=True)
    if r.returncode != 0:
        raise lib().Failed("git archive %s hooks failed: %s" % (release, r.stderr.decode(errors="replace").strip()))
    files = {}
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
        for member in tar.getmembers():
            parts = member.name.split("/")[1:]
            if not member.isfile() or not parts or "tests" in parts or "__pycache__" in parts:
                continue
            files["/".join(parts)] = (tar.extractfile(member).read(), 0o755 if member.mode & 0o111 else 0o644)
    return files


def pinned_files(pin):
    """What is pinned now, in release_hooks()'s form; None when nothing is."""
    if not os.path.isdir(pin):
        return None
    files = {}
    for base, dirs, names in os.walk(pin):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            path = os.path.join(base, name)
            with open(path, "rb") as handle:
                files[os.path.relpath(path, pin)] = (handle.read(), 0o755 if os.stat(path).st_mode & 0o111 else 0o644)
    return files


def pin_hooks(pin, files):
    """Replace the pinned tree as one rename: written beside it first, then swapped in, the old one removed. Anything
    else found in the old tree goes with it."""
    parent = os.path.dirname(pin)
    os.makedirs(parent, exist_ok=True)
    stage = tempfile.mkdtemp(prefix=".hooks-", dir=parent)
    for rel, (data, mode) in files.items():
        path = os.path.join(stage, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data)
        os.chmod(path, mode)
    os.chmod(stage, 0o755)
    old = None
    if os.path.lexists(pin):
        old = "%s.old-%d" % (pin, os.getpid())
        os.rename(pin, old)
    os.rename(stage, pin)
    if old:
        shutil.rmtree(old, ignore_errors=True)


def python_ok(python):
    """The interpreter the dispatcher runs this factory's fence with must have tomllib (3.11+)."""
    try:
        r = subprocess.run([python, "-c", "import tomllib"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


def installed_text(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return None


def sudo_install(text, dest, mode):
    """Stage the text in a private temporary file and install it root-owned with sudo. The owner types the password."""
    with tempfile.TemporaryDirectory(prefix="fleetkit-") as stage:
        staged = os.path.join(stage, os.path.basename(dest))
        with open(staged, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        r = subprocess.run(["sudo", "install", "-o", "root", "-g", "root", "-m", mode, staged, dest])
        if r.returncode != 0:
            raise lib().Failed("sudo install of %s failed (exit %d)" % (dest, r.returncode))


def sudo_folder(path):
    """A root-owned folder (the dispatcher's), made by sudo when it is missing."""
    if os.path.isdir(path):
        return
    r = subprocess.run(["sudo", "install", "-d", "-o", "root", "-g", "root", "-m", "0755", path])
    if r.returncode != 0:
        raise lib().Failed("sudo install -d %s failed (exit %d)" % (path, r.returncode))


def seal_text(config):
    with open(os.path.join(BIN, "fleet-seal"), encoding="utf-8") as handle:
        template = handle.read()
    return lib().render_seal(template, config.at_root(config.ops["seal_root"]), config.at_root(config.ops["run_log"]))


# ---------------------------------------------------------------- factory.toml and the window

def rerender_pages(config, release=None, command=None):
    """v17.4 (K1): every agent's page gets the kit's block as this release renders it (the millwright's page whole), in
    the vault's repository, uncommitted, as `factory new` leaves an overlay. Prints each page whose block changed and each
    the kit could not place, and asks the vault by letter to commit the pages it wrote (the review of #25, item 3). -> the
    stems whose page was written."""
    import fleetagent
    was = config.kit_release
    if release:
        config.kit_release = release
    try:
        found = fleetagent.render_pages(config, apply=True)
    finally:
        config.kit_release = was
    words = {"written": "its block re-rendered", "marked": "the kit's block placed around its table (once)",
             "no table": "NOT placed: no \"## This factory\" table to place the block on; fix the page, then run "
                         "factory apply settings", "bad markers": "NOT placed: its block's markers are broken; fix them "
                                                                  "by hand", "no page": None, "unchanged": None}
    for stem, path, outcome in found:
        if words.get(outcome):
            print("  page %s: %s (%s)" % (stem, words[outcome], path))
    written = [(stem, path) for stem, path, outcome in found if outcome in ("written", "marked")]
    if written:
        for line in ask_to_commit_pages(config, written, command or ("factory apply kit %s" % release if release
                                                                    else "factory apply settings")):
            print("  " + line)
    return [stem for stem, _ in written]


# the review of #25 (item 3): the re-rendered pages sit modified in the vault's repository; the vault is asked to commit
PAGES_ASK = "a vault update: commit the pages the kit re-rendered, as they are"


def ask_to_commit_pages(config, written, command):
    """One letter to the vault, from the kit's own `factory`, naming the pages `command` wrote and asking it to commit
    them as they are; poked, as the release's letter is. -> the lines to print."""
    import fleetagent
    pages = "\n".join("- `%s`" % path for _, path in written)
    body = ("`%s` re-rendered the kit's \"This factory\" block on these pages, in the vault's repository:\n\n%s\n\n"
            "Commit them as they are, in one commit of these paths only, and change nothing in them: the block is the "
            "kit's, and the rest of each page is unchanged. Then file this letter." % (command, pages))
    try:
        path = fleetagent.file_letter(config, config.vault_stem, "pages re-rendered",
                                      "the kit's block re-rendered on %d page%s" % (len(written), "" if len(written) == 1 else "s"),
                                      PAGES_ASK, body, next_free=True, sender="factory")
    except OSError as problem:
        return ["the vault's letter on the pages could not be filed (%s): ask it to commit %s" % (
            problem.strerror or problem, ", ".join(p for _, p in written))]
    return ["letter to %s: %s" % (config.vault_stem, path), fleetagent.poke(config, config.vault_stem, None, path)]


def set_release(config, release):
    """project.kit_release = release, by editing that one line of factory.toml (comments and order kept)."""
    with open(config.path, encoding="utf-8") as handle:
        lines = handle.read().split("\n")
    table, start, found = None, None, []
    for i, line in enumerate(lines):
        header = re.match(r"^\s*\[([^\[\]]+)\]\s*(#.*)?$", line)
        if header:
            table = header.group(1).strip()
            if table == "project":
                start = i
            continue
        if table == "project" and re.match(r"^\s*kit_release\s*=", line):
            found.append(i)
    if start is None or len(found) > 1:
        raise lib().Failed("factory.toml: cannot place kit_release (no [project] table, or it is set twice)")
    line = 'kit_release = "%s"' % release
    if found:
        lines[found[0]] = line
    else:
        lines.insert(start + 1, line)
    fd, tmp = tempfile.mkstemp(prefix=".factory.", dir=os.path.dirname(config.path))
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines))
    os.chmod(tmp, os.stat(config.path).st_mode & 0o7777)
    os.replace(tmp, config.path)


def window_path(config):
    return config.at_root(config.ops["update_window"])


def factory_line(release, today, at=None):
    """The upgrade's line for the vault's decision note (method/spec-system.md), from the CHANGELOG at the release's tag:
    `<today> factory: vN | <its Upgrade cell> | kind: mail, baseline or not mail (<kind>) | status: in force`. A release
    with no row there is named by its number, kind `not mail (kit)`. at: the tag to read it at, where the release has none
    of its own (v20.1, K5: a release its carrier brought)."""
    title, kind = release, "kit"
    try:
        text = kit_file(at or release, "CHANGELOG.md").decode("utf-8", "replace")
    except FileNotFoundError:
        text = ""
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and cells[0] == release:
            title, kind = cells[2].replace("|", "/") or release, cells[3] or "kit"
            break
    kind = kind if kind in ("mail", "baseline") else "not mail (%s)" % kind
    return "%s factory: %s | %s | kind: %s | status: in force" % (today, release, title, kind)


def letter_places(releases):
    """v18 (K1): a catch-up's letters are read in name order (the drain lists an inbox sorted), and v17.10's plain name
    sorts before v17.2's. Where the plain names would not sort in walk order, each letter's name carries its two-digit
    place in the walk ("factory-upgrade-01-v17-1"); otherwise none does. -> {release: "01 " or ""}."""
    plain = ["factory-upgrade-%s" % r.replace(".", "-") for r in releases]
    if plain == sorted(plain):
        return {r: "" for r in releases}
    return {r: "%02d " % (i + 1) for i, r in enumerate(releases)}


def tell_the_vault(config, release, place=""):
    """The letter to the vault for a new release; place, its place in a catch-up (letter_places). -> the lines to
    print."""
    import datetime
    import fleetagent
    line = factory_line(release, datetime.date.today().isoformat())
    body = ("Release %s of the kit is installed in this factory (`factory apply kit %s`). Record it as a decision note, "
            "as `method/spec-system.md` says, with this line in its body:\n\n%s" % (release, release, line))
    try:
        path = fleetagent.file_letter(config, config.vault_stem, "factory upgrade %s%s" % (place, release),
                                      "factory upgrade %s installed" % release, "a vault update", body, next_free=True)
    except OSError as problem:
        raise lib().Failed("cannot file the vault's letter for %s (%s); kit_release is unchanged, so run kit %s again "
                           "once the vault's mailbox can be written" % (release, problem.strerror or problem, release))
    return ["letter to %s: %s" % (config.vault_stem, path), fleetagent.poke(config, config.vault_stem, None, path)]


ONE_LETTER = "v20"     # the owner's rulings of 2026-12-05 on #48: a walk to this release or later files one letter


def one_letter(release):
    """Whether the install to release files one letter for its whole walk (v20 on), not one a release."""
    return number(release) >= number(ONE_LETTER)


def notes_place(target, release):
    """Where a release's notes are: the kit's CHANGELOG.md under its heading, as the target's CHANGELOG has it."""
    try:
        text = kit_file(target, "CHANGELOG.md").decode("utf-8", "replace")
    except FileNotFoundError:
        text = ""
    if any(line.strip() == "## " + release for line in text.splitlines()):
        return "the kit's CHANGELOG.md, under `## %s`" % release
    return "the kit's CHANGELOG.md (no section of its own: it is named in another's)"


def tell_the_vault_once(config, target, releases, carried_only=None, manifest_of=None):
    """The owner's rulings of 2026-12-05 on #48 (claude_code_dev's pick; the owner can reverse it): the one letter to the
    vault for an install's whole walk, listing each release, its decision line and where its notes are. -> the lines
    to print."""
    import datetime
    import fleetagent
    today = datetime.date.today().isoformat()
    carried_only = carried_only or {}       # v20.1 (K5): a release its carrier brought though no tag walked it
    # the first-day faults brief (K8): a release with no manifest changed no agent's file, and the row says so
    # (a release its carrier brought had no tag walked, so no manifest was read for it: never said to have none)
    unchanged = {r for r in releases if manifest_of is not None and r not in carried_only and not manifest_of(r)}
    rows = "\n".join("- %s%s%s: notes in %s\n  %s" % (
        r, " (carried by %s)" % carried_only[r] if r in carried_only else "",
        " (no manifest: no agent's file changed)" if r in unchanged else "", notes_place(target, r),
        factory_line(r, today, at=carried_only.get(r))) for r in releases)
    body = ("The kit's install `factory apply kit %s` brought %d release%s, each now installed in this factory. Record each "
            "as a decision note, as `method/spec-system.md` says, with its line below in its body:\n\n%s"
            % (target, len(releases), "" if len(releases) == 1 else "s", rows))
    try:
        path = fleetagent.file_letter(config, config.vault_stem, "factory upgrade %s" % target,
                                      "factory upgrade %s installed, with the releases it walked" % target,
                                      "a vault update", body, next_free=True)
    except OSError as problem:
        raise lib().Failed("cannot file the vault's letter for %s (%s); kit_release is unchanged, so run kit %s again "
                           "once the vault's mailbox can be written" % (target, problem.strerror or problem, target))
    return ["letter to %s: %s" % (config.vault_stem, path), fleetagent.poke(config, config.vault_stem, None, path)]


def write_window(config, release, agent, changes, now, releases=None):
    path = window_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    window = {
        "release": release,
        "releases": list(releases or [release]),   # v14 (K6): every release whose changes the window holds, in order
        "agent": agent,
        "opened_at": int(now),
        "expires_at": int(now + float(config.ops["update_window_hours"]) * 3600),
        "paths": sorted({c["path"] for c in changes}),
    }
    fd, tmp = tempfile.mkstemp(prefix=".window.", dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(window, handle, indent=1)
        handle.write("\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)
    return window


def millwright_of(config):
    found = [s for s, a in config.agents.items() if a["type"] == "millwright"]
    if len(found) != 1:
        lib().refuse("the manifest lists changes or issues to close, and the factory has %d millwrights (needs exactly one)"
                     % len(found))
    return found[0]


def tried_before(config, stem, slug):
    """v21.8: what is added to the millwright's prompt when letters of an earlier try at the same job (a start that
    failed) still wait in its mailbox, so that it does not do the job twice."""
    import mailnames
    shape = re.compile(r"-%s(-[0-9]+)?\.md$" % re.escape(mailnames.slugify(slug)))
    try:
        found = sorted(n for n in os.listdir(os.path.join(config.correspondence, config.mailbox(stem))) if shape.search(n))
    except OSError:
        return ""
    return " An earlier try at this same job waits in your mailbox (%s): file it as handled, and do the job once." % (
        ", ".join(found)) if found else ""


def spawn_millwright(config, stem, release, window, closes=()):
    """The millwright's job: as the first prompt of its session, through the launcher; or, when the session is already
    running (v14: a standing session, idle until a letter in issues), as a letter in issues from the owner, poked.
    closes: v17.3 (K3), the issues letters the releases close, a step of the same job once the changes read back."""
    import fleetagent
    releases = window.get("releases") or [release]
    # the first-day faults brief (K8): only the manifests there are; a release with none changed no agent's file
    there = [r for r in releases if os.path.isfile(os.path.join(KIT, "upgrades", "%s.toml" % r))]
    manifests = ", ".join("%s/upgrades/%s.toml" % (KIT, r) for r in there)
    later = (" Where two of them change one file, only the later release's change applies; the window lists the files."
             if len(there) > 1 else "")
    later += "".join(" %s has no manifest: no agent's file changed in it." % r for r in releases if r not in there)
    prompt = ("Install kit release %s. Apply each change in %s to every agent it names, then read each one back.%s The "
              "update window lets you write exactly those %d files until %s, a crew repository's CLAUDE.md with the Write or Edit "
              "tool only. Settings files are the kit's: it wrote them. Before you report, run `factory window check`: "
              "your report is its lines, never your own reading of a change. Report what you changed, and anything you "
              "could not, in one letter to the owner's mailbox, then end. The owner runs the verify step."
              % (release, manifests, later, len(window["paths"]), time.strftime("%H:%M", time.localtime(window["expires_at"]))))
    if closes:
        prompt += " Once they read back: " + closes_job(release, closes)
    prompt += tried_before(config, stem, "install kit %s" % release)
    import halt
    refused = halt.door(config)           # V20, the halt (H2): the job is filed as a letter and waits for the resume
    code = None
    if not refused and config.session(stem) not in fleetagent.agents_up():
        env = dict(os.environ, CLAUDE_ARGS=shlex.quote(prompt))
        env.pop("FACTORY_START_MODEL", None)      # v21.11: left over from another start; the millwright has its own
        code = subprocess.run([os.path.join(BIN, "factory-up"), "up", "--job", stem], env=env).returncode
    if code != 0:                         # v21.8: 3, up since that look: by letter, as to one running; and by letter
        # when the start failed, so that whatever starts it next finds its job
        path = fleetagent.file_letter(config, stem, "install kit %s" % release, "Install kit release %s" % release,
                                      "a reply: what you changed, once the update window's changes read back", prompt,
                                      next_free=True)
        if code not in (None, 3):
            raise lib().Failed("the window is open but the millwright did not start (factory-up exit %d); its job is %s: "
                               "start it by hand (factory up %s)" % (code, path, stem))
        print("  the millwright %s: its job is %s; %s" % ("is not started" if refused else "is running", path,
                                                           fleetagent.poke(config, stem, None, path)))


# The review of #24 (item 4): the closing job is a job, so its letter is mail the watcher serves, never a notice
CLOSES_ASK = "a reply: once each issues letter it names is answered and filed"


def hand_closes(config, stem, release, closes):
    """v17.3 (K3): a release with no change to make that closes issues letters: the millwright's job is the list alone,
    as its session's first prompt or, when it is running, a letter in issues asking CLOSES_ASK."""
    import fleetagent
    prompt = closes_job(release, closes) + " Then end." + tried_before(config, stem, "close kit %s issues" % release)
    import halt
    refused = halt.door(config)           # V20, the halt (H2): the list is filed as a letter and waits for the resume
    code = None
    if not refused and config.session(stem) not in fleetagent.agents_up():
        env = dict(os.environ, CLAUDE_ARGS=shlex.quote(prompt))
        env.pop("FACTORY_START_MODEL", None)      # v21.11: left over from another start; the millwright has its own
        code = subprocess.run([os.path.join(BIN, "factory-up"), "up", "--job", stem], env=env).returncode
    if code != 0:                         # v21.8: 3, up since that look: by letter, as to one running; and by letter
        # when the start failed, so that whatever starts it next finds its job
        path = fleetagent.file_letter(config, stem, "close kit %s issues" % release, "Kit %s closes issues letters" % release,
                                      CLOSES_ASK, prompt, next_free=True)
        if code not in (None, 3):
            raise lib().Failed("%s is installed but the millwright did not start (factory-up exit %d); the issues it closes "
                               "are %s, its list %s: start it by hand (factory up %s)" % (
                                   release, code, ", ".join(closes), path, stem))
        print("  the millwright %s: its list is %s; %s" % ("is not started" if refused else "is running", path,
                                                            fleetagent.poke(config, stem, None, path)))


# ---------------------------------------------------------------- the two commands

def git_ok(*args):
    return subprocess.run(["git", "-C", KIT] + list(args), capture_output=True, text=True)


def confirm(yes, question):
    if yes:
        return
    sys.stdout.write(question + " [y/N] ")
    sys.stdout.flush()
    answer = sys.stdin.readline().strip().lower()
    if answer != "y":
        lib().refuse("not confirmed")


def pace_install(config, release, now):
    """v19.6 (K1): an install that crosses v19.6 takes the weekly reading as the pace's anchor, so the week it is
    installed in runs from that reading to the ceiling at the reset and a week already ahead of the line holds nothing.
    -> the anchor, or None (a later install, or no weekly reading: the week's line is the usual one)."""
    if not number(config.kit_release or "") < number("v19.6") <= number(release):
        return None
    try:
        import fleetwatch
        return fleetwatch.pace_anchor(config, now, out=print)   # the second review of #48: said, either way
    except Exception as problem:
        print("the pace's anchor was not taken (%s): the week's line is the usual one" % type(problem).__name__)
        return None


def apply_release(argv, ctx, config):
    """The install, the one hand on the installed kit while it writes: from the owner's yes on (hold_kit), the kit's own worker
    applies no repair beside it, and starts nothing again on a kit half checked out. Not while the plan is read: a watcher
    that dies meanwhile is started again."""
    with contextlib.ExitStack() as held:
        return install_release(argv, ctx, config, held)


def kits_state(config, broken=False):
    """What an install's plan says of the kit's files and work: none of it may be another once the owner has said yes."""
    import repair
    import restarts
    half = repair.half_applied(config)
    if half and not broken:
        lib().refuse("%s: nothing has been written; run this again when it is off" % half)
    if os.path.lexists(repair.applying_path(config)) and not broken or restarts.quiet(config) and not restarts.held_up(config):
        lib().refuse("the kit is applying a repair or starting the factory again (factory repair status): nothing has been written; "
                     "run this again when it is done")
    return {rel: repair.sha(os.path.join(KIT, rel)) for rel in (repair.changed_files(KIT) or []) + repair.added_files(config, KIT)}


def hold_kit(config, held, planned, broken, first=False):
    import repair
    import restarts
    if os.path.isdir(repair.folder(config)):     # else no worker ever ran here
        held.enter_context(restarts.worker(config, "install", wait=5))   # a repair's suites end at once for it (repair.held)
        if repair.testing(config):
            print("the kit is testing a repair: it stops for this install, and goes on after it")
            sys.stdout.flush()
        for kind in ("repairs", "restarts") + (() if first else ("together",)):       # the first one is in that lock already
            if not held.enter_context(restarts.worker(config, kind, wait=HOLD_SECONDS if repair.testing(config) else 5)):
                lib().refuse("the kit is applying a repair, starting something again (factory repair status) or at a step of putting the "
                             "factory together (factory step): nothing has been "
                             "written; run this again when it is done")
    if kits_state(config, broken) != planned:
        lib().refuse("the kit's files changed while you read the plan (a repair was applied or taken out): nothing has been "
                     "written; run this again")


def repaired_by(entry, changed=()):
    """What another factory's own record says of repairs in the kit it runs on, or None."""
    import factory_config
    import repair
    try:
        theirs = factory_config.load(entry["config"])
    except (factory_config.ConfigError, OSError, KeyError, TypeError, ValueError):
        # its settings are its own trouble, unless files of this checkout are changed: they may be repairs of its own
        return "has settings that cannot be read, so whether %s is a repair of its own cannot be told" % ", ".join(changed) if changed else None
    if os.path.lexists(repair.applying_path(theirs)):
        return "is applying a repair to it"
    live = [r.get("proposal") for r in repair.repairs(theirs)]
    return "has repair %s in it" % ", ".join(str(p) for p in live) if live else None


def install_release(argv, ctx, config, held):
    refuse = lib().refuse
    yes, downgrade = "--yes" in argv, "--downgrade" in argv
    first = "--first" in argv                    # v2.0.0 (part 6, K2): `factory put-together`'s, before the agents have folders
    args = [a for a in argv if a not in ("--yes", "--downgrade", "--first")]
    if first and (downgrade or config.kit_release and config.kit_release != args[:1][0]):
        refuse("--first is `factory put-together`'s, for a factory with no release yet; this one is at %s" % config.kit_release)
    if len(args) != 1 or not RELEASE.match(args[0]):
        refuse("usage: kit vN or vN.M [--yes] [--downgrade]  |  kit verify")
    release = args[0]
    backfill(config)                             # v15.3: the release this run starts from, if the record is missing
    older = RELEASE.match(config.kit_release or "") and number(release) < number(config.kit_release)
    if older and not downgrade:
        refuse("%s is older than this factory's %s. Going back applies only %s's own changes and undoes nothing of the "
               "releases since; give --downgrade to do that" % (release, config.kit_release, release))

    # 1. the kit and the tag
    status = git_ok("status", "--porcelain", "--untracked-files=no")
    if status.returncode != 0:
        refuse("the kit at %s is not a git checkout" % KIT)
    kit_changed = []                         # v20.5 (K4): a repaired or hand-changed kit is named, kept and replaced
    import repair
    import restarts
    broken = repair.not_whole(config)        # a half-applied repair nothing can put back: this install is what mends it
    planned = kits_state(config, broken)
    kit_added = repair.added_files(config, KIT)      # v2.0.0: a repair's own new files, its test most often, go with it
    if status.stdout.strip() or kit_added:
        kit_changed = repair.changed_files(KIT) or []
        live, unrecorded = repair.differences(config, KIT)
        for r in live:
            print("this install replaces repair %s (%s), applied %s: kept in the way back" % (
                r["proposal"], ", ".join(f["rel"] for f in r.get("files") or []), repair.stamp(r.get("at"))))
        for rel in unrecorded:
            print("this install replaces %s, changed with no repair on record: kept in the way back" % rel)
    # V20, the second review of #48 (2): this checkout is another factory's, at another release; moving it would change
    # that factory's code under it (a rehearsal applied with the `factory` install.sh linked, the real factory's)
    for slug, entry in sorted(read_registry(registry_path(config))["factories"].items()):
        theirs = entry.get("kit") if isinstance(entry, dict) else None
        if slug != config.slug and isinstance(theirs, str) and os.path.realpath(theirs) == os.path.realpath(KIT) \
                and entry.get("release") != release:
            refuse("factory %s runs on this kit's checkout (%s) at %s: applying %s from it would move that factory's code "
                   "under it; run the factory command of the kit this factory is meant to run on (a rehearsal: its "
                   "clone's bin/factory, by its path); nothing has been written" % (
                       slug, os.path.realpath(KIT), entry.get("release"), release))
        if slug != config.slug and isinstance(theirs, str) and os.path.realpath(theirs) == os.path.realpath(KIT):
            its = repaired_by(entry, kit_changed + kit_added)             # v2.0.0 (part 6): one checkout, one factory's repairs in it
            if its:
                refuse("factory %s runs on this kit's checkout (%s) and %s: this install would take it out from under that factory; "
                       "nothing has been written" % (slug, os.path.realpath(KIT), its))
    tag = git_ok("rev-parse", "--verify", "--quiet", "refs/tags/%s^{commit}" % release)
    if tag.returncode != 0:
        refuse("the kit has no release %s (no tag)" % release)
    ctx.commit = tag.stdout.strip()[:12]
    hand_over(release, argv, config, tag.stdout.strip())     # v16 (K1): the target's own code judges what follows
    if os.path.exists(window_path(config)):
        refuse("an update window is already open (%s): run kit verify first" % window_path(config))
    import wayback                           # V20 (K5): a way back kept from another install is gone back or forgotten
    try:
        kept = wayback.read_point(wayback.point_dir(config))
    except RuntimeError as problem:
        refuse("%s; nothing has been written" % problem)
    if kept is not None and kept.get("to") != release:
        refuse("a way back from the install of %s is kept at %s: go back with `%s`, or take it away with `factory apply "
               "kit forget` once that install's `factory verify` has passed; nothing has been written" % (
                   kept.get("to"), wayback.point_dir(config), wayback.command(wayback.point_dir(config))))

    # 2. the manifests, each from its own tag, merged (v14, K6), and the machine's other factories, before anything changes
    releases = walk(config, release)
    for r in releases:
        if git_ok("rev-parse", "--verify", "--quiet", "refs/tags/%s^{commit}" % r).returncode != 0:
            refuse("the kit has no release %s (no tag)" % r)
    left_out = []

    closes = []
    import rollup
    manifests = {r: read_manifest_at(r) for r in releases}
    carried = rollup.carriers(releases, manifests.get)      # V20 (K1): a whole release's manifest is the one list
    whole = rollup.carried_whole(releases, manifests.get, config.kit_release)    # v20.1 (K5): the plan and the letter
    brought, carried_only = rollup.installed(releases, whole)
    unread = unread_releases(config, release, releases, manifests)       # package 21 (I-1, b): fail closed
    if unread:
        refuse("%s: %s in %s's tree, but the walk reads no manifest of %s and none in the walk carries %s: the tag %s "
               "is missing or on a commit without that file; tag %s on %s release commit, then `git -C %s fetch --tags`; "
               "nothing has been written" % (
                   ", ".join(unread), ", ".join("upgrades/%s.toml" % r for r in unread), release,
                   "it" if len(unread) == 1 else "them", "it" if len(unread) == 1 else "them", " and ".join(unread),
                   "it" if len(unread) == 1 else "each", "its", KIT))

    def changes_of(r):
        manifest = manifests[r]
        closes.extend(s for s in closes_at(r, manifest) if s not in closes)     # v17.3 (K3)
        return expand(config, manifest, r) if manifest and r not in carried else []
    changes = [] if first else merge(releases, changes_of, left_out.append)      # each agent is made at this release
    new_files = rollup.new_files_lines(config, changes)     # V20 (K1): before anything is left out as in place
    # v18.1 (K3): every agent's settings are the kit's to write, as `factory apply settings` writes them, before the
    # window is worked out: a settings change factory.toml gives is then in place, and the window never lists it. A
    # file edited by hand is kept, and the checks that fail because of it are named
    import fleetsettings
    plan_settings = [fleetsettings.status(config, stem) for stem, a in config.agents.items() if not first or os.path.isdir(
        config.at_root(a["dir"]))]
    will = {s["path"]: fleetsettings.text_of(s["want"]) for s in plan_settings if s["state"] == "toml"}
    kept = [s for s in plan_settings if s["state"] == "hand"]
    # the files the kit writes or keeps (a record says what it wrote); a file with no record, missing or unreadable
    # stays as before: its changes go in the window
    settings_files = {s["path"] for s in plan_settings if s["state"] in ("toml", "in line", "hand")}
    # a change already in place needs no window: a factory made at this release holds them all, millwright or not
    in_place = [c for c in changes if read_back(c, will.get(c["path"])) is None]
    changes = [c for c in changes if read_back(c, will.get(c["path"])) is not None]
    # v19.3 (K10): a factory with no planner's folder gets one at the install, as `factory new` makes an agent: its
    # files are the kit's to write then, never the window's
    new_agents = {} if first else planner_to_make(config, releases)
    if new_agents:
        changes = [c for c in changes if c["agent"] not in new_agents]
    hand_files = {s["path"] for s in kept}
    stuck = [c for c in changes if c["path"] in hand_files]            # held by a hand edit: never the millwright's
    # the review of #34 (item 1): a check that still fails on a file the kit itself writes is the kit's own defect
    defects = [c for c in changes if c["path"] in settings_files and c["path"] not in hand_files]
    changes = [c for c in changes if c["path"] not in settings_files]
    millwright = millwright_of(config) if changes or closes else None
    lib_dir, seal_bin, python = dispatch_dir(config), config.ops["seal_bin"], config.ops["system_python"]
    if not PLAIN_PATH.match(lib_dir):
        refuse("ops.dispatch_dir must be an absolute path of letters, digits and _ . / - (it is written into a command): %r" % lib_dir)
    if not os.path.basename(seal_bin).startswith("fleet-seal"):
        refuse("ops.seal_bin's name must start with fleet-seal, the name the managed settings refuse to every agent: %r" % seal_bin)
    if not int(config.fence["timeout_seconds"]) < DISPATCH_TIMEOUT:
        refuse("fence.timeout_seconds must be under %d, the dispatcher's own bound" % DISPATCH_TIMEOUT)
    if not python_ok(python):
        refuse("ops.system_python (%s) cannot import tomllib: the fence needs Python 3.11+" % python)
    registry = read_registry(registry_path(config))
    check_registry(registry, config)
    settings = json.dumps(managed_settings(config), indent=2) + "\n"
    managed_path = config.ops["managed_settings"]
    installed = installed_text(managed_path)
    other = foreign_dispatcher(installed, os.path.join(lib_dir, "dispatch.py")) if installed else None
    if other:
        refuse("the managed settings run another dispatcher, %s: set ops.dispatch_dir to its folder" % other)
    settings_due = installed != settings
    hooks = release_hooks(release)
    pin = pin_dir(config)
    pin_due = pinned_files(pin) != hooks
    dispatcher = hooks.get("dispatch/dispatch.py", (None,))[0]
    if dispatcher is None:
        refuse("release %s has no hooks/dispatch/dispatch.py" % release)
    dispatcher_path = os.path.join(lib_dir, "dispatch.py")
    newer = number(registry.get("dispatcher")) > number(release) and os.path.isfile(dispatcher_path)
    dispatcher_due = not newer and installed_text(dispatcher_path) != dispatcher.decode("utf-8")
    entry = registry_entry(config, release, "read_fence/hook.py" in hooks)
    updated = dict(registry, factories=dict(registry["factories"], **{config.slug: entry}))
    if not newer:
        updated["dispatcher"] = release
    registry_due = updated != registry or not os.path.isfile(registry_path(config))
    others = sorted(s for s in registry["factories"] if s != config.slug)
    template = hooks.get("merge_trigger/hook.sh.in", (None,))[0]
    repos = crew_repositories(config) if template is not None else []
    check_repositories(config, repos)
    trigger = trigger_text(config, template.decode("utf-8"), repos) if template is not None else None
    hook_files = {n: trigger for n in ("post-commit", "post-merge")} if trigger is not None else {}
    commit_msg = hooks.get("merge_trigger/commit-msg.sh.in", (None,))[0]      # v19.4 (K5): housekeeping's limits
    if trigger is not None and commit_msg is not None:
        hook_files["commit-msg"] = commit_msg_text(config, commit_msg.decode("utf-8"), repos)
    trigger_due = any(installed_text(os.path.join(trigger_dir(config), n)) != text for n, text in hook_files.items())
    hooks_moved = trigger is not None and any(hooks_path_of(r) != trigger_dir(config) for r, _ in repos)

    # 3. the plan
    print("kit %s (%s) at %s" % (release, ctx.commit, KIT))
    if os.environ.get(HANDOVER) == release:
        print("  installer: %s's own, handed over; the checkout moves only on yes" % release)
    if len(releases) > 1:
        print("  from %s, %d releases, in order:" % (config.kit_release, len(releases)))
    for r in releases if len(releases) > 1 else []:
        print("    %-6s %s" % (r, title_of(r)))
    for line in rollup.carries_lines(whole):
        print("  " + line)
    for line in left_out:
        print("  " + line)
    if older:
        print("  downgrade from %s: only %s's own changes; it does not undo what the releases since changed"
              % (config.kit_release, release))
    print("  pinned hooks %s: %s" % (pin, ("pin %s" % release) if pin_due else "unchanged"))
    print("  dispatcher %s: %s" % (dispatcher_path, "install (sudo)" if dispatcher_due else
                                   ("kept at %s, newer" % registry["dispatcher"]) if newer else "unchanged"))
    print("  registry %s: %s%s" % (registry_path(config), ("%s -> %s (sudo)" % (config.slug, release)) if registry_due else "unchanged",
                                   ("; untouched: " + ", ".join(others)) if others else ""))
    print("  managed settings %s: %s" % (managed_path, "replace (sudo)" if settings_due else "unchanged"))
    if trigger is not None:
        print("  merge trigger %s: %s; core.hooksPath of %d crew repositories" % (
            trigger_dir(config), "install (sudo)" if trigger_due else "unchanged", len(repos)))
        for line in rollup.repository_lines(repos, hooks_path_of, trigger_dir(config)):   # V20 (K1): each that changes
            print("  " + line)
    print("  kit_release in %s: %s" % (config.path, release))
    upgrade = config.kit_release != release and not first
    if upgrade and one_letter(release):          # the owner's rulings of 2026-12-05 on #48
        print("  letter to %s: factory upgrade %s, one letter for the walk, listing %s with each one's decision line "
              "and where its notes are" % (config.vault_stem, release, ", ".join(brought)))
    elif upgrade:
        print("  letters to %s: factory upgrade %s, one per release, each for its decision note"
              % (config.vault_stem, ", ".join(releases)))
    for line in new_files:                   # V20 (K1): each agent's new files, the new agent's among them
        print("  " + line)
    for line in rollup.settings_lines(config):
        print("  " + line)
    for st in plan_settings:                 # v18.1 (K3): the settings diffs first, then the window's lines
        if st["state"] == "toml":
            print("  settings %s: %s, written as factory.toml gives it" % (st["stem"], st["path"]))
            for line in st["diff"]:
                print("       %s" % line)
        elif st in kept:
            print("  settings %s: %s (%s)" % (st["stem"], fleetsettings.WHY[st["state"]], st["path"]))
            for line in st["hand"]:
                print("       %s" % line)
    for st in kept:
        failing = [c for c in stuck if c["path"] == st["path"]]
        if failing:
            print("  %s: its settings were edited by hand, so the kit does not write them; these checks will fail "
                  "because of it:" % st["stem"])
            for c in failing:
                print("    %-14s %s  (%s)" % (c["agent"], c["path"], c["what"]))
    if changes:
        print("  update window for %s: %d change(s), %d file(s), %s hours" % (
            millwright, len(changes), len({c["path"] for c in changes}), config.ops["update_window_hours"]))
        for c in changes:
            print("    %-14s %s  (%s)" % (c["agent"], c["path"], c["what"]))
    elif in_place:
        print("  %d change(s) already in place: no window, no millwright" % len(in_place))
    else:
        print("  no manifest changes: no window, no millwright")
    if changes and in_place:
        print("  %d change(s) already in place, left out of the window" % len(in_place))
    for c in in_place:                    # v17 (K1): each change already as asked, said, never a window with nothing to do
        print("    %-14s %s  already as asked (%s)" % (c["agent"], c["path"], c["what"]))
    # v18 (K1): a waiting request that already names its sender's own waiting one in refiles: replaces it on the
    # watcher's first runs pass (v17.9, K5); the plan says so, before anything moves
    try:
        import fleetruns
        replacing = fleetruns.supersede(config, dry=True)
    except Exception:                         # the plan never stops on the queue; the runs pass reports its own
        replacing = []
    for old, new in replacing:
        print("  run queue: %s replaces %s on the watcher's first runs pass (its refiles:)" % (new, old))
    # v18.2 (K6): the work orders already in flight, placed at their stages by the install, never replayed
    flight_error = None
    try:
        import floor
        found = floor.place(config, time.time(), dry=True) if config.floor["enabled"] else []
        # v19 (K1): a task whose order this install places is not one to ground: the plan reads the record as it will be
        placing = {p["task"] for p in found}
        import factory_config                 # V20 (K2): a release that retires the orchestrator leaves it no work
        retires = number(release) >= number(factory_config.RETIRED_TYPES["orchestrator"])
        for line in floor.plan_lines(found, [t for t in floor.to_resume(config) if t not in placing], retired=retires) \
                if config.floor["enabled"] else []:
            print("  " + line)
    except Exception as problem:              # said here; the install's own placing stops it below
        flight_error = "%s: %s" % (type(problem).__name__, problem)
        print("  work orders in flight: cannot be read (%s); the install will stop before its release line" % flight_error)
    # v19.1 (K6): the board's record, converted in one step with the factory down; a note the kit cannot read, or one the
    # round trip would change, stops the install here, before anything is written
    import board
    try:
        will_hold = {}                        # the orders as they will stand: those in the record, and those placed now
        try:
            import floor
            will_hold = dict(floor.read(config)["orders"])
            for p in (found if config.floor["enabled"] and not flight_error else []):
                will_hold.setdefault(p["order"], {"trade": p["trade"], "task": p["task"],
                                                  "stage": p["stage"] or floor.UNPLACED})
        except Exception:
            will_hold = {}
        plan = board.convert_factory(config, time.time(), dry=True, floor_orders_now=will_hold)
        for line in board.plan_lines(plan):
            print("  " + line)
        after = board.load(config.vault_dir) if plan.get("already") else plan["record"]
        for line in rollup.flight_lines({} if plan.get("already") else will_hold, after):   # V20 (K1)
            print("  " + line)
        planner_found = None
        if "v19.2" in releases:              # the second review of #44 (F2): a task done before the conversion stays done
            rec = board.load(config.vault_dir) if plan.get("already") else plan["record"]
            for line in board.done_before_lines(*board.done_before_plan(rec)):
                print("  " + line)
        if "v19.3" in releases:              # v19.3 (K10): what the planner takes over, as the plan says
            import plannerinstall
            rec = board.load(config.vault_dir) if plan.get("already") else plan["record"]
            planner_found = plannerinstall.found_in(config, rec)
            for line in plannerinstall.plan_lines(config, planner_found, settings=False):   # V20: said once, above
                print("  " + line)
        if "v19.4" in releases:              # v19.4 (K4): merges before the install, one merge order a repository
            import mergeinstall
            for line in mergeinstall.plan_lines(mergeinstall.found(config)):
                print("  " + line)
        for line in rollup.first_job_lines(rollup.first_jobs(config, after, planner_found, window=bool(changes))):
            print("  " + line)                # V20 (K1): what each agent's first job will be after factory up
    except (board.Unreadable, board.Refused) as problem:
        lib().refuse(str(problem))
    for stem, steps in new_agents.items():
        print("  the %s's folder, made as `factory new` makes an agent (%s):" % (config.agents[stem]["type"], stem))
        for label, _, _ in steps:
            print("    " + label)
    if not board.exists(config.vault_dir):
        up = conversion_blocked(config)
        if up:
            lib().refuse("the board's record is converted with the factory down, and %s %s up: factory down, then "
                         "factory apply kit %s again; nothing has been written" % (", ".join(up), "is" if len(up) == 1
                                                                                     else "are", release))
    if closes:
        print("  issues it closes: %s (%d at the top of issues), handed to %s"
              % (", ".join(closes), at_the_top(config, closes), millwright))
    if defects:                              # the review of #34 (item 1): never the owner's to answer
        for c in defects:
            print("  the kit's own settings would fail: %-14s %s  (%s)" % (c["agent"], c["path"], c["what"]))
        lib().refuse("the settings the kit writes for %s would still fail %d check%s: a defect in the kit, never a hand "
                     "edit; report it to the kit (an issues letter, `a fix in the kit`); nothing has been written"
                     % (release, len(defects), "" if len(defects) == 1 else "s"))
    if stuck:                                # v18.1 (K3): a hand edit is the owner's to answer, never --yes's
        if yes:
            lib().refuse("a settings file edited by hand would make %d check%s fail: --yes is not an answer to that; "
                         "run without --yes to be asked, or put the edit in factory.toml (or undo it) first"
                         % (len(stuck), "" if len(stuck) == 1 else "s"))
        confirm(False, "Go on, with those checks failing until the edit is resolved?")
    confirm(yes, "Install %s?" % release)
    hold_kit(config, held, planned, broken, first)
    # V20 (K5): the way back, before anything changes; each step after it is marked (wayback.step)
    root_files = [(dispatcher_path, "0644"), (registry_path(config), "0644"), (managed_path, "0644"),
                  (config.ops["seal_bin"], "0755")] + [(os.path.join(trigger_dir(config), n), "0755") for n in hook_files]
    root_dirs = [lib_dir] + ([os.path.dirname(trigger_dir(config)), trigger_dir(config)] if trigger is not None else [])
    try:
        way, way_made = wayback.make_point(config, release, KIT, repos, root_files, root_dirs, hooks_path_of,
                                           kit_changed=kit_changed + kit_added, first=first)
    except (RuntimeError, OSError) as problem:
        raise lib().Failed("the way back could not be made (%s); nothing has been written" % problem)
    if not way_made and (kit_changed or kit_added):      # one from before these changed: it holds no copy of them
        print("what this install replaces is in %s" % wayback.keep_beside(KIT, kit_changed + kit_added, way))
    print("the way back, should this stop part way or be undone: %s (%s)" % (
        wayback.command(way), "made now" if way_made else "kept from the run that stopped"))
    sys.stdout.flush()
    wayback.step("point")

    # 4. check out, 5. the pin, 6. root parts (the registry before the settings that send sessions to it),
    # 7. the release line, 8. the window
    ended = restarts.let_go(config)          # v2.0.0 (part 6): a restart the halt holds goes no further on another release
    if ended:
        print(ended)
    if kit_changed:                          # v20.5 (K4): kept in the way back; the release lands clean
        out = git_ok("checkout", "--quiet", "--", *kit_changed)
        if out.returncode != 0:
            raise lib().Failed("the kit's changed files could not be put back to %s: %s" % (
                config.kit_release, out.stderr.strip()))
    for rel in kit_added:
        with contextlib.suppress(FileNotFoundError):
            os.remove(os.path.join(KIT, rel))
    out = git_ok("checkout", "--quiet", "--detach", release)
    if out.returncode != 0:
        raise lib().Failed("git checkout %s failed: %s" % (release, out.stderr.strip()))
    if broken:
        repair.made_whole(config)
    wayback.step("checkout")
    if pin_due:
        pin_hooks(pin, hooks)
    wayback.step("pin")
    if dispatcher_due or registry_due:
        sudo_folder(lib_dir)
    if dispatcher_due:
        sudo_install(dispatcher.decode("utf-8"), dispatcher_path, "0644")
    if registry_due:
        sudo_install(json.dumps(updated, indent=1, sort_keys=True) + "\n", registry_path(config), "0644")
    if settings_due:
        sudo_install(settings, managed_path, "0644")
    seal = seal_text(config)
    seal_due = installed_text(config.ops["seal_bin"]) != seal
    if seal_due:
        sudo_install(seal, config.ops["seal_bin"], "0755")
    if trigger is not None:
        if trigger_due:
            sudo_folder(os.path.dirname(trigger_dir(config)))
            sudo_folder(trigger_dir(config))
            for name, text in hook_files.items():
                sudo_install(text, os.path.join(trigger_dir(config), name), "0755")
        import housekeep
        import theloop
        os.makedirs(theloop.merges_dir(config), exist_ok=True)    # v19.4 (K4): the owner's, where each merge is recorded
        os.makedirs(housekeep.open_dir(config), exist_ok=True)    # v19.4 (K5): where a housekeeping run's marker is
        failed = set_hooks_paths(config, repos)
        if failed:
            raise lib().Failed("the hook path did not read back in %s" % ", ".join(failed))
    wayback.step("root")
    # v18.1 (K3), the review of #34 (item 1): the settings, as `factory apply settings` writes them, only once the
    # checkout and the root parts have succeeded: a run that stops before this leaves every file and record as it was
    for st in plan_settings:
        if st["state"] != "toml":
            continue
        with open(st["path"] + ".tmp", "w", encoding="utf-8") as handle:
            handle.write(will[st["path"]])
        os.replace(st["path"] + ".tmp", st["path"])
        fleetsettings.write_record(config, st["stem"], st["want"])
        print("settings %s: written (%s)" % (st["stem"], st["path"]))
    wayback.step("settings")
    # the letter before the release line (review of #2): a letter that cannot be filed stops the run with kit_release
    # unchanged, so the next run still sees a new release and sends it; everything before this is safe to repeat
    # v14 (K6): one letter per release, in order; what went is recorded, so a run that stops partway continues and never
    # sends one twice; kit_release becomes the target only after the last
    if upgrade and one_letter(release):
        progress = read_json(progress_path(config), {"sent": []})
        sent = [r for r in progress.get("sent", []) if isinstance(r, str)]
        if all(r in sent for r in brought):
            print("  the letter for the walk went in an earlier run")
        else:
            if os.environ.get("FACTORY_TEST_FAIL_LETTER") in releases:     # the tests' way to stop a run at the letter
                raise lib().Failed("cannot file the vault's letter for %s (a test stop); run kit %s again"
                                   % (release, release))
            for line in tell_the_vault_once(config, release, [r for r in brought if r not in sent], carried_only,
                                            lambda r: manifests[r] if r in manifests else read_manifest_at(r)):
                print(line)
            write_json(progress_path(config), {"to": release, "sent": list(brought)})
        wayback.step("letter " + release)
    elif upgrade:
        progress = read_json(progress_path(config), {"sent": []})
        sent = [r for r in progress.get("sent", []) if isinstance(r, str)]
        places = letter_places(releases)
        for r in releases:
            if r in sent:
                print("  %s: its letter went in an earlier run" % r)
                continue
            if os.environ.get("FACTORY_TEST_FAIL_LETTER") == r:     # the tests' way to stop a run between two letters
                raise lib().Failed("cannot file the vault's letter for %s (a test stop); run kit %s again" % (r, release))
            for line in tell_the_vault(config, r, places[r]):
                print(line)
            sent.append(r)
            write_json(progress_path(config), {"to": release, "sent": sent})
            wayback.step("letter " + r)
    import fleetruns                         # v17.9 (K6): a factory made before v16.8 never had it
    fleetruns.ensure_withdrawn(config)
    if config.floor["enabled"]:              # v18.2 (K6): before the release line, so a failure is run again whole
        try:
            import floor
            floor.place(config, time.time())
        except Exception as problem:
            raise lib().Failed("placing the work orders in flight failed (%s: %s); run kit %s again"
                               % (type(problem).__name__, problem, release))
    wayback.step("place")
    import board                             # v19.1 (K6): after the placing, so the orders placed convert at their stages
    if not board.exists(config.vault_dir):
        try:
            import floor
            if config.floor["enabled"] and floor.read(config)["orders"]:   # an order's holds, as links (none: none)
                try:
                    import taskholds
                    owed, waiting = taskholds.inputs(config, time.time())
                    floor.held_orders_pass(config, time.time(), owed, waiting)
                except Exception as problem:        # the watcher's first floor pass reads them and files the links
                    print("  holds: not read at the install (%s: %s); the watcher's first floor pass files them"
                          % (type(problem).__name__, problem))
            board.convert_factory(config, time.time())
            with floor.Locked(config) as data:   # the orders are the record's now: orders.json keeps the bookkeeping
                data.pop("orders_pending", None)
            floor.apply_writes(config, time.time())
        except Exception as problem:
            raise lib().Failed("converting the board's record failed (%s: %s); run kit %s again"
                               % (type(problem).__name__, problem, release))
    wayback.step("convert")
    if "v19.2" in releases and board.exists(config.vault_dir):    # the second review of #44 (F2), as the plan said
        try:
            board.finish_done_before(config.vault_dir, time.time())
        except Exception as problem:
            raise lib().Failed("finishing the orders of tasks done before the conversion failed (%s: %s); run kit %s "
                               "again" % (type(problem).__name__, problem, release))
    wayback.step("finish")
    for stem, steps in new_agents.items():   # v19.3 (K10): the planner's folder, then each step read back
        for label, do, _ in steps:
            do()
            print("%s: %s" % (stem, label.strip()))
        for label, _, check in steps:
            problem = check()
            if problem:
                raise lib().Failed("the %s's folder: %s: %s; run kit %s again" % (stem, label.strip(), problem, release))
    wayback.step("planner folder")
    if "v19.3" in releases and board.exists(config.vault_dir):    # v19.3 (K10), as the plan said
        try:
            import plannerinstall
            plannerinstall.apply(config, time.time())
        except Exception as problem:
            raise lib().Failed("handing the planner its gaps and first jobs failed (%s: %s); run kit %s again"
                               % (type(problem).__name__, problem, release))
    wayback.step("planner")
    if "v19.4" in releases:                  # v19.4 (K4), as the plan said: the loop's next pass makes the orders
        try:
            import mergeinstall
            mergeinstall.apply(config, mergeinstall.found(config))
        except Exception as problem:
            raise lib().Failed("recording the merges before the install failed (%s: %s); run kit %s again"
                               % (type(problem).__name__, problem, release))
    wayback.step("merges")
    pace_install(config, release, time.time())    # v19.6 (K1): before the release is recorded
    wayback.step("pace")                       # v19.6 (K1) carried in V20: the anchor taken
    set_release(config, release)
    if os.path.exists(progress_path(config)):
        os.remove(progress_path(config))
    wayback.step("release")
    pages = rerender_pages(config, release)
    wayback.step("pages")
    # V20 (K1): the installed release applied again with nothing due changes nothing, the record included
    idle = (not first and not upgrade and not older and not changes and not pages and not new_agents and not kit_changed and not kit_added and not (
        pin_due or dispatcher_due or registry_due or settings_due or seal_due or trigger_due or hooks_moved)
        and not any(st["state"] == "toml" for st in plan_settings))
    # v15.3 (K1): the install is pending until a read-back passes; only then does the record take its line
    if idle:
        if way_made:                          # V20 (K5): nothing to go back from
            shutil.rmtree(way, ignore_errors=True)
        print("%s is installed and every part is as it gives it: nothing written" % release)
    else:
        at, day = local_now(config)            # v21 (K8): the record's line carries the install's day, not verify's
        write_json(applied_path(config), {"release": release, "releases": releases, "from": config.kit_release,
                                          "commit": ctx.commit, "downgrade": bool(older), "pending": True,
                                          "pages": pages, "installed_at": at, "installed_day": day})
    wayback.step("applied")
    if changes:
        window = write_window(config, release, millwright, changes, time.time(), releases)
        try:
            spawn_millwright(config, millwright, release, window, closes)
        finally:                               # v21.8: its job is a letter when it did not start: the install has ended
            wayback.step("window")
            wayback.stamp_installed(config)    # the rulings of 2026-12-05: the install's end, for the way back's list
            repairs_replaced(config, release, closes)
        print("window open until %s. When the millwright reports, run: kit verify" % time.strftime("%Y-%m-%d %H:%M", time.localtime(window["expires_at"])))
    else:
        print("installed %s; %s" % (release, "read back once the agents are there" if first else "reading it back"))
        wayback.stamp_installed(config)
        config.kit_release = release
        if first:                              # its last step reads it back, once the agents are there (together.step_release)
            repairs_replaced(config, release, closes)      # a repair made while the list went on, when it is run again
            return
        try:
            verify([], ctx, config)
            if closes:
                hand_closes(config, millwright, release, closes)
        finally:
            repairs_replaced(config, release, closes)


def repairs_replaced(config, release, closes):
    """v20.5 (K4): after an install, every repair it replaced leaves the record (kept in the way back), and one the
    release does not carry (its report's slug, repair.report_key, not in the walked releases' closes) is named in the
    install's last lines."""
    import repair
    rec = repair.read_json(repair.record_path(config), {"repairs": []})
    changed = False
    for r in rec.get("repairs") or []:
        if r.get("state") != "applied":
            continue
        r["state"], r["replaced_by"], changed = "replaced", release, True
        if repair.report_key(r) in closes:
            print("repair %s: %s carries it" % (r["proposal"], release))
        else:
            print("repair %s (%s) is not carried by %s: the release replaced it; where the fault is still there the millwright "
                  "files it again" % (r["proposal"], r.get("fault"), release))
    if changed:
        repair.write_json(repair.record_path(config), rec)


def planner_to_make(config, releases):
    """v19.3 (K10): {stem: the steps `factory new` takes} for the planner when the install brings it and its folder has
    no CLAUDE.md (a factory whose file names no planner gets the kit's default, factory_config.CORE); else {}."""
    stem = getattr(config, "planner", None)
    if "v19.3" not in releases or not stem:
        return {}
    a = config.agents[stem]
    directory = config.at_root(a["dir"])
    if os.path.exists(os.path.join(directory, "CLAUDE.md")):
        return {}
    import fleetagent
    return {stem: fleetagent.plan_new(config, "planner", stem, directory, False, a["model"], a["context"])}


def window_wrong(config, stem, entry):
    """v15.4 (K3): what is wrong with an agent's rendered autoCompactWindow, read back from its settings, or None. Claude
    Code takes only an integer from 100000 to 1000000 and ignores anything else in silence."""
    import factory_config
    path = os.path.join(config.at_root(entry["dir"]), ".claude", "settings.json")
    try:
        with open(path, encoding="utf-8") as handle:
            settings = json.load(handle)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return "%s is not settings JSON" % path
    if not isinstance(settings, dict) or "autoCompactWindow" not in settings:
        return None
    got = settings["autoCompactWindow"]
    if type(got) is not int or not factory_config.CONTEXT_MIN <= got <= factory_config.CONTEXT_MAX:
        return "%s: autoCompactWindow is %s, not an integer from %d to %d: Claude Code ignores it" % (
            path, json.dumps(got), factory_config.CONTEXT_MIN, factory_config.CONTEXT_MAX)
    return None


def hand_over(release, argv, config, target):
    """v16 (K1): when the code running is not the target release's, hand the run to the target's own installer before
    anything else is judged: its tag exported (git archive) to a temporary folder and its fleet-apply run there with the
    same arguments, the real checkout named, and a marker that stops a second hand-over. Nothing has changed yet, and
    the checkout moves only once that code's checks pass and the owner says yes. A target whose installer predates the
    hand-over (before v16) cannot find the checkout from its export, so this code installs it, as before."""
    if os.environ.get(HANDOVER) == release:
        return
    head = git_ok("rev-parse", "HEAD")
    if head.returncode == 0 and head.stdout.strip() == target:
        return
    try:
        own = kit_file(release, "bin/fleetkit.py").decode("utf-8", "replace")
    except FileNotFoundError:
        own = ""
    if CHECKOUT not in own:
        print("%s's installer predates the hand-over (v16): this one installs it" % release)
        return
    r = subprocess.run(["git", "-C", KIT, "archive", "--format=tar", release], capture_output=True)
    if r.returncode != 0:
        lib().refuse("cannot export %s's installer: %s" % (release, r.stderr.decode(errors="replace").strip()))
    tmp = tempfile.mkdtemp(prefix="factory-kit-%s-" % release)
    try:
        with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tar:
            try:
                tar.extractall(tmp, filter="data")
            except TypeError:                          # a Python without extraction filters
                tar.extractall(tmp)
        print("handing over to %s's own installer, exported from its tag; the kit checkout stays at %s until it says "
              "yes" % (release, head.stdout.strip()[:12]))
        sys.stdout.flush()
        env = dict(os.environ, FACTORY_TOML=config.path, **{HANDOVER: release, CHECKOUT: KIT})
        code = subprocess.call([sys.executable, os.path.join(tmp, "bin", "fleet-apply"), "kit"] + list(argv), env=env)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    raise lib().HandedOver(release, code)


def window_releases(path):
    data = read_json(path, {})
    found = data.get("releases")
    return found if isinstance(found, list) and found else [data.get("release")]


def fold_settings(config, changes, failures):
    """v16.7 (K1): the window wrote these settings files, so they are now what the kit last wrote: each one read back
    is folded into its record (<tools_dir>/fleet/settings/<stem>.json). Without this a window's edit (v15.4's
    "400000" to 400000) left the record behind, and the next change of factory.toml read as a hand edit."""
    import fleetsettings
    wrote = {os.path.realpath(c["path"]) for c in changes if c["path"] not in failures}
    for stem in config.agents:
        path = fleetsettings.settings_path(config, stem)
        if os.path.realpath(path) not in wrote:
            continue
        data, problem = fleetsettings.load(path)
        if problem is None:
            fleetsettings.write_record(config, stem, data)
            print("  rec  %-14s the settings record now holds what the window wrote" % stem)


OWNER_SETTINGS = "the owner: run `factory apply settings`"
OWNER_RELEASE = "the owner: run `factory apply kit %s` again"
NOBODY = "nobody inside the factory: report it to the kit (`issues`)"


def fixer_of(config, c, listed):
    """v18.1 (K4): who fixes a change that does not read back, and how. listed: the real paths the open window lists."""
    import fleetsettings
    settings = {os.path.realpath(fleetsettings.settings_path(config, stem)) for stem in config.agents}
    real = os.path.realpath(c["path"])
    if real in listed:
        fix = "the millwright: the window lists it"
    elif real in settings:
        fix = OWNER_SETTINGS
    else:
        fix = "the owner: no open window lists it; run `factory apply kit %s` again" % c.get("release", "")
    if c["check"] == "first_line" and importline.is_import(c["expect"]):
        fix += "; the line to put: %s" % c["expect"]
    return fix


def read_back_lines(config, changes, listed):
    """The ok and FAIL lines of a read-back, each FAIL with its fixer. -> (lines, the failed paths)."""
    lines, failed = [], []
    for c in changes:
        wrong = read_back(c)
        if wrong is None:
            lines.append("  ok   %-14s %s" % (c["agent"], c["path"]))
        else:
            lines.append("  FAIL %-14s %s  %s  -> %s" % (c["agent"], c["path"], wrong, fixer_of(config, c, listed)))
            failed.append(c["path"])
    return lines, failed


def window_changes(config, releases, release, failures):
    """The merged changes of the releases a window (or an install) walked, each from its manifest in the kit; a
    manifest another in the walk carries is read from that one (V20, K1)."""
    walked = releases or [release]
    manifests = {}
    for r in walked:
        manifest_file = os.path.join(KIT, "upgrades", "%s.toml" % r)
        try:
            with open(manifest_file, "rb") as handle:
                manifests[r] = tomllib.load(handle)
        except FileNotFoundError:
            manifests[r] = None
        except (OSError, tomllib.TOMLDecodeError) as problem:
            failures.append("manifest %s unreadable: %s -> %s" % (manifest_file, problem, NOBODY))
            manifests[r] = None
    import rollup
    carried = rollup.carriers(walked, manifests.get)

    def changes_of(r):
        return expand(config, manifests[r], r) if manifests[r] and r not in carried else []
    return merge(walked, changes_of)


def open_window(config):
    """The open window's (release, releases, listed real paths, expires_at), or None when no window is open."""
    try:
        with open(window_path(config), encoding="utf-8") as handle:
            window = json.load(handle)
        listed = {os.path.realpath(config.at_root(p)) for p in window["paths"]}
        return window["release"], window.get("releases") or [window["release"]], listed, float(window["expires_at"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def window_body(argv, ctx, config=None):
    """v18.1 (K4): `factory window check`, the millwright's read-back: every change of the open window read back, the
    same ok and FAIL lines verify prints, and nothing changed: no window closed, no record written, no settings folded.
    `factory verify` stays the owner's. The fence refuses it to every agent but the millwright."""
    if argv != ["check"]:
        lib().refuse("usage: factory window check")
    config = config or lib().config()
    found = open_window(config)
    if found is None:
        lib().refuse("no update window is open: nothing to read back")
    release, releases, listed, expires = found
    failures = []
    changes = [c for c in window_changes(config, releases, release, failures) if os.path.realpath(c["path"]) in listed]
    lines, failed = read_back_lines(config, changes, listed)
    for line in lines + ["  FAIL %s" % f for f in failures]:
        print(line)
    left = max(0, int(expires - time.time()))
    print("%d of %d read back; the window is open until %s (%d h %d min)" % (
        len(changes) - len(failed), len(changes), time.strftime("%H:%M", time.localtime(expires)), left // 3600,
        left % 3600 // 60))
    if failed or failures:
        raise lib().Failed("%d change(s) do not read back yet" % (len(failed) + len(failures)))


def conversion_blocked(config, sessions=None):
    """v19.1 (K6): the agents whose sessions are up: the board's record is converted with the factory down. The
    millwright is not counted: the install itself starts it for its window, and it writes neither the board nor its
    mail."""
    if sessions is None:
        try:
            import fleetagent
            sessions = fleetagent.tmux_sessions()
        except Exception:
            sessions = []
    return sorted(stem for stem, a in config.agents.items()
                  if config.session(stem) in sessions and a["type"] != "millwright")


def mcp_line(config, sessions=None):
    """v18.7 (K1.3): verify's line for the factory's MCP server, as for the monitor's parts. -> (ok, line), or None for a
    factory that runs none. sessions: the tmux sessions up (read from tmux when not given)."""
    m = config.mcp
    if not m["enabled"]:
        return None
    if sessions is None:
        import fleetagent
        sessions = fleetagent.tmux_sessions()
    address = "%s:%d" % (m["host"], m["port"])
    if m["tmux_session"] in sessions:
        return True, "ok   factory mcp %s (%s)" % (address, m["tmux_session"])
    import factory_up_settings
    if factory_up_settings.listening(config):     # the review of #41: the old service holds it; not the install's fault
        return True, ("WARN the factory's MCP server is not running: %s is held by another server (the old mailroom "
                      "service?)  -> the owner: carry its settings (factory mcp settings --from <its mailroom.json>), "
                      "stop it (sudo systemctl disable --now mailroom), then factory down and factory up" % address)
    return False, "FAIL the factory's MCP server is not running (%s, %s)  -> the owner: factory up" % (
        m["tmux_session"], address)


def boxes_read(config, sessions=None, read=None):
    """v20.4 (K4): the agents whose sessions are up, and those of them whose input box the kit's one sender can read
    (bin/typist.py, as it reads a box before typing). Nothing is typed. -> (read, up), lists of stems."""
    import fleetagent
    import typist
    sessions = fleetagent.tmux_sessions() if sessions is None else sessions    # v21.8: one with only a shell too, so
    # a release that ends claude in every session fails here, and is not passed over as none up
    up = [stem for stem in config.agents if config.session(stem) in sessions]
    read = read or (lambda stem: typist.box(typist.capture("tmux", config.session(stem) + ":")) is not None)
    return [stem for stem in up if read(stem)], up


def boxes_line(config):
    """verify's line for the sessions' input boxes: (ok, line), or None with no session up. None read of two or more
    fails, naming the two ways through: a restart, and the release's way back."""
    got, up = boxes_read(config)
    if not up:
        return None
    if got or len(up) < 2:
        unread = [s for s in up if s not in got]
        return True, "ok   input boxes: read %d of %d running sessions%s" % (
            len(got), len(up), "" if not unread else " (not %s: it is named on Health while its turn is over)"
            % ", ".join(unread))
    import wayback
    return False, ("FAIL input boxes: read 0 of %d running sessions (%s): the kit cannot check a line it types into "
                   "any of them  -> the owner: restart them (factory restart <agent>), or go back: factory down, then "
                   "python3 %s" % (len(up), ", ".join(up), os.path.join(wayback.point_dir(config), "back.py")))


def verify(argv, ctx, config):
    refuse = lib().refuse
    path = window_path(config)
    if not os.path.exists(path):
        backfill(config)       # v15.3: never while a window is open, when kit_release may name a release not read back
    window = True
    try:
        with open(path, encoding="utf-8") as handle:
            release = json.load(handle)["release"]
    except FileNotFoundError:
        # no window: the same read-back of what the installed release holds, for the owner's schedule (cron) as much as
        # by hand; nothing is closed (the v10 review: verify should not run only on demand)
        window, release = False, config.kit_release
        if not release:
            refuse("no update window is open and no release is installed (project.kit_release): nothing to check")
        print("no update window is open: checking what %s installed" % release)
    except (OSError, ValueError, KeyError, TypeError) as problem:
        release = None
        print("the window file is unreadable (%s); closing it" % problem)
    failures = []
    if release:
        # v14 (K6): every release the run walked, from the window or, once it is closed, from the record apply keeps
        applied = read_json(applied_path(config), {})
        releases = window_releases(path) if window else (
            applied.get("releases") if applied.get("release") == release and isinstance(applied.get("releases"), list)
            else [release])

        changes = window_changes(config, releases, release, failures)
        found = open_window(config) if window else None
        listed = found[2] if found and found[3] > time.time() else set()
        lines, failed = read_back_lines(config, changes, listed)      # v18.1 (K4): each FAIL with its fixer
        for line in lines:
            print(line)
        for f in [x for x in failures if x.startswith("manifest ")]:
            print("  FAIL %s" % f)
        failures += failed
    for line in getattr(config, "retired_lines", []):   # the review of #45 (planner 9): never dropped in silence
        print("  ignored: " + line)
    if installed_text(config.ops["managed_settings"]) != json.dumps(managed_settings(config), indent=2) + "\n":
        print("  FAIL managed settings differ from this release's  -> " + OWNER_RELEASE % release)
        failures.append("managed settings")
    try:
        with open(registry_path(config), encoding="utf-8") as handle:
            mine = json.load(handle)["factories"][config.slug]
    except (OSError, ValueError, KeyError, TypeError):
        mine = None
    reader = os.path.join(pin_dir(config), "read_fence", "hook.py")
    if not release or mine != registry_entry(config, release, os.path.isfile(reader)):
        print("  FAIL the registry's entry for %s is not this release's  -> %s" % (config.slug, OWNER_RELEASE % release))
        failures.append("registry")
    elif not os.path.isfile(os.path.join(pin_dir(config), "write_fence", "hook.py")):
        print("  FAIL no fence pinned at %s  -> %s" % (pin_dir(config), OWNER_RELEASE % release))
        failures.append("pinned hooks")
    for repo, _ in crew_repositories(config) if os.path.isdir(trigger_dir(config)) else []:
        current = hooks_path_of(repo)
        if current != trigger_dir(config):
            print("  FAIL merge trigger %s: core.hooksPath is %s  -> %s" % (repo, current or "unset", OWNER_RELEASE % release))
            failures.append(repo)
        else:
            print("  ok   merge trigger %s" % repo)
    if release:                               # V20 (K1): what a whole release's manifest says each type ends in
        import rollup
        try:
            with open(os.path.join(KIT, "upgrades", "%s.toml" % release), "rb") as handle:
                whole = tomllib.load(handle)
        except FileNotFoundError:
            whole = {}
        except (OSError, tomllib.TOMLDecodeError) as problem:
            whole = {}
            print("  FAIL manifest upgrades/%s.toml unreadable: %s  -> %s" % (release, problem, NOBODY))
            failures.append("manifest %s" % release)
        import theloop
        lines, failed = rollup.retired_read_back(config, whole, lambda stem: theloop.tmux_running(config, stem))
        repo_lines, repo_failed = rollup.repositories_read_back(
            whole, crew_repositories(config), trigger_dir(config), hooks_path_of, OWNER_RELEASE % release)
        for line in lines + repo_lines:
            print(line)
        failures += failed + repo_failed
    if os.path.isdir(trigger_dir(config)):     # the review of #46 (9): the hooks themselves, and where they write
        failures.extend(trigger_read_back(config, release))
    if config.monitor.get("enabled"):
        import factory_up_settings     # puts the kit's hooks/ on the path, for factory_config
        import factory_config
        mod = os.path.realpath(factory_up_settings.plugin_path(config, factory_config.MONITOR_MOD))
        if not any(os.path.realpath(factory_up_settings.plugin_path(config, p)) == mod for p in config.launcher["plugin_dirs"]):
            print("  WARN the monitor is on, but no launcher.plugin_dirs entry is the kit's mod (%s): agents start "
                  "without it, and the monitor shows them with no heartbeat" % mod)
    got = mcp_line(config)                    # v18.7 (K1.3): the factory's MCP server, which `factory up` starts
    if got is not None:
        print("  " + got[1])
        if not got[0]:
            failures.append("factory mcp")
    import fleetruns                          # v17.9 (K6): the folder a requester withdraws into; verify only reads
    if not os.path.isdir(fleetruns.withdrawn_dir(config)):
        print("  FAIL the run-request queue has no withdrawn/ (%s)  -> the owner: run factory runs, or the release again"
              % fleetruns.withdrawn_dir(config))
        failures.append("withdrawn folder")
    for stem, entry in config.agents.items():          # v15.4 (K3): the window Claude Code takes, an integer, or none
        wrong = window_wrong(config, stem, entry)
        if wrong:
            print("  FAIL %-14s %s  -> %s" % (stem, wrong, OWNER_SETTINGS))
            failures.append("%s autoCompactWindow" % stem)
    import fleetsettings                     # v14 (K5): settings that differ from what factory.toml gives, as diffs
    if window and release:
        fold_settings(config, changes, failures)
    fleetsettings.report(config)
    import fleetagent                        # v17.4 (K1): a page whose block is not the kit's, or that has none
    for stem, page, what in fleetagent.block_findings(config):
        print("  WARN page %-9s %s: %s" % (stem, page, fleetagent.FINDING_WORDS[what]))
    import repair                            # v20.5 (K4): the release installed, every repair on it, every hand change
    for line in repair.status_lines(config):
        print("  " + ("WARN " if line.startswith("changed with no repair") else "     ") + line)
    boxes = boxes_line(config)               # v20.4 (K4): proved able to type before it says yes; printed last
    if boxes is not None and not boxes[0]:
        failures.append("input boxes")
    # v18.1 (K4): a failed verify leaves an open window open, so the millwright can fix what it missed; the window
    # closes when verify passes or when it expires (ops.update_window_hours), whichever is first
    found = open_window(config) if window else None
    still = bool(failures) and found is not None and found[3] > time.time()
    if window and not still:
        os.remove(path)
        print("window closed")
    if not failures:                         # #34's follow-up 1: a pass clears what the millwright was told
        told = config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "verify-told.json"))
        if os.path.exists(told):
            os.remove(told)
    if boxes is not None:
        print("  " + boxes[1])
    if failures:
        if still:
            tell_millwright(config, release, failures)
            left = max(0, int(found[3] - time.time()))
            raise lib().Failed("%d check(s) failed; each line says whose fix it is. The install is not recorded until a "
                               "kit verify passes; the window stays open until %s (%d h %d min)" % (
                                   len(failures), time.strftime("%H:%M", time.localtime(found[3])), left // 3600,
                                   left % 3600 // 60))
        raise lib().Failed("%d check(s) failed; each line says whose fix it is. The install is not recorded until a kit "
                           "verify passes%s" % (len(failures), "; the window is closed" if window else ""))
    record_install(config)
    import wayback                           # V20 (K5): kept until the owner takes it away
    try:
        kept = wayback.read_point(wayback.point_dir(config))
    except RuntimeError:
        kept = None
    if kept is not None:
        print("the way back to %s is kept at %s: once the factory runs well on %s, `factory apply kit forget` takes it "
              "away (and what the board's conversion replaced with it)" % (kept.get("from"), wayback.point_dir(config),
                                                                        kept.get("to")))


VERIFY_ASK = "a reply: once `factory window check` reads every listed change back; the owner reads it"


def tell_millwright(config, release, failures):
    """v18.1 (K4): after a failed verify with the window still open, a letter in issues tells the millwright which
    lines failed, and it is poked: the owner's console line says the same."""
    import fleetagent
    stem = millwright_of(config)
    if not stem:
        return
    mine = [f for f in failures if isinstance(f, str) and os.path.isabs(f)]
    if not mine:
        return
    # the review of #34 (item 2): one letter per set of failing lines; a verify that fails on the same lines again
    # files nothing and pokes no one
    told_path = config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "verify-told.json"))
    told = {"release": release, "lines": sorted(mine)}
    if read_json(told_path, None) == told:
        print("the millwright was already told of these lines (%s): no second letter" % release)
        return
    body = ("`factory verify` of release %s failed. These changes the window lists do not read back:\n\n%s\n\n"
            "Fix each with the Write or Edit tool while the window is open, run `factory window check` until every line "
            "reads ok, and reply with its lines. Never call a change in place on your own reading." % (
                release, "\n".join("- `%s`" % f for f in mine)))
    try:
        letter = fleetagent.file_letter(config, stem, "verify %s failed" % release, "Verify of %s failed" % release,
                                        VERIFY_ASK, body, next_free=True, sender="factory")
    except OSError as problem:
        print("the millwright's letter could not be filed (%s): tell it which lines failed" % (problem.strerror or problem))
        return
    write_json(told_path, told)
    print("letter to %s: %s" % (stem, letter))
    print(fleetagent.poke(config, stem, None, letter))


def body(argv, ctx, config):
    if os.environ.get(HANDOVER) and os.environ.get(CHECKOUT):     # v16 (K1): the plugin paths verify reads, too
        import factory_config
        factory_config.KIT = KIT
    if argv[:1] == ["verify"]:
        if len(argv) != 1:
            lib().refuse("usage: kit verify")
        return verify(argv, ctx, config)
    import wayback
    if argv[:1] == ["forget"]:                # V20 (K5): the owner takes the way back away, once read back
        if len(argv) != 1:
            lib().refuse("usage: kit forget")
        try:
            print(wayback.forget(config, read_json(applied_path(config), {})))
        except RuntimeError as problem:
            lib().refuse(str(problem))
        return 0
    try:
        return apply_release(argv, ctx, config)
    except lib().Failed as failure:          # V20 (K5): a run that stops part way names the one command that goes back
        try:
            kept = wayback.read_point(wayback.point_dir(config))
        except RuntimeError:
            kept = None
        if kept is None or "nothing has been written" in str(failure):
            raise
        raise lib().Failed("%s; or go back to %s as it was: %s" % (
            failure, kept.get("from"), wayback.command(wayback.point_dir(config))))
