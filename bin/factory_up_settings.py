#!/usr/bin/env python3
"""
factory_up_settings.py -- what factory-up needs from factory.toml, as tab-separated lines a shell can read
without evaluating anything.

Usage: factory_up_settings.py settings   ->  NAME<TAB>value, one per setting (a fixed set of names)
       factory_up_settings.py roster     ->  stem<TAB>dir<TAB>env<TAB>model<TAB>type, one per agent, in table order
                                             (env is "-" when the agent has none)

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
        ("CLAUDE_ARGS_CONF", launcher["claude_args"]),
        ("PLUGIN_DIRS", ":".join(plugin_path(config, p) for p in launcher["plugin_dirs"])),
        ("AGENT_VAR", launcher["agent_env_var"]),
        ("STAMP", launcher["env_stamp"]),
        ("LOGDIR", log_dir(launcher["env_log_dir"])),
        ("PY_VERSION", config.naming["python"]),
        ("ENV_PREFIX", config.naming["env_prefix"]),
        ("MONITOR_SOCKET", monitor_socket(config)),
        ("SESSION_PREFIX", launcher["session_prefix"]),
    ]


def roster(config):
    for stem, agent in config.agents.items():
        yield (stem, config.at_root(agent["dir"]), config.env_name(stem) or "-", agent["model"], agent["type"])


def main(argv):
    if argv not in (["settings"], ["roster"]):
        print("usage: factory_up_settings.py settings|roster", file=sys.stderr)
        return 1
    try:
        config = factory_config.load()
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
