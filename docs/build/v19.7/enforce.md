# What the kit enforces in code (v196 tree)

One bullet per rule: `ID` · mechanism and file:line · who it binds · what it refuses or forces. Paths are relative to
the kit root. `<mail>` is the mail folder, `<vault>` the vault, `<tools>` `layout.tools_dir`, `<runs>` `layout.runs`.
**[text]** marks a rule a hook judges from command text alone, so a script or program the command runs can still do
what the rule forbids: that remainder is the charter's. "all" means every agent type and every subagent (a subagent
is judged as its parent type unless an entry names it).
For Bash, every write-fence and read-hook entry is judged from the command's text (`hooks/write_fence/bash_scan.py`),
marked or not: a program the command runs is not judged. Such an entry holds a rule whole only for the vault and its
subagents, whose Bash runs only the commands READ-VAULT-BASH lists (review 2, finding 2).

## 1. Dispatcher and the machine's managed settings

- `DISPATCH-NO-REGISTRY` · hooks/dispatch/dispatch.py:80-84 · all · refuses every tool call (exit 2) when the root-owned registry `factories.json` cannot be read.
- `DISPATCH-BAD-INPUT` · dispatch.py:85-88 · all · refuses a call whose hook input is not JSON.
- `DISPATCH-OUTSIDE` · dispatch.py:59-77, 89-91 · (none) · a session whose project directory (CLAUDE_PROJECT_DIR, else the transcript's project slug; never cwd) is under no registered root is let through untouched.
- `DISPATCH-STRICT` · dispatch.py:94-97, 106 · all · runs the factory's own pinned write fence with `--managed --strict`; its answer is the answer.
- `DISPATCH-READ-HOOK` · dispatch.py:96-101 · all · after the fence allows a Read/Grep/Glob/LS/Bash call and the entry says `"read": true`, runs the pinned read hook; an entry that expects one and has none in its pin is refused.
- `DISPATCH-TIMEOUT` · dispatch.py:104-125, 128-133; bin/fleetkit.py:349-351 · all · a hook that times out (shared deadline, `timeout` default 5 s), cannot start, exits other than 0/2, or a dispatcher crash is a refusal; the settings wrapper turns a 124/127/crash of the dispatcher itself into exit 2.
- `MANAGED-FLEET-DENY` · bin/fleetkit.py:352-360, 368 (managed settings `permissions.deny`) · all · denies `Bash(fleet-apply|fleet-repo-new|fleet-env-promote|fleet-seal[:*])`, `Bash(factory apply|verify|repo-new|env-promote|runs|run|deny|floor[:*])` and `Bash(sudo fleet-seal:*)`. **[text]**, prefix rules.
- `MANAGED-FLEET-REGEX` · bin/fleetkit.py:361-365, 372 (managed PreToolUse, matcher Bash) · all · refuses any Bash whose text matches `fleet-(apply|repo-new|env-promote)`, `fleet-seal` or `factory <apply|verify|repo-new|env-promote|runs|run|deny|floor>` anywhere in the command. **[text]**

## 2. Write fence: failing closed, protected files (hooks/write_fence/hook.py)

- `FENCE-FAIL-CLOSED` · hook.py:1908-1912, 1848-1856, 283, 575, 597 · all · any crash, bad stdin, unknown agent, bad config, a write naming no path, or a Bash call with no command text is refused (`FAIL_CLOSED`).
- `FENCE-SCANNER-PIN` · hook.py:36-37, 144-155 · all · a Bash call is refused (fail closed) when `bash_scan.py` does not match its pinned sha256 prefix (`fence.bash_scan_sha256_prefix` overrides).
- `FENCE-NO-AGENT` · hook.py:1819-1832, 1884-1891 · a session under a factory root that is no agent's · every write refused (`NO_AGENT`); reads and read-only Bash pass.
- `FENCE-DELETE-WALK` · hook.py:312-316, 517-529 · all · deleting a folder judges each protected thing below it (hook dirs, factory.toml, the window file, crew `.git`, every settings.json/settings.local.json) as its own delete; a folder over 200,000 entries is refused.
- `FENCE-FILES` · hook.py:347-355 · all (planner included) · no write to any `settings.json`/`settings.local.json`, anything under a `.claude/agents/` or `.claude/skills/`, the installed hook dir, the kit's own `hooks/` (this pin and `--kit` checkout), `factory.toml` or the update-window file (`FENCE_FILES`); only an open update window lists exceptions (FENCE-WINDOW). **[text]** for Bash (package 10, finding 2): the fence judges a command by its text, so a program the command runs (`python3 tools/write.py`, `pytest`) can still write where this refuses a direct write. Whole only for the vault and the mail clerk, whose Bash is allow-listed (READ-VAULT-BASH, FENCE-MAIL-CLERK).
- `FENCE-WINDOW` · hook.py:244-262, 303-308 · millwright · while `<tools>/fleet/update-window.json` names this millwright and `expires_at` is in the future, it may write (not delete, not mkdir) exactly the listed paths, settings files included; never factory.toml, the window file or the kit's hooks. A missing or bad window is closed.
- `FENCE-OWN-ROOT` · hook.py:340-346 · planner · never writes its own repo's `.claude/`, its own `CLAUDE.md`, or its own page `<roots>/<planner>.md` (`OWN_ROOT`). **[text]** for Bash (package 10, finding 2): the fence judges a command by its text, so a program the command runs (`python3 tools/write.py`, `pytest`) can still write where this refuses a direct write. Whole only for the vault and the mail clerk, whose Bash is allow-listed (READ-VAULT-BASH, FENCE-MAIL-CLERK).
- `FENCE-HOOKS-PATH-CONFIG` · hook.py:331-334 · all · no write to any `.git/config*` file (`HOOKS_PATH`).
- `FENCE-CREW-GIT-DELETE` · hook.py:335-337, 531-544 · all · no delete or move-away of a crew repository's `.git`.
- `FENCE-HOOKS-PATH-TEXT` · hook.py:1101-1103 · all · any Bash whose text contains `hookspath` (any case) is refused. **[text]**
- `FENCE-GIT-CONFIG` · hook.py:875-900, called 1114 · all · refuses `git -c`/`--config-env`, any `git config` that does not read (`--get*`, `--list`, `get`, `list`) or that carries a write verb, and any `GIT_CONFIG*`, `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR` in an assignment/env/export/declare. **[text]**
- `FENCE-GENERATED` · hook.py:491-515, 1165 · all · an installed generated file (last row per path in `<tools>/fleet/generated-files.jsonl`) is never written, moved or deleted, nor a folder holding one, except the destination of `factory table install <file> <dest>`; when the record cannot be read, any `.json` write or folder delete is refused (`GENERATED`). **[text]** for Bash (package 10, finding 2): the fence judges a command by its text, so a program the command runs (`python3 tools/write.py`, `pytest`) can still write where this refuses a direct write. Whole only for the vault and the mail clerk, whose Bash is allow-listed (READ-VAULT-BASH, FENCE-MAIL-CLERK).
- `FENCE-ROOT-BLOCK-TOOL` · hook.py:1253-1286, called 578-579 · all · a Write/Edit/MultiEdit to `<roots>/<stem>.md` that changes the "This factory" block between its markers, or a marker, or that the fence cannot apply/read, is refused (`ROOT_BLOCK`).
- `FENCE-MILLWRIGHT-PAGE` · hook.py:1261-1265, 1316-1319 · all · the millwright's page is written by no agent (the millwright only inside a window listing it), and deleted or moved by none.
- `FENCE-ROOT-BLOCK-BASH` · hook.py:1288-1321, called 1158-1160 · all · any Bash write, delete or move onto/off a page holding the block, or of the pages' folder whole, is refused. **[text]**
- `FENCE-IMPORT-LINE` · hook.py:1522-1553, called 586-588 · trade, inspector, planner, vault · a Write/Edit to a crew repository's `CLAUDE.md` must keep every line up to and including the first `@import` unchanged and add/remove no import anywhere (`RULES_UPKEEP`); the lanes still decide whether the agent may write the file at all.

## 3. Write fence: lanes and the mail folder (hook.py `judge`)

- `FENCE-USAGE-GATE` · hook.py:234-242, 299-302, 273-279 · all · while any meter window is at/above `gate.threshold` (or the meter is missing/malformed) the only write allowed is a NEW `.md` directly in a mailbox (not broadcast, not handled/) (`USAGE_GATE`); checked before every other rule.
- `FENCE-LANES` · hook.py:356-363, 426-428, 546-550 · all · a write lands only in the agent's `dir`/`also_dirs`, the system temp folder, the session scratchpad, its auto-memory folder `~/.claude/projects/<own-slug>*/memory/`, or the mail folder under the rules below (`OUT_OF_LANE`). **[text]** for Bash (package 10, finding 2): the fence judges a command by its text, so a program the command runs (`python3 tools/write.py`, `pytest`) can still write where this refuses a direct write. Whole only for the vault and the mail clerk, whose Bash is allow-listed (READ-VAULT-BASH, FENCE-MAIL-CLERK).
- `FENCE-INSPECTOR-CONFORMANCE-LANE` · hook.py:204-205 · inspector · `<vault>/Conformance/` is added to its lanes.
- `FENCE-VAULT-CONFORMANCE` · hook.py:323-326 · vault (and its subagents) · never writes or deletes into `<vault>/Conformance/` (`CONFORMANCE`).
- `FENCE-VAULT-GIT` · hook.py:206, 327-330 · vault · never writes `<vault>/.git/hooks` or `<vault>/.git/config` (`VAULT_GIT`).
- `FENCE-MAIL-ROOT` · hook.py:417-418 · all but vault · nothing written at the top of the mail folder outside a mailbox (`OUT_OF_LANE`).
- `FENCE-OTHER-MAILBOX-NEW-ONLY` · hook.py:421-425 · all but vault (`all_correspondence` defaults true for the vault only, factory_config.py:616) · in another agent's mailbox only a NEW `.md` directly at `<mail>/<box>/<name>.md`; no overwrite, edit, delete, folder (`MAILBOX_LETTER_ONLY`).
- `FENCE-OTHER-HANDLED` · hook.py:419-420 · all but vault · nothing written below another agent's `handled/` (`MAILBOX_HANDLED`).
- `FENCE-OLD-MAILBOX` · hook.py:383-387 · all · nothing written into a folder that is an agent's old name/alias (`MAILBOX_OLD_NAME`).
- `FENCE-HANDLED-MOVES` · hook.py:388-397, 1166-1180 · own mailbox (all), any mailbox (vault) · a new file in a `handled/` folder only by `mv` of a letter already in the mail folder, name kept (`HANDLED_MOVES`).
- `FENCE-LETTER-SENDER` · hook.py:398-401, 478-489 · all · a new letter whose name parses (`<date>-<sender>-...`) must name the writer's own stem or alias, never another agent or `factory`; the owner's mailbox is excluded from this check (`LETTER_SENDER`).
- `FENCE-LETTER-KEPT` · hook.py:409-414, 430-441 · all (vault included) · a letter already at a mailbox top, in a `handled/`, or in `issues/waiting/` is never overwritten or edited by any tool (`LETTER_KEPT`). Deletes are not covered (see section 18).
- `FENCE-LETTER-MOVES` · hook.py:1161-1162, 1188-1211 · all but vault · `mv` of a letter may only land in its own mailbox's `handled/` (the millwright's also `issues/waiting/`); never into another mailbox (`LETTER_MOVES`). **[text]**: Bash moves only.
- `FENCE-BROADCAST-NO-DELETE` · hook.py:405-408 · all · the broadcast folder is written and edited, never deleted from (`BROADCAST_DELETE`).
- `FENCE-ISSUES-WAITING` · hook.py:402-404, 1214-1243, 1163-1164 · all but millwright refused outright; millwright · `issues/waiting/` takes only a letter moved from the top of issues under the same name, onto nothing, or a new report; never an overwrite or edit (`ISSUES_WAITING`).
- `FENCE-STATUS-LETTER` · hook.py:443-476, called 591-592 · all · a NEW letter written by the Write tool directly in a mailbox (not `<runs>`) carrying a line starting `**Order:**`, `**Stage:**`, `**Commit:**` or `**Verdict:**`, or `**Asking for:** a work package`/`an inspection`, is refused naming the board command (`STATUS_LETTER`). Write tool only: a letter written by Bash is not read.
- `FENCE-RUNS-FILE` · hook.py:364-382 · trade, inspector; millwright with a fix request · the run queue takes only a NEW `.md` directly in `<runs>/`, named for the writer's own stem; planner and vault file none; no edit, move or delete of a request (`RUNS`).
- `FENCE-RUNS-MILLWRIGHT` · hook.py:371, 1489-1508 · millwright · its request is filed by the Write tool with `from:` its own stem, `batch: fix` and `letter:` naming a letter.
- `FENCE-RUNS-VALIDATE` · hook.py:1345-1371 · trade, inspector, millwright · a Write into `<runs>/` is validated by `fleetruns.parse_bytes` (section 15) and refused with the fix when invalid, or when validation cannot run.
- `FENCE-RUNS-WITHDRAW` · hook.py:1404-1484, 1137, 1144 · trade, inspector, millwright · the one exception: a plain `mv` of its own waiting request (name and `from:` both its own) to `<runs>/withdrawn/<same name>`, then exactly one `withdrawn: <reason>` line appended by Write/Edit; anything else in `withdrawn/` is refused.
- `FENCE-RUNS-NOTE` · hook.py:1373-1401 · trade, inspector, millwright · allowed with a note (not a refusal): a second request for a task already waiting tells the agent to add `refiles:` or `after:`.
- `FENCE-RULES-UPKEEP` · hook.py:309-311, 1510-1520, 1146-1157, 1324-1340 · millwright · writes a crew repository's `CLAUDE.md` only by Write/Edit, below the first import line, adding/removing no import (an open window listing the file lets it change it whole); never by Bash; git's writes in a crew repo only by the exact command `git -C <repo> commit -m "<msg>" -- CLAUDE.md` alone (`RULES_UPKEEP`). **[text]** for the commit form.
- `FENCE-BOARD-RECORD` · hook.py:317-321, 1556-1575 · all · once `<vault>/Board/record/` exists, no tool writes, edits, moves or deletes the record or any note under `Board/Goals`/`Board/Tasks` (`BOARD`).
- `FENCE-BOARD-CMD` · hook.py:1123-1130 · all agent types · `factory board <cmd>` is refused unless `<cmd>` is `jobs`/`show`/`unplanned` or listed for the agent's type in `board.may`. **[text]**; board.py repeats the check in code (BOARD-MAY).
- `FENCE-ORDERS` · hook.py:1131-1134 · all but planner · `factory order` refused (`ORDERS`). **[text]**; factorycli repeats it (CMD-ORDER).
- `FENCE-WINDOW-CHECK` · hook.py:1119-1122 · all but millwright · `factory window ...` refused (`WINDOW_CHECK`). **[text]**; factorycli repeats it (CMD-WINDOW).
- `FENCE-READY` · hook.py:1626-1631 · vault, unconverted vault only · board notes are written by Write/Edit, never by Bash (`READY`). A `mv`/`git mv` that only files a note into a new folder, same name, onto nothing, is exempt (hook.py:1577-1620).
- `FENCE-TASK-NOTE` · hook.py:1636-1642, 1726-1779 · vault, unconverted vault only · a Write/Edit to an existing task note may not change `state`, `orders`, `holds` or its `## Log` (except `state` planned→open, and a `component: vault` chore); an unreadable note or front matter is refused (`TASK_NOTE`).
- `FENCE-OWNER-MAIL` · hook.py:1632-1634, 1701-1724 · vault · its letter to the owner's mailbox is a new Write named `<today>-<vault stem>-<slug>.md` in the project time zone, one a day (counting the mailbox and its handled/); a second only when `**Asking for:**` starts `an emergency`; never by Bash (`OWNER_MAIL`).
- `FENCE-DECISION-BY` · hook.py:1643-1689 · vault · a new note in `<vault>/Decisions/` written by Write must carry `by:` in front matter, and no Write/Edit removes an existing `by:`; Bash writes are not judged on content (`DECISION_BY`).

