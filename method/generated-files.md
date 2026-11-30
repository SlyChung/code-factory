# Generated files

**A table on a spec page that code reads reaches a repository as a generated file, never a hand copy.**

## The mark

**One line directly under the table, ending in a block ID, names the file it becomes:**
`generates:: names.json ^names-table`.

- **The name is a plain file name ending `.json`, unique in the vault.**
- **The table is found by the mark,** never by a heading or its place.
- **A task that needs the file names the mark** in its front matter: `tables: ["[[Page#^names-table]]"]`.
- **`factory check vault` fails** a mark with no table directly above it, a name used twice or not a plain `.json`
  name, an unreadable table, and a `tables:` link to no mark.

## Making it

**`factory table make <page>#^<id> --into <package folder>`** writes one JSON file, named by the mark: `table` (the
rows), `source_page` (the page's title), `source_version` (the vault commit it
read, in full), `source_digest` (sha256 over the canonical form of the table alone) and `generated_at` (UTC).

**The canonical form:** each cell's text as written, trimmed, `\|` read as `|`; rows in page order; each row keyed
by the header in the header's order; JSON with no spaces, no ASCII escaping, UTF-8.

- **It never defaults:** a duplicate or empty header, or a row with the wrong number of cells, is refused with its
  line. An empty cell is `""`; a header and no rows is `[]`.
- **It reads the page at the vault's head commit:** never a page with uncommitted changes, one outside `Specs/`,
  the agents' pages or anything never served.
- **It writes only into a package folder whose cover letter does not exist yet,** never over a file.
- **Exit codes:** 0 made, 1 the table unusable, 2 refused.

## How it travels

**The orchestrator makes the file while it writes the order;** an order whose task names a marked table has a
package: a letter to the trade, named for the tests order, asking `awareness, no action`, whose cover letter lists each
file's three `source_` fields; the order's text names it (v19.2: no letter carries a status). **It travels with the
tests order, once.** Each consuming
task's order carries its own copy, made at the commit current then. **Nobody writes one by hand;** no hook sees who
runs `make`.

## Installing it

**`factory table install <file in the package> <destination>`** copies it byte for byte into the caller's own
repository, where the trade chooses, naming the path in its report, and refuses a file whose `table` does not hash to
its `source_digest`, or that lacks a field. The fence judges the destination as any write. **The kit records each
install** outside every agent's lanes, in `<tools_dir>/fleet/generated-files.jsonl`.

**An installed file is closed to every agent:** the fence refuses an edit, an overwrite, a move and a delete, by any
tool. **A change is a letter to the vault.** The one way to replace the file is `factory
table install` with a newer file that verifies. The fence does not see **git's own writes** (a checkout, a
merge); a file that looks wrong is a question to the orchestrator. The owner removes one.

## Checking it

**`factory table check <installed file>`** answers four things: **untouched** (its `table` hashes to its
`source_digest`), **from the spec** (a marked table on `source_page`, read at `source_version`, has that digest),
**current** (that mark's table today still has it) and **installed** (the record holds this file's install, matched by
its repository and the path inside it). **Exit 0 when all but current hold;** "not current" does not fail: the vault
owes a new task. It reads one page at one commit and nothing else of the vault's history.

**The inspector runs it** on a throwaway `git clone` at a tests commit holding a generated file and at a task proposed
done; a mismatch fails the task, quoted in the verdict. `install` writes nowhere else, so a carried file lives in a
repository; "installed: not asked" fails it.

## A changed table

**A change to a marked table opens a task for every repository that holds its file,** in the same change. `factory
check vault` fails a marked table whose digest differs from an installed copy's, naming each stale copy's
repository, unless a task that is not done names the mark.
