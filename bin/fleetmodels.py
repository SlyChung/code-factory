"""fleetmodels.py -- v15 (K6): which model an agent and a trade's subagent run on, and trials. Standard library only.

The owner's, with his own commands, each undone with one:

  agents.<stem>.subagent_models = { review = "haiku" }
      sets a trade's subagent's model. `factory apply settings` writes the definition (.claude/agents/<name>.md) with that
      one `model:` line changed, and `factory verify` checks it against the release's file with that line applied.
      Unset, the definitions stay as released.

  factory trial <agent>[.<subagent>] <model> <days>
      switches one model for a fixed time. It shows what changes and asks; writes the agent's settings (or the
      subagent's definition) with the trial's model; records the trial in <tools_dir>/fleet/trials.json (agent, subagent,
      the model before and during, start, end); and restarts that agent's session, asking first. factory.toml is never
      written. While a trial runs, `factory verify` expects its model and says a trial is on; `factory status` shows it
      with its days left. One trial per agent at a time.

  When its days are up, the next `factory up`, `restart` or `status` reverts it and says so (the kit runs nothing on a
  timer): up and restart restart the agent on its own model; status puts the files back and says a restart finishes it.

  factory trial end <agent>[.<subagent>] keep|revert
      ends one early. keep leaves the trial's model in place and names the line to put in factory.toml to make it
      permanent (the file is never edited); revert puts the agent's own model back and restarts it, asking first.

FACTORY_TEST_NOW (an epoch time) and FACTORY_TEST_RESTART (a command given the stem) are the tests' clock and restart.
"""
import json
import os
import re
import subprocess
import sys
import time

BIN = os.path.dirname(os.path.abspath(__file__))
SUBAGENTS = ("test-maker", "implementation", "review", "triage", "scout")   # a trade's (v17.6: subagents_of)
MODELS = ("opus", "sonnet", "haiku", "fable")
DAY = 86400
USAGE = ("usage: factory trial <agent>[.<subagent>] <model> <days>  |  factory trial end <agent>[.<subagent>] keep|revert "
         "(model: %s)" % ", ".join(MODELS))
MODEL_LINE = re.compile(r"^model:[^\n]*$", re.M)


def lib():
    import fleetlib
    return fleetlib


def now():
    t = os.environ.get("FACTORY_TEST_NOW")
    return float(t) if t else time.time()


# ------------------------------------------------------------------ trials.json
def trials_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "trials.json"))


def load_trials(config):
    try:
        with open(trials_path(config), encoding="utf-8") as h:
            data = json.load(h)
        trials = data.get("trials") if isinstance(data, dict) else None
        return [t for t in trials if isinstance(t, dict)] if isinstance(trials, list) else []
    except (OSError, ValueError):
        return []


def save_trials(config, trials):
    path = trials_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        json.dump({"trials": trials}, h, indent=1)
        h.write("\n")
    os.replace(path + ".tmp", path)


def running(config, at=None):
    """The trials still running at `at` (now by default)."""
    at = now() if at is None else at
    return [t for t in load_trials(config) if t.get("end", 0) > at]


def trial_for(config, stem, sub=None, at=None):
    for t in running(config, at):
        if t.get("agent") == stem and (t.get("sub") or None) == (sub or None):
            return t
    return None


# ------------------------------------------------------------------ the model in force
def agent_model(config, stem):
    """The model the agent runs on: a running trial's, else factory.toml's."""
    t = trial_for(config, stem)
    return t["during"] if t else config.agents[stem]["model"]


def subagent_model(config, stem, name):
    """The model a trade's subagent's definition names: a running trial's, else subagent_models', else None (as released)."""
    t = trial_for(config, stem, name)
    if t:
        return t["during"]
    return (config.agents[stem].get("subagent_models") or {}).get(name)


def definition_model(kind, name):
    """The first review of #49 (figures 1): the `model:` line of the kit's definition of subagent `name`, looked for
    under its parent's type first, then wherever the kit keeps it (the inspector's scout is the trade's file). None when
    there is no such definition or no line."""
    agents = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agents")
    folders = [kind] + sorted(f for f in (os.listdir(agents) if os.path.isdir(agents) else []) if f != kind)
    for folder in folders:
        path = os.path.join(agents, folder, str(name) + ".md")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as h:
            for line in h.read().split("\n---", 1)[0].splitlines():
                if line.startswith("model:"):
                    return line.split(":", 1)[1].strip() or None
        return None
    return None


def recorded_model(config, stem, name):
    """The first review of #49 (figures 1): the model a subagent of agent `stem` runs on, for any type: a running
    trial's, else `subagent_models`', else its definition's own `model:` line; None for `inherit` or no line (the
    parent's). Unknown agent: None."""
    a = config.agents.get(stem)
    if not a or not name:
        return None
    m = subagent_model(config, stem, name) or definition_model(a.get("type"), name)
    return None if m in (None, "inherit") else m


