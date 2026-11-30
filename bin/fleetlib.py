"""Shared helpers for the owner's fleet-* commands (apply, repo-new, env-promote). Standard library only.

Every value that differs between factories comes from the factory's factory.toml, read through the kit's
hooks/factory_config.py ($FACTORY_TOML, else factory.toml beside the kit): the root, the registry, the run
log, the trade folders, the interpreters. A factory.toml that cannot be read stops a command before any
work, with exit 1.

The seal command does NOT import this file: it runs as root, and a root process must not import code from a
directory an agent can write to. It carries its own copy of the run-log writer (a test checks that the two
write the same line shape). render_seal() here fills in the installed copy's two paths.

Run log, one line per run, tab separated, UTC:
    <time>\t<script>\t<arguments as a JSON list>\t<repo commit or ->\t<ok | refused: reason | error: reason>
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

KIT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(KIT, "hooks"))
import factory_config  # noqa: E402

EXIT_OK, EXIT_ERROR, EXIT_REFUSED = 0, 1, 2
_CONFIG = None


class HandedOver(Exception):
    """v16 (K1): `fleet-apply kit vN` handed the run to vN's own installer; code is its exit status, logged as such."""

    def __init__(self, release, code):
        super().__init__("handed over to %s's own installer (exit %d)" % (release, code))
        self.code = code


class Refused(Exception):
    """A check said no. Nothing was changed. Exit 2."""


class Failed(Exception):
    """Something broke while doing the work. Exit 1."""


def config():
    """The factory's settings, read once. Raises factory_config.ConfigError."""
    global _CONFIG
    if _CONFIG is None:
        _CONFIG = factory_config.load()
    return _CONFIG


def letter_date(config, now=None):
    """v16.8 (K7): -> (day, stamp) for a letter written now, in the factory's time zone (project.timezone): the day for
    its name's date-only prefix, the stamp for its `**Date:**` line, `2026-11-12 22:25 -05:00`."""
    try:
        from zoneinfo import ZoneInfo
        zone = ZoneInfo(config.timezone)
    except Exception:
        raise Failed("project.timezone %r is not a time zone" % config.timezone)
    at = datetime.fromtimestamp(time.time() if now is None else now, zone)
    offset = at.strftime("%z")
    return at.strftime("%Y-%m-%d"), at.strftime("%Y-%m-%d %H:%M ") + offset[:3] + ":" + offset[3:]


def home():
    return os.path.expanduser("~")


def root():
    """The factory's project root (project.root)."""
    return config().root


def expand_home(path, home_dir=None):
    """A setting's path with a leading ~ read against home_dir (the tests' fake HOME), else the real one."""
    if path == "~" or path.startswith("~/"):
        return os.path.join(home_dir or home(), path[2:])
    return path


def log_path():
    return config().at_root(config().ops["run_log"])


def registry_path():
    return config().at_root(config().ops["registry"])


def system_python():
    return config().ops["system_python"]


def envs_dir(home_dir=None):
    """Where the factory's conda environments live (ops.conda_envs_dir): cron interpreters must sit under it."""
    return os.path.normpath(expand_home(config().ops["conda_envs_dir"], home_dir))


def trades():
    """The trade folders new repositories may go in (ops.trades_dirs), relative to the root."""
    return list(config().ops["trades_dirs"])


def stem_pattern():
    return re.compile(config().naming["stem_pattern"])


def sanitize(text, limit=300):
    return re.sub(r"\s+", " ", str(text)).strip()[:limit]


def log_line(script, args, commit, status):
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return "\t".join([stamp, script, json.dumps(list(args)), commit or "-", sanitize(status)]) + "\n"


def log_check():
    """Open the run log for append (creating it) before any work; raises OSError when that cannot be done."""
    path = log_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n"):
        pass


def log_append(script, args, commit, status):
    with open(log_path(), "a", encoding="utf-8", newline="\n") as handle:
        handle.write(log_line(script, args, commit, status))


class Context:
    """What the body of a script tells the wrapper: the repo commit to log."""
    commit = None


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refused("usage: " + message)


def session_agent(cfg, cwd=None):
    """-> (stem, type) of the agent whose folder cwd is in (the deepest), or (None, None)."""
    here = os.path.realpath(cwd or os.getcwd())
    best = None
    for stem, a in cfg.agents.items():
        d = os.path.realpath(cfg.at_root(a["dir"]))
        if (here == d or here.startswith(d + os.sep)) and (best is None or len(d) > len(best[1])):
            best = (stem, d)
    return (best[0], cfg.agents[best[0]]["type"]) if best else (None, None)


