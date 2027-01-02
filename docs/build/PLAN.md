# Plan

Tick a box when its check passes, and log it in PROGRESS. Work top to bottom; within a milestone, any order.
**M is the build of v1. C is the conversion of ELIOT onto it, and doesn't start until the owner says so.**

## M0 · Seed

- [x] `bash seed.sh` dry run; every MISSING row resolved with the owner (the usage gate's path, the mailroom's).
- [x] the owner says go; `bash seed.sh --apply`. **Check:** seed commit exists, both scans clean, `mailroom/` and `monitor/` present with history.

## M1 · Inventory

- [x] `docs/build/INVENTORY.md`: every seeded file, one row each: generic, ELIOT-specific, or dead; what
      becomes a setting; what becomes overlay text. No edits to seeded files in this milestone.
- [x] Draft `factory.toml` schema in `docs/build/factory.toml.md`: every setting the inventory found, with ELIOT's value as the example.

## M2 · Base agents

- [x] `agents/<type>/charter.md` for vault, orchestrator, inspector, trade, specialist, millwright: generic, under 2,000 words each.
- [x] `agents/<type>/settings.template.json` templates (renamed from `settings.json`: the fence refuses that name; the owner, 2026-10-25) with the default models and context windows from the BRIEF.
- [x] `agents/<type>/CLAUDE.md`: one import line. `agents/component/CLAUDE.md` and `agents/trade/crew.md`.
- [x] `docs/build/overlays/<agent>.md` for each ELIOT agent: what ELIOT's overlay must say once the base is generic. For the vault to adopt; you don't edit the vault.
- [x] **Check:** the deny-list finds no ELIOT name, path, host or person under `agents/`.

## M3 · Method and mail

- [x] `method/`: generic How the Factory Works, Failure Modes, Testing, What You May Do Without Asking, naming rules, code style.
- [x] `mail/PROTOCOL.md` generic; letter templates (blocked, done, task, question, issue).
- [x] **Check:** deny-list clean under `method/` and `mail/`; caps pass.

## M4 · Hooks

- [x] Write fence, inbox drain, usage gate and capcheck read their settings from `factory.toml`; behaviour unchanged.
- [x] Tests for each, including: the fence refuses outside a lane and fails closed on bad config; the drain blocks a stop with unread mail; the gate stops at its threshold and treats a missing meter as stopped.
- [x] **Check:** all tests green, real counts in PROGRESS.

## M5 · Commands

- [x] `bin/factory-up`: starts the roster from `factory.toml` in tmux, with the kit's plugin line.
- [x] `bin/fleet-agent-new` and `bin/fleet-agent-retire`: the 13 steps in the BRIEF, dry run by default, read-back after.
- [x] `bin/fleet-apply kit vN` and `kit verify`: root-owned parts, the update window, spawning the millwright; `upgrade.toml` format in `docs/`.
- [x] The four WO-160 commands folded in under `bin/`.
- [x] Tests run against a throwaway factory tree, never against ELIOT.

## M6 · Mailroom and monitor

- [x] ELIOT's paths, hosts and project list become settings; secrets only from the environment.
- [x] Their existing tests still green; no behaviour change.
- [x] Note, don't build: the mailroom poke fix (F4) and Tailscale Serve for the monitor. The owner decides when.

## M7 · Showable

- [x] `examples/toy-factory/`: a `factory.toml` and two tiny repos with invented data; starts from the README alone.
- [x] README rewritten for a stranger; `docs/` field guide and architecture drawing.
- [x] CI: tests, secret scan, deny-list on every pull request. The deny-list carries every sweep pattern:
      shapes in the repository, literal personal values only in a CI secret and an untracked local file.
