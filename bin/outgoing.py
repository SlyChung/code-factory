"""outgoing.py -- v2.0.0 (part 5): what the kit reads in a text before it leaves the factory. Standard library only.

refusal(config, text) -> None, or one line naming the kind of thing found, never the thing: a secret (by its shape, or
one of the values in the factory's own secret and .env files), a person's address or number, a host's address, a path
into a home or data folder, rows of data. It reads shapes and known values: a secret spelled out in words, or a person
named in a sentence, passes. What must not leave is best not written in a task or a question at all.
"""
import codecs
import contextlib
import fnmatch
import ipaddress
import os
import re
import shlex
import stat
import threading
import urllib.parse

import closing
import never_served

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?<![\w.+-])(?:\+\d{1,3}[ .-]?(?:\(?\d{1,4}\)?[ .-]?){2,4}\d{2,4}|\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4})(?![\w-])")
IPV4_RE = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w]|\.\d)")
IPV6_RE = re.compile(r"(?<![\w:.])[0-9A-Fa-f:]*:[0-9A-Fa-f:]*:[0-9A-Fa-f:.]*")
HOME_RE = re.compile(r"(?<![\w.-])/(?:home|Users)/[^\s/]+|(?<![\w/.])/root(?![\w-])|(?<![\w/])~\w*/|\b[A-Za-z]:\\(?i:users)\\")
SECRET_NAME = re.compile(r"pass|secret|token|key|credential|dsn|auth|salt|pwd", re.I)
ENV_LINE = re.compile(r"\s*(?:export\s+)?([\w.-]+)\s*[=:]\s*(.*?)\s*$")
ESCAPE = re.compile(r"\\(x[0-9A-Fa-f]{1,2}|u\{[0-9A-Fa-f]{1,6}\}|u[0-9A-Fa-f]{1,4}|U[0-9A-Fa-f]{1,8}|[0-7]{1,3}|.)", re.S)
ENV_FILES = [("" if n.startswith(".") else dot) + n for n in never_served.NEVER_NAMES if "env" in n for dot in ("", ".")]
NO_SECRETS = (".example", ".sample", ".template",       # ... none in it, or none that can be read: encrypted, or an editor's
              ".gpg", ".age", ".enc", ".asc", ".swp", ".swo", ".swn")
NOT_OURS = (".git", "node_modules", "site-packages", "__pycache__")       # folders of others' code, which no walk goes into
READ_MOST = 4 * 1024 * 1024              # bytes of one secret file: a longer one counts as one that cannot be read


class Unread(str):
    """A reason that may be over by the next time: whoever asked asks again."""


def _env_files(folder, names=None):
    """The .env files at the top of a folder, whatever the case of their names."""
    try:
        return {os.path.join(folder, n) for n in (os.listdir(folder) if names is None else names)
                if any(fnmatch.fnmatchcase(n.lower(), p) for p in ENV_FILES)}
    except OSError:
        return set()


def _and_each_in(folder):
    """A folder and each folder in it, a hidden one or a link too; os.path.isdir says no of an odd link, and never raises."""
    try:
        return [folder] + [p for p in (os.path.join(folder, n) for n in os.listdir(folder)) if os.path.isdir(p)]
    except OSError:
        return [folder]


def _may_hold(path):
    """Whether a file so named may hold a secret: not a sample, not a folder or a link to nothing; one that cannot be looked at may."""
    if path.lower().endswith(NO_SECRETS):
        return False
    try:
        return stat.S_ISREG(os.stat(path).st_mode)
    except PermissionError:
        return True
    except OSError:
        return False


def secret_files(config):
    """The factory's own files of secrets: the owner's records, the .env files at the top of the root and of the tools folder and
    of each folder in that, and every .env file anywhere in an agent's folder: a space may be any way down in one.
    -> {path: whether what it holds must be known: not of one further down than a space or a folder in an agent's, any test's own}"""
    owned = [config.tracker.get("key_file"), config.monitor.get("front_door_secret_file"), config.mcp.get("secret_file")]
    near, down = {config.at_root(p) for p in owned if p}, set()
    tops = [config.root] + _and_each_in(config.at_root(config.layout["tools_dir"])) + [s["dir"] for s in config.spaces.values()]
    tops += _and_each_in(os.path.join(config.at_root(config.layout["tools_dir"]), "copies"))[1:]          # what orders' copies held (copies.note_env)
    import order_copies                          # v2.0.0 (part 3): each order's own copy, where its room works now
    with contextlib.suppress(OSError):
        for space in os.scandir(order_copies.top(config)):
            tops += _and_each_in(space.path)[1:]
            for at, names, files in os.walk(space.path):
                names[:] = [n for n in names if n not in NOT_OURS]
                down |= _env_files(at, files)
    for a in config.agents.values():
        for folder in map(config.at_root, [a["dir"]] + list(a.get("also_dirs") or ())):
            tops += _and_each_in(folder)         # a link in it is followed here, and never by the walk
            for at, names, files in os.walk(folder):
                names[:] = [n for n in names if n not in NOT_OURS]
                down |= _env_files(at, files)
    for top in tops:
        near |= _env_files(top)
    return {p: p in near for p in sorted(near | down) if _may_hold(p)}


