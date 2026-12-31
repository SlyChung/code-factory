"""letterfile.py -- the one writer of a protocol letter (mail/PROTOCOL.md, "Sending a letter"): its name, its header block,
and its exclusive create. The monitor's Reply calls it (v17.1, K5), and so does an answer the owner gives on his dashboard
(rulings.py, v2.0.0): one writer, not a copy. Standard library only, so the collector can import it; the name is hooks/mailnames.py's.

    write(root, sender, recipients, subject, asking_for, body, now, component=None, in_reply_to=None, task=None,
          wo=None, slug=None, handled="handled") -> [(mailbox, file name)]

The caller has checked the sender, the recipients' mailboxes and the stem; write() makes each field one line, names
the letter as hooks/mailnames.py does, never overwrites one (a second of a name gets -2, -3 ...,
one in the mailbox's handled/ counted: the kit knows a letter by its name)
and pokes nobody: the caller pokes.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))
import mailnames  # noqa: E402

slugify = mailnames.slugify

# The five openings a person's letter may begin with (the monitor's Reply box offers them)
OPENINGS = ("a fix in your repo", "a decision", "awareness, no action", "a reply", "a vault update")


class WriteError(Exception):
    """The letter could not be written; nothing was filed for the recipient named."""


def one_line(text, limit=200):
    """For header fields and pokes: no newlines, whatever a reader takes for one (str.splitlines), no control characters."""
    t = re.sub("[\\x00-\\x1f\\x7f-\\x9f\\u2028\\u2029]+", " ", text).strip()
    return t[:limit]


def _create(path, text):
    """A new file with text in it, whole or not at all: half a letter is a letter to its reader."""
    with open(path, "x", encoding="utf-8") as f:
        try:
            f.write(text)
            f.flush()
        except BaseException:
            os.unlink(path)
            raise


def write(root, sender, recipients, subject, asking_for, body, now, component=None, in_reply_to=None, task=None,
          wo=None, slug=None, handled="handled"):
    """File one letter in each recipient's mailbox under root. now: an aware datetime (the factory's zone). ->
    [(mailbox, name)]. Raises WriteError when a mailbox can't take it."""
    subject = one_line(subject)
    asking_for = one_line(asking_for, 300)
    today = now.strftime("%Y-%m-%d")
    zone = now.strftime("%z")
    stamp = now.strftime("%Y-%m-%d %H:%M ") + zone[:3] + ":" + zone[3:]   # v16.8 (K7): the Date line carries the time
    base = mailnames.build(today, sender, slug or subject, task=task, wo=wo)[:-len(".md")]
    header = ["**From:** %s" % sender, "**To:** %s" % ", ".join(recipients)]
    if component:
        header.append("**Component:** %s" % one_line(component, 80))     # immediately after To: (the protocol)
    header += ["**Date:** %s" % stamp, "**Subject:** %s" % subject, "**Asking for:** %s" % asking_for]
    if task:
        header.append("**Task:** %s" % task)
    if in_reply_to:
        header.append("**In reply to:** %s" % one_line(in_reply_to, 300))
    text = "\n".join(header) + "\n\n" + body.strip() + "\n"
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:                                # half a character: refused before a file is made for it
        raise WriteError("the text has a broken character")
    filed = []
    for r in recipients:
        name, n = base + ".md", 2
        while True:
            path = os.path.join(root, r, name)
            try:
                if os.path.lexists(os.path.join(root, r, handled, name)):
                    raise FileExistsError(name)
                _create(path, text)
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
