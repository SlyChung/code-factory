#!/usr/bin/env python3
"""
dispatch.py -- the one fence entry in the machine's managed settings, for every factory on it.

`factory apply kit vN` installs this file root-owned in ops.dispatch_dir, beside factories.json, the registry it
reads (also root-owned, written only by `factory apply`):

    {"factories": {"<slug>": {"root": ..., "config": <factory.toml>, "fence": <the factory's pinned hooks/>,
                              "kit": <its kit checkout>, "python": <3.11+>, "timeout": <seconds>, "release": "vN", ...}}}

Which factory a session belongs to comes from the registry, never from an environment variable alone: the session's
PROJECT directory (CLAUDE_PROJECT_DIR; else the project folder in transcript_path, as the fence reads it) against
every registered root, longest first. Never the hook's cwd: an agent can cd.
  - under no registered root: not a factory session, let through (exit 0)
  - under one: that factory's own pinned fence runs, `hook.py --managed --strict --config <its factory.toml>`, with
    this hook's stdin; its answer is the answer. --strict: a session in the root that is none of its agents is refused.
    When the fence allows a Read, Grep, Glob, LS or Bash call and the entry says `"read": true` (its release has one),
    the pinned read hook runs next on the same stdin, inside the same time limit; its answer is then the answer. An
    entry with the flag and no read hook in its pin is refused.
  - the registry missing or unreadable, the fence missing, slow or broken: refused (exit 2)

Standard library only, any Python 3.6+: it runs as `python3`, whatever environment the session has active. The
factory's fence runs under the interpreter its entry names.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REGISTRY = os.path.join(HERE, "factories.json")
READ_TOOLS = ("Read", "Grep", "Glob", "LS", "Bash")


def refuse(why):
    sys.stderr.write("REFUSED by the factory fence dispatcher  [FAIL_CLOSED]\n  Why: %s\n" % why)
    return 2


def slug_of(path):
    """The directory name Claude Code gives a project under ~/.claude/projects/: separators and underscores become '-'."""
    return path.replace("/", "-").replace("_", "-")


def load_registry(path):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    factories = data.get("factories") if isinstance(data, dict) else None
    if not isinstance(factories, dict):
        raise ValueError("no factories table")
    for slug, entry in factories.items():
        if not isinstance(entry, dict) or not all(isinstance(entry.get(k), str) and os.path.isabs(entry[k])
                                                  for k in ("root", "config", "fence", "python")):
            raise ValueError("entry %r is incomplete" % slug)
    return factories


def owner_of(factories, environment, payload):
    """(slug, entry) of the factory whose root holds the session's project directory, longest root first; else None."""
    ordered = sorted(factories.items(), key=lambda item: len(item[1]["root"]), reverse=True)
    project = environment.get("CLAUDE_PROJECT_DIR")
    if isinstance(project, str) and os.path.isabs(project):
        project = os.path.realpath(project)
        for slug, entry in ordered:
            root = os.path.realpath(entry["root"])
            if project == root or project.startswith(root + os.sep):
                return slug, entry
        return None
    transcript = payload.get("transcript_path") if isinstance(payload, dict) else None
    if isinstance(transcript, str) and transcript:
        slug = os.path.basename(os.path.dirname(transcript))
        for name, entry in ordered:
            rs = slug_of(os.path.realpath(entry["root"]))
            if slug == rs or slug.startswith(rs + "-"):
                return name, entry
    return None


def main(stdin_text, environment):
    try:
        factories = load_registry(REGISTRY)
    except (OSError, ValueError) as problem:
        return refuse("the factory registry %s cannot be read (%s)" % (REGISTRY, problem))
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return refuse("the hook's input is not JSON")
    found = owner_of(factories, environment, payload)
    if found is None:
        return 0
    slug, entry = found
    deadline = time.time() + float(entry.get("timeout", 5))
    code = run_hook(slug, "fence", os.path.join(entry["fence"], "write_fence", "hook.py"), entry, stdin_text, environment,
                    deadline)
    if code != 0 or not (isinstance(payload, dict) and payload.get("tool_name") in READ_TOOLS) or entry.get("read") is not True:
        return code
    reader = os.path.join(entry["fence"], "read_fence", "hook.py")
    if not os.path.isfile(reader):
        return refuse("%s's registry entry expects a read hook and its pin has none at %s" % (slug, reader))
    return run_hook(slug, "read hook", reader, entry, stdin_text, environment, deadline)


def run_hook(slug, what, hook, entry, stdin_text, environment, deadline):
    """Runs one of the factory's pinned hooks on the call: 0 or 2, with its words passed on; anything else is refused."""
    argv = [entry["python"], hook, "--managed", "--strict", "--config", entry["config"]]
    if isinstance(entry.get("kit"), str) and entry["kit"]:
        argv += ["--kit", entry["kit"]]
    left = deadline - time.time()
    if left <= 0:
        return refuse("%s's %s had no time left of %s seconds" % (slug, what, entry.get("timeout", 5)))
    try:
        r = subprocess.run(argv, input=stdin_text, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, timeout=left, env=dict(environment))
    except subprocess.TimeoutExpired:
        return refuse("%s's %s took longer than %s seconds" % (slug, what, entry.get("timeout", 5)))
    except (OSError, ValueError) as problem:
        return refuse("%s's %s could not run (%s)" % (slug, what, problem))
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    if r.returncode == 0:
        return 0
    if r.returncode != 2:
        refuse("%s's %s did not run cleanly (status %d)" % (slug, what, r.returncode))
    return 2


if __name__ == "__main__":
    try:
        code = main(sys.stdin.read(), os.environ)
    except BaseException as problem:  # fail closed on anything at all
        code = refuse("the dispatcher itself failed: %s: %s" % (type(problem).__name__, problem))
    sys.exit(code)
