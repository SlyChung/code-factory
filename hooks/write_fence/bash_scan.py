"""
bash_scan.py -- a best-effort reader of Bash command text for the factory's write fence.

What it is for
    The fence's rule says it plainly: "Bash sees command text, not the files a command
    opens." (decision.py below is the fence's hook.py, which took over its role.) This module reads the command text and reports the
    paths that text NAMES as things to be read, written, created, deleted or searched.
    decision.py then puts each named path through the same rules the file tools get.

What it is not
    It is not containment and does not claim to be. It cannot see what a script, a
    interpreter, a build tool or a shell function opens. It reads text, so anything
    computed at run time ($VAR, $(...), a path built inside a program) is invisible or
    is reported as UNRESOLVED. Context hygiene and blast radius, not containment.

Where it sits
    Pure logic plus two file-system lookups (glob expansion and directory tests) so a
    wildcard is checked against the files it would really match. No writes, no
    subprocess, standard library only. Called by decision.py; never called by an agent.

What it reports
    Access      a path the text names, with an operation:
                  read / write / create / modify / delete   (write-like ones are checked
                  as writes), search (a recursive walk), list (a directory listing),
                  maybe_read (an operand of a command it does not understand; decision.py
                  only cares when the path lands inside the vault).
                Two fields added in stage (a3), both plain facts about the text: `move_to` on the
                delete an `mv` performs on its source (where the move sends it, so decision.py can
                tell filing a letter into an own handled/ from deleting it), and `makes_directory`
                for `mkdir` and `install -d` (so decision.py can tell creating a mailbox directory
                from creating a file that happens to have that name), and `via_stream` for a write fed
                from a stream (a redirection, a heredoc, tee, sponge, dd of=), so decision.py can refuse a
                shell redirect into a CLAUDE.md (stage a4, a3.7: narrowed, not closed).
    Unresolved  something that WOULD be a write or an execution but whose target the
                text does not fix (a variable, a substitution, xargs input, a shell
                or an interpreter reading its code from a pipe, inline code that runs
                code it builds or decodes: exec(, eval(, fromhex, b64decode). decision.py
                refuses these for every agent, with a message that names the cause.
    Seen        every simple command the text runs, wrappers and nested ones included: its
                name, the directory it runs in, its words after quote removal, the variable
                assignments before it, and whether a word or a redirection holds a run-time
                value. A statement that only assigns is a Seen with no name. The read hook
                holds the vault's Bash to an allowed list with these, and the fence reads the
                assignments (V5, and the v10 review).
"""

import glob
import itertools
import os
import re
from dataclasses import dataclass, field

MAX_DEPTH = 6
MAX_GLOB_MATCHES = 2000
MAX_COMMAND_LENGTH = 200000

WRITE_LIKE_OPERATIONS = ("write", "create", "modify", "delete")
TABLE_INSTALL = "factory table install destination"   # v17.7: the note on the one write that may replace a generated file


# ---------------------------------------------------------------------------
# what the scanner hands back
# ---------------------------------------------------------------------------

@dataclass
class Access:
    """One path the command text names, resolved against the working directory it will run in."""
    operation: str
    path: str
    note: str
    recursive: bool = False
    pathlike: bool = True
    forgiving_links: bool = False   # True when the operation acts on a link itself, not its target
    move_to: list = None            # for the delete an `mv` performs on its SOURCE: the paths the move sends it to (None: not a move)
    makes_directory: bool = False   # True for `mkdir` and `install -d`: the created path is a directory, not a file
    via_stream: bool = False        # True when the write is fed from a stream: a redirection (>, >>, heredoc), tee, sponge, dd of=
    by_git: bool = False            # True for what `git mv` moves (v2.0.0, part 4)


@dataclass
class Unresolved:
    """A write or execution whose target the text does not fix."""
    operation: str
    note: str


@dataclass
class Seen:
    """One simple command the text runs."""
    name: str               # "" for a statement that only assigns
    cwd: str
    args: list              # the words after the name, after quote removal
    assigned: bool = False  # VAR=value words before the name
    expanded: bool = False  # a word or a redirection holds a variable, a substitution or another run-time value
    assignments: list = field(default_factory=list)  # the VAR=value words before the name, after quote removal
    word: str = ""          # the command word as written, after quote removal: `name` is its base name (v12)
    worked_out: list = field(default_factory=list)   # for each of args, whether it holds a run-time value (v21.4)
    text: bool = False      # a string in inline code that starts no process (v2.0.0)


@dataclass
class Scan:
    """Everything one command line names. Built by scan_command."""
    accesses: list = field(default_factory=list)
    unresolved: list = field(default_factory=list)
    commands: list = field(default_factory=list)


class Unparsable(Exception):
    """The command text could not be tokenised at all. decision.py refuses these."""


# ---------------------------------------------------------------------------
# lexing: text -> commands
# ---------------------------------------------------------------------------

@dataclass
class Word:
    """One shell word after quote removal. `pattern` keeps unquoted wildcards live and quoted ones escaped."""
    text: str
    pattern: str
    raw: str
    expanded: bool      # holds a variable, substitution or other run-time value we could not resolve
    has_glob: bool
    has_brace: bool


@dataclass
class Redirect:
    """One redirection: its operator and the word it points at (None for fd duplication)."""
    operator: str
    target: Word


@dataclass
class Command:
    """One simple command: words, redirections, and anything nested inside it."""
    words: list = field(default_factory=list)
    redirects: list = field(default_factory=list)
    nested: list = field(default_factory=list)      # texts of $(...), backticks, <(...)
    heredoc: str = None
    herestring: str = None
    piped_in: bool = False


WHITESPACE = " \t\r"
OPERATOR_CHARS = ";&|<>()\n"
REDIRECT_OPERATORS = ["&>>", "&>", ">>", ">|", ">&", ">", "<<<", "<<-", "<<", "<&", "<>", "<"]
GLOB_CHARS = "*?["
PRIVATE_BRACE = {"{": "", "}": "", ",": ""}
PRIVATE_BRACE_BACK = {value: key for key, value in PRIVATE_BRACE.items()}


