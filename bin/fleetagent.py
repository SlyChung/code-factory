"""fleetagent.py -- `fleet-agent-new` and `fleet-agent-retire`: adding a room to a factory, and retiring
one, in one command each. Standard library only.

Both are dry runs unless given --apply: they print every step, and with --apply they do each one and then read every one
back. The owner runs them, like every fleet command (fleetlib.run_script: the CLAUDECODE refusal and the run log).

fleet-agent-new room <name> --dir <directory> [--adopt] [--model M] [--context N] [--apply]
   1  the name is free: no agent, mailbox (live or frozen), tmux session or environment has it, and the directory is no
      other agent's lane
   2  the directory, made if missing
   3  the agent's CLAUDE.md (one import line); an existing one stops the run, unless --adopt adds the line on top.
      Its .claude/settings.json from the type's template. A room whose directory is itself a repository (a crew of
      one) gets the import line, then that repository's description from the component template
   4  the room's four subagent definitions, .claude/agents/<test-maker|implementation|review|triage>.md
   5  a component CLAUDE.md in each repository under the directory that has none
   6  the mailbox and its handled/ folder
   7  the overlay in the vault's roots folder, importing the kit's charter for the type
   8  the agent's table in factory.toml: its fence lane, its launcher entry and the monitor's roster in one
   9  the environment <prefix><name> at naming.python, once the directory has code and a declaration
  10  a letter to the vault, poked if its session is running (the planner reads the agents from factory.toml)
   (v10: no per-agent vault folders and no vault.audiences; the read hook decides who reads what)
fleet-agent-retire <name> [--apply]
   the session must be down; the mailbox moves to the frozen folder; the agent's table in factory.toml is commented out,
   dated; a letter to the vault (the overlay and the folders are the vault's to retire). Nothing is deleted.
"""
import datetime
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
HOOKS_DIR = os.path.join(os.path.dirname(BIN), "hooks")
if HOOKS_DIR not in sys.path:
    sys.path.insert(0, HOOKS_DIR)
import importline  # noqa: E402  v18.1 (K2): one reading of an import line, the whole kit's
import order_copies  # noqa: E402  v2.0.0 (part 3): where the copies are, as the fences read it
# v16 (K1): handed over, this code runs from an export of its tag; the kit is still the checkout (bin/fleetkit.py)
KIT = os.environ["FACTORY_KIT_CHECKOUT"] if os.environ.get("FACTORY_KIT_HANDOVER") and os.environ.get(
    "FACTORY_KIT_CHECKOUT") else os.path.dirname(BIN)
# the review of #34 (item 1): the templates are this code's own release's: handed over, the export of the target tag,
# while the checkout still stands at the old release until the install checks it out
AGENTS = os.path.join(os.path.dirname(BIN), "agents")
DECLARATIONS = ("environment.yml", "environment.yaml", "requirements.txt", "pyproject.toml", "setup.py")
TYPES = ("room",)
SUBAGENTS = ("test-maker", "implementation", "review", "triage", "scout")  # a room's (v17.6: factory_config.subagents_of)
SPECIALIST_GONE = ("v10 retired the specialist type: a specialist is a room whose crew is one repository. "
                   "Run `factory new room` in that repository's folder")


def lib():
    import fleetlib
    return fleetlib


def load_config():
    """The factory's settings; run_script has already read them once, or stopped."""
    return lib().config()


# ---------------------------------------------------------------- templates

def values_for(config, stem, kind, directory, model, context):
    """Every {{placeholder}} the templates use (agents/README.md lists them)."""
    vault = config.vault
    entry = config.agents.get(stem, {})
    return {
        "stem": stem, "type": kind, "dir": directory,
        "project": config.name, "root": config.root, "kit": KIT, "release": config.kit_release or "unreleased",
        "config": config.path,
        "owner": config.owner, "owner_mailbox": config.owner_mailbox,
        "vault": config.vault_dir, "roots": config.roots, "correspondence": config.correspondence,
        "copies": order_copies.top(config),          # v2.0.0 (part 3, K1): where each order's own copy is
        "rules_page": os.path.join(config.vault_dir, vault.get("rules_page", "")),
        "may_do_page": os.path.join(config.vault_dir, vault.get("may_do_page", "")),
        "model": model, "context": str(context), "hooks": os.path.join(KIT, "hooks"),
        "python": config.ops["system_python"],       # v20.6: every hook runs under the factory's 3.11+, never python3
        "planner": config.planner or "",
        # v19.3 (K10): an older release's template names the orchestrator; its mailbox, read as retired, stays
        "orchestrator": next(iter(getattr(config, "retired", {})), "orchestrator"),
        "mailbox": config.mailbox(stem) if stem in config.agents else stem,     # v17.4 (K1): the millwright's is issues
        "lane": lane_text(config, stem) if entry.get("type") == "millwright" else "",
        "allow": list(entry.get("allow", [])),
        "deny": list(entry.get("deny", [])) + [os.path.join(config.vault_dir, p) for p in vault.get("deny_pages", [])],
        "component": "", "test_command": "_(the command that runs this repository's whole suite)_",
    }


def fill_text(text, values):
    def one(match):
        value = values[match.group(1)]
        if isinstance(value, list):
            raise KeyError("{{%s}} is a list and may appear only as a whole JSON string" % match.group(1))
        return str(value)
    return re.sub(r"\{\{([a-z_]+)\}\}", one, text)


# v15.4 (K3): the placeholders a settings template's string renders as an integer when it is exactly that placeholder.
# Claude Code takes autoCompactWindow only as an integer and ignores a string without a word.
INTEGERS = ("context",)


def fill_json(template, values):
    """A settings template: a string that is exactly a list placeholder expands to that many strings (none if empty);
    one that is exactly {{context}} renders as an integer. Text around it, or any other placeholder, renders as text."""
    def walk(node):
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        if isinstance(node, list):
            out = []
            for item in node:
                whole = re.fullmatch(r"\{\{([a-z_]+)\}\}", item) if isinstance(item, str) else None
                if whole and isinstance(values.get(whole.group(1)), list):
                    out += values[whole.group(1)]
                else:
                    out.append(walk(item))
            return out
        if isinstance(node, str):
            whole = re.fullmatch(r"\{\{([a-z_]+)\}\}", node)
            if whole and whole.group(1) in INTEGERS:
                return int(values[whole.group(1)])
            return fill_text(node, values)
        return node
    return walk(json.loads(template))


def _definition(config, kind, name, text):
    """v19.6 (K3): a subagent's definition as a new agent gets it: the release's, with the effort factory.toml gives
    an agent of this type (its model stays as released; `factory apply settings` writes a subagent_models entry)."""
    import fleetmodels
    return fleetmodels.with_effort(text, fleetmodels.effort_for(config, kind, name))


