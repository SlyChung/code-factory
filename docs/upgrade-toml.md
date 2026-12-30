# The release manifest: `upgrades/vN.toml`

(`vN` and `vM` on this page stand for a release's whole name, `v2.1.0`.)

A kit release that changes files in the agents' directories ships a manifest naming each change. The owner
runs `factory apply kit vN` (`fleet-apply kit vN`, its old name, works too); it reads the manifest **from the tag**, so what is installed is what was tagged.
If the manifest lists changes not already in place (each is read back first, as `verify` reads it; a factory made at
the release holds them all and needs no window, nor a millwright), the fence opens an **update window** for those: for `ops.update_window_hours`, the
millwright may write exactly the listed files and nothing else. The millwright is started with the job, makes
the changes, reports to the owner, and ends. The owner then runs `factory verify` (`fleet-apply kit verify`), which reads every
change back and closes the window, pass or fail.

A release without a manifest, or with no `[[change]]`, installs without a window.

**What a release closes (v17.3).** A manifest may carry `closes = ["<slug>", …]`: the `issues` letters the release
fixes, each by its slug (the letter's name after its date and sender, lower-case words and hyphens; never a project's
name). A release without a manifest may carry the same line in its own CHANGELOG entry. `factory apply kit` refuses a
list that is not slugs, prints it in the plan with how many wait in `issues` (at its top or in `waiting/`, v17.4), and hands it to the millwright
with the job: after the window's changes read back, or, with no change to make, as a job of its own. For each named
letter still in `issues`, at its top or in `waiting/`, the millwright replies to its sender in one line ("fixed in vN: <what changed>")
and files it; a letter the release does not name stays. The kit's own manifests carry an empty list: the kit cannot
name a factory's letters.

## Release names (v2.0.0)

**A release is three numbers, always: `v2.0.0`,** each of 1 to 4 digits with no zero before it. `v2.0`, `v20` and `2.0.0` are not
releases, and `factory apply kit` refuses them. The first says a fresh install or work of the owner's, the second that something was
added and `factory apply kit` installs it, the third that it only fixes. **The order is numeric by part:** v2.0.0 < v2.0.1 < v2.1.0 <
v2.10.0. Every walk, plan and check compares releases that way (`fleetkit.number`), and so do the CHANGELOG's table (newest first),
the manifest's name (`upgrades/v2.1.0.toml`), the vault's `factory: v2.1.0 | ...` line and the monitor's upgrade rows (one day's
releases in release order). A letter's file name has no dot, so the vault's letter for v2.1.0 is `...-factory-upgrade-v2-1-0.md`; its
subject and its `factory:` line keep the dots.

**The first generation (v1 to v21.11) is not walked.** Its tags stay in the repository and are read as no release. A factory whose
`project.kit_release` is one of them is refused every install, in one line: this kit is installed fresh, in new folders.

## Catching up across several releases (v14)

**From `project.kit_release` vM to vN, the run walks every tagged release after vM up to vN, in release order**
(from v2.0.1 to v2.1.1: v2.1.0, then v2.1.1). The plan lists each
with its CHANGELOG line. The root-owned parts and the pinned hooks are installed once, from vN. The releases'
manifests, each read from its own tag, are merged into one update window: on a path two releases change, the later
release's changes win and the earlier ones are left out of the plan, which says so. The vault gets one letter for the
walk, with each release's own `factory:` line, in order; `kit_release` becomes vN only after it.
`<tools_dir>/fleet/catch-up.json` records that it went, so a run that stops partway never sends it twice; `<tools_dir>/fleet/applied.json` records the releases the last run walked, and `factory
verify` reads back their merged list, from the window while it is open and from that record after. **Going
backwards** (vN older than `kit_release`) is refused unless `--downgrade` is given, and then only vN's own manifest
is applied and nothing of the releases since is undone. `factory status` and the monitor's Health show
`kit vM · latest vN · K behind`, with each missed release's line, from the kit checkout's tags: nothing reaches the
network by itself, the owner fetches.

## One fence for every factory on the machine

The managed settings hold one entry that is the same for every factory: the dispatcher,
`<ops.dispatch_dir>/dispatch.py` (default `/usr/local/lib/code-factory/`). Beside it, root-owned like it, sits
the registry `factories.json`: for each factory, by slug, its root, its `factory.toml`, its pinned fence and the
release it runs. `factory apply kit vN`, in order, before anything changes:

1. reads the registry and refuses if another factory has this one's slug at another root, if this root holds or
   is held by another's, or if another uses this `ops.seal_bin`. An unreadable registry is refused too.
2. pins the release's `hooks/` (read from the tag, tests left out) into `fence.pin_dir`, `<tools_dir>/hooks`,
   replacing the old pin as one rename;
