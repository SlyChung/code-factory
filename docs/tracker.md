# Your tracker

Where you keep your own list of things to do, the factory can put a line of progress and a notice for each thing that
waits on you, and take the notice down once it is settled. The kit works with any tracker that is an MCP server over
HTTP: it names none, and `factory.toml` says how to reach yours.

With no tracker, or one that does not answer, the factory works as before. The notices go to your own factory mailbox,
and Health says since when.

## Set one up

1. Write the `[tracker]` table (below) in `factory.toml`.
2. In your own shell, `factory tracker key` asks for the tracker's key, unseen, and keeps it in
   `<tools_dir>/tracker/tracker.key` (mode 600).
3. `factory tracker check` opens the tracker, finds each tool the table names, compares what it is given with what it
   takes, and lists the deliveries. It posts nothing.

`factory tracker status` says what is up. `factory tracker afresh` forgets what is up, and all that is still wanted goes up
again. All four refuse a caller with Claude Code among its parents.

## The table

The kit asks six things of a tracker. Each is a table that names one of the tracker's tools and what it is given
(`args`, nested as the tool wants it), with these words filled in:

| Table | Asks | Words | Its answer is read at |
| --- | --- | --- | --- |
| `[tracker.progress]` | post a line of progress | `{text}`, `{key}` | |
| `[tracker.notice]` | put up a notice | `{title}`, `{text}`, `{key}` | `id` |
| `[tracker.takedown]` | take one down | `{id}`, `{key}` | |
| `[tracker.deliveries]` | list the deliveries waiting | | `list`; in each, `id`, `title`, `by` (who posted it) |
| `[tracker.fetch]` | fetch a delivery's document | `{id}` | `document` |
| `[tracker.close]` | close a delivery | `{id}`, `{line}` | |

The first three are required; the last three come together or not at all. Two more are yours to add: `[tracker.refuse]`
(`{id}`, `{line}`), a document sent back with its task left open, and `[tracker.kit]` (as `notice`), where a notice
about the kit itself goes.