def settings_json(config, stem, kind, values):
    """An agent's settings: its type's template filled, then (v17.9, K2) Claude Code's idle compaction where
    factory.toml sets it: `idleCompaction` and the env's CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS. Unset, neither is
    written, and Claude Code's own default applies."""
    data = fill_json(template(kind, "settings.template.json"), values)
    import theloop
    idle = {} if kind in theloop.LIST_TYPES else config.idle_compaction_for(stem, kind)   # v19.2 (K6): ignored
    if "enabled" in idle:
        data["idleCompaction"] = idle["enabled"]
    if "min_tokens" in idle:
        data.setdefault("env", {})["CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS"] = str(idle["min_tokens"])
    if not getattr(config, "fork_subagents", False):    # v19.2 (K6): Claude Code's own switch: fork mode off
        data.setdefault("env", {})["CLAUDE_CODE_FORK_SUBAGENT"] = "0"
    # v19.6 (K2): the type's subagent limits, through Claude Code's own variables (v2.1.217+)
    limits = (getattr(config, "subagent_limits", None) or {}).get(kind)
    if limits:
        env = data.setdefault("env", {})
        concurrent = limits["concurrent"]
        if kind in ("room", "inspector"):               # v2.0.0 (part 4, K3): the count of the places says how many run
            import places                               # (hooks/place_count), so Claude Code's own limit is the most there may be
            most = places.most(config)
            # a parent that waits lends its helper the place, and Claude Code counts both: twice the places, for a helper each
            concurrent = min(2 * most, _fc().cli_subagents()) or concurrent + (kind == "inspector")       # v22.2 (K1): a ruling is one order-inspector and its helpers
        env["CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS"] = str(concurrent)
        env["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"] = str(limits["depth"])
    # v19.6 (K1): who resumes after a usage limit is the gate's decision, never the CLI's own
    data["autoContinueAtUsageLimit"] = False
    # v19.6 (K3): the type's effort, read by Claude Code at the session's start (code.claude.com/docs/en/settings)
    level = (getattr(config, "effort", None) or {}).get(kind)
    if level:
        data["effortLevel"] = level
    return data


def _fc():
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks"),) if p not in sys.path]
    import factory_config as fc
    return fc


def template(*parts):
    with open(os.path.join(AGENTS, *parts), encoding="utf-8") as handle:
        return handle.read()


# ---------------------------------------------------------------- v17.4 (K1): the kit's block on every page

def overlay_template(kind):
    """A type's own page template where it has one (the millwright's: the kit writes its whole page), else the common one."""
    own = os.path.join(AGENTS, kind, "overlay.md")
    return template(kind, "overlay.md") if os.path.isfile(own) else template("overlay.md")


