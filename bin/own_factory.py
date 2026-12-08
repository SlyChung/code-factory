#!/usr/bin/env python3
"""own_factory.py -- V20, the third review of #48 (1): the `factory` an agent's Bash tool will run. Standard library.

factory-up puts the kit's own bin first on the PATH of the shell it types an agent's start command into. Claude Code
does not run the agent's Bash commands in that shell: it rebuilds one from the user's rc file (~/.bashrc, ~/.zshrc for
zsh), so a line there that prepends another folder holding a `factory` (install.sh's own advice puts ~/.local/bin
first) wins again, and a rehearsal's agents run the real factory's checkout. Before an agent starts, this asks the
user's shell, built both ways the tool's shell may be (the rc file sourced, and the shell run interactive, which reads
it itself), which `factory` it finds with this kit's bin first. Anything but this kit's own file refuses (fails
closed): another file, an alias or function, none, or a shell that ends or hangs before it answers.

  python3 own_factory.py <kit bin>     exit 0: this kit's factory; 1: why not, on stderr
"""
import os
import subprocess
import sys

MARK = "@own-factory@"
ASK = 'printf "\\n%s%%s\\n" "$(command -v factory)"' % MARK
TIMEOUT = 20


def shell_and_rc(env):
    """(the shell the tool's shell is built from, its rc file): zsh and ~/.zshrc for zsh, else bash and ~/.bashrc."""
    home = env.get("HOME") or os.path.expanduser("~")
    if os.path.basename(env.get("SHELL") or "") == "zsh":
        return "zsh", os.path.join(home, ".zshrc")
    return "bash", os.path.join(home, ".bashrc")


def found(kit_bin, env=None, run=subprocess.run):
    """[(how, what `factory` is, or None when the shell gave no answer)], for each way the shell may be built."""
    env = dict(os.environ if env is None else env)
    shell, rc = shell_and_rc(env)
    if not os.path.isfile(rc):
        return []
    env["PATH"] = kit_bin + os.pathsep + env.get("PATH", "")
    env.pop("BASH_ENV", None)
    env.pop("ENV", None)
    out = []
    for how, argv in (("with %s sourced" % rc, [shell, "-c", '. "$1" >/dev/null 2>&1 </dev/null; ' + ASK, "own", rc]),
                      ("interactive, reading %s" % rc, [shell, "-i", "-c", ASK])):
        try:
            r = run(argv, env=env, cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, text=True, timeout=TIMEOUT)
            said = [line[len(MARK):] for line in (r.stdout or "").splitlines() if line.startswith(MARK)]
            out.append((how, said[-1] if said else None))
        except (OSError, subprocess.SubprocessError):
            out.append((how, None))
    return out


def problem(kit_bin, env=None, run=subprocess.run):
    """None when every way finds this kit's `factory`; else why, naming the rc file and what to change."""
    mine = os.path.realpath(os.path.join(kit_bin, "factory"))
    _, rc = shell_and_rc(dict(os.environ if env is None else env))
    for how, got in found(kit_bin, env, run=run):
        if got is None:
            what = "could not tell which `factory` it runs: the shell (%s) ended or took over %d s before it " \
                   "answered" % (how, TIMEOUT)
        elif not got:
            what = "would find no `factory` (%s)" % how
        elif not got.startswith("/"):
            what = "would run %s as `factory` (%s), an alias or function, not this kit's %s" % (got, how, mine)
        elif os.path.realpath(got) != mine:
            what = "would run %s as `factory` (%s), not this kit's %s: a line in %s puts another folder first on " \
                   "the PATH" % (os.path.realpath(got), how, mine, rc)
        else:
            continue
        return ("an agent's Bash tool %s. Claude Code builds that tool's shell from %s, after the PATH this kit sets. "
                "Make the line add its folder only when the PATH lacks it, or add it at the end, or take the other "
                "`factory` off the PATH while this factory runs" % (what, rc))
    return None


def main(argv):
    if len(argv) != 1:
        print("usage: own_factory.py <kit bin>", file=sys.stderr)
        return 2
    why = problem(argv[0])
    if why:
        print(why, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