- [x] History sweep (the owner, 2026-10-25), last before M8: the seed commit and the imported `mailroom/` and
      `monitor/` histories, files and commit messages, for the sleep window, times of day tied to the owner,
      locations, email addresses, people's names and `~`. Each becomes an invented value or a
      setting; history rewritten once, locally. PROGRESS lists replacements by kind, never by value.
      In the same rewrite, the owner's personal author and committer email becomes his GitHub no-reply
      (the repo's `user.email`) on every commit, imported ones included; names unchanged; Claude's and
      GitHub's no-reply addresses stay.
      **Check:** the deny-list finds nothing in any commit.

## M7b · One command (the owner, 2026-10-26)

No change to the vault's structure, the overlays' content, the charters, `method/` or `mail/`.

- [x] `install.sh` puts one `factory` command on PATH (a link to the checkout); the commands become
      `factory init|new|retire|up|down|status|apply kit vN|verify`; the old names stay as aliases until C.
- [x] `factory init` asks seven questions with defaults in brackets, writes `<factory>/factory.toml`, prints
      the plan and asks `Create? [Y/n]`; `--yes` for tests and CI; never overwrites; refuses inside a session.
- [x] The vault, orchestrator and inspector are implicit in the config loader; a table only overrides them;
      a second is a config error; `layout.correspondence` defaults to `mail`.
- [x] `factory new trade|specialist`: `--dir` defaults to here, the name to its basename; both shown and
      confirmed before the dry run.
- [x] Bug: `fleet-agent-new` adds the new stem to `vault.audiences` (a test that failed on the old code first).
- [x] The toy factory and its README: `install.sh` → `factory init --yes` → `factory new trade`; the README
      test still runs every block as written. **Check:** all suites green.

## M7c · Two factories on one machine (the owner, 2026-10-26)

Same rules as M7b: no change to the vault's structure, the overlays' content, the charters, `method/` or `mail/`.

- [x] `launcher.session_prefix`, default `"<slug>-"`: every agent's tmux session and `claude -n` name; read by
      `factory up`/`attach`, the mailroom's poke, the monitor and `factory new`'s poke. Stems and mailboxes unchanged.
- [x] One fence install for every factory: a fixed managed entry, the dispatcher, root-owned in `ops.dispatch_dir`
      beside the registry (root → `factory.toml`, pinned fence). `factory apply kit vN` adds or updates only its own
      entry; refuses a second slug or an overlapping root.
- [x] The dispatcher finds the factory from `CLAUDE_PROJECT_DIR`, longest root first, never the hook's cwd, and runs
      that factory's pinned fence with `--config`. Under no root: through. Under a root, no agent: refused. An
      unreadable registry: refused. The drain and the status line take `--config` from the template.
- [x] Tests: two toy factories on one machine (own HOME, fake sudo, tmux), on different pinned releases; each
      written to fail on the old code first where it could.
- [x] The toy README and `docs/upgrade-toml.md` describe the registry. **Check:** all suites green.

## M7d · Read-only file tools in the mailroom (the owner's change order, 2026-10-27)

- [x] `file_roots` per project in `mailroom.json`; `files_list`, `files_read`, `files_search`, modelled on the vault
      tools; the never-served list answered as missing; `..` refused; links resolved and kept inside their root.
      Tests for each refusal and for a normal read and search. Made in the kit's copy, `mailroom/`.

## M7e · Before the push (claude_code_dev for the owner, 2026-10-27)

- [x] Q3: `git rm`'s operands are deletes the fence judges; a folder's delete judges the protected files inside it.
- [x] Q5: the poke names only the letter's path, in the mailroom and in `factory new`; the live diff for the owner.
- [x] Q3 and Q5 closed in OPEN; CHANGELOG v9 written, with what ELIOT will see at conversion.
- [x] v9 is tagged as the plain kit, no `upgrades/v9.toml` (claude_code_dev's decision, reversible); C1-C3 reworded.
      **Check:** every suite green.

## M8 · Push

- [x] the owner creates the private `code-factory` repository and pushes. Tag `v9`.

## V · v10, draft 3 (claude_code_dev's V10-BRIEF for the owner, 2026-10-28)

Built in a cloud session on a branch; the owner merges and tags. Each milestone's tests are written to fail on v9 first.
Charters come from the design package's Agent cards; every change to one is listed in PROGRESS.

### V1 · Agent types and subagents (CO-24, CO-25)

- [x] `agents/specialist/` removed; `factory new specialist` and `type = "specialist"` fail, pointing at a trade with
      one repository. A trade whose folder is itself a repository gets the import line and that repository's description.
- [x] `agents/trade/crew.md` split into `test-maker.md` (the tagging rule), `implementation.md` (the frozen-files rule),
      `review.md` (read-only tools) and `triage.md` (`model: haiku`); `factory new` and `factory init` write all four.
- [x] The trade settings template allows `Agent(test-maker)`, `Agent(implementation)`, `Agent(review)`, `Agent(triage)`.
- [x] "Component" and "crew" wording in `agents/README.md`, the BRIEF's table and the command docs: a trade's crew is its
      repositories. **Check:** all suites green.

### V2 · Charters (CO-07, CO-13, CO-20, CO-21, CO-26, CO-29)

- [x] The five charters from the Agent cards; `method/how-the-factory-works.md`, `mail/PROTOCOL.md`'s stem table and
      `agents/README.md` in line; the BRIEF's type table.

### V3 · Method and templates (CO-05, CO-14, CO-18, CO-19, CO-22, CO-23)

- [x] `method/spec-system.md` (written first, since V2's vault charter names it).
- [x] `factory init`'s vault skeleton (Conformance/ its own repository); the audience folders (`vault.tiers`,
      `vault.audiences`, `vault.agent_folders`) retired.
- [x] The repository `CLAUDE.md` template's test command, tag convention, `run:: owner`, pending list and spec links.
- [x] The pending list (the owner, 2026-10-29: option A): a repository's not-yet-built requirement IDs live in one
      file beside its tests, never in a test. A kit pytest plugin runs a listed test as strictly expected to fail (one
      that starts passing turns the suite red), and a listed ID with no test is an error. (A `replaces:` field for a
      later task that changes a frozen requirement was added here, taken out at the review and adopted by the owner
      on 2026-10-29: OPEN Q11, closed; built at V8.)

### V4 · Mail (CO-10)

- [x] Letter and run-request filenames carry the task ID; the drain, the mailroom and the poke handle it.

### V5 · The read hook and lanes (CO-08, CO-11, CO-12)

- [x] The read hook (the vault code-blind, its Bash an allowed list: the owner, 2026-10-29; a trade reads only its
      own overlay), installed root-owned like the fence; the inspector's and the vault's lanes; a read suite beside the
      fence suite. Whether the vault keeps scripts: OPEN Q9. `Conformance/` its own repository: Q10, closed.

### V6 · Run requests and the console (CO-09)

- [x] The queue, the format, `factory runs`, `factory run <id>`, `factory deny <id>`.

### V7 · The merge trigger (CO-27)

- [x] `core.hooksPath` on every crew repository, never the vault's (the owner, 2026-10-29: the inspector never reads
      the vault's commits), read back by `factory verify`; a repository with hooks of its own refused; the hook pokes
      the inspector with the repository and the SHA, and the inspector checks the range since the last SHA it saw, so a
      lost poke is caught by the next; the merge check counts only requirements not on the pending list; tests on two
      toy factories.

### V8 · Release

- [x] CHANGELOG v10, `upgrades/v10.toml`, all suites green with real counts, a pull request for the owner.
- [x] The owner's decisions on OPEN Q1, Q10, Q11 and Q12 (2026-10-29), rolled into the same pull request: `replaces:`
      (tests follow the spec) and `an inspection` as the orchestrator's request for a verdict; Q10 and Q12 confirmed
      as built. **Check:** all suites green.

## W · v11, the monitor for draft 3 (claude_code_dev's V11-BRIEF for the owner, 2026-10-29)

Built in a cloud session on a branch; the owner merges and tags. The design is the approved Projects and Roadmap spec
of 10-18, adapted to draft 3; where it and `method/spec-system.md` disagree about data, `spec-system.md` wins.

- [x] W0 · The records the screens read (the owner, 2026-10-30, the three picks): the conformance record a table, one
      row per requirement, with fixed result words; a goal's `started:` and `accomplished:`; a factory upgrade a
      decision note with a `factory:` line. That `factory apply kit vN` sends the vault the line for a new release is
      the build's choice of route, not the owner's (the review of #2).
- [x] W1 · Board source: the collector reads `Board/Goals/`, `Board/Tasks/`, the `state::` lines of `Specs/` and
      `Conformance/` at the vault `factory.toml` gives, the run queue and the owed letters; `/api/board` and
      `/api/roadmap`; a daily count per goal in the history store; malformed notes counted and named, never fatal.
- [x] W2 · Board screen, desktop and phone.
- [x] W3 · Roadmap screen, desktop and phone.
- [x] W4 · Run queue panel, with `visible()` parity tests against `bin/fleetruns.py`.
- [x] W5 · Health (`Decisions/`, `vault.decisions`, the old Decision Log as a fallback; v10's routing) and Mail (task
      chips).
- [x] W6 · Release: CHANGELOG v11, samples, all suites green with real counts, a pull request for the owner. No
      `upgrades/v11.toml` unless agents' files change.

## K · v12, `factory check vault` (claude_code_dev's V12-BRIEF for the owner, 2026-10-31)

One read-only command that checks a vault against `method/spec-system.md`: the inspector runs it to prove a vault
chore, the vault before reporting one, the owner any time. Built in a cloud session on a branch; the owner merges and
tags. The owner's calls in the session (2026-10-31): the read hook lets the vault run `factory check vault` and nothing
else of `factory`, with paths inside the vault; a `holds:` link resolves to a file of that name in the mail folder,
names only, and one in `handled/` is a stale hold.

- [x] K1 · One parser: `bin/vaultnotes.py`, stdlib only, holds the parsing of front matter, links, IDs, goals, tasks,
      `state::` lines and conformance; the collector imports it, its tests unchanged.
- [x] K2 · The checks, one at a time, each with its failing fixture first: layout, spec pages, board notes, decisions
      and questions, links, caps.
- [x] K3 · The command: `factory check vault [path ...] [--json]`, exit 0/1/2, in `factorycli.py`'s usage; the read
      hook lets the vault run it (a new pin), and the vault's charter says to.
- [x] K4 · `check:: vault`: `spec-system.md`, the inspector's charter, the board parser reading it, the monitor showing
      the row like any other.
- [x] K6 · Who moves a vault chore (the owner's call of 2026-11-01, on the review of #3): a `component: vault`
      task is the vault's; it claims it and asks the inspector with `an inspection`; the orchestrator never claims
      one; Health and the Board know it.
- [x] K5 · Release: CHANGELOG v12, all suites green with real counts, a pull request for the owner.

## v13 · The run console you drive with the arrow keys (claude_code_dev's V13-BRIEF for the owner, 2026-11-01)

Built in a cloud session on a branch; the owner merges and tags. The brief's milestones keep their numbers; commits are
named `v13 K<n>`. No agent's files change.

- [x] One way to run a request: `run_body` split into `entries`, `preview_lines`, `execute` and `deny`, which the plain
      commands and the console both call; `test_fleetruns.py` unchanged and green.
- [x] K1 · `factory runs` opens the console on a terminal; `--list`, or no terminal, prints the list.
- [x] K2 · The preview and the choice: Back, Run, Deny; focus on Back; a second confirmation for root, another user
      or sudo; what runs is what was shown.
- [x] K3 · Short ids for `factory run` and `factory deny`; row numbers in `runs --list`, never accepted as ids.
- [x] K4 · Tests: the state machine without a terminal, two pty tests of the real console.
- [x] K5 · Docs: `bin/README.md`, the usage text, the CHANGELOG's v13 entry; a pull request.

## v14 · The owner designs, the factory builds (claude_code_dev's V14-BRIEF for the owner, 2026-11-02)

Built in a cloud session on a branch; the owner merges and tags. The brief's milestones keep their numbers; commits are
named `v14 K<n>`. Agents' files change (the millwright's settings), so there is an `upgrades/v14.toml`.

- [x] K1 · `method/foundations.md`: the eight rules no change may break, the millwright's yardstick.
- [x] K3 · `method/working-with-the-owner.md` and the charters citing it; `factory check vault --ready <goal>`; the
      fence's gate on opening a goal; the vault's one letter a day; the drain's nudge toward the vault.
- [x] K2 · The millwright keeps the rules current: `a rules edit`, the `issues` mailbox, a standing session, the
      fence's lane for repositories' `CLAUDE.md` below the import, the harness proof.
- [x] K4 · Setup in two batches per goal: the `setup::` block, `batch:`, the console runs a batch, the reinstall
      check, the `$?` refusal.
- [x] K5 · Settings follow `factory.toml`: `factory verify` reports the drift, `factory apply settings` brings it in.
- [x] K6 · Catching up across several releases.
- [x] Release: the CHANGELOG's v14 entry, `upgrades/v14.toml`, a pull request.

## v14.2 · Point releases, and two monitor fixes (claude_code_dev's V14.2-BRIEF, 2026-11-02)

From `main` after v14 was merged and tagged, on the session's branch; the owner merges and tags. No agent's behaviour
changes and no charter changes, so there is no `upgrades/v14.2.toml`.

- [x] K1 · Point releases: a release is `vN` or `vN.M`, ordered by part, everywhere a release is read or compared.
- [x] K2 · The Roadmap labels phases (`phase:` on a goal); History's This week runs reset to reset.
- [x] Release: the CHANGELOG's v14.2 entry, a pull request.

## v15 · Token efficiency (claude_code_dev's V15-BRIEF, 2026-11-02)

From `main` after v14 and v14.2 were merged; the owner merges and tags. No agent's behaviour and no charter changes;
the plugin is loaded from the kit, so there is no `upgrades/v15.toml` (agents restart to load protocol v1.4).

- [x] K1 · Weighted tokens: protocol v1.4 sends cache reads and writes apart; weights applied when a figure is
      computed; the fit to the weekly meter, with r² and readings; the residual outside the fleet.
- [x] K2 · Activities: the plugin maps each call to one category (`tool.activity`); tokens go to the call before them.
- [x] K3 · Tokens per requirement proven, and per task done; subagents by type.
- [x] K4 · Mistakes and rework, from the records the factory already keeps.
- [x] K5 · The Efficiency screen and `GET /api/efficiency`.
- [x] K6 · `agents.<stem>.subagent_models` and `factory trial`.
- [x] K7 · What a phase will cost, on the Roadmap.
- [x] K8 · Base measures: the ledger, `base_days`, the exports, retention settings, backfill.
- [x] K9 · A timeline: phases and releases on History and Efficiency; 4 weeks and All.
- [x] Release: the CHANGELOG's v15 entry, a pull request.

## v15.1 · The Efficiency source survives a real board (claude_code_dev's V15.1-BRIEF, 2026-11-05)

From `main` at `v15`; a fix release, no new behaviour, no `upgrades/v15.1.toml`; restart the monitor's collector.

- [x] Spans sorted by a key that cannot fail; an unknown start dropped and counted; the other sorts read for the same.
- [x] The board and the Efficiency source polled apart, each failure logged under its own name.
- [x] Health names a part that keeps failing, since when and its type.
- [x] A test from a board shaped like the real one, red first on v15.
- [x] Release: the CHANGELOG's v15.1 entry, a pull request.

## v15.2 · A vault you can browse, and the first v15 night's faults (claude_code_dev's V15.2-BRIEF, 2026-11-05)

From `main` after v15.1 is merged; the owner merges and tags. The vault's, the inspector's and the millwright's
charters change; no agent's settings do, so there is no `upgrades/v15.2.toml`.

- [x] K1 · `method/vault-layout.md`, cited by the vault's and the inspector's charters and `spec-system.md`.
- [x] K2 · Every reader follows the grouped layout and the flat one: the vault check, the monitor, the fences, the
      histories through a `git mv`.
- [x] K3 · The millwright commits its rules edit in one form, which the fence allows.
- [x] K4 · Handled works from the dashboard; `monitor.handled`.
- [x] K5 · A letter's header block: the Mail screen, Health, the drain, the install report's template.
- [x] K6 · The millwright may file a run request, `batch: fix`, naming its `issues` letter.
- [x] Release: the CHANGELOG's v15.2 entry, a pull request.

## v15.3 · The dashboard shows the release installed, from the install itself (claude_code_dev's V15.3-BRIEF, 2026-11-05)

From `main` after v15.2 is merged; the owner merges and tags. No agent's files change, so no `upgrades/v15.3.toml`.

- [x] K1 · `<tools_dir>/fleet/installs.jsonl`, appended after a read-back passes; backfill; `factory status`.
- [x] K2 · Every screen takes the version from it; decision notes as descriptions only; a note for a release not
      installed listed on Health.
- [x] K3 · Tests, red first.
- [x] Release: the CHANGELOG's v15.3 entry, a pull request.

## v15.4 · Who writes to whom, by version; and the agents' context window applies (claude_code_dev's V15.4-BRIEF, 2026-11-05)

From `main` after v15.3 is merged; the owner merges and tags. Every agent's settings change: `upgrades/v15.4.toml`.

- [x] K1 · `GET /api/routes?period=<release>|current`, from the letters' names and the record of installs.
- [x] K2 · The Routes panel on the Mail screen.
- [x] K3 · `{{context}}` renders as an integer; `factory.toml` refuses a context out of range; `factory verify` reads it back;
      the manifest and its walk.
- [x] K4 · Tests, red first.
- [x] Release: the CHANGELOG's v15.4 entry, a pull request.

## v16 · The whole version a factory on v15 installs, carrying v15.1 to v15.4 (claude_code_dev's V16-BRIEF, 2026-11-06)

From `main` after v15.4 is merged (`672f242`); the owner installs it on 2026-11-07. No `upgrades/v16.toml`.

- [x] K1 · An older installer hands the run to the target release's own, exported from its tag.
- [x] K2 · The catch-up ELIOT runs, as a test.
- [x] K3 · The CHANGELOG's v16 entry: what it carries, the defaults, one upgrade list.

## v16.1 · The waiting graph you can read, and token bars that show how much (claude_code_dev's V16.1-BRIEF, 2026-11-07)

From `main` after v16 is merged (`cfce800`). No agent's files change: no manifest.

- [x] K1 · The waiting graph, spaced; old letters behind a toggle; the millwright by its mailbox.
- [x] K2 · Where the tokens went: bar heights in tokens, a y axis, a line in words, a legend of what is present.
- [x] Release: the CHANGELOG's v16.1 entry, screenshots, a pull request.

## v16.2 · The vault check catches the readiness review's mechanical items before the review (claude_code_dev's V16.2-BRIEF, 2026-11-07)

Built ahead on v16.1's head (`256a9b4`) while v16.1 waited; moved onto `main` after v16.1 was merged (`912e39a`). No manifest.

- [x] K1 · `decision.by` and the marked default (`by: vault`, `by_default: true`); the template; the fence's
      `DECISION_BY`; Health counts defaulted notes.
- [x] K2 · `--ready` reads every section the readiness review lists, not only what tasks build.
- [x] K3 · `interface.contract`, `section.question`, `section.contracts` in the everyday check.
- [x] K4 · `factory check citations`; the inspector runs it; Health shows the count.
- [x] Release: which cause explained "reported clean" (cause 2), the CHANGELOG's v16.2 entry, Q20 parked, a pull
      request.

## v16.3 · The run console you can look at, and invalid requests that deny themselves (claude_code_dev's V16.3-BRIEF, 2026-11-07)

Built ahead, stacked on v16.2's local branch (the owner's call, 11-07: build ahead, one pull request at a time); moved
onto `main` after v16.2 was merged (`14e9c53`). No manifest.

- [x] K1 · Every invalid case's fix; the fence refuses an invalid request filed by the Write tool; the console and
      `factory runs --list` deny one with its fix (`runs.auto_deny_invalid`, on); never a valid request.
- [x] K2 · `factory runs` in colour: lines as spans with roles, the palette at 256 and 8 colours, today's look with none.
- [x] Release: the trades' charter line, the CHANGELOG's v16.3 entry, screenshots.

## v16.4 · The monitor on the owner's phone, at a fixed private address, remembered per device (claude_code_dev's V16.4-BRIEF, 2026-11-07)

Built ahead, stacked on v16.3's local branch; moved onto `main` after v16.3 was merged (`19d9201`). No manifest. Closes Q6.

- [x] `monitor.public_host`: the host, its origin, Secure through it only; unset, as before.
- [x] Remembered devices with a lifetime each (`monitor.device_days`), the devices file, the fences.
- [x] Pairing codes and the login limit; the login form; Health's devices; `factory monitor devices`.
- [x] The printed `tailscale serve` line; README's "On your phone"; the CHANGELOG's v16.4 entry; screenshots.

## v16.5 · Every run request has a number (claude_code_dev's V16.5-BRIEF, 2026-11-08)

Built ahead, stacked on v16.4's local branch; moved onto `main` after v16.4 was merged (`08e303a`). No manifest.

- [x] K1 · `R-<n>` at first sight, never reused; run-numbers.jsonl under flock; the backfill; `refiles:`.
- [x] K2 · Numbers in the console, the commands (`run`, `deny`, `runs show`, `runs list`), letters, the monitor, the protocol.
- [x] Release: the fence's guard, the CHANGELOG's v16.5 entry, a screenshot.

## v16.6 · Progress words that agree, and lanes that say what each agent is on (claude_code_dev's V16.6-BRIEF, 2026-11-09)

Built ahead, stacked on v16.5's local branch; moved onto `main` after v16.5 was merged (`355721c`). No manifest.

- [x] K1 · One snapshot for the Board and the Roadmap, both redrawn on its event; "stuck" said one way (the summary's
      two kinds, the bar's red segment, the key); no rate, no estimate.
- [x] K2 · Each lane's line: its task, work order and stage, or its letter, its run request or idle; the activity now.
- [x] Release: the CHANGELOG's v16.6 entry, screenshots of the Board, the Roadmap and the Lanes.

## v16.7 · Smaller windows for the trades, a ledger that counts every call, a fresh session per task (claude_code_dev's V16.7-BRIEF, 2026-11-09)

Built ahead, stacked on v16.6's local branch; moved onto `main` after v16.6 was merged (`d5cabf1`). Carries upgrades/v16.7.toml.

- [x] K1 · Trades default to a 150k window (core agents 400k); upgrades/v16.7.toml; verify folds a window's settings
      files into their records.
- [x] K2 · `w` on every ledger row (estimated, then fitted); a request with no usage counted apart; Health's line.
- [x] K3 · `factory fresh`: an idle trade over its threshold writes its handoff note and restarts fresh.
- [x] Release: the CHANGELOG's v16.7 entry.

## v16.8 · Work never sits unread (claude_code_dev's V16.8-BRIEF, 2026-11-13)

Built ahead, stacked on v16.7's local branch; moved onto `main` after v16.7 was merged (`93f7be6`). Answers the `issues` letter of
11-07 on the pending list (K3).

- [x] K1 · `factory watch`'s mail pass and open-task pass; a letter stuck after three pokes on Health and in the
      digest; the Stop hook raises a letter again after `drain.resurface_minutes`.
- [x] K2 · A letter's first read recorded by the read hook; the monitor tells unread from read.
- [x] K3 · Pending is per test: an adoption order commits.
- [x] K4 · `issues` on Health, in the digest, and in the millwright's morning.
- [x] K5 · "Passes when" per new test; the inspector refuses tests that cannot all pass.
- [x] K6 · A run request can be withdrawn by its requester.
- [x] K7 · A time on every letter's `Date:` line.
- [x] Release: the CHANGELOG's v16.8 entry.

## v17 · The release ELIOT installs, carrying v16.1 to v16.8 (claude_code_dev's V17-BRIEF, 2026-11-14)

On `main` at `6e7e45c` (after v16.8). No feature: one upgrading list, a test of the catch-up, the loose ends joined.

- [x] K1 · The catch-up from v16, as a test; each change already in place said per agent; a leftover `<prefix>fresh`
      stopped by `factory up`.
- [x] K2 · Loose ends across the eight releases.
- [x] K3 · The CHANGELOG's v17 entry.

## v17.1 · Count the design gaps a build finds, hunt them before the phase opens, keep inboxes filed, reply from the dashboard (claude_code_dev's V17.1-BRIEF, 2026-11-15)

On `main` at `29d40c8` (after v17). Every agent type's charter changes: `upgrades/v17.1.toml`, by type.

- [x] K1 · A build's gap is a question note with `found:` and `kind:`; the checks; `## Misses` built from the notes;
      the counts (base measures, the Roadmap's goal card, Efficiency by phase).
- [x] K2 · `method/gap-hunt.md`; the review's `## Gap hunt`; the vault's charter cites it.
- [x] K3 · The tests of K1 and K2 (with them).
- [x] K4 · Inboxes that empty themselves: the filing rule, the closed-task test, the hook, `factory mail sweep`,
      Health's counts.
- [x] K5 · Reply from the dashboard.
- [x] Release: the CHANGELOG's v17.1 entry and `upgrades/v17.1.toml`.

## v17.2 · The Efficiency screen by activity, a table per release, and a Design screen (claude_code_dev's V17.2-BRIEF, 2026-11-15)

Stacked on v17.1 (#22) until it merges. Monitor only: no agent's files change, so no `upgrades/` file.

- [x] K1 · Lines by activity (stacked | lines), the legend's toggle and isolate, the day's hover, the drill-down by
      agent with its URL.
- [x] K2 · "By release": one row per install, by the record's timestamp; sortable, per agent, a column picker, CSV.
- [x] K3 · The Design screen.
- [x] Release: the CHANGELOG's v17.2 entry.

## v17.3 · A watcher that doesn't flood, notices, issues that close, old names, the verdict line (claude_code_dev's V17.3-BRIEF, 2026-11-15)

Stacked on v17.2 until it merges. The millwright's and the inspector's charters change: `upgrades/v17.3.toml`.

- [x] K1 · The watcher pokes about unread mail only, reports once a pass, from `factory`; a first run replays nothing.
- [x] K2 · A notice owes no reply: one function, the base measures' kinds, the stem cap.
- [x] K3 · `issues` closes: `closes` in a release, the millwright's reply and filing, Health's line.
- [x] K4 · A letter to an old name: refused at the fence and the mailroom, found by `factory check`, moved by the sweep.
- [x] K5 · The inspector's verdict line (closes OPEN Q17).
- [x] A1-A4 · The watch addendum (2026-11-16): its own letters never mail and a ceiling; a silent agent and the fleet
      alarm; no lane is not busy; the log kept small.
- [x] Release: the CHANGELOG's v17.3 entry and `upgrades/v17.3.toml`.

## v17.4 · The millwright's rules are the kit's to write, it wakes for its mail, and issues has a middle state (claude_code_dev's V17.4-BRIEF, 2026-11-15)

Stacked on v17.3 until it merges. The millwright's and the vault's charters change: `upgrades/v17.4.toml`.

- [x] First: the review of v17.2's four display items (lines scale, today dashed, two axes, no catch rate before a goal opens).
- [x] K1 · The kit's block on every page, the millwright's page the kit's whole, `ROOT_BLOCK`, verify's and check's findings.
- [x] K2 · The millwright wakes: the drain (already true, tested), the morning pass, idle by its session's last output.
- [x] K3 · `issues/waiting/`: the fence's `ISSUES_WAITING`, `closes` in both, the morning summary, Health's line.
- [x] K4 · One contact, by letter; rules edits counted a day and listed on Health.
- [x] K5 · The read hook's three refusals for the millwright (the owner's call, on by default), one never-served list.
- [x] Release: the CHANGELOG's v17.4 entry and `upgrades/v17.4.toml`.

## v17.5 · The orchestrator writes no other agent's settings, page or rules, and the waiting panel becomes a mail graph (claude_code_dev's V17.5-BRIEF, 2026-11-15)

From main after v17.4 merged. The orchestrator's charter changes: `upgrades/v17.5.toml`.

- [x] First: the review of #25's six items (a question answered, a page deleted, the pages' letter, the millwright's sign of life, the search refusal, the drill-down's dash).
- [x] K1 · The fence: no exception for the orchestrator; a refusal says where the change goes.
- [x] K2 · The orchestrator's charter, the method page and factory.toml.md say where a change goes.
- [x] K3 · Mail between agents: `mail_edges`, the graph (settle, drift, drag, the dot, the red rule), the strip, the list.
- [x] Release: the CHANGELOG's v17.5 entry and `upgrades/v17.5.toml`.

## v17.6 · Named subagents on the right models, the first two skills, and four open faults (claude_code_dev's V17.6-BRIEF, 2026-11-16)

From main after v17.5 merged. The vault's, the trade's and the inspector's files and settings change: `upgrades/v17.6.toml`.

- [x] First: the review of #26's five items (the narrow list row, the owner's settings, a question answered, the sample links, the count's place).
- [x] K1 · The vault's two readers (`reader`, `second-reader`); it denies a fork and every built-in by name; its subagent model's ceiling.
- [x] K2 · The scout, for the trade and the inspector; subagents by type; the fence refuses a read-only subagent's writes.
- [x] K3 · Skills: `gap-hunt` and `tests-stage`, rendered from their method pages, installed, verified, fenced.
- [x] K4 · An owner step in `setup::`, `waits_for: setup:<id>`, and the requirement waiting on the owner.
- [x] K5 · A letter to `issues` pokes the millwright.
- [x] K6 · The ledger names the task the work was for.
- [x] Release: the CHANGELOG's v17.6 entry and `upgrades/v17.6.toml`.

## v17.7 · A table on a spec page reaches a repository as a generated file (claude_code_dev's V17.7-BRIEF, 2026-11-19)

Stacked on v17.6 (to go up after it merges). Four charters change: `upgrades/v17.7.toml`.

- [x] K1 · The `generates::` mark, a task's `tables:`, the vault check's failures, `method/generated-files.md`.
- [x] K2 · `factory table make`: the orchestrator's one way to make the file, into an unsent package.
- [x] K3 · The order carries it: the work order's Generated files line.
- [x] K4 · `factory table install`, the kit's record, the fence's GENERATED rule (the scanner's new pin); OPEN Q22, Q23.
- [x] K5 · `factory table check` and the inspector's step.
- [x] K6 · A changed table means a new task (`spec.stale`).
- [x] K7 · The whole channel on the toy factory.
- [x] Release: the CHANGELOG's v17.7 entry and `upgrades/v17.7.toml`.

## v17.8 · The long-lived agents carry less context, and the meter counts them (claude_code_dev's V17.8 brief, 2026-11-20)

K1 item 1 (the meter's cap) went in v17.7, on its branch, for that install. The rest is stacked on v17.7 (to go up
after it merges). Every charter but the millwright's changes, and two windows and four hooks in settings:
`upgrades/v17.8.toml`.

- [x] K1 · The meter counts every session: the cap (in v17.7); `dropped`; "not counted" on Health; "undercounted" on
      Efficiency; nothing backfilled.
- [x] K2 · The vault, the orchestrator and the inspector start fresh between jobs: by type, `method/handoff.md`, the
      note's cap in the line, `.factory/` never listed or served, three cancelled restarts on Health.
- [x] K3 · The orchestrator and the inspector at 200,000; a PreCompact hook says what each type keeps.
- [x] K4 · A letter that asks nothing is not poked; notices in one batch poke.
- [x] Release: the CHANGELOG's v17.8 entry and `upgrades/v17.8.toml`.

## v17.9 · The dashboard counts compactions and idle wake-ups, and a run request can replace a waiting one (claude_code_dev's V17.9 brief, 2026-11-20)

Stacked on v17.8 (to go up after it merges). `upgrades/v17.9.toml`: every type's PostCompact hook, three charters.

- [x] K1 · Every compaction is counted and marked (idle, between jobs, mid-job); Health and Efficiency.
- [x] K2 · Idle compaction is a setting the kit knows; Health's row.
- [x] K3 · Wake-ups that did nothing (`did`), their cost; the release table's share; the daily CSV.
- [x] K4 · Tokens per task done, by day.
- [x] K5 · `refiles:` replaces a waiting request.
- [x] K6 · The withdrawn folder exists.
- [x] K7 · A verdict's letter asks for its next step.
- [x] K8 · The fence names the sender's waiting requests.
- [x] Release: the CHANGELOG's v17.9 entry, `upgrades/v17.9.toml`; OPEN Q25 (closes).

## v17.10 · Run requests that must run in order say so, and the owner runs the sequence in one go (claude_code_dev's V17.10 brief, 2026-11-21)

Stacked on v17.9 (to go up after it merges). `upgrades/v17.10.toml`: three charters.

- [x] K1 · `after:` names what a request runs after: checked as written and by the console; replacements followed.
- [x] K2 · Nothing runs before what it is after: held, refused by name; Deny and Back only.
- [x] K3 · A sequence is run in one go; batches in dependency order; `factory run --chain` and `--batch`.
- [x] K4 · The agents that waited are told, once per held request per failure.
- [x] K5 · The charters' and the template's sentence; the fence's note names `after:`.
- [x] K6 · The dashboard marks a held request and counts it apart.
- [x] Release: the CHANGELOG's v17.10 entry, `upgrades/v17.10.toml`.

## v17.11 · The dashboard reads top to bottom again (claude_code_dev's V17.11 brief, 2026-11-21)

Stacked on v17.10. The monitor only: no `upgrades/v17.11.toml`. First commits: #31's follow-ups.

- [x] K1 · Health: a summary on top, the long list last.
- [x] K2 · An outlier does not set a chart's scale (`scale-logic.js`), with a full-scale switch.
- [x] K3 · A long list folds at 8, grouped by everything but the date.
- [x] K4 · Run requests (and, Q26, the frozen folder) are not letters; each row names its header.
- [x] K5 · The Devices panel and `factory-monitor.sh` say how to open it on a phone.
- [x] K6 · The usage chart's readout in a strip of its own.
- [x] K7 · The Board's run requests in one line each; batches and sequences one row; handled at the foot.
- [x] K8 · The sample shows all of it; screenshots at 1440 and 390 px.
- [x] Release: the CHANGELOG's v17.11 entry.

## v18 · The release the first factory installs, carrying v17.1 to v17.11 (claude_code_dev's V18 brief, 2026-11-21)

From `main` after v17.11 merged. No feature; no `upgrades/v18.toml`. First commits: #32's follow-ups.

- [x] K1 · The catch-up v17 -> v18 as a test: the walk, the window, the vault's letters, the pages, verify, the
      watcher's first two passes, the sweeps, the millwright's wake, the meter past 10^8, the monitor on the shape.
- [x] K2 · Loose ends: one loop, one order; the settings documented; the caps; Health's signal order; `closes`; the
      commands in the usage text and the README.
- [x] K3 · The CHANGELOG's v18 entry, with one upgrading list.

## v18.1 · An install the millwright can finish, and the owner never fixes by hand (claude_code_dev's V18.1 brief, 2026-11-22)

From `main` at the v18 tag. `upgrades/v18.1.toml`: the millwright's charter.

- [x] K1 · The fence passes a window's change to a crew repository's `CLAUDE.md` (the millwright, Write or Edit).
- [x] K2 · One reading of an import line: the same real file passes however spelled.
- [x] K3 · An install's settings are the kit's to write; an edit toward `factory.toml` is no hand edit.
- [x] K4 · A failed verify leaves the window open, names each fixer; `factory window check`, the millwright's read-back.
- [x] K5 · The rehearsal has what the first factory had, red on v18 for each of the three causes.
- [x] Release: the CHANGELOG's v18.1 entry (v18's upgrading list corrected), `upgrades/v18.1.toml`, `docs/upgrade-toml.md`.

## v18.2 · The kit holds the stages and the board's task states (claude_code_dev's V18.2 brief, 2026-11-23)

Stacked on v18.1 until it merges.

- [x] K1 · The work-order record: numbers the kit issues, the stages, `factory order` (the orchestrator's), `factory floor move` (the owner's).
- [x] K2 · A pass that moves the stages on typed letters, failing closed before code is released.
- [x] K3 · The kit sets a task's state, orders, holds and log, and commits the note alone; the fence refuses the vault those parts.
- [x] K4 · Stalls and the Board: one poke per window, the stuck line, orders on the Board, Health's daily counts.
- [x] K5 · Charters and method within their caps.
- [x] K6 · A running factory: in-flight orders placed at install.
- [x] K7–K8 · The orchestrator runs per task; `standing = true`.
- [x] Release: the CHANGELOG's v18.2 entry, `upgrades/v18.2.toml`, `factory.toml.md`.

## v18.3 · The vault decides; disposable workers do the reading, writing and filing (claude_code_dev's V18.3 brief, 2026-11-22)

From `main` after v18.2 merged (#35). Subagent facts from Claude Code's documentation, never memory.

- [x] K1 · Two workers shipped with the vault's type: the scribe (Sonnet) and the mail clerk (Haiku), models from the factory's settings.
- [x] K2 · The fence gives each worker its own lane; any other subagent of the vault none; a trade's unchanged.
- [x] K3 · The vault's charter keeps the words and hands over the rest; `method/vault-workers.md`.
- [x] K4 · The vault's numbers on Efficiency, from events the plugin already sends.
- [x] Release: the CHANGELOG's v18.3 entry, `upgrades/v18.3.toml`, `factory.toml.md`.

## v18.4 · Fewer trips to the owner, and more done in each one (claude_code_dev's V18.4 brief, 2026-11-23, and its addendum, 2026-11-25)

Built locally while SlyChung/code-factory#36 was reviewed; rebased onto `main` after it merged, behind the review of #36's follow-ups.

- [x] K1 · Standing approvals, from the owner's own approvals (the addendum's A1-A3: candidates from history, a cap per template, a standing run shows nothing its hooks refuse).
- [x] K2 · A rerun window for one exact command.
- [x] K3 · A preflight when a request is filed, and a run environment that is written down.
- [x] K4 · The first of a kind runs alone.
- [x] K5 · Operations are planned when a goal opens.
- [x] K6 · "I'm here".
- [x] K7 · A poke button.
- [x] K8 · What the dashboard may write.
- [x] K9 · The console leads with what unblocks the most.
- [x] K10 · A notice when the queue needs him.
- [x] K11 · The numbers that say whether it worked (with the addendum's A4).
- [x] Release: the CHANGELOG's v18.4 entry, `upgrades/v18.4.toml`, `factory.toml.md`.

## v18.6 · Ready to be read by strangers (claude_code_dev's V18.6 brief, 2026-11-26)

From `main` after v18.3, on its own branch (`claude/v18.6-public`), the owner's call: v18.4 and v18.5 are not merged.
History is not rewritten; a finding only in history is listed for the owner.

- [x] K1 · `LICENSE`, MIT, 2026, SlyChung; the README names it.
- [x] K2 · The README true of `main` and read cold, under 1,200 words, one picture; links and commands held by tests.
- [x] K3 · `docs/build/README.md`: what the build record is.
- [x] K4 · The sweep of what becomes public, reported in the pull request; the loopback defaults and no default credential held by tests.
- [x] K5 · `SECURITY.md`, `CONTRIBUTING.md`; CI from a fork passes without the secret; `CLAUDE.md` true for a visitor.
- [x] Release: the CHANGELOG's v18.6 entry; no `upgrades/v18.6.toml`.

## C · Conversion (after the owner says go; F5's one-line imports must be finished; runs on v11)

- [ ] C1: ELIOT's `factory.toml` (beside this folder), written for v10 (its trunk, dragoman and sandman as
      `type = "trade"`; no `vault.tiers`, `audiences` or `agent_folders`; `branch` for a trade off `main`), and the
      overlay texts handed to the owner for the vault. And a proposal to the owner: how ELIOT's own conversion change
      list (its agents' import lines, its specialists' settings) reaches an update window, beside `upgrades/v10.toml`,
      when no ELIOT name may enter the kit.
- [ ] C2: `factory apply kit v10` is planned against ELIOT (registry, pinned hooks with the read hook, dispatcher,
      managed settings, seal, the merge trigger on every crew repository, refused where a repository has hooks of its
      own) and both change lists are checked path by path; rollback written and tried on a copy.
- [ ] C3: The owner stops the fleet, runs `factory apply kit v10`, and opens the window for the change lists the way
      C1 settles; you apply them inside the window; `factory verify` reads them back. The vault's own move into the
      new layout is not here: it is the vault's chores on the board (CO-28).
- [ ] C4: read back as on 10-10: the fence refuses outside every lane, the drain and gate work, every import resolves, the mailroom and monitor run from the kit.
- [ ] C5: fleet restarted; rewrite `CLAUDE.md` down to the steady-state millwright charter.

## v18.5 · A question no longer stops a task, quiet failures get loud, and carried work is the kit's (claude_code_dev's V18.5 brief, 2026-11-25, and its addendum: a held order never idles its trade)

Built locally, stacked on v18.4, while SlyChung/code-factory#37 is reviewed; pushed once it merges. The brief's first commit (the third review of #35's follow-up) is already in `main` (v18.3's first commit), so it has none.

- [x] K1 · A reversible gap proceeds on its default (`questions.provisional`).
- [x] K2 · The record of defaults against rulings.
- [x] K3 · A proof says what proves it (`expect:`).
- [x] K4 · A refused or waiting session is on Health at once.
- [x] K5 · The owner's Mail page folds a flood.
- [x] K6 · `carried forward::` is read by the kit.
- [x] K7 · A task's time, by what it waited on.
- [x] K8 · A rule for every producer names the producers.
- [x] K9 · The record says which order is held, and on whom.
- [x] K10 · The trade is handed its next free order.
- [x] K11 · What the trade's page says (Park it and move on).
- [x] K12 · The number that says whether it worked: a trade idle with a free order (adds to K7).
- [x] Release: the CHANGELOG's v18.5 entry, `upgrades/v18.5.toml`, `factory.toml.md` `[questions]`.

## v18.7 · The factory's MCP server (claude_code_dev's V18.7 brief, 2026-11-26)

Built from `main` after v18.5 merged (K4 uses its provisional decisions and its task timeline); the first build, kept
local while it waited, was lost with its container and rebuilt, pushed step by step. Reopens M6 (`OPEN.md`, Closed:
superseded).

- [x] K1 · Its name (`factory_mcp/`, `[mcp]`, the old names read with a line), and the factory runs it (`factory up`,
  `down`, `status`, `verify`), one copy of each rule, a record of calls, the Health line.
- [x] K2 · `factory mailbox new`.
- [x] K3 · The factory's figures as nine small tools, from the collector's figures file; paging on the list and search tools.
- [x] K3.2 · `series`: every figure by the hour, day or week over a named period, as columns (the review of #40).
- [x] K4 · Tools for a design session: `goal`, `plan`, `questions`, `rule`, `propose`; the ruling form.
- [x] K5 · The file tools stay, and are counted.
- [x] Release: the CHANGELOG's v18.7 entry, `upgrades/v18.7.toml`, `factory.toml.md` `[mcp]`, the pages renamed.

## v19 · The release the first factory installs, carrying v18.1 to v18.7 (claude_code_dev's V19 brief, 2026-11-28)

Started from `main` after v18.7 merged (N = 7). No feature: a test of the catch-up, the loose ends, one upgrading list.

- [x] K1a · The catch-up as a reusable test (`bin/tests/catchup.py`): the toy v18 factory, the walk, the merged window,
  the install's settings, the vault's letters, verify's line (items 1 to 4, 18).
- [x] K1b · Work in flight after the install: placing, the orchestrator, the goals, holds, provisional decisions,
  standing approvals, the permission record, a script's letters (items 5 to 13).
- [x] K1c · The MCP server in the owner's order, the watcher's first two passes, the monitor on this shape (14 to 17).
- [x] K2 · Loose ends across the point releases.
- [x] K3 · The CHANGELOG's v19 entry; every suite as kit; the pull request.

## v19.1 · The board is one record, changed only by board commands, with a ranked job list for every agent (claude_code_dev's V19.1 brief, 2026-11-28)

From `main` at v19, the first of five briefs that end in v20 (`PLAN-v20-series.md`). No agent's loop changes: the kit
keeps the record from what it reads today. The owner's calls (2026-11-29): the record keeps each task's and goal's
state beside the worked-out one (A), compared only for a task with orders, shown on Health as a count that opens.

- [x] K1 · One record (`bin/board.py`, `Board/record/`): one file an item, a schema version, atomic writes, one commit a change.
- [x] K2 · An order's status from its links; loops refused; the roll-up; the owner's list.
- [x] K3 · `factory board` and `[board.may]`; the fence's `BOARD`; the kit keeps the record from the floor.
- [x] K4 · A ranked job list for every agent.
- [x] K5 · The notes rendered from the record; never read back.
- [x] K6 · The conversion in `factory apply kit`, with the factory down; the round trip proved.
- [x] K7 · Every reader reads the record; Health's board lines.
- [x] Release: the CHANGELOG's v19.1 entry, `upgrades/v19.1.toml`, `[board]`, `method/board.md`, every suite as kit,
  the pull request.
- [x] The owner's second review of #43: eight findings, each red first (2026-12-03).

## v19.0 · Agents run their own commands in their own sessions (found building v19.1, 2026-11-29)

From `main` at v19, in its own pull request (the owner's call): `factory order` and `factory window check` ran only
from the owner's shell, so no agent could run them. The owner merges and tags `v19.0`.

- [x] The two commands let a session through; the fence keeps their agent types; every other command refuses one.
- [x] The install of `v19.0` proved from v18 on the first factory's shape, and from v19.
- [x] The CHANGELOG's v19.0 entry; every suite as kit; the pull request.
## v19.2 · One loop for every agent that works orders (claude_code_dev's V19.2 brief, 2026-11-29)

From v19.1's branch (its pull request first), the second of five briefs that end in v20. The owner's three questions
(the run form, a question to a non-vault agent, the orchestrator's list) are built at their defaults, each named in
the CHANGELOG.

- [x] K1 · The loop: a job list, one order a session, the kit clears the session at each ending; the Stop hook's endings.
- [x] K2 · The forms, each one board command with named fields, each a skill; the run form writes the queue file.
- [x] K3 · Held, stuck and told: freed on the pass after the last link resolves; told in one line, never a letter.
- [x] K4 · Tests and code are two orders; the order's text; the stages go in a converted vault.
- [x] K5 · The inspector rules on the board; the verdict wait.
- [x] K6 · Clean starts: no handoff note; `[fresh]` and `[idle_compaction]` ignored for list types; fork mode off.
- [x] K7 · Mail without status: the twelve templates retired; `STATUS_LETTER`; mail orders; no mail hold in an order.
- [x] K8 · The worked-out state takes over; Health's disagreement count goes.
- [x] K9 · The millwright's issues, the vault's questions, chores and built marks, the orchestrator's own list.
- [x] Release: the CHANGELOG's v19.2 entry, `upgrades/v19.2.toml`, `[board]` and `[fresh]` in factory.toml.md, the
  charters, the protocol and the method pages, every suite as kit, the pull request.
- [x] The review of #44 (items 1-4) and the addendum as the review stated it (A1, A3, A4).
- [x] The owner's second review of #44: F1 to F12, A1 as `board.denials_before_stuck`, A7.
- [x] The addendum on order cost and the ledger (2026-12-03): A5 each order's cost, A6 the ledger per session, A7 a
  clear judged on the new session, A8 `factory ledger repair` and the marked rows left out of every figure.
- [x] v19.1's second review of #43 merged in; the held order freed by the loop only, v19.2's forms in the run log.
- [x] Release, again: the CHANGELOG's sections for all of the above, the upgrading steps, every suite as kit.
- [x] The owner's third review of #44: a failed clear ends at a newer session; the loop goes by the lane (`board.stopped_minutes`). Item 3, a live `/clear`, left to the owner.
- [x] The owner's third review of #43, its five items carried here.
- [x] The owner's fourth review of #44: the millwright's pane as its lane, one line a pass, told once a session, the
  findings' commands, the lanes' age, `git grep`'s pager, no letter to a list type, a late-ending failed clear.


## v19.3 · A planner plans the board from the spec, a change order is a list of deltas, the vault keeps only the spec (claude_code_dev's V19.3 brief, 2026-12-03)

From v19.2's branch, the third of five briefs that end in v20. The spec requirement's ID (`^<section>-r<N>`, a task's
copy carrying `spec:: ^<id>`) is built at its default, the owner's question open.

- [x] K1 · The planner: a type and a core agent; its job list (spec, phase, stuck, orders); started fresh for one job,
  never typed to; its two models; nothing filed counted; `gate.escalate_to` the owner.
- [x] K2 · The four questions on `method/planning.md`; a changed requirement reaches exactly the tasks that carry it.
- [x] K3 · The unplanned board and its coverage rows.
- [x] K4 · A task's orders: `met`, stuck by denials to the planner, `withdraw --replaced-by`, `board.order_budget`.
- [x] K5 · Six subagents and three skills; the fence holds the six as read-only.
- [x] K6 · A change order is a list of deltas; `factory spec apply`.
- [x] K7 · One requirement form, checked by the kit.
- [x] K8 · The vault keeps only the spec; `vault.gap_section_limit`; the resolution doc.
- [x] K9 · A goal opens when it is planned; the readiness review retires.
- [x] K10 · The orchestrator retires; the install on a running factory.
- [x] Release: the CHANGELOG's v19.3 entry, `upgrades/v19.3.toml`, factory.toml.md, the upgrading steps, every suite
  as kit, the pull request.
- [x] The owner's review of #45 (five scripts), each red first.
- [x] The owner's first written reviews of #45 (the planner 1 to 15, the spec 1 to 9) and #44's fifth review's scripts,
  each red first; every suite as kit; the pull request's body. The second review's findings are not these: see below.
- [x] The owner's third review of #45: blocking 1 and 2 (the second review's planner 1 and 2), the second review's
  planner 3 and 4 and spec 3, and the third's 4, 5 and 6, each red first; the second review's spec 10 (line 96).
- [x] The owner's three rulings of 2026-12-04: an all-met task's check order; five requirement forms; a built section's
  change as a pending callout with `Replaces:`.
- [ ] The second review's spec 4, 6, 7 and 9: optional, not done. Its planner 5 is done (the fourth review: S6).
- [x] The owner's fourth review of #45: blocking 1 and 2, and items 3, 4, 5, 8, 9 and 10, each red first; 6 and 7
  left (OPEN.md Q30).

## v19.4 · The inspector rules from what its subagents return, a merge is an order, a denial names its requirement, a trade gets a housekeeper and a log-reader (claude_code_dev's V19.4 brief, 2026-12-03)

From v19.3's branch (#45, not yet merged), the fourth of five briefs that end in v20.

- [x] K1 · Three subagents for the inspector (`test-inspector`, `test-runner`, `code-checker`); the checklist moves
  word for word into the `test-inspector`.
- [x] K2 · `method/inspection.md` and its three skills; the charter cut; the read hook keeps code and tests out of the
  inspector's own session.
- [x] K3 · A denial names the requirement that failed (`deny --failed`).
- [x] K4 · A merge is an order: the hook records, the kit makes the order, `factory board checked` closes it.
- [x] K5 · A trade's housekeeper and log-reader.
- [x] K6 · Every subagent's model; what each subagent run costs, on its order; `agents.start_size_warn`.
- [x] Release: the CHANGELOG's v19.4 entry, `upgrades/v19.4.toml`, factory.toml.md, the install on a running factory,
  every suite as kit, the pull request.
- [x] #45's third review and the owner's rulings, merged in; `method/inspection.md` says how a check order
  (`kind: met`) is inspected.
- [x] The owner's first review of #46: findings 1 to 9, each red first; verdicts rank above merge orders (the owner's
  ruling).
- [x] The second review of #46 (package 07): findings 1 to 5, each red first; the told line follows the list's rank.

## v19.5 · The dashboard's eight screens show the new board: work orders and what holds them, the unplanned board, phases, and what each order costs (claude_code_dev's V19.5 brief, 2026-12-03)

From v19.4's branch (not yet merged; v19.3's #45 under it), the fifth of five briefs that end in v20. It changes no
agent's files.

- [x] K1 · The data, once: `GET /api/work` from the record, the same document in the figures file; the data tools
  `orders`, `gaps`, `phases`, `order_cost`, `resolution`.
- [x] K2 · Board: three views (By goal, By agent, Unplanned).
- [x] K3 · Roadmap by phase.
- [x] K4 · Design.
- [x] K5 · Efficiency.
- [x] K6 · Health.
- [x] K7 · Lanes, Mail, History.
- [x] K8 · Samples.
- [x] Release: the CHANGELOG's v19.5 entry, `monitor/README.md`, every suite as kit, a screenshot of each screen, the
  pull request.
- [x] v19.4's head with #45's third review merged in (the check order, five requirement forms, a built section's
  pending callout); no screen changes for it.
- [x] The owner's first review of #47: data findings 1, 2 and 4 to 10, screens findings 1 to 7, 9 to 13, 15, 17
  and 18, each red first. Data 3 and screens 8, 14 (Next goal), 16 and 19 waited on the owner.
- [x] The owner's rulings of 2026-12-05 (`gap escalate --why`; kit-made orders counted on Health; the Roadmap's
  bars, %, toggles, key and expand), and the second review of #47: screens 1 (blocking), 2, 3, 5, 6; data 1, 2, 3,
  5a-c; each red first. Screens 14 and 19 stand as built.

## v19.6 · The week is paced to its reset, subagents are limited and measured, effort is a setting, and Efficiency shows what each Opus seat costs (claude_code_dev's V19.6 brief, 2026-12-05)

From v19.5's branch (pull request 47, not yet merged), the sixth of seven briefs that end in v20. It changes no
agent's charter, method page or subagent prose: settings files and subagent front matter only.

- [x] K1 · Every limit read and stored; the weekly limit's pace line: a hold stops new work and lets what was picked
  finish; said once when it starts and once when it lifts; the anchor taken at install; `autoContinueAtUsageLimit`
  off in every agent's settings, and `factory check` names a user or managed setting that turns it back on.
- [x] K2 · Subagent limits per type (`[subagents]`), `factory probe`, Health's unmeasured and over-size lines,
  subagents by day on Efficiency.
- [x] K3 · Effort per agent type and per subagent definition, rendered at a session's start; the ledger and order
  rows record it; a moved model said once on Health.
- [x] K4 · Each Opus seat's share of all the week's tokens; an order's cost in points (an estimate); tests and code
  orders apart; a denied order's two passes; cache-write weights as settings.
- [x] Release: the CHANGELOG's v19.6 entry and its defaults, factory.toml.md, every suite as kit, the pull request.

## v19.7 · The charters are audited for the current models, in two steps, the owner signing a table of every rule before any agent's file changes (claude_code_dev's V19.7 brief, 2026-12-05)

From v19.6's branch (not yet merged), the last brief before v20. Step 1 changes no file under `agents/`, `method/`
or `mail/`; step 2 begins only from the owner's signed table.

- [x] K1 · The CLI's `/doctor prompt-audit` run on `agents`, `method` and `mail`, one run each on a clean tree; its
  reports and diffs attached unedited, with the CLI's version and the model (`docs/build/v19.7/`).
- [x] K2 · A row for every bolded rule and every plain rule a test holds, with what holds it and a proposal; the two
  additions; the corrections apart; words now and applied (`docs/build/v19.7/table.md`).
- [x] Step 1's guard: no file under the three folders changes (`tests/test_v19_7_step1.py`; step 2's guard from
  step 2 on).
- [x] Step 1 closes: a draft pull request, every suite as kit, a line saying step 2 waits for the owner.
- [x] The table's first review (package 10), each red first:
  - [x] 1 · every sentence a test holds by a phrase or a regex has a row (R1414 on; `tests/test_v19_7_table.py`).
  - [x] 2 · FENCE-LANES, -FILES, -OWN-ROOT and -GENERATED marked [text] for Bash; their thirteen to-code rows are reasons.
  - [x] 3 · the freeze record tied to a merged-in base (`base`), run with the history in CI's history job.
  - [x] 4 · words counted from the files, additions included; cap rows say what gives.
  - [x] 5 · R0006's reason and enforce.md's BOARD-DONE line.
  - [x] 6 · IDs and an Owner column on corrections and additions; behaviour changes marked apart.
  - [x] 7-10 · where the stray files were; each drop's model; "new hook" stays in prose; eleven clipped rows whole.
  - [x] 11 · C45 fixed as a defect on #46 (the vault runs its board commands), merged in.
  - [x] `changes.md`: what changes, risky first; keep and label rows signable as two blocks.
- [x] K3 · Apply the signed table row by row (signed 2026-12-10, "signed as defaulted"). The 13 rows first stopped
  are applied as the owner ruled them on 2026-12-11 (RULED in `tests/test_v19_7_step2.py`): the ten fragment rows'
  whole sentences cut, the vault's charter (1,495 words) and `method/spec-system.md` (1,984) with every other row,
  the test-inspector's three reasons not added (the 500 holds). Label rows: 308 of the 316 that say bold off have it
  off (table.md, line 9); 8 have nothing to change, their span a correction's. Amendment 1 (signed 2026-12-11,
  `docs/build/v19.7/amendment-1.md`): R0912 R, its words back; R1380, R1397, R1400 off on the corrected span.
- [x] K4 · `upgrades/v19.7.toml` by agent type.
- [x] Release: the CHANGELOG's v19.7 entry, the counts, the word counts against the caps.
- [x] Package 10: verdicts wait their turn (from v20); #45's fifth review, items 1, 2 and 4, after #45 merged.
- [x] Step 2's second review (package 18, rulings of 2026-12-11 on pull request 50), each red first:
  - [x] E1 · `docs/build/v19.7/files.sha256`: every file of the three folders as reviewed; the guard compares the tree.
  - [x] E2 · amendment 1's hash and the owner's line pinned, anchored to `6165cb7`; its mark tables against the test's.
  - [x] E3 · R0069, R0083, R0085 byte for byte, bold included.
  - [x] E4, E5, E7 · the release text: merge, never squash; two rules no hook enforces; the cuts' tests by row.
  - [x] E8 · R0953's named test shows the tests order reported, waiting for the inspector.

## v20 · The release a factory installs, carrying v19.0 to v19.5, proved on the first factory's shape and rehearsed on a throwaway one (claude_code_dev's V20 brief, 2026-12-03)

From v19.5's branch (#47, not yet merged; #46 and #45 under it), the last of the series. It adds no feature.

- [x] K1 · One release, one walk, one window: `upgrades/v20.toml` carries v19.1 to v19.4, retires the orchestrator and
  names each repository's hooks, each read back by `factory verify`; the plan names each item for this factory.
- [x] K2 · The catch-up through the watcher: at rest and mid-flight, a simulated day.
- [x] K3 · The point releases read together.
- [x] K4 · A rehearsal on a throwaway factory, and three facts seen live.
- [x] K5 · A way back.
- [x] Release: the CHANGELOG's v20 entry, one upgrading list, README and docs, every suite as kit, the pull request.

The V20 addendum (package 04, 2026-12-05), by the owner's ruling on package 05 ("Keep #48, extend it"): v20 carries
v19.6 and v19.7 too, A2 to A5 in place of A1. Its v19.7 parts wait for v19.7's step 2 (the owner's signed table).

- [x] Merge v19.6, and v19.7's step 1.
- [x] A2 · "to v19.7" everywhere: the title, the walk and the window, the catch-up, the read-together, the CHANGELOG;
  `upgrades/v20.toml` folds in `upgrades/v19.7.toml` (package 21, I-1).
- [x] A3 · The catch-up's two cases: installed mid-week (the line from the install's reading; nothing open held: done);
  the charters replaced under open work (the day's install walks v19.7: package 21, I-5).
- [x] A4 · The rehearsal's three rows: the pace line holds and resumes; the probe measures every subagent (both read; the
  gate settings with the owner); each agent on v19.7's charter (read since package 19; no note reaches an agent:
  OPEN.md Q32).