class Lexer:
    """
    Turns shell text into Command objects.

    It understands quotes, escapes, $(...) and backticks (their inner text is kept for
    a recursive scan), redirections, here-documents, comments and the separators
    ; & && | || newline ( ). It does not understand aliases, functions, arrays,
    process-substitution output or anything a shell does at run time.
    """

    def __init__(self, text, home):
        self.text = text
        self.home = home
        self.index = 0
        self.commands = []
        self.current = Command()
        self.pending_heredocs = []
        self.in_double_bracket = False
        # depth counters for the three block shapes that have no other balance check: a bare `( ... )` command
        # group (as opposed to `((...))` arithmetic, `$(...)` and `<(...)`/`>(...)`, all of which are consumed
        # whole by their own reader and never reach these counters), a `{ ... }` command group, and `if ... fi`.
        # Checked once, at the end of `run` -- a positive count there is an opener with no matching closer.
        self.paren_group_depth = 0
        self.brace_group_depth = 0
        self.if_depth = 0

    # -- top level ---------------------------------------------------------

    def run(self):
        size = len(self.text)
        while self.index < size:
            char = self.text[self.index]

            if char in WHITESPACE:
                self.index += 1
            elif char == "\\" and self.text[self.index:self.index + 2] == "\\\n":
                self.index += 2
            elif char == "#" and self.at_word_start():
                self.skip_comment()
            elif char == "\n":
                self.index += 1
                self.end_command(piped=False)
                self.read_heredoc_bodies()
            elif char in ";()":
                if char == "(" and self.text[self.index:self.index + 2] == "((" and not self.current.words:
                    self.skip_arithmetic_command()
                    continue
                if char == "(":
                    self.paren_group_depth += 1
                elif char == ")":
                    self.paren_group_depth -= 1
                self.index += 1
                if char == ";" and self.text[self.index:self.index + 1] == ";":
                    self.index += 1
                self.end_command(piped=False)
            elif char == "|":
                self.index += 1
                if self.text[self.index:self.index + 1] in ("|", "&"):
                    self.index += 1
                    self.end_command(piped=False)
                else:
                    self.end_command(piped=True)
            elif char == "&":
                if self.text[self.index:self.index + 2] in ("&>",):
                    self.read_redirect()
                else:
                    self.index += 1
                    if self.text[self.index:self.index + 1] == "&":
                        self.index += 1
                    self.end_command(piped=False)
            elif char in "<>":
                self.read_redirect()
            else:
                word = self.read_word()
                self.current.words.append(word)
                self.watch_double_bracket(word)
                self.watch_blocks(word)

        self.end_command(piped=False)
        # A `( ... )` or `{ ... }` command group, or an `if` with no matching `fi`, that never closed: the text
        # is not shell no shell could run as written, so it is refused rather than silently read as something
        # smaller than what it says. (Brace RANGES and brace EXPANSIONS, `{1..5}` and `{a,b}`, never reach this
        # counter: they are embedded inside a single word, never a standalone `{` or `}` word of their own, and
        # are caught separately, as oversized, at read_word's brace handling below.)
        if self.paren_group_depth > 0:
            raise Unparsable("unterminated ( ... ) group")
        if self.brace_group_depth > 0:
            raise Unparsable("unterminated { ... } group")
        if self.if_depth > 0:
            raise Unparsable("if without matching fi")
        return self.commands

    def at_word_start(self):
        return self.index == 0 or self.text[self.index - 1] in WHITESPACE + "\n;&|("

    def skip_comment(self):
        newline = self.text.find("\n", self.index)
        self.index = len(self.text) if newline == -1 else newline

    def skip_arithmetic_command(self):
        # ((...)) is arithmetic, and its > and < are comparisons, not redirections.
        depth = 0
        while self.index < len(self.text):
            char = self.text[self.index]
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    self.index += 1
                    return
            self.index += 1
        raise Unparsable("unterminated (( ... ))")

    def end_command(self, piped):
        if self.current.words or self.current.redirects or self.current.nested:
            self.commands.append(self.current)
        self.current = Command(piped_in=piped)
        self.in_double_bracket = False

    def watch_double_bracket(self, word):
        only_reserved_before = all(earlier.raw in RESERVED_WORDS or earlier.raw in TIME_OPTIONS for earlier in self.current.words[:-1])
        if word.raw == "[[" and only_reserved_before:
            self.in_double_bracket = True
        elif word.raw == "]]":
            self.in_double_bracket = False

    def watch_blocks(self, word):
        """
        Depth for the two remaining unclosed-block shapes (the third, `( ... )`, is tracked directly in `run`
        where the operator characters are seen). `{` and `}` reach here as a WORD only when written with the
        mandatory surrounding whitespace bash requires for a command group (`{ cmd; }`); a brace expansion or
        range (`{a,b}`, `{1..5}`) is glued to the rest of its word with no whitespace and never produces a bare
        `{` or `}` word, so it never touches this counter (it is caught separately, as oversized, in read_word).
        Only a word in COMMAND-START position counts, the same test watch_double_bracket uses for `[[`: every
        word before it in the current command is itself a reserved word (`!`, `time`, ...), so `echo if` or
        `echo {` (an argument, not a keyword) does not.
        """
        only_reserved_before = all(earlier.raw in RESERVED_WORDS or earlier.raw in TIME_OPTIONS for earlier in self.current.words[:-1])
        if not only_reserved_before:
            return
        if word.raw == "{":
            self.brace_group_depth += 1
        elif word.raw == "}":
            self.brace_group_depth -= 1
        elif word.raw == "if":
            self.if_depth += 1
        elif word.raw == "fi":
            self.if_depth -= 1

    # -- words -------------------------------------------------------------

    def read_word(self):
        text = []
        pattern = []
        raw_start = self.index
        state = {"expanded": False, "has_glob": False, "has_brace": False}
        size = len(self.text)

        def add(char, quoted):
            text.append(char)
            if quoted and char in GLOB_CHARS:
                pattern.append("[" + char + "]")
            elif quoted and char in PRIVATE_BRACE:
                pattern.append(PRIVATE_BRACE[char])
            else:
                pattern.append(char)
                if not quoted and char in GLOB_CHARS:
                    state["has_glob"] = True
                if not quoted and char == "{":
                    state["has_brace"] = True

        while self.index < size:
            char = self.text[self.index]

            if char in WHITESPACE or char in OPERATOR_CHARS:
                # A process substitution <( or >( belongs to the word, not the operators.
                if char in "<>" and self.text[self.index + 1:self.index + 2] == "(" and self.index == raw_start:
                    self.read_process_substitution(state, add)
                    continue
                break

            if char == "\\":
                if self.index + 1 >= size:
                    self.index += 1
                    continue
                following = self.text[self.index + 1]
                if following == "\n":
                    self.index += 2
                else:
                    add(following, True)
                    self.index += 2
            elif char == "'":
                end = self.text.find("'", self.index + 1)
                if end == -1:
                    raise Unparsable("unterminated single quote")
                for inner in self.text[self.index + 1:end]:
                    add(inner, True)
                self.index = end + 1
            elif char == '"':
                self.read_double_quoted(state, add)
            elif char == "$":
                self.read_dollar(state, add, quoted=False)
            elif char == "`":
                self.read_backtick(state)
            elif char == "~" and self.index == raw_start:
                self.read_tilde(state, add)
            else:
                add(char, False)
                self.index += 1

        raw = self.text[raw_start:self.index]
        return Word(
            text="".join(text),
            pattern="".join(pattern),
            raw=raw,
            expanded=state["expanded"],
            has_glob=state["has_glob"],
            has_brace=state["has_brace"],
        )

    def read_tilde(self, state, add):
        # ~ and ~/x expand to the home directory; ~user is somebody else's and stays unresolved.
        end = self.index + 1
        while end < len(self.text) and self.text[end] not in WHITESPACE + OPERATOR_CHARS + "/":
            end += 1
        name = self.text[self.index + 1:end]
        if name == "":
            for char in self.home:
                add(char, True)
        else:
            state["expanded"] = True
            for char in self.text[self.index:end]:
                add(char, True)
        self.index = end

    def read_double_quoted(self, state, add):
        size = len(self.text)
        self.index += 1
        while self.index < size:
            char = self.text[self.index]
            if char == '"':
                self.index += 1
                return
            if char == "\\" and self.index + 1 < size:
                following = self.text[self.index + 1]
                if following in '"\\$`':
                    add(following, True)
                    self.index += 2
                elif following == "\n":
                    self.index += 2
                else:
                    add(char, True)
                    self.index += 1
            elif char == "$":
                self.read_dollar(state, add, quoted=True)
            elif char == "`":
                self.read_backtick(state)
            else:
                add(char, True)
                self.index += 1
        raise Unparsable("unterminated double quote")

    def read_dollar(self, state, add, quoted):
        following = self.text[self.index + 1:self.index + 2]

        if self.text[self.index:self.index + 3] == "$((":
            self.index = self.balanced_end(self.index + 1, "(", ")") + 1
            state["expanded"] = True
        elif following == "(":
            end = self.balanced_end(self.index + 1, "(", ")")
            self.current.nested.append(self.text[self.index + 2:end])
            self.index = end + 1
            state["expanded"] = True
        elif following == "{":
            end = self.balanced_end(self.index + 1, "{", "}")
            name = self.text[self.index + 2:end]
            self.index = end + 1
            if name == "HOME":
                for char in self.home:
                    add(char, True)
            else:
                state["expanded"] = True
        elif following == "'":
            end = self.text.find("'", self.index + 2)
            if end == -1:
                raise Unparsable("unterminated $'...'")
            self.index = end + 1
            state["expanded"] = True
        elif re.match(r"[A-Za-z_]", following or " "):
            match = re.match(r"[A-Za-z_][A-Za-z0-9_]*", self.text[self.index + 1:])
            name = match.group(0)
            self.index += 1 + len(name)
            if name == "HOME":
                for char in self.home:
                    add(char, True)
            else:
                state["expanded"] = True
        elif following and (following.isdigit() or following in "?$!@*#-"):
            self.index += 2
            state["expanded"] = True
        else:
            add("$", True)
            self.index += 1

    def read_backtick(self, state):
        end = self.index + 1
        while end < len(self.text):
            if self.text[end] == "\\":
                end += 2
                continue
            if self.text[end] == "`":
                break
            end += 1
        if end >= len(self.text):
            raise Unparsable("unterminated backtick")
        self.current.nested.append(self.text[self.index + 1:end])
        self.index = end + 1
        state["expanded"] = True

    def read_process_substitution(self, state, add):
        end = self.balanced_end(self.index + 1, "(", ")")
        self.current.nested.append(self.text[self.index + 2:end])
        self.index = end + 1
        state["expanded"] = True
        add("", False)

    def balanced_end(self, open_index, opener, closer):
        """Index of the bracket that closes the one at open_index, skipping quoted text."""
        depth = 0
        cursor = open_index
        size = len(self.text)
        while cursor < size:
            char = self.text[cursor]
            if char == "\\":
                cursor += 2
                continue
            if char == "'":
                end = self.text.find("'", cursor + 1)
                if end == -1:
                    break
                cursor = end + 1
                continue
            if char == '"':
                cursor += 1
                while cursor < size and self.text[cursor] != '"':
                    cursor += 2 if self.text[cursor] == "\\" else 1
                cursor += 1
                continue
            if char == opener:
                depth += 1
            elif char == closer:
                depth -= 1
                if depth == 0:
                    return cursor
            cursor += 1
        raise Unparsable("unbalanced %s%s" % (opener, closer))

    # -- redirections and here-documents -----------------------------------

    def read_redirect(self):
        start = self.index

        # a redirect written with a leading file-descriptor number, like 2>err: drop the number word
        adjacent_number = (
            self.current.words
            and start > 0
            and self.text[start - 1] not in WHITESPACE + OPERATOR_CHARS
            and re.fullmatch(r"[0-9]+", self.current.words[-1].raw)
        )
        if adjacent_number:
            self.current.words.pop()

        if self.in_double_bracket:
            # [[ a < b ]] compares strings; the angle bracket is not a redirect.
            self.index += 1
            self.current.words.append(Word("<>"[0], "<", "<", False, False, False))
            return

        if self.text[start:start + 2] in ("<(", ">("):
            word = self.read_word_with_process_substitution()
            self.current.words.append(word)
            return

        operator = None
        for candidate in REDIRECT_OPERATORS:
            if self.text.startswith(candidate, start):
                operator = candidate
                break
        self.index += len(operator)

        # >&2 and 2>&1 and >&- duplicate or close a descriptor; no file is named.
        if operator in (">&", "<&"):
            duplicate = re.match(r"[0-9]+-?|-", self.text[self.index:])
            if duplicate:
                self.index += len(duplicate.group(0))
                return

        while self.index < len(self.text) and self.text[self.index] in WHITESPACE:
            self.index += 1
        if self.index >= len(self.text) or self.text[self.index] in ";&|()\n<>":
            raise Unparsable("redirection %s with no target" % operator)

        target = self.read_word()
        self.current.redirects.append(Redirect(operator, target))

        if operator in ("<<", "<<-"):
            quoted_delimiter = any(mark in target.raw for mark in "'\"\\")
            self.pending_heredocs.append((self.current, target.text, operator == "<<-", quoted_delimiter))
        elif operator == "<<<":
            self.current.herestring = target.text

    def read_word_with_process_substitution(self):
        state = {"expanded": True, "has_glob": False, "has_brace": False}
        pieces = []

        def add(char, quoted):
            pieces.append(char)

        self.read_process_substitution(state, add)
        return Word("".join(pieces), "".join(pieces), "<()", True, False, False)

    def read_heredoc_bodies(self):
        for command, delimiter, strip_tabs, quoted in self.pending_heredocs:
            body_lines = []
            while self.index < len(self.text):
                newline = self.text.find("\n", self.index)
                end = len(self.text) if newline == -1 else newline
                line = self.text[self.index:end]
                self.index = end + 1
                compare = line.lstrip("\t") if strip_tabs else line
                if compare == delimiter:
                    break
                body_lines.append(line)
            command.heredoc = "\n".join(body_lines)
            if not quoted:
                # an unquoted here-document still runs $(...) and backticks inside its body
                command.nested.extend(re.findall(r"\$\(([^()]*)\)", command.heredoc))
                command.nested.extend(re.findall(r"`([^`]*)`", command.heredoc))
        self.pending_heredocs = []


