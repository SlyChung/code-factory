#!/usr/bin/env python3
"""kitskills.py -- v17.6 (K3): the kit's skills, rendered from their method pages. Standard library only.

One place per fact (method/foundations.md, rule 6): the procedure lives on its method page; a skill is that page's
sections copied under the skill's frontmatter. The committed agents/<type>/skills/<name>/SKILL.md is what render()
gives; tests/... fails when it isn't, so the two can't drift. Edit the page, then:

    python3 bin/kitskills.py write      # rewrite every skill from its page
    python3 bin/kitskills.py check      # exit 1 when a committed skill is not what its page renders
"""
import os
import sys

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (type, name) -> (page, [sections, in order], description: under 200 characters, naming when to use it)
SKILLS = {
    ("vault", "gap-hunt"): ("method/gap-hunt.md", ["The steps"],
                            "The gap hunt's nine steps for one goal before it opens. Use when reading a goal for its "
                            "design gaps, to find each one and its kind."),
    ("trade", "tests-stage"): ("method/testing.md", ["The tests order", "The pending list"],
                               "How a tests order is written: tagging, adopting, retiring, the pending list, and what "
                               "the inspector refuses. Use when writing a tests order's tests."),
}

# v19.3 (K5): the planner's three, from its procedures page
SKILLS[("planner", "plan-a-phase")] = ("method/planning.md", ["Planning a phase"],
                                       "The four questions for a phase, each no a gap. Use for a spec job, to write a "
                                       "phase's goals and tasks from the spec.")
SKILLS[("planner", "write-a-tasks-orders")] = ("method/planning.md", ["Writing a task's orders"],
                                               "The table each requirement goes through, and how an order is filed. "
                                               "Use for an orders job or a stuck job.")
SKILLS[("planner", "file-a-gap")] = ("method/planning.md", ["Filing a gap"],
                                     "What a gap is and the one command that files it: level, kind, what it holds. Use "
                                     "for anything you cannot plan.")

# v19.4 (K2): the inspector's three, from its procedures page; it rules from what its subagents return
SKILLS[("inspector", "inspect-a-tests-order")] = ("method/inspection.md", ["Inspecting a tests order"],
                                                  "The order-inspector's: brief the test-inspector, then propose the "
                                                  "verdict. Use when the brief names a tests order.")
SKILLS[("inspector", "inspect-a-code-order")] = ("method/inspection.md", ["Inspecting a code order, and a task's last",
                                                                          "Inspecting a check order (`kind: met`)"],
                                                 "The order-inspector's: the test-runner, the code-checker, the table "
                                                 "check, then the verdict. Use when the brief names a code or check "
                                                 "order.")
SKILLS[("inspector", "work-a-merge")] = ("method/inspection.md", ["Working a merge order"],
                                         "The test-runner from the commit last checked to the newest, the rows, the "
                                         "citations, then `checked`. Use when you pick a merge order.")

# v19.2 (K2): the loop's forms, one skill each, rendered from method/the-loop.md to every type that uses it
FORMS = {
    "report-done": ("Report done", "The done form: one board command with the order, the commit and a test for each "
                                   "requirement. Use when your work on an order is finished."),
    "report-stuck": ("Report stuck", "The stuck form: where it stopped and why nothing can be named. Use when you "
                                     "cannot go on and have nothing to wait on."),
    "ask-a-question": ("Ask a question", "The question form: who answers, the question, where it stopped, your "
                                         "default. Use when an order needs an answer you do not have."),
    "file-a-run-request": ("File a run request", "The run-request form: the exact command, why, where it stopped. Use "
                                                 "when an order needs a command you may not run."),
    "wait-on-an-order": ("Wait on an order", "The wait form: the order it waits on and where it stopped. Use when an "
                                             "order needs another order's result first."),
    "send-mail": ("Send mail", "When a letter is right and what it never carries. Use before writing any letter."),
    "housekeeping": ("Housekeeping", "Mailbox, repositories, then idle. Use when your job list has nothing open."),
}
# One list, read by the install too (hooks/factory_config.FORMS_BY_TYPE): found in v19.4, an agent made new got none
sys.path.insert(0, os.path.join(KIT, "hooks"))
import factory_config  # noqa: E402
FORMS_BY_TYPE = factory_config.FORMS_BY_TYPE
for _kind, _names in FORMS_BY_TYPE.items():
    for _name in _names:
        SKILLS[(_kind, _name)] = ("method/the-loop.md", [FORMS[_name][0]], FORMS[_name][1])


def section(text, heading):
    """The body of `## heading` up to the next `## `, stripped."""
    marker = "\n## %s\n" % heading
    if marker not in "\n" + text:
        raise LookupError("no section %r" % heading)
    body = ("\n" + text).split(marker, 1)[1].split("\n## ", 1)[0]
    return body.strip("\n")


def render(kind, name):
    page, sections, description = SKILLS[(kind, name)]
    with open(os.path.join(KIT, page), encoding="utf-8") as handle:
        text = handle.read()
    parts = ["---", "name: %s" % name, "description: %s" % description, "---", "",
             "<!-- Rendered from %s by bin/kitskills.py: edit the page, never this file. -->" % page, ""]
    for heading in sections:
        parts += ["## %s" % heading, "", section(text, heading), ""]
    return "\n".join(parts)


def path_of(kind, name):
    return os.path.join(KIT, "agents", kind, "skills", name, "SKILL.md")


def main(argv):
    if argv not in (["write"], ["check"]):
        sys.stderr.write("usage: kitskills.py write|check\n")
        return 2
    stale = []
    for kind, name in SKILLS:
        want, path = render(kind, name), path_of(kind, name)
        try:
            with open(path, encoding="utf-8") as handle:
                have = handle.read()
        except FileNotFoundError:
            have = None
        if have == want:
            continue
        if argv == ["write"]:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(want)
            print("wrote %s" % os.path.relpath(path, KIT))
        else:
            stale.append(os.path.relpath(path, KIT))
    for p in stale:
        print("stale: %s (python3 bin/kitskills.py write)" % p)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
