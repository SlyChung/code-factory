"""v21 (K8): the board sample made the size the brief bounds: 2,000 orders and a log of 5,000 lines (the first
factory's board grew from about 80 order files to over 1,000 in two days). The sample's vault is converted to the
record (tests/test_v19_1_board_record.py) and the extra orders spread over its tasks, nearly all of them done, as a
working board's are; every value is invented."""
import copy
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, "..", "tools"), os.path.join(HERE, "..", "..", "bin")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

ORDERS = 2000
LOG_LINES = 5000


def enlarge(vault, orders=ORDERS, log_lines=LOG_LINES, now=None):
    import board
    rd = board.record_dir(vault)
    tasks = []
    for d, _, files in os.walk(os.path.join(rd, "tasks")):
        tasks += [f[:-5] for f in sorted(files) if f.endswith(".json")]
    have = len([f for f in os.listdir(os.path.join(rd, "orders")) if f.endswith(".json")])
    t0 = (now or 1793376000.0) - 14 * 86400
    statuses = ["done"] * 17 + ["open", "reported", "withdrawn"]
    for n in range(orders - have):
        oid = "job-%d" % (1000 + n)
        status = statuses[n % len(statuses)]
        at = t0 + n * 600
        moves = [{"from": "new", "to": "open", "at": at, "by": "kit", "how": "the kit"}]
        if status != "open":
            moves.append({"from": "open", "to": status if status == "withdrawn" else "picked", "at": at + 60,
                          "by": "kit", "how": "pick"})
        if status in ("done", "reported"):
            moves.append({"from": "picked", "to": "reported", "at": at + 300, "by": "kit", "how": "report"})
        if status == "done":
            moves.append({"from": "reported", "to": "done", "at": at + 500, "by": "kit", "how": "verdict"})
        item = {"id": oid, "task": tasks[n % len(tasks)], "kind": ("tests", "code")[n % 2], "agent": None
                if status == "open" else "pipeworks", "status": status, "since": moves[-1]["at"], "after": [],
                "links": [], "covers": [], "moves": moves}
        with open(os.path.join(rd, "orders", oid + ".json"), "w") as h:
            json.dump(item, h)
    log = os.path.join(rd, "log", "2026-10.jsonl")
    with open(log) as h:
        lines = sum(1 for line in h if line.strip())
    with open(log, "a") as h:
        for n in range(log_lines - lines):
            h.write(json.dumps({"what": "move", "kind": "order", "id": "job-%d" % (1000 + n % (orders - have)),
                                "who": "pipeworks", "t": t0 + n * 240, "fields": {"to": "picked"}}) + "\n")


def factory(root=None):
    """-> (root, config) for the sample's factory, converted and enlarged; the caller removes root and puts the site
    back (factory_site.SITE before)."""
    import board_sample
    import factory_site
    import _samples
    from test_v19_1_board_record import converted
    root = root or os.path.realpath(tempfile.mkdtemp(prefix="big-board-"))
    toy = copy.copy(_samples.toy_site())
    toy.floor = os.path.join(root, "floor")
    factory_site.use(toy)
    for part in ("vault", "correspondence", "floor"):
        shutil.copytree(os.path.join(board_sample.SAMPLE, part), os.path.join(root, part))
    converted(root)
    enlarge(os.path.join(root, "vault"), now=board_sample.NOON)
    toml = os.path.join(root, "factory.toml")
    with open(toml, "w") as h:
        h.write(_samples.toy_factory_toml(root))
    return root, factory_site.load_config(toml)
