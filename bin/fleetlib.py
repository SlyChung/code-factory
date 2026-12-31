"""Shared helpers for the owner's fleet-* commands (apply, repo-new). Standard library only.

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
import localtime  # noqa: E402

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


def owner_sender(config):
    """v20.1 (K3): the sender on an owner's letter, the factory's [owner] mailbox. A letter's sender is a stem
    (lowercase letters, digits and _); a mailbox that is not one fails with the line naming the setting, never a
    traceback. Who may run an owner's command is not decided here (the operating system's user, unchanged)."""
    import mailnames
    box = config.owner_mailbox
    if mailnames.SENDER_RE.fullmatch(box or ""):
        return box
    could = mailnames.stem(box) or mailnames.stem(config.owner)
    raise Failed("[owner] mailbox %r cannot sign a letter: a sender is lowercase letters, digits and _. Set [owner] "
                 "mailbox in %s to one%s, and rename its mail folder to match"
                 % (box, config.path, " such as %r" % could if could else ""))


def config():
    """The factory's settings, read once. Raises factory_config.ConfigError."""
    global _CONFIG
    if _CONFIG is None:
        _CONFIG = factory_config.load()
        localtime.use(_CONFIG.timezone)        # v21.4 (K4): for a record written where no config is at hand
    return _CONFIG


_DIFFERS = {}                     # v21.5 (K4): {setting: (its value in the changed file, when that was first in it)}
_LOOKED = None                    # v21.5 (K4): (the file as last looked at, what was wrong with it or None)


def started_with(config, agents):
    """v21.5 (K4): what each running session, the watcher and the monitor among them, was started with, by the setting's
    name: never changed under them. agents: those to go by."""
    out = {"project.root": config.root, "launcher.session_prefix": config.launcher["session_prefix"]}
    out.update({"layout." + k: v for k, v in config.layout.items()})
    out.update({"monitor." + k: config.monitor[k] for k in ("history_db", "tmux_session")})
    out.update({"agents.%s.%s" % (a, k): (config.agents.get(a) or {}).get(k) for a in agents for k in ("dir", "type")})
    return out


def fresh_config():
    """v21.5 (K4): the settings for a process that runs on (the watcher): factory.toml read again when it has changed.
    -> (config, fault): fault None, or one line saying why the changed file was not taken up; the settings held before
    stand then. The first read raises as config() does: there is nothing to go on with."""
    global _CONFIG, _DIFFERS, _LOOKED
    held = config()
    try:
        s, link = os.stat(held.given), os.lstat(held.given)      # a link may have been pointed at another file
        look = (s.st_mtime_ns, s.st_size, s.st_ino, link.st_ino)
    except OSError as problem:
        return held, "%s cannot be read: %s" % (held.path, problem.strerror or problem)
    if _LOOKED == (look, None):                   # a file at fault is read again: the fault may lie outside it
        return held, None
    try:
        new, fault = factory_config.load(held.given), None
        letter_date(new)                          # a time zone that is none: every pass would fail on it
        import fleetagent
        changed = max(s.st_mtime, s.st_ctime, link.st_ctime)     # moved or copied into place, a file keeps the older mtime
        made = fleetagent.tmux_created()
        was, now = started_with(held, held.agents), started_with(new, held.agents)
        _DIFFERS = {name: _DIFFERS[name] if name in _DIFFERS and _DIFFERS[name][0] == now.get(name) else
                    (now.get(name), changed) for name in was if was[name] != now.get(name)}

        def behind(name, since):
            """Whether what goes by the setting runs, and was started before the setting changed."""
            kind, _, rest = name.partition(".")
            if kind not in ("agents", "monitor"):
                return True                       # the watcher's own, and every session's
            session = held.session(rest.rpartition(".")[0]) if kind == "agents" else new.monitor["tmux_session"]
            if session not in made:               # an agent whose session is down may change, or be retired
                return kind == "monitor" and bool(held.monitor.get("enabled") or new.monitor.get("enabled"))
            return made[session] is None or made[session] + 1 <= since     # tmux says it in whole seconds
        moved = sorted(name for name, (_, since) in _DIFFERS.items() if behind(name, since))
        of = sorted({name.split(".")[1] for name in moved if name.startswith("agents.")})
        if moved and all(name.startswith("agents.") for name in moved) and all(a in new.agents for a in of):
            fault = ("%s: %s changed, and what is running was started with the old value; factory restart %s starts it "
                     "with the new one" % (held.path, ", ".join(moved), " ".join(of)))
        elif moved:
            fault = ("%s: %s changed, and what is running was started with the old value; put it back, run "
                     "factory down%s, change it again, then factory up" % (held.path, ", ".join(moved),
                     " and tmux kill-session -t %s (the monitor, which factory down leaves running)"
                     % held.monitor["tmux_session"] if any(name.startswith("monitor.") for name in moved) else ""))
        else:
            _CONFIG = new
            localtime.use(new.timezone)           # as config() does: for a record written where no config is at hand
    except Exception as problem:                  # a ConfigError names the setting; anything else, its kind
        fault = str(problem) if isinstance(problem, factory_config.ConfigError) else (
            "%s: %s" % (held.path, problem)) if isinstance(problem, Failed) else (
            "%s cannot be taken up (%s)" % (held.path, type(problem).__name__))
    _LOOKED = (look, fault)
    return _CONFIG, fault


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


