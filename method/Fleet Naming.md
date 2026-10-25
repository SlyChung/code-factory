---
title: Fleet Naming
tier: 01 Method
status: current — approved by the owner 2026-10-07; applied 2026-10-10 by one run of the move script, which read itself back. Old-to-new paths are in [[Moved Paths]]
version: 3
source: The owner's decisions of 2026-10-05 to 10-07, relayed by claude_core (correspondence/vault/handled/); the survey by vault from the tree, conda, tmux, the crontab and the chain, checked against each trade's WO-48 report
updated: 2026-10-10
tags: [method, shared, naming, proposed]
---

# Fleet Naming

> **This page names agents, repositories, sessions, envs and mailboxes.** Payload and archive
> filenames are [[Naming Convention]] — and unqualified, "the naming convention" means that page.

## 1. The rule — one stem per agent

> **The owner:** *"the agents and folder structure i want to be short"* · *"i want vault_agent renamed
> to vault. its redundant to say agent"* · *"yes short includes the mailboxes an correspondance as
> well"* · on envs: *"id rather it be labelled with eliot, then i can clear out some old envs, and
> i know what project each goes to"*

**Every name an agent has derives from one stem.** One namespace carries a declared prefix:

| Namespace | Form |
|---|---|
| repository directory | `<stem>`, under a trade's folder where one exists (`daemons/<stem>`) |
| tmux session · SendMessage address (`claude -n`) · `correspondence/<stem>/` | `<stem>` |
| **conda env** | **`eliot_<stem>`** — one per agent that has code. **An agent with no code has no env**, and gets one only when it has code and a declaration |
| fence lane | the agent → the path it owns. **A lane never covers another agent's repository** (the fence matches by prefix, `hook.py:140`), so `daemons/` takes one lane per repository |

**Code is out of scope:** a package may be named for what it does, and nothing written moves.
**`calender_pipeline` → `calendar_pipeline` touches no data** — measured 2026-10-06: the chain
holds 411 entries with `pipeline: "calendar"` and none with `calender`, and no archived object or
inbox filename contains `calender`. The misspelling now lives only in its conda env.
**The chain's past is never rewritten**, whatever a rename does.

## 2. The roster

| Agent before the move | Stem | Repository | Env |
|---|---|---|---|
| `vault_agent` | **`vault`** | **stays at `ELIOT/_claude_docs/_claude_docs`** (§4.6) | none |
| `memory_trunk` | **`trunk`** | `ELIOT/trunk` | `eliot_trunk` |
| `dragoman_daemon` | **`dragoman`** | `ELIOT/daemons/dragoman` | `eliot_dragoman` |
| `sandman_daemon` | **`sandman`** | `ELIOT/daemons/sandman` | **none until it has code** |
| `pipelines` | `pipelines` | `ELIOT/pipelines` (`calendar_pipeline` inside it) | `eliot_pipelines` |
| `parsers` · `graph` | unchanged | unchanged | `eliot_parsers` · `eliot_graph` |
| `orchestrator` · `inspector` | unchanged | unchanged | none |

**Only the five envs named for an agent are renamed by the move.** The per-pipe and per-parser envs
keep their names, `calender_pipeline`'s spelling included; whether they fold into `eliot_pipelines`
and `eliot_parsers` is decided by the declarations (§4.9), not by a rename.

**The launcher roster (`agents.conf`) is the owner's; the script installs his and writes none of its
own.** `claude_core` reported it written to this table; **neither it nor `eliot-agents.sh` is on
this machine** (searched 2026-10-07) — the script installs them only from a folder he names.
**Nobody runs `up` or `envs --create` before the move.** **The trunk keeps its package name `eliot-trunk-read`, its import `eliot_trunk`
and every tag**; consumers re-pin to the new path. **`eliot_trunk` then names two things in two
namespaces** — the conda env `trunk` runs in, and the Python module every consumer imports. Neither
is renamed; a reader of a traceback or an `import` means the module, a reader of `conda activate`
means the env.

