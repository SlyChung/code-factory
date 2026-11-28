---
type: question
# found: when the gap was found (v17.1; factory check vault: question.found, in a working goal's folder). One of:
#   build    while the goal was working: the build found it. The review's ## Misses lists it
#            (factory check vault --misses <goal> prints the section)
#   review   before the goal opened: the gap hunt (method/gap-hunt.md), the review, or a design session found it
found: build
# kind: what was missing (question.kind). One of:
#   silent         the spec says nothing the build needs
#   contradiction  two sections or requirements cannot both hold
#   interface      a contract names a condition or field nothing produces or consumes
#   untestable     a requirement can't be tested as written, false-alarms, or pins more than its sentence
#   prerequisite   the build waits on an owner step, a file or a party that no field names
#   ruling         a ruling or decision itself caused it (too broad, or made without reading what it ruled on)
#   other          none of the above
kind: silent
# A gap filed after the fact, with the owner's say, also carries: backfilled: true
tags: [question]
---

# <The question, as a sentence>

<What the build needed and did not find, with the section or requirement it concerns.> <The options, and the default.>

<v18.5: a default one edit undoes lets the task go on, on a provisional decision (method/working-with-the-owner.md):>
default:: <the default, in a sentence>
undo:: <the one edit that undoes it>

<When it is settled, a line of its own:> settled:: [[D-<nnnn> <Title>]]