def session_agent(cfg, cwd=None, env=None):
    """-> (stem, type) of the agent a session is, or (None, None): its project directory, else the working directory,
    against every agent's dir and also_dirs (factory_config.session_agent, the fence's own; the second review of #43)."""
    stem = factory_config.session_agent(cfg, os.environ if env is None else env, cwd=cwd or os.getcwd())
    return (stem, cfg.agents[stem]["type"]) if stem else (None, None)


class AncestryUnknown(Exception):
    """The process's parents cannot be read at all: who runs a command cannot be told, so an owner's command refuses."""


def _is_claude(comm, argv):
    """A Claude Code process: named `claude` (its process name, or its program's or script's file name), or the
    package's script run by node."""
    names = {os.path.basename(comm or "")} | {os.path.basename(a) for a in argv[:2] if a}
    return "claude" in names or any("@anthropic-ai/claude-code" in a for a in argv[:2])


def _of_a_space(argv):
    """Raises AncestryUnknown for the process the kit runs a space's own code under (v2.0.0, part 2, K2: spacecode.py)."""
    if "spacecode.py" in {os.path.basename(a) for a in argv[:3]}:
        raise AncestryUnknown("a space's own code, run by the kit, is among them")


def under_a_space():
    """Whether a space's own code, run by the kit, asks: it says CLAUDECODE, and could stand in any agent's folder."""
    pid, seen, read = os.getpid(), set(), lambda p: _proc_entry(p, "/proc") or _ps_entry(p, "ps")
    while pid > 0 and pid not in seen and len(seen) < 256:
        seen.add(pid)
        entry = read(pid)
        if entry is None:
            return False
        try:
            _of_a_space(entry[2])
        except AncestryUnknown:
            return True
        pid = entry[0]
    return False


def _proc_entry(pid, proc):
    """-> (ppid, comm, argv, uid) from /proc, or None when the process cannot be read."""
    try:
        with open(os.path.join(proc, str(pid), "stat"), encoding="utf-8", errors="replace") as h:
            text = h.read()
        comm = text[text.index("(") + 1:text.rindex(")")]
        ppid = int(text[text.rindex(")") + 2:].split()[1])
        uid = os.stat(os.path.join(proc, str(pid))).st_uid
    except (OSError, ValueError, IndexError):
        return None
    try:
        with open(os.path.join(proc, str(pid), "cmdline"), "rb") as h:
            argv = [a.decode("utf-8", "replace") for a in h.read().split(b"\0") if a]
    except OSError:
        argv = []
    return ppid, comm, argv, uid


def _ps_entry(pid, ps):
    """-> (ppid, comm, argv, uid) from `ps` (macOS, or a system with no /proc), or None."""
    try:
        r = subprocess.run([ps, "-o", "ppid=,uid=,comm=", "-p", str(pid)], capture_output=True, text=True, timeout=5)
        a = subprocess.run([ps, "-o", "args=", "-p", str(pid)], capture_output=True, text=True, timeout=5)
        ppid, uid, comm = r.stdout.strip().split(None, 2)
        return int(ppid), comm, a.stdout.split()[:3], int(uid)          # three: python -I spacecode.py
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def claude_ancestor(pid=None, proc="/proc", uid=None, ps="ps"):
    """-> a line naming the first Claude Code process among pid's parents (this process's when not given), or None.
    One of any OS user counts (the third review of #43, item 3: until then another user's counted only when uid was
    root's; uid is kept for callers and no longer decides). Raises AncestryUnknown when not even pid itself can be read
    (no /proc and no `ps`). A parent that cannot be read ends the walk. The second review of #43."""
    pid = os.getpid() if pid is None else pid
    uid = os.getuid() if uid is None else uid
    read = (lambda p: _proc_entry(p, proc))
    first = read(pid)
    if first is None and ps:
        read = (lambda p: _ps_entry(p, ps))
        first = read(pid)
    if first is None:
        raise AncestryUnknown("no %s, and `ps` %s" % (proc, "did not answer" if ps else "is not used"))
    seen, current = {pid}, first[0]
    while current > 0 and current not in seen and len(seen) < 256:
        seen.add(current)
        entry = read(current)
        if entry is None:
            return None
        ppid, comm, argv, owner = entry
        _of_a_space(argv)
        if _is_claude(comm, argv):
            return "%s, process %d" % (" ".join(argv[:2]) or comm, current)
        current = ppid
    return None