## 4. Write fence: subagents by `agent_type`

- `FENCE-SUBAGENT-READONLY` · hook.py:100-103, 832-873 · scout, reader, second-reader, spec-reader, diff-reader, task-drafter, code-scout, order-writer, log-reader · no Write/Edit/MultiEdit/NotebookEdit; no Bash that writes or whose write target is unresolved; no `factory` command but `board jobs|show|unplanned` and `check vault`; no kit script run by path or by an interpreter (`SUBAGENT_WRITES`). **[text]** for Bash.
- `FENCE-INSPECTOR-SUBAGENT` · hook.py:105-106, 791-822 · test-inspector, test-runner, code-checker (under the inspector) · writes only in the system temp folder and the scratchpad; no `factory` command but the reads; no git commit/push/tag/notes/update-ref/am/merge/rebase/cherry-pick/revert; no unresolved write (`INSPECTOR_SUBAGENT`). **[text]**
- `FENCE-HOUSEKEEPER` · hook.py:107-108, 731-789; hooks/housekeeping_runs.py:278-322 · housekeeper (under a trade) · writes only inside the repository of its trade's open run (`<tools>/housekeeping/runs.json`), before its deadline, never in `.git`, never a NEVER_PATHS file (tests, manifests, lockfiles, CI, build), no delete; git only status/diff/log/show/ls-files/grep/blame/rev-parse/describe/shortlog; `factory` reads only; with no run open or past time, no Bash program other than git/factory reads; an unreadable run record refuses (`HOUSEKEEPER`). **[text]** for what a linter writes.
- `FENCE-VAULT-UNNAMED-SUBAGENT` · hook.py:612-633 · any vault subagent other than reader/scribe/mail-clerk (fork, unnamed) · writes nothing, by tool or Bash (`WORKER_LANE`).
- `FENCE-SCRIBE` · hook.py:635-690 · scribe · Write/Edit only inside the vault and never the mail folder; its Bash writes only by `git add`/`git commit` of the vault, `commit` with `--` and paths and no `-a`/`--all`/`--amend`, `add` naming paths with no `-A`/`--all`/`-u`/`.`; `factory` only `check vault` (`WORKER_LANE`). **[text]**
- `FENCE-MAIL-CLERK` · hook.py:692-721 · mail-clerk · Write only of a NEW `.md` directly in a mailbox, never the owner's or broadcast; its Bash only moves a letter from the vault's mailbox to the vault's `handled/`; no `factory` command (`WORKER_LANE`). **[text]**

