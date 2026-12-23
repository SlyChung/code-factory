"""fleetsettings.py -- v14 (K5): every agent's .claude/settings.json follows factory.toml. Standard library only.

`factory init` and `factory new` write an agent's settings from its type's template and factory.toml, once. Each write
is recorded, as written, in <tools_dir>/fleet/settings/<stem>.json, a folder no agent may write (the fence's lanes).
Against today's factory.toml and that record, an agent's settings are:

  in line    what factory.toml gives today (the record catches up, if an update window wrote them)
  toml       what the kit last wrote, and factory.toml has changed since: `factory apply settings` brings them in
  hand       not what the kit last wrote: someone edited them (the orchestrator may, for other agents). Reported with
             the edit, never overwritten; put the change in factory.toml, or undo it, and apply again
  no record  a factory made before v14: the kit cannot tell an edit from a change of factory.toml, so apply asks, and
             --yes is not an answer
  missing    no settings file; `factory init` writes it
  unreadable a file that is not JSON; reported, never overwritten

`factory verify` prints every agent's state but in line, with the diff. `factory apply settings [--yes]` shows each
diff and asks, then writes the file (a new file renamed over the old) and its record.
"""
import difflib
import json
import os
import sys

BIN = os.path.dirname(os.path.abspath(__file__))


def lib():
    import fleetlib
    return fleetlib


def record_path(config, stem):
    return config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "settings", stem + ".json"))


def settings_path(config, stem):
    return os.path.join(config.at_root(config.agents[stem]["dir"]), ".claude", "settings.json")


def desired(config, stem):
    """The settings factory.toml gives the agent today, from its type's template: as `factory init` writes them; with a
    running trial's model in place of its own (v15, K6)."""
    import fleetagent
    import fleetmodels
    a = config.agents[stem]
    values = fleetagent.values_for(config, stem, a["type"], config.at_root(a["dir"]), fleetmodels.agent_model(config, stem),
                                   a["context"])
    return fleetagent.settings_json(config, stem, a["type"], values)


def text_of(data):
    return json.dumps(data, indent=2) + "\n"


def write_record(config, stem, data):
    path = record_path(config, stem)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        handle.write(text_of(data))
    os.replace(path + ".tmp", path)


def load(path):
    """-> (data, None), (None, "missing") or (None, "unreadable")."""
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle), None
    except FileNotFoundError:
        return None, "missing"
    except (OSError, ValueError):
        return None, "unreadable"


def diff(old, new, a, b):
    return list(difflib.unified_diff(text_of(old).splitlines(), text_of(new).splitlines(), a, b, lineterm=""))


def behind_lines(config):
    """v21.5 (K4): for `factory status`: the agents whose settings are behind factory.toml (a ceiling raised since they
    were written sizes a trade's subagent limit), and the commands that bring them up to date. -> [line], or []."""
    late = []
    for stem in sorted(config.agents):
        try:
            if status(config, stem)["state"] in ("toml", "no record"):
                late.append(stem)
        except Exception:
            continue                              # one agent's fault hides no other's; `factory verify` names it
    if not late:
        return []
    return ["settings behind factory.toml: %s; factory apply settings brings them up to date, then factory restart "
            "<agent> for each (a session reads them at its start)" % ", ".join(late)]


def status(config, stem):
    """One agent: {stem, path, state, diff (current -> what factory.toml gives), hand (the record -> current)}."""
    path = settings_path(config, stem)
    want = desired(config, stem)
    current, problem = load(path)
    out = {"stem": stem, "path": path, "want": want, "current": current, "diff": [], "hand": []}
    if problem:
        out["state"] = problem
        return out
    if current == want:
        out["state"] = "in line"
        return out
    out["diff"] = diff(current, want, path, "what factory.toml gives")
    record, missing = load(record_path(config, stem))
    if missing:
        out["state"] = "no record"
    elif current == record or toward(record, current, want):
        out["state"] = "toml"
    else:
        out["state"] = "hand"
        out["hand"] = diff(record, current, "what the kit last wrote", path)
    return out


MISSING = object()


def leaves(data, at=()):
    """{path: value} of a settings object: a dict is opened key by key, anything else (a list included) is one value."""
    if isinstance(data, dict):
        out = {}
        for k, v in data.items():
            out.update(leaves(v, at + (k,)))
        return out if data else {at: {}}
    return {at: data}


