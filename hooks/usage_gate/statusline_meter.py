#!/usr/bin/env python3
"""
statusline_meter.py -- the usage meter's writer. Installed as the `statusLine` command of every fenced agent.

Claude Code pipes the statusline a JSON document on stdin. rate_limits.seven_day and .five_hour, each with
used_percentage (0-100) and resets_at (epoch seconds), are present for Pro, Max and Ultra after a session's first API
response, each independently (code.claude.com/docs/en/statusline.md). v19.6 (K1): every window is stored; a window
that does not read (a null field, a resets_at that is not a number) is dropped alone; the seven-day one too (V20, the
second review of #49), printed "week ??", the stored week kept until its reset.
This script stores them, with the time they were observed, in the factory's gate.meter_file, and prints a
short status line. It writes only when both fields are present and valid, writes atomically, and never exits
non-zero or prints a traceback: a statusline that fails must not disturb the session it sits in.

v21.3: Claude Code draws a status line again and again with the limits the session last received, so a drawing is not a
reading. Each agent's own figures are kept in readings.json beside the meter with the time of its session's last
response (readings.py), and the meter takes the later response. The agent is named by launcher.agent_env_var, which
factory-up sets, else by its session. Both files are written under one lock, so two sessions never undo each other.

v21.4 (K2): what each status line brought and whether it was taken is in meter-writes.jsonl beside them (writes.py), and
the meter's `stale` names the agents whose last response is older than its reading.

Usage: statusline_meter.py [--config FACTORY_TOML]. FACTORY_METER_FILE overrides the target (tests only). Without
--config the factory.toml is found as factory_config finds it.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))


def store(path, document, name, windows, hold, drawn_at, timezone=None):
    """This drawing's reading into readings.json and, when it has figures, into the meter, under the lock. The clock is
    read again once the lock is held: one that waited would else read what was written meanwhile as ahead of it. Its
    response is still dated by when it was drawn."""
    import localtime
    import readings
    import usage_gate
    import writes
    with readings.hold(path) as held:
        if not held:
            return                       # another session is writing: the next drawing brings the same reading
        now = time.time()
        for w in windows.values():
            w["observed_at"] = now
        try:
            with open(path, encoding="utf-8") as h:
                existing = usage_gate.parse_meter(h.read())
        except (OSError, ValueError):
            existing = None
        kept = readings.read(path)
        named = name[:readings.NAME_CHARS] if isinstance(name, str) and name else None
        if named:
            before = readings.last_of(kept, named, document)
            mine = readings.note(kept, named, document, windows, now, min(drawn_at, now))
            if mine is None:
                return                   # a later drawing of this session was written first
            for w in windows.values():
                w["agent"] = named
                if mine["responded_at"] is not None:
                    w["responded_at"] = mine["responded_at"]
                    if name == readings.CHECK:       # v21.6: drawn whatever the agents' lines do: as old as its response
                        w["observed_at"] = mine["responded_at"]
                elif mine["api_ms"] is not None:
                    w["unproven"] = True
            stored = (existing or {}).get("limits") or {}
            new, refused = writes.lines(named, before, stored, windows, now, hold, timezone)
            readings.stamp(kept, named, refused, timezone)
            readings.write(path, kept)
            writes.append(path, new, now)
        if not windows:
            return
        incoming = usage_gate.parse_meter(json.dumps({"limits": windows}))
        out = usage_gate.merge(existing, incoming, now, hold)
        out["limits"] = {k: localtime.beside(w, "observed_at", timezone) for k, w in out["limits"].items()}
        if usage_gate.WEEK in out["limits"]:
            out.update(out["limits"][usage_gate.WEEK], stale=writes.stale(kept, out["limits"]))
        usage_gate.write_meter(path, out)


def main():
    try:
        import readings
        import usage_gate
        document = json.load(sys.stdin)
        limits = (document.get("rate_limits") or {}) if isinstance(document, dict) else {}
        limits = limits if isinstance(limits, dict) else {}
        seven = limits.get("seven_day")
        now = time.time()
        windows = {}                     # v19.6 (K1): every window with a reading; another shape (spend_limit) skipped
        bad_week = False
        for name, w in limits.items():
            if isinstance(w, dict) and ("used_percentage" in w and "resets_at" in w or name == "seven_day"):
                window = {"used_percentage": w.get("used_percentage"), "resets_at": w.get("resets_at"), "observed_at": now}
                try:                     # the first review of #49 (gate 6): each window alone; a bad one is dropped,
                    usage_gate._window(window)          # the second (gate 3): the week's too, and the rest still
                except (ValueError, TypeError):         # written (the merge keeps the stored week until its reset)
                    bad_week = bad_week or name == "seven_day"
                    continue
                windows[name] = window
        path = os.environ.get("FACTORY_METER_FILE")
        hold, agent_var, timezone = usage_gate.HOLD_SECONDS, "FACTORY_AGENT", None
        if not path:
            import factory_config
            argv = sys.argv[1:]
            config = factory_config.load(argv[1] if argv[:1] == ["--config"] and len(argv) == 2 else None)
            path = config.at_root(config.gate["meter_file"])
            hold, agent_var = config.gate["hold_seconds"], config.launcher["agent_env_var"]
            timezone = config.timezone
        name = os.environ.get(agent_var) or (document.get("session_id") if isinstance(document, dict) else None)
        if windows or (isinstance(name, str) and readings.api_ms(document) is not None):
            store(path, document, name, windows, hold, now, timezone)
        if not windows:
            print("week ??" if bad_week else "week --")
            return
        if bad_week:
            print("week ??")
        else:
            print("week %d%%" % int(windows["seven_day"]["used_percentage"]) if isinstance(seven, dict) else "week --")
    except BaseException:
        print("week ??")


if __name__ == "__main__":
    main()
    sys.exit(0)
