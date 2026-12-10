# Code style

**How code is written and presented in a factory. Craft, not architecture:** a repository's own description, linter and
formatter commands live in its `CLAUDE.md`. A project adds its own style rules on a page in its vault; this page changes
only with the kit.

**The governing idea:** code should read as close to plain English as the language allows. Everything
below serves that.

## Naming

- **Functions are verb phrases, variables are noun phrases,** so a call reads as a sentence:
  `fetch_missing_bodies()`, `body = fetch_body(msgid)`.
- **Booleans read as statements,** so `if` reads as plain English: `if sky_red: panic()`, not
  `if is_sky_red`. Name them `first_run`, `complete`, `verbose`.
- **A name carries only what isn't already implied by context.** With one manifest,
  `fetch_missing_bodies()`; with several, the qualifier earns its place.
- **Don't repeat a parameter's noun in the function name.** `fetch_missing_bodies(archive_manifest)`, not
  `fetch_missing_bodies_from_manifest(archive_manifest)`.
- **Singular and plural carry the one-versus-many distinction:** `fetch_body` takes an id,
  `fetch_missing_bodies` returns a set.
- **Prefer a named intermediate variable over a comment explaining a dense expression.** A good name is a
  comment that can't go stale.

## Comments

- **A header block on every file, class and function:** what it's for and what context it sits in,
  before any code, so a reader meets its purpose before its code.
- **Comments let a reader walk the code.** One brief comment per logical group, not per line. The comments
  alone should read as a summary of what the block does.
- **Default to explaining why:** the reasoning, especially where the obvious approach was rejected.
- **Plainly restate a line when the line is genuinely hard to read:** dense expressions, regex, bit
  manipulation, non-obvious API behaviour.
- **Where a rule prevents a specific failure, name the failure:** "X, because otherwise Y happens
  silently."
- **Use `§ANCHOR` markers** for concepts referenced from more than one place, so they're searchable.

## Layout

- **Blank lines between logical groups,** the same groups the walking comments mark.
- **Brackets and braces stand alone when the contents span more than one item.** Multi-item literals get
  one item per line, with the opening and closing brackets on their own lines.
- **Single-item or trivially short contents can stay inline.** The rule is about scanability, not symmetry.
- **Optimise for someone reading this cold in a year,** not for brevity.

## Errors and edge cases

- **Distinguish states explicitly instead of encoding them as absence.** If a missing value could mean two
  things, it needs to become two values.
- **Fail loudly on missing config rather than falling back to a default.** A silent default hides a
  misconfiguration until it has caused damage.

## Tests

- **Write the demonstration before the code it demonstrates.** A test written afterwards agrees with
  whatever was built, which is the one thing it must not do.
- **A demonstration that will not pass is a finding: do not adjust it to match the code.** The exception
  is when the specification moved underneath it; then the demonstration changes and the amendment records
  which clause moved.
- **A test for unbuilt work goes on the pending list (`testing.md`) and runs as a strict expected failure; only a
  `run:: owner` test is skipped, by the plugin.**
- **Assert over structure, not text:** a text scan passes on a comment that only names the thing. Walk the syntax tree
  for identifiers, literals and imports rather than substring-scanning the source.
- **Run at least one demonstration against data you did not author:** data you wrote shares the assumptions of the
  code you wrote. Never data that is the owner's
  personal record: a shape-faithful copy or a public sample.

## READMEs

- **Do not mention Claude, `CLAUDE.md` or any AI tooling files in a README:** the README is the project's, not the
  factory's that builds it.
- **Open with one sentence saying what the project does,** then one saying what it doesn't do or care
  about.
- **A quick start early:** numbered shell commands a reader can copy and paste to get running.
- **Show real config and real output,** not abstract descriptions.
- **Explain mechanisms that aren't obvious** (a lockfile, atomic writes, a disposition rule) in plain
  language with numbered scenarios.
- **File structure as a tree** with an inline `#` comment per entry.
- **Tables for reference data, prose for concepts.** Don't mix them.
- **End with constraints and design decisions:** the "why not" section that saves a reader from re-asking.

## How to work

- **Build incrementally,** so each piece can be understood before the next.
- **When a phase was asked for, stop at the end of it.**
- **If a spec is wrong or unimplementable, report it as a finding.** Don't route around it, and don't
  satisfy it literally once the intent has clearly broken.
- **Say what surprised you. Push back when something looks wrong.**
- **Commit at every checkpoint the work already defines:** the end of a phase, a passing demonstration, a
  decision taken. Do not batch several into one.
- **Name a checkpoint's whole ritual** (report, commit, update the record). Whatever is not named is what
  gets skipped.
- **When a specification is written before the code, the first phase produces only the list of places the
  two disagree,** as a file.
- **Keep a running register of decisions needed and what each one blocks.**
- **Fix a one-word documentation bug on sight,** with a note in the report.