- [x] A5 · The way back restores the charters and settings from before the upgrade, the gate's included: no v19.6
  setting (done) and no v19.7 charter left (package 21, I-5).

The owner's rulings of 2026-12-05 on #48 (package 07):

- [x] 1 · The rehearsal from a second clone: `make` refuses the checkout a registered factory runs on.
- [x] 2 · The way back after v20 work: the loss list, `--accept-loss <token>`, the letters kept outside the mailboxes.
- [x] 3 · The rehearsal and the way back among the commands an agent may not run (fence `OWNER_ONLY`, the managed
  settings, each one's own caller check). The charters' lists gain both in v19.7's step 2.
- [x] 4 · Reading each registered factory's `factory.toml`, read only, and nothing else: pinned.
- [x] 5 · `make` says it spends the account's usage, shows the gate and the pace line, and asks (`--yes`).
- [x] 6 · One install letter for the walk (claude_code_dev's pick; the owner can reverse it).
- [x] 7 · An in-flight order the kit cannot place restarts as new on its trade: accepted as built, confirmed.

The second review of #48 (package 10, 2026-12-06):

- [x] Rehearsal blocking 1 (an empty prefix) and 2 (the agents run the clone's `factory`; make names it; `apply kit`
  refuses another factory's checkout), each red first.
- [x] Rehearsal 3 to 7 and N2, N3, N5 to N8, N12; install 2 (the anchor said, a stale or missing reading anchored at
  the watcher's first fresh one).
- [ ] Install's optional 3 (a mid-week day whose meter rises until a hold): not built.
- [x] Package 10: verdicts wait their turn (from v20); #45's fifth review, items 1, 2 and 4, after #45 merged.

Package 11 (2026-12-07): the third review of #48, and the second review of #49 built here, since #49 had merged into
v19.5's branch:

- [x] #48 blocking 1: an agent's `factory` is this kit's after the owner's rc file (`bin/own_factory.py`); `factory up`
  and `rehearsal make` refuse otherwise. Non-blocking 2 to 5: the clone's command by its path, never `install.sh` in
  the clone, the rehearsal's monitor, a prefix another rehearsal names.
- [x] #49's gate: the owner's three decisions (answer and owner orders go on in a pace hold; one letter for a five-hour
  shut; `medium`'s page named) and findings 1, 3 to 7.
- [x] #49's figures: findings 1 to 8 (`v20-figures`, merged).
- [x] #50's second review (the table, recounted) merged in; the recount leaves out the files v20 changes.

Package 12 (2026-12-08): the fourth review of #48 (the rehearsal, and the v19.6 follow-ups), and #50's third review:

- [x] Follow-ups blocking 1 (the owner's mark from the letter's name) and 2 (a hold keeps the told clock), and 3 and 4
  (the shut letter past the ceiling, and its words), each red first.
- [x] Rehearsal blocking 1: the agent's shell asked as a login shell, the login file named. The kit row (each
  agent's kit noted, `bin/kitseen.py`); 2 (a refused restart on Health), 3 (the interactive guard not refused), 4
  (the alias exception named), each red first.
- [ ] Rehearsal 5 (a prefix in a folder beside neither): left, a documented limitation.
- [x] #50's third review, merged in.

Package 14 (2026-12-08, evening rulings): the fifth review of #48, and #50's fourth review:

- [x] #48 rulings 1 (the kit row reads each agent's own shell), 2 (the told clock on the transition), 4 (the shut
  letter its own kind, uncounted), 5 (the owner's mark from the name and the `From:` line), 7 (the reset's day; the
  refusal names its file), 8 (`check vault --provisional` for the vault), each red first; 6 (the interactive guard
  not refused) accepted.
- [x] #48 ruling 3: the rehearsal's own short lead and resume. Its low ceiling not built (a question for
  claude_code_dev).
- [x] #50's fourth review (the default marks, the recount under them, the hash at signing, the summary), merged in.

Package 15 (2026-12-10 rulings): the sixth review of #48; #50 signed, its step 2 on its own branch:

- [x] #48 ruling 1 (the told clock kept for an order that goes on, told), 2 (`rehearsal read` on "seen to fail"), 5
  (`--provisional` alone), 6 (start over said), each red first; 3, 4 and 6's limits in the CHANGELOG.
- [x] v19.7's step 2 built, reviewed and merged, then taken in here (the addendum's A2, A3, A5). Merged (#50, `0778d3f`)
  and taken in (`f46cb78`, package 19); A2's fold built in package 21 (I-1), A3 and A5 with its I-5.

### Halt addendum (package 16)

The owner's `V20-ADDENDUM-HALT.md` and the rulings of 2026-12-10 (evening), on this pull request as its own commits
after 5559872 ("v20 without the halt"), in ruling 1's order:

- [x] H2, the door: every typist asks `halt.door` (`bin/halt.py`); the list of typists found by scanning the code; the
  Stop hook lets every turn end while halted; a halted turn runs no pass, and a timer due in a halt runs once after.
- [x] H1, the two commands and the record: `factory halt [--now] [--why]` and `factory resume`, the owner's alone; the
  fence refuses an agent the record; `factory up` and `status` say halted.
- [x] H4, resume and the clocks: one function for elapsed time leaving out the halted spans, and a test naming every
  clock; the resume staggered, one tell an order; no alarm after a halt longer than every clock.
- [x] H3, the interrupt: the CLI's documentation read first (ruling 5). Not built: it can leave subagents running; the
  halt says who still works, after `halt.grace_minutes`. The owner's question.
- [x] Release text, the rehearsal's row, the day's halt at noon.
- [x] H5, what shows on the dashboard: one reader (`monitor/collector/halt_source.py`); Health's one reason, the
  axes' halted spans, the base measures, no alarm because of a halt; `serve_sample --halted`.

The first review of the halt (package 18, rulings of 2026-12-11), the kit's half:
- [x] H-1, the owner check inside the functions that write the record; the fence refuses the `halt` module's import.
- [x] H-3, a pick asks the door first. H-4, `factory up` while halted restarts no expired trial's agent.
- [x] H-5 and H-15, the CHANGELOG: a turn under way is unbounded; the record's odd shapes besides the link.
- [x] H-6, the list of typists' scan reads every form; H-7, the day's halted check counts each.
- [x] What was read from code only, each a test through the watcher's turn. The millwright down after the resume is
  Q31 in OPEN.md.

The same review, the dashboard's half:
- [x] H-2, one reading of the halt record: the monitor reads it through the kit's `halt.read`; a dangling link, a
  record that is not UTF-8 and every other odd shape halt; one test feeds the same shapes to both readers.
- [x] H-8 who still works past the grace, from the watcher's own entries; H-9 never holds "stuck"; H-13 spans merged.
- [x] H-10 one key for the halted hatch; H-11 a refused Poke's reason beside it; H-12 the owner's waits keep their age.

The second review of the halt (package 19, rulings of 2026-12-12), the kit's half:
- [x] M-2, disguised code: the release text says it gets past the fence and the functions alike, the limit every fenced
  file has; the fence reads an interpreter fed its code from a pipe as unresolved and refuses `exec(`, `eval(`,
  `fromhex` and `b64decode` in inline code.
- [x] M-3, the halt rule's false refusals: the writers matched qualified (the two unique names bare), the import only
  where the text reaches the kit's `bin/`, a commit message and a log search exempt.
- [x] M-4 (Q31, option c): `factory resume` names an install job waiting for a millwright whose session is down, and a
  closed update window; the test on the simulated clock (M-9).
- [x] M-6, the span reader skips a line it cannot decode or parse.
- [x] Release text: the halt's section, its defaults, Q31 closed.

The second review of the halt (package 19, rulings of 2026-12-12), the dashboard's half:
- [x] M-5, a stuck order under "Needs you" keeps its wall-clock age while halted, as H-12's holds on the owner do.
- [x] M-7, the halt key's swatch in Health's daily-mail legend; Efficiency's subagent-table mark held by a rendered test.
- [x] M-8, a refused Poke's note clears when the page next reads the halt as lifted, from a halt event or a snapshot.

### MCP log addendum (package 18)

The owner's `V20-ADDENDUM-MCP-LOG.md` (2026-12-11): the factory's MCP server stops writing its secret, on this pull
request as its own commits:

- [x] K1, no access log: a filter on the web server's access logger that survives its re-configuration inside
  `mcp.run()`, held by real requests to a server started through `main()`'s own path.
- [x] K2, nothing else writes the secret or a full URL: the start by every name, a refused host and origin, a port
  taken, the call record, an error that carries the path, the commands the server starts, the source.
- [x] K3, the short secret still refused: 23 characters refused and 24 accepted by both sources and both names, the
  refusal without the value.
- [x] Release text: CHANGELOG, the owner's upgrading steps, the server's README on a proxy's own log.

### V20 addendum: the dashboard's port (package 20)

`V20-ADDENDUM-MONITOR-PORT.md` (2026-12-12): the dashboard's private address may carry a port, on this pull request as
its own commits:

- [x] K1, a port for the public address: `monitor.public_port` (443 by default); on another port the collector answers
  only `<public_host>:<public_port>` and its origin; the route and `--print-serve` carry it.
- [x] K2, the words follow the setting: Health's Devices panel, `factory-monitor.sh`'s line and the README give the
  Serve command and the address for the port in use; on 443 they read as today; the README's three sentences.
- [x] K3, installing it as an app: a web manifest and an icon served without the cookie, linked from the page,
  standalone, its start URL relative; no service worker, no offline cache.
- [x] Release text and the checks before sending: the CHANGELOG's v20 section, its default and the one edit that
  undoes it, what no hook enforces, the upgrading note; the stream and the page on the page's own origin.

### Package 21 (the third review of #48, rulings of 2026-12-12 evening)

- [x] I-1 (blocking), an install from v18 skips v19.7 without its tag: (a) `upgrades/v20.toml` folds in
  `upgrades/v19.7.toml` and carries v19.7; (b) the plan refuses a release with an upgrade file in the target's tree
  that the walk does not read and no manifest carries; (c) the upgrading list's tags and the walk it prints (17, 8),
  K1's counts; `SERIES` walks v19.7.
- [x] I-2, v20's text caught up with v19.7 (the carried list, the range, what each agent will notice).
- [x] I-3, the dashboard port's paragraph under v20's upgrading list; v19.7's entry as on `main`.
- [x] I-4, the rehearsal as the first, recommended step, with what it does not walk.
- [x] I-5, A3 closed by the walk through v19.7; A5, the way back leaves each agent's charter and copies as they were.
- [x] F-1 to F-3, the fence: a commit message by heredoc, `eval(`/`exec(` only as bare calls, the way round named.

### Package 22 (the suites in parallel, by one command; the addendum of 2026-12-12)

- [x] K1, `run_tests.py`: pieces through `run_detached.py`, own temporary folders, longest first, `--workers`,
  `--max-workers`, `--suite`, `--file`, `--failed`, `--serial`; the plan refused unless it equals discover's.
- [x] K2, one test that leaned on another (the halt door's MCP test) loads its own `mcp` stand-in.
- [x] K3, the day split by class: the longest piece 542 to 597 seconds here, 688 to 756 on CI (the floor, Q33).
- [x] K4, the JSON result, skips with reasons, `--skips-fail` and `--allow-skip`.
- [x] K5, CI's tests job runs the command, its skips named; the README and CLAUDE.md name it.
- [x] Close: one serial run and three parallel runs at 2 workers and at 4, totals equal; the figures in #48.

## v20.1 (package 23, `V20.1-BRIEF.md`; a new pull request after #48)

- [x] K1, the test command never reads as passed when nothing passed: nothing selected fails, the node suites held,
  `--failed` after `--serial`, the result file never stale.
- [x] K2, `bin/tests` run once in a full run (`tests/test_bin.py` gone); no test file in two suites.
- [x] K3, a user name with a hyphen: the owner's letter sender from `[owner] mailbox`, stemmed by one function.
- [x] K4, the watcher reads each order once a look (Q33): the bound, the same answers, the longest piece.
- [x] K5, v20's step 3 names the moved tags and `fetch --tags --force`; the carries line and the letter name v19.7.
- [x] K6, the fence's `cat` and `<<-`; the way back across v19.7 with old text; CI's two skip patterns narrowed.
- [x] Release: the CHANGELOG's v20.1 entry with its figures, OPEN.md's Q33 closed with the corrected figures, a full run
  as an ordinary user, the pull request.

## v20.2 (package 25, `BRIEF-V20-FIRST-DAY-FAULTS.md`; a new pull request after #51)

- [x] K1, the collector cannot stop silently: a thread dump, nothing outside under the lock, the watcher restarts it,
  one alarm letter.
- [x] K2, without monitor lanes the loop clears and tells by each pane and the Stop hook; an unread pane is named.
- [x] K3, an order's end leads somewhere: told within ten minutes or on Health with one letter, a clear tried once
  more, a stale record corrected.
- [x] K4, held, orderless tasks released; `factory check` names stuck tasks; the catch-up idempotent.
- [x] K5, the run form takes mail, answer and issue orders.
- [x] K6, the monitor in `factory up` and `status`; its start waits 120 s.
- [x] K7, the alarm's truth: no alarm on a stale heartbeat, dated times with offsets, a future stamp on Health.
- [x] K8, the planner restarted after 15 minutes (3 tries); retired agents' leftovers on Health; the install letter.
- [x] K9, the test command: a limit a piece from its recorded time; the mod suite cannot hang; a scratch folder too
  long refused at the start; the fence's sandbox where its controls expect.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request (after #51).

## v20.3 (package 26, `BRIEF-V20.3-TYPED-LINES-AND-BOARD-FAULTS.md`; a new pull request after #52)

- [x] K1, a line the kit types goes in or the kit knows it did not: one sender (`bin/typist.py`), text, pause, Enter
  alone, read back; `/clear` and the start line two steps; an unsent line recorded, retried, named red on Health; a
  box holding the kit's own text put right; nothing typed with someone there or under a halt.
- [x] K2, each verb moves only its own move on the caller's own order; the catch-up for orders picked from reported;
  `factory check` names an order no ruling reaches.
- [x] K3, the caller is the session: the nearest Claude Code process among the parents, by its own folder.
- [x] K4, the read hook refuses a folder the text does not fix, never fails.
- [x] K5, an unpicked order withdrawn, its followers following the replacement; strands, picked orders refused;
  an uncovered requirement named. The planner's charter by type (`upgrades/v20.3.toml`).
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v20.4 (the owner's brief of 2026-12-17, `BRIEF-V20.4-THE-BOX-IS-FOUND-ON-THE-REAL-SCREEN.md`; a new pull request after #53)

- [x] K1, the box found on the screen the factory makes: a rule may carry text; fixtures from the real CLI; a check
  against the real CLI.
- [x] K2, a line judged by the session's own sign of a turn where no box can be read; nothing typed into a turn, a
  question or a dialog; disagreement not told.
- [x] K3, an unreadable screen on Health at the first pass; one owner letter a stall; the poke in plain words.
- [x] K4, verify reads every running session's box and fails on none of several.
- [x] K5, an idle agent counted from its turn's end after a watcher restart.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v20.5 (the owner's brief of 2026-12-17, `BRIEF-V20.5-THE-OWNERS-REPAIR-WINDOW.md`; built on v20.4)

- [x] K1, a proposal filed with its digest, its test failing before and passing after on a throwaway copy;
  `factory repair show`; `factory repair scout`, the owner's, a letter in `issues`.
- [x] K2, the repair window: the owner's alone, one proposal by its digest, its files exactly, 60 minutes; one at a
  time, never beside an update window or under a halt; the never-list refused, named; the order reaches the
  millwright when the kit cannot type.
- [x] K3, `factory repair apply`: the window's digest only, the replaced files kept, read back, tests run; the fence's
  `KIT` rule refuses every agent's write to the installed kit; expiry half applied puts the kept files back.
- [x] K4, repairs and unrecorded differences named by status, Health and verify; `factory repair undo`; an install
  replaces them clean, keeps them in the way back, and names a repair its release does not carry.
- [x] K5, the report: `a fix in the kit` in `issues/waiting/`, the diff verbatim, into the morning summary.
- [x] K6, the millwright's charter: five jobs, the repair rules, inside its cap; CLAUDE.md and README say the same;
  `upgrades/v20.5.toml`.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v20.6 (the millwright's letter of 2026-12-18, why agents are not handed their next order; built on v20.5)

- [x] K1, every hook command names `ops.system_python`; the drain given it as `--python` and finding a 3.11+ without
  it; `record.py` and `compact_record.py` say what stopped them; `factory` hands itself to a 3.11+;
  `upgrades/v20.6.toml`; an install across older releases reads their hook checks back.
- [x] K2, a start line owed for want of the stamp goes in on the lane's new session; Health's `hooks` finding.
- [x] K3, the collector's stacks by faulthandler; the watcher waits 10 s, keeps the pane, names only what was written.
- [x] Checked: v20.5's restart rests on no missing stamp; the vault's 14 minutes investigated, reported in the PR.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request (#56).

## v21 (the owner's brief of 2026-12-19, `BRIEF-SEVERAL-ORDERS-AT-ONCE.md`; built on v20.6)

- [x] K7, repairs p2 (one unfinished gap order a gap; `method/board.md`'s held to done row) and p1 (`spec::` is no
  block ID) carried, with why the vault's commit hook let such pages through.
- [x] K1, the moving limit: extra places between 0 and `board.extra_places_max`, set by the week's landing
  (`bin/places.py`), every change a line in `places.jsonl`.
- [x] K2, inspections first, then denied and back, confirmed code, new tests; a refused pick says what holds the places.
- [x] K3, a trade holds several orders, one to a repository from pick to verdict, each through its own subagents;
  cleared only when nothing is in work or past its cap; the new session takes each up; nobody-answers named.
- [x] K4, the inspector rules several reports at once, one to a repository.
- [x] K5, `capacity.jsonl`; Lanes, `factory status`, Efficiency's Places, the export; a subagent's tokens to its order.
- [x] K6, `method/the-loop.md`, the trade's and the inspector's charters inside their caps; `upgrades/v21.toml`.
- [x] K8, documents built off the request with their age; the record dates an install by its day; repairs p3 and p4.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v21.1 (the owner's general factory dev session's brief of 2026-12-20, `BRIEF-MONITOR-SIGN-IN-FROM-THE-FRONT-DOOR.md`; built on v21)

- [x] K2, why remembered devices were lost: the cookie dropped behind another app's (SimpleCookie), an unreadable record
  saved over; both fixed; each way the collector starts tested with the real collector and the real install.
- [x] K1, the front door: the secret and a listed user on every request, off unless set, failing closed;
  `factory monitor front-door`; the read fence wherever the file is set; the restore point keeps no copy.
- [x] K3, Health's Devices panel and `factory status` say how a browser is in and whether the front door is on.
- [x] K4, the README's "Behind your sign-in proxy"; the settings page; OPEN Q36 (the header's name).
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v21.2 (the owner's brief of 2026-12-20, `BRIEF-WHICH-ORDER-GOES-NEXT.md`; built on v21, merged)

- [x] K5, repair p5 carried from its filed diff, its test shown failing first.
- [x] K1, the score of a ready work order (`bin/score.py`): the job list, the pick, the extra places, the tells; the
  settings and the switch.
- [x] K2, a place travels with its order: no reserve for reports; the inspector rules up to `board.inspector_rulings`
  at once, the longest waiting first; a denial back in work before any new pick; the inspector's subagents sized for it.
- [x] K3, why idle: six classes in the capacity record; Lanes, Efficiency, Health, the Board, `factory status`, the export.
- [x] K4, the pages inside their caps, the signed rows kept; `upgrades/v21.2.toml`.
- [x] Release: the CHANGELOG's entry with its defaults; `factory monitor restart` made to exist, with a test.

## v21.3 (K1 of the owner's brief of 2026-12-22, `BRIEF-THE-METER-AFTER-A-RESET-AND-A-FACTORY-READ-FROM-ITS-FILES.md`; built on v21.2, merged)

- [x] K1, the newest response wins: each agent's reading kept with its response's time (`hooks/usage_gate/readings.py`),
  the later response taken at once inside a week, the landing worked out from it on the same pass.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v21.4 (K2 to K7 of the same brief; built on v21.3)

- [x] K2, the meter's write record and its stale writers (`hooks/usage_gate/writes.py`).
- [x] K3, `status.json` and `status.txt` each pass (`bin/statusfile.py`); Health's red lines read without the page
  (`monitor/collector/red_lines.py`, held to the page's words by a test).
- [x] K4, `at` beside each record's epoch time (`hooks/localtime.py`).
- [x] K5, the watcher's lines in a file a day. K6, what followed each poke, and no idle clear over an unread letter.
  K7, the retired mailbox's warning once a day.

## v21.5 (the owner's brief of 2026-12-22, `BRIEF-A-TRADE-FILLS-THE-PLACES-IT-IS-GIVEN.md`; built on v21.4)

- [x] K1, a trade told of every order it has a place for once its own turn is over (`places.fill`, the monitor's
  `own_state`), once for a set.
- [x] K2, past its context's threshold no new order is named; its orders end, it is cleared, and it is told again.
- [x] K3, the places a trade could fill, in the capacity record, status, Lanes, the export; red on Health at 30 minutes.
- [x] K4, a changed `factory.toml` taken up by the watcher, or named; settings behind it listed; the next step's wait said.
- [x] K5, `method/the-loop.md` inside its cap; the charter unchanged.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v21.6 (the owner's brief of 2026-12-22, `BRIEF-A-QUICK-CHECK-OF-USAGE-BEFORE-A-HOLD-LIFTS.md`; built on v21.5)

- [x] K1, the check session and one check before a hold lifts on the clock (`bin/usagecheck.py`,
  `hooks/usage_gate/check_statusline.py`); `factory usage check`; the settings under `[gate]`.
- [x] K2, when the week was read and by what, on the dashboard and in `factory status`; each check in the ledger under its
  own name; Health's red item for one that got no answer.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v21.7 (the owner's brief of 2026-12-22, `BRIEF-A-PLACES-SCREEN-AND-THE-RECORD-BEHIND-IT.md`; built on v21.6)

- [x] K1, the Places screen (`monitor/static/places.js`, `places-logic.js`), its tab, and the Lanes line that opens it.
- [x] K2, the record (`bin/placelog.py`): the capacity line's places by state, `place-events.jsonl`, the step's target;
  `GET /api/places`, `GET /api/places-record`, the day's two files.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v22, the rework (the owner's package of 2026-12-23, `docs/build/v22/`; built on `v22-dev`, cut from v21.7)

`v22-dev` is long-lived, so `main` stays free for fixes to the running factory. Start at
[v22/START-HERE.md](v22/START-HERE.md). Nothing here is installed until the whole rework has been rehearsed. These are the
first three briefs of seven; the later ones are not written.

### V22.1 ([V22.1-BRIEF-FAST-TESTS.md](v22/V22.1-BRIEF-FAST-TESTS.md))

- [x] K1, the fence's suite runs once, in pieces.
- [x] K2, the simulated day stops waiting on programs.
- [x] K3, the board is read once while nothing has changed.
- [x] K4, a factory is built once and copied.
- [x] K5, the slowest files say each thing once.
- [x] K6, a quick run for each push, a full run once.
- [x] K7, it stays fast: every file's time recorded, a line at 30 seconds.
- [x] Release: the CHANGELOG's entry with its times and defaults, three full runs, the pull request into `v22-dev`.

### V22.2 ([V22.2-BRIEF-INSPECTIONS.md](v22/V22.2-BRIEF-INSPECTIONS.md); beside V22.1, which it takes in before its pull request)

- [x] K1, one subagent for each report.
- [x] K2, every place can be lent.
- [x] K3, light or strict, by risk.
- [x] K4, every fault in the first denial.
- [x] K5, measure it.
- [ ] The trial: ten invented reports ruled on again. It waits for the owner's; nothing else waits for it.
- [x] Release: the CHANGELOG's entry with its defaults, the `upgrades/` file, the pull request into `v22-dev`.

### V22.3 ([V22.3-BRIEF-SUBSTANTIAL-COMPLETION.md](v22/V22.3-BRIEF-SUBSTANTIAL-COMPLETION.md); not started before V22.2 is built)

- [x] K1, two lists: must finish, and the punch list.
- [x] K2, goal work first.
- [x] K3, the limit.
- [x] K4, orders that keep coming back.
- [x] K5, when only the list holds the phase.
- [x] K6, the phase check.
- [x] K7, closing and rolling over.
- [x] K8, measure it and show it.
- [x] Release: the CHANGELOG's entry with its defaults, the `upgrades/` file, the rehearsal, the pull request into `v22-dev`.

## v21.8 (the owner's report of 2026-12-24: a long launch cut off, a bare shell taken as up; built on v21.7)

- [x] K1, an agent's launch through a file (`<tools_dir>/launch/<stem>.sh`), only its name typed.
- [x] K2, an agent is up only while claude itself runs in its session (`bin/agentup.py`); `factory up` waits to see it.
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v21.9 (the owner's mailbox, 2026-12-25: the collector stops on a board of more than 512 tasks; built on v21.8)

- [x] K1, the Efficiency pass: a letter's tasks from its name's parts, each letter looked at a fixed number of times, one pass
  at a time (`monitor/collector/efficiency_records.py`, `efficiency_source.py`; `monitor/tests/test_v21_9_one_pass.py`).
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v21.10 (what v21.9's reviews left out, 2026-12-26: `factory down` ends a start that has no session yet; built on v21.9)

- [x] K1, the owner's down ends a start that makes its environment or waits; the kit's own stops do not (`bin/factory-up`,
  `bin/tests/test_v21_8_launch.py`).
- [x] Release: the CHANGELOG's entry, a full run as an ordinary user, the pull request.

## v21.11 (the letters waiting in the factory's mailboxes, 2026-12-26; built on v21.10)

- [x] K1, a left-over `CLAUDE_ARGS` is given to no agent (`bin/factory-up`; `bin/tests/test_factory_up.py`).
- [x] K2 and K3, the planner's list: what stops work first, spec jobs in turn, carried tasks, questions put to it (`bin/floor.py`).
- [x] K4, K5, K7 and K8, the board's commands: help and options, a moved task's old file, `--refiles` on a held order, a denial
  of an added requirement (`bin/board.py`; `bin/tests/test_v21_11_letters.py`, with K2, K3 and K6).
- [x] K6 and K9, the vault check's callout and the Roadmap's order (`bin/fleetcheck.py`, `monitor/`).
- [x] The drain hook leaves the run queue alone; the pending list takes the names of tests (`testing/factory_req.py`).
- [x] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request.

## v2.0.0 (the owner's package of 2026-12-28, `docs/build/v2.0.0/`; built on `v2-dev`, cut from `v22-dev`)

"v22" was the working name: V22.1 to V22.3 are in it. Start at [v2.0.0/START-HERE.md](v2.0.0/START-HERE.md). Nothing from
the V22.4 to V22.7 briefs is built, and nothing goes to `main` until the owner says so.

Part 1's K1, K2 and K3 come first, alone. Then four lines side by side, each a session with a branch of its own from `v2-dev`:
the rest of part 1; parts 2, 3 and 4 in that order; part 5; part 6. Part 6's K5 to K7 come last. Each part keeps its own progress
file under `docs/build/v2.0.0/`.

### Part 1, names and versions ([V2.0.0-1-NAMES-AND-VERSIONS.md](v2.0.0/V2.0.0-1-NAMES-AND-VERSIONS.md))

- [x] K1, catch up, as its own pull request: `main` at v21.11 merged in; a chore of the owner's whose run an agent asks for is
  on the planner's list (`bin/floor.py`, `bin/tests/test_v2_0_0_catch_up.py`); the front door's test.
- [x] K2, the names: one file builds and reads them (`hooks/names.py`), one page says them (`method/naming.md`); numbers given once
  (`bin/board.py`, `bin/tests/test_v2_0_0_names_board.py`, `tests/test_v2_0_0_names.py`).
- [x] K3, commits and letters (`hooks/mailnames.py`, the fence's LETTER_NAME, the `commit-msg` hook).
- [ ] K4, tests prove the spec.
- [ ] K5, tags from before.
- [ ] K6, the kit's own version.
- [ ] K7, the project's version.
- [ ] Release: the CHANGELOG's entry with its defaults, a full run as an ordinary user, the pull request into `v2-dev`.

### Part 2, spaces, and one set of versions ([V2.0.0-2-SPACES.md](v2.0.0/V2.0.0-2-SPACES.md))

- [x] K1, a space's settings (`hooks/factory_config.py` `spaces_table`, `bin/spaces.py`, `bin/fleet-repo-new`,
  `bin/tests/test_v2_0_0_spaces.py`).
- [x] K2, one set of versions, one environment for each room (`bin/versions.py`, `bin/tests/test_v2_0_0_versions_change.py`).
- [x] K3, a space's page (`bin/spaces.py` `page`, `check_page`; `bin/inspections.py` `work_brief`, `page_lines`;
  `agents/component/CLAUDE.md`).

### Part 3, own copies and merging ([V2.0.0-3-OWN-COPIES-AND-MERGING.md](v2.0.0/V2.0.0-3-OWN-COPIES-AND-MERGING.md))

- [x] K1, an order's own copy (`bin/copies.py`, `hooks/order_copies.py`, the write fence's COPIES, `bin/tests/test_v2_0_0_copies.py`).
- [x] K2, the merge (`bin/merging.py`, `method/merging.md`, `bin/tests/test_v2_0_0_merging.py`).
- [x] K3, the push (`bin/pushing.py`, `bin/fleet-push`, `bin/tests/test_v2_0_0_pushing.py`, `test_v2_0_0_push_key.py`, `test_v2_0_0_push_scan.py`, `test_v2_0_0_push_tries.py`, `test_v2_0_0_push_helper.py`).
- [x] K4, two at once (`monitor/collector/merge_figures.py`, `bin/tests/test_v2_0_0_two_at_once.py`, `test_v2_0_0_pick_to_push.py`).

### Part 4, rooms, short orders, and places counted in subagents ([V2.0.0-4-ROOMS.md](v2.0.0/V2.0.0-4-ROOMS.md))

- [x] K1, the room agent (`agents/room/`, `docs/build/v2.0.0/ROOM-RULES.md`, the write fence's COPIES; `tests/test_v2_0_0_room_rules.py`).
- [x] K2, short orders (`bin/shortorders.py`, `bin/tests/test_v2_0_0_short_orders.py`).
- [x] K3, a place is one running subagent (`hooks/place_count/`, `bin/places.py`; `hooks/place_count/tests/`, `bin/tests/test_v2_0_0_places.py`).
- [x] K4, baselines and lending (`[places]`, `bin/places.py`, the Places screen).
- [x] K5, the supply, in finer steps (`bin/supply.py`; `bin/tests/test_v2_0_0_supply.py`, its `--replay`).
- [x] K6, when a room's agent is down (`bin/roomwatch.py`; `bin/tests/test_v2_0_0_room_down.py`, `test_v2_0_0_room_left_alone.py`, `test_v2_0_0_room_at_work.py`, `test_v2_0_0_room_reviews_last.py`, `test_v2_0_0_room_reviews_after.py`).
- [x] K7, the screens (`monitor/static/work-logic.js`, `monitor/collector/work_source.py`, `lane_line.py`; `monitor/tests/`).
- [x] Release: the defaults, the method pages, a full run, the pull requests into `v2-dev`.

### Part 5, the front desk ([V2.0.0-5-FRONT-DESK.md](v2.0.0/V2.0.0-5-FRONT-DESK.md))

- [x] K1, the tracker is a setting (`bin/tracker.py`, `bin/trackermcp.py`, `bin/outgoing.py`, `docs/tracker.md`;
  `bin/tests/test_v2_0_0_tracker.py`, `test_v2_0_0_tracker_reviews.py`).
- [x] K2, the desk (`bin/desk.py`, `agents/desk/`, the DESK rule of both hooks; `bin/tests/test_v2_0_0_desk.py`,
  `hooks/read_fence/tests/test_v2_0_0_desk.py`, `hooks/tests/test_v2_0_0_desk_config.py`).
- [x] K3, questions answered on the board (`bin/owneranswers.py`, `bin/rulings.py`, the collector's `/api/answers`, the Board page;
  `bin/tests/test_v2_0_0_answers.py`, `monitor/tests/test_v2_0_0_answer_routes.py`).
- [x] K4, a document delivered to the vault (`bin/desk.py`, `method/change-orders.md`; `bin/tests/test_v2_0_0_deliveries.py`).
- [x] K5, the MCP server only reads (`factory_mcp/`; `tests/test_v2_0_0_mcp_reads.py`).
- [x] Release: a run against an invented tracker, the defaults, a full run, the pull requests into `v2-dev`.

### Part 6, start-up ([V2.0.0-6-START-UP.md](v2.0.0/V2.0.0-6-START-UP.md)); its log is [PROGRESS-6.md](v2.0.0/PROGRESS-6.md)

- [x] K1, what the millwright may do: it asks and the kit does (`bin/repair.py`, `bin/restarts.py`, `bin/kitreport.py`,
  `agents/millwright/repair-reader.md`), and what starts the watcher (`bin/lookout.py`).
- [x] K2, putting a factory together (`bin/together.py`), and what is out of its agents' reach (`hooks/reach.py`,
  `bin/reachcheck.py`).
- [x] K3, taking in a project (`bin/takein.py`).
- [x] K4, the sorting (`bin/sorting.py`) and the check before the first start (`bin/startcheck.py`).
- [ ] K5 to K7, the rehearsals and the release, last of all.
