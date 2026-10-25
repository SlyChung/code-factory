# Write fence report

Suite output (`python3 _tools/write_fence/tests/run_suite.py`, exit 0, about 58 s):

    write_fence suite: 791 checks, 0 failed

Settings command (harness timeout 10 s, inner 5 s):

    sh -c 'timeout 5 python3 ~/Projects/ELIOT/_tools/write_fence/hook.py --agent {agent}; rc=$?; [ "$rc" -eq 0 ] && exit 0; [ "$rc" -eq 2 ] || echo "REFUSED by the ELIOT write fence  [FAIL_CLOSED]: the hook did not run cleanly (status $rc: 124 timeout, 127 missing interpreter or script, else a crash)" >&2; exit 2'

Files (in `_tools/write_fence/`): hook.py 254, policy.json 22, tests/run_suite.py 434, CHECKPOINT.md, REPORT.md. Nothing installed, no settings.json edited, `enforcement_hook/` untouched.

Follow-up done: auto-memory lane (`$HOME/.claude/projects/<D>/memory/`, D starting with the own-repo slug; new policy field `memory_projects_dir`); 127 tests added for own memory, other agents' memory, non-memory siblings, `..`, symlinks and Bash redirects.

Decisions I took (each reversible):
- An agent's own `CLAUDE.md` is writable by that agent (own repo lane); the brief's prohibition list does not name roots. Reading "only who writes it" the other way would make roots orchestrator-only.
- Orchestrator's hook privilege covers the whole `_tools/write_fence/` directory, not only hook.py and policy.json.
- Orchestrator's settings privilege is `.claude/settings*.json` at any depth under another agent's repo; CLAUDE.md likewise.
- A letter in another inbox must be a new `*.md` file directly in the mailbox (not a directory, not `.txt`).
- `/dev/null`, `/dev/stdout`, `/dev/stderr` are always writable.
- Unresolved Bash operations `exec` (not only `write`) refuse; unparsable Bash text refuses under rule UNRESOLVED.
- hook.py checks bash_scan.py against its pinned hash (policy.json) and refuses on mismatch; it loads it only for Bash calls.
- `--tmp-dir` flag (test override of `/tmp`), beside `--eliot-root`.
- Settings/hook/policy names are checked on both the literal and the resolved path.
- Memory lane is judged on the resolved path, after the settings/hook prohibition (a settings.json inside memory stays refused); a memory dir symlinked elsewhere is refused by target.
- Rule ids: FAIL_CLOSED, FENCE_FILES, OWN_ROOT, OUT_OF_LANE, MAILBOX_LETTER_ONLY, MAILBOX_HANDLED, BROADCAST_DELETE, UNRESOLVED (table in hook.py).
- When the script is missing, python3 itself exits 2 with its own message; the wrapper passes it through.

No contradiction found in the brief or in bash_scan.py.
