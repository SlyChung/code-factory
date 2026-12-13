"""mailnames.py -- the filename of a letter or a run request, with the task's ID in it (mail/PROTOCOL.md, CO-10).

    <date>-<sender>[-<task>][-wo-<n>]-<slug>.md      2026-10-29-pipes-clock-t2-attachment-size-limit.md

- sender: the writer's own stem.
- task: a board ID, words joined by hyphens ending in t<n> (a task or chore) or g<n> (a goal): clock-t2, mail-relay-g3.
- wo-<n>: the work order, when there is one.
- slug: what the letter is about. **No word of a slug looks like t<n> or g<n>,** so a name always reads back one way:
  slugify writes such a word as t-<n>.

Standard library only. The factory's MCP server uses these (v18.7: one copy; it kept its own before).
"""
import re

TASK_WORD = r"[tg][0-9]+"
TASK_RE = re.compile(r"(?:(?![tg][0-9]+-)[a-z0-9]+-)+[tg][0-9]+")
LETTER_RE = re.compile(r"^(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2})-(?P<sender>[a-z0-9][a-z0-9_]*)-"
                       r"(?:(?P<task>(?:(?![tg][0-9]+-)[a-z0-9]+-)+?[tg][0-9]+)-)?"
                       r"(?:wo-(?P<wo>[0-9]+)-)?(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)\.md$")
SENDER_RE = re.compile(r"[a-z0-9][a-z0-9_]*")


def stem(text):
    """Any name as a sender's stem, by the one rule every caller uses (v20.1, K3): lowercase, each run of anything but
    letters, digits and _ one _, none at either end. None when nothing is left (a name written only in other scripts):
    the caller names the setting to set then."""
    s = re.sub(r"[^a-z0-9_]+", "_", (text or "").lower()).strip("_")
    return s if SENDER_RE.fullmatch(s) else None


def slugify(text, limit=70):
    """A slug from any text: lowercase words joined by hyphens, a task-shaped word split (t3 -> t-3), at most limit long."""
    s = text.lower()
    s = re.sub(r"[’'`]", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    s = re.sub(r"(?<![a-z0-9])([tg])([0-9]+)(?![a-z0-9])", r"\1-\2", s)
    if len(s) > limit:
        s = s[:limit].rsplit("-", 1)[0]
    return s or "letter"


def parse(name):
    """-> {date, sender, task, wo, slug} for a letter's or a run request's filename, or None when it is not one.
    task is None when the name carries none; wo is an int or None."""
    m = LETTER_RE.match(name)
    if not m:
        return None
    found = m.groupdict()
    found["wo"] = int(found["wo"]) if found["wo"] is not None else None
    return found


def build(date, sender, about, task=None, wo=None):
    """The filename for a letter from sender, dated date, about `about` (any text: it is slugified). Raises ValueError
    on a sender that is not a stem, a task that is not a board ID, or a work order that is not a positive number."""
    if not SENDER_RE.fullmatch(sender or ""):
        raise ValueError("%r is not a stem" % sender)
    parts = [date, sender]
    if task is not None:
        if not TASK_RE.fullmatch(task):
            raise ValueError("%r is not a task's ID (words and hyphens ending in t<n> or g<n>, like clock-t2)" % task)
        parts.append(task)
    if wo is not None:
        if isinstance(wo, bool) or not isinstance(wo, int) or wo < 1:
            raise ValueError("%r is not a work-order number" % (wo,))
        parts.append("wo-%d" % wo)
    slug = slugify(about)
    if wo is not None and slug.startswith("wo-%d-" % wo):
        slug = slug[len("wo-%d-" % wo):] or "letter"
    parts.append(slug)
    return "-".join(parts) + ".md"
