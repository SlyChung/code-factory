"""ledgerrepair.py -- `factory ledger repair [--apply]` (v19.2 addendum, A8): the owner's. Marks the ledger rows the ledger
fault wrote before v19.2 (one agent's minute above monitor.ledger_minute_bound), in the history database
monitor.history_db names; every figure leaves a marked row out, and nothing is deleted. A dry run unless --apply. The
rule and the marks are monitor/collector/ledger_repair.py's. It works with the monitor running or stopped; the monitor
must have run on v19.2 once (its `marked` columns), or it is refused with nothing changed.
"""
import os
import sys
import zoneinfo

BIN = os.path.dirname(os.path.realpath(__file__))
KIT = os.path.dirname(BIN)
USAGE = "usage: factory ledger repair [--apply]"


def lib():
    import fleetlib
    return fleetlib


def expand(path):
    """The setting's path as the collector expands it (collector.expand_runtime): ~ and $VARS, $XDG_STATE_HOME and
    $XDG_RUNTIME_DIR falling back to ~/.local/state."""
    fallback = os.path.join(os.path.expanduser("~"), ".local", "state")
    for var in ("XDG_RUNTIME_DIR", "XDG_STATE_HOME"):
        if not os.environ.get(var):
            path = path.replace("${%s}" % var, fallback).replace("$%s" % var, fallback)
    return os.path.expanduser(os.path.expandvars(path))


def ledger_body(argv, ctx):
    if argv[:1] != ["repair"] or argv[1:] not in ([], ["--apply"]):
        lib().refuse(USAGE)
    config = lib().config()
    collector = os.path.join(KIT, "monitor", "collector")
    if collector not in sys.path:
        sys.path.insert(0, collector)
    import ledger_repair
    try:
        tz = zoneinfo.ZoneInfo(config.timezone)
    except Exception:
        lib().refuse("project.timezone %r is not a time zone" % config.timezone)
    try:
        ledger_repair.repair(expand(config.monitor["history_db"]), config.monitor["ledger_minute_bound"], tz,
                             apply=argv[1:] == ["--apply"])
    except ledger_repair.Refusal as refusal:
        lib().refuse(str(refusal))
