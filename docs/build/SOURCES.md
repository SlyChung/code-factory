# Sources

Where each part of the factory lives in ELIOT today. Paths are relative to the ELIOT root; `VAULT` is
`_claude_docs/_claude_docs`. `seed.sh` copies the **Copy** rows; **Read** rows are reference only.

**Your sources describe a system that has changed often.** A page dated before 2026-10-12 may describe
routing that no longer holds. When two sources disagree, the newer one and the code win; note the
disagreement in PROGRESS.

## Copy (seed.sh does this)

| Part | Source | Lands in |
| --- | --- | --- |
| Write fence | `_tools/write_fence/`, `_tools/enforcement_hook/bash_scan.py` | `hooks/write_fence/` |
| Inbox drain | `_tools/drain-inbox.sh` (installed by `_tools/write_fence/install.sh`); tests from `orchestrator/work/usage-gate/tests/test_drain_inbox.py` | `hooks/drain_inbox/` |
| Usage gate | inside `_tools/write_fence/`: `usage_gate.py`, `meter_status.py`, `statusline_meter.py`, `usage/threshold`; seeded with the fence | `hooks/write_fence/`, split to `hooks/usage_gate/` in M4 |
| Page caps | `VAULT/tools/capcheck.py`, `VAULT/tools/hooks/pre-commit` | `hooks/capcheck/` |
| Vault base | `VAULT/CLAUDE.md`, `VAULT/.claude/settings.json` | `agents/vault/` |
| Orchestrator base | `VAULT/_roots/orchestrator.md`, `orchestrator/.claude/settings.json` | `agents/orchestrator/` |
| Inspector base | `VAULT/_roots/inspector.md`, `inspector/.claude/settings.json` | `agents/inspector/` |
| Trade base | `VAULT/_roots/pipelines.md`, `pipelines/.claude/settings.json` | `agents/trade/` |
| Specialist base | `VAULT/_roots/sandman.md`, `daemons/sandman/.claude/settings.json` | `agents/specialist/` |
| Method | `VAULT/01 Method/shared/` How the Fleet Works, Failure Modes, Testing, Fleet Naming; `VAULT/03 Registers/shared/What You May Do Without Asking.md`; `VAULT/_roots/CODE_STYLE_V3.md` | `method/` |
| Mail protocol | `correspondence/README.md` | `mail/PROTOCOL.md` |
| Launcher | `~/bin/eliot-up.sh`, `~/bin/eliot-agents.sh` | `bin/` |
| Ops scripts (WO-160) | `orchestrator/work/fleet-ops/` | `bin/fleet-ops/` |
| Mailroom | The owner's mailroom repository (default `~/mailroom`) | `mailroom/`, history kept |
| Monitor | `monitor/` (also GitHub `eliot-monitor`) | `monitor/`, history kept |

## Read, don't copy

| What | Where | Why you need it |
| --- | --- | --- |
| The other trade charters | `VAULT/_roots/parsers.md`, `graph.md`, `README.md` | what's common to all trades vs one trade's own |
| The long-lived specialists | `trunk/CLAUDE.md`, `daemons/dragoman/CLAUDE.md` | how a specialist's `CLAUDE.md` mixes agent and component |
| A component's `CLAUDE.md` | any repo under `pipelines/` or `parsers/` | the component template |
| Crews today | `.claude/agents/` in a trade's directory, if present | the crew template |
| What runs outside the fence | `VAULT/03 Registers/shared/Outside the Fence.md` | the monitor's and mailroom's boundaries, the ops scripts, the root-owned parts |
| Old to new paths | `VAULT/03 Registers/shared/Moved Paths.md` | anything that still names a pre-10-10 path |
| Upgrade history | `VAULT/01 Method/shared/Decision Log.md`, the `factory:` lines | already in `CHANGELOG.md`; check it matches |
| How the fence is installed | `VAULT/04 Open Questions/shared/Who Installs the Fence.md`, managed settings | where lanes live and who writes them |
| Roles today | `VAULT/01 Method/shared/How the Fleet Works.md` | the 10-12 routing: tasks from vault, orders only from the orchestrator |
| Monitor wire protocol | `monitor/mod/README.md` | what the mod may send: names, state, counts, never content |
| Mailroom rules | `VAULT/03 Registers/shared/Outside the Fence.md` §4 | its standing rules; its poke carries caller text today (F4) |

## Never

`data/`, `~/.claude/projects/`, letter bodies in `correspondence/`, any `*.env`, keys or tokens. If a source
you need sits behind one of these, ask the owner.
