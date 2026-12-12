"""fleetprobe.py -- `factory probe [--yes]` (v19.6, K2): the owner's. Each subagent definition under agents/ is started
once, in a headless session of an agent of the type that owns it, with a brief that asks for nothing, and the start size
it read is recorded in the watcher's folder, <tools_dir>/watch/probes.jsonl, marked as a probe. The monitor adds each row
to v19.4's start-size record (the history's subagent_runs), with no order: a probe is never an order's cost.

It says first how many sessions it will start and starts none without --yes. It starts none while the usage gate is
shut or the factory holds to its pace (bin/fleetwatch.py), read again before each session: one that shuts mid-run stops
the rest. It runs only when the owner asks: never on install or upgrade. The first review of #49 (gate 7): each session
runs with the agent's hooks off (HOOKS_OFF), so the agent's Stop hook hands it no letters and its start and end are not
stamped as the agent's; the folder, and so its CLAUDE.md and the start size, are the agent's. The machine's managed
hooks (the write fence, the fleet commands' refusal) stay on: disableAllHooks outside managed settings cannot turn them
off (code.claude.com/docs/en/hooks.md), so the probe session is fenced as the agent.

The start size is the subagent's first call, input + cache creation + cache read, read from the session's stream-json
output: the first assistant message whose parent_tool_use_id is set (code.claude.com/docs/en/headless, "Follow subagent
messages"). The subagent runs as it does at work: its own definition, its own front matter (omitClaudeMd included).
"""
import json
import os
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.realpath(__file__))
KIT = os.path.dirname(BIN)
AGENTS = os.path.join(KIT, "agents")
USAGE = "usage: factory probe [--yes]"
LOG = os.path.join("watch", "probes.jsonl")
BRIEF = "Reply with the single word ready. Do nothing else."
TIMEOUT = 600          # seconds one probe's session may take
HOOKS_OFF = json.dumps({"disableAllHooks": True})     # the settings override each probe session runs with


def lib():
    import fleetlib
    return fleetlib


def definitions():
    """[(type, name)]: every subagent definition the kit ships, each once, under the type whose folder holds its file
    (the inspector's scout is the trade's file, so the trade's)."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "hooks"),) if p not in sys.path]
    import factory_config
    return [(kind, name) for kind, names in factory_config.SUBAGENTS_BY_TYPE.items() for name in names
            if os.path.isfile(os.path.join(AGENTS, kind, name + ".md"))]


def probes_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], LOG))


def front_model(kind, name):
    try:
        with open(os.path.join(AGENTS, kind, name + ".md"), encoding="utf-8") as h:
            for line in h.read().split("\n---", 1)[0].splitlines():
                if line.startswith("model:"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return None


def plan(config):
    """[(stem, type, name)]: the agent each definition is started in (the first of its type, by name), or stem None
    when the factory has no agent of that type."""
    by_type = {}
    for stem in sorted(config.agents):
        by_type.setdefault(config.agents[stem]["type"], stem)
    return [(by_type.get(kind), kind, name) for kind, name in definitions()]


def start_size_of(lines):
    """The subagent's start size from a session's stream-json lines, or None when no subagent message came."""
    for line in lines:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if isinstance(msg, dict) and msg.get("type") == "assistant" and msg.get("parent_tool_use_id"):
            usage = (msg.get("message") or {}).get("usage") or {}
            return sum(int(usage.get(k) or 0) for k in
                       ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return None


def run_claude(config, stem, kind, name):
    """One probe: a headless session in the agent's folder that starts the subagent once. -> its start size or None."""
    prompt = ("This is the kit's probe of one subagent (factory probe), not work. Start the `%s` subagent once, with "
              "exactly this brief: \"%s\" When it returns, reply done and stop." % (name, BRIEF))
    import halt
    refused = halt.door(config)               # V20, the halt (H2): the probe calls the model
    if refused:
        raise lib().Refused(refused)
    got = subprocess.run(["claude", "-p", "--settings", HOOKS_OFF, "--output-format", "stream-json", "--verbose",
                          "--forward-subagent-text", "--max-turns", "3", prompt], cwd=config.at_root(config.agents[stem]["dir"]),
                         capture_output=True, text=True, timeout=TIMEOUT)
    return start_size_of(got.stdout.splitlines())


def held(config, now):
    import fleetwatch
    import halt
    if halt.door(config):                     # V20, the halt (H2): first, before the gate and the pace
        return halt.words(config)
    if fleetwatch.gate_is_shut(config, now):
        return "the usage gate is shut"
    if fleetwatch.pace_holds(config, now):
        return "the factory holds to its pace (%s)" % fleetwatch.pace_words(
            config, fleetwatch.pace_now(config, now), now)
    return None


def probe(config, argv, run=run_claude, now=None, say=print):
    """-> 0 when every probe it started was recorded (or a dry run), 1 when one was not measured, 2 refused."""
    if argv not in ([], ["--yes"]):
        say(USAGE)
        return 2
    clock = time.time if now is None else (lambda: now)
    now = clock()
    todo = plan(config)
    absent = [(k, n) for s, k, n in todo if s is None]
    todo = [t for t in todo if t[0] is not None]
    say("factory probe: %d sessions, one for each subagent definition, each starting its subagent once with a brief "
        "that asks for nothing%s" % (len(todo), "; %d with no agent of their type: %s" % (
            len(absent), ", ".join("%s/%s" % a for a in absent)) if absent else ""))
    if argv != ["--yes"]:
        say("a dry run: nothing started; give --yes to start them")
        return 0
    why = held(config, now)
    if why:
        say("refused: %s; nothing started" % why)
        return 2
    path = probes_path(config)
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    missed = 0
    for done, (stem, kind, name) in enumerate(todo):
        why = held(config, clock()) if done else None     # the first review of #49 (gate 7): read before each session
        if why:
            say("refused: %s; %d not started (%d started, %d measured)" % (why, len(todo) - done, done, done - missed))
            return 2
        try:
            size, outcome = run(config, stem, kind, name), "measured"
        except Exception as problem:
            size, outcome = None, "failed: %s: %s" % (type(problem).__name__, problem)
        if size is None:
            missed += 1
            outcome = outcome if outcome != "measured" else "no subagent message came"
        model = (config.agents[stem].get("subagent_models") or {}).get(name) or front_model(kind, name)
        # the second review of #49 (gate 7): each row carries its own session's time, not the run's start
        row = {"t": clock(), "agent": stem, "type": kind, "name": name, "model": model, "start_size": size,
               "probe": True, "outcome": outcome}
        with open(path, "a", encoding="utf-8") as h:
            h.write(json.dumps(row) + "\n")
        say("%-10s %-16s %s" % (kind, name, "%d tokens" % size if size is not None else outcome))
    say("%d started, %d measured%s" % (len(todo), len(todo) - missed,
                                       ", %d not measured" % missed if missed else ""))
    return 1 if missed else 0


def probe_body(argv, ctx):
    """The command: a refusal exits 2 and a probe not measured 1, as every fleet command does (fleetlib.run_script)."""
    last = []

    def say(line):
        last[:] = [line]
        if not (line.startswith("refused:") or line == USAGE):
            print(line, flush=True)
    code = probe(lib().config(), list(argv), say=say)
    if code == 2:
        lib().refuse(last[0])
    if code == 1:
        raise lib().Failed("a probe was not measured; its row says why")
