# The vault's layout

The vault is laid out for a person browsing it in Obsidian. `spec-system.md` says what each note is; this page
says where it lives. Every factory's vault follows it. The vault files every note but the conformance record, which the
inspector files, and the board's notes, which the kit renders from the record.

## The rule

- **At most one level of folders inside each top folder.** A folder's name is plain words or a goal's ID: no
  numbers standing for order, no audiences.
- **A note is filed once, when it is written, and never moves,** with the one exception below. A finished goal's
  folders stop changing. Nothing moves to an archive: git is the history.
- **Links are by note name, never by path.** The layout depends on it: a note's folder can change without a link
  changing. A link by path is a `layout.path-link` finding.

## Where each note lives

| Note | Lives in |
| --- | --- |
| a goal | `Board/Goals/<goal>.md`, flat: one note per goal, and there are few |
| a task or chore | `Board/Tasks/<goal>/<task>.md` |
| a task's conformance record | `Conformance/<goal>/<task>.md`, by the inspector |
| a goal's own conformance record | `Conformance/<goal>/<goal>.md` |
| an open or settled question | `Questions/<goal>/<title>.md`, or `Questions/Later/` |
| a decision | `Decisions/<goal>/D-nnnn <Title>.md`, or `Decisions/Before phases/` |
| a spec page | `Specs/<Area>/<Page>.md` |
| a contract | `Specs/Interfaces/<Page>.md` |

### The board and its record

- `Board/Tasks/<goal>/<task>.md`. A task is filed under its goal when it is written and never moves,
  whatever its state. Its `goal:` names the same goal as its folder; one that does not is a misfiled note.
- **A task carried to the next goal stays filed under the goal that gave it.** The giving goal's note says so,
  one line a task: `carried forward:: [[<task>]] - `<requirement>` <why>`, the requirement optional (whole, or its
  suffix: `[[<task>]]-`r3`, <why>` reads the same), and `· to [[<goal>]]` at the end when the receiver is not the
  goal whose `after:` names this one. A line naming another goal's task carries it into that goal, where it lives.
  The kit counts the task the receiver's from then on; neither goal is accomplished while it is undone and not
  carried on. In an open phase with lists nobody writes the line by hand: what the punch list holds is carried when the
  phase closes (`factory board carry`, method/closing-a-phase.md).
- `Conformance/<goal>/<task>.md`, by the inspector, the same way: under the goal of the task it proves.

### Questions

- `Questions/<goal>/<title>.md` holds a question a goal must settle before or during its build, so a goal's
  folder is its design session's agenda.
- `Questions/Later/` holds a question no goal has taken yet. When a goal takes one, it moves to that goal's
  folder: the one move the layout allows, made with `git mv` so the history follows it.
- **A settled question stays where it is.** It carries a `settled::` line naming the decision note that settled it:
  `settled:: [[D-0042 The store keeps raw ticks]]`. A question with no `settled::` line is open, and an open
  question in a goal's folder is a gap of that goal, filed on the unplanned board (`method/board.md`).
- **A design gap is a question note in its goal's folder, filed before any letter about it,** with `found: build`
  (found while the goal is `working`) or `found: review` (found before it opened), and a `kind:` from
  `method/gap-hunt.md`. The kit counts them; `factory check vault` names one without either.

### Decisions

- `Decisions/<goal>/D-nnnn <Title>.md`, under the goal that was working when the decision was made. A kit
  release's decision note goes there too.
- `Decisions/Before phases/` holds anything made before the first goal started.
- **IDs and names do not change** when a decision is filed, so every link by name keeps working.

### The spec

- `Specs/<Area>/<Page>.md`. A system area is a part of the finished system, named the way the spec names it:
  the parts a person would point at on a diagram of the running system, not the phases that build them.
- **The vault proposes its areas, and the owner approves them as a decision note,** before any page moves.
- **A page lives in one area and never moves when a later phase builds more of it.** Each goal's tasks
  name the sections the goal builds: that list is the phase's view of the spec.
- **One map page per area is allowed:** `Specs/<Area>/<Area>.md`, linking the area's pages in reading order, for
  Obsidian's folder view. Its absence is not a finding.
- `Specs/Interfaces/` stays where it is: a contract belongs to the two parts it joins, not to either one.

## Finding your way

- **Goal folders sort by ID, not by phase,** in Obsidian's file tree. `Home.md` keeps the phase line in order,
  with a link to each goal: that is where a person starts.
- A goal's story is its folders: its tasks, their conformance, its questions and its decisions, each under its
  ID.

## Moving a vault into this layout

**A factory keeps working through the move.** The kit reads the flat layout and the grouped one alike: the
monitor, the vault check, the fences and the records all find a note by its ID wherever it sits.

- **Move with `git mv`,** one folder at a time, in its own commit, so each note's history follows it: a task's
  states and a requirement's proven day survive the move. The inspector moves `Conformance/` in its own
  repository.
- **A `check:: vault` line names paths,** the one place the vault does: the commit that moves a note rewrites
  every `check::` line that names it.
- **Until a folder is moved, `factory check vault` lists each of its notes as `layout.ungrouped`:** a finding, not
  a failure, so nothing is held while the move is under way.
- **The vault proposes its spec areas as a decision for the owner before it moves `Specs/`.**
- The check names a note filed in the wrong place:
  - a task whose folder is not its goal;
  - a decision filed under a goal that had not started when the decision was made (the day it was first
    committed, against the goal's `started:`);
  - a folder inside a top folder's folder, or one named with a number for order.
