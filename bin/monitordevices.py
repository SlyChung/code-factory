"""monitordevices.py -- `factory monitor devices [--revoke <name|id|all>]` (v16.4): the monitor's remembered devices;
`factory monitor front-door` (v21.1, K1): the front door's secret.
v21.2: `factory monitor restart`, the collector's session ended and started again (bin/monitorwatch.py's restart, as
the watcher restarts it); v20.6's and v21's upgrade notes named it before it existed.

The list is the one Health shows: each device's name, when it was made, when it was last seen and when it expires
("never" for none); never a hash. --revoke edits <tools_dir>/monitor/devices.json, so it works with the monitor stopped
and reaches a running one on its next request: the way back if a phone is lost. Exit 0, or 2 for a device that is not
there or a wrong usage. Standard library only.

`factory monitor front-door` makes the secret the owner's sign-in proxy passes the monitor: 48 random bytes, 64
characters, in monitor.front_door_secret_file (<tools_dir>/monitor/front-door.key), mode 0600 in a folder of 0700,
written whole and renamed; printed once, here, for the owner to give his front door. Run again, it makes a new one and
the old stops working at the monitor's next request. It refuses (exit 2, nothing written) a caller with Claude Code
among its parents, or one whose parents cannot be read: an agent must never see the secret.
"""
import os
import sys
import time

BIN = os.path.dirname(os.path.realpath(__file__))
KIT = os.path.dirname(BIN)
USAGE = ("usage: factory monitor devices [--revoke <name|id|all>] | factory monitor front-door | "
         "factory monitor restart")


def when(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else "-"


def restart(out, err):
    """v21.2: `factory monitor restart`. Exit 0 once started again, 1 when it could not be, 2 when the monitor is off."""
    import factory_config
    try:
        config = factory_config.load()
    except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
        print("factory monitor restart: cannot read the factory's settings: %s" % problem, file=err)
        return 2
    if not config.monitor.get("enabled"):
        print("factory monitor restart: the monitor is off (monitor.enabled); nothing restarted", file=err)
        return 2
    import monitorwatch
    problem = monitorwatch.owner_restart(config)
    if problem:
        print("factory monitor restart: not started: %s" % problem, file=err)
        return 1
    print("monitor restarted (%s); factory monitor shows its login line" % monitorwatch.session(config), file=out)
    return 0


def main(argv, out=None, err=None):
    import factory_config
    out, err = out or sys.stdout, err or sys.stderr
    if argv == ["restart"]:
        return restart(out, err)
    if argv[:1] == ["front-door"]:
        return front_door(argv[1:], out, err)
    if argv[:1] != ["devices"] or len(argv) not in (1, 3) or (len(argv) == 3 and argv[1] != "--revoke") or (
            len(argv) == 3 and not argv[2].strip()):
        print(USAGE, file=err)
        return 2
    try:
        config = factory_config.load()
    except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
        print("factory monitor devices: cannot read the factory's settings: %s" % problem, file=err)
        return 2
    sys.path.insert(0, os.path.join(KIT, "monitor", "collector"))
    import devices
    path = os.path.join(config.at_root(config.layout["tools_dir"]), "monitor", "devices.json")
    store = devices.Devices(path)
    problem = store.status()["why"]
    if problem:                          # v21.1 (K2): never read as no devices, nor revoked from
        print("factory monitor devices: %s" % problem, file=err)
        return 2
    if len(argv) == 3:
        gone = store.revoke(argv[2])
        if not gone:
            print("factory monitor devices: no remembered device %s; nothing revoked" % argv[2], file=err)
            return 2
        for d in gone:
            print("revoked %s (%s): its next request is refused" % (d["name"], d["id"]), file=out)
        return 0
    listed = store.listing()
    if not listed:
        print("no remembered devices in %s" % path, file=out)
        return 0
    for d in listed:
        print("%s  %s · made %s · last seen %s · expires %s" % (
            d["id"], d["name"], when(d["made"]), when(d["seen"]),
            "never" if d["expires"] is None else time.strftime("%Y-%m-%d", time.gmtime(d["expires"]))), file=out)
    return 0


def front_door(argv, out, err):
    """v21.1 (K1): a new secret for the front door, in its file, printed once. -> exit code."""
    import secrets
    import factory_config
    import fleetlib
    if argv:
        print(USAGE, file=err)
        return 2
    try:
        caller = "a repair's tests" if fleetlib.in_repair_tests() else fleetlib.claude_ancestor()
    except fleetlib.AncestryUnknown as problem:
        caller = "this command's parents cannot be read (%s)" % problem
    if caller:
        print("factory monitor front-door: refused: Claude Code, or a repair's tests, is among this command's callers (%s): the secret is "
              "the owner's, made in his own shell, never seen by an agent" % caller, file=err)
        return 2
    try:
        config = factory_config.load()
    except (factory_config.ConfigError, ValueError, KeyError, TypeError) as problem:
        print("factory monitor front-door: cannot read the factory's settings: %s" % problem, file=err)
        return 2
    mon = config.monitor
    path = config.at_root(mon["front_door_secret_file"])
    folder = os.path.dirname(path)
    again = os.path.lexists(path)
    secret = secrets.token_urlsafe(48)
    os.makedirs(folder, mode=0o700, exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as h:
            h.write(secret + "\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except OSError as problem:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        print("factory monitor front-door: cannot write %s (%s)" % (path, type(problem).__name__), file=err)
        return 2
    print("The front door's secret, shown once; it is kept in %s (mode 600):" % path, file=out)
    print("", file=out)
    print("    %s" % secret, file=out)
    print("", file=out)
    print("Give it to your sign-in proxy: it sends it on every request to the monitor in the header %s, with the "
          "signed-in user in %s. Remove both headers from anything a browser sends, and reach the monitor on its local "
          "address only." % (mon["front_door_secret_header"], mon["front_door_user_header"]), file=out)
    if not mon["front_door_users"]:
        print("The front door stays off until monitor.front_door_users lists who it may let in.", file=out)
    if again:
        print("This replaces the secret before it: the old one stops working at the monitor's next request.", file=out)
    return 0