def toward(record, current, want):
    """v18.1 (K3): an edit toward what factory.toml gives is not a hand edit. True when every place where the file
    differs from what the kit last wrote holds what factory.toml now gives at that place (a key the file dropped, one
    factory.toml drops too). So a file the millwright half-wrote toward the release is the kit's to finish; any
    difference that is not, stays a hand edit."""
    if not all(isinstance(x, dict) for x in (record, current, want)):
        return False
    r, c, w = leaves(record), leaves(current), leaves(want)
    for at in set(r) | set(c):
        if r.get(at, MISSING) != c.get(at, MISSING) and c.get(at, MISSING) != w.get(at, MISSING):
            return False
    return True


WHY = {
    "toml": "factory.toml has changed since the kit wrote them; `factory apply settings` brings them in",
    "hand": "edited since the kit wrote them, and factory.toml does not explain it; never overwritten",
    "no record": "the kit has no record of what it wrote (a factory made before v14): every difference may be a hand edit",
    "missing": "no settings file: `factory init` writes it",
    "unreadable": "not JSON: fix it by hand",
}


def definitions(config):
    """v15 (K6): every agent's subagent definitions (v17.6: the vault's and the inspector's too), as the model in force
    gives them: [(stem, name, path)]."""
    import factory_config
    return [(stem, name, os.path.join(config.at_root(a["dir"]), ".claude", "agents", name + ".md"))
            for stem, a in config.agents.items() for name in factory_config.subagents_of(a["type"])]


def skills(config):
    """v17.6 (K3): every agent's skills: [(stem, type, name, path)]."""
    import factory_config
    return [(stem, a["type"], name, os.path.join(config.at_root(a["dir"]), ".claude", "skills", name, "SKILL.md"))
            for stem, a in config.agents.items() for name in factory_config.skills_of(a["type"])]


def skill_status(config, stem, kind, name, path):
    """A skill against the kit's file, byte for byte: in line, differs, missing."""
    import fleetagent
    want = fleetagent.template(kind, "skills", name, "SKILL.md")
    out = {"stem": stem, "path": path, "skill": name, "diff": []}
    try:
        with open(path, encoding="utf-8") as h:
            current = h.read()
    except FileNotFoundError:
        out["state"] = "missing"
        return out
    except (OSError, UnicodeDecodeError):
        out["state"] = "differs"
        return out
    out["state"] = "in line" if current == want else "differs"
    if out["state"] == "differs":
        out["diff"] = list(difflib.unified_diff(current.splitlines(), want.splitlines(), path, "the kit's", lineterm=""))
    return out


def definition_status(config, stem, name, path):
    """A subagent's definition against the release's with the model in force (subagent_models, or a trial): in line,
    toml (only its model or (v19.6) effort line differs, or an effort line is missing: apply writes it), hand (anything else differs: never overwritten), missing."""
    import factory_config
    import fleetagent
    import fleetmodels
    source = factory_config.subagent_source(config.agents[stem]["type"], name).split("/")
    want = fleetmodels.rendered(config, stem, name, fleetagent.template(*source))
    out = {"stem": stem, "path": path, "want": want, "diff": [], "hand": [], "definition": name}
    try:
        with open(path, encoding="utf-8") as h:
            current = h.read()
    except FileNotFoundError:
        out["state"] = "missing"
        return out
    except OSError:
        out["state"] = "unreadable"
        return out
    if current == want:
        out["state"] = "in line"
        return out
    out["diff"] = list(difflib.unified_diff(current.splitlines(), want.splitlines(), path, "what factory.toml gives",
                                            lineterm=""))
    strip = lambda t: fleetmodels.EFFORT_LINES.sub("", fleetmodels.MODEL_LINE.sub("model:", t))  # noqa: E731
    out["state"] = "toml" if strip(current) == strip(want) else "hand"
    if out["state"] == "hand":
        out["hand"] = out["diff"]
    return out