## 5. Write fence: the shell (all agent types)

- `FENCE-UNRESOLVED` · hook.py:1104-1109, 1115-1117 · all · a command the scanner cannot parse, or any write or exec whose target the text does not fix (section 6), is refused (`UNRESOLVED`). **[text]**
- `FENCE-OWNER-SHELL-NAME` · hook.py:907-920, 1108, 1110 · all · a command whose text (quotes/backslashes removed) names `CLAUDECODE` anywhere but as the pattern of grep/egrep/fgrep/zgrep/rg (not `rg --pre`) or `git grep` (not `-O`), or lists it by `${!CLAUDE@}`-style prefix expansion, is refused (`OWNER_SHELL`). **[text]**
- `FENCE-OWNER-SHELL-DROP` · hook.py:967-1033 · all · `env -S`/`--split-string` always refused; a `factory`/`factory-*`/`fleet-*` command beside env -i/-/-u/--ignore-environment/--unset, `exec -c`, unset/export -n of a computed or CLAUDE* name, or sudo/su/runuser/doas, is refused. **[text]**; the command side is CMD-OWNER-SHELL.
- `FENCE-OUTSIDE-SESSION` · hook.py:46-52, 1035-1098 · all agent types · refuses at, batch, systemd-run, screen, crontab (but `crontab -l`), and tmux except its read subcommands and `send-keys` with no target; `-c/-f/-C`, chained `;` words and `display #()` refused (`OUTSIDE_SESSION`). **[text]**

