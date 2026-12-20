"""monitordevices.py -- `factory monitor devices [--revoke <name|id|all>]` (v16.4): the monitor's remembered devices.
v21.2: `factory monitor restart`, the collector's session ended and started again (bin/monitorwatch.py's restart, as
the watcher restarts it); v20.6's and v21's upgrade notes named it before it existed.

The list is the one Health shows: each device's name, when it was made, when it was last seen and when it expires
("never" for none); never a hash. --revoke edits <tools_dir>/monitor/devices.json, so it works with the monitor stopped
and reaches a running one on its next request: the way back if a phone is lost. Exit 0, or 2 for a device that is not
there or a wrong usage. Standard library only.
"""
import os
import sys
import time

BIN = os.path.dirname(os.path.realpath(__file__))
KIT = os.path.dirname(BIN)
USAGE = "usage: factory monitor devices [--revoke <name|id|all>] | factory monitor restart"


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
