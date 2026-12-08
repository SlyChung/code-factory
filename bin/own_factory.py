#!/usr/bin/env python3
"""own_factory.py -- V20, the third and fourth reviews of #48: the `factory` an agent's Bash tool will run. Standard library.

factory-up puts the kit's own bin first on the PATH of the shell it types an agent's start command into. Claude Code
does not run the agent's Bash commands in that shell: it builds a snapshot of a LOGIN shell (which reads ~/.profile,
~/.bash_profile or ~/.bash_login first, ~/.zprofile for zsh) with the rc file sourced (~/.bashrc, ~/.zshrc), so a line
in any of them that prepends another folder holding a `factory` (install.sh's own advice, and Ubuntu's stock ~/.profile,
put ~/.local/bin first) wins again, and a rehearsal's agents run the real factory's checkout. Before an agent starts,
this asks the user's shell, built both ways (the rc file sourced; and a login shell with the rc file sourced, asked even
when there is no rc file), which `factory` it finds with this kit's bin first. Anything but this kit's own file refuses
(fails closed): another file, an alias or function, none, or a shell that ends or hangs before it answers. An
interactive shell is not asked: the tool's shell is not one, so a line behind an rc file's "interactive only" guard is
never reached (the fourth review, 3). The rehearsal's own checklist proves it after the start: its first row reads
which kit each agent's `factory` commands ran (kitseen.py).

  python3 own_factory.py <kit bin>     exit 0: this kit's factory; 1: why not, on stderr
"""
import os
import subprocess
import sys

MARK = "@own-factory@"
ASK = 'printf "\\n%s%%s\\n" "$(command -v factory)"' % MARK
TIMEOUT = 20


def shell_and_rc(env):
    """(the shell the tool's shell is built from, its rc file, its login files): zsh, ~/.zshrc and ~/.zprofile for zsh,
    else bash, ~/.bashrc and ~/.bash_profile, ~/.bash_login or ~/.profile (the first there, as bash reads them)."""
    home = env.get("HOME") or os.path.expanduser("~")
    if os.path.basename(env.get("SHELL") or "") == "zsh":
        return "zsh", os.path.join(home, ".zshrc"), [os.path.join(home, ".zprofile")]
    return "bash", os.path.join(home, ".bashrc"), [os.path.join(home, n) for n in (".bash_profile", ".bash_login",
                                                                                     ".profile")]


def found(kit_bin, env=None, run=subprocess.run):
    """[(how, what `factory` is, or None when the shell gave no answer)], for each way the shell may be built."""
    env = dict(os.environ if env is None else env)
    shell, rc, _ = shell_and_rc(env)
    env["PATH"] = kit_bin + os.pathsep + env.get("PATH", "")
    env.pop("BASH_ENV", None)
    env.pop("ENV", None)
    # aliases expand as an interactive shell's would, so an alias in the rc file is still named (finding 4: the one
    # line an interactive shell alone reaches is the tool's no more, but an alias or function on `factory` is refused)
    source = 'shopt -s expand_aliases 2>/dev/null; [ -f "$1" ] && . "$1" >/dev/null 2>&1 </dev/null; '
    ways = [("a login shell, with %s sourced" % rc, [shell, "-l", "-c", source + ASK, "own", rc])]
    if os.path.isfile(rc):
        ways.insert(0, ("with %s sourced" % rc, [shell, "-c", source + ASK, "own", rc]))
    out = []
    for how, argv in ways:
        try:
            r = run(argv, env=env, cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, text=True, timeout=TIMEOUT)
            said = [line[len(MARK):] for line in (r.stdout or "").splitlines() if line.startswith(MARK)]
            out.append((how, said[-1] if said else None))
        except (OSError, subprocess.SubprocessError):
            out.append((how, None))
    return out


def problem(kit_bin, env=None, run=subprocess.run):
    """None when every way finds this kit's `factory`; else why, naming the files and what to change."""
    mine = os.path.realpath(os.path.join(kit_bin, "factory"))
    _, rc, login = shell_and_rc(dict(os.environ if env is None else env))
    there = [f for f in login if os.path.isfile(f)][:1] or login[-1:]
    for how, got in found(kit_bin, env, run=run):
        files = rc if how.startswith("with ") else "%s or %s" % (there[0], rc)
        if got is None:
            what = "could not tell which `factory` it runs: the shell (%s) ended or took over %d s before it " \
                   "answered" % (how, TIMEOUT)
        elif not got:
            what = "would find no `factory` (%s)" % how
        elif not got.startswith("/"):
            what = "would run %s as `factory` (%s), an alias or function, not this kit's %s" % (got, how, mine)
        elif os.path.realpath(got) != mine:
            what = "would run %s as `factory` (%s), not this kit's %s: a line in %s puts another folder first on " \
                   "the PATH" % (os.path.realpath(got), how, mine, files)
        else:
            continue
        return ("an agent's Bash tool %s. Claude Code builds that tool's shell as a login shell (reading %s) with %s "
                "sourced, after the PATH this kit sets. Make the line add its folder only when the PATH lacks it, or "
                "add it at the end, or take the other `factory` off the PATH while this factory runs. To see what an "
                "agent will run: PATH=%s:$PATH %s -l -c '. %s; command -v factory'" % (
                    what, " or ".join(login), rc, kit_bin, shell_and_rc(dict(os.environ if env is None else env))[0],
                    rc))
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