## 6. The scanner's unresolved cases (hooks/write_fence/bash_scan.py, refused by FENCE-UNRESOLVED; the read hook's VAULT-BASH refuses all of them for the vault)

- `SCAN-TOO-LONG` · bash_scan.py:764 · all · command text over 200,000 characters is unparsable.
- `SCAN-UNPARSABLE` · bash_scan.py:235-551, 626, 632, 672 · all · unterminated quotes/groups/heredocs, a redirection without target, a brace expansion or wildcard too large to check: unparsable.
- `SCAN-DEPTH` · bash_scan.py:760-762 · all · nesting deeper than 6 levels is an unresolved exec.
- `SCAN-COMPUTED-NAME` · bash_scan.py:845-847 · all · a command name holding a variable, substitution or wildcard is an unresolved exec.
- `SCAN-COMPUTED-PATH` · bash_scan.py:802-810, 820-824 · all · a write/create/modify/delete whose path is computed at run time, or whose cwd is unknown, is unresolved.
- `SCAN-EVAL-SHELL` · bash_scan.py:966-1004 · all · `eval` of computed text, `sh -c` of a computed string, or a shell reading its commands from a pipe is an unresolved exec.
- `SCAN-XARGS` · bash_scan.py:1071-1096 · all · xargs feeding a deleter, creator, modifier, copier, editor, tee/sed/perl/git/dd, a shell or an interpreter is an unresolved write.
- `SCAN-GIT-DIR` · bash_scan.py:1426-1428 · all · git with `--git-dir`, `--work-tree`, `--namespace`, `--exec-path` is an unresolved write.
- `SCAN-GIT-WRITES` · bash_scan.py:1446-1486 · all · any git subcommand outside the read-only list records a modify of the repository (cwd or `-C`), so it is judged by the lanes; `git rm` pathspecs git matches (globs, `:` magic, `--pathspec-from-file`) are unresolved.
- `SCAN-COPY-LINK-TAR` · bash_scan.py:1301, 1322, 1552, 1577 · all · a cp/mv/install/rsync/ln destination, ln target, tar -x or unzip target the text does not fix is unresolved.
- `SCAN-TABLE-INSTALL` · bash_scan.py:1329-1338 · all · `factory table install` with other than exactly `<file> <destination>` is unresolved; its destination is the one write GENERATED allows.
- `SCAN-INLINE-CODE` · bash_scan.py:1006-1061 · all · inline interpreter code (`python -c`, `node -e`, ...) that contains a writing token records a modify of every path-like string literal; a computed path is invisible. **[text]**, heuristic.

## 7. Read hook (hooks/read_fence/hook.py; Read, Grep, Glob, LS, Bash after the fence allows them)

