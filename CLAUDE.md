# code-factory: working on the kit

This repository is the **code factory kit**: the agent bases, the method pages, the mail protocol, the hooks, the
owner's `factory` command, the factory's MCP server and the monitor that every factory installs as a release. A session here
changes the kit. It never works on a project's product, and it never runs inside a factory.

The kit changes only here. A project's own rules live in its vault, never in the kit. A factory's agents never edit
the kit: they report problems to their factory's `issues` mailbox, and the millwright
(`agents/millwright/charter.md`) installs releases and diagnoses faults. It never writes an installed kit: it files a
repair, one diff with its test, which the kit applies within its limits (`bin/repair.py`) and reports to kit development for a
release here to carry or leave.

A session working on someone else's contribution follows the same rules; `CONTRIBUTING.md` says how a change is
proposed.

## Start of every session

1. Read `docs/build/PLAN.md` (milestones and where things stand), the last 30 lines of `docs/build/PROGRESS.md`,
   `docs/build/OPEN.md` (what the owner has parked) and the top of `CHANGELOG.md`.
2. If the task names a design package or a brief, read it before the code. Where it disagrees with the code about what
   exists, the code wins; about what to build, the brief wins; where it disagrees with itself, ask the owner.
3. Say in one line which milestone you are on and what is next, then work.

## Where you write

**In this repository, on the branch the session was given.** Commit there and push there. **The owner merges and
tags**: never push to `main`, never tag, never merge your own pull request.

Nothing outside the repository: no project's vault, mail folder, repositories or factory settings, no live MCP server
or monitor, no crontab, systemd or anything root-owned. `docs/build/overlays/` is a record of what one project's vault
was asked to adopt; don't edit it.

## What you never read or commit

- A project's data, session transcripts, letter bodies, `*.env`, keys and tokens.
- Anything personal in a commit, a test fixture or a message. If a fixture needs realistic data, take the shape and
  invent the values: an invented store, `wo7`, `p1-t2-builders`.

## How you work

- **Tests first.** Every behaviour change gets a test that fails on the code before it. Show that failure and log its
  count, then make it pass. Every hook and every command has tests.
- **Real counts.** Report the real exit code and the counts, and name every skip. Red means you don't commit.
- **Run the suites as an ordinary user.** A container that runs as root makes `fleet-seal`'s tests fail by design:
  - `python3 -m unittest discover -s tests` (the kit; pytest must be importable for `tests/test_factory_req.py`)
  - `python3 -m unittest discover -s bin/tests` (the owner's commands)
  - `python3 hooks/write_fence/tests/run_suite.py` (the fence's own count)
  - in `monitor/`: `python3 -m unittest discover -s tests`, `node --test tests/*.test.js`, and in `monitor/mod`,
    `node --test test/*.test.js`
  - or all six at once, in parallel: `python3 run_tests.py` (`--serial` runs them as above, one after another)
- **Quick while you build, full before it is ready.** At each push of a draft: `python3 run_tests.py --changed <base>`,
  the files that cover what changed and a small core. It says it is quick and never passes for a full run. **Full:**
  before a pull request is marked ready, after each round of its review, and on the commit to be merged. A release
  reports a full run's counts only.
- **A test file takes 30 seconds at most,** or `LONG` in `run_tests.py` names it with its reason. A new file's time:
  `python3 run_tests.py --file <it> --record`.
- **Python.** The kit's own tools need 3.11+ and the standard library; they read `factory.toml` with `tomllib`. What
  runs inside a project's repositories (`testing/`) and in agents' environments stays on 3.10. The collector and the
  dispatcher are stdlib-only.
- **Generic means generic.** No project's name, path, person, host or address goes in `agents/`, `method/`, `mail/`,
  `hooks/`, `bin/`, `testing/`, `upgrades/` or the other folders `tests/test_agents.py` scans. A concrete work-order
  number counts too. Anything project-specific is a setting in `factory.toml`. The deny-list check runs in CI with the
  owner's secret (`FACTORY_DENYLIST`); a fork's pull request gets no secret and checks the committed shapes only.
- **Enforcement fails closed.** The fence, the read hook and the dispatcher refuse when they cannot decide. Where a
  hook can only read command text, the charter carries the rule and the CHANGELOG says so. When the scanner
  (`hooks/write_fence/bash_scan.py`) changes, its pin in `hook.py` changes with it.
- **Caps:** a charter under 1,500 words; a method page or the protocol under 2,000; a session-start file (this one
  included) under 1,500.
- **Small commits**, named for their milestone or their purpose (`V5: the read hook`, `review: ...`). Name the paths;
  never `git add -A`.
- **Log as you go.** One dated line per finished step in `docs/build/PROGRESS.md`, saying what changed, what you
  decided and the counts. Tick its box in `PLAN.md`. A release gets its `CHANGELOG.md` entry, which lists every default
  that one edit can undo, and, when agents' files change, an `upgrades/vN.toml` that names agents by type only.

## Decide, or stop and ask

**Decide yourself** anything one edit can undo: file layout, names inside the kit, how a test is written, how a page
is cut. Put the choice in your PROGRESS line, and in the CHANGELOG's defaults if it reaches a factory.

**Stop and ask the owner** before anything that:
- changes how agents behave in a way the brief doesn't already say;
- touches anything outside this repository, or a running service;
- would put anything personal or secret in a commit;
- contradicts the brief, a decision in `OPEN.md`'s Closed list, or a source, where you'd have to choose which is right.

Ask with the options and your default, in one message, then keep working on something else. A call nobody has made
goes in `OPEN.md`, with what the kit does until it is decided.

## A pull request

Open one when a release or a fix is ready, for the owner to merge. Its description says what changed, the bugs fixed
on the way, the decisions the owner should check, and the real counts. Watch it: fix red CI on the branch, and work
review comments item by item, each fix shown failing first. The owner tags the release after merging.
