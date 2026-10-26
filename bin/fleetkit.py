"""fleetkit.py -- `fleet-apply kit vN` and `fleet-apply kit verify`: installing a kit release. Standard library only.

Called by fleet-apply inside fleetlib.run_script, so the CLAUDECODE refusal and the run log already apply:
    body(argv, ctx, config)   argv is everything after `kit`; config is a factory_config.Config.
Raises fleetlib.Refused (exit 2, nothing changed) or fleetlib.Failed (exit 1).

`kit vN`, in order; every check runs before anything changes:
  1. the kit is a git checkout with no tracked changes, and tag vN exists
  2. the release's manifest, upgrades/vN.toml read from the tag (optional), parses, and every path it names
     expands inside the project root and outside what no window may open
  3. the plan is printed; `y` (or --yes) to go on
  4. the kit checks out vN (detached)
  5. root-owned parts, each only if it differs from what is installed: the managed settings (the fence for
     every session, and the refusal of the fleet commands), and the append-only seal command; both by sudo
  6. project.kit_release in factory.toml becomes vN
  7. if the manifest lists changes: the update window opens (ops.update_window, for ops.update_window_hours)
     and the millwright is started with its job
`kit verify`: reads every listed change back, checks the installed managed settings, closes the window.
The manifest format is docs/upgrade-toml.md.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import tomllib

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)
RELEASE = re.compile(r"^v[0-9]{1,4}$")
CHECKS = ("first_line", "contains", "settings_hook", "exists")
FLEET_COMMANDS = ("fleet-apply", "fleet-repo-new", "fleet-env-promote", "fleet-seal")
# the same commands under `factory` (factorycli.py): the owner's alone, refused like their old names
FACTORY_SUBCOMMANDS = ("apply", "verify", "repo-new", "env-promote")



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
        "roots": config.roots,
        "vault": config.vault_dir,
        "correspondence": config.correspondence,
        "model": agent["model"],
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
    """What no update window may open: the factory's settings, the window itself, the kit, the owner's data."""
    return [config.path, config.at_root(config.ops["update_window"]), os.path.realpath(KIT), config.at_root(config.data_dir)]


def expand(config, manifest):
    """-> list of (path, check, expect, what). Refuses a malformed manifest or a path no window may open."""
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
        if check == "settings_hook" and change.get("event") not in ("PreToolUse", "PostToolUse", "Stop", "SessionStart", "UserPromptSubmit", "SubagentStop"):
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
            out.append({"path": path, "check": check, "expect": expect, "event": change.get("event"), "what": change["what"], "agent": stem})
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


def read_back(change):
    """None when the change is in place, else what is wrong."""
    path = change["path"]
    if not os.path.isfile(path):
        return "missing"
    if change["check"] == "exists":
        return None
    with open(path, encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    if change["check"] == "first_line":
        first = text.split("\n", 1)[0]
        return None if first == change["expect"] else "first line is %r" % first[:80]
    if change["check"] == "contains":
        return None if change["expect"] in text else "does not contain the expected text"
    try:
        settings = json.loads(text)
        entries = settings.get("hooks", {}).get(change["event"], [])
        commands = [h.get("command") for e in entries for h in e.get("hooks", [])]
    except (ValueError, AttributeError, TypeError):
        return "not settings JSON"
    return None if change["expect"] in commands else "no %s hook runs the expected command" % change["event"]


# ---------------------------------------------------------------- root-owned parts

def fence_module():
    import importlib.util
    path = os.path.join(KIT, "hooks", "write_fence", "hook.py")
    spec = importlib.util.spec_from_file_location("factory_fence_hook", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def managed_settings(config):
    """The managed settings every session on the machine loads: the fence (managed: it finds the agent from the session's
    project directory), and the refusal of the fleet commands, which are the owner's alone."""
    hook = os.path.join(KIT, "hooks", "write_fence", "hook.py")
    fence = fence_module().settings_command(config, hook)
    deny = []
    for name in FLEET_COMMANDS:
        deny += ["Bash(%s)" % name, "Bash(%s:*)" % name]
    for sub in FACTORY_SUBCOMMANDS:
        deny += ["Bash(factory %s)" % sub, "Bash(factory %s:*)" % sub]
    deny += ["Bash(sudo fleet-seal:*)", "Bash(sudo %s:*)" % config.ops["seal_bin"]]
    pattern = (r"fleet-(apply|repo-new|env-promote|seal)(?![A-Za-z0-9_-])"
               r"|(?<![A-Za-z0-9_.-])factory\s+(%s)(?![A-Za-z0-9_-])" % "|".join(FACTORY_SUBCOMMANDS))
    refusal = ("python3 -c 'import sys,json,re;d=json.load(sys.stdin);c=str((d.get(\"tool_input\") or {}).get(\"command\",\"\"));"
               "sys.exit(2 if d.get(\"tool_name\")==\"Bash\" and re.search(r\"%s\",c) else 0)' || "
               "{ echo 'REFUSED: no agent may run a fleet command (%s). They are for the owner alone.' >&2; exit 2; }"
               % (pattern, ", ".join(FLEET_COMMANDS + tuple("factory " + s for s in FACTORY_SUBCOMMANDS))))
    return {
        "permissions": {"deny": deny},
        "hooks": {
            "PreToolUse": [
                {"hooks": [{"type": "command", "command": fence, "timeout": int(config.fence["harness_timeout_seconds"])}]},
                {"matcher": "Bash", "hooks": [{"type": "command", "command": refusal, "timeout": 10}]},
            ]
        },
    }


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


def seal_text(config):
    with open(os.path.join(BIN, "fleet-seal"), encoding="utf-8") as handle:
        template = handle.read()
    return lib().render_seal(template, config.at_root(config.ops["seal_root"]), config.at_root(config.ops["run_log"]))


