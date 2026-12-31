"""shortorders.py -- v2.0.0 (part 4, K2): what a work order may say.

An order holds its requirements word for word (from its task, by --covers), its space, what it waits on, its risk, and a few words of
its own: what must be true when it is done, and the traps known there. It says what, never how, so a text that names a line, a function or
a file is refused, with the reason; a trap may name a file. The words of the requirements it covers pass, whatever they quote. The text and
the traps are board.order_words words at most (120), together. Standard library only.
"""
import os
import re
import subprocess

ENDS = (r"(?:py|pyi|ipynb|js|mjs|cjs|jsx|ts|tsx|css|html|sql|sh|toml|yaml|yml|json|jsonl|md|txt|cfg|ini|csv|rs|go|java|kt|swift|c|h|cc|cpp|hpp|cs|rb|php|"
        r"lua|jl|vue|svelte)")
FILE = re.compile(r"(?<![\w/.@-])(?!(?i:node|vue|next|nuxt|react|express|three|d3)\.js\b|[A-Z]\w*\.js\b)(?:~?/)?(?:[\w.-]+/)*[\w-]+"
                  r"(?:\.(?:test|spec|d|config|template|min|module|stories|local))*\.%s\b(?![\w(]|\.\w)" % ENDS)
# a line past the ninth, or several, where a place is said: "line 3 of the receipt" and "the bill's line 12" are a product's own
LINE = re.compile(r"(?i)\blines?\s+(?:no\.?\s*|number\s+|#)?\d{2,}(?!/)|\blines\s+\d+\s*(?:-|to|and)\s*\d{2,}|(?<=\.)%s:\d+\b|#L\d+\b|(?<![\w-])L\d{2,}\b" % ENDS)
PLACE = re.compile(r"(?i)(?:^|[^\w\s'’]\s*|\b(?:at|on|in|of|to|by|see|and|or|from|near|after|around|before|runs|the|also|is|its)\s+)$")
CALL = re.compile(r"(?<![\w.])((?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*)\((?!(?i:s|es|ies|d|ed|ren|[\d\s,.]+)\))(?=([^)]*)\))")
SAID = re.compile(r"(?i)\b(def|function|method|func|class)\s+`?([A-Za-z_]\w*(?:\.\w+)*)")
SAID_AFTER = re.compile(r"(?i)\b([A-Za-z_]\w*(?:\.\w+)*)(`?)\s+(?:function|method)\b")
NAME = re.compile(r"[A-Za-z_]\w*")
CODE = re.compile(r"\w_\w|^[a-z]+[A-Z]")          # as code is written; PayPal and OpenID are products
CAMEL = re.compile(r"[a-z0-9][A-Z]")
DOTTED = re.compile(r"[A-Za-z_]\w+(?:\.\w{2,})+")
SECONDS = 20


class NotShort(ValueError):
    """The order's text says what an order does not."""


def lines_named(text):
    """The lines of a file a text names."""
    return [m.group(0) for m in LINE.finditer(text) if not m.group(0).lower().startswith("line") or PLACE.search(text[:m.start()])]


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
    """The functions, methods and classes a text names, in its order: one called, `tick()` or `parse_row(x)`; one written as code is and said
    to be one; or a name written as code is, that the space's code defines. A plain word with a remark in brackets, `Weight(kg)`, and one in
    backticks, `status`, are no function's."""
    out = [m.group(1) for m in CALL.finditer(text) if not m.group(2).strip() or CODE.search(m.group(1)) or DOTTED.fullmatch(m.group(1))]
    text = FILE.sub(" ", text)                                              # store.json is no method of the store's
    for word, name in SAID.findall(text):
        if CODE.search(name) or DOTTED.fullmatch(name) or word.lower() == "class" and CAMEL.search(name):
            out.append(name)
    out += [name for name, tick in SAID_AFTER.findall(text) if CODE.search(name) or DOTTED.fullmatch(name) or tick and name.islower()]
    names = {n: n for n in NAME.findall(text) if CODE.search(n)}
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
