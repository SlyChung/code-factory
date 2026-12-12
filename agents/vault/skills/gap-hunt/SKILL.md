---
name: gap-hunt
description: The gap hunt's nine steps for one goal before it opens. Use when reading a goal for its design gaps, to find each one and its kind.
---

<!-- Rendered from method/gap-hunt.md by bin/kitskills.py: edit the page, never this file. -->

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