def claude_session(pid=None, proc="/proc", ps="ps", lsof="lsof"):
    """v20.3 (K3): the session a command runs in: (pid, folder) of the nearest Claude Code process among pid's parents,
    its folder the one it runs in (the CLI's own: the Bash tool's `cd` moves its shell, never the CLI), or None when
    no such process is among them. folder None: the process found, its folder unreadable. Raises AncestryUnknown when
    not even pid itself can be read. A parent that cannot be read ends the walk, as claude_ancestor's."""
    pid = os.getpid() if pid is None else pid
    read = (lambda p: _proc_entry(p, proc))
    first = read(pid)
    if first is None and ps:
        read = (lambda p: _ps_entry(p, ps))
        first = read(pid)
    if first is None:
        raise AncestryUnknown("no %s, and `ps` %s" % (proc, "did not answer" if ps else "is not used"))
    seen, current = {pid}, first[0]
    while current > 0 and current not in seen and len(seen) < 256:
        seen.add(current)
        entry = read(current)
        if entry is None:
            return None
        ppid, comm, argv, _ = entry
        _of_a_space(argv)
        if _is_claude(comm, argv):
            return current, _folder(current, proc, lsof)
        current = ppid
    return None


def _folder(pid, proc="/proc", lsof="lsof"):
    """A process's working folder: /proc/<pid>/cwd, else `lsof -a -p <pid> -d cwd -Fn` (macOS). None when unread."""
    try:
        return os.path.realpath(os.readlink(os.path.join(proc, str(pid), "cwd")))
    except OSError:
        pass
    try:
        r = subprocess.run([lsof, "-a", "-p", str(pid), "-d", "cwd", "-Fn"], capture_output=True, text=True, timeout=5)
        for line in r.stdout.splitlines():
            if line.startswith("n/"):
                return os.path.realpath(line[1:])
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def in_repair_tests(proc="/proc", ps="ps"):
    """Whether a repair's tests on this very factory run this (repair.clean_env says so): in this process's environment; or, a
    test having dropped it, one of its parents runs them (repair.testing). Another factory, a test's own throwaway one, is not
    it. A test that leaves its parents too is refused as it is filed (repair.LEAVES)."""
    try:
        config_ = config()
    except factory_config.ConfigError:
        return False                             # no factory's settings here: no command of the factory the repair is of
    if os.environ.get("FACTORY_REPAIR_TESTS") == os.path.realpath(config_.path):
        return True
    import repair
    run = repair.testing(config_)
    seen, pid = {os.getpid()}, os.getppid() if run else 0
    while pid > 0 and pid not in seen and len(seen) < 256:
        if pid in run:
            return True
        seen.add(pid)
        entry = _proc_entry(pid, proc) or _ps_entry(pid, ps)
        if entry is None:                        # another user's, past which none is the kit's (as claude_ancestor's walk ends); with
            return pid == os.getppid() and _proc_entry(os.getpid(), proc) is None and _ps_entry(os.getpid(), ps) is None
        pid = entry[0]                           # nothing readable at all, whether this is one of them cannot be told
    return False


def owner_shell_refusal(find=None):
    """-> why a command with no CLAUDECODE is still not the owner's own shell, or None: a Claude Code process among its
    parents (an agent that dropped the variable), or parents that cannot be read (fails closed). v2.0.0 (part 6, K1): a
    repair's tests, which the kit runs for the millwright, are not the owner either, for the factory the repair is of."""
    if in_repair_tests():
        return "a repair's tests run it"
    try:
        found = (find or claude_ancestor)()
    except AncestryUnknown as unknown:
        return ("this command's parents cannot be read (%s), so whether a Claude Code session runs it cannot be told: it "
                "runs only from the owner's own shell" % unknown)
    if found:
        return ("a Claude Code session (%s) is among this command's callers, with CLAUDECODE gone: it runs only from "
                "the owner's own shell" % found)
    return None


def run_script(script, argv, body, agents_run_it=False, log_args=None):
    """Run body(argv, ctx) with the guards every fleet command shares. Returns the exit code.

    CLAUDECODE set -> refused before anything else, unless agents_run_it: a command an agent runs in its own session
    (`factory order`, `factory window check`), whose agent type the fence decides (v19.1). factory.toml unreadable -> exit 1, nothing done, nothing
    logged (the log's place is in it). The run log is checked writable before any work and appended once at
    the end: ok, refused or error; log_args: what of argv the log keeps (all of it, unless given). CLAUDECODE absent, the caller is the owner only when no Claude Code process is among
    its parents and they can be read (owner_shell_refusal; the second review of #43).
    """
    ctx = Context()
    logged = log_args(argv) if log_args else argv     # the second review of #43: free text summarised, never kept
    if "CLAUDECODE" in os.environ and agents_run_it and under_a_space():
        print("%s: refused: a space's own code, run by the kit, asks: it is nobody in the factory" % script, file=sys.stderr)
        return EXIT_REFUSED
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
                log_append(script, logged, None, "refused: " + reason)
            except (OSError, factory_config.ConfigError):
                pass
            return EXIT_REFUSED
    if "CLAUDECODE" in os.environ and not agents_run_it:
        reason = "CLAUDECODE is set: this runs only from the owner's own shell"
    elif "CLAUDECODE" not in os.environ:
        reason = owner_shell_refusal()        # the second review of #43: the variable dropped is not the owner
    else:
        reason = None
    if reason:
        print("%s: refused: %s" % (script, reason), file=sys.stderr)
        try:
            log_check()
            log_append(script, logged, None, "refused: " + reason)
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
        log_append(script, logged, ctx.commit, status)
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
