# Agents

One base per agent type. A project's agent is the base plus a short overlay the project keeps in its vault.

| Folder | Type | How many | Files |
| --- | --- | --- | --- |
| `vault/` | vault | one per factory | charter, `settings.template.json`, `CLAUDE.md`, and its workers `reader.md`, `scribe.md`, `mail-clerk.md` |
| `planner/` | planner | one per factory, started for one job a session (v19.3) | charter, `settings.template.json`, `CLAUDE.md`, its six subagents `spec-reader.md`, `second-reader.md`, `diff-reader.md`, `task-drafter.md`, `code-scout.md`, `order-writer.md`, and three skills |
| `inspector/` | inspector | one per factory | charter, `settings.template.json`, `CLAUDE.md`, its subagents `order-inspector.md` (inspects one report and proposes the verdict), `test-inspector.md`, `test-runner.md`, `code-checker.md`, `phase-checker.md` (one item of a phase's check, v22.3), and its skills; it is installed with the room's `scout.md` too |
| `room/` | room | one per crew: the repositories it answers for, one or several | charter, `settings.template.json`, `CLAUDE.md`, its seven subagents `test-maker.md`, `implementation.md`, `review.md`, `triage.md`, `scout.md`, `log-reader.md`, `housekeeper.md`, and its skills |
| `millwright/` | millwright | a standing session, idle until a letter in `issues` (v14) | charter, `settings.template.json`, `CLAUDE.md`, its subagent `repair-reader.md` (a repair's second reader, v2.0.0) |
| `desk/` | desk | one at most, when `factory.toml` names it; started for its jobs and stopped after (v2.0.0, `docs/tracker.md`) | charter, `settings.template.json`, `CLAUDE.md` |
| `component/` | repository | one per repository in a room's crew | `CLAUDE.md` only: the repository's own description |
| `overlay.md` | — | one per agent, kept in the vault | the overlay template |

## How an agent loads its rules

```
<agent dir>/CLAUDE.md          @<vault>/<roots_dir>/<stem>.md      one line
<vault>/<roots_dir>/<stem>.md  @<kit>/agents/<type>/charter.md     first line of the overlay
                               then: this factory's facts, then the project's own rules for this agent
<kit>/agents/<type>/charter.md the type's rules, the same in every factory
```

A repository's `CLAUDE.md` is its own description and loads when work happens in it. A room whose crew is
one repository works in that repository's folder, so its `CLAUDE.md` is both: the import line first, then
the repository's own description (`factory new` writes it that way when the folder is a repository).

**Two constraints, both silent when broken:**

1. **An import pulls in a whole file.** One agent, one overlay; a page describing two agents gives both
   agents each other's rules.
2. **A space in an import path does not resolve, and nothing says so.** The kit, the roots folder and
   every imported page sit on paths with no spaces. An agent whose import fails has no rules and looks
   normal; every charter ends with a section that says so, so a missing section is the alarm.

## Templates

Every file here except the charters is a template. `factory new` and `factory init` fill them from
`factory.toml`; nothing else writes them. A placeholder is `{{name}}`. A placeholder that is a whole JSON
string in an array, such as `"{{allow}}"`, expands to that many strings.

| Placeholder | From `factory.toml` |
| --- | --- |
| `{{stem}}` `{{type}}` `{{dir}}` | the agent's table name, `type`, and `dir` (absolute) |
| `{{project}}` `{{root}}` | `project.name`, `project.root` (absolute) |
| `{{config}}` | the `factory.toml` itself (absolute): the drain and the status line take it as `--config`; `FACTORY_TOML` names it too |
| `{{kit}}` `{{release}}` | the kit checkout (absolute), `project.kit_release` |
| `{{owner}}` `{{owner_mailbox}}` | `owner.name`, `owner.mailbox` |
| `{{vault}}` `{{roots}}` | `layout.vault`, and `layout.vault` + `layout.roots_dir`, absolute |
| `{{correspondence}}` | `layout.correspondence`, absolute |
| `{{copies}}` | `layout.copies_dir`, absolute: where each order's own copy is (v2.0.0) |
| `{{rules_page}}` `{{may_do_page}}` | `vault.rules_page`, `vault.may_do_page`, absolute (both `Rules.md` by default) |
| `{{model}}` `{{context}}` | the agent's `model` and `context`, else the type's default; a string that is exactly `{{context}}` renders as an integer (v15.4: Claude Code ignores a string) |
| `{{hooks}}` | the kit checkout's `hooks/` (absolute), where the drain and the status line run from; the fence runs from the factory's pin (`fence.pin_dir`) |
| `{{python}}` | `ops.system_python`, the factory's 3.11+ interpreter (the fence registry's `python`): every hook command runs under it, never a bare `python3`, so an agent's activated environment (3.10) cannot run the kit's hooks (v20.6) |
| `{{planner}}` | the stem of the factory's planner |
| `{{mailbox}}` | the agent's own mailbox: its stem, but the millwright's is `issues` (v17.4) |
| `{{lane}}` | a millwright's lane, in the write fence's own words (`lane_text` in `hooks/write_fence/hook.py`, v17.4); empty for other types |
| `{{allow}}` `{{deny}}` | the agent's extra permission rules (`agents.<stem>.allow`, `.deny`, `vault.deny_pages`) |

## Defaults by type

From the BRIEF. A project changes them per agent in `factory.toml`.

| Type | Model | Context |
| --- | --- | --- |
| vault | opus | 400000 |
| planner | opus | 400000 |
| inspector | sonnet | 200000 |
| room | sonnet | 150000 |
| millwright | sonnet | 400000 |
| desk | haiku | 200000 |

## A room's subagents

**A room's crew is the repositories it answers for; the work in them is done by subagents.** The room decides
how many, which kinds and on which model (v2.0.0). These seven, which `factory new room` copies into
`<room dir>/.claude/agents/` as they are, are tools it may use, not steps it must take; its settings allow any
kind. Each is spawned for one brief, has no mailbox, never commits and ends when it reports.

| File | Job | Model | Tools |
| --- | --- | --- | --- |
| `test-maker.md` | one tagged test per requirement, failing on the current code, before any code | the room's | the room's |
| `implementation.md` | the code, until the frozen tests pass; never edits them | the room's | the room's |
| `review.md` | reads at length to answer a question or check a claim; changes nothing | the room's | `Read`, `Grep`, `Glob` |
| `triage.md` | whether one notice affects one repository | haiku | `Read`, `Grep`, `Glob` |
| `scout.md` | finds the files an order touches, reads the sections it cites, runs the tests; writes nothing (v17.6; the inspector's too) | haiku | `Read`, `Grep`, `Glob`, `Bash` |
| `log-reader.md` | reads one long output or log and returns the failing lines; changes nothing | haiku | `Read`, `Grep`, `Glob` |
| `housekeeper.md` | tidies one repository at housekeeping: formatting, comments, docs, linter fixes; never a test | sonnet | `Read`, `Grep`, `Glob`, `Edit`, `Write`, `Bash` |

**The vault's three workers**, in `vault/`, copied into the vault's `.claude/agents/`; its settings allow these
three and deny every built-in subagent and a fork, and set the default subagent model to sonnet. None decides. The
reader writes nothing; the scribe writes only the pages its brief names and the mail clerk only letters and their
moves to `handled/`; the fence holds each to that from the hook input's `agent_type`. The second reader is the
planner's (`planner/second-reader.md`).

| File | Job | Model | Tools |
| --- | --- | --- | --- |
| `reader.md` | finds what the vault's pages and the repositories say about one question | haiku | `Read`, `Grep`, `Glob` |
| `scribe.md` | places the vault's words in the pages its brief names, runs `factory check vault`, commits those paths | sonnet | `Read`, `Grep`, `Glob`, `Write`, `Edit`, `Bash` |
| `mail-clerk.md` | digests the vault's inbox, files letters, places a letter the brief gives and pokes its reader | haiku | `Read`, `Grep`, `Glob`, `Write`, `Bash`, `SendMessage` |

**Skills (v17.6)** live in `<type>/skills/<name>/SKILL.md` and are installed into that type's agents'
`.claude/skills/`: among them the vault's `gap-hunt` and the room's `tests-stage` (its
test-maker starts with it). Each is rendered from its method page by `bin/kitskills.py`: edit the page, then run
`python3 bin/kitskills.py write`; a test fails when a skill is not what its page renders. No agent writes one.

**Settings templates are `settings.template.json`, never `settings.json`:** a placeholder file must not be
mistaken for a live one, and the write fence refuses that name. `fleet-agent-new` writes the filled copy to
`<agent dir>/.claude/settings.json`.

## Where the hooks come from

The write fence runs from managed settings, once per machine, not from these files. Each agent's settings
carry the two per-agent entries: the inbox drain at `Stop` and the usage meter as the status line.
