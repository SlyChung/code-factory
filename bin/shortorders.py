"""shortorders.py -- v2.0.0 (part 4, K2): what a work order may say.

An order holds its requirements word for word (from its task, by --covers), its space, what it waits on, its risk, and a few words of
its own: what must be true when it is done, and the traps known there. It says what, never how, so a text that names a line, a function or
a file is refused, with the reason; a trap may name a file. The words of the requirements it covers pass, whatever they quote. The text and
the traps are board.order_words words at most (120), together. Standard library only.
"""
import os
import re
import subprocess

FILE = re.compile(r"(?<![\w/.@-])(?!(?i:node|vue|next|nuxt|react|express|three|d3)\.js\b|[A-Z]\w*\.js\b)(?:~?/)?(?:[\w.-]+/)*[\w-]+(?:\.[\w-]+)*\.(?:py|pyi|ipynb|js|mjs|cjs|jsx|ts|tsx|css|html|sql|sh|toml|yaml|yml|json|jsonl|md|txt|cfg|ini|csv|"
                  r"rs|go|java|kt|swift|c|h|cc|cpp|hpp|cs|rb|php|lua|jl|vue|svelte)\b(?![\w(]|\.\w)")
LINE = re.compile(r"(?i)\blines?\s+(?:no\.?\s*|number\s+|#)?\d+|(?<=\.)[A-Za-z]{1,5}:\d+\b|#L\d+\b|(?<![\w-])L\d{2,}\b")
WHERE = re.compile(r"(?i)(?:^|[^\w\s'’]\s*|\b(?:at|on|in|of|to|by|see|and|or|from|near|after|around|before|runs|the|also|is|its)\s+)$")      # not "address line 2", "the bill's line 3"
CALL = re.compile(r"(?<![\w.])((?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*)\((?!(?i:s|es|ies|d|ed|ren|[\d\s,.]+)\))(?=[^)]*\))")
SAID = re.compile(r"(?i)\b(?:def|function|method|func|class)\s+`?([A-Za-z_]\w*(?:\.\w+)*)")
SAID_AFTER = re.compile(r"(?i)\b([A-Za-z_]\w*(?:\.\w+)*)`?\s+(?:function|method)\b")
NAME = re.compile(r"[A-Za-z_]\w*")
LIKE_CODE = re.compile(r"\w_\w|[a-z0-9][A-Z]")
A_FUNCTION = re.compile(r"\w_\w|^[a-z]+[A-Z]")
DOTTED = re.compile(r"[A-Za-z_]\w+(?:\.\w{2,})+")
NOT_CODE = ("md", "txt", "sql", "json", "jsonl", "csv", "html", "css", "toml", "yaml", "yml")
BEFORE_A_TABLE = {"into", "table", "exists", "references", "update", "from", "join", "on", "view", "index"}
SECONDS = 20


class NotShort(ValueError):
    """The order's text says what an order does not."""


def lines_named(text):
    """Each line of a file a text names, as written."""
    return [m.group(0) for m in LINE.finditer(text) if m.group(0)[0] not in "lL" or m.group(0)[1:2].isdigit() or WHERE.search(text[:m.start()])]