3. installs (sudo) the dispatcher, unless the registry records a newer release's; then the registry with this
   factory's entry added or updated and every other entry copied as found; then the managed settings, if they
   differ. A managed fence entry from before the registry (one factory's own fence) is replaced; one that runs
   a dispatcher in another folder is refused.

For every tool call in every session on the machine, the dispatcher takes the session's project directory
(`CLAUDE_PROJECT_DIR`, never the call's working directory) and finds the registered root that holds it,
longest first. Under none: not a factory session, let through. Under one: that factory's own pinned fence
runs, `hook.py --managed --strict --config <its factory.toml>`, so two factories on different releases each
run their own. `--strict` refuses every write from a session under the root that is none of its agents (reads
pass). The registry missing or unreadable, or the fence missing, slow or broken: refused. **Since v10,** when the
fence allows a Read, Grep, Glob, LS or Bash call, the factory's pinned read hook runs next on the same call, inside
the same time limit. The registry entry says whether the release pins one (`"read": true`); an entry that says so
with no read hook in its pin is refused, so a pin that loses its read hook does not quietly stop reading.

**The merge trigger (v10).** `factory apply` also installs, by sudo, `post-commit` and `post-merge` in
`<dispatch_dir>/githooks/<slug>/`, filled in with the inspector's session and each crew repository's tracked branch
(`agents.<stem>.branch`, default `main`), and sets every crew repository's `core.hooksPath` to that folder; no hook
file lives in a repository, and the vault and its `Conformance/` get none. A repository with git hooks of its own, or a
hook path another factory set, is refused before anything changes. The write fence refuses any agent's command that
names `core.hooksPath` and any hand edit of a `.git/config`.

`factory verify` also checks the managed settings, this factory's registry entry and pin, and every crew repository's
hook path. With no window open it runs the same read-back of what `project.kit_release` installed and closes nothing,
so the owner can run it on a schedule (a line in their own crontab, say `factory verify` hourly); exit 1 names each failure.

## Format

```toml
release = "v2.3.0"            # must equal the file's name

[[change]]
what = "trades import the overlay first"   # one line, shown in the plan and in verify
agents = "type:trade"                      # "*" (default), a stem, "type:<type>", or a list of those
path = "{dir}/CLAUDE.md"                   # one file per selected agent
check = "first_line"                       # how verify reads it back
expect = "@{roots}/{stem}.md"

[[change]]
what = "the vault drains its inbox on Stop"
agents = "vault"
path = "{dir}/.claude/settings.json"
check = "settings_hook"
event = "Stop"
expect = "{hooks}/drain_inbox/drain-inbox.sh {stem}"
```

| Check | Passes when |
|---|---|
| `first_line` | the file's first line is exactly `expect`; when `expect` is an import (`@<path>`), an import of the same real file passes however it is spelled: relative to the file that holds it, absolute, through `~` or a link, as Claude Code resolves an import (v18.1). An import of another file, or of one that is not there, fails |
| `contains` | the file contains `expect` |
| `settings_hook` | the settings file has a hook on `event` (PreToolUse, PostToolUse, Stop, SessionStart, UserPromptSubmit, SubagentStop; PreCompact from v17.8, PostCompact from v17.9) whose command is exactly `expect` |
| `exists` | the file exists (`expect` not needed) |
| `settings_value` | the settings file's top-level `key` is the JSON value `expect` gives, of the same type: `expect = "{context}"` passes `400000`, never `"400000"` (v15.4) |
| `same_as` | the file is byte for byte the kit's file `expect` names (a path in the kit, `agents/trade/review.md`), as the release has it at its tag. For kit-owned files: a check for a string in them passes a rewritten one |

### A whole release's manifest (V20)

A whole release that rolls point releases up gives, in one file, the state each type ends in after them:

```toml
release = "v2.4.0"
carries = ["v2.3.1", "v2.3.2"]                    # their manifests are not read in a walk that holds v2.4.0

[[retired]]                                       # read back: no agent of the type, no session of it up
type = "orchestrator"
what = "the planner plans the board and writes the work orders"

[repositories]                                    # read back on every crew repository
hooks = ["post-commit", "post-merge", "commit-msg"]
```

- **`carries`:** in a walk that holds the release, each release it names is not read from its own manifest (its
  `closes` still are). Its changes are this file's, so the window has one list, and a change is never read twice. The
  plan says which it carries. Its list is the carried releases' changes, as the latest of them has each.
- **`[[retired]]`:** `factory verify` reads back that no table of the type is read as an agent (`factory_config` reads
  it as retired) and that no session of it is up: `ok   retired    <type> (<stems>)`.
- **`[repositories]`:** `factory verify` reads back, for each crew repository, that its `core.hooksPath` is the factory's
  trigger folder and that each hook named is in it: `ok   repository <path>: <hooks>`. The hooks are installed
  root-owned by the install, never by the window.

Placeholders in `path` and `expect`, filled per agent: `{stem}`, `{type}`, `{dir}`, `{model}`, `{context}`, `{root}`,
`{kit}`, `{hooks}`, `{roots}`, `{vault}`, `{correspondence}`. An unknown placeholder refuses the release.

## Who writes a settings change

A change to an agent's `.claude/settings.json` (`contains`, `settings_hook`, `settings_value`) that `factory.toml`
gives is the kit's to write, never the millwright's (v18.1). `factory apply kit` reads every agent's settings before it
works out the window: a file as the kit last wrote it, or edited only toward what `factory.toml` gives, is written as
`factory.toml` gives it on the owner's yes, so its changes are in place and the window never lists it. A file edited
by hand is kept and shown with its edit; the plan names each check that will fail because of it, and `--yes` is not an
answer to that. A file the kit has no record of (a factory made before v14), or that is missing, keeps the old way: its
changes go in the window. The window holds only what the kit cannot write.

## What a window never opens

The manifest is refused, before anything changes, if a path lies outside `project.root`, or is
`factory.toml`, the window file, anything in the kit or the pinned hooks, or anything under `project.data_dir`. The fence
refuses `factory.toml`, the window file and the kit's `hooks/` even if a window lists them. A window lists
files: never a folder, never a delete. It opens only for an agent of type `millwright`, and closes at
`expires_at` whether or not `verify` has run, or when a `verify` passes; a failed `verify` leaves it open, so the
millwright can fix what it missed (v18.1), and its `factory window check` reads the window back without closing it.
While one is open, the next release is refused.