`args` holds texts, numbers, true or false, lists and tables: a date goes in quotes. `{key}` in it is twelve letters and digits, new each time a notice is put up, to find it by (never the tracker's key). An answer is read at a dotted path, a
number for a place in a list: `task.id`, `tasks.0.id`; `0.id` (or `result.0.id`) when the answer is itself a list, and `result` when it is one plain text.

```toml
[tracker]
adapter = "mcp"
url = "https://tracker.example.invalid/mcp"

[tracker.progress]
tool = "add_comment"
args = { task = "T-1", text = "{text}" }

[tracker.notice]
tool = "create_task"
args = { title = "{title}", notes = "{text}\n\nref {key}", labels = ["factory"] }
id = "task.id"

[tracker.notice.find]
tool = "search_tasks"
args = { text = "ref {key}" }
id = "tasks.0.id"

[tracker.takedown]
tool = "complete_task"
args = { id = "{id}" }
```

**Before you point the kit at another tracker,** take down what is up on the old one: the kit forgets those notices, and
puts the ones still wanted up on the new one. It tells a tracker by its `url` alone. For another account or project at the
same address: `factory halt`, change the key or the `args`, `factory tracker afresh`, `factory resume`. A document the vault was sent already is known by its
text, and not sent again: the same text posted by somebody who is not in `owners`, and did not post it before, waits for you. Without the halt a
pass between two of these would use what it knows of the old account on the new one.

`find` says how to look for a notice whose answer was lost. What it finds must show the reference (`{key}`), as the notes do
here: the kit takes only the one that does, and never another task. A search refused five times is given up. Without it such a notice is never sent again, and a letter
in your mailbox says it may be up.

The other settings, with their defaults, are in [the settings reference](build/factory.toml.md).

## What goes up

- **A notice for each thing that waits on you:** a run request, a question put to you, a gap the vault raised, an open question
  of the vault's, an order its merge stopped (what the scan found, or a third time back), a document from someone else. It says what is wanted and why, what it holds up, the choices with the asker's
  own default, and where to answer. **One for each thing:** changed, it is replaced; settled, it is taken down. One settled
  within `desk.settle_minutes` never goes up.
- **A line of progress,** once a day at `desk.day_line` and when a goal or a phase finishes: what finished, each library new to the project with who asked and why, what is under
  way, what is next, and how the phase stands in the board's own figures. A day on which nothing moved says so.

## Give it a desk

**Without one, the notices are in the kit's own words,** plain and complete. A desk is an agent that puts them for a person: the
kit starts it when there is something to word, on the cheapest model, and stops it after. It sees the board's facts and
nothing else, and can run only the command that takes its words.

1. Add to `factory.toml`:

   ```toml
   [agents.desk]
   type = "desk"
   ```

2. `factory init` makes its folder and settings, as for any agent the file names.

`model` in that table changes what it runs on; taking the table out ends it. Its words are checked before they go: a number the board
does not hold is refused, and so is all that "What leaves the factory" names. When it has none within `desk.wait_minutes`, or the
usage gate is shut, the kit's own go out.

## Send the vault a document

With the three delivery tables set, leave a task with a document on the tracker, where `[tracker.deliveries]` looks: a label or a
project of its own, for whatever that list holds is taken for a document (the kit's own notices aside). The kit looks every
5 minutes, and the vault gets it as you posted it, byte for byte. Its task is closed when the vault says it has it, with the day
and the change order it became. If its form cannot be used, the vault's words go on the task (`[tracker.refuse]`, best a tool
that comments and leaves the text as it is; else a notice) and it stays open: change the document there, and it is delivered again.

**Who posted it decides.** `tracker.owners` lists the names your tracker shows for you:

```toml
[tracker]
owners = ["Sam Doe"]
```

A document from any other name, or none, waits for your word: a notice, and the Board's "To answer", or the command the notice names,
`factory desk accept d1 <mark>` or `decline`; the mark stands for the text you were asked about, so a yes never lets in another. **With no names every document waits.** The name is the tracker's word: whoever can post there as you is
you to the factory. `factory desk jobs` lists them all.

**Whole or not at all:** a document of any size up to 4 MB arrives whole. One the tracker cuts or gives in parts is not taken, and
a notice says so; where the vault has an earlier text of it, its task stays open, and the notice says that.

## What it does on a bad day

- **Down:** tried again every 5 minutes. A notice that has waited `mail_after_minutes` goes to your mailbox, and is not
  posted as well when the tracker is back. Of the lines of progress waiting, only the newest is kept.
- **Slow:** an answer is waited for `timeout_seconds`. Nothing else in the factory waits.
- **An answer lost,** or an error the tool itself gives, which may come after its work: the notice may be up. It is looked for (`find`) after 10 minutes, or you are told; it is never
  just sent again.
- **Not taken down:** a tracker that fails at it is asked until it does it. One that refuses five times is asked no more,
  and a letter says that the notice, if it is still there, is yours to take down.
- **A notice changed:** the old one is taken down and the new one put up, so there is one for each thing.

## What leaves the factory

Every text is read first (`bin/outgoing.py`). One that holds a key, token or password, a value from the
factory's own secret files or from a `.env` file (one whose name says it is a secret, or one that is long and mixed),
an email address, a phone number, a host's address, a path into a home or data folder, or rows of data is not posted:
it goes to your mailbox, which says what kind of thing was found.

**Which `.env` files:** those at the top of the project's root, of the factory's tools folder and of each folder in that, and
every one in an agent's folder, however far down, except in `node_modules`, `site-packages`, `.git` and `__pycache__`, and
past a link below its first level.

- **One near the top that cannot be read holds every post back until it can:** in the root, the tools folder, an agent's
  folder, a folder in one of those two, or at the top of a space.
- **Further down it is passed over,** as some test's own, if it cannot be opened, is no text or is over 4 MB.
- **Passed over too:** a folder nobody can list, and what a retired agent left behind. Change its passwords, or move its
  `.env` files to an agent's folder.

**The scan reads shapes and known values.** A secret spelled out in a sentence, or a person named in one, passes it.

**What the key is safe from.** The read hook closes its folder to every agent, and the write fence keeps it from being
changed. But the agents run as your user on this machine: a program an agent starts by a way neither hook can read
could open it, and the read hook reads the ordinary ways to a file, not a command built to pass it. Give the factory a key that can do only what the table asks, in one project of the tracker, if your
tracker has such keys.

## What the adapter needs

- An MCP server over streamable HTTP, protocol 2026-07-28 or 2025-11-25, answering in JSON or as an event stream.
- `https`, except on this machine's own address. No redirect is followed, and no proxy is used.
- A key that goes in a header (`key_header`, `key_value`) or in the address (`{key}` in `url`). A server that only
  takes a browser sign-in (OAuth) is not supported.
- Tools that answer in JSON, structured or as text.
