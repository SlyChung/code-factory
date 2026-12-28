# Start here: Code Factory v2.0.0

From the owner's rework chat, 2026-12-28. For the orchestrator of the code factory project. **It replaces `V22-START-HERE-2.md`.** The rules on `docs/build/v22/START-HERE.md` still hold unless this page changes them.

"v22" was the working name. The release is **v2.0.0**, and every piece below is a part of it, not a release of its own. V22.1 to V22.3, already merged into `v22-dev`, are in it.

| Part | What it does | State |
| --- | --- | --- |
| 1. Names and versions | What everything is called, and how the kit and the project are numbered | **Ready: start here** |
| 2. Spaces | Each repository carries its own settings and page; one set of versions for the product | Being revised |
| 3. Own copies and merging | Each order on its own copy; the kit merges and pushes | Being revised |
| 4. Rooms | One agent for each room, short orders, places counted in subagents | Being revised |
| 5. The front desk | News out through the owner's tracker, spec changes in, a read-only server | To be written |
| 6. Start-up | The millwright builds a new factory and takes in a project under way | To be written |

**Build nothing from the V22.4 to V22.7 briefs.** They were written before these decisions.

## Rules

- **Reviews have no limit.** They go on until one comes back clean.
- **A full run on the exact commit to be merged,** after the last review's fix.
- **Push fixes in batches,** so the server's runs are not cancelled.
- **Do not wait for the owner.** Take a brief's default, or the choice one edit can undo, and write it in `docs/build/OPEN.md`. Stop only for what cannot be undone.
- **He merges and tags.**
- **A fix to the running factory goes to `main` first** and is merged into `v2-dev` the same day. Those fixes keep the old numbers (`v21.11`).
- **Nothing is installed in a real factory** until the start-up part's rehearsals have run through with nothing found.
- **The kit is general and public.** Nothing in it names a real project or is shaped for one.

## Decided by the owner, not to be reopened

- v2.0.0 is a fresh install in new folders. One factory is in use at a time.
- One standing agent for each room; documents belong to spaces. One environment for each room, and one set of versions for the whole product.
- Two orders at once in a repository. A place is one running subagent, and a room's unused places are lent.
- The millwright is the first agent started. It builds the factory, repairs it and restarts it, inside limits the start-up part will give.
- The mail covers only what is inside the factory. The outside goes through the owner's tracker, by the front desk.
- In a factory he does no merging, pull requests or reviewing.

## What he wants to hear

When a part is ready: its pull request, the full run's result, what the last review found, and the choices he should check, each in a line.