def split_commands(text, home):
    """Tokenise shell text into Command objects. Raises Unparsable when it cannot."""
    lexer = Lexer(text, home)
    commands = lexer.run()

    # a heredoc whose command finished on the last line has its pending body left over
    lexer.read_heredoc_bodies()
    return commands


# ---------------------------------------------------------------------------
# turning words into paths
# ---------------------------------------------------------------------------

def brace_expand(pattern):
    """Expand {a,b} and {1..3} in a pattern that keeps quoted braces as private characters."""
    match = re.search(r"\{([^{}]*)\}", pattern)
    if not match:
        return [pattern]

    inner = match.group(1)
    before = pattern[:match.start()]
    after = pattern[match.end():]

    if "," in inner:
        options = inner.split(",")
    else:
        sequence = re.fullmatch(r"(-?[0-9]+)\.\.(-?[0-9]+)", inner)
        if not sequence:
            return [pattern.replace("{", "").replace("}", "")]
        low, high = int(sequence.group(1)), int(sequence.group(2))
        step = 1 if high >= low else -1
        if abs(high - low) >= 200:               # before it is made: a benchmark counts to a hundred million
            raise Unparsable("brace range too large to check")
        options = [str(number) for number in range(low, high + step, step)]

    results = []
    for option in options:
        results.extend(brace_expand(before + option + after))
        if len(results) > 500:
            raise Unparsable("brace expansion too large to check")
    return results


def literal_of(pattern):
    """A pattern with its escaping undone: [*] becomes *, and private brace characters come back."""
    literal = re.sub(r"\[([*?\[])\]", r"\1", pattern)
    for private, original in PRIVATE_BRACE_BACK.items():
        literal = literal.replace(private, original)
    return literal


def word_paths(word, cwd):
    """
    The absolute paths a word stands for, or None when it cannot be resolved.

    A wildcard is expanded against the real file system, so `rm ../*/x` is judged on
    the files it would hit. A wildcard with no match stays literal, as in a shell.
    """
    if word.expanded:
        return None

    if word.has_brace:
        patterns = brace_expand(word.pattern)
    else:
        patterns = [word.pattern]

    results = []
    for pattern in patterns:
        absolute = pattern.startswith("/")
        if not absolute and cwd is None:
            return None

        unescaped = re.sub(r"\[[*?\[]\]", "", pattern)
        has_wildcard = any(mark in unescaped for mark in GLOB_CHARS)

        if has_wildcard:
            root = None if absolute else cwd
            matches = list(itertools.islice(glob.iglob(pattern, root_dir=root, recursive=True), MAX_GLOB_MATCHES + 1))
            if len(matches) > MAX_GLOB_MATCHES:
                raise Unparsable("wildcard matches too many files to check")
            if matches:
                for match in matches:
                    results.append(match if absolute else os.path.join(cwd, match))
                continue

        literal = literal_of(pattern)
        results.append(literal if absolute else os.path.join(cwd, literal))

    return results


def is_pathlike(text):
    return "/" in text or text.startswith(".") or text.startswith("~") or text == ".."


# ---------------------------------------------------------------------------
# the command tables
# ---------------------------------------------------------------------------

RESERVED_WORDS = {
    "if", "then", "else", "elif", "fi", "while", "until", "do", "done", "{", "}", "!", "time", "coproc", "esac",
}
TIME_OPTIONS = ("-p", "--")
SKIPPED_STATEMENTS = {"for", "select", "case", "function"}

SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "ash"}
INTERPRETER_PATTERN = re.compile(r"^(python[0-9.]*|pypy[0-9.]*|node|nodejs|ruby|perl|php|lua|deno|bun)$")
INLINE_FLAGS = {
    "python": ("-c",), "pypy": ("-c",), "node": ("-e", "--eval", "-p"), "nodejs": ("-e", "--eval", "-p"),
    "ruby": ("-e",), "perl": ("-e", "-E"), "php": ("-r",), "lua": ("-e",), "deno": ("eval",), "bun": ("-e",),
}
# the second review of #48 (package 19, M-2): the options whose value is the next word, so it is no script operand
INTERPRETER_VALUED = {
    "python": ("-W", "-X", "--check-hash-based-pycs"), "pypy": ("-W", "-X"),
    "node": ("-r", "--require", "--import", "--input-type", "-C", "--conditions"), "nodejs": ("-r", "--require"),
    "ruby": ("-I", "-r", "-E", "-C"), "perl": ("-I", "-M", "-m"), "php": ("-c", "-d"), "lua": ("-l",),
}
# ... and inline code that runs code it builds or decodes is unresolved: what runs is not in the text
BUILT_CODE = re.compile(r"(?<![\w.])(?:exec|eval)\s*\(|fromhex|b64decode")   # package 21 (F-2): bare calls, not .eval(

DELETERS = {"rm", "rmdir", "unlink", "shred", "trash", "trash-put", "srm"}
CREATORS = {"touch", "mkdir", "mkfifo", "mknod"}
MODIFIERS = {"chmod", "chown", "chgrp", "chattr", "setfacl", "truncate"}
IN_PLACE_COMPRESSORS = {"gzip", "gunzip", "bzip2", "bunzip2", "xz", "unxz", "zstd", "unzstd", "compress", "uncompress"}
EDITORS = {"vi", "vim", "nvim", "nano", "emacs", "ed", "ex", "pico", "micro", "code", "gedit", "view"}
COPIERS = {"cp", "mv", "install", "rsync", "scp", "ln"}
GIT_READ_ONLY = {
    "status", "log", "diff", "show", "ls-files", "ls-tree", "cat-file", "rev-parse", "rev-list", "blame",
    "grep", "describe", "shortlog", "show-ref", "reflog", "help", "version", "whatchanged", "for-each-ref",
    "merge-base", "name-rev", "check-ignore", "diff-tree", "diff-files", "diff-index", "count-objects",
    "verify-commit", "ls-remote", "cherry", "range-diff", "annotate", "archive",
}
SEARCHERS = {"grep", "egrep", "fgrep", "zgrep", "rg", "ag", "ack", "fd", "fdfind", "find", "tree", "du", "ls", "dir", "vdir", "locate", "plocate"}
ALWAYS_RECURSIVE = {"rg", "ag", "ack", "fd", "fdfind", "find", "tree", "du"}

# v2.0.0 (part 2, K2): `<one of these> [options] run [options] <command>`; and the options whose value is where it runs
RUNNERS = {"conda", "mamba", "micromamba", "uv", "uvx", "poetry", "pdm", "pipenv", "pipx", "pixi"}
BRACE_LIST = re.compile(r"\{[^{}'\"\s]*(?:,|\.\.)[^{}'\"\s]*\}")          # a word that bash makes several of
XARGS_INSTALLERS = re.compile(r"(pip[0-9.]*|conda-env)$")          # and the runners
# inline code whose calls start a process, for the rule on installs alone: a string of any other is text, never an install
STARTS = {"python": re.compile(r"subprocess|popen|\bsystem\s*\(|\bexec[lv]\w*\s*\(|spawn|\bpty\b|__import__|import_module", re.I),
          "node": re.compile(r"child_process|\bexecSync|\bexecFile|\bspawn", re.I),
          None: re.compile(r"open3|popen|proc_open|passthru|\bsystem\b|exec\b|spawn|`|%x|\bqx\b", re.I)}
RUNNER_FOLDERS = {"-C", "--directory", "--cwd"}
RUNNER_VALUES = RUNNER_FOLDERS | {                            # take a value in each of them that has it
    "--python", "--with", "--with-requirements", "--with-editable", "--project", "-p", "--prefix", "--name", "--environment", "--env-file",
    "--extra", "--no-extra", "--group", "--only-group", "--no-group", "--package", "--index", "--default-index", "--index-url",
    "--extra-index-url", "--find-links", "--cache-dir", "--config-file", "--config-setting", "--manifest-path", "--color", "--link-mode",
    "--resolution", "--prerelease", "--exclude-newer", "--index-strategy", "--keyring-provider", "--refresh-package",
    "--reinstall-package", "--upgrade-package", "--no-build-package", "--no-binary-package", "--from", "--spec", "--pip-args"}
RUNNER_OWN_VALUES = {"conda": ("-n",), "mamba": ("-n",), "micromamba": ("-n",), "pixi": ("-e", "-m"), "uv": ("-i", "-f", "-w", "-P"),
                     "poetry": ("-P",),
                     "uvx": ("-i", "-f", "-w", "-P")}
RUNNER_OWN_PLAIN = {"uv": ("-n", "-s", "--script"), "poetry": ("-n",), "uvx": ("-n",)}
RUNNER_MOVES = re.compile(r"\b(?:UV_WORKING_DIR(?:ECTORY)?|PDM_PROJECT)\b")           # a variable that says where it runs, wherever it is set
RUNNER_PLAIN = {                                              # take none in each of them that has it
    "-q", "--quiet", "-v", "-vv", "-vvv", "--verbose", "--frozen", "--locked", "--no-sync", "--isolated", "--active", "--exact", "--offline",
    "--dev", "--no-dev", "--only-dev", "--all-extras", "--all-groups", "--all-packages", "--no-default-groups", "--no-project",
    "--no-editable", "--no-cache", "--no-config", "--no-env-file", "--no-progress", "--no-index", "--refresh", "--reinstall", "--upgrade",
    "--managed-python", "--no-managed-python", "--no-python-downloads", "--no-capture-output", "--live-stream",
    "--debug-wrapper-scripts", "--no-interaction", "--no-ansi", "--no-plugins", "--as-is", "--clean-env", "--skip-deps"}

WRAPPERS_WITH_OPTIONS = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-R", "-T", "-r", "-t", "-U"},
    "env": {"-u", "-C", "-S", "--unset", "--chdir"},
    "nice": {"-n"},
    "ionice": {"-c", "-n", "-p"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "stdbuf": {"-i", "-o", "-e"},
    "nohup": set(),
    "setsid": set(),
    "time": set(),
    "command": set(),
    "builtin": set(),
    "exec": {"-a"},
    "unbuffer": set(),
    "watch": {"-n", "-d", "--interval"},
}

