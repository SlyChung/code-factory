# CODE_STYLE.md

_Import this file by path; never copy it. Add `@~/Projects/ELIOT/_claude_docs/_claude_docs/_roots/CODE_STYLE_V3.md` to the project's `CLAUDE.md` so it loads every session._

_How I want code written and presented. Craft, not architecture — project rules live in `CLAUDE.md`._

**The governing idea:** code should read as close to plain English as the language allows. Everything below serves that.

---

## Maintaining this file

When I say **"style note:"** or **"add to style:"** — append it here.

- **Write it as an instruction, not a preference.** "Name booleans as statements," not "I like booleans that read as statements."
- **One line per entry, dated.** If it needs a paragraph it's a project rule, not a style rule.
- **File it under a heading and tell me which one.** Pick, don't ask.
- **If it contradicts an existing entry, say so before replacing it.** I may have changed my mind, or forgotten I'd already decided. Those are different and both worth knowing.
- **Keep it concise.** Shorter files get followed more reliably — that's the point of the discipline, not tidiness. Merging two overlapping rules beats keeping both.
- **When it gets long, split it.** Move sections into sibling topic files and make this the index: one line per file saying what it covers. List them as plain paths, **not** `@` imports — an `@` import loads every session, whereas a plain path gets opened only when it's relevant.
- **Keep a version line at the top of the file.** Format: `Last updated: YYYY-MM-DD | Revision N`. Update both the date and increment the revision every time the file is changed. This lets you compare versions across projects at a glance.

Last updated: 2026-08-29 | Revision 2

---

## Naming

- **Functions are verb phrases, variables are noun phrases** — so a call reads as a sentence: `fetch_missing_bodies()`, `body = fetch_body(msgid)`. (2026-08-21)
- Booleans read as statements so `if` reads as plain English: `if sky_red: panic()`, not `if is_sky_red`. Name them `first_run`, `complete`, `verbose` — not `is_first_run`, `is_complete`, `is_verbose`. (2026-08-21)
- **A name carries only what isn't already implied by context.** With one manifest, `fetch_missing_bodies()` — saying "from_manifest" adds nothing. With several, the qualifier earns its place. (2026-08-21)
- **Don't repeat a parameter's noun in the function name.** `fetch_missing_bodies(archive_manifest)`, not `fetch_missing_bodies_from_manifest(archive_manifest)` — the argument already said it. (2026-08-21)
- Singular and plural carry the one-versus-many distinction: `fetch_body` takes an id, `fetch_missing_bodies` returns a set. (2026-08-21)
- Prefer a named intermediate variable over a comment explaining a dense expression. A good name is a comment that can't go stale. (2026-08-21)

## Comments

- **Header block on every file, class, and function** — what it's for and what context it sits in, before any code. (2026-08-21)
- **Comments let me walk the code.** One brief comment per logical group, not per line. The comments alone should read as a summary of what the block does. (2026-08-21)
- Default to explaining **why** — the reasoning, especially where the obvious approach was rejected. (2026-08-21)
- But **plainly restate a line when the line is genuinely hard to read**: dense expressions, regex, bit manipulation, non-obvious API behavior. "Never explain what" is wrong; explaining what is right exactly when the code can't say it itself. (2026-08-21)
- Where a rule prevents a specific failure, name the failure: "X, because otherwise Y happens silently." (2026-08-21)
- Use `§ANCHOR` markers for concepts referenced from more than one place, so they're searchable. (2026-08-21)

## Layout

- **Blank lines between logical groups.** The same groups the walking comments mark — comment and blank line define the same unit. Dense code is hard to read even when it's correct. (2026-08-21)
- **Brackets and braces stand alone when the contents span more than one item.** Allman style in brace languages; multi-item literals get one item per line with the opening and closing brackets on their own lines. (2026-08-21)
- Single-item or trivially short contents can stay inline. The rule is about scanability, not symmetry. (2026-08-21)