def with_model(text, model):
    """A definition's text with its one `model:` line naming `model` (as released when model is None)."""
    if model is None:
        return text
    return MODEL_LINE.sub("model: %s" % model, text, count=1)


EFFORT_LINE = re.compile(r"^effort:[^\n]*$", re.M)
EFFORT_LINES = re.compile(r"^effort:[^\n]*\n", re.M)      # the line and its end, to compare definitions without it


def with_effort(text, level):
    """v19.6 (K3): a definition's text with one `effort:` line naming `level`: the line replaced where the release has
    one, else added after its `model:` line (else as the front matter's last line). None: as released."""
    if level is None:
        return text
    line = "effort: %s" % level
    if EFFORT_LINE.search(text.split("\n---", 1)[0]):
        return EFFORT_LINE.sub(line, text, count=1)
    head, sep, rest = text.partition("\n---")
    if MODEL_LINE.search(head):
        return MODEL_LINE.sub(lambda m: m.group(0) + "\n" + line, head, count=1) + sep + rest
    return head + "\n" + line + sep + rest


def effort_for(config, kind, name):
    """v19.6 (K3): the effort a subagent's definition names in an agent of this type: [effort.subagents.<type>],
    medium unset; None for a config read without it."""
    return (getattr(config, "subagent_effort", None) or {}).get(kind, {}).get(name)


def subagent_effort(config, stem, name):
    """v19.6 (K3): effort_for this agent's type."""
    return effort_for(config, config.agents[stem]["type"], name)


def rendered(config, stem, name, text):
    """A subagent's definition as the kit writes it in this agent: the release's text with the model in force
    (with_model) and the effort factory.toml gives (with_effort)."""
    return with_effort(with_model(text, subagent_model(config, stem, name)), subagent_effort(config, stem, name))


def definition_of(path):
    """(stem, subagent) when path is an agent's .claude/agents/<subagent>.md, else None (by its shape, not its agent)."""
    parts = os.path.normpath(path).split(os.sep)
    if len(parts) >= 3 and parts[-3:-1] == [".claude", "agents"] and parts[-1].endswith(".md"):
        return parts[-1][:-3]
    return None


