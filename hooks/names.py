"""names.py -- what everything in a factory is called (method/naming.md; v2.0.0, part 1, K2). The one place that builds
and reads these names: every other file asks it, and tests/test_v2_0_0_names.py finds a name's pattern written elsewhere.

    p3, p8b                          a phase; one added between two others takes a letter
    p3-clock                         a goal: its phase, then its words
    p3-t212-work_room                a task: the phase it was filed in, its number, its owner's stem
    p3-t212-wo27-keep-old-store      a work order: its task's phase and number, its own, what it does
    wo28-mail                        one with no task
    p3-t212-q44, p3-t212-run12, p3-t212-gap115      a question, a run request, a gap; p3-gap115, q44 with no task
    t212-r1, p3-clock-r1             a requirement of a task, of a goal
    0.3.0                            the project's version; the tag it leaves in each repository is v0.3.0 (K7)

**The number is the identity, the words are a label:** t212, wo27, q44, run12 and gap115 each name one thing for good. A
command takes either form, and a name whose label is out of date finds its item by its number (find). A goal's name is its
identity.

Standard library only; Python 3.10: the hooks, the commands, the MCP server and the monitor all import it.
"""
import functools
import re

KINDS = {"tasks": "t", "orders": "wo", "questions": "q", "runs": "run", "gaps": "gap"}
PHASE = r"(?:0|[1-9][0-9]{0,2})[a-z]?"
NUMBER = r"[1-9][0-9]*"
STEM = r"(?!(?:t|wo|q|run|gap|r)[0-9]+(?![a-z0-9_]))[a-z][a-z0-9_]*"
IDENTITY = r"(?:t|wo|q|run|gap)" + NUMBER                         # t212, wo27, q44, run12, gap115
WORD = r"(?!(?:t|wo|q|run|gap|r)[0-9]+(?![a-z0-9]))[a-z0-9]+"     # a label's word: never one that reads as an identity
WORDS = WORD + r"(?:-" + WORD + r")*"
GOAL = r"p" + PHASE + r"-" + WORDS
TASK = r"p" + PHASE + r"-t" + NUMBER + r"-" + STEM
WHERE = r"(?:p" + PHASE + r"-(?:t" + NUMBER + r"-)?)?"            # what a name says of its phase and task, if anything
ORDER = WHERE + r"wo" + NUMBER + r"-" + WORDS
BESIDE = WHERE + r"(?:q|run|gap)" + NUMBER
ANY = r"(?:%s|%s|%s|%s)" % (TASK, ORDER, BESIDE, GOAL)
OLDER_TASK = r"[a-z0-9]+(?:-[a-z0-9]+)*-t[0-9]+"                    # as factories of v21 and before named one (bin/takein.py reads theirs)
REQUIREMENT = r"(?:t" + NUMBER + r"|" + GOAL + r")-r" + NUMBER

PHASE_RE = re.compile(r"p(%s)" % PHASE)
PHASE_NUMBER_RE = re.compile(PHASE)
STEM_RE = re.compile(STEM)
REQUIREMENTS_RE = re.compile(r"(?<![A-Za-z0-9_-])(?:%s|%s)-r%s(?![A-Za-z0-9_-])" % (r"t" + NUMBER, GOAL, NUMBER))
GOAL_RE = re.compile(GOAL)
TASK_RE = re.compile(TASK)
ORDER_RE = re.compile(ORDER)
REQUIREMENT_RE = re.compile(r"(%s)-r(%s)" % (r"t" + NUMBER + r"|" + GOAL, NUMBER))
_NUMBER_RES = {kind: re.compile(r"(?:%s)?%s(%s)(?:-[a-z0-9_-]+)?" % (WHERE, word, NUMBER)) for kind, word in KINDS.items()}
_NUMBER_RES["tasks"] = re.compile(r"(?:p%s-)?t(%s)(?:-%s)?" % (PHASE, NUMBER, STEM))
_NUMBER_RES["questions"] = re.compile(r"%sq(%s)" % (WHERE, NUMBER))
_NUMBER_RES["runs"] = re.compile(r"%srun(%s)" % (WHERE, NUMBER))
_NUMBER_RES["gaps"] = re.compile(r"%sgap(%s)" % (WHERE, NUMBER))
IN_TEXT_RE = re.compile(r"(?<![A-Za-z0-9_-])(?:%s|%s)(?![A-Za-z0-9_]|-[A-Za-z0-9])" % (ANY, IDENTITY))
IDENTITY_WORD_RE = re.compile(r"(?<![a-z0-9])(t|wo|q|run|gap|r)([0-9]+)(?![a-z0-9])")
JOINED_RE = re.compile(r"\w+(?:-+\w+)*")
HYPHENS_RE = re.compile("[\u00ad\u2010-\u2015\u2212\ufe58\ufe63\uff0d]")           # what a hyphen is also written with
PLACED_RE = re.compile(r"(?:p[0-9]+[a-z]?|(?:t|wo|q|run|gap|r)[0-9]+)", re.I)
LABEL_LENGTH = 40
VERSION_RE = re.compile(r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})")


