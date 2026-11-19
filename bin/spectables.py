"""spectables.py -- v17.7: a table on a spec page that code reads, found by its mark. Standard library only.

A table that code reads is marked by one line directly under it, `generates:: names.json ^names-table`: the file the
table becomes and a block ID. The table is found by the mark, never by a heading or its place on the page. Shared by
`factory check vault` (bin/fleetcheck.py) and `factory table` (bin/factorytable.py); the rule is
method/generated-files.md.

The canonical form (the page states it, and tests fix it): each cell's text as written, white space around it trimmed,
`\\|` read as `|`; rows in page order; each row an object keyed by the header, in the header's order; serialised as
JSON with no spaces (separators "," and ":"), no ASCII escaping, UTF-8. `source_digest` is the sha256 of that alone.
"""
import hashlib
import json
import re

MARK_RE = re.compile(r"^generates::\s*(\S+)\s+\^([A-Za-z0-9-]+)\s*$")
MARK_START = "generates::"
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.json$")     # a plain file name ending .json: no folder, no dot first
SEPARATOR_RE = re.compile(r"^:?-{3,}:?$")


class Unusable(ValueError):
    """The table is there and cannot be read without guessing: a duplicate or empty header, a row of the wrong size."""

    def __init__(self, line, why):
        super().__init__("line %d: %s" % (line, why))
        self.line, self.why = line, why


class NoTable(ValueError):
    """No table directly above the mark."""


def marks(lines):
    """-> [{name, block, line}] for each well-formed `generates::` line (line: 1-based)."""
    out = []
    for i, line in enumerate(lines):
        m = MARK_RE.match(line.strip()) if line.startswith(MARK_START) else None
        if m:
            out.append({"name": m.group(1), "block": m.group(2), "line": i + 1})
    return out


def malformed(lines):
    """-> [(line, text)] for each `generates::` line that is not `generates:: <name> ^<block-id>`."""
    return [(i + 1, line.strip()) for i, line in enumerate(lines)
            if line.startswith(MARK_START) and not MARK_RE.match(line.strip())]


def name_ok(name):
    return bool(NAME_RE.match(name)) and ".." not in name


def split_row(line):
    """`| a | b \\| c |` -> ["a", "b | c"]."""
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|") and not text.endswith("\\|"):
        text = text[:-1]
    cells, cur, i = [], [], 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text) and text[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if text[i] == "|":
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(text[i])
        i += 1
    cells.append("".join(cur).strip())
    return cells


def table_above(lines, mark):
    """-> (header, rows) of the table directly above the mark; raises NoTable or Unusable (with the line)."""
    end = mark["line"] - 1                     # the mark's index; the table's last row is the line before it
    top = end
    while top > 0 and lines[top - 1].lstrip().startswith("|"):
        top -= 1
    if end - top < 2:
        raise NoTable("no table directly above the mark")
    seps = split_row(lines[top + 1])
    if not seps or not all(SEPARATOR_RE.match(c.replace(" ", "")) for c in seps):
        raise NoTable("no table directly above the mark (line %d is not a table's separator row)" % (top + 2))
    header = split_row(lines[top])
    seen = set()
    for h in header:
        if not h:
            raise Unusable(top + 1, "an empty header")
        if h in seen:
            raise Unusable(top + 1, "a duplicate header: %s" % h)
        seen.add(h)
    if len(seps) != len(header):
        raise Unusable(top + 2, "the separator row has %d cells, the header %d" % (len(seps), len(header)))
    rows = []
    for i in range(top + 2, end):
        cells = split_row(lines[i])
        if len(cells) != len(header):
            raise Unusable(i + 1, "the row has %d cell%s, the header %d" % (len(cells), "" if len(cells) == 1 else "s",
                                                                           len(header)))
        rows.append(cells)
    return header, rows


def canonical(header, rows):
    return [dict(zip(header, row)) for row in rows]


def serialise(table):
    return json.dumps(table, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def digest(table):
    return hashlib.sha256(serialise(table)).hexdigest()


def find(lines, block):
    """-> the mark with this block ID on the page, or None."""
    return next((m for m in marks(lines) if m["block"] == block), None)
