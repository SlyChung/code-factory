# The release manifest: `upgrades/vN.toml`

A kit release that changes files in the agents' directories ships a manifest naming each change. The owner
runs `factory apply kit vN` (`fleet-apply kit vN`, its old name, works too); it reads the manifest **from the tag**, so what is installed is what was tagged.
If the manifest lists changes, the fence opens an **update window**: for `ops.update_window_hours`, the
millwright may write exactly the listed files and nothing else. The millwright is started with the job, makes
the changes, reports to the owner, and ends. The owner then runs `factory verify` (`fleet-apply kit verify`), which reads every
change back and closes the window, pass or fail.

A release without a manifest, or with no `[[change]]`, installs without a window.

## Format

```toml
release = "v3"                # must equal the file's name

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
| `first_line` | the file's first line is exactly `expect` |
| `contains` | the file contains `expect` |
| `settings_hook` | the settings file has a hook on `event` whose command is exactly `expect` |
| `exists` | the file exists (`expect` not needed) |

Placeholders in `path` and `expect`, filled per agent: `{stem}`, `{type}`, `{dir}`, `{model}`, `{root}`,
`{kit}`, `{hooks}`, `{roots}`, `{vault}`, `{correspondence}`. An unknown placeholder refuses the release.

## What a window never opens

The manifest is refused, before anything changes, if a path lies outside `project.root`, or is
`factory.toml`, the window file, anything in the kit, or anything under `project.data_dir`. The fence
refuses `factory.toml`, the window file and the kit's `hooks/` even if a window lists them. A window lists
files: never a folder, never a delete. It opens only for an agent of type `millwright`, and closes at
`expires_at` whether or not `verify` has run. While one is open, the next release is refused.