def _escaped(m):
    code = m.group(1)
    if code[0] in "xuU" and len(code) > 1 or code[0] in "01234567":
        n = int(code[1:].strip("{}"), 16) if code[0] in "xuU" else int(code, 8)
        return chr(n) if n < 0x110000 else m.group()
    return {"t": "\t", "r": "\r", "n": "\n", "a": "\a", "b": "\b", "f": "\f", "v": "\v", "e": "\x1b"}.get(code, code)


def _readings(value, rest):
    """What a setting's value may be, as one program or another reads the file: as it stands, as a shell's word, to the
    first quote or to the first not escaped (which may be lines below), with its escapes undone; and each line of a long
    one. rest: the value and what follows it."""
    if value.startswith("$'"):                    # a shell's other way to quote
        value, rest = value[1:], rest[1:]
    found = {re.split(r"\s+#", value)[0], value.split("#")[0]}
    word = shlex.shlex(rest, posix=True, punctuation_chars=True)
    word.whitespace_split, word.commenters = True, ""
    try:
        found.add(word.get_token() or "")
    except ValueError:                            # a quote that never closes
        pass
    if value[0] in "\"'`":
        quote = value[0]
        found |= {value[1:value.index(quote, 1)]} if quote in value[1:] else set()
        long = re.match(r"%s((?:\\.|[^\\%s])*)%s" % (quote, quote, quote), rest, re.S)
        if long:
            found.add(long.group(1))
    found |= {re.sub(r"\\(.)", r"\1", v, flags=re.S) for v in found} | {ESCAPE.sub(_escaped, v) for v in found}
    found |= {line for v in found for line in v.replace("\\r", "").replace("\\n", "\n").splitlines()}
    return sorted(v.strip() for v in found)


def _text(path):
    """What such a file says, in whatever it is written. OSError when that cannot be told."""
    with open(path, "rb") as h:
        raw = h.read(READ_MOST + 1)
    marked = raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    if len(raw) > READ_MOST or b"\0" in raw and not marked:
        raise OSError("%s is too long, or no text" % path)
    try:
        return raw.decode("utf-16" if marked else "utf-8-sig")
    except UnicodeDecodeError:
        if marked:
            raise OSError("%s is no text" % path) from None
        return raw.decode("latin-1")


PLAIN = re.compile(r"(?:[a-z][a-z0-9+.-]*://)?[\w.-]*:\d+(?:/[a-z/._-]*)?|[a-z][a-z0-9+.-]*://[\w.-]+(?:/[a-z/._-]*)?|/[a-z0-9._/-]+")


def secrets(path):
    """Of _values, those that are secrets by the setting's name, or an address's password: the ones a file must not hold on their account
    alone. A host, a port or a folder is none, whatever its setting is called, and so is a short plain word."""
    return [v for v in _values(path, named=True) if len(v) >= 8 and not PLAIN.fullmatch(v) and not (v.isalpha() and len(v) < 16)]


