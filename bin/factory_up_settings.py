#!/usr/bin/env python3
"""
factory_up_settings.py -- what factory-up needs from factory.toml, as tab-separated lines a shell can read
without evaluating anything.

Usage: factory_up_settings.py settings   ->  NAME<TAB>value, one per setting (a fixed set of names)
       factory_up_settings.py roster     ->  stem<TAB>dir<TAB>env<TAB>model<TAB>type, one per agent, in table order
                                             (env is "-" when the agent has none)
       factory_up_settings.py activity S ->  one line of JSON: the folders the monitor's mod sorts agent S's tool
                                             calls by (v15, K2), exported to it as FACTORY_ACTIVITY_PATHS

factory.toml is found as factory_config finds it ($FACTORY_TOML, else beside the kit). A value holding a tab
or a newline is refused: it could not be read back as one field. Any problem prints the reason on stderr and
exits 1.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
import factory_config  # noqa: E402

KIT_MARK = "<kit>"


def field(value):
    """One TSV field; refuses what would split or end a line."""
    text = str(value)
    if "\t" in text or "\n" in text or "\r" in text:
        raise ValueError("a setting holds a tab or a newline: %r" % text[:40])
    return text


def plugin_path(config, path):
    """A plugin folder: `<kit>/...` is inside the kit, anything else is relative to project.root."""
    if path == KIT_MARK or path.startswith(KIT_MARK + "/"):
        return os.path.normpath(factory_config.KIT + path[len(KIT_MARK):])
    return config.at_root(path)


def log_dir(value):
    """launcher.env_log_dir, with $TMPDIR falling back to /tmp."""
    if "$TMPDIR" in value and not os.environ.get("TMPDIR"):
        value = value.replace("$TMPDIR", "/tmp")
    return os.path.expanduser(os.path.expandvars(value))


def runtime_path(value):
    """monitor.socket with ~ and $VARS expanded; $XDG_RUNTIME_DIR and $XDG_STATE_HOME fall back to ~/.local/state when
    unset, as the collector expands it, so both ends name the same socket."""
    fallback = os.path.join(os.path.expanduser("~"), ".local", "state")
    for var in ("XDG_RUNTIME_DIR", "XDG_STATE_HOME"):
        if not os.environ.get(var):
            value = value.replace("${%s}" % var, fallback).replace("$%s" % var, fallback)
    return os.path.expanduser(os.path.expandvars(value))


def monitor_socket(config):
    """The monitor's socket for the agents' mod, or "" when the monitor is off."""
    return runtime_path(config.monitor["socket"]) if config.monitor.get("enabled") else ""


def settings(config):
    launcher = config.launcher
    return [
        ("ROOT", config.root),
        ("CONFIG", config.path),
        ("STAGGER", int(launcher["stagger_seconds"])),
        ("STOP_TIMEOUT", int(launcher["stop_timeout_seconds"])),
        # v21.8: an agent counts as started once claude is seen in its session, within this; its launch line's file
        ("START_SEEN", int(launcher["start_seen_seconds"])),
        ("LAUNCH_DIR", os.path.join(config.at_root(config.layout["tools_dir"]), "launch")),
        ("CLAUDE_ARGS_CONF", launcher["claude_args"]),
        ("PLUGIN_DIRS", ":".join(plugin_path(config, p) for p in launcher["plugin_dirs"])),
        ("AGENT_VAR", launcher["agent_env_var"]),
        ("STAMP", launcher["env_stamp"]),
        ("LOGDIR", log_dir(launcher["env_log_dir"])),
        ("PY_VERSION", config.naming["python"]),
        ("ENV_PREFIX", config.naming["env_prefix"]),
        ("MONITOR_SOCKET", monitor_socket(config)),
        ("SESSION_PREFIX", launcher["session_prefix"]),
        # v16.7 (K3), v16.8 (K1): `factory up` starts `factory watch` when any of its passes is on
        ("WATCH", "1" if (config.fresh["enabled"] or config.watch["mail_enabled"] or config.watch["open_enabled"])
         else "0"),
        ("ON_DEMAND", " ".join(config.on_demand())),      # v18.2 (K7): started per task by the floor pass
        # v18.7 (K1): the factory's MCP server, which `factory up` starts as it starts the watcher
        ("MCP", "1" if config.mcp["enabled"] else "0"),
        ("MCP_SESSION", config.mcp["tmux_session"]),
        ("MCP_PYTHON", config.mcp["python"]),
        ("MCP_ADDRESS", "%s:%d" % (config.mcp["host"], config.mcp["port"])),
        # the review of #40: the server's own output, kept beside its record of calls
        ("MCP_LOG", os.path.join(config.at_root(config.layout["tools_dir"]), "mcp", "server.log")),
    ]


def listening(config):
    """v18.7 (K1.6): True when something already answers at the server's address (the old hand-installed service,
    until the owner stops it)."""
    import socket
    host = config.mcp["host"]
    try:
        with socket.create_connection(("127.0.0.1" if host in ("0.0.0.0", "::") else host, config.mcp["port"]),
                                      timeout=1):
            return True
    except OSError:
        return False


def roster(config):
    for stem, agent in config.agents.items():
        import fleetmodels   # v15 (K6): a running trial's model
        yield (stem, config.at_root(agent["dir"]), config.env_name(stem) or "-", fleetmodels.agent_model(config, stem), agent["type"])


def activity(config, stem):
    """v15 (K2): the mod's map of where a call lands (monitor/mod/lib/activity.js): the agent's type and folder, the kit,
    the mail folder and its run queue, the vault, every crew repository, and the agent's own rules (its CLAUDE.md and
    its overlay; the kit's agents/ and method/ the mod adds itself). Paths only, absolute and real."""
    import json
    import fleetkit
    agent = config.agents[stem]
    real = os.path.realpath
    mail = real(config.correspondence)
    directory = real(config.at_root(agent["dir"]))
    return json.dumps({
        "type": agent["type"], "dir": directory, "kit": real(os.path.dirname(HERE)), "mail": mail,
        "runs": os.path.join(mail, config.layout["runs"]), "vault": real(config.vault_dir),
        "repos": [repo for repo, _ in fleetkit.crew_repositories(config)],
        "rules": [os.path.join(directory, "CLAUDE.md"), os.path.join(real(config.vault_dir), "_roots", stem + ".md")],
    }, separators=(",", ":"))


def main(argv):
    if argv not in (["settings"], ["roster"], ["listening"]) and not (len(argv) == 2 and argv[0] == "activity"):
        print("usage: factory_up_settings.py settings|roster|listening|activity <stem>", file=sys.stderr)
        return 1
    try:
        config = factory_config.load()
        if argv == ["settings"]:                  # the first thing every factory-up reads: v2.0.0 (part 6, K1)
            import fleetlib
            if fleetlib.in_repair_tests():
                raise ValueError("a repair's tests start and stop nothing of the factory")
        if argv == ["listening"]:
            return 0 if listening(config) else 1
        if argv[0] == "activity":
            if argv[1] not in config.agents:
                raise ValueError("no agent %r" % argv[1])
            print(field(activity(config, argv[1])))
            return 0
        rows = [(k, v) for k, v in settings(config)] if argv == ["settings"] else list(roster(config))
        lines = ["\t".join(field(v) for v in row) for row in rows]
    except (factory_config.ConfigError, KeyError, TypeError, ValueError) as problem:
        print("factory-up: cannot read the factory's settings: %s" % problem, file=sys.stderr)
        return 1
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
