# Inventory

M1, 2026-10-25. Every file in the repository after the seed, one row each, as seeded: no file was edited
for this page. Setting names refer to `docs/build/factory.toml.md`. Generated from `git ls-files`, so a row
is missing only if a file is.

**{total} files: {g} generic, {e} ELIOT-specific, {d} dead.**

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