FLOCK_VALUED = {"-w", "--timeout", "--wait", "-E", "--conflict-exit-code"}
FLOCK_PLAIN = {"-s", "--shared", "-x", "-e", "--exclusive", "-u", "--unlock", "-n", "--nb", "--nonblock", "-o", "--close", "-F", "--no-fork",
               "--verbose", "-xn", "-nx", "-sn", "-en", "-h", "--help", "-V", "--version", "--"}

WRITE_TOKENS = re.compile(
    r"(\.write|writelines|write_text|write_bytes|\bunlink\b|\bremove\b|rmtree|\brename\b|\breplace\(|\bmove\b|"
    r"\bcopy|\bmkdir|makedirs|symlink|\bchmod\b|\btruncate\b|\btouch\b|\bdump\(|open\([^)]*[\"'][wax]|"
    r"\bfs\.|writeFile|appendFile|createWriteStream|\bsystem\(|subprocess|popen|\bexec|"
    r"[\"']rm[\"']|[\"']mv[\"']|[\"']cp[\"']|[\"']tee[\"']|>>?\s*[\"'])"
)
STRING_LITERAL = re.compile(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"")


# ---------------------------------------------------------------------------
# reading commands
# ---------------------------------------------------------------------------

def last_takes(raw, options_with_value):
    """Whether the last letter of an option takes the next word: none before it does, whose word the rest would be (`-tvue`)."""
    return raw.startswith("-") and raw[1:].isalpha() and "-" + raw[-1] in options_with_value and not any(
        "-" + letter in options_with_value for letter in raw[1:-1])