def report(config, out=None):
    """`factory verify`'s part: a WARN and the diff for every agent whose settings (or a trade's subagent definitions,
    v15) are not in line, and a line for each trial running. -> the states."""
    import fleetmodels
    out = out or sys.stdout
    states = []
    for t in fleetmodels.running(config):
        name = t["agent"] + ("." + t["sub"] if t.get("sub") else "")
        left = max(0, int((t["end"] - fleetmodels.now() + 86399) // 86400))
        out.write("  a trial is on: %s runs %s (its own model %s), %d day%s left\n"
                  % (name, t["during"], t["before"], left, "" if left == 1 else "s"))
    for stem, name, path in definitions(config):
        s = definition_status(config, stem, name, path)
        states.append(s)
        if s["state"] in ("in line", "missing"):
            continue
        out.write("  WARN settings %s: %s (%s)\n" % (stem, "its %s subagent's model or effort is not what factory.toml gives" % name
                                                     if s["state"] == "toml" else "edited by hand; never overwritten", path))
        for line in s["diff"]:
            out.write("       %s\n" % line)
    for stem, kind, name, path in skills(config):          # v17.6 (K3): a skill is the kit's, byte for byte
        s = skill_status(config, stem, kind, name, path)
        states.append(s)
        if s["state"] == "in line":
            continue
        out.write("  WARN skill %s: %s %s (%s)\n" % (stem, name, "is missing" if s["state"] == "missing" else
                                                     "differs from the kit's; `factory apply kit` installs it", path))
        for line in s["diff"]:
            out.write("       %s\n" % line)
    for stem in config.agents:
        s = status(config, stem)
        states.append(s)
        if s["state"] == "in line":
            continue
        out.write("  WARN settings %s: %s (%s)\n" % (stem, WHY[s["state"]], s["path"]))
        if s["hand"]:
            out.write("       the edit:\n" + "".join("         %s\n" % l for l in s["hand"]))
        for line in s["diff"]:
            out.write("       %s\n" % line)
    return states


def ask(question):
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        print()
        return False


def apply_body(argv, ctx, config):
    """`factory apply settings [--yes]`."""
    if argv not in ([], ["--yes"]):
        lib().refuse("usage: factory apply settings [--yes]")
    yes, changed = argv == ["--yes"], 0
    for stem, name, path in definitions(config):       # v15 (K6): a trade's subagents' models
        s = definition_status(config, stem, name, path)
        if s["state"] != "toml":
            if s["state"] == "hand":
                print("%s: its %s definition was edited by hand; not overwritten" % (stem, name))
            continue
        print("%s: its %s subagent's model" % (stem, name))
        for line in s["diff"]:
            print("    " + line)
        if not yes and not ask("Write %s as factory.toml gives it?" % path):
            print("    left as it is")
            continue
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            handle.write(s["want"])
        os.replace(path + ".tmp", path)
        changed += 1
        print("    written; %s's next %s subagent runs on it" % (stem, name))
    for stem in config.agents:
        s = status(config, stem)
        if s["state"] == "in line":
            record, _ = load(record_path(config, stem))
            if record != s["want"]:
                write_record(config, stem, s["want"])
                print("%s: in line; the record catches up" % stem)
            continue
        print("%s: %s" % (stem, WHY[s["state"]]))
        if s["state"] in ("hand", "unreadable"):
            for line in s["hand"]:
                print("    " + line)
            print("    not overwritten: put the change in factory.toml, or undo it, then apply again")
            continue
        if s["state"] == "missing":
            continue
        for line in s["diff"]:
            print("    " + line)
        if s["state"] == "no record" and yes:
            print("    no record of what the kit wrote, so --yes is not an answer here: run without it to be asked")
            continue
        if not yes and not ask("Write %s as factory.toml gives it?" % s["path"]):
            print("    left as it is")
            continue
        with open(s["path"] + ".tmp", "w", encoding="utf-8") as handle:
            handle.write(text_of(s["want"]))
        os.replace(s["path"] + ".tmp", s["path"])
        write_record(config, stem, s["want"])
        changed += 1
        print("    written; restart %s to load it (factory restart %s)" % (stem, stem))
    print("%d agent%s' settings written" % (changed, "" if changed == 1 else "s"))
    import fleetkit                          # v17.4 (K1): factory.toml may have changed what every page's block says
    fleetkit.rerender_pages(config)
    ctx.commit = "settings"
