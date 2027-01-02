# `factory.toml`: draft schema

M1, 2026-10-25. Every setting the inventory found (`INVENTORY.md`), with ELIOT's value as the example. A
draft: M4-M6 settle the final names as each part is made to read it.

## Ground rules

- **One file per factory, outside the kit.** ELIOT's sits beside this folder (`ELIOT/factory.toml`), so
  pulling a release never overwrites it. `factory init` (M7b) writes a new factory's in its factory folder,
  `<project>/factory/factory.toml`, with `root = ".."`. Settings files are found by `$FACTORY_TOML`, which
  every agent's settings set; the `factory` command finds it from the folder it is run in.
- **Paths are relative to `project.root`** unless absolute. `~` and `$HOME` expand.
- **No secrets.** A secret is named by its environment variable (`*_env` keys); its value lives in an env
  file outside git. No hosts beyond loopback in the kit's examples.
- **One stem per agent** (Fleet Naming §1): the agent's table name is its directory's last part, mailbox and
  fence lane. Its tmux session and `claude -n` name are `launcher.session_prefix` + the stem (M7c), so two
  factories on one machine never share a session.
- **Defaults are the kit's.** A key left out takes the default in the table; ELIOT's value is shown where it
  differs or matters.
- **How it's read (the owner, 2026-10-25).** Every kit tool (hooks, commands, collector, mailroom) reads
  `factory.toml` directly with the standard library's `tomllib`, so the kit's own tools need **Python 3.11
  or later** (`ops.system_python` must be one). No generated JSON copy. Agents' project environments stay
  on 3.10 (`naming.python`); the two are separate.

## `[project]`

| Key | Default | ELIOT | Used by |
| --- | --- | --- | --- |
| `name` | required | `"ELIOT"` | fence banner, mailroom, monitor title, letters |
| `slug` | lowercased `name` | `"eliot"` | env prefix, state dirs, tmux session of the monitor, cookie name |
| `root` | required | `"~/Projects/ELIOT"` | every part (today: `ELIOT_ROOT`, `FLEET_ROOT`, script-relative guesses) |
| `timezone` | `"UTC"` (M6; drafted as required) | `"Europe/Paris"` | mailroom dates, monitor reset times, capcheck cutoff |
| `data_dir` | `"data"` | `"data"` | never read by agents; fleet-seal's scope; the fence's no-go |
| `version` | `"0.0.0"` | `"0.3.0"` | the project's version when it came to the factory, for one that arrives part way (`method/naming.md`): `factory board sign`, the Roadmap |
| `version_one` | `[]` | `["clock-store-commits-r1", "a stranger can set it up"]` | what the owner wants of 1.0.0, each a requirement's ID or a sentence: `factory board sign 1.0.0` shows which are not proven |
| `kit_release` | required | `"v2.0.0"` | pinned release; written by `fleet-apply kit vN` |

## `[owner]`

| Key | Default | ELIOT | Used by |
| --- | --- | --- | --- |
| `name` | required | `"the owner"` | charters' "ask the owner", monitor labels, mailroom instructions |
| `mailbox` | lowercased `name` | `"owner"` | drain, gate refusal, monitor Mail view, mailroom senders |

## `[layout]`

