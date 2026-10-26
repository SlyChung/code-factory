# Inventory

M1, 2026-10-25. Every file in the repository after the seed, one row each, as seeded: no file was edited
for this page. Setting names refer to `docs/build/factory.toml.md`. Generated from `git ls-files`, so a row
is missing only if a file is.

**370 files: 77 generic, 264 ELIOT-specific, 29 dead.**

- **generic**: works for any project as it is.
- **ELIOT-specific**: needs settings, overlay text, or both, before it is generic.
- **dead**: superseded, stale or one-off; not carried into v1 unless the owner wants the record.

"Becomes overlay text" is what ELIOT's own overlay or vault keeps when the kit's copy goes generic. Line
numbers are the seeded file's.

## Findings

**1. Broken as seeded (expected: the parts moved, their paths didn't).** Fixed in M4, tested there.
- `hooks/write_fence/policy.json` points `bash_scan.path` at `../enforcement_hook/bash_scan.py`, which is
  not in the kit: every Bash call would fail closed. The copy beside it matches the policy's sha256 pin.
- `hooks/write_fence/tests/run_suite.py` needs the same absent path.
- `hooks/drain_inbox/tests/test_drain_inbox.py` imports the gate from its own folder; it lives in
  `write_fence/` until the split.
- `install.sh`/`uninstall.sh` list 8 agents; the policy has 10 (no sandman, no millwright).

**2. How the hooks are really wired.** The fence runs machine-wide from managed settings with `--managed`
(the refusals in this session show it), finding the agent from the project directory. Only the
orchestrator's `settings.json` still carries a per-agent fence entry, from before. The drain (Stop) and the
meter (statusLine) are per-agent entries in every `settings.json`, all pointing at ELIOT's `_tools/`. The
usage gate is not a hook of its own: the fence calls it before judging any write.

**3. The roster is not in the kit.** `bin/eliot-agents.sh` reads `~/bin/agents.conf`, which the seed did not
list. It is ELIOT's instance config, so it was read, not copied. Nine agents:

| Agent | Type (BRIEF) | Directory under the ELIOT root | Conda env |
| --- | --- | --- | --- |
| vault | vault | `_claude_docs/_claude_docs` | none |
| orchestrator | orchestrator | `orchestrator` | none |
| inspector | inspector | `inspector` | none |
| pipelines | trade | `pipelines` | `eliot_pipelines` |
| parsers | trade | `parsers` | `eliot_parsers` |
| graph | trade | `graph` | `eliot_graph` |
| trunk | specialist | `trunk` | `eliot_trunk` |
| dragoman | specialist | `daemons/dragoman` | `eliot_dragoman` |
| sandman | specialist | `daemons/sandman` | none |

Models and context windows are not in the launcher; they come from each agent's `settings.json` (vault Opus
400k; orchestrator, inspector, pipelines Sonnet 500k; sandman unset). The BRIEF's defaults are 400k for all
but trades (500k). The monitor files trunk and graph as "memory" and dragoman and sandman as "daemon"; graph
is a trade by its root page and vault audience folder.

**4. Stale or contradictory sources** (the newer one wins; carried into M2 and M3).
- `mail/PROTOCOL.md` uses `vault_agent` ~30 times and pre-move names, still routes "work packages" from the
  vault (L330-340) and sends sequencing questions to the orchestrator (L654). The 10-12 routing gives tasks
  and sequencing to the vault and work orders only to the orchestrator.
- `method/Testing.md` L70 reports to the orchestrator only; How the Fleet Works L37 says orchestrator and vault.
- `method/Fleet Naming.md` §4 (the move script) was applied on 10-10.
- `agents/trade/settings.json` allows `Bash(git commit *)`, which permits the `git commit -a` that How the
  Fleet Works L45 forbids.
- `CHANGELOG.md` lists v8 as proposed while saying v1-v8 predate the repo.
- `bin/fleet-ops/README.md` says 64 tests; the file has 65.

**5. Over the caps.** `mail/PROTOCOL.md` is 6,563 words. Every charter and method page is under 2,000
(largest: CODE_STYLE_V3 1,387, Fleet Naming 1,315, How the Fleet Works 1,249, vault charter 1,073).

**6. Dependencies.** The collector is stdlib only (checked). The mailroom needs the `mcp` package; the
monitor's `tools/render.py` needs Playwright (dev only). The monitor's tests run on `/usr/bin/python3.12`
and `fleet-env-promote` rebuilds with 3.12: new kit code targets 3.10, existing code keeps what it runs on.

**7. Privacy, for going public.** Nothing secret was found; these are personal or identifying.
- `agents/specialist/charter.md` L37 states the default of the owner's sleep window (the same page, L49,
  says such values stay out of git). It is in the seed commit; M2 replaces this page with a generic one.
