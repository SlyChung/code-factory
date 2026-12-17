#!/usr/bin/env python3
"""v20.3 (K3): the tests' way of running a command in an agent's session. The board knows its caller by the Claude Code
process among the command's parents and that process's own folder, never by where the shell stands or a variable; so a
test runs an agent's command under fakecli/claude, started in the agent's folder.

    session.command(cmd, folder, cd=None) -> the argv that runs cmd in a session started in folder (cd: where its
                                              shell stands, as after a `cd` in the Bash tool)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.path.join(HERE, "fakecli", "claude")


def command(cmd, folder=None, cd=None):
    """Run under the stand-in session; the caller's subprocess call sets cwd=folder (the session's folder)."""
    return [sys.executable, CLI] + (["--cd", cd] if cd else []) + ["--"] + list(cmd)
