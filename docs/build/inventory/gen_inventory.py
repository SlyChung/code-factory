"""Print docs/build/INVENTORY.md: one row per tracked file, checked against git ls-files.

Run from inside the repository: python3 -I docs/build/inventory/gen_inventory.py > docs/build/INVENTORY.md
Exact paths win over globs; a file no rule matches, or a rule that matches nothing, stops it.
"""
import fnmatch
import subprocess
import sys

FACTORY = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip()

G, E, D = "generic", "ELIOT-specific", "dead"

# (path or glob, section, class, becomes a setting, becomes overlay text, notes)
RULES = [
    # ---- kit scaffolding and build docs
    ("CLAUDE.md", "kit", E, "`project.name`, `project.root`, `owner.name`", "one-time M/C brief (L6-8, L18-41, L66-69)", "millwright session file, 593 words; rewritten to the steady-state charter at C5"),
    ("README.md", "kit", G, "—", "seeding status L7-9, L36-40", "rewritten for a stranger in M7"),
    ("CHANGELOG.md", "kit", G, "—", "v1-v8 are ELIOT history (kept: the kit's release line starts there)", "v8 says `proposed` while L3 says v1-v8 predate the repo: fix at M8"),
    (".gitignore", "kit", G, "—", "—", "L8-9 name the mailroom's files; `*token*` also matches monitor's tokens.css (M7 exception)"),
    (".gitattributes", "kit", G, "—", "—", "LF everywhere"),
    ("seed.sh", "kit", D, "—", "—", "ran once (M0); keep as the record of the seed, delete after M8 if the owner wants"),
    ("docs/README.md", "kit", G, "—", "—", "stub"),
    ("docs/build/*", "kit", E, "—", "—", "build docs for v1; ELIOT names allowed here"),
    ("docs/build/inventory/*", "kit", E, "—", "—", "generator for this page and its header"),
    ("examples/README.md", "kit", G, "—", "—", "stub; toy-factory comes in M7"),
    ("skills/README.md", "kit", G, "—", "—", "stub"),
    ("tests/README.md", "kit", G, "—", "—", "claims CI; none exists until M7"),
    ("bin/README.md", "kit", E, "—", "—", "names eliot-up.sh/eliot-agents.sh"),
    ("hooks/README.md", "kit", G, "—", "—", "L7 stale (usage gate 'path to find')"),
    ("mail/README.md", "kit", G, "—", "—", "stub"),
    ("method/README.md", "kit", G, "—", "—", "stub"),
    ("agents/README.md", "kit", G, "—", "—", "lists millwright/, not yet written (M2)"),
    ("agents/component/README.md", "kit", G, "—", "—", "stub"),

    # ---- agents
    ("agents/roots-README.md", "agents", E, "`layout.roots_dir`, `caps.session_start`, `caps.combined`", "the `_roots/` file list (L34-36)", "describes ELIOT's vault `_roots/`; source for the import-line rule in M2"),
    ("agents/vault/charter.md", "agents", E, "`project.name`, `owner.name`, `layout.correspondence`, `vault.tiers`, `vault.audiences`, `vault.index_page`, `vault.rules_page`, `caps.*`", "L3-5 name and quote; L7-8 design-session folders; L29-43 tree; L57-58 audience dirs", "1,073 words. Generic body L7-27, L45-118. Stale: L52-53 legacy paths, L61-63 read fence 'being removed', L70 phase wording"),
    ("agents/vault/settings.json", "agents", E, "`agents.vault.model` opus, `agents.vault.context` 400000, `project.root`", "—", "Stop: drain; statusLine: meter. No PreToolUse (fence comes from managed settings)"),
    ("agents/orchestrator/charter.md", "agents", G, "`mail.wo_prefix`, `vault.rules_page`, `owner.name`", "L17-19 10-12 quote; L38-39 WO-80..83 example; L60 phase-4 gate; L75-76, L80 paths", "747 words; matches 10-12 routing. Stale: L39, L60"),
    ("agents/orchestrator/settings.json", "agents", E, "model sonnet, context 500000, `permissions.deny_pages`, `project.root`, fence command and timeouts", "—", "only file with a per-agent PreToolUse fence entry (pre-managed-settings); allow Edit(correspondence/**)"),
    ("agents/inspector/charter.md", "agents", G, "`vault.rules_page`", "—", "467 words; nothing ELIOT-only beyond two paths (L49-50, L54)"),
    ("agents/inspector/settings.json", "agents", E, "model sonnet, context 500000, `permissions.deny_pages`", "—", "allows Edit in correspondence/vault/* and its own mailbox"),
    ("agents/trade/charter.md", "agents", G, "`trade.components`, `vault.component_map`", "pipelines-only: L13, L17, L20-35 (components, trunk ownership, sha256/source/identity, no test writes under trunk), L54", "539 words; this is pipelines' root. Common to trades: L15-18, L40-47, L50-62"),
    ("agents/trade/settings.json", "agents", E, "model sonnet, context 500000, `crew.types`, `trade.vault_dirs`", "—", "`Bash(git commit *)` also allows `git commit -a`, which How the Fleet Works L45 forbids"),
    ("agents/specialist/charter.md", "agents", E, "—", "almost all: L13-49 are sandman's (sleep rule, contracts, WO-38/40)", "621 words; only L54-67 are specialist-generic. L37 states the owner's default sleep window (personal; see Findings)"),
    ("agents/specialist/settings.json", "agents", E, "—", "—", "sandman's: no model, no context, no permissions; drain + statusLine only"),

    # ---- method
    ("method/How the Fleet Works.md", "method", G, "`owner.name`, `mail.wo_prefix`, `caps.letter`", "L19 design-session list; L107 trunk/dragoman", "1,249 words; current (10-12 routing). Rename to How the Factory Works in M3"),
    ("method/Failure Modes.md", "method", G, "—", "incident stories L37-43 (names)", "732 words; checklist generic"),
    ("method/Testing.md", "method", G, "`test.guard_env`, `test.guard_marker`", "L28-30, L51, L57 (trunk, weather_parser examples)", "608 words; dated 09-28. L70 'report to orchestrator' only: stale vs How the Fleet Works L37"),
    ("method/Fleet Naming.md", "method", E, "`naming.env_prefix`, `naming.python`, `naming.stem_pattern`", "§2 roster L38-61; §3 the owner quotes", "1,315 words. §1 rule and §3 floor generic; §4 move script L81-118 dead (applied 10-10)"),
    ("method/What You May Do Without Asking.md", "method", G, "—", "L16 Outside the Fence link; L29 WO-53; L32-34 incident", "558 words; rows generic"),
    ("method/CODE_STYLE_V3.md", "method", G, "—", "—", "1,387 words in the owner's voice; title says CODE_STYLE.md; L57, L74 unfilled placeholders"),

    # ---- mail
    ("mail/PROTOCOL.md", "mail", E, "`layout.correspondence`, `layout.broadcast`, `owner.mailbox`, `mail.wo_prefix`, `mail.dl_prefix`, mailroom senders", "L93-107 layout; L119-175 re-addressing history; L403-419 mailroom; L421-490 poke incidents", "6,563 words: 3× the cap. ~30 `vault_agent` and pre-move names; L330-340 'work package' and L654 sequencing contradict 10-12. M3 rewrites, not trims"),

    # ---- hooks: fence
    ("hooks/write_fence/hook.py", "fence", E, "`fence.banner`, `layout.*`, `fence.hook_dir`, `fence.policy_file`, `layout.roots_dir`, `gate.escalate_to`, `owner.mailbox`", "RULES prose L24-33 (WO-30)", "PreToolUse fence; `--managed` mode finds the agent from CLAUDE_PROJECT_DIR. Gate parts L108-133, L153-156 move with the gate"),
    ("hooks/write_fence/bash_scan.py", "fence", G, "`fence.system_temp`", "docstring spec refs (EH stages)", "1,644 lines, stdlib, Python 3.10+ (glob root_dir). sha256 prefix 8a4e5eac8ec7b824 matches the policy pin"),
    ("hooks/write_fence/policy.json", "fence", E, "every key: becomes `[fence]` + `[agents.*]`", "agent lanes", "the only lane definition. **Broken in the kit:** `bash_scan.path` points at ../enforcement_hook/ (absent) → every Bash call fails closed (M4)"),
    ("hooks/write_fence/install.sh", "fence", E, "agent list L18-27 (derive from `[agents]`)", "—", "8 agents, policy has 10 (no sandman, millwright); per-agent install superseded by managed settings"),
    ("hooks/write_fence/uninstall.sh", "fence", E, "same 8-agent list", "—", "restores .fence-bak files"),
    ("hooks/write_fence/CHECKPOINT.md", "fence", D, "—", "—", "09-28 report, 791 checks; stale; contains a home path"),
    ("hooks/write_fence/REPORT.md", "fence", D, "—", "—", "same as CHECKPOINT"),
    ("hooks/write_fence/tests/run_suite.py", "fence", E, "fixture agent names", "WO group docstrings", "stdlib, hand-rolled; **broken in the kit:** needs _tools/enforcement_hook/bash_scan.py. L481-703 gate tests move with the gate"),
    # ---- hooks: gate (lives in write_fence today)
    ("hooks/write_fence/usage_gate.py", "gate", E, "`gate.threshold` 87, `gate.hold_seconds` 600, `gate.stop_margin` 5", "WO-30 provenance", "pure logic; moves to hooks/usage_gate/. Missing/malformed meter gates (fails closed)"),
    ("hooks/write_fence/meter_status.py", "gate", E, "`gate.meter_file`, `gate.threshold_file`", "—", "CLI, exit 3 = HOLD; called by the drain"),
    ("hooks/write_fence/statusline_meter.py", "gate", E, "`gate.meter_file`; env ELIOT_METER_FILE", "WO-30", "statusLine writer; every agent's settings point at it"),
    ("hooks/write_fence/usage/threshold", "gate", E, "`gate.threshold` = 87", "—", "data file; becomes the setting"),
    # ---- hooks: drain
    ("hooks/drain_inbox/drain-inbox.sh", "drain", E, "`project.root`, `layout.correspondence`, `layout.broadcast`, `layout.frozen`, `drain.*`, `caps.letter`, `vault.rules_page`", "rules text L164-178; DL-046; header history", "Stop hook, agent from argv. Dead block L214-228. GNU stat. Calls meter_status.py by ELIOT path"),
    ("hooks/drain_inbox/tests/test_drain_inbox.py", "drain", E, "fixture agent `graph`", "WO-31", "**broken in the kit:** imports usage_gate from its own folder (fixed by the M4 split)"),
    # ---- hooks: capcheck
    ("hooks/capcheck/capcheck.py", "capcheck", E, "`caps.*` (all numbers, exempt folders, tiers, index file, letter cutoff)", "rulings L2-12", "git pre-commit tool, not a Claude hook; assumes it sits in the vault's tools/. No tests"),
    ("hooks/capcheck/pre-commit", "capcheck", E, "`caps.*` repeated in prose", "the owner quote", "/bin/sh; stale 'switch to blocking' text"),

    # ---- bin
    ("bin/eliot-up.sh", "bin", E, "`launcher.plugin_dirs`", "monitor off-switch comments", "wrapper; becomes factory-up (M5)"),
    ("bin/eliot-agents.sh", "bin", E, "`project.root`, roster file, `launcher.stagger` 2, `launcher.stop_timeout` 15, `naming.env_prefix`, `naming.python`, `launcher.agent_env_var`, `launcher.claude_args`", "naming standard header", "up/down/restart/status/envs/attach; reads ~/bin/agents.conf (not in the kit; ELIOT's roster)"),
    ("bin/fleet-ops/README.md", "bin", E, "managed-settings path, fleet-seal path", "WO-160, roadmap goal 17", "says 64 tests; file has 65"),
    ("bin/fleet-ops/fleet-apply", "bin", E, "`ops.conda_envs_dir`, `ops.installer_path`, `ops.system_python`", "—", "applies a repo's crontab/units with sha256-pinned installer; dry run first. Not `kit vN` yet"),
    ("bin/fleet-ops/fleet-env-promote", "bin", E, "env-name pattern, `ops.rebuild_python`, `ops.rebuild_script`, `naming.python`", "—", "rehearse-then-swap a conda env"),
    ("bin/fleet-ops/fleet-repo-new", "bin", E, "`ops.trades` (from registry)", "—", "new repo under a trade folder; does not register it"),
    ("bin/fleet-ops/fleet-seal", "bin", E, "`ops.seal_root` (data/primary)", "—", "root via sudo; sets append-only flag; never clears it"),
    ("bin/fleet-ops/fleetlib.py", "bin", E, "`project.root` (FLEET_ROOT), `ops.registry`, `ops.run_log`, `ops.system_python`, `naming.stem_pattern`", "—", "shared guards: refuses under CLAUDECODE"),
    ("bin/fleet-ops/managed-settings.json", "bin", E, "fence hook path, fleet command list, fleet-seal path", "refusal wording", "root-owned at install; must match WO-60 hook text (test pins it)"),
    ("bin/fleet-ops/registry.json", "bin", E, "whole file is project data", "—", "12 repos, 3 trades, installer pins; moves to the instance config"),
    ("bin/fleet-ops/tests/test_fleet_ops.py", "bin", E, "fixture names", "—", "65 tests, stdlib unittest, sandboxed HOME and root; two read-only checks against the real tree"),

    # ---- mailroom
    ("mailroom/mailroom.py", "mailroom", E, "`[mailroom]` host, port, timezone, tmux_bin, senders, poke.*, vault_exclude; owner wording in instructions", "—", "MCP server, 9 tools; **non-stdlib: `mcp`**; secret only from MAILROOM_SECRET. Poke types caller text into tmux (F4). No tests"),
    ("mailroom/mailroom.service", "mailroom", E, "`mailroom.service.*` (user, workdir, env file, python)", "—", "systemd unit with home paths"),
    ("mailroom/mailroom.example.json", "mailroom", E, "`[mailroom.projects.*]`", "—", "placeholder host carries a machine label (see Findings)"),

    # ---- monitor: collector
    ("monitor/README.md", "monitor", E, "`monitor.tmux_session`", "—", "status lines stale"),
    ("monitor/.gitignore", "monitor", G, "—", "—", "stale mod/tsconfig.json entry"),
    ("monitor/collector/collector.py", "monitor", E, "`monitor.port`, `monitor.bind`, `monitor.cookie_name`, `monitor.status_cmd`, `monitor.socket`, paths from `project.root`", "—", "stdlib HTTP/SSE; token in memory, printed once"),
    ("monitor/collector/agent_ingest.py", "monitor", E, "`[agents.*]` roster and kinds", "—", "fixed ROSTER refuses unknown agents; Unix socket 0600"),
    ("monitor/collector/usage_source.py", "monitor", E, "`gate.meter_file`, `gate.threshold`, `project.timezone`", "—", "stdlib"),
    ("monitor/collector/mail_source.py", "monitor", G, "`owner.mailbox` (passed in)", "—", "stdlib"),
    ("monitor/collector/letters_source.py", "monitor", E, "`layout.frozen`, `layout.broadcast`, `monitor.aliases`, `owner.mailbox`", "—", "awaiting-reply; headers only"),
    ("monitor/collector/health_source.py", "monitor", E, "`monitor.health_groups`, `monitor.recompute_at`, `monitor.working_day_files`, `mail.wo_prefix`, vault pages", "—", "reads Decision Log and Moved Paths"),
    ("monitor/collector/datastack_source.py", "monitor", G, "`monitor.status_cmd` (passed in)", "—", "stdlib"),
    ("monitor/collector/history_store.py", "monitor", E, "roster, `monitor.model_weights`, `monitor.history_db`", "—", "SQLite, stdlib"),
    ("monitor/collector/README.md", "monitor", E, "defaults table", "—", "doc"),
    # monitor: mod
    ("monitor/mod/README.md", "monitor", E, "env names, socket", "—", "wire protocol v1.3: names, state, counts, never content; home path at L96"),
    ("monitor/mod/.claude-plugin/plugin.json", "monitor", E, "plugin name", "—", "`eliot-fleet-monitor`"),
    ("monitor/mod/hooks/hooks.json", "monitor", G, "—", "—", ""),
    ("monitor/mod/hooks/register.js", "monitor", E, "ELIOT_AGENT, ELIOT_MONITOR_SOCKET", "—", "reads env, cwd, model"),
    ("monitor/mod/lib/names.js", "monitor", E, "roster, root marker `/monitor/mod`, socket path", "—", "derives the project root from the plugin path"),
    ("monitor/mod/lib/transport.js", "monitor", G, "host label `eliot-monitor`", "—", "bounded queue, backoff"),
    ("monitor/mod/lib/*.js", "monitor", G, "—", "—", "pure helpers"),
    ("monitor/mod/package.json", "monitor", E, "package name", "—", "no deps"),
    ("monitor/mod/test/_host.js", "monitor", E, "fake root /home/u/ELIOT", "—", "node:test stub host"),
    ("monitor/mod/test/lib.test.js", "monitor", E, "roster", "—", "node:test"),
    ("monitor/mod/test/mod.test.js", "monitor", E, "fake ELIOT paths", "—", "node:test"),
    ("monitor/mod/test/*.js", "monitor", G, "—", "—", "node:test"),
    # monitor: static
    ("monitor/static/index.html", "monitor", E, "`monitor.title` FLEET", "—", ""),
    ("monitor/static/login.html", "monitor", E, "`monitor.title`", "—", ""),
    ("monitor/static/login.js", "monitor", G, "—", "—", ""),
    ("monitor/static/app.js", "monitor", E, "`gate.threshold` 87 literals, `monitor.pace_tolerance`, owner labels", "—", "page controller"),
    ("monitor/static/logic.js", "monitor", E, "roster order, `gate.threshold`, `owner.mailbox`, title", "—", "pure logic"),
    ("monitor/static/health.js", "monitor", E, "owner label", "—", ""),
    ("monitor/static/health-logic.js", "monitor", E, "`monitor.health_groups`", "—", "pure"),
    ("monitor/static/app.css", "monitor", G, "—", "—", ""),
    ("monitor/static/tokens.css", "monitor", G, "—", "—", "CSS design tokens"),
    ("monitor/static/fonts/*", "monitor", G, "—", "—", "IBM Plex, OFL"),
    # monitor: tools
    ("monitor/tools/eliot-monitor.sh", "monitor", E, "`monitor.tmux_session`, env names", "—", "tmux launcher, refuses non-tty"),
    ("monitor/tools/start-collector.sh", "monitor", E, "ELIOT_COLLECTOR_PY (tests)", "—", ""),
    ("monitor/tools/serve_sample.py", "monitor", E, "design paths, aliases, port", "—", "dev server, fake SSE, stdlib"),
    ("monitor/tools/render.py", "monitor", E, "ELIOT_RENDER_CHROMIUM", "—", "dev only; **non-stdlib: playwright**"),
    ("monitor/tools/health_report.js", "monitor", E, "audit date windows", "—", "one-off report"),
    # monitor: docs
    ("monitor/docs/INSTALL-item7.md", "monitor", D, "—", "—", "one-off runbook; names a GitHub handle (see Findings)"),
    ("monitor/docs/INSTALL-mail-health.md", "monitor", D, "—", "—", "one-off runbook"),
    # monitor: tests
    ("monitor/tests/test_collector_auth.py", "monitor", G, "—", "—", "unittest"),
    ("monitor/tests/test_collector_http.py", "monitor", G, "—", "—", "unittest"),
    ("monitor/tests/test_collector_usage_history.py", "monitor", G, "—", "—", "unittest"),
    ("monitor/tests/test_collector_running.py", "monitor", G, "—", "—", "unittest"),
    ("monitor/tests/test_page_assets.py", "monitor", G, "—", "—", "unittest"),
    ("monitor/tests/test_request_timeout.py", "monitor", G, "—", "—", "unittest"),
    ("monitor/tests/test_render.py", "monitor", E, "ELIOT_RENDER_CHROMIUM", "—", "skips without playwright"),
    ("monitor/tests/test_eliot_monitor.py", "monitor", E, "`monitor.tmux_session`", "—", "needs tmux"),
    ("monitor/tests/*.py", "monitor", E, "roster and mailbox names in fixtures", "—", "unittest (`python3 -m unittest discover -s tests`)"),
    ("monitor/tests/logic.test.js", "monitor", G, "—", "—", "node:test"),
    ("monitor/tests/login.test.js", "monitor", G, "—", "—", "node:test"),
    ("monitor/tests/static.test.js", "monitor", G, "—", "—", "node:test"),
    ("monitor/tests/*.test.js", "monitor", E, "roster and sample names", "—", "node:test (`node --test tests/`)"),
    ("monitor/tests/renders/README.md", "monitor", E, "—", "—", "render baselines; playwright venv notes"),
    ("monitor/tests/renders/*.png", "monitor", E, "—", "—", "render baseline (shows ELIOT roster)"),
    # monitor: design
    ("monitor/design/README.md", "monitor", D, "—", "—", "a copied letter, not a README"),
    ("monitor/design/fleet-monitor-handoff-adjusted.zip", "monitor", D, "—", "—", "archive of a superseded handoff; not opened"),
    ("monitor/design/fleet-monitor-handoff/sample-snapshot.json", "monitor", E, "—", "—", "invented sample; still serve_sample's default"),
    ("monitor/design/fleet-monitor-handoff/static/*", "monitor", G, "—", "—", "tokens/font copy"),
    ("monitor/design/fleet-monitor-handoff/static/fonts/*", "monitor", G, "—", "—", "font copy"),
    ("monitor/design/fleet-monitor-handoff/*", "monitor", D, "—", "—", "superseded v1 handoff (pre-rename names)"),
    ("monitor/design/fleet-monitor-handoff/*/*", "monitor", D, "—", "—", "superseded v1 handoff"),
    ("monitor/design/*/static/*", "monitor", G, "—", "—", "tokens/font copy"),
    ("monitor/design/*/static/fonts/*", "monitor", G, "—", "—", "font copy"),
    ("monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/*/*", "monitor", E, "mailbox names", "—", "invented fixture letter (checked: placeholder body)"),
    ("monitor/design/fleet-monitor-item7-awaiting/fixtures/correspondence/*/*/*", "monitor", E, "mailbox names", "—", "invented fixture letter (checked: placeholder body)"),
    ("monitor/design/fleet-monitor-item7-awaiting/fixtures/*", "monitor", E, "—", "—", "invented test expectations"),
    ("monitor/design/fleet-monitor-mail-health/make-sample.py", "monitor", E, "`monitor.health_groups`", "—", "seeded-random sample generator, stdlib"),
    ("monitor/design/*/screenshots/*", "monitor", E, "—", "—", "design screenshot (invented data)"),
    ("monitor/design/*/reference/*", "monitor", E, "—", "—", "static reference render (invented data)"),
    ("monitor/design/*/*.json", "monitor", E, "—", "—", "invented sample (checked)"),
    ("monitor/design/*/*.md", "monitor", E, "roster names", "—", "current design spec/handoff the code follows"),
]

