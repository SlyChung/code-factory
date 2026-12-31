"""shortorders.py -- v2.0.0 (part 4, K2): what a work order may say.

An order holds its requirements word for word (from its task, by --covers), its space, what it waits on, its risk, and a few words of
its own: what must be true when it is done, and the traps known there. It says what, never how, so a text that names a line, a function or
a file is refused, with the reason; a trap may name a file. The words of the requirements it covers pass, whatever they quote. The text and
the traps are board.order_words words at most (120), together. Standard library only.
"""
import os
import re
import subprocess

FILE = re.compile(r"(?<![\w/.@-])(?!(?i:node|vue|next|nuxt|react|express|three|d3)\.js\b|[A-Z]\w*\.js\b)(?:~?/)?(?:[\w.-]+/)*[\w-]+(?:\.(?:test|spec|d|config|template|min|module|stories|local))*\.(?:py|pyi|ipynb|js|mjs|cjs|jsx|ts|tsx|css|html|sql|sh|toml|yaml|yml|json|jsonl|md|txt|cfg|ini|csv|"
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
SECONDS = 20


class NotShort(ValueError):
    """The order's text says what an order does not."""


def lines_named(text):
    """Each line of a file a text names, as written."""
    return [m.group(0) for m in LINE.finditer(text) if m.group(0)[0] not in "lL" or m.group(0)[1:2].isdigit() or WHERE.search(text[:m.start()])]


def defined(folder, names):
    """Which of these names the space's code defines as a function or a class, by a keyword or by giving one to the name. A method some
    languages write with no keyword is not seen, nor is a name only called: `status` is a column, and res.status() another's. A space git
    cannot read: none."""
    if not folder or not names:
        return set()
    these = "(%s)" % "|".join(sorted(names))
    pattern = (r"\b(def|function|func|fun|fn|class)[[:space:]]+(\([^()]*\)[[:space:]]*)?%s\b|\b%s[[:space:]]*[:=][[:space:]]*(async[[:space:]]+)?(function\b|lambda\b|"
               r"\([^()]*\)[[:space:]]*=>|[[:alnum:]_]+[[:space:]]*=>)" % (these, these))
    try:
        got = subprocess.run(["git", "-C", folder, "grep", "-hoIE", pattern, "HEAD"], capture_output=True, text=True, errors="replace", timeout=SECONDS,
                             stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return {n for line in got.stdout.splitlines() for n in NAME.findall(line)} & set(names)


def functions(text, folder):
    """The functions, methods and classes a text names, in its order: one called, `parse(x)`; one written as code is and said to be one; or
    a name written as code is, that the space's code defines."""
    out = [m.group(1) for m in CALL.finditer(text)]
    text = FILE.sub(" ", text)                                              # store.json is no method of the store's
    for form, like in ((SAID, LIKE_CODE), (SAID_AFTER, A_FUNCTION)):       # "the OpenID method" is a way to sign in
        out += [n for n in (m.group(1) for m in form.finditer(text)) if like.search(n) or DOTTED.fullmatch(n) or "`%s`" % n in text]
    marked = {n for span in re.findall(r"`([^`]+)`", text) for n in NAME.findall(span)}
    names = {n: n for n in NAME.findall(text) if len(n) > 2 and (LIKE_CODE.search(n) or n in marked)}
    names.update({d: d.split(".")[-1] for d in DOTTED.findall(text)})
    known = defined(folder, set(names.values()))
    return list(dict.fromkeys(out + [n for n, last in names.items() if last in known]))


def check(text, traps, quoted=(), folder=None, most=120, his=False):
    """Refuse (NotShort) a text, or a trap, that names a line or a function, and a text that names a file. quoted: the words of the
    requirements the order covers, which may name anything. his: an order of a chore of the owner's, whose text says what he is to run, files
    and calls and all."""
    words = len((text or "").split()) + len((traps or "").split())
    if words > most:
        raise NotShort("the text and the traps are %d words, over board.order_words (%d): say what must be true when it is done; how is its room's to "
                       "decide, and what its space needs known is on the space's page" % (words, most))
    said = " ".join(quoted)
    lines = {m.group(0).lower() for m in LINE.finditer(said)}
    names_said = set(NAME.findall(said)) | set(re.findall(r"[A-Za-z_]\w*(?:\.\w+)+", said))
    for what, value, files in (("the text", text, his), ("a trap", traps, True)):
        value = " ".join((value or "").split())
        for quote in sorted({" ".join(q.split()) for q in quoted if q and q.strip()}, key=len, reverse=True):
            value = re.sub(r"(?<!\w)%s(?!\w)" % re.escape(quote), " ", value)
        line = next((x for x in lines_named(value) if x.lower() not in lines), None)
        if line:
            raise NotShort("%s names a line (%s): a line moves with the next order merged, and where the work goes is its room's to find; say what must "
                           "be true instead" % (what, line.strip()))
        named = [f for f in functions(value, folder) if f not in names_said] if not (his and what == "the text") else []
        if named:
            raise NotShort("%s names a function (%s): how it is built is its room's to decide; say what must be true instead%s" % (
                what, ", ".join(named[:3]), "" if files else ", or what goes wrong there, in --traps"))
        found = None if files else next((m.group(0) for m in FILE.finditer(value) 
                                               if not re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(m.group(0)), said)), None)
        if found:
            raise NotShort("the text names a file (%s): where the work goes is its room's to find; a file somebody has to beware of is a trap, --traps "
                           "\"<what goes wrong there>\"" % found)


def folder_of(config, name):
    space = (getattr(config, "spaces", None) or {}).get(name)
    return space["dir"] if space and os.path.isdir(space["dir"]) else None
