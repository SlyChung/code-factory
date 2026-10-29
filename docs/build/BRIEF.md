# Brief: the code factory, v1

The owner's decisions, 2026-10-25, with the claude_code_dev design session. Where this page and a source
disagree about what to build, this page wins; where it disagrees about what exists, the source wins.

## What the factory is

A kit for running a fleet of persistent Claude Code agents that build one project together. ELIOT is its
first project. **The vault is the spec and the contract; the code factory is the infrastructure that makes
it happen.**

- A change to how *every* factory behaves is a change to this kit.
- A change to how *one project's* agents behave is that project's contract, kept in its vault.

## The agent types

Each is a base in `agents/<type>/`: a generic charter, a settings template, and a `CLAUDE.md` template. A
project's agent is the base plus a short overlay kept in its vault.

| Type | How many | Base charter | Default model |
| --- | --- | --- | --- |
| vault | one per factory | keeps the spec and the board (v10): writes decisions into the spec, breaks the gap into goals and tasks with requirements, the board's only writer; never reads code; never writes, numbers or releases work orders | Opus, 400k |
| orchestrator | one per factory | claims tasks off the board, grounds them; writes, numbers and dispatches orders; releases the tests stage and holds the code stage; reports claims, holds and proposed done (v10: no digest); only it issues a WO number | Sonnet, 400k |
| inspector | one per factory | accepts tests commits, reruns tests on every merge, rules on tasks proposed done; alone writes conformance and calls a task done (v10: no sampling, no fix orders); never blocks a merge | Sonnet, 400k |
| trade | one per crew: the repositories it answers for, one or several (v10: a specialist is a trade with a crew of one) | builds what it's sent through its subagents; commits once the whole suite is green | Sonnet, 500k |
| subagents | short-lived, spawned per brief | four definitions (`trade/test-maker.md`, `implementation.md`, `review.md`, `triage.md`), not a `CLAUDE.md`; no mailbox; never commit | the trade's; triage haiku |
| repository | one per repository in a trade's crew | a `CLAUDE.md` template only (`component/`): what it produces, how to test it, the specs that bind it, one line to the method page | — |
| millwright | spawned when needed; ends when done | installs releases, diagnoses the factory, reports bugs; never authors kit changes, never writes the vault's content; no inbox | Sonnet, 400k |

**An agent's `CLAUDE.md` is one import line** pointing at its overlay; the overlay's first line imports the
kit's charter. **A component's `CLAUDE.md` is its own description.** Claude Code loads the trade's at session
start and a component's when work happens in that repo, so nothing is copied between them.

## How the kit changes

- **v1 is built here, by you, once.** After the owner pushes it, **the kit changes only in Claude Code cloud
  sessions**: he merges, and a project pulls the release.
- **Agents in a factory never edit the kit.** They raise problems by letter to the `issues` mailbox in the
  mailroom's `factory` project.
- **A release is a factory upgrade.** `CHANGELOG.md` numbers them; v1 to v8 happened in ELIOT, so the kit's
  first release is **v9**.
- **ELIOT's instance config** (`factory.toml`, the launcher roster, fence lanes, the pinned release) sits in
  ELIOT beside this folder, never inside it, so pulling a release can't overwrite it.

## The millwright, after v1

The factory's own maintenance agent, spawned for a job and gone when it's done:

1. **Install.** The owner runs `fleet-apply kit vN`: it checks out the release, does the root-owned parts
   (managed settings, hook links) and opens an **update window**, a file only he can write. It spawns the
   millwright, which applies the release's `upgrade.toml` (agents' `CLAUDE.md` import lines, per-agent
   hook entries, fence lanes). While the window is open the fence lets the millwright write exactly the
   paths the manifest lists. `fleet-apply kit verify` reads every change back and closes the window; the
   window also closes at a time limit.
2. **Diagnose.** Spawned when a hook misbehaves or an `issues` letter arrives: reproduces it, reads logs,
   finds the cause.
3. **Report.** Writes a bug report a cloud session can act on. It never fixes the kit itself.

The orchestrator has no factory duties. Its old right to change the fence (2026-09-27) is withdrawn.

## New agents in one command

`fleet-agent-new trade <name> --dir <directory>` (v10: `specialist` is refused; a crew of one is a trade). Dry run by default; prints every step,
then reads each back. The owner runs it, like every `fleet-*` command.

1. Name free in mailboxes, tmux sessions, conda envs and fence lanes (one stem per agent).
2. Directory made if missing; it becomes the working directory and the lane's root.
3. Trade `CLAUDE.md` written there. If one exists, stop and show it; `--adopt` keeps it and adds the import
   line at the top.
4. `.claude/agents/crew.md` written (v10: the four subagents, `test-maker`, `implementation`, `review`, `triage`).
5. A component `CLAUDE.md` in each repo under the directory that lacks one.
6. Mailbox `correspondence/<name>/` with `handled/`.
7. Overlay `_roots/<name>.md`, importing the kit's trade charter.
8. Vault folders `02 Specs/<name>/` and `04 Open Questions/<name>/`, new folders only (v10: none; the vault's layout is the kit's, and the read hook decides who reads what).
9. Fence lane for the directory and the mailbox.
10. Launcher entry in `factory.toml` (directory, model, context).
11. Monitor's list of expected agents.
12. Conda env `<project>_<name>` on Python 3.10, once the trade has code and a declaration.
13. Letters: to the vault (Component Map, Fleet Naming, a Decision Log line) and to the orchestrator
    (ready for orders).

`fleet-agent-retire` reverses it without deleting anything: the mailbox moves to `_frozen/`.

## What stays out of the kit

- ELIOT's vault pages: specs, registers, Outside the Fence, Moved Paths, Open With the owner, the overlays.
  You may read them; you don't copy them.
- `98 Retired/`, `99 Archive/`, `survey/`, `Claude outputs/`: never copied, never linked. The kit keeps
  history in git.
- The factory roadmap: kept by claude_code_dev, not here.
- Anything from `data/`, transcripts, letter bodies, secrets.

## Mailroom and monitor

Both come in with their histories (M0). They keep running from their old paths until the conversion. Make
their ELIOT paths and hosts settings; change no behaviour in v1. The monitor is no longer `pipelines`'
code once it's here.

## Privacy and going public

The repository is private until the owner says otherwise; public means a squashed copy under MIT, later. Even
private, nothing secret is ever committed, and nothing personal goes into `agents/`, `method/`, `mail/`,
`hooks/` or `bin/`. CI runs the tests, a secret scan and a deny-list on every pull request.
