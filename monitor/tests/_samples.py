"""The toy factory the tests run against, and the sample data drawn for it (monitor/samples/).

The samples are the monitor's reference data: snapshots, histories, the mail health document, the letters-awaiting
fixtures and the reference pages' markup, all in the toy factory's names. Tests and tools/serve_sample.py read them;
nothing writes them. load() decodes one; copy_tree() copies a sample folder (keeping file times).
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.realpath(os.path.join(HERE, ".."))
SAMPLES = os.path.join(REPO, "samples")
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


def path(*parts):
    """A sample file's path under monitor/samples/."""
    return os.path.join(SAMPLES, *parts)


def load(*parts):
    """A sample, decoded."""
    with open(path(*parts), encoding="utf-8") as f:
        return json.load(f)


def copy_tree(src, dst):
    """Copy a sample folder, keeping file times."""
    shutil.copytree(src, dst, dirs_exist_ok=True)
