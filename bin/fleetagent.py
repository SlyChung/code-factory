"""fleetagent.py -- `fleet-agent-new` and `fleet-agent-retire`: adding a trade or specialist to a factory, and retiring
one, in one command each. Standard library only.

Both are dry runs unless given --apply: they print every step, and with --apply they do each one and then read every one
back. The owner runs them, like every fleet command (fleetlib.run_script: the CLAUDECODE refusal and the run log).

fleet-agent-new <trade|specialist> <name> --dir <directory> [--adopt] [--model M] [--context N] [--apply]
   1  the name is free: no agent, mailbox (live or frozen), tmux session or environment has it, and the directory is no
      other agent's lane
   2  the directory, made if missing
   3  the agent's CLAUDE.md (one import line); an existing one stops the run, unless --adopt adds the line on top.
      Its .claude/settings.json from the type's template
   4  a trade's crew definition, .claude/agents/crew.md
   5  a component CLAUDE.md in each repository under the directory that has none
   6  the mailbox and its handled/ folder
   7  the overlay in the vault's roots folder, importing the kit's charter for the type
   8  the vault's per-agent folders (vault.agent_folders), new folders only
   9  the agent's table in factory.toml: its fence lane, its launcher entry and the monitor's roster in one
  10  the environment <prefix><name> at naming.python, once the directory has code and a declaration
  11  letters to the vault and the orchestrator, each poked if its session is running
fleet-agent-retire <name> [--apply]
   the session must be down; the mailbox moves to the frozen folder; the agent's table in factory.toml is commented out,
   dated; letters to the vault (the overlay and the folders are the vault's to retire) and the orchestrator. Nothing is
   deleted.
"""
import datetime
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

