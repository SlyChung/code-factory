#!/usr/bin/env python3
"""
check_statusline.py -- the usage check session's status line (v21.6, K1; bin/usagecheck.py).

It hands the CLI's document to statusline_meter.py, which writes the meter as it does for every agent, then keeps what
the check needs to know of its own session in <meter's folder>/check/last.json: which session, the time that session has
spent waiting for the API (`cost.total_api_duration_ms`: it moves only with a response, and is 0 in a new session), the
week's figure and the last response's tokens (code.claude.com/docs/en/statusline). The meter first, so a reader that
sees the answer here finds it in the meter too. Never exits non-zero, never prints a traceback: a status line that fails
must not disturb its session.

Usage: check_statusline.py --config FACTORY_TOML
"""
import io
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

TOKENS = (("input", "input_tokens"), ("output", "output_tokens"), ("cache_read", "cache_read_input_tokens"),
          ("cache_write", "cache_creation_input_tokens"))


def table(value):
    return value if isinstance(value, dict) else {}


def answer_of(document, now):
    """What the check reads of one status line document. tokens is None until the session's first response."""
    document = table(document)
    usage = table(document.get("context_window")).get("current_usage")
    week = table(table(document.get("rate_limits")).get("seven_day"))
    api = table(document.get("cost")).get("total_api_duration_ms")
    return {"t": now, "session": document.get("session_id"), "api_ms": api if isinstance(api, (int, float)) else 0,
            "model": table(document.get("model")).get("id"),
            "used": week.get("used_percentage"), "resets_at": week.get("resets_at"),
            "tokens": {k: int(usage.get(name) or 0) for k, name in TOKENS} if isinstance(usage, dict) else None}


def main():
    try:
        import factory_config
        import statusline_meter
        text = sys.stdin.read()
        sys.stdin = io.StringIO(text)
        statusline_meter.main()
        argv = sys.argv[1:]
        config = factory_config.load(argv[1] if argv[:1] == ["--config"] and len(argv) == 2 else None)
        path = os.path.join(os.path.dirname(config.at_root(config.gate["meter_file"])), "check", "last.json")
        with open(path + ".tmp", "w", encoding="utf-8") as h:
            json.dump(answer_of(json.loads(text), time.time()), h)
        os.replace(path + ".tmp", path)
    except BaseException:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
