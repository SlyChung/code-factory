"""mailnames.py -- the filename of a letter or a run request (mail/PROTOCOL.md; v2.0.0, part 1, K3).

    <date>-<sender>[-<t212 or wo27>]-<slug>.md      2026-10-29-pipes-t2-attachment-size-limit.md

- sender: the writer's own stem.
- t212 or wo27: the task's number, or the work order's when it is about one (the order says its task). A letter about a goal
  begins its slug with the goal's name.
- slug: what the letter is about. **No word of a slug reads as a number like t2 or wo7,** so a name always reads back one
  way: slugify writes such a word as t-2.

The names themselves are hooks/names.py's. Standard library only. The factory's MCP server uses these (v18.7: one copy; it kept
its own before).
"""
import re

import names

LETTER_RE = re.compile(r"^(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2})-(?P<sender>(?!%s-)[a-z0-9][a-z0-9_]*)-"
                       r"(?:(?P<about>%s)-)?(?P<slug>%s)\.md$" % (names.IDENTITY, names.IDENTITY, names.WORDS))
SENDER_RE = re.compile(r"(?!%s$)[a-z0-9][a-z0-9_]*" % names.IDENTITY)
SHAPE = "<date>-<your stem>[-<t212 or wo27>]-<what it is about>.md"


def stem(text):
    """Any name as a sender's stem, by the one rule every caller uses (v20.1, K3): lowercase, each run of anything but
    letters, digits and _ one _, none at either end. None when nothing is left (a name written only in other scripts):
    the caller names the setting to set then."""
    s = re.sub(r"[^a-z0-9_]+", "_", (text or "").lower()).strip("_")
    return s if SENDER_RE.fullmatch(s) else None


def slugify(text, limit=70):
    """A slug from any text: lowercase words joined by hyphens, a word that reads as a number split (t3 -> t-3), at most limit long."""
    s = text.lower()
    s = re.sub(r"[’'`]", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    s = names.split_identities(s)
    if len(s) > limit:
        s = s[:limit].rsplit("-", 1)[0]
    return s or "letter"


def parse(name):
    """-> {date, sender, task, wo, slug} for a letter's or a run request's filename, or None when it is not one. task: the
    task's identity ("t212") or None; wo: the work order's number or None. A name carries one of the two at most."""
    m = LETTER_RE.match(name)
    if not m:
        return None
    found = m.groupdict()
    about = found.pop("about")
    found["wo"] = names.number_in("orders", about)
    found["task"] = about if names.number_in("tasks", about) is not None else None
    return found if about is None or found["wo"] or found["task"] else None


def misshapen(name):
    """Why a letter written today cannot have this name, or None. A name of the first generation (its task's or its order's old form)
    is one: read as it stands it would say another thing, or nothing, of what the letter is about."""
    found = parse(name)
    if found is None or not (found["task"] or found["wo"]) and names.first_generation(found["slug"]):
        return "a letter's name is %s, its slug small letters and digits with no other number like t2 or wo7 in it" % SHAPE
    return None


def about(name, known):
    """What parse says of a name, with the names the board has now (known, a names.Known): task, the full name of the task it is
    of, its order's where it carries an order; order, the order's full name; goal, the goal its slug begins with, where it carries neither. A number the
    board does not know stays as the name carries it. None when it is no letter's name."""
    found = parse(name)
    if found is None:
        return None
    order = known.get("orders", found["wo"]) if found["wo"] else None
    task = found["task"] or (names.task_in(order) if order else None)
    words = found["slug"].split("-")
    goal = None if found["wo"] or found["task"] else next(         # a number says it: the slug is only what the letter is about
        (known.goals[g] for g in ("-".join(words[:n]) for n in range(len(words), 1, -1)) if g in known.goals), None)
    return dict(found, task=(known.get("tasks", task) or task) if task else None, goal=goal,
                order=order or (names.KINDS["orders"] + str(found["wo"]) if found["wo"] else None))


def build(date, sender, about, task=None, wo=None):
    """The filename for a letter from sender, dated date, about `about` (any text: it is slugified). task: a task's name in either
    form, or a goal's; wo: a work order's number or name, which stands for its task too. Raises ValueError on a sender that is
    not a stem, or a task or an order that is not one."""
    if not SENDER_RE.fullmatch(sender or ""):
        raise ValueError("%r is not a stem" % sender)
    slug, about_it = slugify(about), None
    kind = names.kind_of(task) if task is not None else None
    if task is not None and kind not in ("tasks", "goals"):
        raise ValueError("%r is not a task's or a goal's name (like t212, p3-t212-work_room or p3-clock)" % (task,))
    if wo is not None:
        n = wo if isinstance(wo, int) and not isinstance(wo, bool) else names.number_in("orders", wo)
        if not n or n < 1:
            raise ValueError("%r is not a work-order number" % (wo,))
        about_it = names.KINDS["orders"] + str(n)
    elif kind == "tasks":
        about_it = names.short(task)
    elif kind == "goals" and slug != task and not slug.startswith(task + "-"):
        slug = task + "-" + slug
    if about_it:
        again = names.split_identities(about_it) + "-"
        slug = slug[len(again):] if slug.startswith(again) else slug
    elif names.first_generation(slug):                           # a subject that begins with an order's number, and no order given
        slug = "about-" + slug
    return "-".join([date, sender] + ([about_it] if about_it else []) + [slug]) + ".md"