# ---------------------------------------------------------------- phases

def phase_number(text):
    """"p8b", "8b" or "phase 8b" -> "8b"; None when it is no phase."""
    m = re.fullmatch(r"(?:p|phase[ -]?)?0*(%s)" % PHASE, str(text if text is not None else "").strip().lower())
    return m.group(1) if m else None


def phase(number):
    """The phase's name: 3 -> "p3"."""
    found = phase_number(number)
    if found is None:
        raise ValueError("%r is no phase (a number, with a letter for one added between two: 8, 8b)" % (number,))
    return "p" + found


def phase_key(number):
    """What sorts phases as they are done: 8, 8b, 9, 10; what is no phase, last."""
    m = re.fullmatch(r"([0-9]+)([a-z]?)", phase_number(number) or "")
    return (0, int(m.group(1)), m.group(2)) if m else (1, 0, str(number or ""))


@functools.lru_cache(maxsize=1 << 16)
def sort_key(name):
    """What sorts names of one kind: by number, the first filed first (t2 before t10, whatever phase each is of); goals by phase."""
    kind = kind_of(name)
    if kind in KINDS:
        return (0, 0, ""), number_in(kind, name), name
    return phase_key(filed_in(name)), 0, str(name)


def first_filed(pair):
    """sort_key of a pair's name: for the items of a part of the record."""
    return sort_key(pair[0])


def filed_in(name):
    """The number of the phase a name says it was filed in, or None."""
    m = re.match(r"p(%s)-" % PHASE, name or "")
    return m.group(1) if m else None


# ---------------------------------------------------------------- building

def label(text, most=5, least=1, length=LABEL_LENGTH):
    """What an order does, as its last part: two to five words when a person or an agent gives it. Raises ValueError."""
    said = re.sub(r"[^a-z0-9]+", "-", re.sub(r"[’'`]", "", str(text or "").lower())).strip("-")
    n = len(said.split("-")) if said else 0
    if not least <= n <= most or len(said) > length or not re.fullmatch(WORDS, said):
        raise ValueError("%r is not what an order does in %s words, like keep-old-store (at most %d characters, none of them a "
                         "number like t2 or wo7)" % (text, "%d to %d" % (least, most), length))
    return said


def goal(phase_, words):
    name = "%s-%s" % (phase(phase_), words)
    if not GOAL_RE.fullmatch(name):
        raise ValueError("%r is not a goal's name (its phase and its words, like p3-clock)" % name)
    return name


def task(phase_, number, owner):
    name = "%s-t%d-%s" % (phase(phase_), number, owner)
    if not TASK_RE.fullmatch(name):
        raise ValueError("%r is not an agent's stem" % (owner,))
    return name


def where(task_=None, phase_=None):
    """What an order's or a question's name begins with: its task's phase and number, a phase, or nothing. A task said by its number
    alone, one the board does not know, gives nothing: a name of its number and no phase is no name."""
    if task_:
        m = re.match(r"(p%s-t%s)(?:-|$)" % (PHASE, NUMBER), task_)
        if m:
            return m.group(1) + "-"
        phase_ = filed_in(task_)                                  # a goal
    return phase(phase_) + "-" if phase_ else ""


