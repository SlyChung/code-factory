# Write fence checkpoint (2026-09-28)

- hook.py, policy.json, tests/run_suite.py: written.
- tests/run_suite.py: ran green against the sandbox trees it builds (tempfile), driving the real hook.py as a process, and against copies of the fence run through the settings wrapper. 791 checks, 0 failed. Not run against the real ELIOT tree.
- Installed: not installed. No settings.json edited. `_tools/enforcement_hook/` untouched (bash_scan.py sha256 prefix 8a4e5eac8ec7b824 verified, and re-verified by hook.py on every Bash call).

## Settings `command` (replace {agent}; harness `timeout` for the hook: 10 seconds; inner timeout: 5 seconds)

    sh -c 'timeout 5 python3 ~/Projects/ELIOT/_tools/write_fence/hook.py --agent {agent}; rc=$?; [ "$rc" -eq 0 ] && exit 0; [ "$rc" -eq 2 ] || echo "REFUSED by the ELIOT write fence  [FAIL_CLOSED]: the hook did not run cleanly (status $rc: 124 timeout, 127 missing interpreter or script, else a crash)" >&2; exit 2'

Also in policy.json as `settings_command`. By design a fence that cannot start blocks reads too.
Note: a missing script makes python3 itself exit 2 with its own message; still blocked.

## Follow-up 2026-09-28: auto-memory lane
Added: any file below `$HOME/.claude/projects/<D>/memory/` where D starts with the agent's own repo slug (absolute repo path, `/` and `_` to `-`). Policy field `memory_projects_dir`. Suite re-run: 791 checks, 0 failed. Still nothing installed.