def status_lines(config):
    """`factory status` and verify: one line per trial running."""
    out = []
    for t in running(config):
        left = max(0, int((t["end"] - now() + DAY - 1) // DAY))
        name = t["agent"] + ("." + t["sub"] if t.get("sub") else "")
        out.append("trial: %s runs %s, %d day%s left" % (name, t["during"], left, "" if left == 1 else "s"))
    return out


# ------------------------------------------------------------------ writing the files
def write_agent(config, stem, sub):
    """Write the agent's settings (or the subagent's definition) as the model in force gives them."""
    import fleetsettings
    if sub:
        import fleetagent
        path = os.path.join(config.at_root(config.agents[stem]["dir"]), ".claude", "agents", sub + ".md")
        text = rendered(config, stem, sub, fleetagent.template("trade", sub + ".md"))
        with open(path + ".tmp", "w", encoding="utf-8") as h:
            h.write(text)
        os.replace(path + ".tmp", path)
        return path
    want = fleetsettings.desired(config, stem)
    path = fleetsettings.settings_path(config, stem)
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        h.write(fleetsettings.text_of(want))
    os.replace(path + ".tmp", path)
    fleetsettings.write_record(config, stem, want)
    return path


def restart(config, stem):
    cmd = os.environ.get("FACTORY_TEST_RESTART")
    argv = [cmd, stem] if cmd else [os.path.join(BIN, "factory-up"), "restart", stem]
    try:
        return subprocess.run(argv, timeout=600).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def ask(question):
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        print()
        return False


def parse_target(config, target):
    stem, _, sub = target.partition(".")
    if stem not in config.agents:
        lib().refuse("no agent %r. %s" % (stem, USAGE))
    if sub:
        import factory_config                       # v17.6: each type's own subagents
        names = factory_config.subagents_of(config.agents[stem]["type"])
        if sub not in names:
            lib().refuse("%r: a subagent is one of a %s's %s. %s" % (target, config.agents[stem]["type"],
                                                                    ", ".join(names) or "(it has none)", USAGE))
    return stem, sub or None


# ------------------------------------------------------------------ factory trial
def trial_body(argv, ctx):
    """`factory trial ...`."""
    config = lib().config()
    if len(argv) == 3 and argv[0] == "end" and argv[2] in ("keep", "revert"):
        return end(config, argv[1], argv[2])
    if len(argv) != 3 or argv[0] == "end":
        lib().refuse(USAGE)
    target, model, days = argv
    if model not in MODELS:
        lib().refuse("model %r. %s" % (model, USAGE))
    try:
        n = float(days)
    except ValueError:
        n = 0
    if not n > 0:
        lib().refuse("days %r: a number above 0. %s" % (days, USAGE))
    stem, sub = parse_target(config, target)
    if any(t["agent"] == stem for t in running(config)):
        lib().refuse("%s already has a trial running; end it first (factory trial end %s keep|revert)" % (stem, stem))
    before = subagent_model(config, stem, sub) or "inherit" if sub else config.agents[stem]["model"]
    start = now()
    record = {"agent": stem, "sub": sub, "before": before, "during": model, "start": start, "end": start + n * DAY}
    print("trial: %s on %s for %g day%s (its own model %s), until the next up, restart or status after %s"
          % (target, model, n, "" if n == 1 else "s", before, time.strftime("%Y-%m-%d %H:%M", time.localtime(record["end"]))))
    if sub:
        print('  %s: "model: %s"' % (os.path.join(config.agents[stem]["dir"], ".claude", "agents", sub + ".md"), model))
    else:
        print('  %s: "model": "%s"' % (os.path.join(config.agents[stem]["dir"], ".claude", "settings.json"), model))
    print("  factory.toml is not edited")
    if not ask("Start the trial?"):
        print("nothing changed")
        return
    save_trials(config, [t for t in load_trials(config) if t.get("end", 0) > start] + [record])
    print("written: %s" % write_agent(config, stem, sub))
    ctx.commit = "trial"
    if ask("Restart %s now so it runs on %s?" % (stem, model)):
        print("restarted %s" % stem if restart(config, stem) else "could not restart %s: factory restart %s" % (stem, stem))
    else:
        print("restart %s when it suits (factory restart %s)" % (stem, stem))


def end(config, target, how):
    stem, sub = parse_target(config, target)
    t = trial_for(config, stem, sub)
    if t is None:
        lib().refuse("no trial running for %s" % target)
    save_trials(config, [x for x in load_trials(config) if x is not t and x != t])
    if how == "keep":
        line = ('[agents.%s] subagent_models = { %s = "%s" }' % (stem, sub, t["during"]) if sub
                else '[agents.%s] model = "%s"' % (stem, t["during"]))
        print("trial ended, kept: %s stays on %s. To make it permanent, put this in factory.toml (it is not edited):\n  %s"
              % (target, t["during"], line))
        if not sub:
            print("  until then factory verify reports %s's settings as differing from factory.toml" % stem)
        return
    print("trial ended: %s back on %s; written: %s" % (target, t["before"], write_agent(config, stem, sub)))
    if ask("Restart %s now?" % stem):
        print("restarted %s" % stem if restart(config, stem) else "could not restart %s: factory restart %s" % (stem, stem))


def expire(config, command):
    """Before `factory up`, `restart` or `status`: revert every trial whose days are up. up and restart restart the
    agent on its own model; status says a restart finishes it. V20, the first review of #48 (H-4): `factory up` while
    the factory is halted types nothing into a session, so it writes the model back and says a restart finishes it, as
    status does (a restart types Escape and /exit into the session, which would lose its context). -> the lines said."""
    at = now()
    trials = load_trials(config)
    over = [t for t in trials if t.get("end", 0) <= at]
    if not over:
        return []
    save_trials(config, [t for t in trials if t.get("end", 0) > at])
    out = []
    halted = None
    if command == "up":
        import halt
        halted = halt.words(config)
    for t in over:
        stem, sub = t.get("agent"), t.get("sub")
        if stem not in config.agents:
            continue
        write_agent(config, stem, sub)
        own = subagent_model(config, stem, sub) or "as released" if sub else config.agents[stem]["model"]
        name = stem + ("." + sub if sub else "")
        if halted:
            out.append("trial over: %s back on %s; restart %s to finish (the factory is %s: factory up restarts no "
                       "session)" % (name, own, stem, halted))
        elif command in ("up", "restart"):
            ok = restart(config, stem)
            out.append("trial over: %s back on %s; %s" % (name, own, "restarted %s" % stem if ok else
                                                           "could not restart %s: factory restart %s" % (stem, stem)))
        else:
            out.append("trial over: %s back on %s; restart %s to finish" % (name, own, stem))
    return out


def before_command(command):
    """factorycli: run before up, restart and status. Never stops the command: a factory whose settings cannot be read
    says nothing here."""
    try:
        config = lib().config()
    except Exception:
        return
    try:
        for line in expire(config, command):
            print(line)
        if command == "status":
            for line in status_lines(config):
                print(line)
    except Exception as e:     # the command goes on; the reason is said
        print("trials: %s" % e, file=sys.stderr)
    sys.stdout.flush()
