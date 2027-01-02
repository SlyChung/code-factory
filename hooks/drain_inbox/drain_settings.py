#!/usr/bin/env python3
"""
drain_settings.py -- prints the inbox drain's settings as shell assignments, for drain-inbox.sh to eval.

Usage: drain_settings.py AGENT
Each line is NAME=<shell-quoted value>, so the values can carry spaces and quotes safely. Reads factory.toml
as factory_config finds it ($FACTORY_TOML, else beside the kit). On any problem it prints the reason on stderr
and exits 1; the drain then lets the turn end and says why.
"""
import json
import os
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import factory_config  # noqa: E402


def state_dir(value):
    """drain.state_dir, with $XDG_STATE_HOME falling back to ~/.local/state as the XDG spec says."""
    if "$XDG_STATE_HOME" in value and not os.environ.get("XDG_STATE_HOME"):
        value = value.replace("$XDG_STATE_HOME", os.path.join(os.path.expanduser("~"), ".local", "state"))
    return os.path.expanduser(os.path.expandvars(value))


def today(config):
    """Today in the project's time zone, as letters are dated."""
    import datetime
    from zoneinfo import ZoneInfo
    return datetime.datetime.now(ZoneInfo(config.timezone)).strftime("%Y-%m-%d")


def several(config, agent):
    """v21.5: whether a room holds its orders as several: where its subagents are counted (places.most), or given so and since
    taken away and followed by the loop until they end (bin/theloop.py, winding_down)."""
    if config.agents.get(agent, {}).get("type") != "room":
        return False
    if config.places["most"]:
        return True
    try:
        with open(config.at_root(os.path.join(config.layout["tools_dir"], "floor", "loop.json")), encoding="utf-8") as h:
            state = json.load(h)
        return bool(set((state.get("several") or {}).get(agent) or ()) - set(state.get("cleared_waiting") or ()))
    except (OSError, ValueError, AttributeError, TypeError):
        return False                              # no record of any: as with no ceiling


def settings(config, agent):
    corr = config.correspondence
    drain = config.drain
    kind = config.agents.get(agent, {}).get("type")
    return {
        "INBOX": os.path.join(corr, config.mailbox(agent)),
        # V20, the halt (H2): bin/halt.py's record; while it is there (readable or not) the hook lets the turn end
        "HALT_RECORD": config.at_root(os.path.join(config.layout["tools_dir"], "halt", "halt.json")),
        "RESTART_RECORD": config.at_root(os.path.join(config.layout["tools_dir"], "repair", "restart.json")),
        "BROADCAST": os.path.join(corr, config.layout["broadcast"]),
        "BROADCAST_NAME": config.layout["broadcast"],
        "HANDLED_NAME": config.layout["handled"],
        "FROZEN": os.path.join(corr, config.layout["frozen"], agent),
        "STATE_DIR": state_dir(drain["state_dir"]),
        "MAX_LISTED": int(drain["max_listed"]),
        "MAX_SURFACED": int(drain["max_surfaced"]),
        "RESURFACE_SECONDS": int(drain["resurface_minutes"]) * 60,      # v16.8 (K1)
        "BROADCAST_DAYS": int(drain["broadcast_days"]),
        "HEADER_LINES": int(drain["header_lines"]),
        "LETTER_CAP": int(config.caps["letter"]),
        "RULES_PAGE": config.vault.get("rules_page", ""),
        "KIT": factory_config.KIT,
        # v14 (K3): no agent but the vault writes to the owner; one that files in the owner's mailbox today is nudged
        # toward the vault. The millwright's report of an install the owner started is his to read, so it is not.
        "OWNER_INBOX": os.path.join(corr, config.owner_mailbox),
        "TODAY": today(config),
        "NUDGE": 0 if kind in ("vault", "millwright") or agent == config.owner_mailbox else 1,
        # v15.2 (K5): every agent's letters filed today, anywhere in the mail folder, checked for the protocol's block
        "CORR": corr,
        "RUNS": os.path.join(corr, config.layout["runs"]),      # v21.11: the run queue is no mailbox, a request no letter
        # v17.1 (K4): the letters at the top of the inbox it may file at once: about a closed task (the board), or a
        # notice older than drain.notice_days
        "VAULT": config.vault_dir,
        # v21.5: a room that may hold several hands its orders to background subagents and ends its turn
        "SEVERAL": 1 if several(config, agent) else 0,
        "IN_LINE": " ".join(in_line(config, agent)),        # v2.0.0 (part 4)
        "RULES": "rules" if kind == "inspector" else "",
        "NOTICE_DAYS": float(drain["notice_days"]),
    }


def in_line(config, agent):
    """What each subagent of the agent's in line for a place (hooks/place_count) is for, `-` for no order. A count that cannot be read says
    none: it is asked for its endings."""
    if not config.places["most"]:
        return []
    try:
        with open(config.at_root(os.path.join(config.layout["tools_dir"], "floor", "subagents.json")), encoding="utf-8") as h:
            return [str(c.get("order") or "-") for c in json.load(h)["waiting"] if c["stem"] == agent and not c.get("tidy")]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def main(argv):
    if len(argv) != 1 or not argv[0]:
        print("usage: drain_settings.py AGENT", file=sys.stderr)
        return 1
    try:
        config = factory_config.load()
        values = settings(config, argv[0])
    except (factory_config.ConfigError, KeyError, TypeError, ValueError) as problem:
        print("drain-inbox: cannot read the factory's settings: %s" % problem, file=sys.stderr)
        return 1
    for name, value in values.items():
        print("%s=%s" % (name, shlex.quote(str(value))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
