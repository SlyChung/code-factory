"""importline.py -- v18.1 (K2): one reading of an agent's import line, for the whole kit. Standard library only.

Claude Code's documentation (https://code.claude.com/docs/en/memory, "Import additional files"): an import is `@path`;
"Both relative and absolute paths are allowed. Relative paths resolve relative to the file containing the import, not
the working directory." Its examples import `@~/...` from the home directory. A path ends at the first space unless
the space is escaped with a backslash; a path wrapped in quotes is not imported at all.

The kit writes the absolute form (`factory init`, `factory new`); a check reads any spelling of the same file as the
same import. Read by fleetkit's `first_line` check (the plan's "already as asked" and `factory verify`), fleetagent's
own read-back of the line it wrote, and the write fence's guard of a crew repository's import line.
"""
import os
import re

AT = re.compile(r"(?:^|(?<=\s))@")


def is_import(line):
    """A line that is an import: it starts with @ and names a path (never a quoted one)."""
    return path_of(line) is not None


def path_of(line):
    """The path an import line names, as written (escaped spaces read as spaces), or None when it is no import."""
    if not isinstance(line, str) or not line.startswith("@"):
        return None
    raw, out, i = line[1:], [], 0
    if raw[:1] in ('"', "'"):
        return None
    while i < len(raw):
        c = raw[i]
        if c == "\\" and raw[i + 1:i + 2] == " ":
            out.append(" ")
            i += 2
            continue
        if c.isspace():
            break
        out.append(c)
        i += 1
    return "".join(out) or None


def imports(lines):
    """Every import Claude Code would read in these lines, wherever it sits on a line (the documentation's own example
    is a sentence: "See @README for ..."): an @ at the start of a line or after whitespace, so never an address; never
    inside a code span or a fenced code block, never a quoted path (the review of #34, item 3). -> [path, ...]"""
    out, fence = [], None
    for line in lines:
        mark = next((m for m in ("```", "~~~") if line.lstrip().startswith(m)), None)   # #34's follow-up 2: ~~~ too
        if mark and fence in (None, mark):
            fence = None if fence else mark
            continue
        if fence:
            continue
        text = re.sub(r"`[^`]*`", lambda m: " " * len(m.group(0)), line)
        for m in AT.finditer(text):
            p = path_of(text[m.start():])
            if p is not None:
                out.append(p)
    return out


def target(line, holder):
    """The real file an import line in `holder` (the file that holds it) names, or None when it is no import."""
    p = path_of(line)
    if p is None:
        return None
    if p == "~" or p.startswith("~/"):
        p = os.path.expanduser(p)
    if not os.path.isabs(p):
        p = os.path.join(os.path.dirname(os.path.abspath(holder)), p)
    return os.path.realpath(p)


def same(holder, got, want):
    """True when the line `got`, read in `holder`, is what `want` asks: for an import, an import of the same real file,
    which exists; for anything else, the same text."""
    if not is_import(want):
        return got == want
    found = target(got, holder)
    return found is not None and os.path.isfile(found) and found == target(want, holder)
