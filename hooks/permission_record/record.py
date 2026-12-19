#!/usr/bin/env python3
"""record.py -- v18.5 (K4): a refused or waiting session is on Health at once. Standard library only.

Every type's settings (agents/<type>/settings.template.json) run `record.py --config <factory.toml> <stem>` on four of
the CLI's hook events (code.claude.com/docs/en/hooks, read 2026-11-25):

- PermissionDenied: "when auto mode denies a tool call". Not when a person denies a dialog, a PreToolUse hook blocks
  or a deny rule matches: those are the fence's and the settings', and say so themselves. One line appended to
  <tools_dir>/watch/permission-refusals.jsonl: {t, agent, tool}. The tool's name only, never its input (no path, no
  command, no content), never the classifier's reason, never an id.
- Notification, notification_type "permission_prompt": sent once the prompt has waited about six seconds. The agent's
  entry in <tools_dir>/watch/at-prompt.json is set to the time, if it has none.
- PostToolUse and Stop: the session moved on (a tool ran; the turn ended), so the prompt was answered. SessionStart
  (any source) and SessionEnd: the session that waited is gone or begins again (the review of #39). The agent's
  entry is removed.

The documentation does not say whether either event fires for a session nobody is attached to (a `-p` run, or a tmux
session with no client); it says the same events fire wherever Claude Code runs.

The third review of #45 (4): a tool call (PostToolUse) and a permission prompt stamp `<drain.state_dir>/<stem>.turn-worked`,
beside the Stop hook's `.turn-ended`; SessionStart and SessionEnd take it away. v20.3 (K1): SessionStart also stamps
`<drain.state_dir>/<stem>.session-started`, the kit's evidence that `/clear` began a new session (bin/typist.py). The millwright has no monitor lane, and
its pane prints without a turn (a redraw when someone attaches): the loop calls a print after the turn ended no turn
unless work was stamped since (theloop.pane_lanes).

It never asks for a retry: nothing on stdout, and never exit 2. It only records, so it does not fail closed. v20.6: it
never fails in silence either. Every type's settings run it under the factory's own interpreter (`{{python}}`,
ops.system_python); run under an agent's activated environment (Python 3.10, no tomllib) it could not load the factory's
settings, exited 0 and wrote no `.session-started` stamp, so the kit never saw a new session after /clear and typed no
start line. Now anything that stops it (an import, the settings, a record it cannot write) is one line on stderr naming
the problem and the interpreter, and exit 1: the CLI shows a hook's non-blocking error and the turn goes on. A payload
that is not a JSON object, an event it does not record or an agent the factory does not have is not a failure: exit 0.
Both files are the owner's: the read hook refuses them to every agent (OWNER_FILE).
"""
import fcntl
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REFUSALS = os.path.join("watch", "permission-refusals.jsonl")
PROMPTS = os.path.join("watch", "at-prompt.json")
MOVED_ON = ("PostToolUse", "Stop", "SessionStart", "SessionEnd")     # the review of #39: a start or an end, too


def update_prompts(path, change):
    """Read, change and write at-prompt.json under its lock: several sessions' hooks may run at once."""
    if not os.path.exists(path) and change is None:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            with open(path, encoding="utf-8") as handle:
                now = json.load(handle)
            if not isinstance(now, dict):
                now = {}
        except (OSError, ValueError):
            now = {}
        after = change(dict(now))
        if after == now:
            return
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(after, handle, sort_keys=True)
        os.replace(tmp, path)


def stamp_work(config, stem, event):
    """The third review of #45 (4): a tool ran or a prompt waits: the turn has worked; a session begins or ends: no
    work yet. Never lets a failure reach the records below it: it is returned, and reported once they are written
    (v20.6). -> None, or the exception."""
    if event not in ("PostToolUse", "Notification", "SessionStart", "SessionEnd") or not stem.replace("-", "").replace(
            "_", "").isalnum():
        return
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "drain_inbox"))
        import drain_settings
        where = drain_settings.state_dir(config.drain["state_dir"])
        stamp = os.path.join(where, stem + ".turn-worked")
        if event in ("SessionStart", "SessionEnd"):
            if os.path.exists(stamp):
                os.remove(stamp)
            if event == "SessionStart":           # v20.3 (K1): the kit's evidence of a new session after /clear
                os.makedirs(where, exist_ok=True)
                started = os.path.join(where, stem + ".session-started")
                with open(started, "a"):
                    pass
                os.utime(started, None)
            return
        os.makedirs(where, exist_ok=True)
        with open(stamp, "a"):
            pass
        os.utime(stamp, None)
    except Exception as problem:
        return problem
    return None


def main(argv, stdin_text):
    args = list(argv)
    if len(args) != 3 or args[0] != "--config":
        return
    path, stem = args[1], args[2]
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return                                   # not the CLI's payload: nothing to record
    if not isinstance(payload, dict):
        return
    event = payload.get("hook_event_name")
    if event == "Notification" and payload.get("notification_type") != "permission_prompt":
        return
    if event not in ("PermissionDenied", "Notification") + MOVED_ON:
        return
    sys.path.insert(0, os.path.dirname(HERE))
    import factory_config
    config = factory_config.load(path)
    if stem not in config.agents:
        return
    tools = config.at_root(config.layout["tools_dir"])
    now = round(time.time(), 3)
    problem = stamp_work(config, stem, event)
    if event == "PermissionDenied":
        tool = payload.get("tool_name")
        out = os.path.join(tools, REFUSALS)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"t": now, "agent": stem, "tool": tool if isinstance(tool, str) else None},
                                    sort_keys=True) + "\n")
    elif event == "Notification":
        update_prompts(os.path.join(tools, PROMPTS), lambda d: d if stem in d else dict(d, **{stem: now}))
    else:
        prompts = os.path.join(tools, PROMPTS)
        if os.path.exists(prompts):          # the common case, every tool call: nothing waits, nothing to change
            update_prompts(prompts, lambda d: {k: v for k, v in d.items() if k != stem})
    if problem is not None:
        raise problem


def say(problem):
    """v20.6: the one line a failure leaves on stderr: what stopped it, and under which Python."""
    return ("record.py: the factory's hook did not record (%s: %s) under Python %s (%s); the kit needs 3.11+, "
            "ops.system_python, as every type's settings name it. The kit's stamps for this session are not written."
            % (type(problem).__name__, str(problem)[:200], ".".join(map(str, sys.version_info[:3])), sys.executable))


if __name__ == "__main__":
    try:
        main(sys.argv[1:], sys.stdin.read())
    except Exception as failure:   # it only records, so never exit 2; but never in silence (v20.6): exit 1, said
        try:
            sys.stderr.write(say(failure) + "\n")
        except Exception:
            pass
        sys.exit(1)
    except BaseException:          # an interrupt: nothing that goes wrong here may touch the session
        pass
    sys.exit(0)
