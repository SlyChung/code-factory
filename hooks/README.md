# hooks

| Folder | What it does |
| --- | --- |
| `write_fence/` | PreToolUse hook: an agent writes only inside its lane; fails closed |
| `drain_inbox/` | Stop hook: an agent with unread mail can't end its turn |
| `usage_gate/` | stops new work at the weekly usage threshold (path still to find; see `seed.sh`) |
| `capcheck/` | pre-commit: word caps on pages, specs, session-start files and letters |