def defined(folder, names, called=True):
    """Which of these names the space's code has as a function or a class: one defined by a keyword, one a function is given to, one with a
    body after it, or (called) one that is called; not a table a query names, `into sales(day)`. A space git cannot read: none."""
    if not folder or not names:
        return set()
    these, words = "(%s)" % "|".join(sorted(names)), r"([[:alpha:]]+[[:space:]]+)?"
    pattern = (r"\b(def|function|func|fun|fn|class)[[:space:]]+%s\b|\b%s[[:space:]]*[:=][[:space:]]*(async[[:space:]]+)?(function\b|lambda\b|\([^()]*\)[[:space:]]*=>|"
               r"[[:alnum:]_]+[[:space:]]*=>)|%s\b%s\(%s" % (these, these, words, these, "" if called else r"[^()]*\)[^().;]*\{[[:space:]]*$"))
    try:
        got = subprocess.run(["git", "-C", folder, "grep", "-hoIE", pattern, "HEAD", "--", ".", *(":(exclude)*." + e for e in NOT_CODE)], capture_output=True,
                             text=True, errors="replace", timeout=SECONDS, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return set()
    out = set()
    for line in got.stdout.splitlines():
        found = NAME.findall(line)
        if not (called and len(found) == 2 and line.endswith("(") and found[0].lower() in BEFORE_A_TABLE):
            out |= set(found)
    return out & set(names)


def functions(text, folder):
    """The functions, methods and classes a text names, in its order: one called, `parse(x)`; one written as code is and said to be one; or
    a name written as code is, that the space's code has as one."""
    out = [m.group(1) for m in CALL.finditer(text)]
    for form, like in ((SAID, LIKE_CODE), (SAID_AFTER, A_FUNCTION)):       # "the OpenID method" is a way to sign in
        out += [n for n in (m.group(1) for m in form.finditer(text)) if like.search(n) or DOTTED.fullmatch(n) or "`%s`" % n in text]
    marked = {n for span in re.findall(r"`([^`]+)`", text) for n in NAME.findall(span)}
    names = [n for n in NAME.findall(text) if len(n) > 2 and (LIKE_CODE.search(n) or n in marked)]
    dotted = {d: d.split(".")[-1] for d in DOTTED.findall(text)}
    like = {n for n in names if LIKE_CODE.search(n)}
    known = defined(folder, like) | defined(folder, (set(names) | set(dotted.values())) - like, called=False)      # `status` is a column, and res.status() a call
    return list(dict.fromkeys(out + [n for n in names if n in known] + [d for d, last in dotted.items() if last in known]))


def check(text, traps, quoted=(), folder=None, most=120, his=False):
    """Refuse (NotShort) a text, or a trap, that names a line or a function, and a text that names a file. quoted: the words of the
    requirements the order covers, which may name anything. his: an order of a chore of the owner's, whose text says what he is to run, files
    and calls and all."""
    words = len((text or "").split()) + len((traps or "").split())
    if words > most:
        raise NotShort("the text and the traps are %d words, over board.order_words (%d): say what must be true when it is done; how is its room's to "
                       "decide, and what its space needs known is on the space's page" % (words, most))
    said = " ".join(quoted)
    lines, files_said = set(lines_named(said)), {m.group(0) for m in FILE.finditer(said)}
    names_said = set(NAME.findall(said)) | set(re.findall(r"[A-Za-z_]\w*(?:\.\w+)+", said))
    for what, value, files in (("the text", text, his), ("a trap", traps, True)):
        value = " ".join((value or "").split())
        for quote in sorted({" ".join(q.split()) for q in quoted if q and q.strip()}, key=len, reverse=True):
            value = value.replace(quote, " ")
        line = next((x for x in lines_named(value) if x not in lines), None)
        if line:
            raise NotShort("%s names a line (%s): a line moves with the next order merged, and where the work goes is its room's to find; say what must "
                           "be true instead" % (what, line.strip()))
        named = [f for f in functions(value, folder) if f not in names_said] if not (his and what == "the text") else []
        if named:
            raise NotShort("%s names a function (%s): how it is built is its room's to decide; say what must be true instead%s" % (
                what, ", ".join(named[:3]), "" if files else ", or what goes wrong there, in --traps"))
        found = None if files else next((m.group(0) for m in FILE.finditer(value) 
                                               if not any(("/" + f).endswith("/" + m.group(0)) for f in files_said)), None)
        if found:
            raise NotShort("the text names a file (%s): where the work goes is its room's to find; a file somebody has to beware of is a trap, --traps "
                           "\"<what goes wrong there>\"" % found)


def folder_of(config, name):
    space = (getattr(config, "spaces", None) or {}).get(name)
    return space["dir"] if space and os.path.isdir(space["dir"]) else None
