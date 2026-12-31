# The factory's MCP server

An MCP server that gives a claude.ai session (or anything that speaks MCP) the factory: its mail by the protocol in
`mail/PROTOCOL.md`, its vault and listed folders read-only, the figures the dashboard shows as small tools, and tools
for a design session to see a phase, its plan and what is open. **It only reads (v2.0.0):** no tool changes a file, files a
letter or answers a question; tests/test_v2_0_0_mcp_reads.py runs every one and proves it. A client shows it as
`<project> factory`, from `[project] name`. Until v18.7 it was the mailroom.

## Running it

`factory up` starts it in its own tmux session (`[mcp] tmux_session`, `<prefix>mcp`), `factory down` stops it,
`factory status` shows it and `factory verify` fails while it is down, naming the owner's fix. A factory runs one when
its factory.toml has an `[mcp]` table (`enabled`, true by default when the table is there). It serves that one factory,
named by `[mcp] name` (its slug unless set). An address already taken is said in one line and nothing starts on it.

## Settings (`[mcp]` in factory.toml)

`host` (127.0.0.1), `port` (8765, the mailroom's, so a connector keeps its address), `public_hosts` (the names a tunnel
or proxy serves it under), `vault_exclude`,
`file_roots` (name = folder, read by the files tools; none unless listed), `secret_file`, `python` (an interpreter with
the `mcp` package), `name` (the project's name in the server, the one the chats call it by; the factory's slug unless
set). docs/build/factory.toml.md has each.

**The secret** comes from the environment or the secret file (`<tools_dir>/mcp/secret.env`, never committed, never
served): `FACTORY_MCP_SECRET`, 24+ URL-safe characters, the first path segment of the URL (`/<secret>/mcp`).

**What it writes** (v20): no request path, and `<secret>` wherever the secret's value would be, so a path it has to
write is `/<secret>/mcp`; no setting turns the web server's access log back on. A reverse proxy or tunnel in front of
the server keeps its own access log, with each request's path and so the secret, which the kit cannot see.

**Old names, read for v18.7 with one line each at start:** the `[mailroom]` table, `MAILROOM_SECRET` (in the environment
or the secret file) and the old settings file `mailroom.json` (`MAILROOM_CONFIG`), with which the old service still runs
the server. Both tables at once is refused.

## The tools

- **Mail:** `list_projects`, `list_mailboxes`, `list_mail`, `read_letter`: the factory's own mailboxes and no other.
- **The vault and file roots, read-only:** `vault_list`, `vault_read`, `vault_search`, `files_list`, `files_read`,
  `files_search`. A list or search answers 20 at a time (`offset` pages, `count_only` gives the total alone).
- **The figures** (`figures_tools.py`), from `<tools_dir>/monitor/figures.json`, which the collector writes each poll:
  `status` (call it first), `usage`, `efficiency`, `agents`, `mail_flow`, `tasks`, `orders`, `runs`, `times`. At most
  50 rows and 4 KB an answer, cut with the filter that narrows it; counts, names and times only; when the monitor is
  down, the time of the last figures. And `series`: one figure by the hour, day or week over a named period, as
  columns, at most 400 points and 8 KB. From the board's record (v19.5, the monitor's `GET /api/work`): `orders` by
  status, agent and what holds them; `gaps` by level and holder; `phases` with their counts and gaps per requirement;
  `order_cost`, an order's own part and each subagent run's; `resolution`, what the vault settled that waits for a
  design session.
- **A design session** (`design_tools.py`): `goal`, `unplanned` (v19.3: the unplanned board), `plan`, `questions`.
  `questions` gives what is open and no letter waiting for the vault settles: the vault's question notes, the decisions to
  confirm and the gaps the owner has, 20 at a time and 4 KB at most.

The owner answers on his dashboard (the board page, "To answer") or with `factory board answer` (a
gap: `factory board gap answer`). The server reads
factory.toml again when it changes; one that no longer reads is refused until it does.

## The record

Each call is one line in `<tools_dir>/mcp/calls.jsonl`, the owner's: the tool and the time, and for a file tool its
root and path. Health shows it: up or down and since when, the last call, calls today by tool.

## Tests

`python3 -m unittest discover -s tests -p 'test_factory_mcp*.py'` from the kit root (also in the kit's one test
command). The `mcp` package is replaced by a stand-in, so the tests need only the standard library. Two
exceptions need the `mcp` package for the interpreter that runs them, and are skipped, by name, without it:
`tests/test_v20_mcp_log.py` starts the real server and sends it requests, and one test of
`tests/test_v2_0_0_mcp_reads.py` asks the real package for the server's name and tools. The version they are held
against is pinned: `mcp==2.3.0`. CI installs that version on one Python (3.12) and runs them there, red if one skips.