## 3. Python 3.10 — the floor for every new env

> **The owner:** *"its not by accident, its slightly arbitrary but i know everything i want run will
> work on 3.10, i had trouble with local llms on 3.11 while ago, but if we move forward i want full
> ai capability, and i dont want to move forward right now"* · and, 10-06: *"we can leave the
> higher version envs alone, but i want it noted and i want all new envs made for 3.10"*

**Every env created from now is 3.10. Nothing existing is migrated to reach it.** The reason is
tied to local LLM tooling and the open LLM-and-judgment-ledger decision; an upgrade argues against
it. 3.10's upstream security support ends in October 2026 — recorded, not a reason under his rule.

**Above 3.10 today, kept as they are** (measured 2026-10-05): `price_pipeline`'s conda env, **3.13**,
run by cron; `drop_pipeline/.venv` and `daemons/dragoman/.venv`, **3.12.3**. All three suites are
also green on 3.10 (WO-49). Every other ELIOT env is 3.10.

> **Each declaration states its own Python version beside its dependencies**, and the rebuild
> script reads it. A script that assumed a fleet default would rebuild `price_pipeline` at 3.10.

## 4. How it is applied — once

1. **The owner approves this page.**
2. **Clean trees.** An uncommitted change refuses the move; untracked files move with their
   directory.
3. **One script, written by the `orchestrator`, run by the owner**, with every live agent stopped:
   repositories, fence lanes (four mailbox lanes included), root imports, `additionalDirectories`,
   the `eliot` symlink, tmux sessions, trunk re-pins, editable installs, and **cron lines rewritten
   by the script while paused** — each owner's `deploy_crontab.txt` carries the new path before
   its installer runs again. **Code that builds a moved path or an old mailbox name is fixed and
   committed before the run, correct on both sides of it**, since no session runs during it. **Envs are renamed, never cloned, and the script checks the old name is gone.**
   **Mailboxes move with their contents, counted on both sides.** **The two `.venv`s move as they
   are, with broken console scripts until step 9** — the interpreter survives a move, `bin/`
   scripts' shebangs do not. **Measured 2026-10-07: nothing in the fleet calls a console script from
   either** — cron and code call only `.venv/bin/python` (2 cron lines, 8 references); the one other
   reference is `drop_pipeline`'s README, `.venv/bin/pip install`, **which becomes
   `.venv/bin/python -m pip install`** until each venv is rebuilt from its declaration.
   **The script also writes the old-path → new-path map** for every directory it moves, filed in
   the vault as [[Moved Paths]], so anything that recorded an old path — transcripts included —
   stays attributable.
4. **"Backup and undo for each step" is the script's own rollback. It is not a restore point for
   the data** — that is a separate goal, not yet written.
5. **Verified by reading back, not by exit code:** every agent's root import resolves to its page;
   `crontab -l` names no old path; **every mailbox holds the count it held, `handled/` subtree
   included**, counted recursively; **`run_watcher` and `eliot status` each read the chain from the
   new path, and the trunk's red-run letter targets a mailbox that exists.**
6. **The vault does not move** (the owner, 2026-10-07: option A). The outer `_claude_docs` is the
   Syncthing share "Eliot Vault" (send-receive, three peers, no versioning on this machine) and
   Obsidian's vault root; moving the vault out of it would read to every peer as a deletion. **Its
   session, mailbox and SendMessage address still take the stem `vault`; only the directory keeps
   its path.** The script touches neither the share nor the desktop app's folder grant.
7. `vault` rewrites every root page and vault path to the new names (2026-10-10), then the agents restart. **Each owner commits what the move edited in its repository before taking new work.**
8. **One inventory, reported to the owner and not acted on:** every conda env on the machine, its
   Python version, its size, and which agent claims it. **Deleting another project's env is his.**
   `eliot_test_env` carries the prefix with no owner: claimed by an agent, or renamed out of the
   namespace on his word.
9. **Then** each repository declares its dependencies and Python version, and its env is rebuilt
   from the declaration.
