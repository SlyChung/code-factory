"""The factory the collector watches: its owner, its roster and their kinds, old names, time zone and title.

Every value comes from the factory's factory.toml (from_config, through the kit's hooks/factory_config.py); the
collector installs it once at start with use(). The sources read SITE at call time, never a copy taken at import.
The defaults below are generic: an owner mailbox "owner", no roster, UTC.

Monitor kinds (the page's sections): an agent's `kind` in factory.toml, else its type. The vault, planner and
inspector types are `core`; a trade is `trade`; `daemon` and `memory` are kinds a factory gives its specialists.
The millwright is not part of the fleet and is left out.
"""
import os
import re
import sys

CORE_TYPES = ("vault", "planner", "inspector")   # v19.3: the planner took the retired orchestrator's place
LEFT_OUT = ("millwright",)
KIT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
if os.path.join(KIT, "hooks") not in sys.path:
    sys.path.insert(0, os.path.join(KIT, "hooks"))     # hooks/names.py and mailnames.py: what every source reads a name with


class Site:
    def __init__(self, owner="owner", owner_name=None, roster=(), aliases=None, timezone="UTC", title="FLEET",
                 excluded=("_frozen", "everybody"), decision_log=None, moved_paths=None, name=None,
                 pace_tolerance=1.0, decisions="Decisions", installs=None, changelog=None, runs="runs", outside=(),
                 waiting_stale_days=7, reads=None, pokes=None, outside_sessions=None, mail_old_hours=24, settings=None,
                 floor=None, stall_hours=24, on_demand=(), standing=None, permissions=None, mcp=None, vault_dir=None,
                 held_limit_hours=24, halt=None, checks=None, tracker=None):
        """roster: [(stem, kind, type)] in table order; aliases: {old name: stem}."""
        self.checks = checks                  # v21.6 (K2): the usage check's state.json (bin/usagecheck.py)
        self.tracker = tracker                # v2.0.0 (part 5, K1): (the tracker's record, whether one is set)
        self.halt = halt                      # V20 (H5): <tools_dir>/halt, the owner's halt record (halt_source.py)
        self.vault_dir = vault_dir            # v19.1 (K7): the vault, whose board record holds the work orders once converted
        self.held_limit_hours = held_limit_hours  # v19.1 (K2): board.held_limit_hours
        self.owner = owner
        self.owner_name = owner_name or owner[:1].upper() + owner[1:]
        self.roster = {stem: kind for stem, kind, _ in roster}          # stem -> monitor kind, in table order
        self.types = {stem: kind_type for stem, _, kind_type in roster}  # stem -> factory type
        self.aliases = dict(aliases or {})
        self.timezone = timezone
        self.title = title
        self.excluded = tuple(excluded)
        self.decision_log = decision_log      # the old Decision Log page, read only when named (v11)
        self.decisions = decisions            # vault.decisions: the decision notes, whose factory: lines are the upgrades
        self.moved_paths = moved_paths
        self.name = name
        self.pace_tolerance = pace_tolerance
        self.installs = installs              # v15.3: <tools_dir>/fleet/installs.jsonl, the record of installs, or None
        self.changelog = changelog            # v15.3: the kit checkout's CHANGELOG.md, each release's one line
        self.runs = runs                      # v15.4: the run-request queue's folder (layout.runs): not mail
        # v16.1: the agents outside the fleet's sections (the millwright), [(stem, type, mailbox)], so the page knows
        # its mailbox (issues) as an agent's; and how many days an owed letter waits before the waiting graph hides it
        self.outside = [tuple(o) for o in outside]
        self.waiting_stale_days = waiting_stale_days
        self.mail_old_hours = mail_old_hours  # v17.5 (K3): a mail-graph link older than this is red
        self.reads = reads                    # v16.8 (K2): <tools_dir>/watch/reads.jsonl, the read hook's first reads
        self.pokes = pokes                    # v16.8 (K1): <tools_dir>/watch/pokes.jsonl, `factory watch`'s pokes
        # v17.3 (K3): {stem: tmux session} of the agents outside the sections, so Health can say the millwright is down
        self.outside_sessions = dict(outside_sessions or {})
        self.settings = dict(settings or {})   # v17.9 (K2): {stem: its .claude/settings.json}, for the idle compaction row
        self.floor = floor                    # v18.2 (K4): <tools_dir>/floor, the kit's work-order record, log and findings
        self.stall_hours = stall_hours        # v18.2 (K4): floor.stall_hours, one window of a stalled order
        self.on_demand = list(on_demand)      # v18.2 (K7): the agents the floor pass starts per task (shown "on demand")
        # v18.4 (K1, A2): {dir: <queue>/standing, ran: <tools_dir>/watch/standing-runs.jsonl, watch: runs.standing_watch}
        self.standing = standing
        # v18.5 (K4): {refusals: <tools_dir>/watch/permission-refusals.jsonl, prompts: <tools_dir>/watch/at-prompt.json}
        self.permissions = permissions
        self.mcp = mcp      # v18.7 (K1.5): {record: <tools_dir>/mcp/calls.jsonl, address: (host, port)}, else None

    def for_owner_re(self):
        """A From line that ends ", for <owner>": a letter signed by someone else on the owner's behalf."""
        return re.compile(r",\s*for\s+%s\W*$" % re.escape(self.owner), re.I)

    def block(self):
        """The `factory` block of the snapshot: what the page needs to name and order things."""
        return {"name": self.name, "title": self.title, "owner": {"name": self.owner_name, "mailbox": self.owner},
                "roster": [{"name": s, "kind": k} for s, k in self.roster.items()], "pace_tolerance": self.pace_tolerance,
                "outside": [{"name": s, "kind": t, "mailbox": m} for s, t, m in self.outside],
                "mailboxes": {m: s for s, _, m in self.outside if m != s},
                "waiting_stale_days": self.waiting_stale_days, "mail_old_hours": self.mail_old_hours,
                "on_demand": list(self.on_demand)}


