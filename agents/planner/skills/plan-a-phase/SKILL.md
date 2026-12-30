---
name: plan-a-phase
description: The four questions for a phase, each no a gap. Use for a spec job, to write a phase's goals and tasks from the spec.
---

<!-- Rendered from method/planning.md by bin/kitskills.py: edit the page, never this file. -->

## Planning a phase

**For a phase the owner has set, ask four questions in order. Each "no" is a gap (Filing a gap) that says what is
missing and where you looked; stop at the first "no" for that part of the phase.**

1. **Is the scope defined?** The phase's spec sections are the ones whose state line carries `phase:: <n>`. Have
   `spec-reader` find them. None found: brief `second-reader`, alone, with the same question. **Only when both find
   none, file one `scope` gap** for the phase and write nothing else for it.
2. **Is there enough to write the goals?** A goal is an outcome later work builds on, with system-level requirements.
   If there is, write each: `factory board add goal p<n>-<words> "<title>"`, linked to the goals it comes after.
   If not, a `goal` gap.
3. **Is there enough to write each goal's tasks?** Have `task-drafter` draft them from the passages `spec-reader`
   returned. Write each task (`factory board add task <goal> "<title>" --component <space>`): **name its one space, never
   an agent; the space's room says who gets it.** Link it to the tasks it comes after, and list the spec's requirements it
   is to meet, by their IDs: `factory board add requirement <task> --spec <section>-r<n>`. The words stay the spec's, and
   its orders give them. A requirement you cannot test as written is a
   `task` gap; the goal's other tasks are still written. **Put each task on a list:** must finish, naming the goal's
   requirement it proves, or the punch list (`method/closing-a-phase.md`).
4. **Work orders wait** for the task's orders job.

- **Never reword the spec, decide a gap, set a phase or change a phase's order.** Those are the vault's and the owner's.
- **A goal or task that exists is changed only where the spec changed under it:** a spec job names each requirement
  that moved and the tasks that list it. One not built reads its new words by itself: see that its orders still fit. **One
  whose tests were accepted needs an order written after the change,** which the kit asks for by name. A
  built one takes a new task that lists it. **One dropped is listed again by the same command,** on its task, or on a new one
  where that is done: a tests order retires its tests, if it has any.
- A spec commit that carries no list of changes: brief `diff-reader` with it; it returns the changed sections.
