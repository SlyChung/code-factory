"""startcheck.py -- `factory check start` (v2.0.0, part 6, K4): the day a factory starts, on one page for the owner. What came in from the
older factory, what is not proven, what stayed there, what disagrees, what is red, and what is the owner's to do. Read-only: it reads
before.json (bin/takein.py), what was sorted (bin/sorting.py), the kit's list (bin/together.py) and what leads to a closed path
(bin/reachcheck.py). Standard library only.
"""
import os
import sys
import time

BIN = os.path.dirname(os.path.realpath(__file__))
for _p in (BIN, os.path.join(os.path.dirname(BIN), "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

SHOWN = 5                                # names shown of one list: the page is one page
NOTICE = "start"                         # the tracker's name for the short form


def some(names, n=SHOWN):
    """The first few of a list, and how many more there are."""
    names = list(names)
    return ", ".join(names[:n]) + ("" if len(names) <= n else " and %d more" % (len(names) - n))


def count(n, one, many=None):
    return "%d %s" % (n, one if n == 1 else many or one + "s")


WORDS = ". Its log: "                          # where a project's own output is: it stays on this machine, and so does the place


def _red(done):
    """[(what is red, what the owner may do of it or None)] of each suite."""
    import takein
    out = []
    for name, got in sorted((done.get("suites") or {}).items()):
        failed = sorted(t for t, r in got["tests"].items() if r["how"] == "failed")
        if got.get("empty"):
            continue
        if got.get("none"):
            out.append(("%s has no test command: nothing of it is proven here" % name, "%s: give it its test command (`[spaces.%s] test`)" % (name, name)))
        elif got.get("held"):
            out.append(("%s: its suite proves nothing here, as %s" % (name, got["held"]), "%s: what held its suite; mended, `factory step suites` runs it" % name))
        elif got.get("blind"):
            out.append(("%s: %s%s%s" % (name, takein.BLIND % (got["exit"], name), WORDS, got.get("log") or "none"), None))
        elif not takein.told(got):
            out.append(("%s: its suite did not come to its end (%s)%s%s" % (
                name, "stopped at its limit" if got["exit"] is None else "exit %d" % got["exit"], WORDS, got.get("log") or "none"), None))
        elif got["exit"] and not failed:
            out.append(("%s: no test of it fails, and its command ends with exit %d%s%s" % (name, got["exit"], WORDS, got.get("log") or "none"), None))
        ran = {x.split("::")[0] for t, r in got["tests"].items() for x in (t, r.get("at") or t)}
        unread = [f for f in got.get("unread") or [] if takein.told(got) and f not in ran]
        if unread:
            out.append(("%s: files whose tags are no plain text were not run: %s" % (name, some(unread)), None))
        if failed:
            out.append(("%s: %d of its %s failed: %s" % (name, len(failed), count(len(got["tests"]), "test"), some(failed)), None))
    return out


def page(config):
    """-> {heading: [lines]}, in the order the owner reads them. Raises what a file that cannot be read raises."""
    import board
    import names as naming
    import reachcheck
    import sorting
    import takein
    import together
    done, st = sorting.before(config.vault_dir), together.read_state(config)
    rec, out, todo = board.load(config.vault_dir), {}, []
    led, blind = reachcheck.look(config)
    left_steps = [n for n, _, _ in together.STEPS if st and st.get("begun") and not st.get("ended") and n not in together.steps_done(st)]
    if left_steps:
        todo.append("wait: the millwright's list is not done (%s to go; `factory step` shows it)" % some(left_steps, 20))
    if done is None:
        out["Came in"] = ["nothing: no older factory's project was taken in"]
    else:
        reqs = done["requirements"]
        over = [i for i, r in reqs.items() if takein.untold(r)]
        bare = {i: r for i, r in reqs.items() if r["state"] != "proven" and i not in over}
        out["Came in"] = ["from %s, at %s, on %s" % (done["from"]["vault"], done["from"]["commit"][:12], done["day"])] + takein.lines(done)
        whys = {}
        for i, r in bare.items():
            whys.setdefault(r.get("why") or "no order has proved it", []).append(i)
        rows = sorted(whys.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        out["Not proven"] = ["%d of %s" % (len(bare), count(len(reqs), "requirement"))] + ["%s: %s" % (why, some(ids, 3)) for why, ids in rows[:SHOWN * 2]] + (
            ["and %d more reasons: Board/record/before.json has each" % (len(rows) - SHOWN * 2)] if rows[SHOWN * 2:] else []) + (
            ["not counted: %s of goals signed off there, which no test showed: %s" % (count(len(over), "requirement"), some(over, 3))] if over else [])
        stays = ["%s %s" % (c["stays"], takein.KINDS.get(k, k)) for k, c in done["counts"].items() if c.get("stays")]
        out["Stayed there"] = ["%s: `factory board before <its older name>` reads one" % ", ".join(stays)] if stays else ["nothing of the board"]
        out["Stayed there"].append("the letters and the old figures, in the older factory's own folders")
        fell = sorted(i for i, r in ((done.get("came") or {}).get("requirements") or {}).items() if r["state"] == "proven" and i in bare)
        out["Disagrees"] = (["%s proven there and not here: %s" % (count(len(fell), "requirement"), some(fell))] if fell else []) + (
            ["%s in the spec, for the vault to settle: %s" % (count(len(done["vault"]), "older requirement names nothing", "older requirements name nothing"), some(
                x["id"] if isinstance(x, dict) else str(x) for x in done["vault"]))] if done["vault"] else []) + (
            ["changed by hand there and in no commit: %s" % some(list(done["by_hand"]) + list(done["edited"]) + list(done["gone"]))]
            if done["by_hand"] or done["edited"] or done["gone"] else [])
        red = _red(done)
        out["Red"] = [r for r, _ in red]
        todo += [t for _, t in red if t]
        if not done.get("judged"):
            out["Red"].append("the suites have not all been run: `factory step suites` is the millwright's")
        left = sorting.left(config.vault_dir, done)
        closed = sorting.closed(rec, done, sorting.read(config.vault_dir))
        if left:
            todo.append("leave the sorting to the planner, its first job: %s. No phase opens before it is done" % count(len(left), "thing"))
        if closed:
            todo.append("read what was closed, in %s, and put back what should not have been: `factory board sort back <item> --why \"<why>\"`" % sorting.PAGE)
    if led:
        out.setdefault("Red", []).append("%s to what is out of reach: %s" % (count(len(led), "thing leads", "things lead"), some(led, 3)))
        todo.append("what leads out of reach, before anything starts: `factory check reach` lists it")
    if blind:
        todo.append("read what nobody can prove about the closed paths: `factory check reach`, %s" % count(len(blind), "line"))
    ended = {}                                  # of each phase, whether each of its goals was signed off there: nobody opens one that is finished
    for g in rec.goals.values():
        n = str(g["front"].get("phase") or "")
        ended[n] = ended.get(n, True) and g["front"].get("state") == "accomplished"
    if False in ended.values():                 # one with no goal is none the planner plans (floor.one_phase)
        ended = {str(p["number"]): ended.get(str(p["number"]), True) for p in rec.phases.values()}
    phases = sorted((p for p in rec.phases.values() if not p.get("opened") and not p.get("closed") and not ended.get(str(p["number"]))), key=lambda p: naming.phase_key(p["number"]))
    todo.append("`factory up`, from your own shell: it starts everybody" if not left_steps else "then `factory up`, from your own shell")
    todo.append("once it is planned, sign %s open: `factory board sign %s open`" % (phases[0]["id"], phases[0]["id"]) if phases else
                "once a phase is planned, sign it open: `factory board sign <phase> open`")
    for name in ("Disagrees", "Red"):
        out[name] = out.get(name) or ["nothing found"]
    out["Yours to do"] = todo
    return out


def lines(got):
    return [l for head, rows in got.items() for l in [head.upper()] + ["  " + one_line(r) for r in rows] + [""]][:-1]


def one_line(text):
    """One line, cut where a reason runs on: the page is one page."""
    text = " ".join(str(text).split())
    return text if len(text) <= 300 else text[:299] + "…"


def short(got, refusal=lambda text: None):
    """The tracker's form: the first line of each part, and all that is the owner's. refusal: why a text may not leave this machine, as a line
    with a path of it: that line says where to read it, and the rest goes up. Each is asked about before it is cut."""
    def line(before, row):
        row = row.split(WORDS)[0]
        return before + ("on the whole page alone" if refusal(before + row) else one_line(row))
    last = "The whole page: `factory check start`."
    out = "\n".join([line("%s: " % h, rows[0]) for h, rows in got.items() if h != "Yours to do"] + ["", "Yours to do:"] + [
        line("- ", r) for r in got["Yours to do"]] + ["", last])
    return last if refusal(out) else out


def notice(config, got):
    """The short form on the owner's tracker, where there is one, sent from here: no watcher runs yet to send it."""
    if not (getattr(config, "tracker", None) or {}).get("adapter"):
        return False
    import outgoing
    import tracker
    tracker.want_notice(config, NOTICE, "The factory is ready to start", short(got, lambda text: outgoing.refusal(config, text)))
    tracker.start_pass(config, time.time())
    return True


def started(config):
    """The watcher's: the factory runs, so what said it is ready to start comes down."""
    import tracker
    post = tracker.read(tracker.posts_path(config))["posts"].get(NOTICE)
    if post and not post.get("down"):
        tracker.settled(config, NOTICE)


def main(out, err):
    import board
    import factory_config
    try:
        got = page(factory_config.load())
    except (factory_config.ConfigError, board.Unreadable, OSError, ValueError, KeyError, TypeError) as problem:
        print("factory check start: %s" % problem, file=err)
        return 2
    out.write("\n".join(lines(got)) + "\n")
    return 0