def run_script(script, argv, body, agents_run_it=False):
    """Run body(argv, ctx) with the guards every fleet command shares. Returns the exit code.

    CLAUDECODE set -> refused before anything else, unless agents_run_it: a command an agent runs in its own session
    (`factory order`, `factory window check`), whose agent type the fence decides (v19.1). factory.toml unreadable -> exit 1, nothing done, nothing
    logged (the log's place is in it). The run log is checked writable before any work and appended once at
    the end: ok, refused or error.
    """
    ctx = Context()
    if "CLAUDECODE" in os.environ and isinstance(agents_run_it, (tuple, list)):
        # the review of #42: the command says who may run it, not the fence alone: an agent of one of these types,
        # in its own folder; a session in no agent's folder, or of another type, is refused (fails closed)
        try:
            stem, kind = session_agent(config())
            if stem is None:
                reason = "this session is none of this factory's agents: `%s` runs in an agent's own folder" % script
            elif kind not in agents_run_it:
                reason = "`%s` is the %s's: it runs only in a session of that type" % (script, " or the ".join(agents_run_it))
            else:
                reason = None
        except factory_config.ConfigError as error:
            reason = "the factory's settings cannot be read (%s), so who runs this cannot be told" % error
        if reason:
            print("%s: refused: %s" % (script, reason), file=sys.stderr)
            try:
                log_check()
                log_append(script, argv, None, "refused: " + reason)
            except (OSError, factory_config.ConfigError):
                pass
            return EXIT_REFUSED
    if "CLAUDECODE" in os.environ and not agents_run_it:
        reason = "CLAUDECODE is set: this runs only from the owner's own shell"
        print("%s: refused: %s" % (script, reason), file=sys.stderr)
        try:
            log_check()
            log_append(script, argv, None, "refused: " + reason)
        except (OSError, factory_config.ConfigError):
            pass
        return EXIT_REFUSED
    try:
        config()
    except factory_config.ConfigError as error:
        print("%s: error: the factory's settings cannot be read (%s); nothing was done" % (script, error), file=sys.stderr)
        return EXIT_ERROR
    try:
        log_check()
    except OSError as error:
        print("%s: error: the run log %s cannot be appended to (%s); nothing was done" % (script, log_path(), error), file=sys.stderr)
        return EXIT_ERROR
    try:
        body(argv, ctx)
        status, code = "ok", EXIT_OK
    except HandedOver as handed:
        status, code = str(handed), handed.code
    except Refused as refusal:
        print("%s: refused: %s" % (script, refusal), file=sys.stderr)
        status, code = "refused: %s" % (getattr(refusal, "log_reason", None) or refusal), EXIT_REFUSED
    except Failed as failure:
        print("%s: error: %s" % (script, failure), file=sys.stderr)
        status, code = "error: %s" % failure, EXIT_ERROR
    except Exception as unexpected:  # a bug is an error, never a silent pass
        print("%s: error: %s: %s" % (script, type(unexpected).__name__, unexpected), file=sys.stderr)
        status, code = "error: %s: %s" % (type(unexpected).__name__, unexpected), EXIT_ERROR
    try:
        log_append(script, argv, ctx.commit, status)
    except OSError as error:
        print("%s: error: could not append to the run log (%s)" % (script, error), file=sys.stderr)
        code = EXIT_ERROR if code == EXIT_OK else code
    return code


def refuse(message, log_reason=None):
    error = Refused(message)
    error.log_reason = log_reason
    raise error


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_registry():
    path = registry_path()
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as error:
        raise Failed("registry %s unreadable: %s" % (path, error))


def sh(cmd, cwd=None, input_text=None, env=None):
    """Run a command and capture its output. Never a shell."""
    return subprocess.run(cmd, cwd=cwd, input=input_text, capture_output=True, text=True, env=env)


def git(repo, *args):
    return sh(["git", "-C", repo] + list(args))


# ---------------------------------------------------------------- the seal command's installed copy

SEAL_PLACEHOLDERS = ('SEAL_ROOT = "@SEAL_ROOT@"', 'LOG_PATH = "@LOG_PATH@"')


def _seal_path_ok(path):
    """An absolute, normalised path with nothing in it that could break out of a Python string literal."""
    return (isinstance(path, str) and os.path.isabs(path) and os.path.normpath(path) == path
            and not any(c in path for c in "\"'\\\n\r\0@"))


def render_seal(template_text, seal_root, log_path_value):
    """The seal command with its two paths filled in, for the owner to install root-owned.

    Raises Refused, and renders nothing, unless both paths are absolute and normalised, carry no quote,
    backslash, newline, NUL or @ (the placeholder mark), the log lies strictly below the seal root, and the template holds each
    placeholder line exactly once.
    """
    for name, value in (("seal root", seal_root), ("log path", log_path_value)):
        if not _seal_path_ok(value):
            refuse("the %s %r must be an absolute, normalised path with no quotes, backslashes or newlines" % (name, value))
    if not log_path_value.startswith(seal_root.rstrip("/") + "/"):
        refuse("the log path %s is not below the seal root %s" % (log_path_value, seal_root))
    for line in SEAL_PLACEHOLDERS:
        if template_text.count(line) != 1:
            refuse("the seal template does not hold %r exactly once" % line)
    text = template_text.replace(SEAL_PLACEHOLDERS[0], 'SEAL_ROOT = "%s"' % seal_root)
    return text.replace(SEAL_PLACEHOLDERS[1], 'LOG_PATH = "%s"' % log_path_value)
