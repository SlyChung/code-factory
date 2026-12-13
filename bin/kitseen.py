"""kitseen.py -- V20, the fourth review of #48: which kit each agent's `factory` commands run. Standard library.

own_factory.py predicts, before an agent starts, which `factory` its Bash tool will find. This records what happened,
in <floor>/kitseen.json: each `factory` command run in an agent's own session notes the kit that ran it (its folder and
release) and what a bare `factory` resolves to on that process's own PATH, the agent's shell's (the fifth review of #48,
ruling 1: a run of the clone by its path proves nothing about the shell). A note whose shell finds anything but the kit
that ran it is kept, never overwritten; a note that finds the kit is replaced only by one that does not. A kit before v20
writes nothing, so an agent whose shell runs one has no note. The rehearsal's first checklist row reads it: seen only
when every agent has a note and every note's shell finds this clone's bin/factory.
"""
import json
import os
import shutil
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


UNSET = object()


def bare_factory():
    """The realpath of what a bare `factory` resolves to on this process's own PATH, or None when it finds none."""
    got = shutil.which("factory")
    return os.path.realpath(got) if got else None


def good(entry):
    """A note whose shell found the kit that ran it."""
    return isinstance(entry, dict) and entry.get("finds") is not None and \
        entry.get("finds") == os.path.join(entry.get("kit") or "", "bin", "factory")


def note(config, stem, now=None, kit=KIT, finds=UNSET):
    """Note what this `factory` command ran and what its shell finds. A note that found another `factory` stays; a
    good one gives way only to one that is not. -> True when written. Never fails the command it runs in."""
    try:
        finds = bare_factory() if finds is UNSET else (os.path.realpath(finds) if finds else None)
        have = read(config)
        entry = {"t": time.time() if now is None else now, "kit": os.path.realpath(kit), "release": release(kit),
                 "finds": finds}
        if stem in have and (not good(have[stem]) or good(entry)):
            return False
        have[stem] = entry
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