class Scanner:
    """Walks Command objects and collects Access and Unresolved entries."""

    def __init__(self, home, tmpdir):
        self.home = home
        self.tmpdir = tmpdir
        self.result = Scan()
        self.moved = False
        self.inline = self.text = False          # reading a string of inline code; of one that starts no process

    # -- entry points --------------------------------------------------------

    def scan_script(self, text, cwd, depth):
        if depth > MAX_DEPTH:
            self.unresolve("exec", "commands nested more than %d levels deep" % MAX_DEPTH)
            return cwd
        if len(text) > MAX_COMMAND_LENGTH:
            raise Unparsable("command text is too long to read")

        self.moved = self.moved or RUNNER_MOVES.search(text) is not None
        commands = split_commands(text, self.home)
        for command in commands:
            cwd = self.scan_command_object(command, cwd, depth)
        return cwd

    def scan_command_object(self, command, cwd, depth):
        for inner in command.nested:
            self.scan_script(inner, cwd, depth + 1)

        self.scan_redirects(command, cwd)

        words = list(command.words)
        while words and words[0].raw in RESERVED_WORDS:
            if words.pop(0).raw == "time":                   # v2.0.0: its own options are no command's name
                while words and words[0].raw in TIME_OPTIONS:
                    words.pop(0)
        if not words:
            return cwd
        if words[0].raw in SKIPPED_STATEMENTS:
            return cwd

        stripped = self.strip_assignments(words)
        assignments = [word.text for word in words[:len(words) - len(stripped)]]
        if not stripped:
            if assignments:
                self.result.commands.append(Seen("", cwd, [], True, any(w.expanded for w in words), assignments))
            return cwd
        self.assigned = assignments
        return self.scan_words(stripped, command, cwd, depth)

    def strip_assignments(self, words):
        while words and re.match(r"^[A-Za-z_][A-Za-z0-9_]*\+?=", words[0].raw):
            words = words[1:]
        return words

    # -- helpers to record results -------------------------------------------

    def record(self, operation, word_or_path, cwd, note, recursive=False, forgiving_links=False, word=None, move_to=None, makes_directory=False, via_stream=False):
        """Record an access for a Word (expanded here) or for an already-absolute path string."""
        if isinstance(word_or_path, Word):
            paths = word_paths(word_or_path, cwd)
            pathlike = is_pathlike(word_or_path.text)
            if paths is None:
                if operation in WRITE_LIKE_OPERATIONS:
                    reason = "cwd is unknown" if (cwd is None and not word_or_path.expanded) else "the path is computed at run time"
                    self.unresolve(operation, "%s `%s` is not fixed by the command text (%s)" % (note, word_or_path.raw, reason))
                return
        else:
            paths = [word_or_path]
            pathlike = True

        for path in paths:
            self.result.accesses.append(Access(operation, path, note, recursive, pathlike, forgiving_links, move_to, makes_directory, via_stream))

    def unresolve(self, operation, note):
        self.result.unresolved.append(Unresolved(operation, note))

    def record_cwd(self, operation, cwd, note, recursive=True):
        if cwd is None:
            self.unresolve(operation, "%s (working directory unknown)" % note)
        else:
            self.result.accesses.append(Access(operation, cwd, note, recursive, True))

    # -- redirections --------------------------------------------------------

    def scan_redirects(self, command, cwd):
        for redirect in command.redirects:
            operator = redirect.operator
            if operator in ("<<", "<<-", "<<<"):
                continue
            if operator == "<":
                self.record("read", redirect.target, cwd, "input redirection")
            else:
                self.record("write", redirect.target, cwd, "output redirection", via_stream=True)

    # -- dispatch ------------------------------------------------------------

    def scan_words(self, words, command, cwd, depth):
        head = words[0]
        if head.raw in ("[", "[["):
            return cwd      # a test expression; it names files but changes nothing
        if head.expanded or head.has_glob or not self.inline and BRACE_LIST.search(head.raw):
            self.unresolve("exec", "the command name `%s` is computed at run time, so what runs is not visible" % head.raw)
            return cwd

        name = os.path.basename(head.text)
        args = words[1:]
        assigned = getattr(self, "assigned", None) or []
        self.result.commands.append(Seen(
            name, cwd, [word.text for word in args], bool(assigned),
            any(word.expanded for word in args) or any(r.target is not None and r.target.expanded for r in command.redirects),
            list(assigned), head.text, [bool(word.expanded) for word in args], self.text))
        self.assigned = None

        if self.text and name in RUNNERS:
            return cwd
        if name == "flock":                                  # its options, its lock file, then what it runs
            while args and args[0].raw.startswith("-"):
                raw = args[0].raw
                if raw not in FLOCK_VALUED and raw not in FLOCK_PLAIN and raw.partition("=")[0] not in FLOCK_VALUED and not re.fullmatch(
                        r"-[wE][0-9.]+", raw):
                    self.unresolve("exec", "flock with `%s`, which the fence does not read" % raw)
                    return cwd
                args = args[2 if raw in FLOCK_VALUED else 1:]
            if args:
                self.record("create", args[0], cwd, "flock lock file")
            if len(args) > 2 and args[1].raw in ("-c", "--command"):
                if args[2].expanded:
                    self.unresolve("exec", "a flock -c string computed at run time")
                else:
                    self.scan_script(args[2].text, cwd, depth + 1)
            elif len(args) > 1:
                self.scan_words(args[1:], command, cwd, depth)
            return cwd
        if name in RUNNERS:
            inner, inside = self.strip_runner(name, args, cwd)
            if inner:
                if name == "pixi" and len(inner) == 1 and not inner[0].expanded:       # its task shell reads one word whole
                    self.scan_script(inner[0].text, inside, depth + 1)
                elif name == "uv" and inner[0].text == "-":                             # a program of Python's on its input
                    self.scan_interpreter("python", inner, command, inside, depth)
                else:
                    self.scan_words(inner, command, inside, depth)
                return cwd
        if name in WRAPPERS_WITH_OPTIONS:
            inner = self.strip_wrapper(name, args)
            if name == "command" and args and args[0].raw in ("-v", "-V"):
                return cwd
            if inner:
                return self.scan_words(inner, command, cwd, depth)
            return cwd
        if name in ("cd", "pushd", "popd"):
            return self.scan_cd(name, args, cwd)
        if name == "eval":
            return self.scan_eval(args, cwd, depth)
        if name in SHELLS:
            return self.scan_shell(args, command, cwd, depth)
        if name == "xargs":
            return self.scan_xargs(args, command, cwd, depth)
        if name == "find":
            self.scan_find(args, command, cwd, depth)
        elif name in ("git",):
            self.scan_git(args, cwd)
        elif name == "sed":
            self.scan_sed(args, cwd)
        elif name in ("awk", "gawk", "mawk", "nawk"):
            self.scan_awk(args, cwd)
        elif name in ("tar", "bsdtar"):
            self.scan_tar(args, cwd)
        elif name in ("unzip",):
            self.scan_unzip(args, cwd)
        elif name in ("zip",):
            self.scan_zip(args, cwd)
        elif name in ("curl",):
            self.scan_curl(args, cwd)
        elif name in ("wget",):
            self.scan_wget(args, cwd)
        elif name == "dd":
            self.scan_dd(args, cwd)
        elif name == "factory":
            self.scan_factory(args, cwd)
        elif name == "tee":
            self.scan_operands("write", args, cwd, "tee target", options_with_value=(), via_stream=True)
        elif name == "sponge":
            if args:
                self.record("write", args[-1], cwd, "sponge target", via_stream=True)
        elif name in DELETERS:
            self.scan_operands("delete", args, cwd, "%s target" % name, forgiving_links=True)
        elif name in CREATORS:
            self.scan_operands("create", args, cwd, "%s target" % name, options_with_value=("-r", "-t", "-d", "-m", "--reference", "--date", "--mode", "-Z", "--context"), makes_directory=(name == "mkdir"))
        elif name == "mktemp":
            self.scan_mktemp(args, cwd)
        elif name in MODIFIERS:
            self.scan_modifier(name, args, cwd)
        elif name in IN_PLACE_COMPRESSORS:
            self.scan_compressor(args, cwd)
        elif name in EDITORS:
            self.scan_operands("modify", args, cwd, "%s target" % name, options_with_value=("-c", "-u", "-S", "--cmd", "-p", "-o", "-O"))
        elif name in COPIERS:
            self.scan_copier(name, args, cwd)
        elif name == "patch":
            self.scan_patch(args, cwd)
        elif name in ("split", "csplit"):
            self.record_cwd("create", cwd, "%s writes pieces into the working directory" % name)
        elif name in ("sort",):
            self.scan_sort(args, cwd)
        elif INTERPRETER_PATTERN.match(name):
            self.scan_interpreter(name, args, command, cwd, depth)
        elif name in ("source", "."):
            pass

        if name in SEARCHERS and name != "find":
            self.scan_searcher(name, args, cwd)

        self.scan_generic_operands(args, cwd)
        return cwd

    # -- wrappers and shells -------------------------------------------------

    def strip_wrapper(self, name, args):
        takes_value = WRAPPERS_WITH_OPTIONS[name]
        index = 0
        while index < len(args):
            word = args[index]
            raw = word.raw
            if name == "env" and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", raw) or raw == "-"):
                index += 1      # a bare `-` is env's -i (the second review of #43): the command comes after it
            elif raw == "--":
                index += 1
                break
            elif raw.startswith("-") and len(raw) > 1:
                index += 2 if raw in takes_value else 1
            else:
                break
        if name == "timeout" and index < len(args):
            index += 1   # the duration
        if name == "nice" and index < len(args) and re.fullmatch(r"-?[0-9]+", args[index].raw):
            index += 1
        return args[index:]

    def strip_runner(self, name, args, cwd):
        """What `conda run`, `uv run` and the like run, and the folder it runs in (None: the text is not read for it). An option
        the tables above do not name may take the next word or not, so what is run is not known: it is unresolved."""
        runs = ("run", "r") if name == "pixi" else ("run",)
        index, begun = 0, name == "uvx"
        if self.moved:
            cwd = None
        while index < len(args):
            raw = args[index].text
            if (args[index].expanded or BRACE_LIST.search(args[index].raw)) and not begun and not raw.startswith("-"):
                self.unresolve("exec", "`%s %s`: the word is computed at run time, and may be `run`" % (name, args[index].raw))
                return [], cwd
            option = raw.partition("=")[0] if raw.startswith("--") else raw
            if option in RUNNER_FOLDERS or name == "pdm" and option in ("-p", "--project"):
                cwd = None
            if raw == "--" and begun:
                return args[index + 1:], cwd
            if raw.startswith("-") and len(raw) > 1:
                if raw in ("--version", "-V", "--help", "-h"):
                    return [], cwd                       # it says so, and runs nothing
                if begun and name == "uv" and raw in ("-m", "--module"):
                    return [], cwd                       # a module of Python's, which no lane rule reads (INSTALLS does)
                if option in RUNNER_VALUES or option in RUNNER_OWN_VALUES.get(name, ()):
                    index += 1 if option != raw else 2
                elif raw in RUNNER_PLAIN or raw in RUNNER_OWN_PLAIN.get(name, ()) or raw == "--":
                    index += 1
                else:
                    if begun or any(word.text in runs or word.expanded for word in args[index:]):
                        self.unresolve("exec", "`%s run` with `%s`, which the fence does not read" % (name, raw))
                    return [], cwd
            elif begun:
                return args[index:], cwd
            elif raw in runs:
                begun, index = True, index + 1
            elif raw == "tool" and name == "uv":
                index += 1
            else:
                break
        return [], cwd

    def scan_cd(self, name, args, cwd):
        operands = [word for word in args if not word.raw.startswith("-")]
        if name != "cd" or len(operands) != 1:
            return None
        paths = word_paths(operands[0], cwd)
        if not paths or len(paths) != 1:
            return None
        return os.path.normpath(paths[0])

    def scan_eval(self, args, cwd, depth):
        if any(word.expanded for word in args):
            self.unresolve("exec", "eval of text computed at run time")
            return cwd
        return self.scan_script(" ".join(word.text for word in args), cwd, depth + 1)

    def scan_shell(self, args, command, cwd, depth):
        index = 0
        code = None
        while index < len(args):
            raw = args[index].raw
            if raw == "--":
                index += 1
                break
            if raw.startswith("-") and not raw.startswith("--") and "c" in raw[1:] and len(raw) > 1:
                if index + 1 < len(args):
                    code = args[index + 1]
                index += 2
                break
            if raw.startswith("-") and len(raw) > 1:
                index += 2 if raw in ("-o", "-O", "--rcfile", "--init-file") else 1
                continue
            break

        if code is not None:
            if code.expanded:
                self.unresolve("exec", "a shell -c string computed at run time")
            else:
                self.scan_script(code.text, cwd, depth + 1)
        elif index < len(args):
            self.record("read", args[index], cwd, "shell script named on the command line")
            self.scan_generic_operands(args[index:], cwd)
        elif command.heredoc is not None:
            self.scan_script(command.heredoc, cwd, depth + 1)
        elif command.herestring is not None:
            self.scan_script(command.herestring, cwd, depth + 1)
        elif command.piped_in:
            self.unresolve("exec", "a shell reading its commands from a pipe: what runs is not visible")
        return cwd

    def scan_interpreter(self, name, args, command, cwd, depth):
        family = re.sub(r"[0-9.]+$", "", name)
        flags = INLINE_FLAGS.get(family, ())
        code = None
        for index, word in enumerate(args):
            if word.raw in flags and index + 1 < len(args):
                code = args[index + 1]
                break
            if re.fullmatch(r"-[A-Za-z]*[ce]", word.raw) and family in ("python", "pypy", "perl", "ruby") and index + 1 < len(args):
                code = args[index + 1]
                break

        if family in ("perl",) and any(re.fullmatch(r"-[A-Za-z]*i[^ ]*", word.raw) for word in args if word.raw.startswith("-")):
            operands = [word for word in args if not word.raw.startswith("-")]
            files = operands[1:] if code is None else operands[1:]
            for word in files:
                self.record("modify", word, cwd, "perl -i in-place edit")

        if code is not None and not code.expanded:
            self.scan_inline_code(code.text, cwd, depth, family)
        elif code is None and command.heredoc is not None and any(word.raw == "-" for word in args):
            self.scan_inline_code(command.heredoc, cwd, depth, family)
        elif code is None and command.heredoc is not None and not [w for w in args if not w.raw.startswith("-")]:
            self.scan_inline_code(command.heredoc, cwd, depth, family)
        elif code is None and command.herestring is not None and self.code_from_stdin(family, args):
            self.scan_inline_code(command.herestring, cwd, depth, family)
        elif code is None and command.piped_in and self.code_from_stdin(family, args):
            # the second review of #48 (package 19, M-2): as a shell reading its commands from a pipe
            self.unresolve("exec", "an interpreter reading its code from a pipe: what runs is not visible; write the "
                           "code to a file and run it by name")      # package 21 (F-3): the way round

    @staticmethod
    def code_from_stdin(family, args):
        """Whether an interpreter given no inline code reads its program from standard input: no script operand but `-`,
        and no option that names a module or a program (python's -m, node's -r and --import are read as taking a value)."""
        valued = INTERPRETER_VALUED.get(family, ())
        index = 0
        while index < len(args):
            raw = args[index].raw
            if raw == "-":
                return True
            if raw == "--":
                return index + 1 >= len(args) or args[index + 1].raw == "-"
            if not raw.startswith("-"):
                return False                          # a script file named on the command line
            if family in ("python", "pypy") and not raw.startswith("--") and re.match(r"-[^WXcm]*m", raw):
                return False                          # python -m: the code is a module's
            index += 2 if raw in valued else 1
        return True

    def scan_inline_code(self, code, cwd, depth, family="python"):
        """
        Inline interpreter code is read for string literals only.

        A literal that looks like a path is reported as a write candidate when the code
        also contains something that writes, and as a read candidate always. This is a
        guess from text: code that builds its path at run time is invisible.
        """
        built = BUILT_CODE.search(code)
        if built:
            self.unresolve("exec", "inline code runs code it builds or decodes (%s): what runs is not visible; write "
                           "the code to a file and run it by name" % built.group(0).rstrip("( \t"))
        literals = [first or second for first, second in STRING_LITERAL.findall(code)]
        writes_something = bool(WRITE_TOKENS.search(code))
        python = family in ("python", "ipython", "pypy")
        starts = bool(STARTS["python" if python else family if family in STARTS else None].search(STRING_LITERAL.sub("''", code) if python else code))

        for literal in literals:
            if not literal or "\n" in literal:
                continue
            if writes_something and re.search(r"\s", literal) and depth < MAX_DEPTH:
                # a literal with spaces in code that shells out may itself be a command line
                was = self.inline, self.text
                self.inline, self.text = True, self.text or not starts
                try:
                    self.scan_script(literal, cwd, depth + 1)
                except Unparsable:
                    pass
                finally:
                    self.inline, self.text = was
            if not is_pathlike(literal) or re.search(r"[\s]", literal) and not literal.startswith(("/", "~")):
                continue
            absolute = self.absolute_literal(literal, cwd)
            if absolute is None:
                continue
            if writes_something:
                self.result.accesses.append(Access("modify", absolute, "inline code names this path and writes something", False, True))
            self.result.accesses.append(Access("read", absolute, "inline code names this path", False, True))

    def absolute_literal(self, literal, cwd):
        if literal.startswith("~"):
            literal = self.home + literal[1:]
        if literal.startswith("/"):
            return literal
        if cwd is None:
            return None
        return os.path.join(cwd, literal)

    # -- xargs and find ------------------------------------------------------

    def scan_xargs(self, args, command, cwd, depth):
        with_value = {"-n", "-P", "-I", "-d", "-L", "-s", "-a", "-E", "--max-args", "--max-procs", "--delimiter", "--arg-file", "--max-lines", "--max-chars", "--eof"}
        index = 0
        while index < len(args):
            raw = args[index].raw
            if raw == "--":
                index += 1
                break
            if raw.startswith("-") and len(raw) > 1:
                index += 2 if raw in with_value else 1
                continue
            break
        holder = next((word.text[2:] or (args[i + 1].text if i + 1 < len(args) else "") for i, word in enumerate(args[:index])
                       if word.text.startswith("-I")), None) or next((word.text.partition("=")[2] or "{}" for word in args[:index]
                                                                      if word.text.startswith(("--replace", "-i"))), None)
        inner = args[index:]
        if not inner:
            return cwd

        last = inner                                         # what is run in the end, behind `env`, `uv run` and the like
        while last and not self.text:
            inner_name, rest = os.path.basename(last[0].text), last[1:]
            if holder and holder in last[0].text:
                self.unresolve("exec", "xargs puts in what it runs from standard input")
            wraps, runs = inner_name in WRAPPERS_WITH_OPTIONS, inner_name in RUNNERS
            if inner_name == "command" and rest and rest[0].text in ("-v", "-V") or any(
                    word.text in ("--help", "-h", "--version") for word in rest):
                break
            if runs and rest and rest[-1].text == "run" or (wraps or runs or XARGS_INSTALLERS.match(inner_name)) and all(
                    word.text.startswith("-") for word in rest):
                self.unresolve("exec", "xargs of `%s`: what it runs comes from standard input" % inner_name)
            if inner_name == "flock":
                self.unresolve("exec", "xargs of `flock`: what it runs is not read")
            if not wraps and not runs:
                break
            last = self.strip_wrapper(inner_name, rest) if wraps else self.strip_runner(inner_name, rest, cwd)[0]
        inner_name = os.path.basename((last or inner)[0].text)
        supplies_targets = (
            inner_name in DELETERS or inner_name in CREATORS or inner_name in MODIFIERS or inner_name in COPIERS
            or inner_name in IN_PLACE_COMPRESSORS or inner_name in EDITORS or inner_name in ("tee", "sed", "perl", "truncate", "git", "dd")
            or inner_name in SHELLS or INTERPRETER_PATTERN.match(inner_name) is not None
        )
        if supplies_targets:
            self.unresolve("write", "xargs feeds `%s` targets from standard input, so the paths are not visible" % inner_name)
        self.scan_words(inner, command, cwd, depth + 1)
        return cwd

    def scan_find(self, args, command, cwd, depth):
        roots = []
        index = 0
        while index < len(args):
            raw = args[index].raw
            if raw.startswith("-") and raw not in ("-H", "-L", "-P") or raw in ("(", "!", ",", ")"):
                break
            if raw in ("-H", "-L", "-P"):
                index += 1
                continue
            roots.append(args[index])
            index += 1
        tests = args[index:]

        root_paths = []
        if not roots:
            if cwd is None:
                self.unresolve("search", "find with no root and an unknown working directory")
            else:
                root_paths = [cwd]
        else:
            for word in roots:
                paths = word_paths(word, cwd)
                if paths is None:
                    self.unresolve("search", "find root `%s` is computed at run time" % word.raw)
                else:
                    root_paths.extend(paths)

        for path in root_paths:
            self.result.accesses.append(Access("search", path, "find walks this tree", True, True))

        position = 0
        while position < len(tests):
            raw = tests[position].raw
            if raw == "-delete":
                for path in root_paths:
                    self.result.accesses.append(Access("delete", path, "find -delete", True, True, True))
            elif raw in ("-fprint", "-fprint0", "-fprintf", "-fls") and position + 1 < len(tests):
                self.record("write", tests[position + 1], cwd, "find output file")
            elif raw in ("-exec", "-execdir", "-ok", "-okdir"):
                end = position + 1
                while end < len(tests) and tests[end].raw not in (";", "+"):
                    end += 1
                sub = tests[position + 1:end]
                self.scan_find_action(sub, root_paths, command, cwd, depth)
                position = end
            position += 1

    def scan_find_action(self, sub, root_paths, command, cwd, depth):
        if not sub:
            return
        substituted = []
        for word in sub:
            if word.raw == "{}":
                for path in root_paths or [cwd]:
                    if path is not None:
                        substituted.append(Word(path, path, path, False, False, False))
            else:
                substituted.append(word)
        self.scan_words(substituted, command, cwd, depth + 1)
        # the action runs on everything under each root, not only the root itself
        name = os.path.basename(sub[0].text)
        if name in DELETERS or name in CREATORS or name in MODIFIERS or name in COPIERS or name in IN_PLACE_COMPRESSORS:
            for path in root_paths:
                operation = "delete" if name in DELETERS else "modify"
                self.result.accesses.append(Access(operation, path, "find -exec %s runs on every file under this root" % name, True, True))

    # -- individual commands -------------------------------------------------

    def split_operands(self, args, options_with_value=(), together=False):
        """Split words into (options, operands). `--` ends the options. `together`: letters may stand together, and the last take
        the next word (`rg -nA 3 x`), where none before it takes the rest of its own."""
        options = []
        operands = []
        index = 0
        finished = False
        while index < len(args):
            word = args[index]
            raw = word.raw
            if finished:
                operands.append(word)
            elif raw == "--":
                finished = True
            elif raw.startswith("-") and len(raw) > 1:
                options.append(word)
                takes = raw in options_with_value or together and last_takes(raw, options_with_value)
                if takes and index + 1 < len(args):
                    options.append(args[index + 1])
                    index += 1
            else:
                operands.append(word)
            index += 1
        return options, operands

    def scan_operands(self, operation, args, cwd, note, options_with_value=(), forgiving_links=False, makes_directory=False, via_stream=False):
        _, operands = self.split_operands(args, options_with_value)
        for word in operands:
            self.record(operation, word, cwd, note, forgiving_links=forgiving_links, makes_directory=makes_directory, via_stream=via_stream)

    def scan_modifier(self, name, args, cwd):
        options, operands = self.split_operands(args, ("-s", "-r", "--size", "--reference", "-c"))
        has_reference = any(word.raw.startswith("--reference") or word.raw == "-r" for word in options)
        if name in ("chmod", "chown", "chgrp", "setfacl", "chattr") and not has_reference and operands:
            operands = operands[1:]    # the mode or owner
        for word in operands:
            self.record("modify", word, cwd, "%s target" % name)

    def scan_compressor(self, args, cwd):
        options, operands = self.split_operands(args, ("-S", "--suffix"))
        to_stdout = any(word.raw in ("-c", "--stdout", "--to-stdout") or re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", word.raw) for word in options)
        for word in operands:
            self.record("read" if to_stdout else "modify", word, cwd, "in-place compression target")

    def scan_mktemp(self, args, cwd):
        options, operands = self.split_operands(args, ("-p", "--tmpdir", "--suffix"))
        directory = None
        for index, word in enumerate(options):
            if word.raw in ("-p", "--tmpdir") and index + 1 < len(options):
                directory = options[index + 1]
            elif word.raw.startswith("--tmpdir="):
                directory = Word(word.raw.split("=", 1)[1], word.raw.split("=", 1)[1], word.raw, False, False, False)
        if operands:
            for word in operands:
                self.record("create", word, cwd, "mktemp template")
        elif directory is not None:
            self.record("create", directory, cwd, "mktemp directory")
        else:
            self.record("create", os.path.join(self.tmpdir, "tmp.XXXXXXXXXX"), cwd, "mktemp default location")

    def scan_copier(self, name, args, cwd, recognized_move=True):
        """
        `recognized_move` is False only for git mv's delegated call (scan_git): EH 4 documents 'git mv is refused where mv is
        allowed' as a standing restriction, not a gap this hook closes, so git mv gets the same delete/write ACCESS SHAPE a
        recognised `mv` gets (which is what lets decision.py's specific per-path checks -- FROZEN_VAULT_ONLY, LETTER_CREATE_ONLY
        on an already-frozen entry -- fire on git mv's own operands instead of a generic repo-wide 'modify' that never reaches
        them) but never the `move_to` that marks a delete as a RECOGNISED move (move_to=None means 'not a move', per Access's own
        docstring). Only a recognised move can satisfy the FILING carve-out (a2.3) or the broadcast-retirement carve-out (a3.1);
        withholding move_to for git mv keeps both closed for it while a plain `mv` of the identical shape keeps working.
        """
        value_options = ("-t", "--target-directory", "-S", "--suffix", "-m", "--mode", "-o", "--owner", "-g", "--group", "-e", "--rsh", "--exclude", "--include", "--exclude-from", "--include-from", "--backup")
        options, operands = self.split_operands(args, value_options)

        target_directory = None
        for index, word in enumerate(options):
            if word.raw in ("-t", "--target-directory") and index + 1 < len(options):
                target_directory = options[index + 1]
            elif word.raw.startswith("--target-directory="):
                text = word.raw.split("=", 1)[1]
                target_directory = Word(text, text, text, False, False, False)

        recursive = any(re.fullmatch(r"-[a-zA-Z]*[rRa][a-zA-Z]*", word.raw) or word.raw in ("--recursive", "--archive") for word in options)
        makes_directories = name == "install" and any(word.raw in ("-d", "--directory") for word in options)

        if makes_directories:
            for word in operands:
                self.record("create", word, cwd, "install -d directory", makes_directory=True)
            return

        if name == "ln":
            self.scan_link(options, operands, cwd)
            return

        if target_directory is not None:
            destinations = [target_directory]
            sources = operands
        elif len(operands) >= 2:
            destinations = [operands[-1]]
            sources = operands[:-1]
        else:
            return

        moved_to = None
        if name == "mv" and recognized_move:
            # Where the move sends its sources, so that decision.py can tell FILING a letter (a move into the agent's
            # own handled/) from deleting it. None when a destination is not fixed by the text: then it is not a
            # recognisable move, and the record_destination call below has already made it an unresolved write. Also
            # None (permanently, never computed) for git mv: see `recognized_move` on this function's docstring.
            moved_to = []
            for destination in destinations:
                found = word_paths(destination, cwd)
                if found is None:
                    moved_to = None
                    break
                moved_to.extend(found)

        for word in sources:
            if name in ("scp", "rsync") and self.looks_remote(word.raw):
                continue
            self.record("read", word, cwd, "%s source" % name, recursive=recursive)
            if name == "mv":
                note = "mv removes its source" if recognized_move else "git mv removes its source (not a recognised mv: EH 4)"
                self.record("delete", word, cwd, note, recursive=True, forgiving_links=True, move_to=moved_to)

        for destination in destinations:
            if name in ("scp", "rsync") and self.looks_remote(destination.raw):
                continue
            self.record_destination(destination, sources, cwd, "%s destination" % name)

    def looks_remote(self, raw):
        return re.match(r"^[A-Za-z0-9_.@-]+:", raw) is not None and not raw.startswith(("/", ".", "~"))

    def record_destination(self, destination, sources, cwd, note):
        """A destination that is (or ends in / and so must be) a directory receives each source by its name."""
        paths = word_paths(destination, cwd)
        if paths is None:
            self.unresolve("write", "%s `%s` is not fixed by the command text" % (note, destination.raw))
            return

        for path in paths:
            self.result.accesses.append(Access("write", path, note, False, True))
            treat_as_directory = destination.raw.endswith("/") or os.path.isdir(path) or len(sources) > 1
            if not treat_as_directory:
                continue
            for source in sources:
                names = word_paths(source, cwd) or []
                for source_path in names:
                    base = os.path.basename(source_path.rstrip("/"))
                    if base:
                        self.result.accesses.append(Access("write", os.path.join(path, base), note + " (by the source's name)", False, True))

    def scan_link(self, options, operands, cwd):
        if not operands:
            return
        if len(operands) == 1:
            paths = word_paths(operands[0], cwd)
            if paths is None:
                self.unresolve("write", "ln target is not fixed")
                return
            for path in paths:
                self.result.accesses.append(Access("create", os.path.join(cwd or "/", os.path.basename(path)), "ln link", False, True, True))
            return
        self.record_destination(operands[-1], operands[:-1], cwd, "ln link")

    def scan_factory(self, args, cwd):
        """v17.7 (K4): `factory table install <file> <destination>` writes the destination, as any write; the note marks
        it as the one way to replace an installed generated file. Its other subcommands write nothing a lane holds
        (`make` writes into a package its own checks name; the rest read)."""
        if len(args) >= 2 and args[0].raw == "table" and args[1].raw == "install":
            rest = [a for a in args[2:] if not a.raw.startswith("-")]
            if len(rest) != 2 or len(args) != 4:
                self.unresolve("write", "`factory table install` takes exactly <file> <destination>")
                return
            self.record("write", rest[1], cwd, TABLE_INSTALL)

    def scan_dd(self, args, cwd):
        for word in args:
            if word.raw.startswith("of="):
                text = word.text[3:]
                self.record("write", Word(text, text, text, word.expanded, False, False), cwd, "dd of=", via_stream=True)
            elif word.raw.startswith("if="):
                text = word.text[3:]
                self.record("read", Word(text, text, text, word.expanded, False, False), cwd, "dd if=")

    def scan_sed(self, args, cwd):
        in_place = False
        has_script_option = False
        for word in args:
            raw = word.raw
            if raw.startswith("--"):
                if raw.startswith("--in-place"):
                    in_place = True
                if raw.startswith(("--expression", "--file")):
                    has_script_option = True
            elif raw.startswith("-") and len(raw) > 1:
                letters = raw[1:]
                if "i" in re.split(r"[ef]", letters)[0] or letters.startswith("i"):
                    in_place = True
                if "e" in letters or "f" in letters:
                    has_script_option = True

        _, operands = self.split_operands(args, ("-e", "-f", "--expression", "--file", "-l", "--line-length", "-s"))
        files = operands if has_script_option else operands[1:]
        script = None if has_script_option or not operands else operands[0].text

        if in_place:
            for word in files:
                self.record("modify", word, cwd, "sed -i in-place edit")

        if script is not None:
            for match in re.finditer(r"(?:^|[;{}\n])\s*[0-9$,/!]*w\s+(\S+)", script):
                text = match.group(1)
                self.record("write", Word(text, text, text, False, False, False), cwd, "sed w command")

    def scan_awk(self, args, cwd):
        in_place = False
        for index, word in enumerate(args):
            if word.raw in ("-i", "--include") and index + 1 < len(args) and args[index + 1].raw == "inplace":
                in_place = True
            if word.raw.startswith("-i") and word.raw.endswith("inplace"):
                in_place = True
        _, operands = self.split_operands(args, ("-F", "-v", "-f", "-i", "-e", "--file", "--assign", "-W", "-l"))
        if in_place:
            for word in operands[1:]:
                self.record("modify", word, cwd, "awk -i inplace edit")
        if operands:
            for match in re.finditer(r">>?\s*\"([^\"]+)\"", operands[0].text):
                text = match.group(1)
                self.record("write", Word(text, text, text, False, False, False), cwd, "awk program redirects to a file")

    def scan_sort(self, args, cwd):
        for index, word in enumerate(args):
            if word.raw in ("-o", "--output") and index + 1 < len(args):
                self.record("write", args[index + 1], cwd, "sort -o output")
            elif word.raw.startswith("--output="):
                text = word.text.split("=", 1)[1]
                self.record("write", Word(text, text, text, word.expanded, False, False), cwd, "sort --output")

    def scan_patch(self, args, cwd):
        options, operands = self.split_operands(args, ("-i", "-p", "-d", "-o", "-r", "--input", "--strip", "--directory", "--output", "--reject-file"))
        if any(word.raw in ("--dry-run",) for word in options):
            return
        for index, word in enumerate(options):
            if word.raw in ("-o", "--output", "-r", "--reject-file") and index + 1 < len(options):
                self.record("write", options[index + 1], cwd, "patch output")
        if operands:
            self.record("modify", operands[0], cwd, "patch target")
        else:
            self.record_cwd("modify", cwd, "patch takes its target files from the patch text; checked as the working directory")

    def scan_git(self, args, cwd):
        repo = cwd
        index = 0
        while index < len(args):
            raw = args[index].raw
            if raw == "-C" and index + 1 < len(args):
                paths = word_paths(args[index + 1], repo)
                repo = paths[0] if paths else None
                index += 2
            elif raw == "-c" and index + 1 < len(args):
                index += 2
            elif raw in ("--git-dir", "--work-tree", "--namespace", "--exec-path") or raw.startswith(("--git-dir=", "--work-tree=")):
                self.unresolve("write", "git with %s points at a repository the text does not fix" % raw)
                return
            elif raw.startswith("-"):
                index += 1
            else:
                break

        if index >= len(args):
            return
        subcommand = args[index].raw
        rest = args[index + 1:]

        if subcommand in GIT_READ_ONLY:
            return
        if subcommand == "branch" and not any(word.raw in ("-d", "-D", "-m", "-M", "-c", "-C", "--delete", "--move", "--copy", "-f", "--force", "-u", "--set-upstream-to") for word in rest) and len([w for w in rest if not w.raw.startswith("-")]) == 0:
            return
        if subcommand in ("config", "remote", "tag", "stash") and rest and all(w.raw in ("--get", "--list", "-l", "-v", "list", "--get-all", "show", "-n", "get-url") or w.raw.startswith("--get") for w in rest[:1]):
            return

        if subcommand in ("clone", "init", "worktree"):
            operands = [word for word in rest if not word.raw.startswith("-")]
            if subcommand == "worktree" and operands and operands[0].raw in ("add", "move", "remove"):
                operands = operands[1:]
            elif subcommand == "worktree":
                return
            if subcommand == "clone":
                destination = operands[1] if len(operands) > 1 else None
                if destination is None and operands:
                    tail = os.path.basename(operands[0].text.rstrip("/"))
                    tail = re.sub(r"\.git$", "", tail)
                    self.record("create", os.path.join(cwd or "/", tail), cwd, "git clone default directory")
                elif destination is not None:
                    self.record("create", destination, cwd, "git clone destination")
                return
            for word in operands[:1]:
                self.record("create", word, cwd, "git %s target" % subcommand)
            if subcommand == "init" and not operands:
                self.record_cwd("create", repo, "git init in the working directory", recursive=False)
            return

        if subcommand == "mv":
            # git mv's own documented flags (git-mv(1)): -v/--verbose, -f/--force, -k, --sparse/--no-sparse -- none of them
            # take a separate value, and none of them is one of scan_copier's mv value-options ("-t"/"--target-directory" etc,
            # which git mv does not have), so passing `rest` straight through is safe: split_operands treats each as a bare
            # option and leaves the source(s)/destination operands untouched.
            #
            # -n/--dry-run is git mv's own no-op flag: it does nothing to the filesystem ("Do nothing; only show what would
            # happen"). scan_patch treats its own --dry-run the same way (return with no Access at all), and that is the
            # precedent this follows, over recording a conservative Access anyway: a real filing or a real frozen-directory
            # violation must still be caught by an actual (non-dry-run) git mv, so the risk this decision takes is a dry run
            # being allowed as a no-op, never a real move slipping through unrecorded.
            if any(word.raw in ("-n", "--dry-run") for word in rest):
                return
            before = len(self.result.accesses)
            self.scan_copier("mv", rest, repo, recognized_move=False)
            for access in self.result.accesses[before:]:       # v2.0.0 (part 4, K1): git's own hand, in an order's copy too
                access.by_git = True
            return

        if subcommand == "rm":
            self.scan_git_rm(rest, repo)

        self.record_cwd("modify", repo, "git %s changes the repository at the working directory (or -C target)" % subcommand)

    def scan_git_rm(self, args, repo):
        """git rm's operands are deletes, each judged as `rm` would be (with -r, a folder and what it holds). --cached
        too: the file leaves the repository at the next commit. A pathspec git matches itself (a wildcard after quoting,
        `:` magic, --pathspec-from-file) is not fixed by the text. -n/--dry-run deletes nothing."""
        options, operands = self.split_operands(args)
        if any(word.raw in ("-n", "--dry-run") for word in options):
            return
        if any(word.raw.startswith("--pathspec-from-file") for word in options):
            self.unresolve("delete", "git rm takes its paths from a file the text does not show")
            return
        recursive = any(word.raw == "-r" or (re.match(r"^-[a-zA-Z]+$", word.raw) and "r" in word.raw) for word in options)
        for word in operands:
            if word.text.startswith(":") or any(mark in word.text for mark in GLOB_CHARS):
                self.unresolve("delete", "git rm pathspec `%s` is matched by git, not fixed by the command text" % word.raw)
                continue
            self.record("delete", word, repo, "git rm operand", recursive=recursive)

    def scan_tar(self, args, cwd):
        letters = ""
        archive = None
        directory = cwd
        sources = []
        index = 0
        first = True
        while index < len(args):
            word = args[index]
            raw = word.raw
            if raw in ("-f", "--file") and index + 1 < len(args):
                archive = args[index + 1]
                index += 2
                continue
            if raw.startswith("--file="):
                text = word.text.split("=", 1)[1]
                archive = Word(text, text, text, word.expanded, False, False)
            elif raw in ("-C", "--directory") and index + 1 < len(args):
                paths = word_paths(args[index + 1], cwd)
                directory = paths[0] if paths else None
                index += 2
                continue
            elif raw.startswith("--directory="):
                text = word.text.split("=", 1)[1]
                directory = os.path.join(cwd or "/", text) if not text.startswith("/") else text
            elif raw.startswith("--"):
                if raw in ("--extract", "--get"):
                    letters += "x"
                elif raw == "--create":
                    letters += "c"
                elif raw in ("--append", "--update"):
                    letters += "r"
            elif raw.startswith("-") or (first and re.fullmatch(r"[A-Za-z]+", raw)):
                cluster = raw.lstrip("-")
                letters += cluster
                if "f" in cluster and archive is None and index + 1 < len(args) and not cluster.endswith(("C",)):
                    archive = args[index + 1]
                    index += 2
                    first = False
                    continue
            else:
                sources.append(word)
            first = False
            index += 1

        if "x" in letters:
            if directory is None:
                self.unresolve("write", "tar -x into an unknown directory")
            else:
                self.result.accesses.append(Access("create", directory, "tar extraction target", True, True))
            if archive is not None:
                self.record("read", archive, cwd, "tar archive")
        elif any(mode in letters for mode in "cru"):
            if archive is not None:
                self.record("write", archive, cwd, "tar archive being written")
            for word in sources:
                self.record("read", word, cwd, "tar source", recursive=True)
        elif archive is not None:
            self.record("read", archive, cwd, "tar archive")

    def scan_unzip(self, args, cwd):
        options, operands = self.split_operands(args, ("-d", "-x", "-P"))
        lists_only = any(re.fullmatch(r"-[a-zA-Z]*[ltpz][a-zA-Z]*", word.raw) for word in options)
        directory = cwd
        for index, word in enumerate(options):
            if word.raw == "-d" and index + 1 < len(options):
                paths = word_paths(options[index + 1], cwd)
                directory = paths[0] if paths else None
        if operands:
            self.record("read", operands[0], cwd, "unzip archive")
        if not lists_only:
            if directory is None:
                self.unresolve("write", "unzip into an unknown directory")
            else:
                self.result.accesses.append(Access("create", directory, "unzip extraction target", True, True))

    def scan_zip(self, args, cwd):
        options, operands = self.split_operands(args, ("-b", "-n", "-t", "-tt", "-x", "-i", "-P", "-O"))
        recursive = any(re.fullmatch(r"-[a-zA-Z]*r[a-zA-Z]*", word.raw) for word in options)
        if operands:
            self.record("write", operands[0], cwd, "zip archive")
            for word in operands[1:]:
                self.record("read", word, cwd, "zip source", recursive=recursive)

    def scan_curl(self, args, cwd):
        for index, word in enumerate(args):
            raw = word.raw
            if raw in ("-o", "--output", "-D", "--dump-header", "-c", "--cookie-jar", "--trace", "--stderr") and index + 1 < len(args):
                self.record("write", args[index + 1], cwd, "curl output")
            elif raw.startswith(("--output=", "--dump-header=", "--cookie-jar=")):
                text = word.text.split("=", 1)[1]
                self.record("write", Word(text, text, text, word.expanded, False, False), cwd, "curl output")
            elif raw == "--output-dir" and index + 1 < len(args):
                self.record("write", args[index + 1], cwd, "curl output directory")
            elif re.fullmatch(r"-[a-zA-Z]*[OJ][a-zA-Z]*", raw) or raw in ("--remote-name", "--remote-name-all"):
                self.record_cwd("create", cwd, "curl -O writes a file named by the server into the working directory", recursive=False)

    def scan_wget(self, args, cwd):
        wrote_named = False
        for index, word in enumerate(args):
            raw = word.raw
            if raw in ("-O", "--output-document", "-o", "--output-file", "-a", "--append-output", "-P", "--directory-prefix") and index + 1 < len(args):
                self.record("write", args[index + 1], cwd, "wget output")
                wrote_named = True
            elif raw.startswith(("--output-document=", "--output-file=", "--directory-prefix=")):
                text = word.text.split("=", 1)[1]
                self.record("write", Word(text, text, text, word.expanded, False, False), cwd, "wget output")
                wrote_named = True
        if not wrote_named:
            self.record_cwd("create", cwd, "wget writes into the working directory", recursive=False)

    # -- searchers and generic operands -------------------------------------

    def scan_searcher(self, name, args, cwd):
        takes = (
            "-e", "-f", "-m", "-A", "-B", "-C", "--include", "--exclude", "--exclude-dir", "--include-dir", "-d", "-D",
            "--regexp", "--file", "--max-count", "--label",             # grep's -E, -w, -x, -I, -L and -H take no word
        ) if name in ("grep", "egrep", "fgrep", "zgrep") else (
            "-e", "-f", "-m", "-A", "-B", "-C", "-g", "--glob", "--iglob", "-t", "--type", "-T", "--type-not", "-E", "--encoding", "-d", "--max-depth",
            "--maxdepth", "--ignore-file", "--sort", "--sortr", "--regexp", "--file", "--max-count", "-j", "--threads", "-M", "--max-columns", "-r",
            "--replace", "--after-context", "--before-context", "--context", "--color", "--colors", "--engine", "--max-filesize", "--pre",
            "--pre-glob", "--type-add", "--type-clear", "--path-separator", "--context-separator", "--field-match-separator",
            "--field-context-separator", "--dfa-size-limit", "--regex-size-limit", "--hyperlink-format", "--hostname-bin",
        ) if name == "rg" else (
            "-e", "-f", "-m", "-A", "-B", "-C", "-g", "-t", "--type", "-T", "--max-count", "--ignore", "--ignore-dir", "--ignore-file", "-G", "-W",
            "--width", "--depth", "--workers", "-p", "--path-to-ignore", "--pager",
        ) if name in ("ag", "ack") else (
            "-e", "--extension", "-t", "--type", "-E", "--exclude", "-d", "--max-depth", "-S", "--size", "-c", "--color", "-j", "-x", "-X", "--ignore-file",
            "--threads", "--min-depth", "--exact-depth", "--changed-within", "--changed-before", "-o", "--owner", "--max-results", "--format",
        ) if name in ("fd", "fdfind") else (
            "-e", "-f", "-m", "-A", "-B", "-C", "--include", "--exclude", "--exclude-dir", "--include-dir", "-d", "-D",
            "--regexp", "--file", "--max-count", "--label", "-g", "--glob", "-t", "--type", "-T", "--type-not", "-E", "-x", "-X", "-L", "--max-depth", "-I", "--ignore-file", "-w", "--width", "--sort", "-H",
        )
        options, operands = self.split_operands(args, takes, together=name in ("grep", "egrep", "fgrep", "zgrep", "rg", "ag", "ack", "fd", "fdfind"))

        if name in ("ls", "dir", "vdir"):
            recursive = any(re.fullmatch(r"-[a-zA-Z]*R[a-zA-Z]*", word.raw) or word.raw == "--recursive" for word in options)
            targets = operands or ([Word(cwd, cwd, cwd, False, False, False)] if cwd else [])
            for word in targets:
                self.record("search" if recursive else "list", word, cwd, "%s of this path" % name, recursive=recursive)
            return

        if name in ("grep", "egrep", "fgrep", "zgrep"):
            recursive = any(
                re.fullmatch(r"-[a-zA-Z]*[rR][a-zA-Z]*", word.raw) or word.raw in ("--recursive", "--dereference-recursive")
                or (word.raw.startswith("--directories=recurse"))
                for word in options
            )
            for index, word in enumerate(options):
                if word.raw == "-d" and index + 1 < len(options) and options[index + 1].raw == "recurse":
                    recursive = True
            has_pattern_option = any(
                word.raw in ("--regexp", "--file") or word.raw[-1:] in ("e", "f") and last_takes(word.raw, takes) or word.raw.startswith(("--regexp=", "--file="))
                for word in options
            )
            paths = operands if has_pattern_option else operands[1:]
            if recursive and not paths and cwd is not None:
                paths = [Word(cwd, cwd, cwd, False, False, False)]
            for word in paths:
                self.record("search" if recursive else "read", word, cwd, "%s of this path" % name, recursive=recursive)
            return

        if name in ("rg", "ag", "ack"):
            has_pattern_option = any(word.raw in ("--regexp", "--file", "--files") or word.raw[-1:] in ("e", "f") and last_takes(word.raw, takes)
                                     or word.raw.startswith(("--regexp=", "--file=")) for word in options)
            paths = operands if has_pattern_option else operands[1:]
            if not paths and cwd is not None:
                paths = [Word(cwd, cwd, cwd, False, False, False)]
            for word in paths:
                self.record("search", word, cwd, "%s walks this path" % name, recursive=True)
            return

        if name in ("fd", "fdfind"):
            paths = operands[1:] if operands else []
            if not paths and cwd is not None:
                paths = [Word(cwd, cwd, cwd, False, False, False)]
            for word in paths:
                self.record("search", word, cwd, "%s walks this path" % name, recursive=True)
            return

        if name in ("tree", "du", "locate", "plocate"):
            targets = operands or ([Word(cwd, cwd, cwd, False, False, False)] if cwd else [])
            if name in ("locate", "plocate"):
                return
            for word in targets:
                self.record("search", word, cwd, "%s walks this path" % name, recursive=True)

    def scan_generic_operands(self, args, cwd):
        """Every operand of any command, offered to decision.py as a possible read of the vault."""
        for word in args:
            raw = word.raw
            candidate = word
            if raw.startswith("--") and "=" in raw:
                text = word.text.split("=", 1)[1]
                candidate = Word(text, text, text, word.expanded, word.has_glob, word.has_brace)
            elif raw.startswith("-") and len(raw) > 1:
                continue

            if candidate.expanded or cwd is None and not candidate.text.startswith("/"):
                continue
            try:
                paths = word_paths(candidate, cwd)
            except Unparsable:
                continue
            if paths is None:
                continue
            for path in paths:
                self.result.accesses.append(Access("maybe_read", path, "operand", False, is_pathlike(candidate.text)))


def scan_command(command_text, cwd, home, tmpdir="/tmp"):
    """
    Read one Bash command line and report what it names.

    `cwd` is the working directory Claude Code reports for the call (None if unknown).
    Raises Unparsable when the text cannot be tokenised; the caller refuses.
    """
    scanner = Scanner(home, tmpdir)
    scanner.scan_script(command_text, cwd, 0)
    return scanner.result
