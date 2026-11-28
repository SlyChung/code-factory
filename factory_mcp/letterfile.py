"""letterfile.py -- the one writer of a protocol letter (mail/PROTOCOL.md, "Sending a letter"): its name, its header block,
and its exclusive create. The factory's MCP server's send_letter() calls it after its own checks, and so does the monitor's Reply
(v17.1, K5): one writer, not a copy. Standard library only, so the collector can import it; it imports nothing from the
kit (the server names letters by hooks/mailnames.py, and tests/test_mailnames.py checks this slug agrees).

    write(root, sender, recipients, subject, asking_for, body, now, component=None, in_reply_to=None, task=None,
          wo=None, slug=None) -> [(mailbox, file name)]

The caller has checked the sender, the recipients' mailboxes and the stem; write() makes each field one line, names
the letter `YYYY-MM-DD-<sender>[-<task>][-wo-<n>]-<slug>.md`, never overwrites one (a second of a name gets -2, -3 ...)
and pokes nobody: the caller pokes.
"""
import os
import re

# The five openings a person's letter may begin with (the MCP server's instructions; the monitor's Reply box offers them)
OPENINGS = ("a fix in your repo", "a decision", "awareness, no action", "a reply", "a vault update")


class WriteError(Exception):
    """The letter could not be written; nothing was filed for the recipient named."""


def slugify(text, limit=70):
    """A slug from any text: lowercase words joined by hyphens, a task-shaped word split (t3 -> t-3), at most limit long."""
    s = text.lower()
    s = re.sub(r"[’'`]", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    s = re.sub(r"(?<![a-z0-9])([tg])([0-9]+)(?![a-z0-9])", r"\1-\2", s)
    if len(s) > limit:
        s = s[:limit].rsplit("-", 1)[0]
    return s or "letter"


def one_line(text, limit=200):
    """For header fields and pokes: no newlines, no control characters."""
    t = re.sub(r"[\x00-\x1f\x7f]+", " ", text).strip()
    return t[:limit]


def write(root, sender, recipients, subject, asking_for, body, now, component=None, in_reply_to=None, task=None,
          wo=None, slug=None):
    """File one letter in each recipient's mailbox under root. now: an aware datetime (the factory's zone). ->
    [(mailbox, name)]. Raises WriteError when a mailbox can't take it."""
    subject = one_line(subject)
    asking_for = one_line(asking_for, 300)
    today = now.strftime("%Y-%m-%d")
    zone = now.strftime("%z")
    stamp = now.strftime("%Y-%m-%d %H:%M ") + zone[:3] + ":" + zone[3:]   # v16.8 (K7): the Date line carries the time
    s = slugify(slug or subject)
    if wo is not None and s.startswith("wo-%d-" % wo):
        s = s[len("wo-%d-" % wo):] or "letter"
    base = "-".join([today, sender] + ([task] if task else []) + (["wo-%d" % wo] if wo is not None else []) + [s])
    header = ["**From:** %s" % sender, "**To:** %s" % ", ".join(recipients)]
    if component:
        header.append("**Component:** %s" % one_line(component, 80))     # immediately after To: (the protocol)
    header += ["**Date:** %s" % stamp, "**Subject:** %s" % subject, "**Asking for:** %s" % asking_for]
    if task:
        header.append("**Task:** %s" % task)
    if in_reply_to:
        header.append("**In reply to:** %s" % one_line(in_reply_to, 300))
    text = "\n".join(header) + "\n\n" + body.strip() + "\n"
    filed = []
    for r in recipients:
        name, n = base + ".md", 2
        while True:
            path = os.path.join(root, r, name)
            try:
                with open(path, "x", encoding="utf-8") as f:
                    f.write(text)
                break
            except FileExistsError:
                name = "%s-%d.md" % (base, n)
                n += 1
                if n > 50:
                    raise WriteError("could not find a free filename")
            except OSError as e:
                raise WriteError("%s: %s" % (r, type(e).__name__))
        filed.append((r, name))
    return filed