def lane_text(config, stem):
    """The write fence's own words for an agent's lane (hooks/write_fence/hook.py, lane_text): one source, never prose
    kept beside it."""
    import importlib.util
    path = os.path.join(KIT, "hooks", "write_fence", "hook.py")
    module = sys.modules.get("write_fence_hook")
    if module is None:
        spec = importlib.util.spec_from_file_location("write_fence_hook", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules["write_fence_hook"] = module
    return module.lane_text(config, stem)


def _overlay_block():
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks"),) if p not in sys.path]
    import overlay_block
    return overlay_block


def render_page(config, stem):
    """The page `factory new` writes for an agent today, from factory.toml and the installed release."""
    entry = config.agents[stem]
    return fill_text(overlay_template(entry["type"]),
                     values_for(config, stem, entry["type"], config.at_root(entry["dir"]), entry["model"], entry["context"]))


def render_block(config, stem):
    """The kit's block on an agent's page, markers included."""
    return _overlay_block().block_of(render_page(config, stem))


def page_path(config, stem):
    return os.path.join(config.roots, stem + ".md")


def render_pages(config, apply=False):
    """`factory apply kit` and `factory apply settings`: every page's block as the kit renders it today; the millwright's
    page whole. -> [(stem, path, outcome)]: written (its block changed), marked (markers placed around its old table, a
    page from before v17.4), unchanged, no table (reported, never guessed at), bad markers, no page. With apply, the
    written and marked pages are written in place, the rest of each page byte for byte; nothing is committed, as `factory
    new` leaves its overlay in the vault's repository."""
    ob, out = _overlay_block(), []
    for stem, entry in config.agents.items():
        path = page_path(config, stem)
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except FileNotFoundError:
            out.append((stem, path, "no page"))
            continue
        if entry["type"] == "millwright":
            want, outcome = render_page(config, stem), "written"
        else:
            try:
                had = ob.find(text) is not None
                want = ob.placed(text, render_block(config, stem))
            except ob.Malformed:
                out.append((stem, path, "bad markers"))
                continue
            except LookupError:
                out.append((stem, path, "no table"))
                continue
            outcome = "written" if had else "marked"
        if want == text:
            out.append((stem, path, "unchanged"))
            continue
        if apply:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(want)
            os.replace(tmp, path)
        out.append((stem, path, outcome))
    return out


FINDING_WORDS = {"no block": "no kit's block: factory apply settings places it, or says why it cannot",
                 "differs": "its block is not what the kit renders: factory apply settings re-renders it",
                 "bad markers": "its block's markers are broken: fix them by hand, then factory apply settings"}


def block_findings(config):
    """`factory verify` and `factory check`: [(stem, path, what)], what one of: no block, differs, bad markers."""
    ob, out = _overlay_block(), []
    for stem, entry in config.agents.items():
        path = page_path(config, stem)
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except FileNotFoundError:
            continue
        try:
            block = ob.block_of(text)
        except ob.Malformed:
            out.append((stem, path, "bad markers"))
            continue
        if block is None:
            out.append((stem, path, "no block"))
        elif (text if entry["type"] == "millwright" else block) != (
                render_page(config, stem) if entry["type"] == "millwright" else render_block(config, stem)):
            out.append((stem, path, "differs"))
    return out


# ---------------------------------------------------------------- checks

def tmux_created():
    """v21.5 (K4): -> {session: when tmux made it, or None where it does not say}."""
    r = subprocess.run(["tmux", "list-sessions", "-F", "#{session_name} #{session_created}"], capture_output=True, text=True)
    rows = [line.split() for line in r.stdout.splitlines() if line.strip()] if r.returncode == 0 else []
    return {row[0]: float(row[1]) if len(row) > 1 and row[1].isdigit() else None for row in rows}


def tmux_sessions():
    r = subprocess.run(["tmux", "list-sessions", "-F", "#{session_name}"], capture_output=True, text=True)
    return set(r.stdout.split()) if r.returncode == 0 else set()


def agents_up(sessions=None):
    """v21.8 (K2): the tmux sessions but those with no claude in them (bin/agentup.py): an agent whose session holds only
    its shell is not up. For who runs, and who is typed to; a name taken, or a folder in use, is tmux_sessions'.
    sessions: tmux's list, when the caller has it."""
    import agentup
    sessions = set(tmux_sessions() if sessions is None else sessions)
    return sessions - agentup.without(sessions)


def conda_envs():
    """Names of existing conda environments; empty when conda is not installed."""
    return set(conda_folders())


def conda_folders():
    """{an environment's name: its folder}, as conda itself says, wherever it keeps them; empty when conda is not installed."""
    if not shutil.which("conda"):
        return {}
    r = subprocess.run(["conda", "env", "list", "--json"], capture_output=True, text=True)
    try:
        envs = json.loads(r.stdout).get("envs", [])
    except ValueError:
        return {}
    if len({os.path.basename(p) for p in envs}) < len(envs):         # two of one name: conda goes by its own folders of environments, in turn
        r = subprocess.run(["conda", "config", "--show", "envs_dirs", "--json"], capture_output=True, text=True)
        try:
            dirs = [os.path.normpath(d) for d in json.loads(r.stdout).get("envs_dirs", [])]
        except (ValueError, AttributeError, TypeError):
            dirs = []
        envs = sorted(envs, key=lambda p: -dirs.index(os.path.dirname(p)) if os.path.dirname(p) in dirs else -len(dirs) - 1)
    return {os.path.basename(p): p for p in envs}


def overlaps(a, b):
    return a == b or a.startswith(b + os.sep) or b.startswith(a + os.sep)


def name_refusal(config, stem):
    """Why an agent cannot have this name, or None: a mailbox or a session of the factory's own has it."""
    if stem in (config.layout["broadcast"], config.owner_mailbox, config.layout["frozen"], config.layout["runs"]):
        return "%s is a reserved mailbox name" % stem
    own = {config.launcher["session_prefix"] + "watch": "the watcher", config.launcher["session_prefix"] + "fresh": "the watcher",
           config.launcher["session_prefix"] + "usage-check": "the usage check", config.mcp["tmux_session"]: "the MCP server",
           config.monitor["tmux_session"]: "the monitor"}
    return "%s's session would be %s, the name of %s's" % (stem, config.session(stem), own[config.session(stem)]) \
        if config.session(stem) in own else None


def lane_refusal(config, directory, others):
    """Why a folder cannot be an agent's beside those of `others`, or None."""
    if not (directory + os.sep).startswith(config.root + os.sep) or directory == config.root:
        return "%s is not inside the project root %s" % (directory, config.root)
    for other in others:
        entry = config.agents[other]
        for lane in [entry["dir"]] + entry["also_dirs"]:
            if overlaps(directory, config.at_root(lane)):
                return "%s overlaps %s's lane %s" % (directory, other, config.at_root(lane))
    for protected in (config.vault_dir, config.correspondence, config.at_root(config.data_dir), config.at_root(config.layout["tools_dir"]), KIT):
        if overlaps(directory, os.path.realpath(protected)):
            return "%s overlaps %s" % (directory, protected)
    return None


def check_free(config, stem, directory):
    refuse = lib().refuse
    if not re.fullmatch(config.naming["stem_pattern"], stem):
        refuse("%r is not a stem (naming.stem_pattern)" % stem)
    import names as naming
    if not naming.STEM_RE.fullmatch(stem):                         # v2.0.0 (K2): it is a task's last part
        refuse("%r reads as a number of the board's (t2, wo7, q4, run5, gap6, r1): name the agent otherwise" % stem)
    if stem in config.agents:
        refuse("%s is already an agent in factory.toml" % stem)
    for box in (os.path.join(config.correspondence, stem), os.path.join(config.correspondence, config.layout["frozen"], stem)):
        if os.path.lexists(box):
            refuse("the mailbox name %s is taken (%s)" % (stem, box))
    why = name_refusal(config, stem)
    if why:
        refuse(why)
    if config.session(stem) in tmux_sessions():
        refuse("a tmux session named %s is running" % config.session(stem))
    env = config.naming["env_prefix"] + stem
    if env in conda_envs():
        refuse("a conda environment named %s exists" % env)
    why = lane_refusal(config, directory, config.agents)
    if why:
        refuse(why)


# ---------------------------------------------------------------- factory.toml

def agent_table(stem, kind, rel_dir, model, context, type_model, type_context):
    lines = ["", "[agents.%s]" % stem, 'type = "%s"' % kind, 'dir = "%s"' % rel_dir]
    if model != type_model:
        lines.append('model = "%s"' % model)
    if context != type_context:
        lines.append("context = %d" % context)
    return "\n".join(lines) + "\n"


def edit_config(config, change):
    """Rewrite factory.toml through change(text) -> text, atomically, and check the result still loads."""
    import factory_config
    with open(config.path, encoding="utf-8") as handle:
        before = handle.read()
    after = change(before)
    tmp = config.path + ".fleet-new"
    with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(after)
    try:
        factory_config.load(tmp)
    except factory_config.ConfigError as problem:
        os.remove(tmp)
        raise lib().Failed("the edited factory.toml would not load (%s); left unchanged" % problem)
    os.chmod(tmp, os.stat(config.path).st_mode & 0o7777)
    os.replace(tmp, config.path)


def comment_out_table(text, stem, stamp, spaces=()):
    lines = text.split("\n")
    out, inside, found = [], False, False
    for line in lines:
        header = re.match(r"^\s*\[\[?([^\[\]]+)\]\]?\s*(#.*)?$", line)
        if header:
            name = header.group(1).strip()
            found = found or name == "agents.%s" % stem
            inside = name in ["agents.%s" % stem] + ["spaces.%s" % s for s in spaces]     # v2.0.0 (part 2): its room's go with it
        out.append("# retired %s: %s" % (stamp, line) if inside and line.strip() else line)
    if not found:
        raise lib().Failed("factory.toml has no [agents.%s] table" % stem)
    return "\n".join(out)


# ---------------------------------------------------------------- mail

def file_letter(config, to, slug, subject, asking, body, next_free=False, sender=None):
    """A letter from the owner, named and headed by the protocol; returns its path. Never overwrites: a name already
    taken fails, or with next_free takes -2, -3. It goes in the agent's own mailbox (the millwright's is issues, v14).
    sender: v17.3 (K1), the kit's own `factory` for the watcher's reports; the owner's commands leave it unset."""
    import mailnames
    who = sender or lib().owner_sender(config)
    today, stamp = lib().letter_date(config)            # v16.8 (K7): the name keeps the day, the Date line the time
    box = os.path.join(config.correspondence, config.mailbox(to) if to in config.agents else to)
    path = os.path.join(box, mailnames.build(today, who, slug))
    n = 2
    while next_free and os.path.lexists(path):
        path, n = os.path.join(box, mailnames.build(today, who, slug)[:-3] + "-%d.md" % n), n + 1
    if os.path.exists(path):
        raise lib().Failed("%s already exists" % path)
    os.makedirs(box, exist_ok=True)
    text = "**From:** %s\n**To:** %s\n**Date:** %s\n**Subject:** %s\n**Asking for:** %s\n\n%s\n" % (
        who, to, stamp, subject, asking, body)
    with open(path, "x", encoding="utf-8") as handle:
        handle.write(text)
    return path


def issues_status(config, sessions=False):
    """v17.3 (K3): `factory status`'s line for `issues`: "issues: N letters waiting", and " · the millwright is not
    running" when its session is down, as Health says it. None when nothing waits. sessions: the running tmux sessions
    (asked when not given); None when tmux cannot be asked, and then nothing is said about the millwright."""
    folder = os.path.join(config.correspondence, "issues")
    try:
        n = sum(1 for e in os.scandir(folder) if e.name.endswith(".md") and not e.name.startswith(".")
                and not e.name.lower().startswith("readme") and e.is_file(follow_symlinks=False))
    except OSError:
        return None
    if not n:
        return None
    line = "issues: %d letter%s waiting" % (n, "" if n == 1 else "s")
    wrights = [s for s, a in config.agents.items() if a["type"] == "millwright"]
    if sessions is False:
        sessions = agents_up() if shutil.which("tmux") else None
    if wrights and sessions is not None and not any(config.session(s) in sessions for s in wrights):
        line += " \u00b7 the millwright is not running"
    return line


def poke(config, to, subject, path, line=None, plain=False, now=None):
    """The one-line notice in the agent's session (launcher.session_prefix + stem): the letter's path only, never its
    subject, which stays in the letter. Reports when it is owed instead (the session is not running). line: the
    watcher's own line instead (v16.8, K1: "N letters waiting: <slug>"). The review of #45 (planner 8): the planner is
    never typed to; the kit starts it fresh for one job, and nothing it is sent is a job. V20, the halt (H2): nothing
    while the factory is halted; the letter stays filed and waits. v20.4 (K3): plain: the owner's poke, answered in plain
    words, sent or not sent and why (typist.plain). v21.4 (K6): one that went in is recorded, with the letters its
    mailbox held, and the watcher writes what followed it (fleetwatch.pokes_followed)."""
    import halt
    refused = halt.door(config)
    if refused:
        return "not poked: " + refused
    if (config.agents.get(to) or {}).get("type") in ("planner", "desk"):
        return "not poked: the %s is never typed to (one job a session, started by the kit%s)" % (
            config.agents[to]["type"], ": method/planning.md" if config.agents[to]["type"] == "planner" else "")
    import restarts                           # v2.0.0 (part 6, K1): a turn begun now would be ended half way
    if restarts.quiet(config):
        return ("%s: not sent: %s" if plain else "poke owed to %s (%s)") % (to, "the kit is starting the whole factory again")
    session = config.session(to)
    if session not in agents_up():
        return "%s: not sent: its session is not up" % to if plain else "poke owed to %s (not running)" % to
    line = line or "New mail: %s" % path
    import typist                             # v20.3 (K1): through the one sender; poked only when it went in
    import fleetwatch
    at, held = time.time() if now is None else now, fleetwatch.waiting_now(config, to)     # before: the sender may wait
    outcome, detail = typist.send(config, to, line, "poke", follow=True)   # for the turn. One shot: no next pass
    if outcome == typist.SUBMITTED:
        fleetwatch.poked(config, to, at, held)
    if plain:
        return "%s: %s" % (to, typist.plain(outcome, detail))
    if outcome != typist.SUBMITTED:
        return "poke owed to %s (%s%s)" % (to, outcome, ": " + detail if detail else "")
    return "poked %s" % session


# ---------------------------------------------------------------- fleet-agent-new

def spaces_here(config, stem, directory, which=None):
    """v2.0.0 (part 2, K1): each repository in a new room's folder, as a space: {name: (its folder, its branch)}. The branch is main
    where there is one, else the one it is on (None: main). The name is its folder's; one that is taken, or can be no space's name,
    is refused, for the owner to say. Those directly in the folder are the product's; so is the folder itself, where it is a
    repository that holds no other. Anything else may be a clone of somebody else's, and is refused until `which` says whose:
    "itself" (the folder's own repository), "direct" (those directly in it) or "inside" (all it holds)."""
    import fleetkit
    import spaces
    out = {}
    top = os.path.realpath(directory)
    if spaces.linked(top):
        lib().refuse("%s is a worktree of another repository, or a submodule, and a space is a repository of its own: make the room in "
                     "the repository's folder" % top)
    its_own = spaces.is_repository(top)
    if which == "itself" and not its_own:
        lib().refuse("%s is no repository: --repositories direct makes a space of each one directly in it, inside of all it holds" % top)
    inner = [r for d in (sorted(os.scandir(top), key=lambda d: d.name) if os.path.isdir(top) else []) if d.name[0] != "."
             and d.is_dir(follow_symlinks=False) for r in spaces.under(d.path)]
    direct = [r for r in inner if os.path.dirname(r) == top]
    if which is None and inner and (its_own or inner != direct):
        lib().refuse("%s %s: %s. Say which are the product's, and run this again with --repositories: `itself`, the folder's own; `direct`, "
                     "those directly in it; `inside`, all of them. The others take no order" % (
                         top, "is a repository, and it holds others" if its_own else "holds repositories deeper in",
                         ", ".join(os.path.relpath(r, config.root) for r in inner)))
    for repo in {"itself": [top], "direct": direct, "inside": inner}.get(which, inner or ([top] if its_own else [])):
        if not fleetkit.PLAIN_PATH.match(repo):
            lib().refuse("%s has a path the merge trigger cannot carry (letters, digits and _ . / - only): rename its folder, then "
                         "run this again" % repo)
        name = spaces.as_name(repo)
        if name is None or name in config.spaces or name in out:
            lib().refuse("the repository %s would be the space %s, %s: rename its folder, then run this again" % (
                repo, name or os.path.basename(repo), "which is there already" if name else "which is no space's name"))
        r = subprocess.run(["git", "-C", repo, "symbolic-ref", "--quiet", "--short", "HEAD"], capture_output=True, text=True)
        has_main = subprocess.run(["git", "-C", repo, "show-ref", "--verify", "--quiet", "refs/heads/main"]).returncode == 0
        if r.returncode and not has_main:
            lib().refuse("%s has no branch main and is on none: check out the branch its merges go to, then run this again" % repo)
        branch = r.stdout.strip() if r.returncode == 0 and not has_main else "main"
        out[name] = (repo, None if branch == "main" else branch)
    return out


def import_line(config, stem):
    """The one line of an agent's CLAUDE.md that loads its rules."""
    a = config.agents[stem]
    values = values_for(config, stem, a["type"], config.at_root(a["dir"]), a["model"], a["context"])
    return fill_text(template(a["type"], "CLAUDE.md").split("\n", 1)[0], dict(values, roots=config.roots))


def plan_new(config, kind, stem, directory, adopt, model, context, which=None):
    """-> list of (label, do, check) steps, after every refusal has run. do() makes the change; check() -> None or problem."""
    type_model, type_context = sys.modules["factory_config"].TYPE_DEFAULTS[kind]
    values = values_for(config, stem, kind, directory, model, context)
    import_line = fill_text(template(kind, "CLAUDE.md").split("\n", 1)[0], dict(values, roots=config.roots))
    claude_md = os.path.join(directory, "CLAUDE.md")
    if os.path.exists(claude_md):
        with open(claude_md, encoding="utf-8") as handle:
            existing = handle.read()
        if not adopt:
            lib().refuse("%s exists; read it, then re-run with --adopt to keep it and add the import line on top:\n%s"
                         % (claude_md, existing[:1500]))
    else:
        existing = None
    settings_path = os.path.join(directory, ".claude", "settings.json")
    if os.path.exists(settings_path):
        lib().refuse("%s exists; this command writes a new agent's settings and never merges" % settings_path)
    overlay = os.path.join(config.roots, stem + ".md")
    if os.path.exists(overlay):
        lib().refuse("the overlay %s exists" % overlay)
    own = spaces_here(config, stem, directory, which) if kind == "room" else {}        # v2.0.0 (part 2, K1): each repository there, a space
    repos = sorted(repo for repo, _ in own.values() if repo != directory and not os.path.exists(os.path.join(repo, "CLAUDE.md"))
                   ) if kind == "room" else sorted(d for d in (os.path.join(directory, n) for n in (os.listdir(directory) if os.path.isdir(directory) else []))
                   if os.path.isdir(os.path.join(d, ".git")) and not os.path.exists(os.path.join(d, "CLAUDE.md")))
    mailbox = os.path.join(config.correspondence, stem)
    rel_dir = os.path.relpath(directory, config.root)
    steps = []

    def write(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    def first_line_is(path, line):
        try:
            with open(path, encoding="utf-8") as handle:
                return None if importline.same(path, handle.readline().rstrip("\n"), line) else "first line is not the import"
        except OSError:
            return "missing"

    def exists(path, folder=False):
        return None if (os.path.isdir(path) if folder else os.path.isfile(path)) else "missing"

    steps.append(("2  directory %s" % directory, lambda: os.makedirs(directory, exist_ok=True), lambda: exists(directory, True)))
    if existing is None:
        agent_md = fill_text(template(kind, "CLAUDE.md"), values)
        if os.path.isdir(os.path.join(directory, ".git")):
            agent_md = agent_md.rstrip("\n") + "\n\n" + fill_text(template("component", "CLAUDE.md"),
                                                                 dict(values, component=os.path.basename(directory)))
        steps.append(("3  CLAUDE.md, importing the overlay", lambda: write(claude_md, agent_md), lambda: first_line_is(claude_md, import_line)))
    elif existing.split("\n", 1)[0] != import_line:
        def adopt_it():
            with open(claude_md, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(import_line + "\n\n" + existing)
        steps.append(("3  CLAUDE.md kept (--adopt), import line added on top", adopt_it, lambda: first_line_is(claude_md, import_line)))
    settings = json.dumps(settings_json(config, stem, kind, values), indent=2) + "\n"
    def write_settings():
        import fleetsettings                    # v14 (K5): what the kit wrote, so verify can tell an edit from a change
        write(settings_path, settings)
        fleetsettings.write_record(config, stem, json.loads(settings))
    steps.append(("3  .claude/settings.json from the %s template (model %s, context %s)" % (kind, model, context),
                  write_settings, lambda: exists(settings_path)))
    for name in _fc().subagents_of(kind):     # v17.6: every type's named subagents, as released
        path = os.path.join(directory, ".claude", "agents", name + ".md")
        src = _fc().subagent_source(kind, name).split("/")
        text = _definition(config, kind, name, template(*src))
        steps.append(("4  .claude/agents/%s.md" % name, lambda p=path, t=text: write(p, t),
                      lambda p=path: exists(p)))
    for name in _fc().skills_of(kind):        # v17.6 (K3): the type's skills, by the same step
        path = os.path.join(directory, ".claude", "skills", name, "SKILL.md")
        steps.append(("4  .claude/skills/%s/SKILL.md" % name,
                      lambda p=path, n=name: write(p, template(kind, "skills", n, "SKILL.md")), lambda p=path: exists(p)))
    for repo in repos:
        path = os.path.join(repo, "CLAUDE.md")
        page = fill_text(template("component", "CLAUDE.md"), dict(values, component=os.path.basename(repo)))
        steps.append(("5  component CLAUDE.md in %s" % os.path.basename(repo), lambda p=path, t=page: write(p, t), lambda p=path: exists(p)))
    handled = os.path.join(mailbox, config.layout["handled"])
    steps.append(("6  mailbox %s with %s/" % (mailbox, config.layout["handled"]), lambda: os.makedirs(handled), lambda: exists(handled, True)))
    overlay_text = fill_text(overlay_template(kind), values)
    charter_line = overlay_text.split("\n", 1)[0]
    steps.append(("7  overlay %s" % overlay, lambda: write(overlay, overlay_text), lambda: first_line_is(overlay, charter_line)))
    import spaces
    table = agent_table(stem, kind, rel_dir, model, context, type_model, type_context) + "".join(
        spaces.table(name, stem, os.path.relpath(repo, config.root), branch=branch) for name, (repo, branch) in own.items())
    with_it = lambda text: text.rstrip("\n") + "\n" + table  # noqa: E731
    try:                                         # refused by factory.toml's own reader before a step is done
        import tomllib
        with open(config.path, encoding="utf-8") as handle:
            sys.modules["factory_config"].Config(tomllib.loads(with_it(handle.read())), config.path)
    except (sys.modules["factory_config"].ConfigError, tomllib.TOMLDecodeError) as problem:
        lib().refuse(str(problem))

    def has_agent():
        import factory_config
        try:
            loaded = factory_config.load(config.path)
        except factory_config.ConfigError as problem:
            return "factory.toml does not load: %s" % problem
        entry = loaded.agents.get(stem)
        if not entry or entry["type"] != kind or loaded.at_root(entry["dir"]) != directory:
            return "the agent's table is not as written"
        if [n for n, (repo, _) in own.items() if (loaded.spaces.get(n) or {}).get("dir") != repo]:
            return "its spaces are not as written"
        return None
    steps.append(("8  [agents.%s] in factory.toml: lane, launcher entry, monitor roster%s" % (
        stem, "; " + ", ".join("[spaces.%s]%s" % (n, " (branch %s)" % b if b else "") for n, (_, b) in own.items()) if own else ""),
                  lambda: edit_config(config, with_it), has_agent))
    declared = [d for d in DECLARATIONS if os.path.exists(os.path.join(directory, d))]
    if kind == "room":
        steps.append(("9  its environment: `factory up %s` builds it from the list of versions, %s%s" % (
            stem, config.versions["file"], "; what %s declares goes on the list by `factory board add version`" % ", ".join(declared) if declared else ""),
                      lambda: None, lambda: None))
    letters = []
    if any(a["type"] == "vault" for a in config.agents.values()):
        vault_stem = next(s for s, a in config.agents.items() if a["type"] == "vault")
        letters.append((vault_stem, "agent-new-%s" % stem.replace("_", "-"), "New %s: %s" % (kind, stem), "a vault update",
                        "`%s` is a new %s, working in `%s`. Its overlay `%s` is the kit's template: fill in what it owns and "
                        "the contracts that bind it, then tell me it needs a restart. Add it wherever the vault lists agents "
                        "and components, and record the decision." % (stem, kind, directory, overlay)))
    for to, slug, subject, asking, body in letters:
        done = {}

        def send(to=to, slug=slug, subject=subject, asking=asking, body=body, done=done):
            done["path"] = file_letter(config, to, slug, subject, asking, body)
            print("   " + poke(config, to, subject, done["path"]))
        steps.append(("10 letter to %s: %s" % (to, subject), send, lambda done=done: exists(done.get("path", ""))))
    return steps


def run_steps(steps, apply):
    for label, _, _ in steps:
        print("   " + label)
    if not apply:
        print("dry run: nothing changed. Run again with --apply.")
        return
    for label, do, _ in steps:
        do()
    problems = [(label, check()) for label, _, check in steps]
    problems = [(label, p) for label, p in problems if p]
    for label, _, check in steps:
        print("   %-4s %s" % ("ok" if check() is None else "FAIL", label))
    if problems:
        raise lib().Failed("%d step(s) did not read back: %s" % (len(problems), "; ".join("%s (%s)" % p for p in problems)))


def ask(question, default, prompt=None):
    """One terminal question: the default in brackets, Enter takes it. No answer at all (stdin closed) is a refusal."""
    try:
        answer = input(prompt or "%s [%s]: " % (question, default)).strip()
    except EOFError:
        print()
        lib().refuse("no answer to %r (run in a terminal, or pass --yes to take every default)" % question)
    return answer or default


def confirm(question):
    """A yes or no, yes by default: `<question> [Y/n] `."""
    return ask(question, "y", "%s [Y/n] " % question).lower() in ("y", "yes")


def new_body(argv, ctx):
    """factory new room [name] [--dir D] [--repositories itself|direct|inside]: the directory defaults to the current one and the name to the
    directory's last part; when either was taken by default, both are shown for a yes (or --yes) before the dry run."""
    refuse = lib().refuse
    if argv and argv[0] == "specialist":
        refuse(SPECIALIST_GONE)
    parser = lib().Parser(prog="factory new", add_help=False)
    parser.add_argument("type", choices=TYPES)
    parser.add_argument("name", nargs="?")
    parser.add_argument("--dir")
    parser.add_argument("--adopt", action="store_true")
    parser.add_argument("--repositories", choices=("itself", "direct", "inside"))     # v2.0.0: a repository that holds others (spaces_here)
    parser.add_argument("--model")
    parser.add_argument("--context", type=int)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    config = load_config()
    import factory_config
    type_model, type_context = factory_config.TYPE_DEFAULTS[args.type]
    directory = os.path.realpath(os.path.abspath(os.path.expanduser(args.dir or os.getcwd())))
    name = args.name or os.path.basename(directory)
    if (args.name is None or args.dir is None) and not args.yes:
        print("new %s\n   name       %s\n   directory  %s" % (args.type, name, directory))
        if not confirm("Right?"):
            refuse("not confirmed: name it with `factory new %s <name> --dir <directory>`" % args.type)
    check_free(config, name, directory)
    if args.context is not None and not factory_config.CONTEXT_MIN <= args.context <= factory_config.CONTEXT_MAX:
        refuse("--context must be from %d to %d: Claude Code ignores any other window" % (
            factory_config.CONTEXT_MIN, factory_config.CONTEXT_MAX))
    steps = plan_new(config, args.type, name, directory, args.adopt, args.model or type_model, args.context or type_context, args.repositories)
    print("new %s %s in %s" % (args.type, name, directory))
    print("   1  the name is free: agents, mailboxes, tmux sessions, environments, lanes")
    run_steps(steps, args.apply)


# ---------------------------------------------------------------- fleet-agent-retire

def retire_body(argv, ctx):
    refuse = lib().refuse
    parser = lib().Parser(prog="factory retire", add_help=False)
    parser.add_argument("name")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    config = load_config()
    stem = args.name
    entry = config.agents.get(stem)
    if entry is None:
        refuse("%s is not an agent in factory.toml" % stem)
    if entry["type"] not in TYPES:
        refuse("%s is a %s; only rooms are retired by this command" % (stem, entry["type"]))
    if config.session(stem) in tmux_sessions():
        refuse("%s is running; stop it first (factory down %s)" % (stem, stem))
    mailbox = os.path.join(config.correspondence, stem)
    frozen = os.path.join(config.correspondence, config.layout["frozen"], stem)
    if os.path.lexists(frozen):
        refuse("%s already exists" % frozen)
    stamp = datetime.date.today().isoformat()
    its = [name for name, s in config.spaces.items() if s["room"] == stem]
    retired = lambda text: comment_out_table(text, stem, stamp, its)  # noqa: E731
    import factory_config
    try:                                         # v2.0.0: refused by factory.toml's own reader before a step is done
        import tomllib
        with open(config.path, encoding="utf-8") as handle:
            left = factory_config.Config(tomllib.loads(retired(handle.read())), config.path)
    except (lib().Failed, factory_config.ConfigError, tomllib.TOMLDecodeError) as problem:
        refuse("factory.toml would not load without %s: %s. Write each of its tables under a header of its own, [agents.%s] and "
               "[spaces.<name>], then run this again" % (stem, problem, stem))
    if stem in left.agents or set(its) & set(left.spaces):
        refuse("%s is still in factory.toml once its tables are commented out: take what is left of it out by hand first" % stem)
    steps = []
    if os.path.isdir(mailbox):
        def move():
            os.makedirs(os.path.dirname(frozen), exist_ok=True)
            os.rename(mailbox, frozen)
        steps.append(("mailbox %s moves to %s" % (mailbox, frozen), move,
                      lambda: None if os.path.isdir(frozen) and not os.path.exists(mailbox) else "not moved"))
    else:
        steps.append(("no mailbox at %s: nothing to move" % mailbox, lambda: None, lambda: None))

    def gone():
        import factory_config
        try:
            return "still an agent" if stem in factory_config.load(config.path).agents else None
        except factory_config.ConfigError as problem:
            return "factory.toml does not load: %s" % problem
    steps.append(("[agents.%s] in factory.toml commented out, dated %s (its lane and launcher entry end)%s" % (
        stem, stamp, "; and %s, whose tasks take no order until each is in another room" % ", ".join("[spaces.%s]" % s for s in its) if its else ""),
                  lambda: edit_config(config, retired), gone))
    overlay = os.path.join(config.roots, stem + ".md")
    for to, asking, body in (
            (next((s for s, a in config.agents.items() if a["type"] == "vault"), None), "a vault update",
             "`%s` is retired. Its mailbox is frozen at `%s`. Its overlay `%s` and its vault folders are yours to retire; "
             "record the decision." % (stem, frozen, overlay)),
            ):      # v19.3 (K10): no letter to the planner, which reads the agents from factory.toml at each job
        if not to:
            continue
        done = {}

        def send(to=to, asking=asking, body=body, done=done):
            done["path"] = file_letter(config, to, "agent-retired-%s" % stem.replace("_", "-"), "Retired: %s" % stem, asking, body)
            print("   " + poke(config, to, "Retired: %s" % stem, done["path"]))
        steps.append(("letter to %s" % to, send, lambda done=done: None if os.path.isfile(done.get("path", "")) else "missing"))
    print("retire %s" % stem)
    run_steps(steps, args.apply)


# ---------------------------------------------------------------- factory init

RULES_STUB = """# The rules of {project}

The factory's shared rules are the kit's: `{kit}/method/how-the-factory-works.md`. This page holds what is
true in this project and in no other. The vault keeps it.
"""

MAY_DO_STUB = """# What an agent may do without asking, in {project}

The kit's list is `{kit}/method/may-do-without-asking.md`. Additions and exceptions for this project go here.
The vault keeps it.
"""


def definitions(config, stem):
    """[(path, text)] of an agent's subagents (v17.6: every type's named ones) and its type's skills, as the kit writes them."""
    kind, folder = config.agents[stem]["type"], os.path.join(config.at_root(config.agents[stem]["dir"]), ".claude")
    return [(os.path.join(folder, "agents", name + ".md"), _definition(config, kind, name, template(*_fc().subagent_source(kind, name).split("/"))))
            for name in _fc().subagents_of(kind)] + [
                (os.path.join(folder, "skills", name, "SKILL.md"), template(kind, "skills", name, "SKILL.md")) for name in _fc().skills_of(kind)]


def plan_init(config, stems=None):
    """stems: only these agents (none: []), beside what is the factory's; left out, all of them. Every file a factory's agents need, for each one that is missing. -> (steps, kept): steps as plan_new's; kept lists
    what exists and is left alone. Nothing is ever overwritten."""
    steps, kept = [], []

    def exists(path, folder=False):
        return None if (os.path.isdir(path) if folder else os.path.isfile(path)) else "missing"

    def write(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    def file_step(label, path, text):
        if os.path.exists(path):
            kept.append(path)
        else:
            steps.append((label, lambda p=path, t=text: write(p, t), lambda p=path: exists(p)))

    def folder_step(label, path):
        if os.path.isdir(path):
            kept.append(path)
        else:
            steps.append((label, lambda p=path: os.makedirs(p, exist_ok=True), lambda p=path: exists(p, True)))

    folder_step("the vault's roots folder %s" % config.roots, config.roots)
    # The vault's skeleton (method/spec-system.md): its pages from the templates, its folders, and Conformance/ as the
    # inspector's own repository, which the vault's repository ignores. Templates only; nothing is overwritten.
    import factory_config
    skeleton = {"project": config.name, "kit": KIT}
    for page in factory_config.VAULT_PAGES:
        file_step("vault page %s" % page, os.path.join(config.vault_dir, page),
                  fill_text(template("vault", "skeleton", page), skeleton))
    for key, stub in (("rules_page", RULES_STUB), ("may_do_page", MAY_DO_STUB)):
        page = config.vault.get(key)
        if page and page not in factory_config.VAULT_PAGES:
            file_step("vault.%s, a stub" % key, os.path.join(config.vault_dir, page), stub.format(project=config.name, kit=KIT))
    for folder in factory_config.VAULT_FOLDERS:
        folder_step("vault folder %s/" % folder, os.path.join(config.vault_dir, folder))
    conformance = os.path.join(config.vault_dir, "Conformance")
    if os.path.isdir(os.path.join(conformance, ".git")):
        kept.append(conformance + "/.git")
    else:
        def git_init(path=conformance):
            os.makedirs(path, exist_ok=True)
            r = subprocess.run(["git", "init", "-q", path], capture_output=True, text=True)
            if r.returncode != 0:
                raise lib().Failed("git init %s failed: %s" % (path, r.stderr.strip()[-300:]))
        steps.append(("vault folder Conformance/ as its own git repository (the inspector's)", git_init,
                      lambda path=conformance: exists(os.path.join(path, ".git"), True)))
    ignore = os.path.join(config.vault_dir, ".gitignore")
    ignore_line = "/Conformance/"
    try:
        with open(ignore, encoding="utf-8") as handle:
            ignored = handle.read()
    except FileNotFoundError:
        ignored = None
    if ignored is not None and ignore_line in ignored.splitlines():
        kept.append(ignore)
    else:
        def add_ignore(path=ignore, before=ignored):
            with open(path, "a", encoding="utf-8", newline="\n") as handle:
                handle.write(("\n" if before and not before.endswith("\n") else "") + ignore_line + "\n")

        def has_ignore(path=ignore):
            try:
                with open(path, encoding="utf-8") as handle:
                    return None if ignore_line in handle.read().splitlines() else "no /Conformance/ line"
            except OSError:
                return "missing"
        steps.append(("vault .gitignore: %s %s" % ("add" if ignored is not None else "a new one with", ignore_line),
                      add_ignore, has_ignore))
    for box in (config.owner_mailbox, config.layout["broadcast"]):
        folder_step("mailbox %s" % box, os.path.join(config.correspondence, box))
    folder_step("the run-request queue %s/ with %s/" % (config.layout["runs"], config.layout["handled"]),
                os.path.join(config.correspondence, config.layout["runs"], config.layout["handled"]))
    folder_step("the run-request queue's withdrawn/ (v16.8)",            # a requester's own requests, withdrawn
                os.path.join(config.correspondence, config.layout["runs"], "withdrawn"))
    folder_step("the folder of the orders' own copies, %s" % order_copies.top(config), order_copies.top(config))      # v2.0.0 (part 3)
    for stem, entry in config.agents.items():
        if stems is not None and stem not in stems:
            continue
        kind = entry["type"]
        directory = config.at_root(entry["dir"])
        values = values_for(config, stem, kind, directory, entry["model"], entry["context"])
        folder_step("%s: directory %s" % (stem, directory), directory)
        file_step("%s: CLAUDE.md" % stem, os.path.join(directory, "CLAUDE.md"), fill_text(template(kind, "CLAUDE.md"), values))
        settings = json.dumps(settings_json(config, stem, kind, values), indent=2) + "\n"
        settings_file = os.path.join(directory, ".claude", "settings.json")
        if os.path.exists(settings_file):
            kept.append(settings_file)
        else:
            def write_settings(p=settings_file, t=settings, s=stem):
                import fleetsettings                # v14 (K5): what the kit wrote, so verify can tell an edit from a change
                write(p, t)
                fleetsettings.write_record(config, s, json.loads(t))
            steps.append(("%s: .claude/settings.json" % stem, write_settings, lambda p=settings_file: exists(p)))
        for path, text in definitions(config, stem):
            file_step("%s: %s" % (stem, os.path.relpath(path, directory)), path, text)
        if kind != "desk":                        # v2.0.0: nobody writes to the desk
            folder_step("%s: mailbox %s with %s/" % (stem, config.mailbox(stem), config.layout["handled"]),
                        os.path.join(config.correspondence, config.mailbox(stem), config.layout["handled"]))
        file_step("%s: overlay" % stem, os.path.join(config.roots, stem + ".md"), fill_text(overlay_template(kind), values))
    return steps, kept


def find_factory(start, walk=True):
    """The factory.toml for a folder: its own factory.toml, else the one in a subfolder whose project.root is this folder;
    with walk, the same for each parent in turn. None when there is none. Two candidates at one level is an error."""
    import glob
    import tomllib
    here = os.path.realpath(start)
    while True:
        own = os.path.join(here, "factory.toml")
        if os.path.isfile(own):
            return own
        found = []
        for path in sorted(glob.glob(os.path.join(glob.escape(here), "*", "factory.toml"))):
            try:
                with open(path, "rb") as handle:
                    root = tomllib.load(handle)["project"]["root"]
            except (OSError, tomllib.TOMLDecodeError, KeyError, TypeError):
                continue
            if isinstance(root, str) and os.path.realpath(os.path.join(os.path.dirname(path), os.path.expanduser(root))) == here:
                found.append(path)
        if len(found) > 1:
            raise lib().Failed("%s holds more than one factory (%s); set FACTORY_TOML to choose" % (here, ", ".join(found)))
        if found:
            return found[0]
        parent = os.path.dirname(here)
        if not walk or parent == here:
            return None
        here = parent


def system_timezone():
    """The machine's zone name: $TZ when it names one, else /etc/timezone, else where /etc/localtime points, else UTC."""
    tz = os.environ.get("TZ", "").lstrip(":")
    if "/" in tz and not tz.startswith("/"):
        return tz
    try:
        with open("/etc/timezone", encoding="utf-8") as handle:
            zone = handle.readline().strip()
        if zone:
            return zone
    except OSError:
        pass
    target = os.path.realpath("/etc/localtime")
    return target.split("zoneinfo/", 1)[1] if "zoneinfo/" in target else "UTC"


def git_user_name():
    try:
        r = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def as_folder(answer):
    """A folder relative to the project: no spaces (an import path with one fails silently), never outside it."""
    folder = os.path.normpath(answer.strip())
    if not folder or os.path.isabs(folder) or folder.split(os.sep)[0] == ".." or any(c.isspace() for c in folder):
        return None
    return folder


def as_zone(answer):
    import zoneinfo
    try:
        zoneinfo.ZoneInfo(answer)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        return None
    return answer


def as_mailbox(answer):
    """v20.1 (K3): a stem, as a letter's sender must be (it signs every owner's letter); 64 characters at most."""
    import names as naming
    return answer if len(answer) <= 64 and naming.STEM_RE.fullmatch(answer) else None       # v2.0.0 (K2): a task's last part too


def owner_stem(name):
    """init's default for the owner's mailbox: the owner's name made into a stem (mailnames.stem), else `owner`."""
    import mailnames
    return as_mailbox((mailnames.stem(name) or "owner")[:64].rstrip("_")) or "owner"


def init_answers(cwd, yes):
    """The seven questions, each with its default in brackets; --yes takes every default without asking."""
    owner_default = git_user_name() or os.environ.get("USER") or "owner"
    answers = {}
    questions = (
        ("name", "Project name", lambda a: os.path.basename(cwd), lambda v: v.strip() or None),
        ("owner", "Owner name", lambda a: owner_default, lambda v: v.strip() or None),
        ("mailbox", "Owner mailbox", lambda a: owner_stem(a["owner"]), as_mailbox),
        ("vault", "Vault folder", lambda a: "vault", as_folder),
        ("factory", "Factory folder", lambda a: "factory", as_folder),
        ("mail", "Mail folder", lambda a: "mail", as_folder),
        ("timezone", "Timezone", lambda a: system_timezone(), as_zone),
    )
    for key, question, default, check in questions:
        fallback = default(answers)
        while True:
            value = check(fallback if yes else ask(question, fallback))
            if value is not None:
                break
            if yes:
                lib().refuse("the default for %r, %r, will not do; run without --yes and answer it" % (question, fallback))
            print("   that will not do: %s" % {"vault": "a folder inside the project, no spaces",
                                                 "factory": "a folder inside the project, no spaces",
                                                 "mail": "a folder inside the project, no spaces",
                                                 "timezone": "a zone name such as Europe/Paris or UTC",
                                                 "mailbox": "a lowercase letter, then letters, digits and _, not a number like t2"}.get(key, "it cannot be empty"))
        answers[key] = value
    return answers


def toml_string(value):
    return json.dumps(value, ensure_ascii=False)


def init_toml(cwd, a):
    """factory.toml for the answers: only what was asked, and the line that says where the rest is documented."""
    root = os.path.relpath(cwd, os.path.join(cwd, a["factory"]))
    slug = re.sub(r"[^a-z0-9]+", "_", a["name"].lower()).strip("_") or "factory"
    lines = ["# The factory's settings. Every key and its default: the kit's docs/build/factory.toml.md.",
             "# The vault, the planner and the inspector are always there; a table such as [agents.planner]",
             "# only changes their defaults. `factory new room` adds a table for each room.",
             "", "[project]", "name = %s" % toml_string(a["name"])]
    if slug != a["name"].lower():
        lines.append("slug = %s" % toml_string(slug))
    lines += ["root = %s" % toml_string(root), "timezone = %s" % toml_string(a["timezone"]),
              "", "[owner]", "name = %s" % toml_string(a["owner"]), "mailbox = %s" % toml_string(a["mailbox"]),
              "", "[layout]", "vault = %s" % toml_string(a["vault"]), "factory = %s" % toml_string(a["factory"]),
              "correspondence = %s" % toml_string(a["mail"]), ""]
    return "\n".join(lines)


def init_main(argv, prog="factory init"):
    """factory init [--yes] [--dry-run]: asks the questions (or takes --yes's defaults), writes factory.toml in the factory
    folder, then every agent's files; prints the whole plan and asks before creating anything. When the folder already
    has a factory (FACTORY_TOML, or found here), its settings are used and nothing is asked. Never overwrites a file.
    No run log (a new factory has nowhere to keep one yet); the same CLAUDECODE refusal as every owner's command."""
    if "CLAUDECODE" in os.environ:
        print("%s: refused: CLAUDECODE is set: this runs only from the owner's own shell" % prog, file=sys.stderr)
        return 2
    why = lib().owner_shell_refusal()             # the second review of #43: a Claude Code process above is no owner
    if why:
        print("%s: refused: %s" % (prog, why), file=sys.stderr)
        return 2
    unknown = [a for a in argv if a not in ("--yes", "--dry-run")]
    if unknown:
        print("%s: refused: usage: %s [--yes] [--dry-run] (not %s)" % (prog, prog, " ".join(unknown)), file=sys.stderr)
        return 2
    yes, dry = "--yes" in argv, "--dry-run" in argv
    sys.path.insert(0, os.path.join(KIT, "hooks"))
    import factory_config
    import tomllib
    cwd = os.path.realpath(os.getcwd())
    try:
        existing = os.environ.get(factory_config.ENV) or find_factory(cwd, walk=False)
        steps = []
        if existing:
            config = factory_config.load(existing)
            print("%s: the factory at %s; its settings are used, nothing is asked" % (prog, config.path))
        else:
            if any(c.isspace() for c in cwd):
                lib().refuse("%s has a space in its path; an agent's import line through it would fail without a word" % cwd)
            answers = init_answers(cwd, yes)
            path = os.path.join(cwd, answers["factory"], "factory.toml")
            text = init_toml(cwd, answers)
            config = factory_config.Config(tomllib.loads(text), path)

            def write_toml():
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "x", encoding="utf-8", newline="\n") as handle:
                    handle.write(text)

            def toml_loads():
                try:
                    factory_config.load(path)
                except factory_config.ConfigError as problem:
                    return str(problem)
                return None
            steps.append(("factory.toml in %s" % os.path.dirname(path), write_toml, toml_loads))
        more, kept = plan_init(config)
        steps += more
        print("%s: %s, owner %s, at %s" % (prog, config.name, config.owner, config.root))
        if not existing:
            print("   %s will say:\n%s" % (path, "".join("      " + line + "\n" for line in text.splitlines() if line)))
        for kept_path in kept:  # not `path`: write_toml above reads that name when it runs
            print("   kept %s" % kept_path)
        if not steps:
            print("nothing to do: every file is in place")
            return 0
        for label, _, _ in steps:
            print("   " + label)
        if dry:
            print("dry run: nothing changed.")
            return 0
        if not yes and not confirm("Create?"):
            print("nothing created.")
            return 0
        run_steps(steps, True)
    except lib().Refused as refusal:
        print("%s: refused: %s" % (prog, refusal), file=sys.stderr)
        return 2
    except (lib().Failed, factory_config.ConfigError) as failure:
        print("%s: error: %s" % (prog, failure), file=sys.stderr)
        return 1
    except KeyError as name:
        print("%s: error: a template uses an unknown placeholder %s" % (prog, name), file=sys.stderr)
        return 1
    return 0


def main(script, body, argv=None, agents_run_it=False, log_args=None):
    sys.path.insert(0, BIN)
    return lib().run_script(script, sys.argv[1:] if argv is None else argv, body, agents_run_it=agents_run_it,
                            log_args=log_args)
