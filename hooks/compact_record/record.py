#!/usr/bin/env python3
"""record.py -- v17.9 (K1): every compaction is counted. Standard library only.

A PostCompact hook in every type's settings (agents/<type>/settings.template.json) runs
`record.py --config <factory.toml> <stem>`. Claude Code runs a PostCompact hook after a compaction, for `manual`
(/compact) and `auto` (the compaction window, and idle compaction); it cannot block one (code.claude.com/docs/en/hooks,
PostCompact). This hook only measures: it appends one line to <tools_dir>/watch/compactions.jsonl, beside the fresh
pass's record, holding the time, the agent, its type, the trigger, and three counts taken then: the letters that ask
waiting in the agent's mailbox, the notices waiting there (counted apart: #30's follow-up 1), and the run requests it
filed that are running. Never a path, an id or any text: the payload's
summary, transcript and directories are not read past `trigger`. Nothing on stdout. It is not enforcement, so it does
not fail closed (never exit 2). v20.6: run under the factory's own interpreter (`{{python}}`); anything that stops it (an
import, the settings, a record it cannot write) is one line on stderr naming it and the interpreter, and exit 1, never
silence. A payload it cannot read or an agent the factory does not have records nothing: exit 0.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TRIGGERS = ("manual", "auto")
RECORD = os.path.join("watch", "compactions.jsonl")


def inbox(config, stem):
    """-> (letters that ask, notices) waiting in the agent's mailbox. #30's follow-up 1: since v17.8 a notice waits
    unpoked, so it is counted apart (bin/mailclosed.py is_notice, as fleetfresh.notice does) and only the letters that
    ask make a compaction "mid-job". A letter with no `Asking for:` line counts as asking."""
    folder = os.path.join(config.correspondence, config.mailbox(stem))
    try:
        names = [n for n in os.listdir(folder) if n.endswith(".md") and os.path.isfile(os.path.join(folder, n))]
    except OSError:
        return 0, 0
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "bin"))
    import mailclosed
    notices = sum(1 for n in names if mailclosed.is_notice(mailclosed.head(os.path.join(folder, n)).get("asking for")))
    return len(names) - notices, notices


def running(config, stem):
    """The run requests the agent filed that are running now (<runs>/running/, its `from:` line)."""
    folder = os.path.join(config.correspondence, config.layout["runs"], "running")
    n = 0
    try:
        names = os.listdir(folder)
    except OSError:
        return 0
    for name in names:
        if not name.endswith(".md"):
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as handle:
                head = handle.read(4096)
        except OSError:
            continue
        if any(l.strip().lower().startswith("from:") and l.split(":", 1)[1].strip() == stem for l in head.splitlines()):
            n += 1
    return n


def main(argv, stdin_text):
    args = list(argv)
    if len(args) != 3 or args[0] != "--config":
        return
    path, stem = args[1], args[2]
    try:
        payload = json.loads(stdin_text)
    except ValueError:
        return
    trigger = payload.get("trigger") if isinstance(payload, dict) else None
    if trigger not in TRIGGERS:
        return
    sys.path.insert(0, os.path.dirname(HERE))
    import factory_config
    config = factory_config.load(path)
    agent = config.agents.get(stem)
    if agent is None:
        return
    asking, notices = inbox(config, stem)
    entry = {"t": round(time.time(), 3), "agent": stem, "type": agent["type"], "trigger": trigger,
             "inbox": asking, "notices": notices, "running": running(config, stem)}
    out = config.at_root(os.path.join(config.layout["tools_dir"], RECORD))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")


if __name__ == "__main__":
    try:
        main(sys.argv[1:], sys.stdin.read())
    except Exception as failure:   # it only measures, so never exit 2; but never in silence (v20.6)
        try:
            sys.stderr.write("compact_record: the compaction was not counted (%s: %s) under Python %s (%s); the kit "
                             "needs 3.11+, ops.system_python, as every type's settings name it.\n"
                             % (type(failure).__name__, str(failure)[:200], ".".join(map(str, sys.version_info[:3])),
                                sys.executable))
        except Exception:
            pass
        sys.exit(1)
    except BaseException:          # an interrupt: nothing that goes wrong here may touch the session
        pass
    sys.exit(0)
