# Fleet monitor collector

The real server behind `static/`. Python 3.11+ (it reads `factory.toml` with `tomllib`), standard library only. Binds `monitor.bind`, **127.0.0.1** unless you set another, serves GET only
(plus a disabled POST), writes nothing except its own Unix socket file, the history database (below; `--no-history`
turns it off; item 7 adds owed spans to it, mail health the open items per day) and, if given, `--series-file`.
It emits the contract directly (no `normalize()` shim).

    python3 collector/collector.py [--config FACTORY_TOML] [--port N] [--meter PATH] [--status-cmd CMD]
                                   [--socket PATH] [--series-file PATH] [--poll-interval 30] [--enable-handled]
                                   [--history-db PATH] [--history-retention-days 7] [--history-task-titles] [--no-history]
                                   [--correspondence DIR] [--awaiting-mailboxes LIST] [--no-awaiting]
                                   [--vault DIR] [--no-health] [--print-tmux-session]

Every factory-specific value comes from the factory's settings, `factory.toml` (`--config`, else `$FACTORY_TOML`, else
the one beside the kit; read with `hooks/factory_config.py`). A flag given on the command line overrides its setting.
The collector exits 1 with the reason when the settings cannot be read.

Open the login link the collector prints at start (see "Sign-in" below). The Host header must be `localhost:PORT` or
`127.0.0.1:PORT`, else 421.

| Option | Default |
|---|---|
| `--config` | `$FACTORY_TOML`, else `factory.toml` beside the kit |
| `--port` | `monitor.port` (8766); the bind address is `monitor.bind` (127.0.0.1) |
| `--meter` | `gate.meter_file` under `project.root` (the `threshold` file is read from the same directory unless `gate.threshold` is set) |
| `--status-cmd` | `monitor.status_cmd` (split with shlex, run without a shell, from `project.root`); none: no data stack |
| `--socket` | `monitor.socket` (`$XDG_RUNTIME_DIR/<slug>-monitor/mod.sock`; `~/.local/state` when the variable is unset) |
| `--series-file` | none (series kept in memory only) |
| `--poll-interval` | 30 s (SSE `usage` / `data_stack` / `sources` pushes, only when something changed) |
| `--enable-handled` | off |
| `--mail-dir` | `<correspondence>/<owner.mailbox>/` |
| `--history-db` | `monitor.history_db` (`$XDG_STATE_HOME/<slug>-monitor/history.sqlite3`; must be outside this repository) |
| `--history-retention-days` | 7 |
| `--history-task-titles` | off: no task or run title is written to disk |
| `--no-history` | history on (`GET /api/history` answers 503 when off) |
| `--correspondence` | `layout.correspondence` under `project.root` (letters awaiting a reply; header lines only) |
| `--awaiting-mailboxes` | every folder under `--correspondence` except the frozen folder (`layout.frozen`) and the broadcast mailbox (`layout.broadcast`) (comma-separated list; for tests) |
| `--no-awaiting` | letters awaiting a reply on (off: no `awaiting`, every `asks` false, no `sources.letters`, no owed spans) |
| `--vault` | `layout.vault` under `project.root` (mail health and the board: its decision notes, `vault.decisions`; the pages `vault.decision_log` and `vault.moved_paths` name, only when they are set; read-only) |
| `--no-health` | mail health on (off: `GET /api/health` answers 503; `--correspondence` is its letters root too, also with `--no-awaiting`) |
| `--no-board` | the board on (off: `GET /api/board` and `/api/roadmap` answer 503). It reads `--vault` and the run queue, `<layout.correspondence>/<layout.runs>/` |
| `--print-tmux-session` | print `monitor.tmux_session` and exit (for `tools/factory-monitor.sh`) |

Other settings: the cookie is `monitor.cookie_name` (`<slug>_monitor`); times are shown in `project.timezone` (UTC when
unset or without tz data); `monitor.recompute_at` and `monitor.working_day_files` drive mail health; the roster, its
kinds and old names are the `[agents.*]` tables (the millwright is left out); the owner is `owner.mailbox`.

## Endpoints

`GET /`, `/static/...`, `/api/snapshot`, `/api/mail/{id}` (full text of one letter), `/api/data-stack` (the document, or 503 with the source error),
`/api/history?from=ISO&to=ISO&bin=N` (below), `/api/health[?from=YYYY-MM-DD&to=YYYY-MM-DD]` (mail health, below), `/events` (SSE; `: ping` every 15 s). `POST /api/mail/{id}/handled` (v15.2) answers 403 when `monitor.handled` is off (it is on by default;
`--enable-handled` turns it on whatever the setting); on, `{"handled": true}` moves the owner's letter, and its package
folder if it has one, to his `handled/`, and answers the updated message: 404 for
an id that is no letter at his mailbox's root (a link, a dotfile, anything that escapes it), 409 `already handled` when
`handled/` holds it, 400 for `{"handled": false}` (a handled letter stays handled) or a bad body; a cross-origin
`Origin` gets 403. `GET /api/answers` (v2.0.0) lists what waits for the owner's answer: a question put to him, a gap raised to
him, an open question note, each with its choices, default and what it holds. `POST /api/answers` `{"kind": "question" |
"gap" | "vault", "id": "...", "answer": "..."}` writes one as `factory board answer` does, under the same switch and checks as a
mail reply; 409, with what stands, when it is settled already. Everything else is 404/405. No CORS headers.
A slow SSE client whose queue overflows is disconnected, so the page re-syncs from the snapshot.

## Sign-in

`/api/*` (except `POST /api/login`) and `/events` need a cookie. `GET /`, `GET /login` and `/static/*` do not (the page
itself shows a "Not signed in" notice when `/api/snapshot` answers 401). The Unix-socket ingest is not cookie-protected.

- At start the collector makes a random token with `secrets.token_urlsafe(32)` and prints exactly one line to its own
  **stdout**, flushed:

      open http://localhost:8765/login#EXAMPLE-NOT-A-REAL-TOKEN-0000000000000000

  (that value is a placeholder). That line is the only place the token exists: it is never written to a file, to stderr,
  to a log line or to a response body, and no command-line flag or environment variable sets or shows it (a command
  line is visible in `ps`).
- `GET /login` is a static page (`static/login.html` and `static/login.js`, no inline script, no external request). Its
  script reads `location.hash`, removes the fragment from the address bar with `history.replaceState`, POSTs
  `{"token": "..."}` to `POST /api/login` and, on success, does `location.replace('/')`. On failure it shows
  `Sign-in failed. Open the login link the collector printed.` The fragment is never sent to the server, so it is not in
  the request line or the log.
