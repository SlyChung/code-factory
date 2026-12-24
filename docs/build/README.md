# docs/build: the build record

This folder is the record of how the kit was built, release by release. It is not documentation of the kit as it
is today: for that, start at the [README](../../README.md), the [field guide](../field-guide.md) and the
[architecture](../architecture.md). Pages here are kept as they were written; an old one may describe something that
has since changed, and the newer page and the code win.

| File | What it is |
| --- | --- |
| [BRIEF.md](BRIEF.md) | the first brief, for v1: what the kit is and how it is cut from the first factory |
| [PLAN.md](PLAN.md) | the milestones and releases, each with its boxes ticked as it was built |
| [PROGRESS.md](PROGRESS.md) | the progress log: one dated line per finished step, what changed, what was decided, the test counts |
| [OPEN.md](OPEN.md) | the questions the owner parked: what the kit does until each is decided, and the closed ones with their answers |
| [factory.toml.md](factory.toml.md) | the settings reference: every key of `factory.toml`, its default and what reads it |
| [SOURCES.md](SOURCES.md) | where each part of the kit lived in the first factory before it was copied here |
| [seed.sh](seed.sh) | the script that copied those parts in, once, at the start |
| [INVENTORY.md](INVENTORY.md), [inventory/](inventory/) | the inventory of that seed: every file as seeded, generic, project-specific or dead, and the script that made it |
| [HARNESS-V14-K2.md](HARNESS-V14-K2.md) | one recorded proof, for v14: an agent editing another repository's `CLAUDE.md` under Claude Code's own checks |
| [overlays/](overlays/) | a record of what the first factory's vault was asked to adopt: each agent's project page at the time. Kept as a record, never edited |
| [v22/](v22/) | the v22 rework: where to start, and its briefs as the owner gave them; built on the branch `v22-dev` |
| [screens/](screens/) | screenshots of the monitor and the run console taken while building, by release; PROGRESS.md names each, and for most the sample or toy factory it was rendered from |

## Why the first factory is named here

The kit was cut from one running factory, the first factory, and this record says what was taken from it and what
it adopted, so it names that project, its agents and its components. The kit's own folders never do: `agents/`,
`method/`, `mail/`, `hooks/`, `bin/`, `testing/`, `upgrades/` and the rest are installed into other projects, and a
test (`tests/test_agents.py`, with the deny-list in `tests/denylist.txt`) fails if a project's name, path, host or
work-order number appears in them. Anything project-specific is a setting in a factory's `factory.toml`.