## Readability

- Optimize for someone reading this cold in a year, not for brevity. (2026-08-21)

## Structure

- _(shape: "I/O at the edges, logic in the middle, so logic is testable without mocks.")_

## Errors and edge cases

- Distinguish states explicitly instead of encoding them as absence. If a missing value could mean two things, it needs to become two values. (2026-08-21)
- Fail loudly on missing config rather than falling back to a default. A silent default hides a misconfiguration until it has caused damage. (2026-08-21)

## Tests

- **Write the demonstration before the code it demonstrates.** A test written afterwards agrees with whatever was built, which is the one thing it must not do. (2026-08-29)
- **A demonstration that will not pass is a finding — do not adjust it to match the code.** The exception is when the *specification* moved underneath it: then the demonstration changes and the amendment records which clause moved. Those are different events and both get written down. (2026-08-29)
- **A test for unbuilt work fails loudly with a named reason, never skips.** A skip hides; a failure saying which phase is missing accumulates visibly and goes green in one block. (2026-08-29)
- **Assert over structure, not text.** Walk the AST for identifiers, literals and imports rather than substring-scanning the source — a text scan flags "checking" for containing "checkin", and a suite that cries wolf stops being believed. (2026-08-29)
- **Run at least one demonstration against data you did not author.** Fixtures agree with whatever you wrote; real inputs surface the cases you would not have thought to fabricate. (2026-08-29)

## Program output

- _(shape: "Log lines are one per event, greppable, no progress bars or ASCII art.")_

## READMEs

- Do not mention Claude, CLAUDE.md, CODE_STYLE.md, or any AI tooling files in READMEs. (2026-08-21)
- Open with one sentence saying what the project does, then one sentence saying what it doesn't do or care about. (2026-08-21)
- Quick start section early — numbered shell commands a reader can copy-paste to get running. (2026-08-21)
- Show real config and real output, not abstract descriptions. Include actual TOML blocks, actual JSON from a run, actual directory trees. (2026-08-21)
- Explain mechanisms that aren't obvious (lockfile, atomic writes, disposition logic) in plain language with numbered scenarios. (2026-08-21)
- File structure uses a tree diagram with inline `#` comments — one short phrase per entry. (2026-08-21)
- Tables for reference data (exit codes, field values). Prose for concepts. Don't mix them. (2026-08-21)
- End with constraints or design decisions — the "why not" section that saves a future reader from re-asking. (2026-08-21)

---

## How I want to work

- Build incrementally and let me understand each piece. Don't jump to a full implementation while I'm still working out the shape. (2026-08-21)
- When I've asked for a specific phase, stop at the end of it. (2026-08-21)
- If a spec I wrote is wrong or unimplementable, **report it as a finding** — don't route around it, and don't satisfy it literally once the intent has clearly broken. (2026-08-21)
- Tell me what surprised you. (2026-08-21)
- Push back when something looks wrong. I'd rather argue now than find out later. (2026-08-21)
- **Commit at every checkpoint the work already defines** — the end of a phase, a passing demonstration, a decision taken. Do not batch several into one: once files span them, the history cannot be split without hunk surgery, and squashing later is cheap while unsquashing is not. (2026-08-29)
- **Name a checkpoint's whole ritual** — report, commit, update the register. Whatever is not named is what gets skipped, every time. (2026-08-29)
- **When a specification is written before the code, the first phase produces only the list of places the two disagree** — as a file, not a conversation. It is the cheapest phase and the highest-yield, and it finds what the task list forgot to mention. (2026-08-29)
- **Keep a running register of decisions needed and what each one blocks.** Questions that surface one at a time interrupt one phase each; a list lets several be answered at once. (2026-08-29)
- **Fix a one-word documentation bug on sight, with a note in the report.** A finding that costs less to fix than to describe should not be queued — the next reader hits the same confusion. (2026-08-29)