| Key | Default | ELIOT | Used by |
| --- | --- | --- | --- |
| `correspondence` | `"mail"` (M7b; was `"correspondence"`) | `"correspondence"`: ELIOT's file must say so | fence, drain, mailroom, monitor, capcheck |
| `runs` | `"runs"` | same | the run-request queue, a folder in the mail folder (v10): fence, the console, mailroom (reserved name) |
| `broadcast` | `"everybody"` | same | fence, drain, monitor, mailroom (reserved name) |
| `handled` | `"handled"` | same | fence, drain, capcheck |
| `frozen` | `"_frozen"` | same | drain, monitor, `fleet-agent-retire` |
| `vault` | required | `"_claude_docs/_claude_docs"` | vault agent's dir, mailroom vault tools, monitor health, capcheck |
| `factory` | the folder holding `factory.toml`, relative to the root | `"."` | the orchestrator's and the inspector's default dirs (`<factory>/orchestrator`, `<factory>/inspector`) |
| `roots_dir` | `"_roots"` | same | overlays (vault side), fence's protected paths |
| `tools_dir` | `"_tools"` | same | the factory's tools: the pinned hooks (`fence.pin_dir`), the meter, the update window |
| `copies_dir` | `"_copies"` | none | v2.0.0 (part 3, K1): where each order's own copy of its space is, `<space>/<the order's full name>`; in no agent's folder and no space's |

## `[vault]`

The vault's own pages; the vault agent and capcheck read it, the kit never writes it. **Since v10 the vault's
layout is the kit's** (`method/spec-system.md`; `factory_config.VAULT_PAGES` and `VAULT_FOLDERS`), so `tiers`,
`audiences` and `agent_folders` are refused: the read hook decides who reads what.

| Key | Default | ELIOT |
| --- | --- | --- |
| `tiers`, `audiences`, `agent_folders` | retired in v10: refused | ELIOT's file drops them at C1 |
| `rules_page` | `"Rules.md"` | `"01 Method/shared/How the Fleet Works.md"` until its vault moves to the new layout |
| `may_do_page` | `"Rules.md"` | `"03 Registers/shared/What You May Do Without Asking.md"` until then |
| `index_page` | none | `"00 Meta/Documentation Index.md"` |
| `component_map` | none | `"01 Method/shared/Component Map.md"` |
| `decision_log` | none: not read | `"01 Method/shared/Decision Log.md"` (monitor Health and roadmap: a factory part-way through moving its vault; v11 reads no default path) |
| `moved_paths` | none: not read | `"03 Registers/shared/Moved Paths.md"` (monitor Health; v11 reads no default path; `aliases` give old names) |
| `decisions` | `"Decisions"` | the folder of decision notes whose `factory:` lines are the upgrades (monitor, v11) |
| `gap_section_limit` | 2 | the spec sections a change the vault makes itself to close a gap may touch (v19.3, K8); a larger one is refused, naming `factory board gap escalate`. A whole number from 1 (`method/change-orders.md`) |
| `deny_pages` | `[]` | `["03 Registers/Where This Is Going and What Gates It.md"]` (orchestrator, inspector) |

## `[agents.<stem>]`

One table per agent. Replaces `agents.conf`, the policy's `agents`, `install.sh`'s list, the monitor's
`ROSTER`, the mailroom's poke map and the five `settings.json` model lines.

**The core three are implicit (M7b).** Every factory has exactly one vault, one planner (v19.3, in the
orchestrator's place) and one inspector. One the file leaves out is added with its type as its stem: the vault in
`layout.vault`, the planner in `<layout.factory>/planner`, the inspector in `<layout.factory>/inspector`. A table of
one of those types only overrides those defaults (its `type` may be left out when the table is named for it,
`[agents.planner]`); a second of any of them is a config error, and so is a core type's default stem
taken by another type. Agents the file leaves out come first in the roster.

**v19.3 (K10): a table of type `orchestrator` is read as retired,** with a line: the kit never starts it, sends it
nothing and writes nothing for it, and its folder and mailbox stay.

| Key | Default | Meaning |
| --- | --- | --- |
| `type` | required, except in a table named `vault`, `planner` or `inspector` | `vault`, `planner`, `inspector`, `room`, `millwright`, `desk` (v2.0.0; at most one, `[desk]` below). `specialist` is refused since v10: write `room` (a crew of one repository); `orchestrator` is read as retired since v19.3 |
| `dir` | `"<stem>"`; the core three: as above | working directory and fence lane |
| `also_dirs` | `[]` | further lanes the agent owns |
| `env` | `"auto"` for a room, else `"-"` | `auto` = `<slug>_<stem>`, a room's alone (v2.0.0): the kit builds it from the list of versions; `-` = none; else that env |
| `model` | by type (BRIEF) | `opus` for the vault and the planner, `haiku` for the desk, `sonnet` otherwise; the planner's model by job is `[planner]`'s |
| `context` | by type (BRIEF) | 400000 for the vault, the planner (v19.3) and the millwright; 200000 for the desk and the inspector (v17.8: the two on Sonnet re-read less each request); 150000 for a room (v16.7: its main session coordinates, its subagents do the heavy reading). A whole number from 100000 to 1000000 (v15.4: Claude Code ignores any other window) |
| `subagent_models` | none (v15): a subagent's model, `{ review = "haiku" }`, for one of its type's subagents: a room's, the vault's (`reader`, `scribe`, `mail-clerk`), the planner's or the inspector's, each listed with its default in the table below (v19.4); refused for a type with none; `opus`, `sonnet`, `haiku`, `fable` or `inherit`. `factory apply settings` writes the definition with that one `model:` line; `verify` checks it so | none |
| `all_correspondence` | `true` for vault | may write any mailbox |
| `poke` | `true` | mailroom may wake it in tmux |
| `places` | `places.room`, or `places.inspection` for the inspector | v2.0.0: the places this room, or the inspector, has of its own (`[places]`) |
| `kind` | from `type` | monitor grouping; ELIOT overrides trunk, graph to `memory`, dragoman, sandman to `daemon` |
| `aliases` | `[]` | old names the monitor folds in (`vault_agent`, `memory_trunk`, ...) |
| `fork_subagents` | `false` | v19.2: in the `[agents]` table itself, for every agent. `false`: every type's settings turn Claude Code's fork mode off (env `CLAUDE_CODE_FORK_SUBAGENT=0`), so a subagent starts without its parent's conversation. `true` leaves Claude Code's default (fork mode on). |
| `start_size_warn` | unset | v19.4 (K6): in the `[agents]` table itself. A whole number of tokens: a bare `factory check` warns of each agent whose own session, and each subagent type whose run, started larger than this within the last 7 days (the monitor's history, read-only), with the count and the largest. Unset: no warning, until the owner sets one from a month of figures (`efficiency(group_by="order")` gives them) |
| `standing` | `false` for the planner and the desk, `true` for every other agent (v18.2; v19.3) | the planner runs on demand: the floor pass starts it fresh for one job a session and stops it once its work is filed; a bare `factory up` leaves it, and `factory status` shows it `on demand`. `true` is refused for both. Read only while `floor.enabled` is on: with it off a bare `factory up` starts the planner as any other, and still not the desk, which has nothing to do but its jobs | none |
| `allow` | `[]` | extra permission allow rules for this agent's settings (ELIOT's inspector: `Edit(<correspondence>/vault/*)`) |
| `deny` | `[]` | extra deny rules, added to `vault.deny_pages` |

### Every subagent and its default model (v19.4)

Each type's subagents, as the kit installs them (`agents/<type>/<name>.md`; the inspector's `scout` is the room's
file), and the model its definition's `model:` line sets. `inherit` runs on the agent's own `model`.
`agents.<stem>.subagent_models` changes one for one agent. `tests/test_v19_4_models_table.py` holds this table to the
definitions.

| Type | Subagent | Model |
| --- | --- | --- |
| room | `test-maker` | inherit |
| room | `implementation` | inherit |
| room | `review` | inherit |
| room | `triage` | haiku |
| room | `scout` | haiku |
| room | `housekeeper` | sonnet |
| room | `log-reader` | haiku |
| vault | `reader` | haiku |
| vault | `scribe` | sonnet |
| vault | `mail-clerk` | haiku |
| planner | `spec-reader` | haiku |
| planner | `second-reader` | sonnet |
| planner | `diff-reader` | haiku |
| planner | `task-drafter` | sonnet |
| planner | `code-scout` | sonnet |
| planner | `order-writer` | sonnet |
| inspector | `scout` | haiku |
| inspector | `test-inspector` | opus |
| inspector | `test-runner` | haiku |
| inspector | `code-checker` | sonnet |
| inspector | `order-inspector` | inherit |
| inspector | `phase-checker` | inherit |
| millwright | `repair-reader` | opus |

The millwright and the desk have none. A phase check's security items are given the strongest model any agent or subagent of the
factory has (v22.3).

ELIOT's nine, with today's values (models and contexts as their `settings.json` set them; the BRIEF's
defaults would change orchestrator and inspector to 400k, which is a C-phase change, not v1's):

```toml
[agents.vault]        type = "vault";        dir = "_claude_docs/_claude_docs"; model = "opus"; context = 400000
[agents.orchestrator] type = "orchestrator"; context = 500000
[agents.inspector]    type = "inspector";    context = 500000
[agents.pipelines]    type = "room";        also_dirs = ["monitor"]
[agents.parsers]      type = "room"
[agents.graph]        type = "room";        kind = "memory"
[agents.trunk]        type = "room";        kind = "memory"
[agents.dragoman]     type = "room";        dir = "daemons/dragoman"; kind = "daemon"
[agents.sandman]      type = "room";        dir = "daemons/sandman";  env = "-"; kind = "daemon"
[agents.millwright]   type = "millwright";   dir = "factory"; poke = false
```

(Shown one per line for reading; real TOML puts each key on its own line.)

## `[spaces.<name>]`

v2.0.0 (part 2, K1). **A space is one repository with its documents and its settings, and it is in one room:** the
folder of the agent that works there. A task names its space (`component`), and the space says which agent gets the
order. `factory repo-new` makes a repository and writes its entry; for one that is there already, write the entry by
hand. The name is a lowercase letter, then letters, digits, `-` and `_`, 64 at most, and is no other space's (`a-b`
and `a_b` are one name).

| Key | Default | Meaning |
| --- | --- | --- |
| `room` | required | the stem of the agent whose room it is in, a `type = "room"` agent |
| `dir` | `"<the room's dir>/<name>"` | its folder, at any depth in the room's `dir` or `also_dirs`; never the vault's, another agent's, or inside another space |
| `branch` | `"main"` | the branch its merge trigger watches (v10; it was `agents.<stem>.branch`, which is refused now) |
| `test` | none | the command that runs its whole suite, from a clean checkout: what git ignores is not there before a merge, so it installs or builds that itself (`npm ci && npm test`); `factory check` names a space with none |
| `orders_at_once` | 2 | how many orders it takes at once, from pick to merge. One, whatever it says, where its orders have no copies of their own |
| `own_copies` | `board.own_copies` | whether each order works in its own copy (v2.0.0, part 3, K1; `method/merging.md`); `false`: in the space's own folder, one at a time, merged by its room |
| `source` | found | the folders in it its modules are imported from, like `["src"]`; found: `src` where it holds a module, and the top. `[]`: it has none, so a run of its tests counts by its exit code alone |
| `relies_on` | `[]` | the spaces it relies on. Its suite runs too before an order marked `contract` in one of them is merged |
| `remote` | none | v2.0.0 (part 3, K3): where the kit pushes its branch and the versions' tags after a merge: `https://github.com/<owner>/<repository>.git`, or a folder's absolute path. After a change, `factory push setup` |
| `scan_allows` | `[]` | the paths in it the scan before a merge passes over, as `strict` writes them: invented keys in tests, a small sample; for a message that names one, `commit/<its first twelve signs>` or `tag/<name>` |
| `strict` | `[]` | the paths in it that make an order strict whatever its mark: `["store/", "*.sql"]`. A path ending in `/` is a folder; any other is matched as a file pattern (v22.2; it was `board.strict_paths`, which is refused now; the vault's own are `board.vault_strict`) |

**A bare `factory check` names** each repository in a room's folder with no entry (`space.unlisted`), each space whose
folder is missing or no repository (`space.missing`), each without a `test`, and each open task whose space is gone or
in another agent's room now (`space.unknown`, `space.moved`). None of the first two, nor a task of the last, takes an order.

## `[versions]` (one set of versions, v2.0.0)

One file has every library of the project at one version, and each room's environment is built from it (`bin/versions.py`,
`docs/fleet-ops.md`). A change is an order, `factory board add version`.

| Key | Default | |
| --- | --- | --- |
| `file` | `"versions.toml"` | the list, relative to `project.root`. The kit writes it; `factory check` names one changed by hand |
| `free_gb` | 5 | what a change leaves free on the environments' disk, beside what it builds; less, and the change waits |
| `test_minutes` | 60 | how long one space's suite may take on a new environment before it counts as red |
| `retry_minutes` | 10 | how often a change that waits is tried again |

`ops.rebuild_script` and `ops.rebuild_python` are refused now, and `launcher.env_stamp` and `launcher.env_log_dir` are read by nothing.

## `[naming]`

| Key | Default | ELIOT |
| --- | --- | --- |
| `stem_pattern` | `"[a-z][a-z0-9_]{0,63}"` | same |
| `env_prefix` | `"<slug>_"` | `"eliot_"` |
| `python` | `"3.10"` | same (fleet-wide floor, with its recorded reason) |

## `[launcher]` (`factory-up`)

| Key | Default | ELIOT |
| --- | --- | --- |
| `stagger_seconds` | 2 | 2 |
| `stop_timeout_seconds` | 15 | 15 |
| `start_seen_seconds` | 120 | default. v21.8 (K2): `factory up` waits this long at most for `claude` itself to run in the session it started; a launch that ends sooner is not waited for. A start that failed is said (exit 1) and its session left for the owner to read; one still going on at the end is closed. As long again for another start of the same agent |
| `claude_args` | `""` | `""` |
| `plugin_dirs` | `["<kit>/monitor/mod"]` when the monitor is on | the mod |
| `agent_env_var` | `"FACTORY_AGENT"` | `ELIOT_AGENT` today; ELIOT's live mod reads it until C. The kit's mod reads `FACTORY_AGENT` only (a literal: the mod cannot read a setting), so keep the default |
| `enter_pause_seconds` | 1.0 | default. v20.3 (K1): the kit's one sender (`bin/typist.py`) waits this long between a line's text and its Enter, and between an Enter and reading the box back |
| `enter_tries` | 3 | default. Enters sent for one line at most, each after reading the box back; the text is never typed twice |
| `clear_seen_seconds` | 30 | default. After `/clear`, the start line is typed only once the new session is seen (its SessionStart hook) within this; until then it is owed to the next pass |
| `unsent_minutes` | 10 | default. A line not seen to go in this long is named on Health (red), and nothing more is typed into that session until its box is read empty or the line goes in |
| `turn_seen_seconds` | 45 | default. v20.4 (K2): where no input box can be read, a line typed into a session whose turn is over is told only when the session's own sign of a turn (a hook's stamp, the monitor's lane) comes within this |
| `type_without_box` | true | default. v20.4 (K2): false types nothing into a session whose box cannot be read (v20.3's way) |
| `unreadable_letter_minutes` | 5 | default. v20.4 (K3): when no agent's box can be read, the owner's one letter for that stall comes once it has stood this long |
| `session_prefix` | `"<slug>-"` (characters tmux cannot name become `-`) | `""`: ELIOT's sessions keep their bare names. Letters, digits, `_` and `-` only. Every agent's tmux session and `claude -n` name; read by `factory up`/`down`/`status`/`attach`, `factory new`'s and the mailroom's poke, and the monitor's own session |

## `[fence]`

| Key | Default | ELIOT |
| --- | --- | --- |
| `banner` | `"<name> write fence"` | `"ELIOT write fence"` |
| `system_temp` | `"/tmp"` | same |
| `memory_projects_dir` | `".claude/projects"` | same |
| `timeout_seconds` | 5 | 5 (inner) |
| `harness_timeout_seconds` | 10 | 10 |
| `millwright_read_limits` | true | true | v17.4 (K5, the owner's call): the read hook refuses the millwright anything under `project.data_dir`, session transcripts (`~/.claude/projects/`) and secrets by the mailroom's never-served names (`hooks/never_served.py`); `false` turns it off |
| `bash_scan_sha256_prefix` | the kit's pin, `BASH_SCAN_PIN` in `hook.py` | unset (M4 changed the scanner's docstring, so the seeded `8a4e5eac8ec7b824` no longer matches) |
| `pin_dir` | `"<tools_dir>/hooks"` | default. `factory apply kit vN` writes the release's `hooks/` here (M7c); the dispatcher runs the fence from it, so the factory keeps its release whatever the kit checkout moves to |
| `hook_dir` | `"<pin_dir>/write_fence"` | `"_tools/write_fence"` today; at C1 ELIOT drops it and takes the default (the installed fence: no agent writes it; the orchestrator's old right is withdrawn) |

Protected from every agent, the orchestrator included (M4): `factory.toml` itself and the kit's `hooks/`
folder (and, for a pinned fence, the kit checkout's `hooks/` it came from). Since M5 also `hook_dir` and the update window (`ops.update_window`); since v17.5 the
orchestrator has no exception: it writes no agent's settings, page or rules, its own included. The policy file is gone: the lanes are `[agents.*]`. While an
update window is open, the millwright may write exactly the files it lists (docs/upgrade-toml.md).

## `[reach]`

| Key | Default | Used by |
| --- | --- | --- |
| `closed` | `[]` | v2.0.0 (part 6, K2): paths no agent reads, writes, searches or runs anything in, held by the write fence as they are written and as links lead there (`hooks/reach.py`). None may hold the factory's own folder, vault, mail or an agent's folder. Every other factory in the machine's registry is closed the same way without being listed. `factory check reach` says whether anything on the disk leads there |

## `[gate]` (usage gate)

| Key | Default | ELIOT |
| --- | --- | --- |
| `threshold` | 87 | 87 (was the file `usage/threshold`; a missing or out-of-range value takes 87) |
| `stop_margin` | 5 | 5 (orchestrator holds at threshold - 5) |
| `hold_seconds` | 600 | 600. v21.3: holds off a lower reading only where it, or the one stored, cannot say when its response came; between two that can, the later response wins at once. |
| `meter_file` | `"<tools_dir>/usage/meter.json"` | `_tools/write_fence/usage/meter.json` |
| `escalate_to` | none: the owner's mailbox (v19.3; it was the orchestrator) | the owner |
| `pace` | true | v19.6: the weekly limit is paced to its reset. At any moment the factory may have used the share of the week elapsed × (`threshold` - `owner_reserve`) + `pace_lead` points; at or over that line, and under the threshold, it holds: what was picked goes on, nothing new starts. false: the pace off; every limit is still read, so a five-hour window at `threshold` still shuts the gate (v19.5 read the weekly limit alone). true or false; anything else is refused when the file is read. |
| `pace_lead` | 12 | v19.6: points the line runs ahead of an even spread. A number, 0 or more; anything else is refused when the file is read. A line at 0 (no lead, at the week's start) holds nothing. With no lead, any reading over the even spread holds: one point used in the week's first hours holds until the spread passes it (about 5.7 hours at 1 point with the defaults, 9.5 at 3), which is what no lead means. |
| `owner_reserve` | 0 | v19.6: points under the threshold kept for the owner's own sessions; the line's ceiling is `threshold` - `owner_reserve`. A number, 0 or more and under `threshold`; anything else is refused when the file is read. |
| `pace_resume` | 2 | v19.6: a hold lifts this many points under the line. A number, 0 or more; anything else is refused when the file is read. |
| `usage_check` | true | v21.6: before a hold lifts on the clock alone, one small call asks for the week's usage and the lift is decided on it. false: no check session is started and a hold lifts on the stored reading, as in v21.5. true or false; anything else is refused when the file is read. |
| `check_wait_seconds` | 90 | v21.6: how long a check waits for its answer; without one the hold lifts on the stored reading and Health shows a red item. A whole number, 1 to 600. |
| `check_minutes` | 10 | v21.6: the watcher checks at most once in this many minutes, and not at all when the stored response is younger. A whole number, 1 to 1440. |
| `check_model` | `"haiku"` | v21.6: the model the check asks: the cheapest the CLI names. A changed one is asked from the next `factory up`. |

Installed mid-week (v19.6), the line runs from the reading `factory apply kit` takes to the ceiling at the reset, so a
week already ahead of an even spread is not held for it. The install says where the line runs from. With no weekly
reading, or one older than `hold_seconds`, it says so and the watcher takes the anchor at its first fresh reading;
until then the pace holds nothing (V20, the second review of #48). Every agent's settings carry
`autoContinueAtUsageLimit: false`; a user or managed settings file that sets it true wins over them, and
`factory check` names it.

## `[drain]` (inbox drain)

| Key | Default | ELIOT |
| --- | --- | --- |
| `max_listed` | 8 | 8 |
| `max_surfaced` | 25 | 25 |
| `resurface_minutes` | 30 | 30 (v16.8: a letter still waiting this long after the Stop hook last surfaced it is surfaced again; each surfacing counts toward `max_surfaced`) |
| `notice_days` | 1 | 1 (v17.1: a letter asking for nothing (`nothing`, `none`, `awareness`) older than this many days is listed at every stop under "finished, file these", as is any letter about a closed task) |
| `broadcast_days` | 7 | 7 |
| `header_lines` | 10 | 10 |
| `state_dir` | `"$XDG_STATE_HOME/<slug>-drain"` | `eliot-drain` |
| `timeout_seconds` | 20 | 20 |

## `[caps]` (capcheck)

| Key | Default | ELIOT |
| --- | --- | --- |
| `session_start` | 1500 | 1500 |
| `combined` | 4000 | 4000 |
| `live_page` | 2000 | 2000 |
| `spec_page` | 12000 | 12000 |
| `letter` | 400 | 400 (also quoted by the drain) |
| `letter_cutoff` | none | `"2026-09-28T20:04"` |
| `index_prose_max` | 3 | 3 |
| `exempt_top` | `[]` | `["97 Component Records", "98 Retired", "99 Archive", "Claude outputs", "survey"]` |
| `exempt_dirs` | `[".git", ".claude", "tools", "archive", "handled"]` | same |
| `combined_extra` | `[]` | `["_roots/CODE_STYLE_V3.md"]`: pages, relative to the vault, counted with every roots page |
| `spec_tier` | none | `"02 Specs"`: the folder whose pages take `spec_page` |

Session-start files are the vault's `CLAUDE.md` and every page in its roots folder (M4, as capcheck had
it); the `session_files` key of the M1 draft is dropped.

## `[mail]`

| Key | Default | ELIOT |
| --- | --- | --- |
| `decision_prefix` | `"DL"` | same |
| `design_sessions` | `["claude_*"]` | same (claude_core, claude_server_stats, claude_graph, claude_epochs) |
| `issues_project` | `"factory"` | the mailroom project that holds the `issues` mailbox |

## `[mcp]`

v18.7 (K1): the factory's MCP server, which the mailroom became (`factory_mcp/`). M6 kept the server's settings in
`mailroom.json` because one mailroom served several factories; the owner superseded it on 2026-11-26 (`OPEN.md`): each
factory runs its own, from this table, started by `factory up` in its own tmux session and checked by `factory verify`.
**The old name, read for v18.7 with one line each:** a `[mailroom]` table is read as `[mcp]` (both at once is
refused), `MAILROOM_SECRET` as `FACTORY_MCP_SECRET`, and `mailroom.json` (`MAILROOM_CONFIG`) still runs the old
service. Reading `factory.toml` needs Python 3.11+ (`python`).

| Key | Default | ELIOT |
| --- | --- | --- |
| `enabled` | true when an `[mcp]` (or `[mailroom]`) table is present; false otherwise, so a factory that never ran one does not | `true` |
| `host` | `"127.0.0.1"` (loopback) | same |
| `port` | `8765` (the mailroom's, so a connector keeps its address) | same |
| `public_hosts` | `[]`: the names a tunnel or proxy serves it under | from its `mailroom.json` |
| `senders`, `poke_skip` | read by nothing since v2.0.0, when the server came to only read: a file that has one is told to take it out | none |
| `vault_exclude` | `[]` | `[]` |
| `file_roots` | `{}`: name = folder, read by the files tools; none unless listed | from its `mailroom.json` |
| `secret_file` | `"<tools_dir>/mcp/secret.env"`: `FACTORY_MCP_SECRET=`, never committed, never served | same |
| `name` | the factory's slug: v19, the name the server serves this factory under, the one its chats call it by (`factory mcp settings` prints the old service's project name here when it differs) | from its `mailroom.json` |
| `tmux_session` | `"<launcher.session_prefix>mcp"` | `"mcp"` (its prefix is empty) |
| `python` | `"python3"`: an interpreter with the `mcp` package, 3.11+ | from its service's interpreter |

`project.timezone` dates a file's modified time. The call record is `<tools_dir>/mcp/calls.jsonl` and the figures the tools read
are `<tools_dir>/monitor/figures.json`, both owner files.

## `[monitor]`

| Key | Default | ELIOT |
| --- | --- | --- |
| `enabled` | `true` | yes |
| `port` | 8766 | collector default 8765, the mailroom's default too; ELIOT's live ports are instance config, not read. The kit's defaults must differ |
| `bind` | `"127.0.0.1"` | same |
| `cookie_name` | `"<slug>_monitor"` | `eliot_monitor` |
| `tmux_session` | `"<launcher.session_prefix>monitor"` | `eliot-monitor`: ELIOT's file names it at C1, since its prefix is `""` |
| `socket` | `"$XDG_RUNTIME_DIR/<slug>-monitor/mod.sock"` | same shape. `factory-up` exports it, expanded, to every agent as `FACTORY_MONITOR_SOCKET` when `enabled` |
| `history_db` | `"$XDG_STATE_HOME/<slug>-monitor/history.sqlite3"` | same shape |
| `status_cmd` | none | `"pipelines/status/bin/eliot status --json"` |
| `title` | `"FLEET"` | same |
| `health_groups` | from agent types plus `design` and the owner | `vault, orchestrator, inspector, rooms, daemons, design, owner` |
| `recompute_at` | `"03:00"` | same |
| `working_day_files` | 20 | 20 |
| `pace_tolerance` | 1.0 | 1.0 |
| `model_weights` | `{opus=5, fable=5, sonnet=3, haiku=1, default=3}` | same |
| `token_weights` | `{input=1, output=5, cache_read=0.1, cache_write_5m=1.25, cache_write_1h=2}` (v15; v19.6: a cache write weighs by its lifetime, at the documented charges. A table that leaves a kind out keeps its default; the old single `cache_write` still weighs both lifetimes unless one is given; an unknown kind or a weight that is not a number of 0 or more is refused) | same |
| `cache_lifetime` | `{agent="1h", subagent="5m"}` (v19.6: which lifetime a row's cache writes are weighed at: an agent's own session's and a subagent's, as Claude Code's prompt-caching page gives for a subscription within its plan's usage; the usage ledger does not carry the split. Each is `"5m"` or `"1h"`) | same |
| `history_retention_days` | 0 (v15: keep everything; a number of days prunes History's tables) | 0 |
| `ledger_retention_days` | 0 (v15: the ledger is kept; a number of days prunes it) | 0 |
| `ledger_minute_bound` | 50000000 (v19.2: the most one session adds to the ledger in a minute, the four kinds of token together; a reading above it, times the minutes since that session's last, is an anomaly on Health and is never added; `factory ledger repair` marks the rows written before v19.2 that are above it, one agent's minute) | 50000000 |
| `handled` | true (v15.2: the Mail screen's Handled button moves the owner's letter to his `handled/`; false answers 403) | true |
| `reply_max_chars` | 8000 (v17.1: the Mail screen's Reply box, under the same switch as `handled`: a reply's body is at most this many characters; one POST writes it into the sender's mailbox with the mailroom's writer, pokes the sender and, ticked by default, files the letter) | 8000 |
| `waiting_stale_days` | 7 (v16.1: the Mail screen's waiting graph hides an edge whose oldest letter is older than this many days, behind a "show all" toggle) | 7 |
| `mail_old_hours` | 24 (v17.5: the Mail screen's mail graph draws a link red when its oldest letter is older than this many hours) | 24 |
| `public_host` | unset (v16.4: one more host the collector answers, through Tailscale Serve, the server's full MagicDNS name: a host name, no scheme, port or path; the collector still binds 127.0.0.1) | unset |
| `public_port` | 443 (V20 addendum, package 20: the HTTPS port Tailscale Serve answers on for `public_host`, a whole number from 1 to 65535. On 443 the collector answers the bare name and `:443`, as before; on another port, only `<public_host>:<public_port>` and its origin `https://<public_host>:<public_port>`. Set it when 443 on that name is used by something else; set without `public_host`, it is refused) | 443 |
| `device_days` | 90 (v16.4: a new remembered device's lifetime: a whole number of days from 1 to 3650, or `"never"`; anything else is refused) | 90 |
| `front_door_users` | `[]` (v21.1, K1: the users the owner's sign-in proxy may let in, as it names them in `front_door_user_header`; a list of strings. `[]`: the front door is off, and the monitor behaves as before) | `[]` |
| `front_door_user_header` | `X-Forwarded-User` (v21.1: the header the proxy names the signed-in user in; a header name) | `X-Forwarded-User` |
| `front_door_secret_header` | `X-Factory-Front-Door` (v21.1: the header the proxy carries the secret in; a header name, not the user header) | `X-Factory-Front-Door` |
| `front_door_secret_file` | `<tools_dir>/monitor/front-door.key` (v21.1: the secret's file, made by `factory monitor front-door`, mode 0600, the owner's; a path under `layout.tools_dir`, refused elsewhere, so both fences keep it from every agent) | `<tools_dir>/monitor/front-door.key` |

The usage target the monitor draws is `gate.threshold`; it no longer keeps its own 87.

`socket` and `history_db` expand `~` and `$VARS`; an unset `$XDG_RUNTIME_DIR` or `$XDG_STATE_HOME` becomes
`~/.local/state`. The collector sends the page `title`, `pace_tolerance`, the owner and the roster (kinds, table order)
as the snapshot's `factory` block. A weighted token (v15) is each kind of token times its `token_weights` entry (the
API's price ratios as a stand-in), times the model's `model_weights` entry; both weigh History's usage and every
figure on the Efficiency screen, and are applied when a figure is computed, so changing one recomputes every week
that has passed. The history database keeps everything by default; the ledger (the plugin's stream, one row per agent
or subagent per minute per activity) is never pruned by `history_retention_days`. The collector's
`--history-retention-days` flag overrides the setting.

## `[questions]` (v18.5)

| Key | Default | Notes |
| --- | --- | --- |
| `provisional` | true | A question that states its default (`default::`) and what undoes it (`undo::`) is settled at once by the vault's provisional decision, and its task goes on; a design session confirms or overturns it (`method/working-with-the-owner.md`). Nothing proceeds because time passed. False: every question waits for its answer as before, and `factory check vault` refuses a provisional decision. |

## `[runs]` (the run console, v16.3)

| Key | Default | Notes |
| --- | --- | --- |
| `auto_deny_invalid` | true | An invalid run request, untouched for 10 seconds, is denied with its problem and fix when the console or `factory runs --list` reads it, its letter filed as any denial's, logged as `factory deny (auto)`. False: the console keeps it and pre-fills the same reason in the Deny prompt. A valid request is never denied on its own. |
| `rerun_minutes` | 60 | v18.4: after a clean run, `factory run <id> --again` (or yes to the console's question) allows the same block again for this long: a new request from the same sender with the same block, folder and user, byte for byte, runs at the watcher's next pass, unasked, and its letter says so. Never for a block that calls sudo or runs as anyone but the owner's own user. |
| `rerun_max` | 10 | v18.4: a rerun window closes after this many runs, at `rerun_minutes`, or at its first non-zero exit, whichever comes first. |
| `notice_cmd` | unset | v18.4: a command the watcher runs when the queue needs you, as a list (`["/usr/local/bin/notify", "--to", "phone"]`), without a shell, one line of counts as its last argument (never a request's name, task, sender or purpose), 20 seconds at most. Run once when the requests waiting reach `notice_waiting`, and once for each request waiting longer than `notice_hours`; never per pass. Unset: nothing runs; the Board's badge says the same either way. |
| `notice_waiting` | 5 | v18.4: the number of requests waiting at which the notice is run and the Board's badge shows. It is told again only after the count falls below. |
| `notice_hours` | 4 | v18.4: a request waiting longer than this (it holds its task) is told of once, and shows on the badge. |
| `here_minutes` | 60 | v18.4: `factory here` with no minutes opens a window this long: every agent with work in flight (an order not finished: its room and whoever it waits on) is told once to file now what it will need you for. A second call extends it and tells nobody; `--end` closes it. With the usage gate shut nobody is told. |
| `here_lengths` | [30, 60, 120] | v18.4: the dashboard's "I'm here" buttons, in minutes; the collector refuses any other length. |
| `standing` | true | v18.4: standing approvals run. False: none runs; a request by template waits for you as any request does. |
| `standing_per_day` | 10 | v18.4: a template approved without a cap runs at most this many times a day; `factory standing approve --cap N` sets its own, `--no-cap` none. Past it, a request by template waits for you. |
| `standing_watch` | 30 | v18.4: Health has a line, and stops nothing, when a template runs more than this many times in a day. |
| `suggest_min` | 3 | v18.4: `factory standing candidates` offers a shape only when you approved it this many times or more, each run clean, as your own user, without sudo. |

## `[fresh]` (`factory fresh`, v16.7; v17.8 by type)

**v19.2: ignored for a type that works from a list** (room, inspector, vault, millwright): the kit clears its session
at each order's end instead (`method/the-loop.md`). The keys are read, and a bare `factory check` names each one set
for such a type as ignored. **V20: so they restart no agent:** every type the pass covered works from a list, the
planner is started for one job a session and the millwright is never restarted; `factory fresh` says so for each.
What follows is the pass as it ran before v19.2.

| Key | Default | Notes |
| --- | --- | --- |
| `enabled` | true | The fresh pass of `factory watch` (v16.8; `factory fresh --watch` runs the same loop). |
| `agents` | unset: every room, the vault and the inspector (v17.8) | The agents the watcher restarts. The millwright is never restarted. |
| `threshold` | 80000 | The room's: a context over this many tokens is large. 1000 to 1000000. Same as `[fresh.room] threshold`. |
| `idle_minutes` | 5 | The room's: no tool call for this long is idle. 1 to 1440. Same as `[fresh.room] idle_minutes`. |

**v17.8: each type's own numbers,** in `[fresh.room]`, `[fresh.vault]`, `[fresh.orchestrator]` or `[fresh.inspector]`,
and one agent's in its own `[agents.<stem>.fresh]`, which wins. Each takes `idle_minutes` (1 to 1440), `threshold`
(1000 to 1000000) and `note_words`, the handoff note's cap (50 to 1000). A table for any other type, or any other
key, is refused.

| Type | `idle_minutes` | `threshold` | `note_words` |
| --- | --- | --- | --- |
| room | 5 | 80000 | 150 |
| vault | 15 | 120000 | 300 |
| orchestrator | 15 | 120000 | 150 |
| inspector | 15 | 120000 | 150 |

An agent restarts fresh only when its session is running, idle and large, its inbox empty, no subagent of it running
and no request it filed running; the inspector also with no inbox letter asking for "an inspection" (one in hand). It
writes `.factory/handoff.md` first (3 minutes at most, `method/handoff.md`), a letter that arrives meanwhile cancels
the restart, and each attempt is one line in `<tools_dir>/watch/fresh.jsonl`, with the agent's type. Three cancelled
restarts for one agent in a day is one line on Health.

## `[idle_compaction.<type>]` (v17.9)

**v19.2: ignored for a type that works from a list,** as `[fresh]` is, and named by a bare `factory check`.

Claude Code compacts a long conversation left idle by itself, before its one-hour prompt cache expires (its
`idleCompaction`, on by default, and `CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS`, 200,000 by default). The kit sets
neither unless told: left out, nothing is rendered and Claude Code's own default applies, as before v17.9.

| Key | Default | Notes |
| --- | --- | --- |
| `enabled` | not rendered | true or false: the settings' `idleCompaction`. |
| `min_tokens` | not rendered | A whole number from 100000 (the CLI's documented minimum, to which it raises a smaller one in silence, so the kit refuses one) to 1000000: the settings' env `CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS`. |

By type in `[idle_compaction.room]`, `[idle_compaction.vault]` and so on, or for one agent in its own
`[agents.<stem>.idle_compaction]`, which wins. `factory apply settings` writes them. Health shows each agent's values
as its settings render them, so a session running without them is visible.

**How it sits with the fresh pass:** the two are apart: idle compaction is Claude Code's own setting, which the fresh
pass never reads. While `fresh.enabled` is on, the fresh pass acts first (an agent idle past its type's
`idle_minutes`, 15, a room's 5, large and clear starts fresh, v17.8), so idle compaction is what happens to an agent
the fresh pass skipped: its inbox was not empty, a request of its was running, its note was not written in time, or
it is not in `fresh.agents` (the millwright never is). Every compaction is recorded
(`<tools_dir>/watch/compactions.jsonl`) and marked on Health idle (50 minutes idle or more), between jobs or mid-job.

## `[watch]` (`factory watch`, v16.8)

`factory up` (bare) starts `factory watch` in its own tmux session (`<prefix>watch`) when any of its passes is on
(`fresh.enabled`, `mail_enabled`, `open_enabled`); a bare `factory down` stops it first. While the usage gate is shut
it pokes no one and restarts no one.

| Key | Default | Notes |
| --- | --- | --- |
| `room_notice_minutes` | 2 | v2.0.0 (part 4, K6): a room whose turn is over with an order picked, none of its subagents and no command of its own running, and which is not in line for a place, is told to go on by then, or at the next look where its turn or its last subagent ended less than 45 seconds before. 1 to 60. |
| `room_restart_minutes` | 5 | v2.0.0 (part 4, K6): and it is started again by then when that brought nothing (`bin/roomwatch.py`). At least 3 more than `room_notice_minutes`. One whose session died is started again within that time. A restart that does not take goes to the millwright and the owner, once, and is tried again every two hours. |
| `room_silent_minutes` | 15 | v2.0.0 (part 4, K6): a room whose own turn runs with no tool call for this long, and no command or subagent running, is stuck too; four times as long while a call is under way that is no command. 5 to 1440. |
| `mail_enabled` | true | The mail pass, every 2 minutes: an agent idle 3 minutes with a letter waiting longer than `mail_minutes`, not poked about in that long, gets one line, "N letters waiting: <slug>", the oldest unread letter named first. |
| `mail_minutes` | 5 | A whole number from 1 to 1440. v19.2: a letter at the top of a list-working agent's mailbox this long becomes one mail order on its list, after its linked orders and before its free ones (never in the owner's mailbox, never for a letter the kit wrote); counted from the install for letters already waiting. |
| `notice_minutes` | 60 | v17.8: a notice (a letter that asks nothing) is never poked on its own; when an idle agent's oldest unread notice is older than this, the mail pass pokes it once, "N notices waiting", however many there are, and not again for as long. Never a stuck letter, never the alarm. 1 to 1440. |
| `mail_pokes` | 3 | Pokes about one letter before it is stuck: shown red on Health, reported to the vault for its digest, never poked about again. 1 to 50. |
| `open_enabled` | true | V20: ignored. The open pass poked an idle orchestrator about tasks open longer than `open_minutes`; the orchestrator is retired (v19.3) and an open task's orders are the planner's jobs. |
| `open_minutes` | 5 | V20: ignored, with `open_enabled`. A whole number from 1 to 1440. |
| `reports_per_day` | 6 | v17.3: the most letters the watcher writes a day (its stuck reports, to the vault or, for the vault's own letters, to the owner, and its alarms), counted together. Past it, one red line on Health and nothing written. 0 to 100. |
| `answer_minutes` | 10 | v17.3: after a poke, the minutes an agent has to show a sign of life (a tool call in its lane, or a first read); with neither it is silent. 1 to 1440, and at most `mail_minutes` × `mail_pokes` (refused above it: a letter would go stuck before its agent is known to be silent). |
| `silent_minutes` | 30 | v17.3: a silent agent is poked once in this many minutes, as a probe, mail or none; none of its letters goes stuck meanwhile. 1 to 1440. |
| `alarm_share` | 0.5 | v17.3: the fleet alarm, when at least this share of the running sessions is silent, and at least two, judged `answer_minutes` after a roll call of every other running session (sent once an incident, when two are silent). Above 0, at most 1. |
| `alarm_cmd` | unset | v17.3: a command the alarm runs, as a list (`["/usr/local/bin/notify", "--to", "phone"]`), without a shell, its one line added as the last argument, 20 seconds at most. A failure or a timeout is a Health line, never retried. Unset: nothing runs. |
| `log_days` | 14 | v17.3: the days of `<tools_dir>/watch/pokes.jsonl` the passes read; older lines move to `pokes-<year>-<month>.jsonl` beside it once a day (a stuck letter's line stays while the letter waits). 1 to 3650. |
| `morning` | `"08:00"` | v17.4: the morning pass. From this time each day, in the project's time zone (HH:MM), when `issues` holds anything, the watcher pokes the millwright once: the count at the top, the count waiting on the kit (`issues/waiting/`), the oldest's age. Under the usage gate; a `morning` line in the watcher's log. |

Each poke is a line in `<tools_dir>/watch/pokes.jsonl`; the read hook's first reads are in `reads.jsonl` beside it.
v21.4: `poked` there is any poke that went in, with the letters its mailbox held, and `followed` what came of it (a turn,
the letters then, a clear and why). Beside them, the lines the watcher prints (`lines-<day>.log`, 14 days), and the
factory's state each pass: `status.json`, and `status.txt`, its one line, whose first word is `OK` only when nothing on
Health is red and every part could be read (`bin/statusfile.py` says each field).
Both are the owner's: no agent reads or writes them.

## `[floor]` (the floor pass, v18.2)

The kit holds the board's goal and task states. The floor pass runs in `factory watch`'s loop, after the runs pass
and before the loop and the mail pass. On a converted board (v19.1) it opens goals and tasks where the board's rules
say, writes each task's and goal's worked-out state and the notes, and starts the planner for its job; an order's
status moves only by the agents' board commands (v19.2). Its record is `<tools_dir>/floor/` (`orders.json`, the log
`floor.jsonl`, `findings.json`, and from V20 `clears.jsonl`: one line for each clear the loop types and each it finds
did not take, which a rehearsal's checklist reads), which is the owner's: no agent writes it. `factory order` and `factory floor move`
are for a board not converted yet.

| Key | Default | Notes |
| --- | --- | --- |
| `enabled` | true | The pass. Off: no goal or task opens and no worked-out state is written. |
| `stall_hours` | 24 | An order whose stage has not moved in this many hours gets one poke to whoever it waits on, once per window; from the second window it is on Health's stuck list. A dirty task note waits this long before Health says so (a vault not converted yet; a converted vault's notes are the record's, and a write the vault's repository does not take waits this long). |
| `orchestrator_idle_minutes` | retired (v19.3) | Read as ignored, with a line: the planner is stopped when its job's work is filed. |
| `grounding_hours` | 2 | v19.3: the planner started for a job that has filed nothing in this many hours: Health says so once, and the watcher's alarm path is used. A session that filed nothing waits this long before it is started again for the same job (a spec job excepted). |
| `planner_restart_minutes` | 15 | First-day faults (K8): a planner session that went down with nothing filed is started again for its job after this many minutes (on the halt's clock). |
| `planner_restarts` | 3 | First-day faults (K8): how many times at most; down once more, Health names it, the owner gets one letter, and the job waits as a held job (12 x `grounding_hours`). 0: never started again. |

## `[board]` (the board's record, v19.1)

The board is one record in the vault's repository (`Board/record/`), changed only by `factory board`
(`method/board.md`). The goal and task notes are rendered from it. The install converts a factory's notes and orders
into it, with the factory down.

| Key | Default | Notes |
| --- | --- | --- |
| `held_limit_hours` | 24 | An order held longer than this, and every stuck order, is on Health for the owner. Counted from the install for the orders it converts. |
| `denial_note_words` | 150 | A denial's notes past this many words: `factory board rule` warns, and accepts them. |
| `where_stopped_words` | 150 | v19.2: a form's "where it stopped" (`--where`) past this many words: the command warns, and accepts it. |
| `verdict_wait_minutes` | 30 | v19.2: after a done report, the reporter's session waits this long for the inspector's verdict; past it the kit clears the session, and a later denial returns the order open, with its notes. The prompt cache lives an hour on a Claude subscription within its plan, five minutes on an API key (Claude Code's `promptCacheTtl`): the wait is the reporter's, not the cache's. |
| `clear_owed_minutes` | 60 | v19.2: the kit types a clear only once the session's turn has ended (its monitor lane reads idle). A clear owed this long is on Health, kept until it is typed; so is the loop reading no monitor lanes at all for this long. An hour: longer than any turn that ends on a form should run, and short enough that a session held at a prompt, or a monitor not running after the upgrade, is seen the same morning. |
| `stopped_minutes` | 10 | v19.2 (the third review of #44): a list-working agent whose monitor lane has read idle this long, in a session that is up, has stopped. With work on its list and no order picked or awaiting its verdict, it is told as an agent registered idle is, registered or not. With an order picked, it is typed one line naming the order and its three endings, once for that order in that session; still picked and idle the same time again, it is on Health, kept while that holds. A session not up with an order picked is on Health after the same time. v2.0.0: a room is told sooner, and started again (`watch.room_notice_minutes`). Nothing is typed while the usage gate is shut. Ten minutes: the same as the wait before a clear is judged; a turn that has ended is waiting for input, so the wait only covers the monitor's lag. |
| `told_minutes` | 10 | The first-day faults brief (K3): an agent whose order ended (done, stuck or held) with work left on its job list is cleared and told. Not within this many minutes (the halt's time left out; never while the usage gate is shut), Health names it, kept while that holds, and the owner gets one letter (none while the monitor's heartbeat is stale: that stop has its own). A whole number above 0. |
| `denials_before_stuck` | 1 | v19.2 (A1): how many of an order's denials go back to its agent; the next one makes the order stuck, with its notes as why. v19.3 (K4): stuck so, it is the planner's job, which writes its replacement and withdraws it (`factory board withdraw <wo> --replaced-by <wo>`); one stuck by the stuck form stays the owner's. Counted again from the owner's `free`. A whole number, 1 or more. |
| `order_budget` | none | v19.3 (K4): tokens by kind of order, a table of `tests`, `code` and `single` to a whole number above 0 (`[board.order_budget]`, `tests = 200000`). An order that ended over its kind's budget is one line on Health, from the monitor's record of each order's cost (input, output, cache reads and cache writes together); nothing is refused or stopped. The planner splits an order it expects to exceed it. None set: nothing is flagged. |
| `tests_and_code` | `"two"` | v19.2: `"two"`: `factory board add order` writes two linked orders for a room's piece, tests then code; the code order opens once the tests order is confirmed, which freezes its tests. `"one"`: one order that reports tests, then code. An order in flight at the install finishes as one. |
| `burn_hours` | 6 | v21 (K1): the stretch the week's burn is read over, for where the week lands, which the screens show. A number above 0. |
| `unfilled_minutes` | 30 | v21.5 (K3): places a room could fill (a free place and an order it could pick, one to a repository), standing unfilled this long, are a red item on Health until there are none. A stretch with no watcher turn (a halt, a shut gate) is not counted; in a hold there are none. |
| `told_pick_minutes` | 15 | v21.5: a room told of orders it has places for that picks none of them in this long is a red item on Health while that holds. It is not told the same set again. |
| `finish_before_clear` | true | v21.5 (K2): a room past its context's threshold (`fresh.<type>.threshold`) with orders in work is named no new order; those it holds reach their verdicts, it is cleared, and it is told again. false: v21's rule, cleared there with orders in work and its new session told each. |
| `score` | true | v21.2 (K1): every work order that can be picked now has a score, worked out when read (`bin/score.py`, `method/the-loop.md`): `factory board jobs` lists them by it, a room's pick of a lower one is refused naming the higher, and a free place past a room's own is kept for the highest across the factory. false: v21's job list and refusals, line for line. |
| `score_idle_agent` | 20 | v21.2 (K1): points for each idle room (no work order in work, none it could pick) that holds an order this one frees at once. A whole number, 0 or more, as each point value is. |
| `score_finishes` | 15 | v21.2 (K1): an order that comes after another and that nothing unfinished waits on. |
| `score_continues` | 10 | v21.2 (K1): an order that comes after another and that something unfinished waits on. |
| `score_single` | 5 | v21.2 (K1): an order that comes after none and that nothing waits on. |
| `score_starts` | 0 | v21.2 (K1): an order that comes after none and that something waits on. |
| `score_frees_now` | 3 | v21.2 (K1): for each work order that needs this one and no other. |
| `score_frees_later` | 1 | v21.2 (K1): for each work order that needs exactly two, this one and one other. |
| `inspector_rulings` | none | v21.2 (K2): the most reports the inspector rules at once where places are counted, as many to a space as it takes orders at once, the longest waiting first; past it a report queues. Unset: as many as the inspection has places for (v2.0.0, `[places]`), and never past the subagents Claude Code runs at once (`[subagents]` `concurrent` and one more for each); the screens say which of the two a report waits on. With `places.most` 0: one at a time. A whole number, 1 or more. |
| `vault_strict` | `[]` | v2.0.0 (part 2, K1): the paths in the vault that make a change to it strict, as `spaces.<name>.strict` does for a repository. |
| `answer_words` | 500 | v22.2 (K1): an order-inspector's answer past this many words is refused, and nothing is ruled. A whole number, 50 or more. |
| `page_words` | 600 | v2.0.0 (part 2, K3): `factory check` names a space's page, its repository's `CLAUDE.md`, past this many words. A whole number, 100 or more. |
| `own_copies` | `true` | v2.0.0 (part 3, K1): each order works in its own copy of its space, and the kit merges it; a space's own `own_copies` wins. |
| `merges_before_stuck` | 3 | v2.0.0 (part 3, K2): the times an order may come back from its merge (a conflict, a red suite); at this many it is stuck. A whole number, 1 or more. |
| `merge_minutes` | 60 | v2.0.0 (part 3, K2): how long one space's suite may take before a merge; past it the suite counts as red. A whole number, 1 or more. |
| `push_red_hours` | 24 | v2.0.0 (part 3, K3): how long a space's push may fail before Health has it red. A whole number, 1 or more. |
| `second_look_denies` | all four | v22.2 (K4): what a new fault, in a part that did not change since the last ruling, must do to deny on a second look: `["loses data", "records something false", "stops for good", "security hole"]`. Take one out and that fault becomes a task instead; `[]`: none denies. |
| `punch_limit` | 10 | v22.3 (K3): the open tasks a phase's punch list may hold; past it the phase does not close. The watcher takes a change up without a restart, and keeps its day, the old value and the new. A whole number, 0 or more. |
| `punch_stall_hours` | 24 | v22.3 (K5): where the list alone holds a phase and has not shrunk in this many hours, halts and usage holds not counted, the owner is told once. |
| `replacements_before_question` | 2 | v22.3 (K4): a must-finish order denied past `denials_before_stuck` after this many replacements is not replaced again: its requirement becomes a question to the vault. A whole number, 0 or more. |
| `phase_check_points` | 10 | v22.3 (K6): the points of the week's usage a phase check may use; at them it stops and lists what it did not cover. It does not start with fewer left inside the gate. |
| `phase_check_where` | none | v22.3 (K6): where the phase check may try the running product, in words its `phase-checker` reads: a test copy, never the owner's data. Unset, the system-level tests are run instead, and the check says so. |
| `order_words` | 120 | v2.0.0 (part 4, K2): the words a work order's own text and traps may be, together, its requirements apart. A whole number above 0. |
| `text_words` | 300 | A free-text field of a board command (a title, a requirement, an edited line, a question, an answer, a note) past this many words is refused. The run log keeps each as its word count, never its text. |
| `may` | the table below | Who may run which writing command, by agent type. Reading (`jobs`, `show`) is anyone's; the owner, in their own shell, may run any; the kit resolves links and closes the orders it makes. A type left out keeps its default row; a row names only board commands. |

```toml
[board.may]                     # v19.2: each type that works orders runs its own forms (method/the-loop.md)
vault = ["set", "edit", "priority", "gap", "answer", "pick", "done", "stuck", "ask", "wait", "idle",
         "fault",               # v22.2: a fault found later in confirmed work, whoever finds it
         "agree"]               # v22.3: to a drop of a task that holds a requirement of the spec
planner = ["add goal", "add task", "add requirement", "edit", "add order", "gap", "set", "withdraw", "met",
           "idle", "fault",
           "list", "merge", "drop", "move", "carry",      # v22.3: the two lists of a phase
           "sort"]              # v2.0.0: what an older factory left unfinished
           # v19.3: the planner writes the board from the spec; the vault the spec
inspector = ["rule", "checked", "pick", "stuck", "ask", "run", "wait", "idle", "answer", "fault",
             "check"]           # v22.3: the phase check
room = ["pick", "done", "stuck", "ask", "run", "wait", "idle", "answer", "fault"]
millwright = ["pick", "stuck", "ask", "run", "idle", "answer"]
```

## `[places]` (one place, one running subagent, v2.0.0)

A place is one running subagent (part 4, K3 to K5). A hook refuses a start past the places there are, in one line, and the kit tells the agent when one
frees. **How many there are is the burn the week still wants over what a place costs:** the points left to the pace's ceiling, an hour, over what a
running subagent's hour has cost lately, read from the monitor's token ledger. A factory without a week of its own figures estimates, and says so: one
place more each time while the week runs behind its pace line. While the ledger is silent with subagents running, the number stays.
What an agent does not need of its own is lent, and it has the very next one that frees when it does.

| Key | Default | Meaning |
| --- | --- | --- |
| `most` | 24 | The most places the factory ever has, however far behind its pace it is; never past what Claude Code runs at once. Each session's own limit is twice that, as Claude Code counts a parent that waits for its helper too. 0: nothing is counted, and each agent has one order in work at a time. A whole number, 0 or more. |
| `room` | 1 | The places each room has of its own; `places` in `[agents.<stem>]` gives one room another number. A whole number, 1 or more. |
| `inspection` | 2 | The places the inspection has of its own, kept for it while reports wait. A whole number, 1 or more. |
| `claim_minutes` | 5 | How long a place is kept for an agent told it is free. A number above 0. |
| `move_minutes` | 10 | The number of places moves by one, at most this often, and only when the answer is more than one away. A whole number, 1 or more. |
| `silent_minutes` | 30 | A subagent whose transcript has said nothing this long, or whose end never came, holds its place no longer. A number above 0. |

## `[planner]` (v19.3)

The planner is started fresh for one job a session (`method/planning.md`): a spec job, a phase the install left it,
an order stuck by denials, or a task nearing opening with no work orders.

| Key | Default | Notes |
| --- | --- | --- |
| `spec_model` | `"opus"` | The model for a spec job or a phase job. `opus`, `sonnet`, `haiku` or `fable`. |
| `orders_model` | `"sonnet"` | The model for an orders job or a stuck job. |
| `settle_minutes` | 5 | Spec commits within this many minutes of each other are one job, started this long after the last. 1 to 1440. |

## `[spec]` (the requirement form, v19.3)

A spec requirement reads "When <condition>, the <thing> shall <result>", with at least one `example:: when <...>,
then <...>` line (`method/spec-system.md`). The kit checks every requirement a change adds or changes: in
`factory spec apply` (a change order, `method/change-orders.md`) and in the vault's pre-commit hook
(`hooks/capcheck/reqform.py`, after capcheck).

| Key | Default | Notes |
| --- | --- | --- |
| `requirement_form` | `"refuse"` | `"refuse"`: a new or changed requirement out of the form refuses the change order whole, or the commit. `"warn"`: it is reported and taken. A requirement that exists unchanged is only ever warned about, either way. |

## `[housekeeping]` (a room's housekeeper, v19.4)

At housekeeping, with nothing on its list, a room runs `factory housekeep start`; its `housekeeper` tidies the one
repository the kit names (`method/housekeeping.md`). The write fence and the repository's `commit-msg` hook hold its
limits.

| Key | Default | Notes |
| --- | --- | --- |
| `every_days` | 7 | A repository of the room's crew is due when it was last tidied this many days ago, or never. One repository a housekeeping; none starts while an order is on the room's list or a tree is not clean. A whole number, 1 or more. |
| `minutes` | 20 | The run's time. Past it the fence refuses the housekeeper's writes, the `commit-msg` hook refuses its commit, and the loop puts back what it changed (`git stash`, with a message saying housekeeping) and puts it on Health for a day. A whole number, 1 or more. |

## `[halt]` (V20, the halt addendum)

`factory halt [--now] [--why "..."]` halts the factory and keeps it up: nothing is typed into a session, none is
started for a job, the CLI is not run, until `factory resume`. Its record is `<tools_dir>/halt/`.

| Key | Default | Notes |
| --- | --- | --- |
| `grace_minutes` | 10 | A turn under way when the factory halts finishes: nothing interrupts it, `--now` included (the CLI's interrupt leaves a session's background subagents running, so the kit does not send it). Past this many minutes the watcher names each session still working, once, in its log and its output. A whole number, 0 or more. |

## `[repair]` (v2.0.0, what the kit does for the millwright)

The millwright files a repair of the installed kit, or asks for a restart of what is down, and the kit does it within these
limits, without waiting for the owner. Its record is `<tools_dir>/repair/`; `factory repair status` reads it.

| Key | Default | Notes |
| --- | --- | --- |
| `tries` | 2 | How often the kit repairs one fault, or starts one thing again, before it stops and tells the owner. A fault is told by its cause (the function the diff changes, or what is started again), not by its words. A whole number above 0. |
| `tries_days` | 7 | The days those tries are counted over. `factory repair again <cause>`, the owner's, starts the count again at once. A whole number above 0. |
| `settle_minutes` | 30 | A restart of the whole factory tells nobody a new order, and waits this long for the turns under way to end before it ends the sessions. A whole number above 0. |
| `old_days` | 14 | A repair is temporary: one that no release has replaced after this many days is told to the owner, once. A whole number above 0. |

## `[tracker]` (v2.0.0, the owner's tracker)

Where the factory puts its line of progress and what waits on the owner, and finds what he delivers. The kit names no
tracker: [the tracker page](../tracker.md) says how to set one up, with the operations' own tables (`[tracker.progress]`,
`[tracker.notice]`, `[tracker.takedown]` and the rest). Its record is `<tools_dir>/tracker/`. A table that is not whole is
refused.

| Key | Default | Notes |
| --- | --- | --- |
| `adapter` | unset | Unset: no tracker, and the notices go to the owner's mailbox. `"mcp"`, an MCP server over HTTP, is the one there is |
| `url` | unset | The tracker's address, `https` unless it is this machine's own; `{key}` in it is the key |
| `key_file` | `<tools_dir>/tracker/tracker.key` | Written by `factory tracker key`, mode 0600, the owner's; a file in `<tools_dir>/tracker/`, refused elsewhere: the read hook closes that folder to every agent; its name one the MCP server never serves (`*.key`, `*.env`) |
| `key_header` | `Authorization` | The header that carries the key; `""` for none |
| `key_value` | `Bearer {key}` | What that header says. `{key}` is in it, or in `url`: the key itself is never written here |
| `timeout_seconds` | 90 | How long an answer is waited for, 1 to 600 |
| `mail_after_minutes` | 30 | A notice waiting longer goes to the owner's mailbox instead, 0 to 1440 |
| `owners` | `[]` | The names the tracker shows for the owner, and for a chat signed in as him, word for word. A document one of them posted goes to the vault; anyone else's waits for his word. Empty: every document waits |

## `[desk]` (v2.0.0, what the owner is told)

What goes to the tracker, and when. It holds with or without an agent of type `desk`: without one the kit's own words go out.

| Key | Default | Notes |
| --- | --- | --- |
| `day_line` | `"18:00"` | When the day's line of progress goes out, in the project's time zone (HH:MM). `""`: only when a goal or a phase finishes |
| `settle_minutes` | 2 | A thing that waits on the owner this long is told; one settled sooner never is. 0 to 60 |
| `wait_minutes` | 60 | How long a notice waits for the desk's words before the kit's own go out, 0 to 1440 |
| `session_minutes` | 15 | How long one of its sessions runs at most, 1 to 240 |

## `[room]` (v19.4)

| Key | Default | Notes |
| --- | --- | --- |
| `log_lines` | 200 | A room gives any output longer than this many lines to its `log-reader` subagent, which returns the failing lines, each with its place and a one-line cause. A whole number, 1 or more. |

## `[subagents]` (v19.6)

How many subagents an agent runs at once and how deep they nest, rendered into the type's settings as Claude Code's
own `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` and `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` (Claude Code 2.1.217 and later;
an older CLI ignores them). A `[subagents.<type>]` table sets one type's over the table's own.

| Key | Default | Notes |
| --- | --- | --- |
| `concurrent` | 3 | Subagents running at once in one session, where places are not counted (`[places]` `most` 0) and for the agents that hold none (the vault, the planner, the millwright, the desk). A room's session and the inspector's may run `places.most`; the hook says how many of them it may start. v22.2: for the inspector, how many each order-inspector may run counts for how many reports it rules at once. A whole number, 1 or more. |
| `depth` | 1; a room and the inspector 2 | How deep they nest: 1, a subagent starts none. v22.2 (K1): the inspector's order-inspector starts three of its own; a `depth = 1` written in `[subagents]` holds for the inspector too, whose order-inspector then does its helpers' work itself. A whole number, 1 or more. |

## `[effort]` (v19.6)

Effort is fixed at a session's start. `<type> = "<level>"` gives an agent type its `effortLevel` (low, medium, high,
xhigh: the settings file takes no max). An `[effort.subagents.<type>]` table gives that type's subagent definitions
their `effort:` front matter (low, medium, high, xhigh, max), by the definition's name. Unset, every level is medium,
the level the kit's models run at by default, so v19.6 changes no behaviour. A level Claude Code does not document is
refused when the file is read. `factory apply settings` writes a changed level. An agent reads `effortLevel` once,
at its session's start (code.claude.com/docs/en/settings, "When edits take effect"); Claude Code watches
`.claude/agents/`, so a definition's new level is used from the next delegation, itself a new subagent session
(code.claude.com/docs/en/sub-agents).

```toml
[effort]
inspector = "high"

[effort.subagents.inspector]
test-inspector = "xhigh"
```

v22.2: the `order-inspector` takes the inspector's own level where no line of its own names one.

## `[ops]` (the `fleet-*` commands)

| Key | Default | ELIOT |
| --- | --- | --- |
| `registry` | `"<tools_dir>/fleet/registry.json"` | `orchestrator/work/fleet-ops/registry.json` today |
| `run_log` | `"<data_dir>/primary/fleet-ops/fleet-ops.log"` | same |
| `system_python` | `"/usr/bin/python3"` | same |
| `conda_envs_dir` | `"~/miniconda3/envs"` | same |
| `installer_path` | `"tools/install_crontab.py"` | same |
| `seal_root` | `"<data_dir>/primary"` | same |
| `managed_settings` | `"/etc/claude-code/managed-settings.json"` | same; generated by `factory apply kit`, the same text for every factory on the machine |
| `dispatch_dir` | `"/usr/local/lib/code-factory"` | default. Root-owned: the dispatcher (`dispatch.py`) and the registry of factories (`factories.json`); every factory on a machine names the same one |
| `seal_bin` | `"/usr/local/sbin/fleet-seal-<slug>"` (M7c; was `fleet-seal`) | `"/usr/local/sbin/fleet-seal"`: ELIOT's file says so at C1. Its name must start with `fleet-seal`, which the managed settings refuse to every agent; one per factory, rendered and installed by `factory apply kit` |
| `push_bin` | `"/usr/local/sbin/fleet-push-<slug>"` | v2.0.0 (part 3, K3): the root-owned push helper, one per factory, put there by `factory push setup`. Its name starts with `fleet-push-`, which the write fence refuses to every agent |
| `sudoers_dir` | `"/etc/sudoers.d"` | v2.0.0 (part 3, K3): where the one line goes that lets the watcher run it |
| `update_window` | `"<tools_dir>/fleet/update-window.json"` | same. The owner's file: no agent writes it |
| `update_window_hours` | 2 | 2 |

`registry.json` (repos, installer pins, unit names) stays a separate per-project file: it is project data
the fleet-ops tests pin by hash, not a setting.

## Not settings

- **Owner's personal values** (sleep window, data paths inside `data/`): never in `factory.toml` or the kit.
- **Test-only environment hooks** (`ELIOT_COLLECTOR_PY`, `ELIOT_MONITOR_TMUX_SOCKET`, `ELIOT_GATE_NOW`, ...):
  renamed to `FACTORY_*` in their milestone, kept as env.
- **Per-run tokens** (the monitor's login token): generated at start, never stored.