SECTIONS = [
    ("kit", "Kit scaffolding and build docs"),
    ("agents", "Agents (`agents/`)"),
    ("method", "Method (`method/`)"),
    ("mail", "Mail (`mail/`)"),
    ("fence", "Write fence (`hooks/write_fence/`)"),
    ("gate", "Usage gate (inside `hooks/write_fence/` today; split to `hooks/usage_gate/` in M4)"),
    ("drain", "Inbox drain (`hooks/drain_inbox/`)"),
    ("capcheck", "Page caps (`hooks/capcheck/`)"),
    ("bin", "Commands (`bin/`)"),
    ("mailroom", "Mailroom (`mailroom/`)"),
    ("monitor", "Monitor (`monitor/`)"),
]


def is_glob(p):
    return any(c in p for c in "*?[")


def match(path, pat):
    # A glob's * never crosses a slash, so depth is explicit in each rule.
    if not is_glob(pat):
        return path == pat
    return fnmatch.fnmatchcase(path, pat) and path.count("/") == pat.count("/")


def main():
    files = subprocess.run(["git", "-C", FACTORY, "ls-files"], capture_output=True, text=True,
                           check=True).stdout.split("\n")
    files = [f for f in files if f and f != "docs/build/INVENTORY.md"] + ["docs/build/INVENTORY.md"]
    rows, problems = {}, []
    exact = {r[0] for r in RULES if not is_glob(r[0])}
    for f in files:
        hits = [r for r in RULES if match(f, r[0])]
        if not hits:
            problems.append("no rule: " + f)
            continue
        if f in exact:
            hits = [r for r in hits if r[0] == f]
        rows[f] = hits[0]
    unused = [r[0] for r in RULES if not any(match(f, r[0]) for f in files)]
    for u in unused:
        problems.append("rule matches nothing: " + u)
    if problems:
        print("\n".join(problems))
        sys.exit(1)

    counts = {G: 0, E: 0, D: 0}
    for r in rows.values():
        counts[r[2]] += 1
    out = [HEADER.format(total=len(rows), g=counts[G], e=counts[E], d=counts[D])]
    for key, title in SECTIONS:
        sect = sorted(f for f, r in rows.items() if r[1] == key)
        out.append("\n## %s\n\n| File | Class | Becomes a setting | Becomes overlay text | Notes |\n| --- | --- | --- | --- | --- |" % title)
        for f in sect:
            _, _, cls, setting, overlay, notes = rows[f]
            out.append("| `%s` | %s | %s | %s | %s |" % (f, cls, setting, overlay, notes))
    # Page to stdout, so the caller names the target in its own command line.
    sys.stdout.write("\n".join(out) + "\n")
    sys.stderr.write("rows=%d generic=%d eliot=%d dead=%d\n" % (len(rows), counts[G], counts[E], counts[D]))


HEADER = open(__file__.replace("gen_inventory.py", "inventory_header.md")).read()

if __name__ == "__main__":
    main()