- `POST /api/login`: the Host check first (421); `Content-Length` is required (411 without; 400 if not a number) and at
  most 1 KB (413); the body must be a JSON object with a string `token` (400 otherwise); the comparison is
  `hmac.compare_digest` on UTF-8 bytes; a match answers `204` with
  `Set-Cookie: <cookie_name>=<token>; HttpOnly; SameSite=Strict; Path=/`, anything else `401 {"error":"unauthorized"}`
  with no cookie. A 204 plus the page's `location.replace('/')` is used rather than a redirect from the server, because
  the POST comes from `fetch`.
- A request to a protected route without the right cookie gets `401 {"error":"unauthorized"}` (a malformed `Cookie`
  header counts as no cookie). The `EventSource` sends the cookie by itself; a stream that fails is checked once with a
  snapshot request and, on 401, the page shows the notice and stops retrying.
- A restart makes a new token, so a cookie from an earlier run gets 401 until the new link is opened.
- `SameSite=Strict` does NOT separate this collector from other localhost ports: `localhost:8765` and any other
  `localhost:<port>` are the same site (cookies are keyed by host, not port), so the browser sends the cookie to ANY
  localhost service, and any such service can also overwrite a cookie of the same name. `SameSite` and `HttpOnly`
  only limit cross-site pages and page scripts; they give no protection against other local services. That is the same
  trust boundary as "any process running as the owner".
- A client that stalls while sending a request (mid-line, mid-headers or mid-body) is disconnected after 10 s
  (`REQUEST_TIMEOUT`). The `/events` stream is exempt: it only writes, and idle gaps there are normal.

### Starting the collector

Start it with `tools/start-collector.sh [collector options]`. The token is printed once to stdout, and "never written to
a file" holds only while stdout stays off disk. The script refuses to start (exit 1, reason on stderr, before Python
runs) unless stdout is a terminal, so a redirect to a file or a pipe is refused; it does not try to tell logged from
unlogged output. Otherwise it `exec`s `python3 collector/collector.py` with the arguments unchanged and sets no flags of
its own (never `--enable-handled`). The `FACTORY_COLLECTOR_PY` variable replaces the collector path and is for tests only.

Out of scope: `tmux pipe-pane` or terminal logging can still record the line; the script cannot see either, and
avoiding them stays the owner's. Terminal scrollback and the address bar are residual by design.

What this does NOT do: any process running as the owner can read the collector's stdout or its memory, and so can read the
token. The token keeps out anything that does not go looking, for example an agent running `curl localhost:8765`. It is
NOT isolation between processes of the same user, and it does not encrypt anything (plain HTTP on loopback).

## Sources

