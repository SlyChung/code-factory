"""kitseen.py -- V20, the fourth review of #48: which kit each agent's `factory` commands run. Standard library.

own_factory.py predicts, before an agent starts, which `factory` its Bash tool will find. This records what happened:
the first `factory` command an agent runs in its own session writes, once, the kit that ran it (its folder and release)
to <floor>/kitseen.json. A kit before v20 writes nothing, so an agent that ran one has no entry. The rehearsal's first
checklist row reads it: seen only when every agent ran this kit.
"""
import json
import os
import subprocess
import time

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def path(config):
    import floor
    return os.path.join(floor.folder(config), "kitseen.json")


def read(config):
    """{agent: {t, kit, release}}; {} when there is none or it cannot be read."""
    try:
        with open(path(config), encoding="utf-8") as h:
            data = json.load(h)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def release(kit=KIT):
    """The kit checkout's release as git describes it, or "unknown"."""
    try:
        r = subprocess.run(["git", "-C", kit, "describe", "--tags", "--always", "--dirty"], capture_output=True,
                           text=True, timeout=10)
        return r.stdout.strip() or "unknown" if r.returncode == 0 else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def note(config, stem, now=None, kit=KIT):
    """Record, once an agent, the kit that ran its `factory` command. Never fails the command it runs in."""
    try:
        have = read(config)
        if stem in have:
            return False
        have[stem] = {"t": time.time() if now is None else now, "kit": os.path.realpath(kit), "release": release(kit)}
        os.makedirs(os.path.dirname(path(config)), exist_ok=True)
        tmp = path(config) + ".%d.tmp" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as h:
            json.dump(have, h, indent=1)
        os.replace(tmp, path(config))
        return True
    except Exception:
        return False


def note_caller():
    """From factorycli: when the command runs in an agent's own session, note the kit that runs it."""
    if "CLAUDECODE" not in os.environ or not os.environ.get("FACTORY_TOML"):
        return
    try:
        import fleetlib
        config = fleetlib.config()
        stem, _ = fleetlib.session_agent(config)
        if stem:
            note(config, stem)
    except Exception:
        pass
