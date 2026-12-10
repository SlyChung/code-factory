# The gap hunt

**How a design session hunts a goal's design gaps before the goal opens** (the planner files the gaps it meets
as it plans, and the vault decides the ones that need the spec's words, `agents/vault/charter.md`; neither hunts). The owner's
rule (`working-with-the-owner.md`): *if a design question reaches the owner, not enough design was done before the build
started.* A gap the build finds parks a task and costs a ruling mid-build; the same gap found before the goal opens
costs one row of the unplanned board. This page turns each kind of gap the kit counts into a step.

## A gap is a question note

Every gap, found here or by the build, is filed as a question note in `Questions/<goal>/`
(`agents/vault/templates/question.md`), before any letter about it, with two properties:

- **`found:`** `review` when this hunt or a design session found it before the goal opened; `build` when the goal
  was `working`.
- **`kind:`**, one of:

| `kind` | Meaning |
| --- | --- |
| `silent` | the spec says nothing the build needs |
| `contradiction` | two sections or requirements cannot both hold |
| `interface` | a contract names a condition or field nothing produces or consumes |
| `untestable` | a requirement can't be tested as written, false-alarms, or pins more than its sentence |
| `prerequisite` | the build waits on an owner step, a file or a party that no field names |
| `ruling` | a ruling or decision itself caused it (too broad, or made without reading what it ruled on) |
| `other` | none of the above |

When it is settled, it gets `settled:: [[D-…]]`, as every question does. `factory check vault` names a note in a
working goal's folder without either property (`question.found`, `question.kind`); `factory check vault --misses <goal>`
prints the `found: build` notes as `## Misses`.

## The steps

Run them for a goal before it opens. Steps 2 to 7 are what to cover, in whatever order the goal suggests; step 8 files
each gap you find, as above, `found: review`; step 9 comes after the build.

1. **Scope.** Every section the goal builds or leans on, every contract its tasks use, and every requirement of its
   tasks. The tasks name the sections they build; the requirements are on the task notes.

2. **Build it in your head, one requirement at a time.** For each, answer:
   - where each input comes from, and whether it exists;
   - who reads each output, and whether its shape is stated;
   - what happens when an input is absent, empty, duplicated, late, torn or wrong;
   - which clock and which zone, and in what order;
   - first run, rerun, restart, upgrade.

   Each point the spec does not answer is a `silent` gap.

3. **Check the numbers.** Every threshold, window and count gets one worked example with real-looking values,
   written into the section or the decision that set it. One that false-alarms on ordinary data, or can never fire,
   is `untestable`. So is a requirement whose test would have to pin more than its sentence says.

4. **Pairs.** Read the requirements of each task two at a time, and those of tasks that share data. Two that can't
   both hold are a `contradiction`. So are two sections that say different things about one fact.

5. **Interfaces.** In every contract the goal uses: every condition it names has a producer, every field has a
   consumer, and every example parses against its shapes. Each miss is an `interface` gap. When a rule is switched
   on for every producer of a record, the hunt lists the producers, and each one's builder is checked against the
   rule; a producer left out is an `interface` gap. This is a page's rule: no check sees it.

6. **What isn't a task.** Every owner file, install, credential, data set or other party a task needs is named in
   its `setup::` block, or as an owner item in `waits_for`. One that isn't is a `prerequisite` gap: the build would
   stop on it with nothing on the board saying why.

   Then plan what the goal will need run on the machine. **`## Operations`** lists each move, switchover and
   library release the goal contains, its steps in order and who files each; a library release names its consumers.
   **`## Survey`** lists the read-only questions about the machine that its tasks depend on, filed together in the
   goal's opening batch, never one at a time inside the work they inform. "None." is an answer; a missing section
   is not.

7. **Read before ruling.** A ruling on what a file may contain names the file's lines, after reading them, as a list
   of what is kept and what is removed, never as a category ("test fixtures go"). A ruling that can't read its target
   says so, and asks the owning trade for the list first. A broad ruling made without reading is how one gap becomes
   five; when it happens, the gaps it caused are `ruling`.

8. **Each gap becomes a row of the unplanned board, which the vault files from your letter:** `factory board gap add
   <phase> <level> "<what is missing>" --kind <kind> --holds <ids>`, naming its question note. One at goal or task level
   holds its goal from opening. The design session with the owner settles it; the change that fills it closes it (`gap
   close <gap-n> --by`).

9. **After the build.** When the goal is accomplished, compare the kinds under its `## Misses` with the kinds this
   hunt found. A kind that keeps getting through, found in build more than in review, earns a step on
   this page: a letter to the factory's `issues` mailbox asking for it. That is how the page grows.

## What is counted

The monitor counts the notes; nobody counts by hand.

- **The Roadmap's goal card:** design gaps found in build, per requirement, and found in review; the kinds largest
  first on hover. When the goal is accomplished the count freezes as its design score. A note filed afterwards is
  left out, unless it carries `backfilled: true`: a gap filed after the fact, with the owner's say, counted and
  marked.
- **The Efficiency screen:** gaps found in build per requirement, phase by phase, so the next phase compares against
  this one.
- **The base measures:** `gaps.<found>.<kind>.<goal>`, per day.

A hand-written item under `## Misses` that links no note stays, and is counted as found in build. File it as a note
when you can: a note has a kind.