- **Usage source (stage 4):** while any live session has reported a `rate_limit` (seven_day), the newest report IS the
  usage reading (`used_pct` = its `pct`, `observed_at` = when it arrived, the week from its `resets_at`, else the meter's);
  otherwise the meter is. `usage.source` and `sources.usage.source` say which: `"rate_limits"` or `"meter"`; every
  `series_hourly` point carries its own `source` too. With no meter but a report that has a reset time, usage still works
  (`sources.usage.note` gives the meter's error). Reset times within an hour of each other are the same week (the two
  sources may differ by seconds), so switching source does not clear the series. Every new reading is also written to the
  history database (`usage_samples`, at most one a minute per source); at start the hourly series is restored from it for
  the current week, so it survives a restart (`--series-file` still works, as before, when there is no history).
- **Usage**: `--meter` is re-read on every snapshot and poll. Validation is `usage_gate.parse_meter`'s
  (finite numbers, not bool or string, 0..100, positive times). `reset_at` = `resets_at` rendered in
  `project.timezone` (zoneinfo; with no tz data UTC is used and `sources.usage.note` says so);
  `week_start` = `reset_at` minus 7 days as an instant; nothing about the weekday or hour is assumed.
  `target_pct` = `gate.threshold` when set, else the number in `threshold` (re-read; default 87 when missing or
  outside 1..100).
  `series_hourly`: one sample per hour, stamped with the reading's own `observed_at`, plus the first successful read;
  cleared when `resets_at` changes. `burn_pct_per_h_3h`: least-squares slope of the samples in the last 3 h
  (relative to now), `null` below 2 samples. Meter missing or malformed: `usage` is `null` and `sources.usage` says why.
- **Data stack**: stdout JSON of `--status-cmd`, 20 s timeout, run at most once per 30 s (failures are cached for the
  same window), passed through with no key added, removed or reordered. Failure: `data_stack: null`,
  `sources.data_stack = {"ok": false, "error": "..."}` (exit status, timeout, not valid JSON; never the command's output).
  No UI for it.
- **Mail** (read-only): `--mail-dir/*.md` (not recursive) are `handled: false`; `--mail-dir/handled/*.md` are
  `handled: true`. Nothing else under correspondence is read (no other mailbox, README, dotfile, subdirectory or
  symlink, including a symlinked `handled/`); names must match `[A-Za-z0-9._-]+\.md` and the file must be a regular
  file. A file is read up to 256 KB (then `\n\n[truncated]`); unreadable files are skipped silently. Fields: `id` =
  filename stem; `from` / `from_name` = the `**From:**` line (markdown stripped, 64 chars); `subject` = `**Subject:**`
  (200 chars; `(no subject)` when absent); `received_at` = the `**Date:**` line's own time when it carries one
  (`2026-11-12 22:25 -05:00`; without a zone, `project.timezone`'s), shown in `project.timezone` (v16.8); for a date
  alone, that day plus the time of day of the file's mtime; the mtime alone when Date is missing or invalid; `handled_at` = the mtime
  for handled files, else `null`; `tag` = the first words of `**Asking for:**` up to 40 chars, else `""`;
  `from_kind` from the roster when the sender's first word is a roster name, else `null`; `from_model` is always `null`
  (nothing in a letter says it). Headers are looked for in the first 15 lines only. **Snapshot size: every unhandled
  letter plus the newest 100 handled (by mtime).** Both directories are scanned every 5 s with `os.scandir`
  (name, size, mtime_ns); only new or changed files are re-read, and one SSE `mail` event goes out per new or changed
  visible message. **Bodies in the snapshot and in `mail` events are truncated to 8 KB** (UTF-8 bytes, cut on a line
  boundary where there is one, never inside a character, `\n\n[truncated: full text on demand]` appended) with
  `body_truncated: true`; shorter bodies are unchanged with `body_truncated: false`. The snapshot also carries at most
  the **newest 200 unhandled** letters. `sources.mail` reports the true counts and `capped` (true when any letter is
  left out of the snapshot by the 200 / 100 caps). `GET /api/mail/{id}` returns the FULL message (body up to the 256 KB
  read cap, `body_truncated: false`): the id must match `[A-Za-z0-9._-]+` and be exactly an id in the **visible
  set** (the letters the snapshot lists), else 404: a letter outside the newest 200 unhandled / newest 100 handled answers
  404 (and the disabled `POST .../handled` treats it as unknown). **Cache bound: full bodies are held only for the visible
  set (at most 200 + 100); every other letter is kept as metadata only (id, `(handled, name)`, size, mtime, sort time),
  enough to detect change and to keep the `sources.mail` counts exact. Worst case 300 x 256 KB held, plus a transient of at
  most about twice the visible cap while a single scan reads a large burst of new files.** A letter that leaves the visible
  set (pushed out by newer ones, or vanished) drops its body; one that re-enters it (e.g. after a deletion) is read again
  from its own `(handled, name)` by the same `O_NOFOLLOW`, 256 KB-capped read, with no `mail` event (events are for new or
  changed letters only). The GET itself opens no file and builds no path from the URL. A letter moved into `handled/` is the same id with `handled: true`, one event;
  a vanished file just drops out of the next snapshot (no event). The initial load sends no events.
  **Privacy: no body, subject or sender is ever logged (stderr shows only counts or exception type names); the
  collector writes nothing under correspondence.** `sources.mail` = `{"ok": true, "unhandled": n, "handled": n}` (all
  handled files counted, not only the visible ones) or `{"ok": false, "error": "no mail directory"}`.
- **Agents**: the mod's events, below. No mod, `agents` is the seeded roster, all `offline`, and `sources.agents` is
  `{"ok": false, "error": "no mod connected"}` (plus `dropped` when above 0).
- **Letters awaiting a reply** (item 7;
  `collector/letters_source.py`, read-only): every poll interval (30 s) the collector lists every mailbox folder directly
  under `--correspondence` except `_frozen/`, `everybody/`, dot folders and symlinks, and its `handled/` folder, and reads
  the **header lines only** of each letter (a `*.md` file, or a letter folder's `README.md`): at most the first 40 lines,
  at most 8 KB, stopping at the first line that is neither blank nor `**Label:** value`. Reads are 256 bytes at a time,
  so at most 256 bytes past the header block are ever in memory, and they are dropped unparsed. Symlinked letters are
  not followed. Only new or changed files (size, mtime) are read again. Of the headers only `From`, `Asking for`,
  `Decision needed`, `Status`, `In reply to` and `Supersedes` are looked at, and what is kept is the sender's name,
  whether the letter asks, and the base names it replies to or supersedes; never a subject, an ask, a body or a value.
  The owed and answered rules are §3-5 of the spec (a `Status:` without "no reply owed" counts as an ask; a letter
  supersedes only an earlier-or-same-time one). Results:
  - `agent.awaiting` (roster agents only, never subagents): `[{"to", "count", "since", "oldest_id"}]`, the owner first,
    then oldest; absent when nothing is owed. `since` is the oldest owed letter's mtime as first seen (an edit does not
    reset it); `oldest_id` is the Mail id (file name without `.md`) of the oldest owed letter in `<owner>/`, else `null`.
    An `agent` event goes out only for an agent whose list changed. v16.8 (K2): with the read hook's record of first
    reads (`<tools_dir>/watch/reads.jsonl`, read only), each row and edge also carries `unread` and `read` (counts) and
    `unread_since` and `read_since` (the oldest of each, or `null`): a letter is read when the agent whose mailbox holds
    it (the millwright's is `issues`) has opened it. The page words an edge "unread 3h 00m · read, not answered 2h 00m".
  - `message.asks` (every Mail message): `true` when the letter is owed a reply and not handled. A message whose `asks`
    changes is sent again as a `mail` event.
  - `sources.letters`: `{"ok": true, "mailboxes": n, "letters": n, "skipped": n}` (watched mailboxes; letters in them,
    handled included; letters that could not be read) or `{"ok": false, "error": "no correspondence directory"}`. A failed
    scan clears every `awaiting`.
  - Owed spans in the history store (below).
  **Privacy: no letter name, path, subject, ask, header value or body is ever logged, sent or stored**; stderr shows
  `letters scan failed: <exception type>` only, and the startup line shows counts (`letters 7 mailboxes, 41 letters`).
  `--awaiting-mailboxes` limits which mailboxes are judged as owed; the others are still read for the reply rule.

- **Mail health** (the Health screen;
  `collector/health_source.py`, read-only). What is read:
  - the **names and sizes** of the `*.md` files directly in every folder under `--correspondence` (`_frozen/` and
    `everybody/` included) and in its `handled/` folder. A letter is a file named `YYYY-MM-DD-<sender>-<slug>.md`; other
    `.md` files are counted in `skipped`; folders inside a mailbox (report bundles), symlinks and dot files are left
    out. Words are bytes ÷ 6.3, so no letter is opened for them;
  - for every letter, the `**Asking for:**` line, through item 7's header reader (header block only, at most 40 lines /
    8 KB, never the body), which item 7 already reads. For a letter in `<owner>/` it is classified at once (hands: run,
    install, sudo, chattr, edit, create, restart, cron, config; decision: choice, decide, approve, ruling, answer,
    which, whether, yes; none: no line; else awareness) and only the kind is kept. For any letter, whether it is `a work
    package` or `an inspection` and whether its sender may send it (a work package the orchestrator only, an inspection
    the orchestrator or the owner: v10's protocol; the owner, 2026-10-30): a day's `stems` and `badStem`, counts only.
    Unchanged letters are not read again;
  - `--vault`'s decision notes, `vault.decisions` (`Decisions/`, v11), and, only when the settings name it, the page
    `vault.decision_log` names (a factory part-way through moving its vault; the same upgrade once): only lines with
    `factory:`, in the grammar `factory: <short> | <full name> | kind: mail | baseline | not mail (<reason>) | moves:
    <ids> | status: proposed | in force`, dated by a `YYYY-MM-DD` before `factory:` on the line, else by the last dated
    heading above. `factory apply kit vN` sends the vault each new release's line. The page `vault.moved_paths` names,
    only when set (lines `old → new` or table rows `| old | new |`; a pair counts when the new name is a roster agent or
    the owner); an agent's old names are otherwise its `aliases` in `factory.toml`. No page is read at a default path.
  - **v15.3: the record of installs,** `<tools_dir>/fleet/installs.jsonl`, which `factory apply kit` appends once a
    read-back passes (never through a link; a line that is not one is skipped and counted). When it exists, each
    install is an upgrade on its day, labelled with the release installed, with `carried`: the releases its walk applied
    before it, each with its line from the kit checkout's `CHANGELOG.md`. A note naming an installed release gives it
    its name, kind and moves; one naming a carried release gives nothing a tick; one for a release before the record is
    drawn as before; any other names a release never installed, and is listed in `notInstalled` (`{short, d}`) and
    drawn nowhere. With no record, the notes alone, as before. Health, the Roadmap, the timeline, Efficiency's
    per-release figures and the base measures all read it this one way.
  - A day also counts `task`: the letter files whose name carries a task's or goal's ID (`hooks/mailnames.py`), the v10
    convention. "Work released by the orchestrator" is gone (v11): under v10 only the orchestrator sends work orders.

  The sender is the longest known name (roster, the owner, old names, mailbox names) the part after the date starts with,
  else the text up to the next `-`; old names are mapped. A name that is neither on the roster nor the owner is a design
  session. A distinct letter is one (date, sender, slug). Groups: vault, orchestrator, inspector, rooms (the `room` agents),
  daemons (every other agent), design, the owner's mailbox; the frozen and broadcast folders count in every total
  but have no routing column. A working day is a complete day with at least `monitor.working_day_files` (20) letter files; today never is.
  **Refresh:** the mail figures are recomputed at start and nightly at 03:00 local time (`recomputed_at`); the open items
  at the top of `<owner>/` (one folder listing) on every poll, recorded per day in the history store (`mail_open`; the
  last reading of a day is its end-of-day count; days before the first reading read `null`).

  `GET /api/health` (cookie required; 503 when off or before the first compute; 400 on a bad range): `{groups, days,
  wos, upgrades, recomputed_at, now, sources: {mail}}`. A day: `d` (YYYY-MM-DD), `dow`, `wd`, `frz`, `today`, `files`,
  `dist`, `words` (over distinct letters), `med`, `wl` (the day's word counts, sorted, so a window's median is exact),
  `over`, `ack`, `toA`, `ask` [hands, decision, awareness, none], `wA`, `wo`, `woTD`, `woOrch`, `snd[7]`, `mx[49]` (sender
  group × mailbox group), `ds` {session: [from it, to it]} (a key is served only when it is a mailbox name under the correspondence root; letters from any other sender fragment of a file name are counted under the single fixed key `unknown sender`, which holds a space and so cannot be a mailbox name, and the fragment itself is never served), `open`, `oldest`. `wos`: `{n, a, b, l}` per work order
  number. `upgrades`: `{d, short, name, kind (mail | baseline | other), status ("proposed" or ""), moves, note?,
  carried?, source?, backfilled?, downgrade?}`; `notInstalled`: `[{short, d}]` (v15.3).
  `sources.mail`: counts and `ok` / `missing` only. **Privacy: no slug, subject, ask line, body, Decision Log text or path
  is ever served, logged or stored**; stderr shows `mail health failed: <exception type>` only, and the startup line
  shows counts (`health 2,617 letter files, 7 upgrades, 4 old names`).

  `python3 collector/health_source.py CORRESPONDENCE --vault VAULT [--without NAME]` prints the same document once (counts
  only; `--without graph` leaves out graph's letters, both ways), and `node tools/health_report.js FILE...` prints the table from it, for the with/without graph check.

## Routes (v15.4: `GET /api/routes`)

`GET /api/routes?period=<id>` (cookie required; 503 with mail health off; 400 for a period not listed; the default is
`current`): who writes to whom under one factory release, for the Routes panel on the Mail screen
(`collector/routes_source.py`).

- **What is read:** the names and modification times of the letter files under the correspondence root, as Health
  reads them, outstanding and `handled/` together, and each retired mailbox in the frozen folder. The run queue
  (`layout.runs`) is not mail and is left out; a folder inside a mailbox is never entered, so a package counts once, by
  its cover letter. No letter is opened.
- **Rows and columns:** the sender is the stem in the file name, old stems through the agents' `aliases`; an agent on
  the roster, the owner or a retired agent is its own row, any other sender is a design session, one `design` row. The
  column is the mailbox the letter is filed in. A letter's time is its file's, held to the day its name gives.
- **Periods:** one per release installed, from the record of installs, or before it from the vault's `factory:` lines
  (Health's upgrades); `current` runs from the last install to now, and the last install's release names it too. The
  same release installed twice is `<release>@<day>` the second time.
- **The document:** `{period, release, start, end, hours, working_days, total, working_total, partial,
  per_working_day, owner_share, busiest: {from, to, n}, senders, mailboxes, cells: [{from, to, n, wd, per_day}],
  periods: [{id, release, start, end, hours, working_days, total}], working_day_min, owner}`. A working day is a whole
  day inside the period with at least `monitor.working_day_files` letter files in the factory (Health's rule, default
  20); `per_day` and `per_working_day` count the letters of those days only, and are `null` when the period has none
  (`partial`), so the page shows raw counts and the hours instead. Counts, stems and mailbox names only: never a slug,
  a subject, a body or a path. The letters are listed again at most once a minute.

## History (stage 3: `--history-db`, `GET /api/history`)

`collector/history_store.py`, SQLite from the standard library. It is fed every fleet event the page gets (the `agent`,
`tool_call` and `agent_removed` broadcasts) plus a check every 15 s that turns a silent working agent stale (and back),
as the page does. **Metadata only:**

| table | what |
|---|---|
| `agents` | id, kind, parent, name, model |
| `segments` | agent, display state (`working`, `waiting`, `idle`, `stale`, `offline`), from, to |
| `calls` | per minute and agent: how many tool calls (the tool's NAME is kept only in `ledger_tools`) |
| `usage` | per minute and agent: weighted tokens = each kind × its weight (v15: input 1, output 5, cache read 0.1, cache write 1.25; a v1.3 session's input includes its cache, weighed as input) × model weight (Opus, Fable 5; Sonnet 3; Haiku 1) |
| `runs` | per subagent run: row id, parent, name, start, end, calls, weighted tokens, outcome (`live`, `done`; `unknown` when the collector stopped mid-run) |
| `tasks`, `runs.title` | task titles (and done/total) **only with `--history-task-titles`** (off by default) |
| `owed` | item 7: agent, recipient mailbox, since, until (null while open) for each period an agent is owed a letter reply |
| `mail_open` | mail health: per local day, the open items at the top of `<owner>/` and the oldest one's age in days (not pruned: two numbers a day) |
| `ledger` | v15 (K8): per minute, agent, subagent type, model, activity and task ID: each kind of token **unweighted** (input, output, cache read, cache write), tool calls and session starts. Never pruned by the history's retention (`monitor.ledger_retention_days`, default 0: kept) |
| `ledger_tools` | v15: per minute, agent and subagent type, tool calls by tool NAME |

**Base measures (v15, K8).** `base_days` holds a daily count of everything the records hold (`base_measures.py`:
tasks and goals by state and their changes, goals reviewed and accomplished; requirements at each day's end and as
changes that day (written, tests accepted, pending, passing, failing, owner run, replaced, proven), from the vault's
history of the board and the conformance notes as each stood; letters by stem, sender and recipient, corrections, words
in total and by sender (from each letter's size, as Health: none is opened), the digest; inspections asked, tests
accepted and rejected, done accepted and not, merges rerun (one per commit the inspector first read rows at, other than an
accepted one: approximate, since a ruling on a task also writes rows at a commit); work orders issued, their tests and
code stages released, reported done (the room's first letter about the task back after its code stage); run requests
filed, run, failed and denied and the seconds they waited; commits and reverts per crew repository; session starts per
agent; the kit's release in force and its days on it (the `factory:` lines, not proposed); the meter's readings and its
share at the day's end; and the store's own size),
one row per day per measure, never pruned. The first pass fills back as far as the records reach, each of those days
marked `backfilled`; the ledger's first start copies the history's usage it still holds, marked `weighted_only`.
`GET /api/ledger?from=&to=` and `GET /api/base?from=&to=` (days, inclusive) serve them, and each pass writes the day's
`ledger-<day>.csv` and `base-<day>.csv` to `<tools_dir>/monitor/export/`, where a design session reads them through the
MCP server's file tools. Health shows the history's size, its growth in the last week and the ledger's rows.

**A part that keeps failing (v15.1).** The board thread polls the board and the Efficiency source apart; each failure
is logged under its own name, by type only (`board failed: <type>`, `efficiency failed: <type>`), and one never stops
the other. `GET /api/health` carries `failing`, `[{source, since, error}]` (the first failure's time, the type only),
read when Health is served; the screen shows it first, and a part that answers again leaves the list.

**The `issues` mailbox (v16.8).** `GET /api/health` carries `issues`, `{count, oldest_days}`: the letters waiting at
the top of `issues/` (handled/ and a README left out), each aged by its name's date in `project.timezone`, read when
Health is served. Names only, never a letter. The screen shows one line, amber from 2 days and red from 5.
It also carries `stuck`, `[{agent, letter, pokes, since}]` oldest first: the letters `factory watch` marked stuck after
its pokes (`<tools_dir>/watch/pokes.jsonl`, read only) that still wait at the top of their agent's mailbox (the
millwright's is `issues`); the screen shows each in red.

**The ledger's attribution (approximate, and the screen says so).** A session's tokens go to the activity of its last
tool call before them (the mod sends tokens after each request, protocol v1.4); before its first call they are
`startup`, and a subagent's before its first call `other`. A turn's `orientation` is held until the turn ends (the
agent goes idle, offline or away) and then goes to the turn's first edit (`code` or `tests`) if it made one. A session
start is counted only on a hello the mod marks `start` (protocol v1.4: the hello it owes for the session's real start,
until the collector takes one). A session the collector only re-learns (its own restart, or the 409 `need hello`
resend) is no start: its totals and its last call's activity stand, its tokens are never counted twice (after a
collector restart the first figure is a baseline), and those before its next call are `other`, not `startup`. Weights are
applied when a figure is computed, never stored.

No prompt, argument, result, answer, path or mail is written; a tool's NAME only in `ledger_tools`. The file is created **mode 0600** in a directory
created 0700 (a group/other-accessible directory, a symlink or a non-file in its place, or a path inside this repository
is refused; an existing looser file is tightened); SQLite's journal is created under a 0077 umask. Writes are buffered
and flushed in one transaction every 15 s (and before every read). Rows older than `monitor.history_retention_days` (or
`--history-retention-days`; v15's default 0 keeps everything) are deleted hourly. After a restart, segments and runs the last run left open are closed at its last flush (nothing
is invented for the gap). Several sessions of one agent share its `tokens` figure (the primary session's), so its
weighted tokens are an approximation when sessions run in parallel.

`GET /api/history?from=ISO&to=ISO&bin=N` (cookie required; `bin` 1, 5, 15 or 60; at most 10 days and 2400 bins; else
400): the document. The window ends on the whole minute at or after `to` and holds the bins the span needs
(1 h at 1 min is 60, 6 h at 5 min 72, 24 h at 15 min 96, 7 d at 60 min 168), counted back from there; `from`, `to`,
`bins` say exactly which. `agents` (roster order; `calls`, `flags`, `segments`, plus `weighted_tokens`), `specialists`
(runs grouped by parent + name; `runs`, `calls`, `flags`, `run_list`, `weighted_tokens`), and two extensions: `live`
(each live subagent row: `id`, `parent`, `name`, `since`, and its `calls` / `flags` / `segments` from its spawn only, for
Lanes) and `week` (`start`, `reset_at`, `target_pct` from the meter, or `null`). `flags` per bin: `wait` > `stale` >
`off` > `""`. A span of whole bins (1 h, 6 h, 24 h, 7 d ending now) ends on the minute at or after `to`; any other span
starts on the minute at or before `from`, so a bin boundary is the reset itself and the last bin may reach past `to`.
This week (v14.2) asks `week_start` to `reset_at`, whole bins, so its window ends at the reset; a segment still open ends
at now, so the bins after now carry no flag. `retention_days` (extension) lets the page disable stepping to a window the history no longer covers.

**Owed spans (item 7):** each letters scan opens a span for an (agent, mailbox) pair that became owed
(at its oldest owed letter's time, never before the end of that pair's previous span) and closes the span of a pair that
is no longer owed. After a restart, a span the last run left open stays open while its letters are still owed, and is
closed at the last run's last flush if they were answered meanwhile. `/api/history` returns the spans that overlap the
window as `owed: [{"agent", "to", "since", "until"}]` (`until` null while open). Deleted with the other rows after the
retention period.

**Weekly usage in `/api/history` (stage 4):** `usage` = `{points, burn_pts, burn_pct_per_h_3h, used_pts}`. `points`: the
readings in the window at most one per 5 minutes, each `{t, used_pct, source}` (`meter`, `rate_limits`); where a weekly
reset falls inside the window two points are written at the reset, the old week's last value and `0` with source
`reset`. `burn_pts`: per bin, the sum of the rises between consecutive readings that end in it (a reset is a
drop, not a burn; the reading before the window anchors the first bin). `used_pts`: their sum. `burn_pct_per_h_3h`: the
slope of the current week's readings in the last 3 h. Each `agents[]` and `specialists[]` row has `usage_pts` = `used_pts`
× its weighted tokens / all rows' weighted tokens (a room's own row covers the room only; its specialist types report
their own); with no token figure in the span the share is by tool calls instead and `share_basis` is `"calls"` (else
`"tokens"`).

## Ingest wire protocol v1.3

HTTP/1.1 over the Unix socket (directory mode 0700, socket 0600; a dead collector's socket file is replaced, a live
one or a non-socket file is refused). The collector only ever writes a status code with a fixed text.

`POST /v1/events`, `Content-Type: application/x-ndjson` (not enforced), `Content-Length` required, body at most 64 KB
and 200 lines, each line at most 4096 bytes, UTF-8 JSON objects.

| Status | Meaning |
|---|---|
| 204 | accepted; lines that failed validation were dropped and counted in `sources.agents.dropped` |
| 400 | no line was a JSON object with `v` 1, empty body, invalid Content-Length, or a `hello` for a name outside the roster |
| 404 / 405 | other path / other method (405 carries `Allow: POST`) |
| 409 `need hello` | a line names a session the collector does not know (never said hello, said bye, or timed out); the batch stops there |
| 411 | no Content-Length (or chunked) |
| 413 | body over 64 KB or over 200 lines |

Every line: `"v": 1`, `"event"`, `"session"` (`[A-Za-z0-9_-]{1,64}`). Keys outside this table are discarded; text has
control characters removed and is truncated to the cap.

| event | other fields |
|---|---|
| `hello` | `agent` (roster name), optional `model` (32) |
| `state` | `state`: working, idle, waiting; optional `loop` (v21.5, with waiting for a subagent's prompt): the main loop's own state |
| `tool` | `tool` (name only, 64); optional `subagent` (id, 64) routes it to that subagent's row; optional `call` (v1.3, int 1..2^31-1: the mod's own number for this call) and `resume` (v1.3, only `true`, needs `call`) |
| `tool_done` | (v1.3) `call`; optional `subagent`. Ends that call; an unknown call is ignored (not counted as dropped) |
| `task` | `title` (80), `done`, `total` (ints, done <= total); optional `subagent` |
| `context` | `context_pct` (int 0..100), optional `tokens` `{input, output}` (session totals); optional `subagent`. v1.3: optional `context_tokens` (int 0..10^8, the live window's input tokens), `context_limit` (int 1..10^8) with `context_limit_kind` (`compaction` or `window`, required together); `context_pct` may then be absent (tokens not known yet), but a line needs at least one of `context_pct` and `context_limit` |
| `subagent_start` | `subagent` (id, 64), `name` (label, 40), optional `task` (the subagent's description, 80; an unusable one is discarded and the row kept, shown as `{title, done: 0, total: 0}`) |
| `subagent_stop` | `subagent` |
| `ping` | none: updates only the session's `last_seen`, never the agent's `last_update` |
| `rate_limit` | (v1.3, stage 4) `window` (only `seven_day`), `pct` (number 0..100, kept to one decimal), optional `resets_at` (ISO with offset): the account's weekly usage as the engine reports it |
| `bye` | none |

`tool` (v17.9): optional `did` (only `true`): the call wrote a file outside `handled/`, sent a letter or committed. The
history keeps each wake-up (a main session's turn from idle to idle) in `turns` (the agent, two times, whether any call
did something, its calls, its weighted tokens); `/api/efficiency` gives each agent's and the fleet's `wakeups` {wakeups,
nothing, cost, share} (no cost on an undercounted row), each release's `nothing_share`, and `task_line` (weighted
tokens per task done, by day, with the releases' days); the daily export adds `wakeups-<day>.csv`.

Any event (v17.8): optional `dropped` (int 1..2^31-1), the plugin's count of the session's lines it could not send; a
bad count is discarded and the line kept. The agent carries its session's count as `dropped`; `/api/health` lists each
as `meter_dropped` `[{agent, n}]`, and each session whose usage stopped arriving while its tool calls went on (an hour
of calls with no token change, the first at least 10 minutes old) as `not_counted` `[{agent, sub, calls, last_usage}]`
(`last_usage` YYYY-MM-DDTHH:MM in the project's time zone, or null). `/api/efficiency` marks an agent's row, a "By
release" row and its agents with `undercounted`: the share of calls in a clock hour of that agent's (or subagent
type's) with no tokens, null for none. Nothing is backfilled.

Roster (the collector alone decides kind, parent, order): the `[agents.*]` tables in table order, the millwright left
out; types vault, orchestrator and inspector are `core`, else the agent's `kind` (default: its type: `room`; a
specialist sets `daemon` or `memory`). A `hello` for a name off the roster is refused (400) and gets no row.
`snapshot.factory` = `{name, title, owner: {name, mailbox}, roster: [{name, kind}], outside: [{name, kind, mailbox}],
mailboxes: {mailbox: name}, waiting_stale_days}`, for the page's labels and order. v16.1: `outside` names the agents
kept out of the roster's sections (the millwright) with their mailbox, and `mailboxes` every mailbox that is not its
agent's name (the millwright's, `issues`), so the waiting graph draws them as an agent, not a design session;
`waiting_stale_days` is `monitor.waiting_stale_days`. Subagents: `kind: subagent`, `parent` = the agent,
`id` = `<agent>/<name>` (`~2` suffix on a clash), at most 32 per agent, model inherited from the parent.
A session is dead on `bye` or when no accepted line (ping included) arrived for 300 s (`SESSION_TIMEOUT`, swept every
15 s); its subagents are removed with `agent_removed`; an agent with no live session is `offline`. Parallel sessions of
one agent merge: working, then waiting, then idle. `state_since` moves on a merged-state change, `last_update` on every
accepted non-ping line; history (segments, tool calls) keeps 15 minutes. **Subagents (v1.2):** a `tool`, `task` or `context` line with `subagent` belongs to that row and never to the
parent: it fills the row's `tool`, `task`, `context_pct` and `tokens`, adds a tick to the row's Lanes history and sends a
`tool_call` for the row's id. A tag the session never started, or removed, is dropped and counted; a tag that is present
but unusable drops the line. Every row's `parent` is the top-level agent (a nested subagent is flat). The row's model is
its parent's (the wire carries no subagent model). The parent's `tokens` never include a subagent's. A parent whose own
state is `idle` but which has live subagents reads `working` with tool `Agent` (`Agent ×N` for N > 1): derived, not a new
state, and it is in the parent's history too. A subagent leaves on `subagent_stop`, on its session ending, or when it has
had no start/tagged event of its own for `SESSION_TIMEOUT` (swept with the sessions; pings and the parent's activity do not
count). The page's 8 s linger is unchanged. Only `subagent_start.task` may carry a description; `prompt`,
`description` and arguments have no field and are discarded.

**Roster seeding:** at start every roster agent exists as `offline` (a segment from the start time, no session), so an
agent that never says hello shows "no heartbeat" instead of missing; `snapshot.agents` is therefore never empty (the
`sources.agents` status still reads `no mod connected` until a session exists). A hello takes the row over; a bye or a
timeout puts it back to `offline`.

**Tool calls in flight (v1.3):** a `tool` with `call` registers the call as running on its row (the session's, or the
tagged subagent's) from that moment; `tool_done` removes it. The row's agent object carries `tool_running`: the OLDEST
call in flight as `{"tool", "since", "calls"}` (`calls` = how many are in flight), or `null`. A `tool` with `resume: true`
is a call the mod re-sent after a refused send (e.g. the collector restarted mid-call): it is registered as running
(`since` = when the collector learnt of it) but adds no Lanes tick and no `tool_call` event, so it is not counted twice.
A `state: idle` line clears the session's calls (the loop's turn ended). At most 32 calls per row (oldest forgotten).
`tool_done` is activity: it moves `last_update`. **Timeout:** a session (or subagent) with a call in flight is dead
only after `RUNNING_TIMEOUT` (1800 s) without an accepted line, not `SESSION_TIMEOUT` (300 s): one long tool sends
nothing until it ends, and the mod's pings may not be able to leave meanwhile. A `tool` without `call` (v1.2) works as
before and is never "running".

A live subagent's `last_update` follows its
parent's activity (throttled to one event per 10 s) so the page does not mark it stale. SSE: `agent`, `tool_call`,
`agent_removed` as for any agent.

## Extensions to the snapshot contract

- `usage.observed_at` (ISO): the meter reading's own time, so the page shows `read 3m 12s ago` and never an estimate.
- `usage.read_by` (v21.6): `check` when the usage check brought that reading, `turn` when an agent's turn did; absent
  with no reading. The page says `read 3m 12s ago by a check`.
- Health's `usage_check` (v21.6): `{since, text}` while the last usage check got no answer, a red item; `null` once
  one does. `pace.read` says when the week's reading was taken and what brought it.
- Each usage check is a row of the token ledger under the agent name `usage-check`, so Efficiency and the day's
  export count it.
- `snapshot.data_stack` (and SSE `data_stack`, `GET /api/data-stack`): the status command's JSON document, for a future panel.
- `snapshot.sources` (and SSE `sources`): per source `{ok, error?}`, so the page can say why `usage` is `null` or `agents` is empty.
- `message.body_truncated` (boolean) with `body_md` cut to 8 KB in snapshots and `mail` events; the page fetches
  `GET /api/mail/{id}` once when a truncated message is shown (muted `Loading full text…` / `Full text unavailable`).
- Request logging: stderr gets `METHOD STATUS` only (for example `GET 200`), never a path, query, id, header or body.
- `agent.tokens` `{input, output}` (optional): session token totals from the mod.
- `agent.context_tokens`, `agent.context_limit` and `agent.context_limit_kind` (v1.3 extension: `compaction`
  = the session's compaction window, `window` = the model's context window because no compaction window was reported),
  each `null` when unknown. They come from the mod, not from collector config: `context_limit` is per agent (400 000 for
  most, 500 000 for some agents in the fleet's own settings). A context line without `context_pct` reads as unknown (not the
  last value). An agent keeps its last reported limit after its session ends, so an offline agent still shows
  `— / 500k`; its tokens are `null`. A subagent row has its own tokens and its parent session's limit.
- `agent.tool_running` (v1.3): `{"tool", "since", "calls"}` or `null`, see "Tool calls in flight". The page keeps a
  `working` agent that has been silent for more than 60 s as working (not stale) while this is set, and shows its age
  as `running <tool> <age>` (time since the oldest call in flight began). With no call in flight the stale rule is
  unchanged: `working` and silent for more than 60 s.
- `usage` may be `null` (SSE `usage` with `null` data likewise); a task with `total` 0 means "no count" (no fraction shown).
- Item 7: `agent.awaiting`, `message.asks`, `sources.letters` and `/api/history` `owed`, see
  "Letters awaiting a reply" and "Owed spans". There is no new SSE event.
- Mail health: `GET /api/health`, see "Mail health". No SSE event: the page reads it when the Health screen opens and
  every 10 minutes while it is shown.
- The board (v11): `GET /api/board` and `GET /api/roadmap`, see "The board". v16.6: SSE `board` `{snapshot}` when a
  build changes what the two documents say (once per change), so both screens read the same build.
- A lane's line (v16.6, K2): each agent in the snapshot and in its `agent` events carries `on`: `{task, wo, stage,
  activity, activity_since, activity_last, letter: {slug, sender}, run: {number}, idle_since}` (each null when it does
  not apply), rebuilt after each board build (`collector/lane_line.py`), an `agent` event sent for each agent whose line
  changed. Most specific first: a room's, the orchestrator's or the vault's active task at now (the Efficiency
  source's spans, `efficiency_records.task_at`), the inspector's the task of its newest conformance note on a task not
  done; the task's newest order (its last `orders:` entry); the stage, `tests` or `code`, from the newest work package
  about the task in the agent's mailbox (the board holds no stage). With no task, the oldest letter still in its
  mailbox, by its name's slug and sender; else its newest waiting run request; else, idle or offline, `idle_since` (its
  last task's end, else its state's start; a working agent is never called idle). `activity`: the ledger's activity for its last active minute in words, with the first and
  last minutes of that run (same activity, no more than 5 minutes apart), from the last 6 hours. A subagent's line is
  its parent's task line (task, order, stage) with its own activity. Only IDs, words and times: never a path, a letter's text or a tool's arguments.
  Without the board (`--no-board`) there is no line. The session's own task (`task`) is unchanged. v16.7 (K3): `fresh`
  `{at, from}` when `factory fresh` restarted the agent in the last hour, from its log (`<tools_dir>/watch/fresh.jsonl`,
  read, never written), and the history keeps each lane as it stands (`lanes_now`: name, kind, parent, state, context
  tokens, last call, time) for that owner-side watcher, which reads the database read-only.

## The board (v11)

`collector/board_source.py` reads the vault's `Board/Goals/`, `Board/Tasks/`, the `state::` lines of `Specs/`,
`Conformance/` and the `factory:` lines of `vault.decisions` (`Decisions`), in the formats of the kit's
`method/spec-system.md`; the run queue through the console's own parser (`bin/fleetruns.py`), with the verdicts beside
the requests in its `handled/` from the last 7 days; and which letters are owed a reply, from the letters source, by
file name. A task's crew comes from `factory.toml` (the kit's crew walk, `bin/fleetkit.py`); a stale agent is the
page's rule (working and silent for 60 s). Rebuilt at most every 10 s and on every poll, which also records a daily
count per goal in the history store (`goal_days`: tasks done and tasks, the last reading of a day kept). The build runs
on its own thread (`App.board_loop`), never in the poll that feeds the other screens; the planned goals are ordered in
one pass, and a goal whose `after:` names more than 50 phases is named, not read. A folder that is, or sits under, a
link out of the vault is named (`a link out of the vault, not read`) and not read.

- `GET /api/board` (cookie; 503 when off or with no vault folder): `{phase: {index, of}, goal, tasks, summary, queue,
  handled, now, sources: {board}}`. `goal`: the current phase (`working` or `ready for review`), `{id, title, state,
  target, after, started, accomplished, progress: {done, in_progress, held, to_do, total, pct}, week (the change in
  pct since 7 days ago, or null), first_hold, signoff ({mail_id} while ready for review), requirements, broken}`.
  v16.6: `progress` adds `stuck` (the tasks whose first hold is a loop or a stale agent, whatever their state: the
  summary's stuck), and `held` counts the held tasks not stuck. Both documents carry `snapshot`, the build's stamp (a
  hash of their content without `now`).
  A task, in rank order: `{id, title, type (task | chore), component, state, rank, orders (while claimed, held or
  proposed done), owners, holds, broken, requirements: [{id, text, owner_run, result, replaced_by, commit}], builds:
  [{page, block, state}], replaces, waits_for}`. A result is `passing`, `failing`, `pending`, `owner run`, `replaced`
  or null (no record). `summary: {tasks, you, stuck, stale, loop, stale_agents, loop_agents, others, moving, broken}`, each
  task counted by its first hold (v16.6: `stuck` is `stale` plus `loop`, each with the agents it names); `broken` counts the
  phase on screen, and `broken_elsewhere: [{task, goal, requirements}]` lists the breaks in other phases.
- A hold, in order you, loop, stale, then the others oldest first: `{kind: you, source: letter, mail_id, letter, since,
  sender, wo, subject}` (an owed letter in the owner's mailbox whose name carries the task's ID; the subject is read
  from its header block and written out as the run console writes a field, or null), `{kind:
  you, source: run, run_id, text, since}` (a waiting run request: `text` is its purpose, written out as the console
  prints it), `{kind: you, source: signoff, mail_id}` (the goal), `{kind: loop, agents}`, `{kind: stale, agent}`,
  `{kind: agent, to, design, since, sender, wo, subject, letter, mail_id: null}` (an owed letter in another mailbox,
  which Mail does not list; `design` when it is not a roster agent's),
  `{kind: blocked, task}` (`waits_for` naming a task not done). A done task holds nothing; `broken` lists its
  requirements whose result is `failing`.
- `queue`: `{id, task, wo, from, purpose, user, root, date, output, notify, owner_test}` per waiting request; never its
  command block. `handled`: `{id, task, from, date, verdict}`.
- `GET /api/runs/<id>` (W4, the run-queue panel): a waiting request the console would run, as `factory run <id>` shows it:
  `{id, text (the file verbatim), fingerprint (the console's), names ({hex: Unicode name} for each character the console
  writes out, since a browser has none), odd, user, root, sudo (the block runs sudo itself), commands: {run, deny}}`.
  A handled request, one the console refuses, or any other id is 404 `{"error": "no such run request waiting"}`; 503 when
  the board is off. The page writes the text out with its port of `visible()` (`static/board-logic.js`);
  `tests/visible-cases.json` holds the cases both the console's `visible()` and the port are tested against.
- `GET /api/roadmap`: `{goals, upgrades, now, sources}`. A goal is the card above plus `place` (`accomplished` by the
  day signed off, a goal with no date last among them; `current`; `planned`, along `after:`, then by target) and
  `coverage: [{page, planned, built, pending, found}]` for each spec page the goal names (`spec:`) or its tasks build. `upgrades` as Health's.
- `sources.board`: `{ok, goals, tasks, spec_pages, conformance, upgrades, missing (folders), malformed, named: [{note,
  why}], queue}`. A note that is not its format, a second current phase and an `after:` loop are named by their path
  in the vault (a refused run request as `runs/<name>`) with a fixed reason; never fatal, never their content.

## Not done

No un-handling of a letter (v15.2 moves one into `handled/` only); no persistent install (systemd or cron is the owner's); no data-stack panel; no
rate limit on ingest beyond the size limits; never run against the real meter, status command or mod in tests.

## Tests

    /usr/bin/python3.12 -m unittest discover -s tests -p 'test_*.py'
    node --test tests/          # Node 22 and later: node --test tests/*.test.js
    (cd mod && node --test)

The simulator (`tools/serve_sample.py --scenario subagents`) plays the two-subagent acceptance run through the real `Fleet`.

Item 7: `tests/test_letters_fixtures.py` scans the sample `fixtures/correspondence` (file times from `mtimes.json`,
at `now.txt`) and must give exactly `expected.json` and `expected-all.json`; `tests/test_collector_letters.py` holds
the other rules, the headers-only read, the served fields, owed spans, and the wire-content rule (no letter body, no
subject outside `<owner>/`, no ask text and no path in `/api/snapshot`, `/events`, stderr, stdout or the history file).

Mail health: `tests/test_health_source.py` rebuilds a correspondence tree from `sample-mail-health.json`
and checks that the scanner gives back every per-day field a letter tree determines; it also holds the rules, the vault
files, the schedule, `GET /api/health`, and the privacy checks (only names, sizes and `<owner>/`'s header block are read;
no slug, ask line, body, Decision Log text or path in `/api/health`, stdout, stderr or the history file).
`tests/health.test.js` checks the page's figures against the reference pages' audit table.

## Every place, now and before (v21.7)

`GET /api/places` (`places_source.py`, from `bin/placelog.py`) is the Places screen's document, built off the request and
kept 10 seconds (the history, 60). Times are epoch seconds; `now_iso` carries the factory's offset.

- `counts`: `open`, `running`, `own`, `borrowed`, `kept`, `free` (the last four sum to `open`), `baseline` (the rooms' and the
  inspection's own places together), `lent` (those of them others run on), `in_line`, `waiting_since`. `most` is 0 where subagents are
  not counted; `why` and `next` in words; `uncounted` why the count cannot be read (the counts of what runs and waits are then null); `turning` false once the watcher has not turned
  for 10 minutes; `stopped` is `halt` or `gate` while the owner's halt or the shut gate keeps it still.
- `agents`: each room and the inspection with a subagent, a claim or an order in work: `{agent, baseline, own, borrowed, rows, waiting,
  picked}`; a row is a running subagent, `{order, task, repo, type, since, helper, waits}`. `folded`: the others, and their places.
- `reports`: `ruling`, `queued`, `why`, `longest_since`.
- `ranges`: `24h` and `14d`, each `{unit, columns, events, totals}`. A column whose `places` is `null` was not measured.

`GET /api/places-record?from=&to=` (days, inclusive; the last 14 without them) serves `events` and `hours` as columns and
rows, the same as the day's `place-events-<day>.csv` and `place-hours-<day>.csv`. An empty cell was not measured.