- `mailroom/mailroom.example.json`: the placeholder host carries a machine label.
- `monitor/docs/INSTALL-item7.md` names a GitHub handle (one line).
- `hooks/write_fence/CHECKPOINT.md`, `REPORT.md` and `monitor/mod/README.md` L96 contain a home path.
- Checked and invented: all 21 fixture letters under `monitor/design/fleet-monitor-item7-awaiting/fixtures/`,
  and every sample and fixture JSON in `monitor/design/`.

**8. Not in the kit yet** (built later): `factory.toml`, `agents/millwright/`, an `agents/*/CLAUDE.md`,
`agents/trade/crew.md`, a component template, `examples/toy-factory/`, CI.


## Kit scaffolding and build docs

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `.gitattributes` | generic | — | — | LF everywhere |
| `.gitignore` | generic | — | — | L8-9 name the mailroom's files; `*token*` also matches monitor's tokens.css (M7 exception) |
| `CHANGELOG.md` | generic | — | v1-v8 are ELIOT history (kept: the kit's release line starts there) | v8 says `proposed` while L3 says v1-v8 predate the repo: fix at M8 |
| `CLAUDE.md` | ELIOT-specific | `project.name`, `project.root`, `owner.name` | one-time M/C brief (L6-8, L18-41, L66-69) | millwright session file, 593 words; rewritten to the steady-state charter at C5 |
| `README.md` | generic | — | seeding status L7-9, L36-40 | rewritten for a stranger in M7 |
| `agents/README.md` | generic | — | — | lists millwright/, not yet written (M2) |
| `agents/component/README.md` | generic | — | — | stub |
| `bin/README.md` | ELIOT-specific | — | — | names eliot-up.sh/eliot-agents.sh |
| `docs/README.md` | generic | — | — | stub |
| `docs/build/BRIEF.md` | ELIOT-specific | — | — | build docs for v1; ELIOT names allowed here |
| `docs/build/INVENTORY.md` | ELIOT-specific | — | — | build docs for v1; ELIOT names allowed here |
| `docs/build/PLAN.md` | ELIOT-specific | — | — | build docs for v1; ELIOT names allowed here |
| `docs/build/PROGRESS.md` | ELIOT-specific | — | — | build docs for v1; ELIOT names allowed here |
| `docs/build/SOURCES.md` | ELIOT-specific | — | — | build docs for v1; ELIOT names allowed here |
| `docs/build/factory.toml.md` | ELIOT-specific | — | — | build docs for v1; ELIOT names allowed here |
| `docs/build/inventory/gen_inventory.py` | ELIOT-specific | — | — | generator for this page and its header |
| `docs/build/inventory/inventory_header.md` | ELIOT-specific | — | — | generator for this page and its header |
| `examples/README.md` | generic | — | — | stub; toy-factory comes in M7 |
| `hooks/README.md` | generic | — | — | L7 stale (usage gate 'path to find') |
| `mail/README.md` | generic | — | — | stub |
| `method/README.md` | generic | — | — | stub |
| `seed.sh` | dead | — | — | ran once (M0); keep as the record of the seed, delete after M8 if the owner wants |
| `skills/README.md` | generic | — | — | stub |
| `tests/README.md` | generic | — | — | claims CI; none exists until M7 |

## Agents (`agents/`)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `agents/inspector/charter.md` | generic | `vault.rules_page` | — | 467 words; nothing ELIOT-only beyond two paths (L49-50, L54) |
| `agents/inspector/settings.json` | ELIOT-specific | model sonnet, context 500000, `permissions.deny_pages` | — | allows Edit in correspondence/vault/* and its own mailbox |
| `agents/orchestrator/charter.md` | generic | `mail.wo_prefix`, `vault.rules_page`, `owner.name` | L17-19 10-12 quote; L38-39 WO-80..83 example; L60 phase-4 gate; L75-76, L80 paths | 747 words; matches 10-12 routing. Stale: L39, L60 |
| `agents/orchestrator/settings.json` | ELIOT-specific | model sonnet, context 500000, `permissions.deny_pages`, `project.root`, fence command and timeouts | — | only file with a per-agent PreToolUse fence entry (pre-managed-settings); allow Edit(correspondence/**) |
| `agents/roots-README.md` | ELIOT-specific | `layout.roots_dir`, `caps.session_start`, `caps.combined` | the `_roots/` file list (L34-36) | describes ELIOT's vault `_roots/`; source for the import-line rule in M2 |
| `agents/specialist/charter.md` | ELIOT-specific | — | almost all: L13-49 are sandman's (sleep rule, contracts, WO-38/40) | 621 words; only L54-67 are specialist-generic. L37 states the owner's default sleep window (personal; see Findings) |
| `agents/specialist/settings.json` | ELIOT-specific | — | — | sandman's: no model, no context, no permissions; drain + statusLine only |
| `agents/trade/charter.md` | generic | `trade.components`, `vault.component_map` | pipelines-only: L13, L17, L20-35 (components, trunk ownership, sha256/source/identity, no test writes under trunk), L54 | 539 words; this is pipelines' root. Common to trades: L15-18, L40-47, L50-62 |
| `agents/trade/settings.json` | ELIOT-specific | model sonnet, context 500000, `crew.types`, `trade.vault_dirs` | — | `Bash(git commit *)` also allows `git commit -a`, which How the Fleet Works L45 forbids |
| `agents/vault/charter.md` | ELIOT-specific | `project.name`, `owner.name`, `layout.correspondence`, `vault.tiers`, `vault.audiences`, `vault.index_page`, `vault.rules_page`, `caps.*` | L3-5 name and quote; L7-8 design-session folders; L29-43 tree; L57-58 audience dirs | 1,073 words. Generic body L7-27, L45-118. Stale: L52-53 legacy paths, L61-63 read fence 'being removed', L70 phase wording |
| `agents/vault/settings.json` | ELIOT-specific | `agents.vault.model` opus, `agents.vault.context` 400000, `project.root` | — | Stop: drain; statusLine: meter. No PreToolUse (fence comes from managed settings) |

## Method (`method/`)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `method/CODE_STYLE_V3.md` | generic | — | — | 1,387 words in the owner's voice; title says CODE_STYLE.md; L57, L74 unfilled placeholders |
| `method/Failure Modes.md` | generic | — | incident stories L37-43 (names) | 732 words; checklist generic |
| `method/Fleet Naming.md` | ELIOT-specific | `naming.env_prefix`, `naming.python`, `naming.stem_pattern` | §2 roster L38-61; §3 the owner quotes | 1,315 words. §1 rule and §3 floor generic; §4 move script L81-118 dead (applied 10-10) |
| `method/How the Fleet Works.md` | generic | `owner.name`, `mail.wo_prefix`, `caps.letter` | L19 design-session list; L107 trunk/dragoman | 1,249 words; current (10-12 routing). Rename to How the Factory Works in M3 |
| `method/Testing.md` | generic | `test.guard_env`, `test.guard_marker` | L28-30, L51, L57 (trunk, weather_parser examples) | 608 words; dated 09-28. L70 'report to orchestrator' only: stale vs How the Fleet Works L37 |
| `method/What You May Do Without Asking.md` | generic | — | L16 Outside the Fence link; L29 WO-53; L32-34 incident | 558 words; rows generic |

## Mail (`mail/`)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `mail/PROTOCOL.md` | ELIOT-specific | `layout.correspondence`, `layout.broadcast`, `owner.mailbox`, `mail.wo_prefix`, `mail.dl_prefix`, mailroom senders | L93-107 layout; L119-175 re-addressing history; L403-419 mailroom; L421-490 poke incidents | 6,563 words: 3× the cap. ~30 `vault_agent` and pre-move names; L330-340 'work package' and L654 sequencing contradict 10-12. M3 rewrites, not trims |

## Write fence (`hooks/write_fence/`)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `hooks/write_fence/CHECKPOINT.md` | dead | — | — | 09-28 report, 791 checks; stale; contains a home path |
| `hooks/write_fence/REPORT.md` | dead | — | — | same as CHECKPOINT |
| `hooks/write_fence/bash_scan.py` | generic | `fence.system_temp` | docstring spec refs (EH stages) | 1,644 lines, stdlib, Python 3.10+ (glob root_dir). sha256 prefix 8a4e5eac8ec7b824 matches the policy pin |
| `hooks/write_fence/hook.py` | ELIOT-specific | `fence.banner`, `layout.*`, `fence.hook_dir`, `fence.policy_file`, `layout.roots_dir`, `gate.escalate_to`, `owner.mailbox` | RULES prose L24-33 (WO-30) | PreToolUse fence; `--managed` mode finds the agent from CLAUDE_PROJECT_DIR. Gate parts L108-133, L153-156 move with the gate |
| `hooks/write_fence/install.sh` | ELIOT-specific | agent list L18-27 (derive from `[agents]`) | — | 8 agents, policy has 10 (no sandman, millwright); per-agent install superseded by managed settings |
| `hooks/write_fence/policy.json` | ELIOT-specific | every key: becomes `[fence]` + `[agents.*]` | agent lanes | the only lane definition. **Broken in the kit:** `bash_scan.path` points at ../enforcement_hook/ (absent) → every Bash call fails closed (M4) |
| `hooks/write_fence/tests/run_suite.py` | ELIOT-specific | fixture agent names | WO group docstrings | stdlib, hand-rolled; **broken in the kit:** needs _tools/enforcement_hook/bash_scan.py. L481-703 gate tests move with the gate |
| `hooks/write_fence/uninstall.sh` | ELIOT-specific | same 8-agent list | — | restores .fence-bak files |

## Usage gate (inside `hooks/write_fence/` today; split to `hooks/usage_gate/` in M4)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `hooks/write_fence/meter_status.py` | ELIOT-specific | `gate.meter_file`, `gate.threshold_file` | — | CLI, exit 3 = HOLD; called by the drain |
| `hooks/write_fence/statusline_meter.py` | ELIOT-specific | `gate.meter_file`; env ELIOT_METER_FILE | WO-30 | statusLine writer; every agent's settings point at it |
| `hooks/write_fence/usage/threshold` | ELIOT-specific | `gate.threshold` = 87 | — | data file; becomes the setting |
| `hooks/write_fence/usage_gate.py` | ELIOT-specific | `gate.threshold` 87, `gate.hold_seconds` 600, `gate.stop_margin` 5 | WO-30 provenance | pure logic; moves to hooks/usage_gate/. Missing/malformed meter gates (fails closed) |

## Inbox drain (`hooks/drain_inbox/`)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `hooks/drain_inbox/drain-inbox.sh` | ELIOT-specific | `project.root`, `layout.correspondence`, `layout.broadcast`, `layout.frozen`, `drain.*`, `caps.letter`, `vault.rules_page` | rules text L164-178; DL-046; header history | Stop hook, agent from argv. Dead block L214-228. GNU stat. Calls meter_status.py by ELIOT path |
| `hooks/drain_inbox/tests/test_drain_inbox.py` | ELIOT-specific | fixture agent `graph` | WO-31 | **broken in the kit:** imports usage_gate from its own folder (fixed by the M4 split) |

## Page caps (`hooks/capcheck/`)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `hooks/capcheck/capcheck.py` | ELIOT-specific | `caps.*` (all numbers, exempt folders, tiers, index file, letter cutoff) | rulings L2-12 | git pre-commit tool, not a Claude hook; assumes it sits in the vault's tools/. No tests |
| `hooks/capcheck/pre-commit` | ELIOT-specific | `caps.*` repeated in prose | The owner quote | /bin/sh; stale 'switch to blocking' text |

## Commands (`bin/`)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `bin/eliot-agents.sh` | ELIOT-specific | `project.root`, roster file, `launcher.stagger` 2, `launcher.stop_timeout` 15, `naming.env_prefix`, `naming.python`, `launcher.agent_env_var`, `launcher.claude_args` | naming standard header | up/down/restart/status/envs/attach; reads ~/bin/agents.conf (not in the kit; ELIOT's roster) |
| `bin/eliot-up.sh` | ELIOT-specific | `launcher.plugin_dirs` | monitor off-switch comments | wrapper; becomes factory-up (M5) |
| `bin/fleet-ops/README.md` | ELIOT-specific | managed-settings path, fleet-seal path | WO-160, roadmap goal 17 | says 64 tests; file has 65 |
| `bin/fleet-ops/fleet-apply` | ELIOT-specific | `ops.conda_envs_dir`, `ops.installer_path`, `ops.system_python` | — | applies a repo's crontab/units with sha256-pinned installer; dry run first. Not `kit vN` yet |
| `bin/fleet-ops/fleet-env-promote` | ELIOT-specific | env-name pattern, `ops.rebuild_python`, `ops.rebuild_script`, `naming.python` | — | rehearse-then-swap a conda env |
| `bin/fleet-ops/fleet-repo-new` | ELIOT-specific | `ops.trades` (from registry) | — | new repo under a trade folder; does not register it |
| `bin/fleet-ops/fleet-seal` | ELIOT-specific | `ops.seal_root` (data/primary) | — | root via sudo; sets append-only flag; never clears it |
| `bin/fleet-ops/fleetlib.py` | ELIOT-specific | `project.root` (FLEET_ROOT), `ops.registry`, `ops.run_log`, `ops.system_python`, `naming.stem_pattern` | — | shared guards: refuses under CLAUDECODE |
| `bin/fleet-ops/managed-settings.json` | ELIOT-specific | fence hook path, fleet command list, fleet-seal path | refusal wording | root-owned at install; must match WO-60 hook text (test pins it) |
| `bin/fleet-ops/registry.json` | ELIOT-specific | whole file is project data | — | 12 repos, 3 trades, installer pins; moves to the instance config |
| `bin/fleet-ops/tests/test_fleet_ops.py` | ELIOT-specific | fixture names | — | 65 tests, stdlib unittest, sandboxed HOME and root; two read-only checks against the real tree |

## Mailroom (`mailroom/`)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `mailroom/mailroom.example.json` | ELIOT-specific | `[mailroom.projects.*]` | — | placeholder host carries a machine label (see Findings) |
| `mailroom/mailroom.py` | ELIOT-specific | `[mailroom]` host, port, timezone, tmux_bin, senders, poke.*, vault_exclude; owner wording in instructions | — | MCP server, 9 tools; **non-stdlib: `mcp`**; secret only from MAILROOM_SECRET. Poke types caller text into tmux (F4). No tests |
| `mailroom/mailroom.service` | ELIOT-specific | `mailroom.service.*` (user, workdir, env file, python) | — | systemd unit with home paths |

## Monitor (`monitor/`)

| File | Class | Becomes a setting | Becomes overlay text | Notes |
| --- | --- | --- | --- | --- |
| `monitor/.gitignore` | generic | — | — | stale mod/tsconfig.json entry |
| `monitor/README.md` | ELIOT-specific | `monitor.tmux_session` | — | status lines stale |
| `monitor/collector/README.md` | ELIOT-specific | defaults table | — | doc |
| `monitor/collector/agent_ingest.py` | ELIOT-specific | `[agents.*]` roster and kinds | — | fixed ROSTER refuses unknown agents; Unix socket 0600 |
| `monitor/collector/collector.py` | ELIOT-specific | `monitor.port`, `monitor.bind`, `monitor.cookie_name`, `monitor.status_cmd`, `monitor.socket`, paths from `project.root` | — | stdlib HTTP/SSE; token in memory, printed once |
| `monitor/collector/datastack_source.py` | generic | `monitor.status_cmd` (passed in) | — | stdlib |
| `monitor/collector/health_source.py` | ELIOT-specific | `monitor.health_groups`, `monitor.recompute_at`, `monitor.working_day_files`, `mail.wo_prefix`, vault pages | — | reads Decision Log and Moved Paths |
| `monitor/collector/history_store.py` | ELIOT-specific | roster, `monitor.model_weights`, `monitor.history_db` | — | SQLite, stdlib |
| `monitor/collector/letters_source.py` | ELIOT-specific | `layout.frozen`, `layout.broadcast`, `monitor.aliases`, `owner.mailbox` | — | awaiting-reply; headers only |
| `monitor/collector/mail_source.py` | generic | `owner.mailbox` (passed in) | — | stdlib |
| `monitor/collector/usage_source.py` | ELIOT-specific | `gate.meter_file`, `gate.threshold`, `project.timezone` | — | stdlib |
| `monitor/design/README.md` | dead | — | — | a copied letter, not a README |
| `monitor/design/fleet-monitor-handoff-adjusted.zip` | dead | — | — | archive of a superseded handoff; not opened |
| `monitor/design/fleet-monitor-handoff-v2/README.md` | ELIOT-specific | roster names | — | current design spec/handoff the code follows |
| `monitor/design/fleet-monitor-handoff-v2/SPEC.md` | ELIOT-specific | roster names | — | current design spec/handoff the code follows |
| `monitor/design/fleet-monitor-handoff-v2/reference/history-1h.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/history-24h.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/history-6h.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/history-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/history-reset.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/history.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/lanes-1h.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/lanes-24h.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/lanes-6h.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/lanes-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/lanes.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/mail-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/mail.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/strips-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/strips.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/wall-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/reference/wall.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/sample-history.json` | ELIOT-specific | — | — | invented sample (checked) |
| `monitor/design/fleet-monitor-handoff-v2/sample-snapshot.json` | ELIOT-specific | — | — | invented sample (checked) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/history-1h-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/history-24h-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/history-6h-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/history-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/history-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/history-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/history-reset-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/lanes-1h-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/lanes-24h-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/lanes-6h-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/lanes-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/lanes-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/lanes-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/mail-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/mail-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/mail-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/strips-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/strips-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/strips-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/wall-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/wall-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/screenshots/wall-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-handoff-v2/static/fonts/plex.css` | generic | — | — | font copy |
| `monitor/design/fleet-monitor-handoff-v2/static/tokens.css` | generic | — | — | tokens/font copy |
| `monitor/design/fleet-monitor-handoff/README.md` | dead | — | — | superseded v1 handoff (pre-rename names) |
| `monitor/design/fleet-monitor-handoff/SPEC.md` | dead | — | — | superseded v1 handoff (pre-rename names) |
| `monitor/design/fleet-monitor-handoff/reference/lanes-light.html` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/reference/lanes.html` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/reference/mail-light.html` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/reference/mail.html` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/reference/strips-light.html` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/reference/strips.html` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/reference/wall-light.html` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/reference/wall.html` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/sample-snapshot.json` | ELIOT-specific | — | — | invented sample; still serve_sample's default |
| `monitor/design/fleet-monitor-handoff/screenshots/lanes-desktop-dark.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/lanes-desktop-light.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/lanes-phone-dark.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/mail-desktop-dark.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/mail-desktop-light.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/mail-phone-dark.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/strips-desktop-dark.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/strips-desktop-light.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/strips-phone-dark.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/wall-desktop-dark.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/wall-desktop-light.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/screenshots/wall-phone-dark.png` | dead | — | — | superseded v1 handoff |
| `monitor/design/fleet-monitor-handoff/static/fonts/plex.css` | generic | — | — | font copy |
| `monitor/design/fleet-monitor-handoff/static/tokens.css` | generic | — | — | tokens/font copy |
| `monitor/design/fleet-monitor-item7-awaiting/README.md` | ELIOT-specific | roster names | — | current design spec/handoff the code follows |
| `monitor/design/fleet-monitor-item7-awaiting/SPEC-awaiting.md` | ELIOT-specific | roster names | — | current design spec/handoff the code follows |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/owner/2026-10-08-sandman-nightly-compaction.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/owner/2026-10-08-vault_agent-approve-index-format.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/owner/2026-10-09-inspector-pr-212-two-blocking-findings.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/owner/2026-10-09-orchestrator-design-brief-onboarding.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/owner/2026-10-09-pipelines-17-threads-skipped.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/owner/2026-10-09-trunk-no-headers.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/owner/handled/2026-10-08-trunk-crontab-question.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/claude_core/2026-10-08-graph-ledger-path-v1.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/claude_core/2026-10-08-parsers-ocr-engine-choice.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/claude_core/2026-10-08-parsers-ocr-fallback-order.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/claude_core/2026-10-09-claude_epochs-handoff.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/claude_core/2026-10-09-graph-ledger-path-v2.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/claude_server_stats/2026-10-09-dragoman-attachments/README.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/claude_server_stats/2026-10-09-dragoman-attachments/sample.txt` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/claude_server_stats/2026-10-09-orchestrator-wo-70-brief.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/claude_server_stats/2026-10-09-vault-schema-v13-review.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/orchestrator/2026-10-09-vault-route-wo-71.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/orchestrator/handled/2026-10-09-claude_server_stats-wo-70-brief.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/trunk/2026-10-09-graph-close-interface-version.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/vault/2026-10-08-claude_server_stats-index-format-approved.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/vault/2026-10-09-orchestrator-plan-for-wo-71.md` | ELIOT-specific | mailbox names | — | invented fixture letter (checked: placeholder body) |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/expected-all.json` | ELIOT-specific | — | — | invented test expectations |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/expected.json` | ELIOT-specific | — | — | invented test expectations |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/mtimes.json` | ELIOT-specific | — | — | invented test expectations |
| `monitor/design/fleet-monitor-item7-awaiting/fixtures/now.txt` | ELIOT-specific | — | — | invented test expectations |
| `monitor/design/fleet-monitor-item7-awaiting/reference/history-awaiting-24h.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/history-awaiting-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/history-awaiting.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/lanes-awaiting-6h.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/lanes-awaiting-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/lanes-awaiting.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/mail-waits-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/mail-waits.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/strips-awaiting-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/strips-awaiting.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/wall-awaiting-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/reference/wall-awaiting.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/sample-awaiting.json` | ELIOT-specific | — | — | invented sample (checked) |
| `monitor/design/fleet-monitor-item7-awaiting/sample-history-owed.json` | ELIOT-specific | — | — | invented sample (checked) |
| `monitor/design/fleet-monitor-item7-awaiting/sample-snapshot-merged.json` | ELIOT-specific | — | — | invented sample (checked) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/history-awaiting-24h-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/history-awaiting-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/history-awaiting-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/history-awaiting-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/lanes-awaiting-6h-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/lanes-awaiting-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/lanes-awaiting-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/lanes-awaiting-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/mail-waits-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/mail-waits-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/mail-waits-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/strips-awaiting-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/strips-awaiting-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/strips-awaiting-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/wall-awaiting-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/wall-awaiting-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/screenshots/wall-awaiting-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-item7-awaiting/static/fonts/plex.css` | generic | — | — | font copy |
| `monitor/design/fleet-monitor-item7-awaiting/static/tokens.css` | generic | — | — | tokens/font copy |
| `monitor/design/fleet-monitor-mail-health/README.md` | ELIOT-specific | roster names | — | current design spec/handoff the code follows |
| `monitor/design/fleet-monitor-mail-health/SPEC-mail-health.md` | ELIOT-specific | roster names | — | current design spec/handoff the code follows |
| `monitor/design/fleet-monitor-mail-health/make-sample.py` | ELIOT-specific | `monitor.health_groups` | — | seeded-random sample generator, stdlib |
| `monitor/design/fleet-monitor-mail-health/reference/health-7d.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-mail-health/reference/health-all.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-mail-health/reference/health-light.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-mail-health/reference/health.html` | ELIOT-specific | — | — | static reference render (invented data) |
| `monitor/design/fleet-monitor-mail-health/sample-mail-health.json` | ELIOT-specific | — | — | invented sample (checked) |
| `monitor/design/fleet-monitor-mail-health/screenshots/health-7d-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-mail-health/screenshots/health-all-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-mail-health/screenshots/health-desktop-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-mail-health/screenshots/health-desktop-light.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-mail-health/screenshots/health-phone-dark.png` | ELIOT-specific | — | — | design screenshot (invented data) |
| `monitor/design/fleet-monitor-mail-health/static/fonts/plex.css` | generic | — | — | font copy |
| `monitor/design/fleet-monitor-mail-health/static/tokens.css` | generic | — | — | tokens/font copy |
| `monitor/docs/INSTALL-item7.md` | dead | — | — | one-off runbook; names a GitHub handle (see Findings) |
| `monitor/docs/INSTALL-mail-health.md` | dead | — | — | one-off runbook |
| `monitor/mod/.claude-plugin/plugin.json` | ELIOT-specific | plugin name | — | `eliot-fleet-monitor` |
| `monitor/mod/README.md` | ELIOT-specific | env names, socket | — | wire protocol v1.3: names, state, counts, never content; home path at L96 |
| `monitor/mod/hooks/hooks.json` | generic | — | — |  |
| `monitor/mod/hooks/register.js` | ELIOT-specific | ELIOT_AGENT, ELIOT_MONITOR_SOCKET | — | reads env, cwd, model |
| `monitor/mod/lib/backoff.js` | generic | — | — | pure helpers |
| `monitor/mod/lib/controller.js` | generic | — | — | pure helpers |
| `monitor/mod/lib/extract.js` | generic | — | — | pure helpers |
| `monitor/mod/lib/messages.js` | generic | — | — | pure helpers |
| `monitor/mod/lib/names.js` | ELIOT-specific | roster, root marker `/monitor/mod`, socket path | — | derives the project root from the plugin path |
| `monitor/mod/lib/queue.js` | generic | — | — | pure helpers |
| `monitor/mod/lib/sanitize.js` | generic | — | — | pure helpers |
| `monitor/mod/lib/state.js` | generic | — | — | pure helpers |
| `monitor/mod/lib/tasks.js` | generic | — | — | pure helpers |
| `monitor/mod/lib/transport.js` | generic | host label `eliot-monitor` | — | bounded queue, backoff |
| `monitor/mod/package.json` | ELIOT-specific | package name | — | no deps |
| `monitor/mod/test/_host.js` | ELIOT-specific | fake root /home/u/ELIOT | — | node:test stub host |
| `monitor/mod/test/_server.js` | generic | — | — | node:test |
| `monitor/mod/test/context.test.js` | generic | — | — | node:test |
| `monitor/mod/test/lib.test.js` | ELIOT-specific | roster | — | node:test |
| `monitor/mod/test/mod.test.js` | ELIOT-specific | fake ELIOT paths | — | node:test |
| `monitor/mod/test/ratelimit.test.js` | generic | — | — | node:test |
| `monitor/mod/test/reliability.test.js` | generic | — | — | node:test |
| `monitor/mod/test/socket.test.js` | generic | — | — | node:test |
| `monitor/mod/test/subagents.test.js` | generic | — | — | node:test |
| `monitor/static/app.css` | generic | — | — |  |
| `monitor/static/app.js` | ELIOT-specific | `gate.threshold` 87 literals, `monitor.pace_tolerance`, owner labels | — | page controller |
| `monitor/static/fonts/IBMPlexMono-Bold.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexMono-Medium.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexMono-Regular.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexMono-SemiBold.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSans-Bold.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSans-Italic.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSans-Medium.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSans-Regular.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSans-SemiBold.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSansCondensed-Bold.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSansCondensed-Italic.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSansCondensed-Medium.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSansCondensed-Regular.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/IBMPlexSansCondensed-SemiBold.woff2` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/OFL.txt` | generic | — | — | IBM Plex, OFL |
| `monitor/static/fonts/plex.css` | generic | — | — | IBM Plex, OFL |
| `monitor/static/health-logic.js` | ELIOT-specific | `monitor.health_groups` | — | pure |
| `monitor/static/health.js` | ELIOT-specific | owner label | — |  |
| `monitor/static/index.html` | ELIOT-specific | `monitor.title` FLEET | — |  |
| `monitor/static/logic.js` | ELIOT-specific | roster order, `gate.threshold`, `owner.mailbox`, title | — | pure logic |
| `monitor/static/login.html` | ELIOT-specific | `monitor.title` | — |  |
| `monitor/static/login.js` | generic | — | — |  |
| `monitor/static/tokens.css` | generic | — | — | CSS design tokens |
| `monitor/tests/_collector_support.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/app.smoke.test.js` | ELIOT-specific | roster and sample names | — | node:test (`node --test tests/`) |
| `monitor/tests/awaiting.test.js` | ELIOT-specific | roster and sample names | — | node:test (`node --test tests/`) |
| `monitor/tests/derived.test.js` | ELIOT-specific | roster and sample names | — | node:test (`node --test tests/`) |
| `monitor/tests/events.test.js` | ELIOT-specific | roster and sample names | — | node:test (`node --test tests/`) |
| `monitor/tests/health.test.js` | ELIOT-specific | roster and sample names | — | node:test (`node --test tests/`) |
| `monitor/tests/logic.test.js` | generic | — | — | node:test |
| `monitor/tests/login.test.js` | generic | — | — | node:test |
| `monitor/tests/mail.test.js` | ELIOT-specific | roster and sample names | — | node:test (`node --test tests/`) |
| `monitor/tests/renders/README.md` | ELIOT-specific | — | — | render baselines; playwright venv notes |
| `monitor/tests/renders/after-replay-strips-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/context-lanes-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/context-lanes-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/context-lanes-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/health-7d-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/health-all-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/health-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/health-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/health-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-1h-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-24h-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-6h-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-awaiting-24h-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-awaiting-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-awaiting-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-awaiting-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/history-reset-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-1h-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-24h-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-6h-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-awaiting-6h-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-awaiting-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-awaiting-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-awaiting-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/lanes-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/mail-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/mail-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/mail-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/mail-waits-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/mail-waits-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/mail-waits-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/running-lanes-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/running-lanes-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/running-strips-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/running-strips-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/running-wall-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/strips-awaiting-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/strips-awaiting-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/strips-awaiting-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/strips-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/strips-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/strips-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/wall-awaiting-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/wall-awaiting-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/wall-awaiting-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/wall-desktop-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/wall-desktop-light.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/renders/wall-phone-dark.png` | ELIOT-specific | — | — | render baseline (shows ELIOT roster) |
| `monitor/tests/static.test.js` | generic | — | — | node:test |
| `monitor/tests/test_collector_auth.py` | generic | — | — | unittest |
| `monitor/tests/test_collector_context.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_collector_history.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_collector_http.py` | generic | — | — | unittest |
| `monitor/tests/test_collector_ingest.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_collector_letters.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_collector_mail.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_collector_running.py` | generic | — | — | unittest |
| `monitor/tests/test_collector_sources.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_collector_subagents.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_collector_usage_history.py` | generic | — | — | unittest |
| `monitor/tests/test_eliot_monitor.py` | ELIOT-specific | `monitor.tmux_session` | — | needs tmux |
| `monitor/tests/test_health_source.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_letters_fixtures.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_page_assets.py` | generic | — | — | unittest |
| `monitor/tests/test_render.py` | ELIOT-specific | ELIOT_RENDER_CHROMIUM | — | skips without playwright |
| `monitor/tests/test_request_timeout.py` | generic | — | — | unittest |
| `monitor/tests/test_serve_sample.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tests/test_start_collector.py` | ELIOT-specific | roster and mailbox names in fixtures | — | unittest (`python3 -m unittest discover -s tests`) |
| `monitor/tools/eliot-monitor.sh` | ELIOT-specific | `monitor.tmux_session`, env names | — | tmux launcher, refuses non-tty |
| `monitor/tools/health_report.js` | ELIOT-specific | audit date windows | — | one-off report |
| `monitor/tools/render.py` | ELIOT-specific | ELIOT_RENDER_CHROMIUM | — | dev only; **non-stdlib: playwright** |
| `monitor/tools/serve_sample.py` | ELIOT-specific | design paths, aliases, port | — | dev server, fake SSE, stdlib |
| `monitor/tools/start-collector.sh` | ELIOT-specific | ELIOT_COLLECTOR_PY (tests) | — |  |