KIT_SENDER = "factory"   # v17.3 (K1): the kit's own letters (the watcher's reports): never the owner, an agent or a design session

SITE = Site()


def use(site):
    global SITE
    SITE = site
    return site


def monitor_kind(entry):
    kind = entry.get("kind") or entry["type"]
    return "core" if kind in CORE_TYPES else kind


def from_config(config):
    """A Site from a factory_config.Config."""
    roster = [(stem, monitor_kind(a), a["type"]) for stem, a in config.agents.items() if a["type"] not in LEFT_OUT]
    aliases = {old: stem for stem, a in config.agents.items() for old in a.get("aliases", ())}
    vault = config.vault or {}
    return Site(vault_dir=getattr(config, "vault_dir", None), held_limit_hours=(getattr(config, "board", None) or {}).get("held_limit_hours", 24),
                owner=config.owner_mailbox, owner_name=config.owner, roster=roster, aliases=aliases,
                timezone=config.timezone, title=config.monitor.get("title") or "FLEET",
                excluded=(config.layout["frozen"], config.layout["broadcast"]),
                decision_log=vault.get("decision_log"), moved_paths=vault.get("moved_paths"), name=config.name,
                decisions=vault.get("decisions") or "Decisions",
                pace_tolerance=float(config.monitor.get("pace_tolerance", 1.0)),
                installs=config.at_root(os.path.join(config.layout["tools_dir"], "fleet", "installs.jsonl")),
                changelog=os.path.join(KIT, "CHANGELOG.md"), runs=config.layout.get("runs", "runs"),
                outside=[(stem, a["type"], config.mailbox(stem)) for stem, a in config.agents.items() if a["type"] in LEFT_OUT],
                waiting_stale_days=int(config.monitor.get("waiting_stale_days", 7)),
                mail_old_hours=float(config.monitor.get("mail_old_hours", 24)),
                reads=config.at_root(os.path.join(config.layout["tools_dir"], "watch", "reads.jsonl")),
                pokes=config.at_root(os.path.join(config.layout["tools_dir"], "watch", "pokes.jsonl")),
                outside_sessions={stem: config.session(stem) for stem, a in config.agents.items()
                                  if a["type"] in LEFT_OUT and hasattr(config, "session")},
                settings={stem: os.path.join(config.at_root(a["dir"]), ".claude", "settings.json")
                          for stem, a in config.agents.items() if a.get("dir")},
                floor=config.at_root(os.path.join(config.layout["tools_dir"], "floor")),
                stall_hours=float((getattr(config, "floor", None) or {}).get("stall_hours", 24)),
                on_demand=config.on_demand() if hasattr(config, "on_demand") else (),
                standing=standing_paths(config), permissions=permission_paths(config), mcp=mcp_paths(config),
                halt=halt_path(config), checks=checks_path(config),
                tracker=tracker_paths(config))


def tracker_paths(config):
    """v2.0.0 (part 5, K1): (the tracker's record, whether one is set); None for a stand-in config."""
    try:
        return os.path.join(config.at_root(config.layout["tools_dir"]), "tracker", "posts.json"), bool(config.tracker["adapter"])
    except (AttributeError, KeyError, TypeError):
        return None


def checks_path(config):
    """v21.6 (K2): the usage check's own state, beside the meter; None for a stand-in config."""
    try:
        return os.path.join(os.path.dirname(config.at_root(config.gate["meter_file"])), "check", "state.json")
    except (AttributeError, KeyError, TypeError):
        return None


def halt_path(config):
    """V20 (H5): the folder of the owner's halt record, <tools_dir>/halt; None for a stand-in config."""
    import halt_source
    return halt_source.folder(config)


def standing_paths(config):
    """v18.4 (K1, A2): where the standing approvals and their runs are, and runs.standing_watch; None for a config
    without a mail folder (a test's stand-in)."""
    try:
        return {"dir": os.path.join(config.correspondence, config.layout.get("runs", "runs"), "standing"),
                "ran": config.at_root(os.path.join(config.layout["tools_dir"], "watch", "standing-runs.jsonl")),
                "watch": int((getattr(config, "runs", None) or {}).get("standing_watch", 30))}
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def permission_paths(config):
    """v18.5 (K4): the permission hook's two records (hooks/permission_record/record.py); None for a stand-in config."""
    try:
        watch = config.at_root(os.path.join(config.layout["tools_dir"], "watch"))
        return {"refusals": os.path.join(watch, "permission-refusals.jsonl"),
                "prompts": os.path.join(watch, "at-prompt.json")}
    except (AttributeError, KeyError, TypeError):
        return None


def mcp_paths(config):
    """v18.7 (K1.5): the factory's MCP server's record of calls, where the factory runs one; None otherwise (and for a
    stand-in config)."""
    try:
        m = config.mcp or {}
        if not m.get("enabled"):
            return None
        return {"record": config.at_root(os.path.join(config.layout["tools_dir"], "mcp", "calls.jsonl")),
                "address": (m.get("host", "127.0.0.1"), m.get("port", 8765))}
    except (AttributeError, KeyError, TypeError):
        return None


def load_config(path=None):
    """The factory's settings through the kit's hooks/factory_config.py ($FACTORY_TOML, else beside the kit)."""
    hooks = os.path.join(KIT, "hooks")
    if hooks not in sys.path:
        sys.path.insert(0, hooks)
    import factory_config
    return factory_config.load(path)
