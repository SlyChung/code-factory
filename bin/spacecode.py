#!/usr/bin/env python3
"""Runs a command that may run a space's own code (a suite, a library's build) for the kit, with nobody's rights in the factory.

    spacecode.py <command> [arguments]

The kit starts it outside every session, where a `factory` command takes its caller for the owner. This process stays among the
command's parents, and fleetlib reads it there: who asks cannot be told, so what is the owner's or an agent's is refused.
"""
import os
import subprocess
import sys


def main(argv):
    env = {k: v for k, v in os.environ.items() if not k.startswith("FACTORY_")}
    try:
        code = subprocess.call(argv, env=dict(env, CLAUDECODE="1"))
    except OSError as problem:
        print("spacecode: %s" % problem, file=sys.stderr)
        return 127
    return code if code >= 0 else 128 - code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
