#!/usr/bin/env python3
"""
statusline_meter.py -- the usage meter's writer (WO-30). Installed as the `statusLine` command of every fenced agent.

Claude Code pipes the statusline a JSON document on stdin. rate_limits.seven_day.used_percentage (0-100) and
.resets_at (epoch seconds) are present for Pro and Max after a session's first API response, and nowhere else.
This script stores them, with the time they were observed, in usage/meter.json beside the hook, and prints a
short status line. It writes only when both fields are present and valid, writes atomically, and never exits
non-zero or prints a traceback: a statusline that fails must not disturb the session it sits in.

ELIOT_METER_FILE overrides the target (tests only).
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    try:
        import usage_gate
        document = json.load(sys.stdin)
        seven = (document.get("rate_limits") or {}).get("seven_day") if isinstance(document, dict) else None
        if not isinstance(seven, dict):
            print("week --")
            return
        now = time.time()
        incoming = usage_gate.parse_meter(json.dumps({"used_percentage": seven.get("used_percentage"),
                                                      "resets_at": seven.get("resets_at"), "observed_at": now}))
        path = os.environ.get("ELIOT_METER_FILE") or os.path.join(HERE, "usage", "meter.json")
        try:
            with open(path, encoding="utf-8") as h:
                existing = usage_gate.parse_meter(h.read())
        except (OSError, ValueError):
            existing = None
        usage_gate.write_meter(path, usage_gate.merge(existing, incoming, now))
        print("week %d%%" % int(incoming["used_percentage"]))
    except BaseException:
        print("week ??")


if __name__ == "__main__":
    main()
    sys.exit(0)