# ---------------------------------------------------------------- factory.toml and the window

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


def write_window(config, release, agent, changes, now):
    path = window_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    window = {
        "release": release,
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
        lib().refuse("the manifest lists changes, and the factory has %d millwrights (needs exactly one)" % len(found))
    return found[0]


def spawn_millwright(config, stem, release, window):
    """Start the millwright's session with its job as the first prompt, through the launcher."""
    prompt = ("Install kit release %s. Apply each change in %s/upgrades/%s.toml to every agent it names, then read each one "
              "back. The update window lets you write exactly those %d files until %s. Report what you changed, and anything "
              "you could not, in one letter to the owner's mailbox, then end. The owner runs the verify step."
              % (release, KIT, release, len(window["paths"]), time.strftime("%H:%M", time.localtime(window["expires_at"]))))
    env = dict(os.environ, CLAUDE_ARGS=shlex.quote(prompt))
    r = subprocess.run([os.path.join(BIN, "factory-up"), "up", stem], env=env)
    if r.returncode != 0:
        raise lib().Failed("the window is open but the millwright did not start (factory-up exit %d); start it by hand" % r.returncode)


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


def apply_release(argv, ctx, config):
    refuse = lib().refuse
    yes = "--yes" in argv
    args = [a for a in argv if a != "--yes"]
    if len(args) != 1 or not RELEASE.match(args[0]):
        refuse("usage: kit vN [--yes]  |  kit verify")
    release = args[0]

    # 1. the kit and the tag
    status = git_ok("status", "--porcelain", "--untracked-files=no")
    if status.returncode != 0:
        refuse("the kit at %s is not a git checkout" % KIT)
    if status.stdout.strip():
        refuse("the kit has uncommitted changes to tracked files")
    tag = git_ok("rev-parse", "--verify", "--quiet", "refs/tags/%s^{commit}" % release)
    if tag.returncode != 0:
        refuse("the kit has no release %s (no tag)" % release)
    ctx.commit = tag.stdout.strip()[:12]
    if os.path.exists(window_path(config)):
        refuse("an update window is already open (%s): run kit verify first" % window_path(config))

    # 2. the manifest, from the tag, before anything changes
    manifest = read_manifest_at(release)
    changes = expand(config, manifest) if manifest else []
    millwright = millwright_of(config) if changes else None
    settings = json.dumps(managed_settings(config), indent=2) + "\n"
    managed_path = config.ops["managed_settings"]
    settings_due = installed_text(managed_path) != settings

    # 3. the plan
    print("kit %s (%s) at %s" % (release, ctx.commit, KIT))
    print("  managed settings %s: %s" % (managed_path, "replace (sudo)" if settings_due else "unchanged"))
    print("  kit_release in %s: %s" % (config.path, release))
    if changes:
        print("  update window for %s: %d change(s), %d file(s), %s hours" % (
            millwright, len(changes), len({c["path"] for c in changes}), config.ops["update_window_hours"]))
        for c in changes:
            print("    %-14s %s  (%s)" % (c["agent"], c["path"], c["what"]))
    else:
        print("  no manifest changes: no window, no millwright")
    confirm(yes, "Install %s?" % release)

    # 4. check out, 5. root parts, 6. the release line, 7. the window
    out = git_ok("checkout", "--quiet", "--detach", release)
    if out.returncode != 0:
        raise lib().Failed("git checkout %s failed: %s" % (release, out.stderr.strip()))
    if settings_due:
        sudo_install(settings, managed_path, "0644")
    seal = seal_text(config)
    if installed_text(config.ops["seal_bin"]) != seal:
        sudo_install(seal, config.ops["seal_bin"], "0755")
    set_release(config, release)
    if changes:
        window = write_window(config, release, millwright, changes, time.time())
        spawn_millwright(config, millwright, release, window)
        print("window open until %s. When the millwright reports, run: kit verify" % time.strftime("%Y-%m-%d %H:%M", time.localtime(window["expires_at"])))
    else:
        print("installed %s" % release)


def verify(argv, ctx, config):
    refuse = lib().refuse
    path = window_path(config)
    try:
        with open(path, encoding="utf-8") as handle:
            window = json.load(handle)
        release = window["release"]
    except FileNotFoundError:
        refuse("no update window is open")
    except (OSError, ValueError, KeyError, TypeError) as problem:
        window, release = None, None
        print("the window file is unreadable (%s); closing it" % problem)
    failures = []
    if release:
        manifest_file = os.path.join(KIT, "upgrades", "%s.toml" % release)
        try:
            with open(manifest_file, "rb") as handle:
                changes = expand(config, tomllib.load(handle))
        except (OSError, tomllib.TOMLDecodeError) as problem:
            changes = []
            failures.append("manifest %s unreadable: %s" % (manifest_file, problem))
        for c in changes:
            wrong = read_back(c)
            print("  %-4s %-14s %s%s" % ("ok" if wrong is None else "FAIL", c["agent"], c["path"], "" if wrong is None else "  " + wrong))
            if wrong is not None:
                failures.append(c["path"])
    if installed_text(config.ops["managed_settings"]) != json.dumps(managed_settings(config), indent=2) + "\n":
        print("  FAIL managed settings differ from this release's")
        failures.append("managed settings")
    os.remove(path)
    print("window closed")
    if failures:
        raise lib().Failed("%d check(s) failed; the window is closed. Fix by hand, or re-run the release" % len(failures))


def body(argv, ctx, config):
    if argv[:1] == ["verify"]:
        if len(argv) != 1:
            lib().refuse("usage: kit verify")
        return verify(argv, ctx, config)
    return apply_release(argv, ctx, config)
