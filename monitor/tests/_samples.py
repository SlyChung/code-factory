"""The toy factory the tests run against, and the design samples translated into it.

The samples in design/ are read-only and were drawn for a real factory. Tests never name that factory's agents or
owner: the names are read from the samples' own structure and mapped, position for position, onto the toy factory's:
  * the roster: the top-level agents of design/fleet-monitor-handoff/sample-snapshot.json, in order -> TOY_ROSTER
  * the owner: the last routing group of design/fleet-monitor-mail-health/sample-mail-health.json -> TOY_OWNER
  * design sessions: every claude_<name> mailbox or sender across the samples, sorted -> TOY_SESSIONS, in order
  * old names: <stem>_agent -> <toy stem>_prior; compounds such as memory_<stem> or <stem>_daemon follow the stem
translate() applies the map to text, to file names, and to decoded JSON (keys and strings). copy_tree() copies a
sample folder with its file names and contents translated.
"""
import functools
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.realpath(os.path.join(HERE, ".."))
DESIGN = os.path.join(REPO, "design")
sys.path.insert(0, os.path.join(REPO, "collector"))

import factory_site  # noqa: E402

# The toy factory: (stem, monitor kind, factory type), in table order.
TOY_ROSTER = (("vault", "core", "vault"), ("orchestrator", "core", "orchestrator"), ("inspector", "core", "inspector"),
              ("pipeworks", "trade", "trade"), ("parcels", "trade", "trade"),
              ("dragline", "daemon", "specialist"), ("sandpit", "daemon", "specialist"),
              ("trove", "memory", "specialist"), ("graph", "memory", "specialist"))
TOY_OWNER = "amelia"
TOY_OWNER_NAME = "Amelia"
TOY_ALIASES = {"vault_prior": "vault", "memory_trove": "trove", "dragline_daemon": "dragline", "sandpit_daemon": "sandpit"}
TOY_SESSIONS = ("claude_alpha", "claude_beta", "claude_gamma", "claude_sigma")
TOY_TIMEZONE = "EST5EDT"        # the samples' offsets: UTC-4 in summer, UTC-5 in winter
TOY_WO_PREFIX = "job"
TOY_NAME = "Toyworks"


def toy_site():
    return factory_site.Site(owner=TOY_OWNER, owner_name=TOY_OWNER_NAME, roster=TOY_ROSTER, aliases=TOY_ALIASES,
                             timezone=TOY_TIMEZONE, wo_prefix=TOY_WO_PREFIX, name=TOY_NAME)


def toy_factory_toml(root, correspondence="correspondence", vault="vault", meter=None, extra=""):
    """A factory.toml for the toy factory rooted at root (for tests that start the real collector)."""
    lines = ['[project]', 'name = "%s"' % TOY_NAME, 'root = "%s"' % root, 'timezone = "%s"' % TOY_TIMEZONE, '',
             '[owner]', 'name = "%s"' % TOY_OWNER_NAME, 'mailbox = "%s"' % TOY_OWNER, '',
             '[layout]', 'vault = "%s"' % vault, 'correspondence = "%s"' % correspondence, '',
             '[mail]', 'wo_prefix = "%s"' % TOY_WO_PREFIX, '']
    if meter:
        lines += ['[gate]', 'meter_file = "%s"' % meter, '']
    aliases = {}
    for old, stem in TOY_ALIASES.items():
        aliases.setdefault(stem, []).append(old)
    for stem, kind, kind_type in TOY_ROSTER:
        lines += ['[agents.%s]' % stem, 'type = "%s"' % kind_type]
        if kind not in ("core", kind_type):
            lines.append('kind = "%s"' % kind)
        if stem in aliases:
            lines.append('aliases = %s' % json.dumps(aliases[stem]))
        lines.append('')
    return "\n".join(lines) + extra


def _load(*parts):
    with open(os.path.join(DESIGN, *parts), encoding="utf-8") as f:
        return json.load(f)


SESSION_RE = re.compile(r"(?<![A-Za-z0-9_])claude_[a-z][a-z0-9_]*[a-z0-9]")


@functools.lru_cache(maxsize=1)
def sample_names():
    """(roster stems, owner, design sessions) as the samples have them."""
    snap = _load("fleet-monitor-handoff", "sample-snapshot.json")
    roster = [a["name"] for a in snap["agents"] if a.get("kind") != "subagent"]
    owner = _load("fleet-monitor-mail-health", "sample-mail-health.json")["groups"][-1]
    sessions = set()
    for base, _, files in os.walk(DESIGN):
        for name in files:
            path = os.path.join(base, name)
            sessions.update(SESSION_RE.findall(os.path.relpath(path, DESIGN)))
            if name.endswith((".json", ".md")):
                with open(path, encoding="utf-8", errors="replace") as f:
                    sessions.update(SESSION_RE.findall(f.read()))
    return tuple(roster), owner, tuple(sorted(sessions))


@functools.lru_cache(maxsize=1)
def name_map():
    """[(compiled pattern, replacement)] from the samples' names to the toy factory's, longest first."""
    roster, owner, sessions = sample_names()
    if len(roster) != len(TOY_ROSTER) or len(sessions) > len(TOY_SESSIONS):
        raise AssertionError("the samples' roster (%d) or design sessions (%d) do not fit the toy factory"
                             % (len(roster), len(sessions)))
    pairs = list(zip(sessions, TOY_SESSIONS))
    pairs += [(old + "_agent", toy[0] + "_prior") for old, toy in zip(roster, TOY_ROSTER)]
    pairs += [(old, toy[0]) for old, toy in zip(roster, TOY_ROSTER) if old != toy[0]]
    pairs += [(owner, TOY_OWNER), (owner[:1].upper() + owner[1:], TOY_OWNER_NAME)]
    pairs.sort(key=lambda p: -len(p[0]))
    return [(re.compile(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(old)), new) for old, new in pairs]


def translate(value):
    """Text, or decoded JSON (dict keys and strings), with the samples' names replaced by the toy factory's."""
    if isinstance(value, str):
        for pattern, new in name_map():
            value = pattern.sub(new, value)
        return value
    if isinstance(value, dict):
        return {translate(k): translate(v) for k, v in value.items()}
    if isinstance(value, list):
        return [translate(v) for v in value]
    return value


def load(*parts):
    """A design sample, decoded and translated."""
    return translate(_load(*parts))


def copy_tree(src, dst):
    """Copy a sample folder with file and folder names and file contents translated."""
    for base, dirs, files in os.walk(src):
        rel = os.path.relpath(base, src)
        out = os.path.join(dst, translate(rel)) if rel != "." else dst
        os.makedirs(out, exist_ok=True)
        for name in files:
            with open(os.path.join(base, name), encoding="utf-8") as f:
                text = f.read()
            with open(os.path.join(out, translate(name)), "w", encoding="utf-8") as f:
                f.write(translate(text))
            shutil.copystat(os.path.join(base, name), os.path.join(out, translate(name)))
