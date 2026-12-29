"""taskholds.py -- v18.2 (K3.5): what holds a task, read one way for the Board and for the kit. Standard library only.

A hold is a file with the task's ID in its name: a letter owed a reply (the letters source's own verdict, through
board_source.owed_letters) or a run request waiting (board_source.read_queue). The monitor's Board shows them; the
kit's floor pass writes them into the task note's `holds` and holds the task on them.
"""
import datetime
import os
import sys

_HOOKS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks")
if _HOOKS not in sys.path:
    sys.path.append(_HOOKS)
import names as naming  # noqa: E402


def holds(task, state, owed, queue, owner, roster):
    """The letters and run requests holding task: [{kind, source, ...}], as the Board shows them. [] once done."""
    if state == "done":
        return []
    out = []
    for o in owed:
        if naming.short(o["task"]) != naming.short(task):
            continue
        letter = {"letter": o["name"][:-3], "since": o["date"], "sender": o["sender"], "wo": o["wo"], "order": o.get("order"), "subject": o["subject"]}
        if o["box"] == owner:
            out.append(dict(letter, kind="you", source="letter", mail_id=o["name"][:-3]))
        else:     # Mail lists only the owner's mailbox: a letter elsewhere has no page there
            out.append(dict(letter, kind="agent", to=o["box"], design=o["box"] not in roster, mail_id=None))
    for r in queue:
        if naming.short(r["task"]) == naming.short(task):
            out.append({"kind": "you", "source": "run", "run_id": r["id"], "text": r["purpose"], "since": r["date"]})
    return out


def for_state(found, root):
    """The holds that hold a task's state: all but the letters asking for a work package. Those are the task's orders,
    which the note's `orders` already lists; a task whose only owed letter is its own work order is claimed, not held.
    A letter whose header cannot be read stays a hold (no release on a guess)."""
    collector = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "monitor", "collector")
    if collector not in sys.path:
        sys.path.insert(0, collector)
    import letters_source
    out = []
    for h in found:
        if "letter" in h and h.get("to"):
            got = letters_source.read_headers(os.path.join(root, h["to"], h["letter"] + ".md"), labels=("asking for",))
            if got and any(v.strip().lower().startswith("a work package") for v in got.get("asking for") or []):
                continue
        out.append(h)
    return out


def names(found):
    """A task note's `holds`: each hold's file, as a link: ["[[<letter or run request name>]]"]."""
    return ["[[%s]]" % (h["letter"] if "letter" in h else h["run_id"]) for h in found]


def inputs(config, now):
    """The Board's two inputs, read the Board's way: (owed letters, run requests waiting). Through the monitor's own
    sources (monitor/collector), so the kit and the Board never disagree about what holds a task."""
    collector = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "monitor", "collector")
    if collector not in sys.path:
        sys.path.insert(0, collector)
    import zoneinfo
    import factory_site
    import runnumbers
    import letters_source
    import board_source
    factory_site.use(factory_site.from_config(config))
    try:
        tz = zoneinfo.ZoneInfo(config.timezone)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        tz = datetime.timezone.utc
    verdicts = letters_source.LettersSource(config.correspondence, tz, vault=config.vault_dir).scan().get("verdicts") or {}
    owed = board_source.owed_letters(verdicts, config.correspondence, runnumbers.known(config))
    today = datetime.datetime.fromtimestamp(now, tz).date()
    waiting, _ = board_source.read_queue(os.path.join(config.correspondence, config.layout["runs"]), config, today,
                                         board_source.Problems())
    return owed, waiting
