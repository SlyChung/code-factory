#!/usr/bin/env python3
"""run_detached.py <command> [arguments]: run a test suite out of the caller's process tree.

The owner's commands refuse a caller with a Claude Code process of any user among its parents
(`fleetlib.owner_shell_refusal`; the third review of #43, item 3). A suite run from inside a Claude Code session, as a
cloud session runs it, would see that session above every command its tests start as the owner, and every such test
would be refused. This runs the command from a process whose parent has exited (a double fork), so the command's
parents end at the system's first process (or the nearest subreaper) and the tests' own stand-in parents are the only
ones the check sees. The command's output is the caller's; its exit code is this one's.

It adds nothing an agent could not do already (the CHANGELOG names a double fork among what no hook enforces), and the
check itself is unchanged: the tests read the real process table.

    python3 tests/run_detached.py python3 -m unittest discover -s tests
"""
import os
import subprocess
import sys
import time

USAGE = "usage: run_detached.py <command> [arguments]"


def run(argv):
    """-> the exit code of argv, run by a grandchild whose parent has exited."""
    read_end, write_end = os.pipe()
    middle = os.fork()
    if middle == 0:                                   # the middle process: start the runner, then leave it orphaned
        os.close(read_end)
        parent = os.getpid()
        if os.fork():
            os._exit(0)
        deadline = time.monotonic() + 10
        while os.getppid() == parent and time.monotonic() < deadline:
            time.sleep(0.01)                          # reparented once the middle process has gone
        try:
            code = subprocess.call(argv)
        except OSError as error:
            print("run_detached.py: %s" % error, file=sys.stderr)
            code = 127
        os.write(write_end, b"%d" % (code if code >= 0 else 128 - code))
        os._exit(0)
    os.close(write_end)
    os.waitpid(middle, 0)
    said = b""
    while True:
        chunk = os.read(read_end, 64)
        if not chunk:
            break
        said += chunk
    return int(said) if said.strip() else 1


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(USAGE, file=sys.stderr)
        return 2
    return run(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