BIN = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(BIN)
AGENTS = os.path.join(KIT, "agents")
DECLARATIONS = ("environment.yml", "environment.yaml", "requirements.txt", "pyproject.toml", "setup.py")
TYPES = ("trade", "specialist")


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
    audiences = vault.get("audiences", ["shared"])
    read_dirs = [os.path.join(config.vault_dir, tier, folder) for tier in vault.get("tiers", [])
                 for folder in (["shared"] + ([stem] if stem in audiences else []))]
    entry = config.agents.get(stem, {})
    return {
        "stem": stem, "type": kind, "dir": directory,
        "project": config.name, "root": config.root, "kit": KIT, "release": config.kit_release or "unreleased",
        "owner": config.owner, "owner_mailbox": config.owner_mailbox,
        "vault": config.vault_dir, "roots": config.roots, "correspondence": config.correspondence,
        "rules_page": os.path.join(config.vault_dir, vault.get("rules_page", "")),
        "may_do_page": os.path.join(config.vault_dir, vault.get("may_do_page", "")),
        "model": model, "context": str(context), "hooks": os.path.join(KIT, "hooks"),
        "orchestrator": config.orchestrator or "",
        "vault_read_dirs": read_dirs,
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


def fill_json(template, values):
    """A settings template: a string that is exactly a list placeholder expands to that many strings (none if empty)."""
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
            return fill_text(node, values)
        return node
    return walk(json.loads(template))


def template(*parts):
    with open(os.path.join(AGENTS, *parts), encoding="utf-8") as handle:
        return handle.read()


# ---------------------------------------------------------------- checks

def tmux_sessions():
    r = subprocess.run(["tmux", "list-sessions", "-F", "#{session_name}"], capture_output=True, text=True)
    return set(r.stdout.split()) if r.returncode == 0 else set()


def conda_envs():
    """Names of existing conda environments; empty when conda is not installed."""
    if not shutil.which("conda"):
        return set()
    r = subprocess.run(["conda", "env", "list", "--json"], capture_output=True, text=True)
    try:
        return {os.path.basename(p) for p in json.loads(r.stdout).get("envs", [])}
    except ValueError:
        return set()


def overlaps(a, b):
    return a == b or a.startswith(b + os.sep) or b.startswith(a + os.sep)


def check_free(config, stem, directory):
    refuse = lib().refuse
    if not re.fullmatch(config.naming["stem_pattern"], stem):
        refuse("%r is not a stem (naming.stem_pattern)" % stem)
    if stem in config.agents:
        refuse("%s is already an agent in factory.toml" % stem)
    for box in (os.path.join(config.correspondence, stem), os.path.join(config.correspondence, config.layout["frozen"], stem)):
        if os.path.lexists(box):
            refuse("the mailbox name %s is taken (%s)" % (stem, box))
    if stem in (config.layout["broadcast"], config.owner_mailbox, config.layout["frozen"]):
        refuse("%s is a reserved mailbox name" % stem)
    if stem in tmux_sessions():
        refuse("a tmux session named %s is running" % stem)
    env = config.naming["env_prefix"] + stem
    if env in conda_envs():
        refuse("a conda environment named %s exists" % env)
    if not (directory + os.sep).startswith(config.root + os.sep) or directory == config.root:
        refuse("%s is not inside the project root %s" % (directory, config.root))
    for other, entry in config.agents.items():
        for lane in [entry["dir"]] + entry["also_dirs"]:
            if overlaps(directory, config.at_root(lane)):
                refuse("%s overlaps %s's lane %s" % (directory, other, config.at_root(lane)))
    for protected in (config.vault_dir, config.correspondence, config.at_root(config.data_dir), KIT):
        if overlaps(directory, os.path.realpath(protected)):
            refuse("%s overlaps %s" % (directory, protected))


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


def comment_out_table(text, stem, stamp):
    lines = text.split("\n")
    out, inside, found = [], False, False
    for line in lines:
        header = re.match(r"^\s*\[\[?([^\[\]]+)\]\]?\s*(#.*)?$", line)
        if header:
            inside = header.group(1).strip() == "agents.%s" % stem
            found = found or inside
        out.append("# retired %s: %s" % (stamp, line) if inside and line.strip() else line)
    if not found:
        raise lib().Failed("factory.toml has no [agents.%s] table" % stem)
    return "\n".join(out)


# ---------------------------------------------------------------- mail

def file_letter(config, to, slug, subject, asking, body):
    """A letter from the owner, named and headed by the protocol; returns its path. Never overwrites."""
    today = datetime.date.today().isoformat()
    box = os.path.join(config.correspondence, to)
    path = os.path.join(box, "%s-%s-%s.md" % (today, config.owner_mailbox, slug))
    if os.path.exists(path):
        raise lib().Failed("%s already exists" % path)
    os.makedirs(box, exist_ok=True)
    text = "**From:** %s\n**To:** %s\n**Date:** %s\n**Subject:** %s\n**Asking for:** %s\n\n%s\n" % (
        config.owner_mailbox, to, today, subject, asking, body)
    with open(path, "x", encoding="utf-8") as handle:
        handle.write(text)
    return path


def poke(config, to, subject, path):
    """The one-line notice; reports when it is owed instead (the session is not running)."""
    if to not in tmux_sessions():
        return "poke owed to %s (not running)" % to
    line = "New mail from %s: %s -- %s" % (config.owner_mailbox, subject, path)
    subprocess.run(["tmux", "send-keys", "-t", to + ":", "-l", line], capture_output=True)
    subprocess.run(["tmux", "send-keys", "-t", to + ":", "Enter"], capture_output=True)
    return "poked %s" % to


# ---------------------------------------------------------------- fleet-agent-new

def plan_new(config, kind, stem, directory, adopt, model, context):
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
    repos = sorted(d for d in (os.path.join(directory, n) for n in (os.listdir(directory) if os.path.isdir(directory) else []))
                   if os.path.isdir(os.path.join(d, ".git")) and not os.path.exists(os.path.join(d, "CLAUDE.md")))
    folders = [os.path.join(config.vault_dir, f, stem) for f in config.vault.get("agent_folders", [])]
    mailbox = os.path.join(config.correspondence, stem)
    env = config.naming["env_prefix"] + stem
    rel_dir = os.path.relpath(directory, config.root)
    steps = []

    def write(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    def first_line_is(path, line):
        try:
            with open(path, encoding="utf-8") as handle:
                return None if handle.readline().rstrip("\n") == line else "first line is not the import"
        except OSError:
            return "missing"

    def exists(path, folder=False):
        return None if (os.path.isdir(path) if folder else os.path.isfile(path)) else "missing"

    steps.append(("2  directory %s" % directory, lambda: os.makedirs(directory, exist_ok=True), lambda: exists(directory, True)))
    if existing is None:
        agent_md = fill_text(template(kind, "CLAUDE.md"), values)
        steps.append(("3  CLAUDE.md, importing the overlay", lambda: write(claude_md, agent_md), lambda: first_line_is(claude_md, import_line)))
    elif existing.split("\n", 1)[0] != import_line:
        def adopt_it():
            with open(claude_md, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(import_line + "\n\n" + existing)
        steps.append(("3  CLAUDE.md kept (--adopt), import line added on top", adopt_it, lambda: first_line_is(claude_md, import_line)))
    settings = json.dumps(fill_json(template(kind, "settings.template.json"), values), indent=2) + "\n"
    steps.append(("3  .claude/settings.json from the %s template (model %s, context %s)" % (kind, model, context),
                  lambda: write(settings_path, settings), lambda: exists(settings_path)))
    if kind == "trade":
        crew = os.path.join(directory, ".claude", "agents", "crew.md")
        steps.append(("4  .claude/agents/crew.md", lambda: write(crew, template("trade", "crew.md")), lambda: exists(crew)))
    for repo in repos:
        path = os.path.join(repo, "CLAUDE.md")
        page = fill_text(template("component", "CLAUDE.md"), dict(values, component=os.path.basename(repo)))
        steps.append(("5  component CLAUDE.md in %s" % os.path.basename(repo), lambda p=path, t=page: write(p, t), lambda p=path: exists(p)))
    handled = os.path.join(mailbox, config.layout["handled"])
    steps.append(("6  mailbox %s with %s/" % (mailbox, config.layout["handled"]), lambda: os.makedirs(handled), lambda: exists(handled, True)))
    overlay_text = fill_text(template("overlay.md"), values)
    charter_line = overlay_text.split("\n", 1)[0]
    steps.append(("7  overlay %s" % overlay, lambda: write(overlay, overlay_text), lambda: first_line_is(overlay, charter_line)))
    for folder in folders:
        if os.path.exists(folder):
            steps.append(("8  vault folder %s exists: kept, not touched" % folder, lambda: None, lambda f=folder: exists(f, True)))
        else:
            steps.append(("8  vault folder %s" % folder, lambda f=folder: os.makedirs(f), lambda f=folder: exists(f, True)))
    table = agent_table(stem, kind, rel_dir, model, context, type_model, type_context)

    def has_agent():
        import factory_config
        try:
            loaded = factory_config.load(config.path)
        except factory_config.ConfigError as problem:
            return "factory.toml does not load: %s" % problem
        entry = loaded.agents.get(stem)
        if not entry or entry["type"] != kind or loaded.at_root(entry["dir"]) != directory:
            return "the agent's table is not as written"
        return None
    steps.append(("9  [agents.%s] in factory.toml: lane, launcher entry, monitor roster" % stem,
                  lambda: edit_config(config, lambda text: text.rstrip("\n") + "\n" + table), has_agent))
    declared = [d for d in DECLARATIONS if os.path.exists(os.path.join(directory, d))]
    if declared and shutil.which("conda"):
        def make_env():
            r = subprocess.run(["conda", "create", "-y", "-n", env, "python=%s" % config.naming["python"]], capture_output=True, text=True)
            if r.returncode != 0:
                raise lib().Failed("conda create %s failed: %s" % (env, r.stderr.strip()[-300:]))
        steps.append(("10 environment %s at Python %s (declared: %s)" % (env, config.naming["python"], ", ".join(declared)),
                      make_env, lambda: None if env in conda_envs() else "missing"))
    else:
        steps.append(("10 environment %s: not yet (%s)" % (env, "no conda" if declared else "no code and declaration yet"), lambda: None, lambda: None))
    letters = []
    if any(a["type"] == "vault" for a in config.agents.values()):
        vault_stem = next(s for s, a in config.agents.items() if a["type"] == "vault")
        letters.append((vault_stem, "agent-new-%s" % stem.replace("_", "-"), "New %s: %s" % (kind, stem), "a vault update",
                        "`%s` is a new %s, working in `%s`. Its overlay `%s` is the kit's template: fill in what it owns and "
                        "the contracts that bind it, then tell me it needs a restart. Add it wherever the vault lists agents "
                        "and components, and record the decision." % (stem, kind, directory, overlay)))
    if config.orchestrator:
        letters.append((config.orchestrator, "agent-new-%s" % stem.replace("_", "-"), "New %s ready for orders: %s" % (kind, stem),
                        "awareness, no action", "`%s` is a new %s, working in `%s`, mailbox `%s`. It is ready for orders once "
                        "the vault has filled in its overlay and it has been started." % (stem, kind, directory, mailbox)))
    for to, slug, subject, asking, body in letters:
        done = {}

        def send(to=to, slug=slug, subject=subject, asking=asking, body=body, done=done):
            done["path"] = file_letter(config, to, slug, subject, asking, body)
            print("   " + poke(config, to, subject, done["path"]))
        steps.append(("11 letter to %s: %s" % (to, subject), send, lambda done=done: exists(done.get("path", ""))))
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


def new_body(argv, ctx):
    refuse = lib().refuse
    parser = lib().Parser(prog="fleet-agent-new", add_help=False)
    parser.add_argument("type", choices=TYPES)
    parser.add_argument("name")
    parser.add_argument("--dir", required=True)
    parser.add_argument("--adopt", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--context", type=int)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    config = load_config()
    import factory_config
    type_model, type_context = factory_config.TYPE_DEFAULTS[args.type]
    directory = config.at_root(args.dir)
    directory = os.path.realpath(directory)
    check_free(config, args.name, directory)
    if args.context is not None and args.context <= 0:
        refuse("--context must be a positive number")
    steps = plan_new(config, args.type, args.name, directory, args.adopt, args.model or type_model, args.context or type_context)
    print("fleet-agent-new %s %s in %s" % (args.type, args.name, directory))
    print("   1  the name is free: agents, mailboxes, tmux sessions, environments, lanes")
    run_steps(steps, args.apply)


# ---------------------------------------------------------------- fleet-agent-retire

def retire_body(argv, ctx):
    refuse = lib().refuse
    parser = lib().Parser(prog="fleet-agent-retire", add_help=False)
    parser.add_argument("name")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    config = load_config()
    stem = args.name
    entry = config.agents.get(stem)
    if entry is None:
        refuse("%s is not an agent in factory.toml" % stem)
    if entry["type"] not in TYPES:
        refuse("%s is a %s; only trades and specialists are retired by this command" % (stem, entry["type"]))
    if stem in tmux_sessions():
        refuse("%s is running; stop it first (factory-up down %s)" % (stem, stem))
    mailbox = os.path.join(config.correspondence, stem)
    frozen = os.path.join(config.correspondence, config.layout["frozen"], stem)
    if os.path.lexists(frozen):
        refuse("%s already exists" % frozen)
    stamp = datetime.date.today().isoformat()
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
    steps.append(("[agents.%s] in factory.toml commented out, dated %s (its lane and launcher entry end)" % (stem, stamp),
                  lambda: edit_config(config, lambda text: comment_out_table(text, stem, stamp)), gone))
    overlay = os.path.join(config.roots, stem + ".md")
    for to, asking, body in (
            (next((s for s, a in config.agents.items() if a["type"] == "vault"), None), "a vault update",
             "`%s` is retired. Its mailbox is frozen at `%s`. Its overlay `%s` and its vault folders are yours to retire; "
             "record the decision." % (stem, frozen, overlay)),
            (config.orchestrator, "awareness, no action",
             "`%s` is retired: send it no more orders. Its mailbox is frozen at `%s`." % (stem, frozen))):
        if not to:
            continue
        done = {}

        def send(to=to, asking=asking, body=body, done=done):
            done["path"] = file_letter(config, to, "agent-retired-%s" % stem.replace("_", "-"), "Retired: %s" % stem, asking, body)
            print("   " + poke(config, to, "Retired: %s" % stem, done["path"]))
        steps.append(("letter to %s" % to, send, lambda done=done: None if os.path.isfile(done.get("path", "")) else "missing"))
    print("fleet-agent-retire %s" % stem)
    run_steps(steps, args.apply)


# ---------------------------------------------------------------- factory-init

RULES_STUB = """# The rules of {project}

The factory's shared rules are the kit's: `{kit}/method/how-the-factory-works.md`. This page holds what is
true in this project and in no other. The vault keeps it.
"""

MAY_DO_STUB = """# What an agent may do without asking, in {project}

The kit's list is `{kit}/method/may-do-without-asking.md`. Additions and exceptions for this project go here.
The vault keeps it.
"""


def plan_init(config):
    """Every file a factory's agents need, for each one that is missing. -> (steps, kept): steps as plan_new's; kept lists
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
    for key, stub in (("rules_page", RULES_STUB), ("may_do_page", MAY_DO_STUB)):
        page = config.vault.get(key)
        if page:
            file_step("vault.%s, a stub" % key, os.path.join(config.vault_dir, page), stub.format(project=config.name, kit=KIT))
    for box in (config.owner_mailbox, config.layout["broadcast"]):
        folder_step("mailbox %s" % box, os.path.join(config.correspondence, box))
    for stem, entry in config.agents.items():
        kind = entry["type"]
        directory = config.at_root(entry["dir"])
        values = values_for(config, stem, kind, directory, entry["model"], entry["context"])
        folder_step("%s: directory %s" % (stem, directory), directory)
        file_step("%s: CLAUDE.md" % stem, os.path.join(directory, "CLAUDE.md"), fill_text(template(kind, "CLAUDE.md"), values))
        settings = json.dumps(fill_json(template(kind, "settings.template.json"), values), indent=2) + "\n"
        file_step("%s: .claude/settings.json" % stem, os.path.join(directory, ".claude", "settings.json"), settings)
        if kind == "trade":
            file_step("%s: .claude/agents/crew.md" % stem, os.path.join(directory, ".claude", "agents", "crew.md"), template("trade", "crew.md"))
        folder_step("%s: mailbox with %s/" % (stem, config.layout["handled"]),
                    os.path.join(config.correspondence, stem, config.layout["handled"]))
        file_step("%s: overlay" % stem, os.path.join(config.roots, stem + ".md"), fill_text(template("overlay.md"), values))
    return steps, kept


def init_main(argv):
    """factory-init [--apply]: no run log (a new factory has nowhere to keep one yet), the same CLAUDECODE refusal."""
    if "CLAUDECODE" in os.environ:
        print("factory-init: refused: CLAUDECODE is set: this runs only from the owner's own shell", file=sys.stderr)
        return 2
    if [a for a in argv if a != "--apply"]:
        print("factory-init: refused: usage: factory-init [--apply]", file=sys.stderr)
        return 2
    sys.path.insert(0, os.path.join(KIT, "hooks"))
    import factory_config
    try:
        config = factory_config.load()
    except factory_config.ConfigError as problem:
        print("factory-init: error: the factory's settings cannot be read (%s)" % problem, file=sys.stderr)
        return 1
    try:
        steps, kept = plan_init(config)
        print("factory-init %s at %s" % (config.name, config.root))
        for path in kept:
            print("   kept %s" % path)
        if not steps:
            print("nothing to do: every file is in place")
            return 0
        run_steps(steps, "--apply" in argv)
    except lib().Failed as failure:
        print("factory-init: error: %s" % failure, file=sys.stderr)
        return 1
    except KeyError as name:
        print("factory-init: error: a template uses an unknown placeholder %s" % name, file=sys.stderr)
        return 1
    return 0


def main(script, body):
    sys.path.insert(0, BIN)
    return lib().run_script(script, sys.argv[1:], body)
