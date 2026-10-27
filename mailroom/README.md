# mailroom

An MCP server that gives claude.ai design sessions (or anything that speaks MCP) hands on one or more
factories' correspondence: list, read, send and file letters by the protocol in `mail/PROTOCOL.md`, and read
the vault and any folders listed as file roots. Nothing is ever edited, overwritten or deleted. Every letter is followed by a poke: one line typed
into the recipient's tmux session, or "POKE OWED" when it is not running.

## Settings

- **The server's own** (`mailroom.json`, beside `mailroom.py` or at `$MAILROOM_CONFIG`; never committed):
  `host`, `port`, `public_hosts` (the names a tunnel or proxy serves it under), `timezone` (else the first
  factory's `project.timezone`, else UTC), `tmux_bin`, and `projects`.
- **Each project:** `{"factory": "<path>/factory.toml"}`. The mailroom reads the correspondence and vault
  folders, `[mailroom] senders`, `poke_skip` and `vault_exclude` from it, and skips the poke for every agent
  with `poke = false`. This needs Python 3.11+. The explicit form of `mailroom.example.json` (`root`,
  `senders`, `poke`, `vault`, `vault_exclude`) still works, on any Python with `mcp`.
- **File roots (optional, per project):** `"file_roots": {"factory": "~/projects/toyworks/factory"}`, beside
  `factory` or in the explicit form. `files_list`, `files_read` and `files_search` (modelled on the vault
  tools) read those folders live and never write, move or delete. A call names the project and the root;
  no folder is served unless it is listed. Never served, even by exact path: the folders `.git/`, `.claude/`,
  `node_modules/` and `__pycache__/`, and `*.env`, `.env*`, `mailroom.env`, `mailroom.json`, `.denylist.local`,
  `*.bundle`, `*.pem`, `*.key`, `id_rsa*` and `id_ed25519*`. A refused path gets the same answer as a missing
  one. A path with `..` is refused outright. Links are followed, and anything that resolves outside its root,
  or onto a never-served name, is refused. Binary files are refused by `files_read` and skipped by
  `files_search`. A read returns at most 256 KB of text.
- **The secret** comes only from the environment: `MAILROOM_SECRET`, 24+ URL-safe characters, the first path
  segment of the URL (`/<secret>/mcp`). Keep it in `mailroom.env` (never committed).

## Install as a service

```
sed -e "s|@USER@|$USER|" -e "s|@DIR@|$PWD|" -e "s|@PYTHON@|<python with mcp>|" mailroom.service \
  | sudo tee /etc/systemd/system/mailroom.service
sudo systemctl daemon-reload && sudo systemctl enable --now mailroom
```

## Tests

`python3 -m unittest discover -s tests -p 'test_mailroom.py'` from the kit root (also in the kit's one test
command). The `mcp` package is replaced by a stand-in, so the tests need only the standard library.

## Not built yet

- **The poke carries the caller's text** into the recipient's terminal (a subject line typed by tmux). The
  fix is to type a fixed line naming only the letter's path. Noted, not built; the owner decides when.