def _values(path, named=False):
    """The values in one such file worth looking for: each of a setting named like a secret, else a long mixed one; a
    file of one bare line is that line. named: no value of a setting named otherwise. OSError when it cannot be read."""
    whole = _text(path).splitlines()
    lines = [s for s in whole if s.strip() and not s.lstrip().startswith("#")]
    for at, line in enumerate(whole):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = ENV_LINE.match(line)
        a_setting = m and m.group(2).strip("=") and re.match(r"[A-Za-z_]", m.group(1)) and _env_files("", [os.path.basename(path)])
        if len(lines) == 1 and len(line.strip()) >= 6 and not (named and a_setting):
            yield line.strip()
        name, value = m.groups() if m else ("", line.strip())       # a line that reads as no setting is itself looked for
        if not value:
            continue
        more = [(m.group(1), m.group(2)) for m in re.finditer(r"[\s;&]([\w.-]+)=(?=(\S.*))", value)]     # A=1 B=2, as a shell has it
        for name, value in [(name, value)] + more:
            for value in _readings(value, "\n".join([value] + whole[at + 1:at + 200])):
                if SECRET_NAME.search(name) and len(value) >= 6 or (
                        not (named and name) and len(value) >= 12 and re.search(r"\d", value) and re.search(r"[A-Za-z]", value)):
                    yield value
                inside = re.search(r"://[^\s/:@]*:([^\s/@]{6,})@", value)   # an address with its password in it
                if inside:
                    yield inside.group(1)
                    yield urllib.parse.unquote(inside.group(1))


def rows(text):
    """Three lines running that read as rows of data: the same three or more separators in each, and a digit."""
    for mark in "|\t;,":
        run, last = 0, None
        for line in text.splitlines():
            n = line.count(mark) if any(c.isdigit() for c in line) else 0
            run = 0 if n < 3 else run + 1 if n == last else 1
            last = n
            if run >= 3:
                return True
    return len(re.findall(r'^\s*[\[{]\s*"', text, re.M)) >= 2


def _ipv6(text):
    for m in IPV6_RE.finditer(text):
        found = m.group().rstrip(".")
        found = found if found.endswith("::") else found.rstrip(":")
        try:
            ipaddress.IPv6Address(found)
        except ValueError:
            continue
        if any(c.isdigit() for c in found) and len([g for g in found.split(":") if g]) >= 2 or found == "::1":
            return True                          # not a::b, which is code
    return False


_LOOK = threading.local()


@contextlib.contextmanager
def one_look():
    """The factory's files of secrets are found and read once for every text judged in here: a room may be large."""
    _LOOK.kept = {}
    try:
        yield
    finally:
        del _LOOK.kept


def _known(config):
    """[(a file of secrets, its values, or None where what it holds must be known and is not)]."""
    kept = getattr(_LOOK, "kept", None)
    if kept is not None and config.root in kept:
        return kept[config.root]
    found = []
    for path, must in secret_files(config).items():
        try:
            found.append((path, set(_values(path))))
        except FileNotFoundError:
            continue
        except OSError:                           # what it holds is not known, so neither is whether a text does
            if must:
                found.append((path, None))
    if kept is not None:
        kept[config.root] = found
    return found


def refusal(config, text, code=False):
    """code: the text is the kit's code, or about it, for bin/kitreport.py, which reads addresses, of mail or of a host, and paths itself, by what
    the public kit may say: 127.0.0.1, or ~/.claude. There three lines of arguments are no rows either."""
    for path, values in _known(config):
        if values is not None and any(value in text for value in values):
            return "a value kept in one of the factory's secret files"
        if values is None:
            return Unread("what may be a secret, as one of the factory's secret files cannot be read (%s)"
                          % os.path.relpath(path, config.root))
    if not code and EMAIL_RE.search(text):
        return "an email address"
    if closing.reads_as_secret(text):
        return "something that reads as a key, a token or a password"
    if not code and (IPV4_RE.search(text) or _ipv6(text)):
        return "a host's address"
    for host in [] if code else [config.monitor.get("public_host")] + list(config.mcp.get("public_hosts") or ()):       # kitreport.names has them
        host = re.sub(r":(?:\d+|\*)$", "", host) if isinstance(host, str) else ""
        if host and (host.lower() in text.lower() if "." in host else re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(host), text, re.I)):
            return "the address of one of the factory's own servers"
    if PHONE_RE.search(text):
        return "a phone number"
    folders = {config.root, os.path.realpath(config.root), config.at_root(config.data_dir),
               os.path.realpath(config.at_root(config.data_dir)), os.path.expanduser("~")}
    data = os.path.relpath(os.path.realpath(config.at_root(config.data_dir)), os.path.realpath(config.root))
    if not code and HOME_RE.search(text) or any(len(f) > 3 and f in text for f in folders) or not data.startswith("..") and data != "." and (
            re.search(r"(?:(?<![\w./-])|(?<![\w.])\./)%s/[\w.-]" % re.escape(data), text)):       # as the project's own paths go
        return "a path into this machine's folders"
    if not code and rows(text):
        return "rows of data"
    return None
