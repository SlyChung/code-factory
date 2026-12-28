# Start here: Code Factory v2.0.0

From the owner's rework chat, 2026-12-28. For the orchestrator of the code factory project. **It replaces every earlier start page,** the one of 12-28 with only part 1 included. The rules on `docs/build/v22/START-HERE.md` still hold unless this page changes them.

"v22" was the working name. The release is **v2.0.0**, and every piece below is a part of it, not a release of its own. V22.1 to V22.3, already merged into `v22-dev`, are in it. **Build nothing from the V22.4 to V22.7 briefs.**

| Part | Brief | What it does |
| --- | --- | --- |
| 1 | `V2.0.0-1-NAMES-AND-VERSIONS.md` | What everything is called, and how the kit and the project are numbered |
| 2 | `V2.0.0-2-SPACES.md` | Each repository carries its own settings and page; one set of versions for the product |
| 3 | `V2.0.0-3-OWN-COPIES-AND-MERGING.md` | Each order on its own copy; the kit merges and pushes |
| 4 | `V2.0.0-4-ROOMS.md` | One agent for each room, short orders, places counted in subagents |
| 5 | `V2.0.0-5-FRONT-DESK.md` | News out through the owner's tracker, spec changes in, a read-only server |
| 6 | `V2.0.0-6-START-UP.md` | The millwright builds and keeps a factory; a project under way is taken in |

If part 1 is already being built from the first package: only its K1 has changed (v21.11 closed two of its faults), with one line added in K4 on the pending list.

## What runs side by side

He wants the whole thing worked on at once. This is how far that goes without parts writing over each other:

1. **First, alone:** part 1's K1, then its K2 and K3. Every other part writes the new names.
2. **Then four lines at once:**

| Line | Work, in this order |
| --- | --- |
| A | the rest of part 1 (K4 to K7) |
| B | part 2, then part 3, then part 4 |
| C | part 5 |
| D | part 6: K1 and K2, then K3 and K4 once line A's K4 and K5 are merged |

3. **Last, alone:** part 6's K5 to K7, when everything else is merged.

- **One session for each line,** with its own checkout and its own branch from `v2-dev`.
- **Shared files are the risk:** `bin/board.py`, `bin/floor.py`, `bin/theloop.py`, `hooks/factory_config.py`, the fence and the method pages. Before a line starts a K item, it says which of these it will change, and two lines do not rework one function at once.
- **Merge small and often:** a pull request for each K item or two. Each takes in `v2-dev` before its last full run.
- **Notes do not collide:** each part keeps its own progress file under `docs/build/v2.0.0/`, not the shared one.
- If usage or the server's test runs get short, line B comes first, then D.

## Rules

- **Reviews have no limit.** They go on until one comes back clean.
- **A full run on the exact commit to be merged,** after the last review's fix.
- **Push fixes in batches,** so the server's runs are not cancelled.
- **Do not wait for the owner.** Take a brief's default, or the choice one edit can undo, and write it in `docs/build/OPEN.md`. Stop only for what cannot be undone.
- **He merges and tags.** Everything goes into `v2-dev`. **Nothing goes to `main`, and nothing is tagged or installed, until he says so.**
- **A fix to the running factory goes to `main` first** and is merged into `v2-dev` the same day. Those fixes keep the old numbers (`v21.12`).
- **The kit is general and public.** Nothing in it names a real project or is shaped for one.
- **Where two briefs disagree,** the later part wins, and OPEN.md says so.

## Decided by the owner, not to be reopened

- v2.0.0 is a fresh install in new folders. One factory is in use at a time.
- One standing agent for each room; documents belong to spaces. One environment for each room, and one set of versions for the whole product.
- Two orders at once in a repository. A place is one running subagent, and a room's unused places are lent.
- The millwright is the first agent started. It builds the factory, repairs it and restarts it, inside part 6's limits.
- The mail covers only what is inside the factory. The outside goes through the owner's tracker, by the front desk.
- In a factory he does no merging, pull requests or reviewing.

**Not in v2.0.0:** releases of the project ready for him to sign, fix versions of the project, and lanes for bugs and features from the tracker. Do not start on them.

## What he wants to hear

When a pull request is ready: what it is, the full run's result, what the last review found, and the choices he should check, each in a line. Once a day, one line for each line of work.
