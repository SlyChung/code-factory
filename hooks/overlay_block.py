"""overlay_block.py -- v17.4 (K1): the kit's block on an agent's page (its overlay). Standard library only.

An overlay's "This factory" table sits between two marker lines. The block is the kit's: the owner's commands render it
from factory.toml and the installed release (`factory new`, `factory apply kit`, `factory apply settings`), and the write
fence refuses any agent's write that changes it (ROOT_BLOCK). The markers are HTML comments on lines of their own:
Obsidian keeps them and hides them in reading view, and an import carries them through unchanged.

    find(text)        -> (begin line, end line) of the block, markers included; None when the page has no marker
    block_of(text)    -> the block's text, markers included, or None
    table_span(text)  -> (first, last) line of the "This factory" table on a page with no markers, or None
    placed(text, block) -> the page with its block replaced (or, the first time, its table wrapped and replaced); the
                         rest of the page byte for byte
"""

BEGIN = "<!-- factory: the kit's block. The owner's commands write it; no agent edits these lines. -->"
END = "<!-- factory: end of the kit's block -->"
HEADING = "## This factory"


class Malformed(ValueError):
    """A page whose markers are not one BEGIN followed by one END."""


def _lines(text):
    return (text or "").split("\n")


def find(text):
    lines = _lines(text)
    begins = [i for i, l in enumerate(lines) if l.strip() == BEGIN]
    ends = [i for i, l in enumerate(lines) if l.strip() == END]
    if not begins and not ends:
        return None
    if len(begins) != 1 or len(ends) != 1 or ends[0] < begins[0]:
        raise Malformed("the page's block markers are not one opening line followed by one closing line")
    return begins[0], ends[0]


def block_of(text):
    span = find(text)
    if span is None:
        return None
    return "\n".join(_lines(text)[span[0]:span[1] + 1])


def table_span(text):
    """The table under "## This factory": its first line, a `|` row, through the last `|` row after it."""
    lines = _lines(text)
    head = [i for i, l in enumerate(lines) if l.strip() == HEADING]
    if len(head) != 1:
        return None
    i = head[0] + 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines) or not lines[i].lstrip().startswith("|"):
        return None
    j = i
    while j + 1 < len(lines) and lines[j + 1].lstrip().startswith("|"):
        j += 1
    return i, j


def placed(text, block):
    """The page with `block` (markers included) in place of its block, or, on a page without markers, in place of its
    "This factory" table. Raises Malformed for bad markers, LookupError when a page without markers has no table."""
    lines = _lines(text)
    span = find(text)
    if span is None:
        span = table_span(text)
        if span is None:
            raise LookupError("no \"%s\" table to place the kit's block on" % HEADING)
    return "\n".join(lines[:span[0]] + _lines(block) + lines[span[1] + 1:])