- `READ-FAIL-CLOSED` · hook.py:690-694, 427-428, 453-454, 442-443 · all · a crash, bad input, a Glob with no pattern or a Bash with no text is refused.
- `READ-OWNER-FILE` · hook.py:69-72, 311-314, 469-471 · all · no read of `<tools>/monitor/devices.json`, `watch/reads.jsonl`, `watch/pokes.jsonl`, `watch/permission-refusals.jsonl`, `watch/at-prompt.json`, `mcp/calls.jsonl`, `mcp/secret.env`, `mcp/server.log`, `monitor/figures.json`, nor a search of a folder holding one, nor (unparsable) command text naming one (`OWNER_FILE`). **[text]** for Bash.
- `READ-HANDOFF` · hook.py:68, 283-284, 309-310 · all · no read of another agent's `<dir>/.factory/handoff.md` (a search of a folder holding one is allowed) (`HANDOFF`). **[text]** for Bash.
- `READ-VAULT-CODE-BLIND` · hook.py:317-323 · vault and its subagents · no read of anything in a trade's dir/also_dirs, nor a read or recursive search of a folder holding one (a plain listing of names excepted) (`CODE_BLIND`).
- `READ-VAULT-BASH` · hook.py:79-180, 494-532, 573-683 · vault and its subagents · Bash runs only ls, cat, head, tail, wc, grep/egrep/fgrep, rg, sort, uniq, cut, tr, diff, comm, stat, file, du, tree, basename, dirname, realpath, readlink, pwd, echo, printf, true, false, date, cd, mkdir, mv, cp, rm, rmdir, touch, test/[, find (no -exec/-ok/-fprint/-L/-H/-follow), git (status, add, commit, log, diff, show, mv, rm, restore, reset, ls-files, grep, blame, rev-parse, branch, switch, stash), `factory check vault [paths in the vault] [--json]` / `--misses <goal>` (not `--provisional`), `factory board <cmd> ...` (the board's `[board.may]` and FENCE-BOARD-CMD decide which; since fe8e17f, C45) and `factory spec apply <change order> [--dry-run]`, the change order a bare name or a path in the mail folder (since fe8e17f); each only with its listed options; no program by path, no assignment, no run-time value, no unfixed cwd, nothing unparsable or unresolved (`VAULT_BASH`).
- `READ-TRADE-OVERLAY` · hook.py:280, 326-330 · trade and its subagents · no read of another agent's page `<roots>/<stem>.md`, nor a recursive search of a folder holding one; Glob (names) passes (`OVERLAY`). **[text]** for Bash.
- `READ-TRADE-VAULT-GIT` · hook.py:619-644 · trade · no git whose cwd, `-C`, `--git-dir`, `--work-tree` or GIT_DIR/GIT_WORK_TREE/GIT_COMMON_DIR lands in the vault (`OVERLAY`). **[text]**
- `READ-TRADE-UNRESOLVED-READER` · hook.py:178-180, 645-647 · trade · a reading command (cat, grep, sed, cp, ...) given a variable or substitution is refused (`OVERLAY`). **[text]**
- `READ-INSPECTOR-OWN` · hook.py:227-244, 324-325, 334-340, 466-468, 497-522 · inspector's own session (calls with no agent_id) · reads no file in a crew, searches no folder holding one, runs no command in or naming a crew path, except `ls`/LS/Glob, `factory`, and git log/rev-parse/rev-list/merge-base/status/branch/symbolic-ref/describe/shortlog without content-printing flags (`-p`, `-u`, `--patch`, `-L`, `--word-diff`, ...); unparsable text naming a crew is refused (`INSPECTOR_OWN`). **[text]**; its subagents are not bound.
- `READ-MILLWRIGHT-LIMITS` · hook.py:286-289, 342-377, 461-463 · millwright (while `fence.millwright_read_limits`, default true) · no read of anything under `project.data_dir` or `~/.claude/projects/`, no never-served secret name (`*.env`, `.env*`, `*.pem`, `*.key`, `id_rsa*`, ...; hooks/never_served.py:8-15), no search of a folder holding one (walk capped at 20,000 entries, then refused), and no unparsable command naming one (`MILLWRIGHT_READS`). **[text]** for Bash.
- `READ-FIRST-READ-RECORD` · hook.py:379-419, 686 · all · records (does not refuse) the first read of each letter at the top of the agent's own mailbox into `<tools>/watch/reads.jsonl`.

## 8. Usage gate and pace (hooks/usage_gate/, bin/theloop.py, bin/fleetwatch.py)

- `GATE-STATE` · hooks/usage_gate/usage_gate.py:98-120, 87-95 · all · gated when any reported window (seven_day, five_hour) is at/above `gate.threshold` (default 87, out-of-range reverts to 87) before its reset; a missing/malformed meter is its own non-ok state. Drives FENCE-USAGE-GATE.
- `GATE-METER-HOLD` · usage_gate.py:134-161; statusline_meter.py · all · a lower reading of the same window does not replace a higher one for `gate.hold_seconds` (600), so an idle session cannot lift the gate.
- `GATE-ROUTING` · usage_gate.py:123-131; meter_status.py:33-41 · kit passes · routing holds (exit 3) at threshold minus `gate.stop_margin` (5), or when the meter or factory.toml cannot be read.
- `GATE-WATCH-PASS` · bin/fleetwatch.py:180-188, 991-993 · kit · the watch loop runs no pass while the gate is not ok (an unreadable gate counts as shut).
- `GATE-PACE-PICK` · bin/theloop.py:383-406, 387-390, called 415 · all agent types (`factory board pick`) · while the weekly pace line holds, picking a new order is refused; an order already picked, reported, or a merge order goes on. Fails open: a pace that cannot be read refuses nothing.
- `GATE-PACE-HOUSEKEEP` · bin/housekeep.py:103-108 · trade · no housekeeping run starts while the pace holds.
- `GATE-NO-AUTOCONTINUE` · bin/fleetagent.py:155 (rendered settings) · all · `autoContinueAtUsageLimit: false`: the CLI never resumes on its own after a usage limit.

## 9. Stop hook: the drain (hooks/drain_inbox/drain-inbox.sh; Stop in all five templates)

- `DRAIN-SETTINGS` · drain-inbox.sh:47-50 · all · unreadable settings: reported, the turn ends (exit 1, never traps the agent).
- `DRAIN-GATE` · drain-inbox.sh:72-80 · all · while the gate is GATED the stop is never blocked and mail is held.
- `DRAIN-PICKED-ORDER` · drain-inbox.sh:107-133; picked_order.py:20-44 · all with a board record · the first stop in a session with a picked order (not a mail/issue order whose letter is filed) is blocked with the three endings (done, held via ask/run/wait, stuck), or for a merge order `checked`/`stuck`; later stops in that session for that order end the turn without looking at mail.
- `DRAIN-CEILING` · drain-inbox.sh:135-139 · all · after `drain.max_surfaced` items in a session, stops are allowed.
- `DRAIN-RETIRED` · drain-inbox.sh:148-157 · retired agent · its archived mailbox in `_frozen/` lets it stop.
- `DRAIN-NO-INBOX` · drain-inbox.sh:159-168 · all · a missing mailbox blocks the stop with instructions.
- `DRAIN-UNREAD-MAIL` · drain-inbox.sh:194-207, 244-253, 336-349, 391 · all · each `.md` at the top of the agent's mailbox blocks the stop once a session, again after `drain.resurface_minutes`; letters named for the agent itself and listed-as-finished ones excepted.
- `DRAIN-FINISHED` · drain-inbox.sh:177-187, 245-247, 298-334 · all · letters `bin/mailclosed.py` calls finished (closed task, or a notice older than `drain.notice_days`) block every stop until filed (counted toward the ceiling).
- `DRAIN-BROADCAST` · drain-inbox.sh:211-217 · all · broadcasts touched within `drain.broadcast_days` block the stop once per session per version.
- `DRAIN-OWNER-NUDGE` · drain-inbox.sh:219-228, 351-361; drain_settings.py:106 · trade, inspector, planner · a letter it filed today in the owner's mailbox blocks the stop once with "no agent but the vault writes to the owner". A nudge, not a refusal: the fence lets non-vault agents write there.
- `DRAIN-HEADER-FORMAT` · drain-inbox.sh:230-242, 363-373 · all · a letter it filed today whose first non-blank line is not a `**Field:**` header blocks the stop once with the template path.

## 10. Git hooks: crew repositories (root-owned, `core.hooksPath`)

- `GIT-HOUSEKEEPING-SCOPE` · hooks/merge_trigger/commit-msg.sh.in:10-19 · anyone committing in a crew repo · the check runs only when the message's first line starts `housekeeping` or the repo has an open-run marker; other commits pass.
- `GIT-HOUSEKEEPING-STOPPED` · commit-msg.sh.in:26-31 · trade (housekeeping) · a housekeeping commit after the kit stopped the run past its time is refused.
- `GIT-HOUSEKEEPING-MESSAGE` · commit-msg.sh.in:33-34 · all committers in that repo · while a run is open, a commit whose message does not start `housekeeping` is refused.
- `GIT-HOUSEKEEPING-DEADLINE` · commit-msg.sh.in:35-38 · trade · a commit past the run's deadline, or with an unreadable marker or clock, is refused.
- `GIT-HOUSEKEEPING-PATHS` · commit-msg.sh.in:41-60 · trade · a housekeeping commit staging a test, a manifest, lockfile, CI or build file (same list as NEVER_PATHS), or a git-quoted name, is refused.
- `GIT-MERGE-TRIGGER` · hooks/merge_trigger/hook.sh.in:69-84 · all committers · forces, never refuses: a commit or merge on a crew repo's tracked branch writes `<sha> <repo>` to `<tools>/merges/<key>`, from which the kit makes the inspector's merge order (bin/theloop.py:205).

## 11. Git hook: the vault's pre-commit (hooks/capcheck/)

- `CAP-SETTINGS` · capcheck/pre-commit:12-23; capcheck.py:236-238 · vault, scribe, owner · settings that cannot be read refuse the commit.
- `CAP-SESSION-START` · capcheck.py:141-152 · vault · the vault's `CLAUDE.md` and every `<roots>/*.md` at most `caps.session_start` words.
- `CAP-COMBINED` · capcheck.py:154-166 · vault · each roots page plus `caps.combined_extra` at most `caps.combined`.
- `CAP-LIVE-SPEC` · capcheck.py:168-181 · vault · every other live page (not in `caps.exempt_top`/`exempt_dirs`) at most `caps.live_page`, or `caps.spec_page` in `caps.spec_tier`.
- `CAP-INDEX` · capcheck.py:183-208 · vault · `vault.index_page` holds headings and `- ` links; at most `caps.index_prose_max` other lines.
- `CAP-UNREADABLE` · capcheck.py:74-92, 133-139 · vault · a page that is a link, FIFO or unreadable is a broken cap.
- `CAP-REQFORM` · capcheck/pre-commit:24-35; reqform.py:91-127, 166-183 · vault, scribe, owner · a staged new or changed spec requirement must be a top-level `- ` item ending `^<section>-r<N>`, in one of the five EARS-style forms, with an `example:: when ..., then ...` line; `spec.requirement_form = "warn"` reports instead; an unchanged one out of form is only warned.

## 12. Who may run a command (bin/fleetlib.py run_script, bin/factorycli.py)

- `CMD-OWNER-ONLY` · fleetlib.py:232-275; factorycli.py:181-213 · all agent types · with `CLAUDECODE` set, every command routed through `run_script` without an agent list is refused: new, retire, trial, runs/run/deny, mail, ledger, probe, mcp, mailbox, standing, here, poke, floor, and fleet-apply (apply, verify), fleet-repo-new, fleet-env-promote.
- `CMD-OWNER-SHELL` · fleetlib.py:150-229, 264-267; board.py:1716-1720 · an agent that dropped CLAUDECODE · with CLAUDECODE absent, an owner's command (and `factory board`) refuses when a Claude Code process is among its parents, or when the parents cannot be read.
- `CMD-INIT-AND-SEAL` · fleetagent.py:936-938; fleet-seal:183-184 · all · `factory init` and `fleet-seal` refuse with CLAUDECODE set.
- `CMD-TYPED` · fleetlib.py:243-262 · all · a command with an agent list refuses a session in no agent's folder, or of another type, and an unreadable factory.toml.
- `CMD-ORDER` · factorycli.py:166-169 · planner only · `factory order` (new, place, withdraw).
- `CMD-SPEC` · factorycli.py:174-176 · vault only (and owner) · `factory spec apply`.
- `CMD-HOUSEKEEP` · factorycli.py:177-179; housekeep.py:255-266 · trade only (and owner) · `factory housekeep`; housekeep_body refuses any caller that is not a trade.
- `CMD-WINDOW` · factorycli.py:199-202 · millwright only (and owner) · `factory window check`.
- `CMD-BOARD-CALLER` · factorycli.py:170-173; board.py:1710-1725 · all · `factory board` from a Claude Code session in no agent's folder is refused.

## 13. `factory board` (bin/board.py)

- `BOARD-MAY` · board.py:1613, 1728-1735, 2092-2101; factory_config.py:206-220 · all agent types · each writing command must be in `board.may[type]`; defaults: vault set, edit, priority, gap, answer, pick, done, stuck, ask, wait, idle; planner add goal/task/requirement/order, edit, gap, set, withdraw, met, idle; inspector rule, checked, pick, stuck, ask, run, wait, idle, answer; trade pick, done, stuck, ask, run, wait, idle, answer; millwright pick, stuck, ask, run, idle, answer. `add phase`, `sign`, `free`, `result` are in no list: the owner's. `jobs`, `show`, `unplanned` are anyone's.
- `BOARD-NO-RECORD` · board.py:1822 · all · refused until the vault has a board record.
- `BOARD-TEXT-WORDS` · board.py:1700-1707, 1826 · all · any free-text field over `board.text_words` (300) refuses the command.
- `BOARD-MOVES` · board.py:686-698, 711-716 · all · an order moves only along the MOVES table (open→picked by pick, picked→reported by done, reported→done/picked/stuck/open by rule, picked→held by ask/run/wait, picked→stuck by stuck, stuck→open by free, stuck→withdrawn by withdraw, kit-only moves for new/held/mail orders); any other move is refused.
- `BOARD-ONE-A-SESSION` · board.py:1889-1895; theloop.py:409-442 · all agent types (not owner) · pick refused while another order of the caller's is picked, once the session has ended an order since the loop's last pass (done/ask/run/wait/stuck/rule in the log), while a clear is owed, or while the session's order awaits its verdict or moved off it.
- `BOARD-DONE` · board.py:1037-1068, 1897-1906 · whoever runs done (vault, trade by default) · refused for mail/issue/question/merge/gap orders (each named its own ending); the commit must be 7-40 hex; a code order may not name, for a frozen requirement, a test other than the frozen one (it compares the `--test` names only: an edited test file passes); a tests order needs `--test <req>=<test>` for every requirement it covers. A `built` order goes straight to done.
- `BOARD-RULE` · board.py:1086-1143, 1929-1943 · inspector · verdict `confirm` or `deny` only, only on a reported order; a denial names `--failed` requirements the order covers and gives notes (over `board.denial_note_words` warns); past `board.denials_before_stuck` (1) denials the order goes stuck (forced); a confirmed tests order freezes its tests onto the code order (forced).
- `BOARD-CHECKED` · board.py:849-862 · inspector · `checked` only on a merge order, picked, naming the commit the order names.
- `BOARD-STUCK` · board.py:1146-1154, 1909-1913 · whoever runs stuck · needs `--where` and a non-empty `--why`; a stuck-by-form order is the owner's to free.
- `BOARD-RUN` · board.py:955-1002, 1919-1923 · inspector, trade, millwright · `run` only on the caller's own picked order; each field one line; `--command` holds no ``` fence; the request must pass the console's validation (section 15).
- `BOARD-ASK-WAIT` · board.py:905-942, 1020-1023, 785-792, 763-783 · whoever runs them · a question needs text; `wait --on` must name an existing order; a wait that would close a loop is refused.
- `BOARD-ANSWER` · board.py:1204-1215 · all · a question put to an agent is answered only by it, the owner or the kit.
- `BOARD-ADD-ORDER` · board.py:2055-2080, 873-893; floor.py:202-204 · planner · the task must exist, `--after` must name existing orders, `--covers` must be among the task's requirements, the agent must be a trade, no loop; with `board.tests_and_code = "two"` it always makes a linked tests and code pair (forced).
- `BOARD-ADD-IDS` · board.py:1443-1501, 588 · planner · goal IDs end `g<n>`, task IDs `t<n>`; a requirement is one sentence without `^` attached to an existing goal/task, `--spec` a block ID; IDs are unique.
- `BOARD-SET` · board.py:476-541, 2026-2052, 1845-1855 · vault, planner · `set` names a goal or task field only; a task's `state`, `orders`, `holds`, `log` are not settable by agents (except `state` planned→open, and a vault chore's own); `component` to/from vault on a task with orders/holds is the owner's; `id` never changes; a goal's/task's state is worked out, not set; fields are type-checked.
- `BOARD-OPENING` · board.py:1858-1859, 2083-2089; unplanned.py:277-294 · vault, planner · a goal set to working, or a task planned→open, only where the kit's own rule would open it (no open task gap holds it, its goal open or opening).
- `BOARD-EDIT` · board.py:1503-1537 · vault, planner · edit replaces one whole line found exactly once; never the generated line, the log, the front matter, or a requirement's block ID.
- `BOARD-WITHDRAW` · board.py:1157-1173 · planner · only an order stuck by denials, replaced by a new order of the same task.
- `BOARD-MET` · board.py:1176-1186 · planner · needs `--where` and an existing requirement.
- `BOARD-GAP` · board.py:1990-1993; unplanned.py:41-93 · vault (escalate), planner/vault (add, close) · only the vault (or owner) escalates, never a work-order gap; add needs a level, a known kind, text and a valid phase; close needs `--by` and an open gap.
- `BOARD-IDLE` · board.py:1994-2005 · all agent types · `idle` refused while the named agent has an open or picked order on its list. (The named agent is not checked against the caller.)
- `BOARD-SIGN` · board.py:1553-1570 · owner by default · a phase opens once and closes only when open.

## 14. Other commands agents run

- `ORDER-FLOOR` · bin/floor.py:224-267 · planner · `factory order place/withdraw` only on orders the kit issued and holds (stage names checked).
- `SPEC-APPLY` · bin/changeorder.py:116, 219, 505, 547-549, 623-673 · vault · a change order is applied whole or not at all: it must be in the mail folder, open `# Change order`, every delta must apply, every added/changed requirement must pass reqform, the vault tree must be clean and the order not applied before; committed alone through the pre-commit hook (forced).
- `SPEC-GAP-LIMIT` · changeorder.py:688-710 · vault · a change closing a gap it has (not escalated) may touch at most `vault.gap_section_limit` (2) spec sections; named gaps must exist and be open.
- `HOUSEKEEP-START` · bin/housekeep.py:103-140 · trade · one run open at a time; no run while the trade has an open or reported order, while each repo was tidied within `housekeeping.every_days`, or on an unclean tree; the run gets a deadline of `housekeeping.minutes` (forced; the kit stashes what a late run changed, housekeep.py:143-170).
- `HOUSEKEEP-DONE` · housekeep.py:186, 230 · trade · done only with a run open.
- `TABLE-INSTALL` · bin/factorytable.py:174-227 · any agent (no caller guard) · installs only a file from a delivered package (`<mail>/<box>/<package>/<file>` whose cover letter exists) that verifies, into a git repository, never over a file that is not an installed generated file, and never when the record is unreadable.
- `TABLE-MAKE` · factorytable.py:51-61, 100-116 · any agent · `make` reads only spec pages (not roots, never-served names) and writes only into an unsent package folder `<mail>/<box>/<letter-shaped name>/`.
- `CHECK-VAULT-PATHS` · bin/fleetcheck.py:888-908, 1146-1187 · all · `factory check vault` refuses a path outside the vault.

## 15. Run request validation (bin/fleetruns.py parse_bytes; via FENCE-RUNS-VALIDATE and BOARD-RUN)

- `RUNREQ-FILE` · fleetruns.py:291-338 · trade, inspector, millwright · a regular file under 64 KiB, UTF-8, no NUL, named `<date>-<sender>-<task>[-wo-<n>]-<slug>.md`.
- `RUNREQ-FRONT` · fleetruns.py:341-371 · same · front matter opened and closed by `---`, `key: value` lines, known fields only, one of each, all required fields.
- `RUNREQ-SENDER` · fleetruns.py:374-381 · same · `from:` equals the name's sender and is a trade, inspector or millwright.
- `RUNREQ-MILLWRIGHT` · fleetruns.py:382-392 · millwright / others · the millwright files `batch: fix` with `letter:` naming a letter in issues or its handled/; nobody else carries `letter:`.
- `RUNREQ-FIELDS` · fleetruns.py:393-437 · same · `task:`/`wo:` agree with the name; `batch:` is `<goal>-open|close|fix`; `kind:` from the list, reinstall needs `check:`; `id:` is the file name; one absolute existing `cwd:`; one `user:`; `output:` a plain new file name; `notify:` an agent.
- `RUNREQ-EXIT-REPORT` · fleetruns.py:411-414 · same · the block's last line may not report `$?`.
- `RUNREQ-PROOF` · fleetruns.py:477-493 · same · `requirement:` must be a requirement ID and carries `expect:`, a pattern anchored at both ends.
- `RUNREQ-BODY` · fleetruns.py:539-594 · same · the body is one non-empty command block; each program it runs exists or is on the runner's PATH.
- `RUNREQ-REFILES-AFTER` · fleetruns.py:653-664, 689, 825-848 · same · `refiles:` names another existing request of the same sender; `after:` names existing other requests and closes no loop.

## 16. Settings templates and rendered settings (agents/*/settings.template.json, bin/fleetagent.py)

- `SET-TRADE-ALLOW` · agents/trade/settings.template.json:12-22 · trade · pre-allows `Bash(git commit *)` and Agent test-maker, implementation, review, triage, scout, housekeeper, log-reader; extra dirs: mail folder and vault.
- `SET-TRADE-DENY` · trade/settings.template.json:23-34 · trade · denies `Bash(git commit -a*)`, `Bash(git commit --all*)` (**[text]**, prefix: `git -C x commit -a` is not matched) and Agent crew, general-purpose, Explore, Plan, claude, statusline-setup, claude-code-guide.
- `SET-VAULT-ALLOW-DENY` · agents/vault/settings.template.json:12-28, 5 · vault · allows Agent reader, scribe, mail-clerk; denies Agent fork, `model:*`, general-purpose, Explore, Plan, claude, statusline-setup, claude-code-guide; subagent model forced to sonnet by env.
- `SET-PLANNER-ALLOW` · agents/planner/settings.template.json:11-20 · planner · allows `Edit(/<mail>/**)` and Agent spec-reader, second-reader, diff-reader, task-drafter, code-scout, order-writer; denies nothing built in.
- `SET-INSPECTOR-ALLOW` · agents/inspector/settings.template.json:11-18 · inspector · allows `Edit(/<mail>/<stem>/**)` and Agent scout, test-inspector, test-runner, code-checker; denies nothing built in.
- `SET-MILLWRIGHT` · agents/millwright/settings.template.json:12-17 · millwright · no allow or deny of its own; no PreCompact hook.
- `SET-EXTRA-RULES` · bin/fleetagent.py:84-85 · per agent · `agents.<stem>.allow`/`.deny` from factory.toml, plus `vault.deny_pages` appended to every agent's deny as bare absolute paths (not `Read(...)` rules; default empty).
- `SET-FORK-OFF` · fleetagent.py:146-147 · all · `CLAUDE_CODE_FORK_SUBAGENT=0` unless `fork_subagents` is set.
- `SET-SUBAGENT-LIMITS` · fleetagent.py:149-153 · per type, when set · `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` and `..._SPAWN_DEPTH`.
- `SET-STOP-AND-STATUS` · every template, Stop and statusLine · all · installs the drain (section 9) and the meter writer that feeds the gate.

## 17. Subagent tool lists (front matter, enforced by Claude Code)

- `TOOLS-READ-ONLY` · planner/spec-reader.md, second-reader.md, task-drafter.md, order-writer.md; trade/log-reader.md, review.md, triage.md; vault/reader.md · named · tools limited to Read, Grep, Glob (no Bash, no write).
- `TOOLS-READ-BASH` · planner/code-scout.md, diff-reader.md; trade/scout.md; inspector/test-inspector.md, test-runner.md, code-checker.md · named · Read, Grep, Glob, Bash (writes then held by FENCE-SUBAGENT-READONLY / FENCE-INSPECTOR-SUBAGENT).
- `TOOLS-WRITERS` · trade/housekeeper.md (Read, Grep, Glob, Edit, Write, Bash); vault/scribe.md (Read, Grep, Glob, Write, Edit, Bash); vault/mail-clerk.md (Read, Grep, Glob, Write, Bash, SendMessage) · named · the only subagents with write tools, each held by its fence lane.
- `TOOLS-UNLIMITED` · trade/test-maker.md, implementation.md · named · no `tools:` line: every tool, judged as the trade.
- `TOOLS-NO-HOOKS` · every subagent definition (`hooks: {}`) · all subagents · a subagent adds no hooks of its own.

## 18. Kit passes that force (not refusals; bin/theloop.py, bin/fleetwatch.py)

- `LOOP-CLEAR` · bin/theloop.py:1-15, 547-634, 701 · trade, inspector, vault, millwright · after an order ends (form, ruling, or verdict wait past `board.verdict_wait_minutes`) the kit sends `/clear` and a start line; a stopped session with a picked order is told its endings.
- `LOOP-MAIL-ORDERS` · theloop.py:113-157 · all list types · the kit turns waiting letters into mail orders and closes them when the letter leaves the mailbox top.
- `LOOP-MERGE-ORDERS` · theloop.py:158-235 · inspector · a merge record makes a merge order.
- `LOOP-COMPACT-KEEP` · hooks/compact_keep/keep.py:11-28 · vault, planner, inspector, trade · PreCompact prints what the summary must keep; never blocks.

## 19. Hooks that only record (no enforcement)

- `RECORD-COMPACTION` · hooks/compact_record/record.py · all · PostCompact appends counts to `<tools>/watch/compactions.jsonl`; always exit 0.
- `RECORD-PERMISSION` · hooks/permission_record/record.py · all · PermissionDenied, permission-prompt Notification, PostToolUse, Stop, SessionStart/End: records refusals and waiting prompts, stamps `.turn-worked`; always exit 0.
- `RECORD-METER` · hooks/usage_gate/statusline_meter.py · all · statusLine writes the meter; never fails the session.

## 20. Where the code stops (for the prose pass)

- Deleting a letter: `rm` of a letter in the agent's own mailbox (and, for the vault, in any mailbox) passes the fence (hook.py:409-416 judge only write/modify; own box returns at 415). "Never delete a letter" is prose.
- Writing to the owner: only the vault is held (FENCE-OWNER-MAIL); any other agent may create a letter in the owner's mailbox, and the drain only nudges (DRAIN-OWNER-NUDGE).
- STATUS_LETTER, DECISION_BY, ROOT_BLOCK content and LETTER_SENDER read the Write tool's content or a parsed name only; a Bash-written new letter's content is never read.
- Letter length: `caps.letter` is checked only by `capcheck.py --letters` (capcheck.py:210-224), which no hook passes; no code refuses a long letter.
- Board ownership: `pick`, `done`, `stuck`, `ask`, `wait` do not check that the order is the caller's (only `run` does, board.py:970, and `pick` checks the caller's other picks); `idle <agent>` does not check the agent is the caller.
- Unguarded commands: `factory up/down/restart/status/envs/attach` (os.execv of factory-up, factorycli.py:216-224), `factory watch`, `factory fresh`, `factory monitor devices --revoke`, `factory table`, `factory check` do not refuse an agent's session, and the managed deny list does not name them; the fence does not judge them either.
- Pace: `pace_refused` and `pace_holds` fail open (theloop.py:397-400, fleetwatch.py:253-256), unlike the gate.
- Built-in subagents: the inspector and planner templates deny no built-in agent type (Explore, general-purpose, Plan), as the trade and vault templates do; an unlisted type then falls to the permission prompt, not to a deny. (The inspector's `scout` is the trade's definition, hooks/factory_config.py:361-365, and is read-only by FENCE-SUBAGENT-READONLY.)

## Hooks whose purpose could not be determined

None. Every file under `hooks/` is accounted for above or is a helper read by one (factory_config.py, mailnames.py, importline.py, overlay_block.py, generated_record.py, never_served.py, housekeeping_runs.py, drain_settings.py, picked_order.py, meter_status.py).
