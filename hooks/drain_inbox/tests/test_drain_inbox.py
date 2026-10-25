#!/usr/bin/env python3
"""WO-31 tests: the mail hook stands down while the usage gate is shut. Standard library only.

Usage: test_drain_inbox.py [ELIOT_ROOT]
  No argument: tests the staged hook and gate modules beside this file's parent (work/usage-gate/).
  With an ELIOT_ROOT: tests that tree's installed _tools/drain-inbox.sh and _tools/write_fence/ modules instead.
Every case builds a throwaway root, so nothing real is read or written. The clock is fixed (ELIOT_GATE_NOW).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STAGED = os.path.dirname(HERE)
if len(sys.argv) > 1:
    HOOK = os.path.join(sys.argv[1], "_tools", "drain-inbox.sh")
    MODULES = os.path.join(sys.argv[1], "_tools", "write_fence")
else:
    HOOK = os.path.join(STAGED, "drain-inbox.sh")
    MODULES = STAGED
NOW = 1_800_000_000
FUT = NOW + 86400
results, failures = 0, []
SB = tempfile.mkdtemp(prefix="drain_gate_")


def root_with(meter, threshold=None, modules=True, mail=True):
    root = tempfile.mkdtemp(dir=SB)
    os.makedirs(os.path.join(root, "correspondence", "graph", "handled"))
    os.makedirs(os.path.join(root, "correspondence", "everybody"))
    if mail:
        with open(os.path.join(root, "correspondence", "graph", "2026-10-05-x-hello.md"), "w") as h:
            h.write("**From:** x\n**To:** graph\n**Subject:** hello\n")
    fence = os.path.join(root, "_tools", "write_fence")
    os.makedirs(os.path.join(fence, "usage"))
    if modules:
        for name in ("usage_gate.py", "meter_status.py"):
            shutil.copy(os.path.join(MODULES, name), fence)
    for name, value in (("meter.json", meter), ("threshold", threshold)):
        if value is not None:
            with open(os.path.join(fence, "usage", name), "w") as h:
                h.write(value if isinstance(value, str) else json.dumps(value))
    return root


def reading(used, resets=FUT, observed=NOW - 30):
    return {"used_percentage": used, "resets_at": resets, "observed_at": observed}


def run(root, session="s1", now=NOW):
    # the hook's ledger lives in the state dir: one per root, so a case's earlier runs count and no other case's do
    env = dict(os.environ, ELIOT_ROOT=root, XDG_STATE_HOME=os.path.join(root, "state"), HOME=SB)
    env.pop("ELIOT_GATE_NOW", None)
    if now is not None:
        env["ELIOT_GATE_NOW"] = str(now)
    r = subprocess.run(["bash", HOOK, "graph"], input=json.dumps({"session_id": session}), capture_output=True, text=True, env=env, timeout=60)
    return r.returncode, r.stderr


def check(name, ok, detail=""):
    global results
    results += 1
    if not ok:
        failures.append(name + (" :: " + detail.strip().replace("\n", " | ")[:240] if detail else ""))


def main():
    # gated, mail waiting: the turn ends, with the one line, and the mail is NOT recorded as seen
    root = root_with(reading(95))
    code, err = run(root)
    check("gated with mail waiting: the turn ends (exit 0)", code == 0, err)
    check("gated: one line, naming the percentage", err.strip() == "Fleet stopped at 95%: mail held until it resumes.", err)
    check("gated: nothing surfaced", "UNREAD" not in err)
    code, err = run(root, now=NOW)
    check("gated again in the same session: still held, no ledger growth", code == 0 and "UNREAD" not in err, err)
    # the gate opens in the same session (a fresh reading below the threshold): the held mail surfaces, so it was not marked seen
    with open(os.path.join(root, "_tools", "write_fence", "usage", "meter.json"), "w") as h:
        json.dump(reading(40, observed=NOW), h)
    code, err = run(root)
    check("gate opens: the held mail now surfaces (exit 2)", code == 2 and "UNREAD CORRESPONDENCE" in err and "hello" in err, err)

    # exact boundary and the clock
    code, err = run(root_with(reading(87)))
    check("at the threshold stands down", code == 0 and "Fleet stopped at 87%" in err, err)
    code, err = run(root_with(reading(86.9)))
    check("just below the threshold: held as now (exit 2)", code == 2 and "UNREAD" in err, err)
    code, err = run(root_with(reading(95, resets=NOW)))
    check("window reset exactly now: held as now", code == 2, err)
    code, err = run(root_with(reading(95, resets=NOW + 1)))
    check("one second before the reset: stands down", code == 0, err)
    code, err = run(root_with(reading(95, observed=NOW - 3 * 86400)))
    check("a stale reading at the threshold still stands down", code == 0 and "Fleet stopped at 95%" in err, err)
    code, err = run(root_with(reading(50, observed=NOW - 3 * 86400)))
    check("a stale reading below the threshold: held as now", code == 2, err)

    # owner's threshold file
    code, err = run(root_with(reading(60), threshold="50\n"))
    check("a lower threshold file stands down at 60", code == 0 and "Fleet stopped at 60%" in err, err)
    code, err = run(root_with(reading(95), threshold="97"))
    check("a higher threshold file: held as now at 95", code == 2, err)

    # fail-closed cases: NOT a stand-down; the hook holds mail exactly as before
    code, err = run(root_with(None))
    check("meter missing: mail held as now (exit 2)", code == 2 and "UNREAD CORRESPONDENCE" in err, err)
    for label, bad in (("garbage", "\x00nope{"), ("empty", ""), ("array", "[]"), ("text used", reading("5")), ("over 100", reading(150))):
        code, err = run(root_with(bad))
        check("meter malformed (%s): mail held as now" % label, code == 2 and "UNREAD CORRESPONDENCE" in err, err)
    code, err = run(root_with(reading(95), modules=False))
    check("no meter_status.py installed: mail held as now", code == 2 and "UNREAD CORRESPONDENCE" in err, err)

    # nothing to say when there is no mail, gated or not
    code, err = run(root_with(reading(95), mail=False))
    check("gated, no mail: exit 0", code == 0, err)
    code, err = run(root_with(reading(10), mail=False))
    check("open, no mail: exit 0 and silent", code == 0 and err.strip() == "", err)

    # behaviour with the gate open is the old behaviour
    code, err = run(root_with(reading(10)))
    check("open with mail: blocks the stop and quotes the headers", code == 2 and "== Mail addressed to you (1) ==" in err and "**Subject:** hello" in err, err)
    r10 = root_with(reading(10))
    code, err = run(r10)
    code2, err2 = run(r10)
    check("open: a second pass in the same session does not re-surface", code == 2 and code2 == 0 and "UNREAD" not in err2, err2)

    shutil.rmtree(SB, ignore_errors=True)
    print("drain-inbox gate tests: %d checks, %d failed" % (results, len(failures)))
    for f in failures:
        print("FAIL:", f)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
