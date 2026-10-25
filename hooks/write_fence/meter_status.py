#!/usr/bin/env python3
"""
meter_status.py -- read-only: what the usage gate sees right now (WO-30). Writes nothing.

Prints one line, `<STATE> ...`, and exits 0 when routing may continue, 3 when the orchestrator should hold new
orders (reading at or above threshold minus 5 with the window not yet reset, or a meter that cannot be read),
which is the line the orchestrator keeps. STATE is ok, gated, missing or malformed (the fence's own states).

Usage: meter_status.py [--root ELIOT_DIR] [--now EPOCH]
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import usage_gate  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--root", default=os.path.dirname(os.path.dirname(HERE)))
    parser.add_argument("--now", type=float)
    args = parser.parse_args(argv)
    meter = os.path.join(args.root, "_tools", "write_fence", "usage", "meter.json")
    threshold = os.path.join(args.root, "_tools", "write_fence", "usage", "threshold")
    info = usage_gate.state(meter, threshold, args.now)
    hold = usage_gate.stop_routing(info, args.now)
    if info["used"] is None:
        print("%s %s" % (info["state"].upper(), info["detail"]))
    else:
        print("%s used=%d%% threshold=%d%% resets_at=%d observed_at=%d routing=%s" % (
            info["state"].upper(), info["used"], info["threshold"], info["resets_at"], info["observed_at"], "HOLD" if hold else "go"))
    return 3 if hold else 0


if __name__ == "__main__":
    sys.exit(main())
