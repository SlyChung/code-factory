"""owneranswers.py -- v2.0.0 (part 5, K3): what waits for the owner's answer, and his answer given.

Three things ask him something, each kept where it was: a question of the board put to him (`factory board ask`), a gap
the vault raised to him (`factory board gap escalate`), and an open question note of the vault's (Questions/). waiting()
lists them as one form; give() writes his answer where each one's belongs: on the board's record, as `factory board
answer` and `factory board gap answer` write it, or as one ruling letter to the vault (rulings.py). An item settled
meanwhile, answered, withdrawn or closed, refuses a second answer and says what stands. Run requests are not here: he runs
or denies them in his terminal. Nothing here runs a command. Standard library only.
"""
import board
import names as naming
import rulings
import unplanned

KINDS = ("question", "gap", "vault", "delivery")
TEXT_MAX = 4000                         # characters of an item's text shown; the rest is where the item is


class Refused(Exception):
    """An answer that cannot be taken, with the reason to read."""


def _owners(config):
    return {config.owner_mailbox, "owner"}


def _offered(choices, default):
    """The answers offered, the asker's default among them, first when the asker listed none."""
    out = [c for c in choices or [] if isinstance(c, str) and c.strip()]
    return out if not default or default in out else [default] + out


def _row(kind, nid, text, **more):
    text = (text or "").strip()
    row = {"kind": kind, "id": nid, "text": text[:TEXT_MAX] + ("\u2026" if len(text) > TEXT_MAX else ""), "why": None, "by": None,
           "holds": [], "since": None, "default": None, "choices": []}
    row.update(more)
    row["choices"] = _offered(row["choices"], row["default"])
    return row


def on_board(config, letters=False):
    """The board's questions put to the owner and the gaps raised to him, still open, the oldest first. letters: those a letter
    asks too, which he answers in Mail."""
    if not board.exists(config.vault_dir):
        return []
    rec, out = board.load(config.vault_dir), []
    for qid, q in rec.questions.items():
        if q.get("answer") or q.get("to") not in _owners(config) or q.get("letter") and not letters:      # a letter is answered in Mail
            continue
        its = [rec.orders[i] for i in q.get("orders") or [] if i in rec.orders]
        if its and all(o.get("status") in ("done", "withdrawn") for o in its):      # nothing waits for it any more
            continue
        held = [o for o in (rec.orders.get(i) for i in q.get("orders") or []) if o and o.get("status") == "held"]
        out.append(_row("question", qid, q.get("asked"), letter=q.get("letter"), by=q.get("by"), why=q.get("where"), since=q.get("at"),
                        holds=sorted({x for o in held for x in (o["id"], o.get("task")) if x}, key=naming.sort_key),
                        default=q.get("default"), choices=q.get("choices")))
    sent = rulings.in_his_change_order(config, rec)
    for r in unplanned.gap_rows(rec):
        if r["who"] == "owner" and r["gap"] not in sent:
            g = rec.gaps[r["gap"]]
            out.append(_row("gap", r["gap"], r["missing"], by=config.vault_stem, why=r["why"], since=r["since"],
                            holds=unplanned.held_by(rec, r["gap"]), default=g.get("default"), choices=g.get("choices")))
    return sorted(out, key=lambda r: (r["since"] or 0, r["id"]))


def in_vault(config, his=False):
    """The vault's open question notes that no letter waiting for it answers, by title. his: without those the vault settles
    itself, by a provisional decision (questions.provisional)."""
    sent = rulings.waiting(config)["questions"]
    own = his and config.questions["provisional"]
    return [_row("vault", q["title"], q["options"] or q["title"], holds=[q["goal"]] if q["goal"] else [], default=q["default"],
                 why=("undone by: " + q["undo"]) if q["undo"] else None)
            for q in rulings.questions(config) if not q["settled"] and q["title"] not in sent and not (own and q["default"] and q["undo"])]


def delivered(config):
    """The documents from someone else that wait for his word before they go to the vault (bin/desk.py, K4)."""
    import desk
    return [_row("delivery", d["name"], d["what"], choices=d["choices"], since=d["since"], mark=d["mark"]) for d in desk.held(config)]


def waiting(config):
    return delivered(config) + on_board(config) + in_vault(config)


def give(config, kind, nid, text, now, since=None):
    """The owner's answer to one item. -> {"kind", "id", "answered": his words, "file"?: the letter filed}. Raises
    Refused: nothing was written. since: when the item he read was raised, as waiting() said it; a gap raised to him again
    after that asks something else, and his words were not for it."""
    if kind not in KINDS or not isinstance(nid, str) or not nid.strip():
        raise Refused("no such question")
    if not isinstance(text, str) or not text.strip():
        raise Refused("the answer is empty")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused("the answer has a broken character, half of an emoji most often: take it out and send it again")
    if len(text) > rulings.MAX_ANSWER:
        raise Refused("an answer is at most %d characters; this one is %d" % (rulings.MAX_ANSWER, len(text)))
    vault, out = config.vault_dir, {"kind": kind, "id": nid, "answered": text.strip()}
    try:
        if kind == "question":
            board.answer(vault, nid, text, "owner", now)
        elif kind == "gap":
            if board.exists(vault) and nid in rulings.in_his_change_order(config, board.load(vault)):
                raise Refused("%s is in your change order already, which waits for the vault" % nid)
            stands = next((r["since"] for r in on_board(config) if r["kind"] == "gap" and r["id"] == nid), None)
            if since is not None and stands is not None and stands != since:
                raise Refused("%s was raised to you again since: read what it asks now, then answer" % nid)
            unplanned.gap(vault, ["answer", nid, text], "owner", now)
        elif kind == "delivery":
            import desk
            if text.strip() not in (desk.YES, desk.NO):
                raise Refused("say \"%s\" or \"%s\"" % (desk.YES, desk.NO))
            try:
                desk.answer(config, nid, text.strip() == desk.YES, now, since)
            except desk.Refused as why:
                raise Refused(str(why))
        elif board.exists(vault):
            with board.locked(vault):             # two windows: the second reads the letter the first filed
                out.update(rulings.answer_question(config, nid, text))
        else:
            out.update(rulings.answer_question(config, nid, text))
    except (board.Refused, rulings.Refused) as why:
        raise Refused(str(why))
    except OSError as why:                        # the vault's repository did not take the commit; the write was rolled back
        raise Refused("nothing was written, for the vault's folder is busy or refused it: send it again (%s)" % str(why)[:200])
    except board.Unreadable as why:
        raise Refused("the board's record cannot be read: %s" % why)
    return out