def order(number, what, task_=None):
    return "%swo%d-%s" % (where(task_), number, label(what, most=6))


def beside(kind, number, task_=None, phase_=None):
    """A question's, a run request's or a gap's name."""
    return "%s%s%d" % (where(task_, phase_), KINDS[kind], number)


def requirement(owner, number):
    """A requirement of a goal or a task: a task's by its number alone, so giving the task away changes none."""
    n = number_in("tasks", owner)
    return "%s-r%d" % (owner if n is None else "t%d" % n, number)


# ---------------------------------------------------------------- reading

def number_in(kind, text):
    """The number a name of that kind carries, short (wo27) or full; None when it is none."""
    m = _NUMBER_RES[kind].fullmatch(str(text if text is not None else "").strip().lower())
    return int(m.group(1)) if m else None


def kind_of(text):
    """"tasks", "orders", "questions", "runs", "gaps" or "goals" of a name in either form, or None."""
    for kind in KINDS:
        if number_in(kind, text) is not None:
            return kind
    return "goals" if GOAL_RE.fullmatch(str(text or "")) else None


def short(name):
    """A name's identity: p3-t212-wo27-keep-old-store -> wo27. A goal's is its name."""
    kind = kind_of(name)
    return "%s%d" % (KINDS[kind], number_in(kind, name)) if kind in KINDS else name


def find(ids, kind, text):
    """The ID among ids that text names, by its number, whatever its label says; None when there is none."""
    if text in ids:
        return text
    n = number_in(kind, text)
    return next((i for i in ids if number_in(kind, i) == n), None) if n is not None else None


def owner(task_):
    """The stem of the agent a task is, as its name says: its last part."""
    m = re.fullmatch(r"p%s-t%s-(%s)" % (PHASE, NUMBER, STEM), task_ or "")
    return m.group(1) if m else None


def renamed(text, moves):
    """text with every name of moves ({former: new}) written as it is now: a goal's requirements too, never a longer name that
    only begins like it (p3-clock in p3-clock-store, or in a letter's file name)."""
    if not moves:
        return text
    pattern = re.compile(r"(?<![A-Za-z0-9_-])(%s)(?=-r[0-9]+(?![A-Za-z0-9_-])|(?![A-Za-z0-9_-]))" % "|".join(
        re.escape(n) for n in sorted(moves, key=len, reverse=True)))
    return pattern.sub(lambda m: moves[m.group(1)], text)


class Known:
    """The names a board holds now, so any form of one is read as the name it has: tasks and orders by number, a goal by its
    name or one it had. goals: its goals' names, or {any name of a goal: the one it has}."""

    def __init__(self, goals=(), tasks=(), orders=(), questions=(), gaps=()):
        self.goals = dict(goals) if isinstance(goals, dict) else {g: g for g in goals}
        self.kinds = {kind: {number_in(kind, i): i for i in ids} for kind, ids in (
            ("tasks", tasks), ("orders", orders), ("questions", questions), ("gaps", gaps))}

    def get(self, kind, text):
        """The name that text names now, or None."""
        if kind == "goals":
            return self.goals.get(text)
        n = text if isinstance(text, int) and not isinstance(text, bool) else number_in(kind, text)
        return self.kinds.get(kind, {}).get(n) if n is not None else None

    def now(self, text):
        """Any name as it is now; what is none of the board's, as it stands."""
        kind = kind_of(text)
        return (self.get(kind, text) if kind else self.goals.get(text)) or text

    def of_order(self, order_):
        """The task an order's name says it is of, by the name it has now, or None."""
        t = task_in(order_)
        return (self.get("tasks", t) or t) if t else None


def task_in(name):
    """The identity of the task a name says it is of ("t212"), or None."""
    m = re.match(r"(?:p%s-)?(t%s)(?:-|$)" % (PHASE, NUMBER), name or "")
    return m.group(1) if m else None


def begins_with_a_task(text):
    """Whether a name begins with a task's, in this shape or an older one: p3-t212-r1, t07-r2. None of the spec's requirements does."""
    return bool(re.match(r"(?:p[0-9]+[a-z]?-)?t[0-9]+-", text))


