#!/usr/bin/env python3
"""v22.2 (K1): an order-inspector's answer, for the tests that rule as the inspector does. A test says `rule <wo> confirm`
or `rule <wo> deny --failed <requirement>[,...] "<notes>"`, as the inspector did until v22.1; here it becomes the answer
file and `rule <wo> --answer <file>`, the one form the inspector's session is let use."""
import json
import os
import subprocess


def make(board, rec, oid, verdict, failed=(), notes="", **more):
    """A whole answer in the form, for the order as it stands; more: fields put over it."""
    import inspections
    o = rec.orders.get(oid) or {"id": oid}
    may = board.coverable(rec, o)
    asked = inspections.kind_of(o)
    gone = {r["id"] for r in board.requirements(rec.tasks.get(o.get("task") or "") or {}) if inspections.specreqs.is_removed(r)}
    ask = {inspections.TESTS: "exercises", inspections.CODE: "matches", inspections.MET: "met"}[asked]
    risks = sorted(set(o.get("risk") or []) | set(o.get("raised") or []))
    before, faults = inspections.earlier(o), []
    for r in (list(failed) or [""]) if verdict == "deny" else []:
        f = {"requirement": r, "question": ask, "where": "store/x.py:1", "what": notes or "it does not hold"}
        if before:
            f["on"] = "named" if any(inspections._names_it(b, f) for b in before) else "changed"
        faults.append(f)
    doc = {"order": oid, "commit": (o.get("report") or {}).get("commit") or "abc1234", "verdict": verdict,
           "risk": "strict" if risks else "light", "touches": risks, "why": "it reads one value",
           "faults": faults, "later": [],
           "rows": [{"requirement": r, "test": "test_one",
                     "result": "pending" if asked == inspections.TESTS else "passing"} for r in may if r not in gone], "vault": []}
    doc.update(more)
    denied = {f.get("requirement") for f in doc["faults"] if isinstance(f, dict)} if isinstance(doc["faults"], list) else ()
    if "rows" not in more:
        doc["rows"] = [dict(r, result="failing") if r["requirement"] in denied and r["result"] == "passing" else r
                       for r in doc["rows"]]
    return doc


def write(root, doc, name="answer.json"):
    path = os.path.join(root, name)
    with open(path, "w", encoding="utf-8") as h:
        h.write(doc if isinstance(doc, str) else json.dumps(doc))
    return path


def head(root, rec, oid):
    """The newest commit of the order's space (v2.0.0, part 2): what an order reported with none is read at."""
    import factory_config
    import inspections
    toml = os.path.join(root, "factory.toml")
    if not os.path.isfile(toml) or oid not in rec.orders:
        return None
    path = inspections.repository(factory_config.load(toml), rec, rec.orders[oid])[1]
    r = subprocess.run(["git", "-C", path, "rev-parse", "--verify", "--quiet", "HEAD"], capture_output=True, text=True) if path else None
    return r.stdout.strip() if r is not None and r.returncode == 0 else None


def args(board, vault, root, words):
    """The plain form's words -> the answer's: ("rule", oid, "--answer", path)."""
    words = list(words)
    oid, verdict, rest, failed = words[1], words[2], words[3:], []
    if rest[:1] == ["--failed"]:
        failed, rest = rest[1].split(","), rest[2:]
    rec = board.load(vault)
    doc = make(board, rec, oid, verdict, failed, " ".join(rest))
    if not ((rec.orders.get(oid) or {}).get("report") or {}).get("commit"):
        doc["commit"] = head(root, rec, oid) or doc["commit"]
    return ("rule", oid, "--answer", write(root, doc, "%s-answer.json" % oid))