def labelled(text):
    """v2.0.0 (part 6, K1): the joined words of a text that hold a phase or an identity and a word beside it: a goal's, a task's, an order's or a
    requirement's name, whatever its form and whatever stands round it, a letter's file name too. wo7, t4-r2 and p3 hold no word. With no hyphen, only
    a phase or an order tells it from a program's own t1_end."""
    for m in JOINED_RE.finditer(HYPHENS_RE.sub("-", text or "")):
        # a letter's file name holds what it is about, and writes t4 as t-4 (mailnames.slugify): no such name goes
        letter = re.match(r"[0-9]{4}-[0-9]{2}-[0-9]{2}-.*[A-Za-z]{2}", m.group(0))
        parts = re.split(r"[-_]+", re.sub(r"(?<![A-Za-z0-9])(t|wo|q|run|gap|r|p)-(?=[0-9]+(?![A-Za-z0-9]))", r"\1", m.group(0), flags=re.I))
        placed = [w for w in parts if PLACED_RE.fullmatch(w)]
        if letter or placed and ("-" in m.group(0) or any(w[0] in "pPwW" for w in placed)) and any(re.search(r"[^\W\d]", w) and not PLACED_RE.fullmatch(w) for w in parts):
            yield m.group(0)


def requirement_of(rid):
    """-> (its owner: a goal's name or a task's identity, its number), or None."""
    m = REQUIREMENT_RE.fullmatch(rid or "")
    return (m.group(1), int(m.group(2))) if m else None


def in_text(text):
    """Every name in a text, in order, in the form it is written."""
    return [m.group(0) for m in IN_TEXT_RE.finditer(text or "")]


def owners_in(text):
    """The task (t212) or the goal of every requirement a text names: `t212-r1 fails again` -> ["t212"]."""
    return [requirement_of(m.group(0))[0] for m in REQUIREMENTS_RE.finditer(text or "")]


def first_generation(slug):
    """Whether a letter's slug begins with an order as the first generation wrote it, wo-<n>."""
    return bool(re.match(r"wo-[0-9]+(?:-|$)", slug or ""))


def shell_order():
    """An order's full name, and its number with no word after it (wo27, p3-t212-wo27, and the first generation's wo-<n>), as
    `sed -E` reads patterns: the commit-msg hook is a shell script, filled in with these by `factory apply`. -> (the one, the
    other)."""
    before = r"(p[0-9]+[a-z]?-(t[1-9][0-9]*-)?)?"
    return before + r"wo[1-9][0-9]*(-[a-z0-9]+)+", before + r"wo-?[1-9][0-9]*"


def opening(text, kind="orders"):
    """The number a line begins with: `wo27: write the tests` -> 27, the full name too; None where it begins with none."""
    m = re.match(r"\s*([a-z0-9_-]+)(?![A-Za-z0-9_-])", text or "")
    return number_in(kind, m.group(1)) if m else None


def goal_at(slug):
    """The words a letter's slug begins with when they begin as a goal's name does, or None. Which goal, if any, only the board
    can say: its name is the first words of these (p3-clock of p3-clock-ready-for-review)."""
    return slug if GOAL_RE.fullmatch(slug or "") else None


def split_identities(text):
    """A label or a slug with no word that reads as an identity: t3 -> t-3."""
    return IDENTITY_WORD_RE.sub(r"\1-\2", text)


# ---------------------------------------------------------------- the project's version (K7)

def version_key(text):
    """"0.10.0" -> (0, 10, 0), what sorts versions; None when it is no version of three numbers."""
    m = VERSION_RE.fullmatch(text) if isinstance(text, str) else None
    return tuple(int(n) for n in m.groups()) if m else None


def version_after(now, phase):
    """The version closing a phase makes, `now` being the newest there is. Before 1.0.0 the phase's number is the middle one, and
    where that would not go up (a phase with a letter, or closed after a later one) the last number is raised. From 1.0.0 on each
    closed phase raises the middle one."""
    first, middle, last = version_key(now)
    if first:
        return "%d.%d.0" % (first, middle + 1)
    _, number, letter = phase_key(phase)
    return "0.%d.0" % number if not letter and number > middle else "0.%d.%d" % (middle, last + 1)


def version_tag(version):
    return "v" + version
