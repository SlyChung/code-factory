# Fleet Monitor

A live dashboard for the Claude Code agent fleet: one web page, plain HTML, CSS and vanilla JS, served
by a small collector and viewed over an SSH tunnel. The sample data in `samples/` (a toy factory) is what
the tests and the dev server use; the collector (`collector/`) serves the same shapes live, and takes
every factory-specific value (roster, owner, paths, port, socket, session names) from `factory.toml`.

The page names the owner and orders each section by the snapshot's `factory` block
(`{name, title, owner: {name, mailbox}, roster: [{name, kind}]}`); without one it keeps the three core roles in their
usual order, everyone else by name, and calls the owner "owner".

## Layout

- `static/index.html`, `static/app.css`, `static/app.js`: the page
- `static/logic.js`: pure logic, no DOM (browser `window.FleetLogic`, node `module.exports`)
- `static/health.js`, `static/health-logic.js`: the Health screen (mail health) and its pure logic (`window.HealthLogic`)
- `static/board.js`, `static/board-logic.js`: the Board screen (v11) and its pure logic (`window.BoardLogic`, the
  Roadmap's spine too)
- `static/roadmap.js`: the Roadmap screen (v11)
- `static/tokens.css`: the page's design tokens (colours, type, spacing)
- `static/fonts/plex.css`: self-hosted IBM Plex (provided separately)
- `tools/serve_sample.py`: stdlib-only dev server (127.0.0.1 only, writes no file) for the sample data
- `tests/`: node built-in tests (`tests/*.test.js`) and python unittest (`tests/test_*.py`)
- `samples/`: sample snapshots, histories, the mail health document, the letters-awaiting fixtures and the
  reference pages' markup, all for a toy factory; read by the tests and `tools/serve_sample.py`, written by nothing

## Run the sample server

From the repo root (Python 3.11+, stdlib only):

    python3 tools/serve_sample.py            # http://localhost:8765
    python3 tools/serve_sample.py --port 9000

It serves `static/` at `/` and `/static/...`, and `GET /api/snapshot` returns
`samples/fleet-monitor-handoff/sample-snapshot.json` unchanged. `GET /api/history` answers from
`samples/fleet-monitor-handoff-v2/sample-history.json` loaded into the collector's own history store in memory (see
"Lanes spans" below). It binds 127.0.0.1 only, writes nothing,
refuses path traversal, and answers nothing else except the handled POST below (off by default). Open
`http://localhost:PORT/` and use the Strips / Wall / Lanes / History / Mail tabs.

    python3 tools/serve_sample.py --moment history --history-week   # History at Sun 11 Oct 19:18:04, a whole week
                                                                    # (and Efficiency: four weeks of a synthetic ledger;
                                                                    # History's All, with phases and releases)

`--moment history` serves the snapshot moved to the history sample's moment (every agent and mail time shifted by the
same amount; usage from the history sample: 47.9 %), the moment the Lanes and History references show and where the
History acceptance numbers hold. `--history-week` extends the 24-hour sample history back over 8 days with SYNTHETIC repeats
(the same day, and a usage curve with the sample's time-of-day shape), for the 7 d and This week spans. Without the
flags the snapshot is the file byte for byte.

    python3 tools/serve_sample.py --awaiting                                       # item 7 at Fri 09 Oct 09:01:42
    python3 tools/serve_sample.py --awaiting --moment history --history-week       # item 7 History bands

`--awaiting` serves `samples/fleet-monitor-item7-awaiting/sample-snapshot-merged.json` (every agent's `awaiting`, each
message's `asks`, `sources.letters`); with `--moment history` its owed spans (`sample-history-owed.json`) are in the
history store too, so `/api/history` returns `owed`.

    python3 tools/serve_sample.py --halted --moment health                         # V20 (H5): a halted factory

`--halted` serves a halted factory: the snapshot and `/api/health` carry the halt block, built in memory through the
collector's own reader (`collector/halt_source.py`): halted by the owner three hours before the served now, a finished
halt the day before, two interrupted sessions; and Health's watcher block an alarm and a silence raised inside the halt
(held, shown muted) beside a silence from before it (still red). SYNTHETIC.

## Letters awaiting a reply (item 7)

The collector reads the header lines of letters in every mailbox under `correspondence/` (collector/README.md, "Letters
awaiting a reply") and gives each agent an `awaiting` list. The page shows, beside the state and never instead of it:

- **Chips** (Strips, Wall, Lanes): `awaiting <owner> · 1h 12m` in amber (a link to the oldest letter), `awaiting
  claude_alpha ×2 · 1d 2h` in grey (a span titled with the mailbox and its kind), and `· loop` in red on an agent to
  agent edge whose recipient waits back. At most two, then `+N`. Always on their own line; never striped, never flashed.
- **Lanes**: a 3 px band along the bottom of each track from the oldest owed letter to now, coloured moment by moment by
  the highest level open (loop > owner > other); the "Needs you" strip gains LOOP cards first and an Others owe card
  last, and the Mailbox card counts the replies the owner owes.
- **Mail**: "Who is waiting on whom" at the top, the ledger (waiters left in roster order, the owner first on the right,
  then design sessions, then agents), loops flagged red with a bracket; under 820 px a list. List items and the Strips
  rail show `reply owed` for letters with `asks: true`.
- **History**: the same band 2 px under each main agent's heatmap row, from `/api/history` `owed`.

With `sources.letters.ok` false there are no chips or bands, and Mail says why. Everything is derived on the page from
`awaiting` (`static/logic.js`: `waits`, `chips`, `owedBands`, `ledger`); loops are found there too.

## Mail health (`#/health`)

The sixth screen. It reads `GET /api/health` (collector/README.md, "Mail health") when it opens and every 10 minutes
while shown; nothing animates. A window bar (7 d · 30 d (default) · All · Since the last upgrade in force · Custom; the
choice is remembered), six headline tiles with 14-day sparklines and a change since the last upgrade in force, the daily
panel (version badges, average letter files per working day between versions, letter files and distinct letters per
day, sent by group, the owner's inbox by ask kind, open items at end of day, one hover/focus/tap column across the three
charts), routing (the who-writes-to-whom matrix, design sessions and four numbers; v11 dropped "work released by the
orchestrator", which v10 makes true by rule, and made the sixth headline tile "Task ID in filename"),
conventions, and the upgrades list with its before/after card (normal, thin, proposed, no day, baseline, not mail). The
header clock adds `· mail recomputed 03:00` while the screen is shown. Today is drawn hatched and counted nowhere.

`static/health-logic.js` holds every figure (pure, tested in `tests/health.test.js` against the reference pages and the table); `static/health.js` draws with `createElement` only. Counts only: no letter text, ask line or slug
anywhere, tooltips and accessible names included.

    python3 tools/serve_sample.py --moment health        # the clock at Mon 12 Oct 12:00:00, as the Health references

`GET /api/health` on the dev server serves `samples/fleet-monitor-mail-health/sample-mail-health.json` (SYNTHETIC) with full dates, `open:
null` on the days it marks as having no record, and `recomputed_at` 03:00, whatever the moment.

## The board (`#/board`, v11)

The seventh screen. Without a board record (before v19.1) it draws `GET /api/board` as v11 did: the summary line and
key, the amber `READY FOR YOUR SIGN-OFF` banner linking to the vault's letter, the phase's card with its bar, then the
tasks in rank order, each with its first hold's colour, its hold boxes and work orders; a row opens to its
requirements, the sections it builds and `replaces:`.

While run requests wait, an amber panel sits above the phase (W4): one row each (task, sender, purpose, ROOT or the user,
age, and for an owner-run test its output file and who is notified). `Show the request` reads `GET /api/runs/<id>` and
shows it as `factory run <id>` does: the fingerprint line, the file with every character that is not plain printable
ASCII written out (`<U+202E RIGHT-TO-LEFT OVERRIDE>`), the console's warnings, and the two commands, `factory run <id>`
and `factory deny <id> "<reason>"`, each with a Copy button. Nothing on the page runs, denies or changes anything:
the owner does that at a terminal. The requests handled in the last 7 days are listed under, with their verdicts. The
dev server has no `/api/runs` (a request's text names a real folder), so there the panel says it could not read one. A fresh visit
opens the first row; `#/board/<task>` opens that one. The sign-off banner also says what the inspector recorded for the
phase's own requirements (`1 of 1 requirements passing at 0b1c2d3`), in the largest text on the Board; a requirement
broken after done in another phase is listed under the tasks, with a link to the Roadmap (the review of #2). Notes the collector could not read are listed by name at the foot.
On a phone each row stacks: the task and its state, then its holds and orders.

`static/board-logic.js` is pure, tested in `tests/board.test.js` against the board sample; `static/board.js` draws with
`createElement` only. No letter body or ask line anywhere; a run request's purpose as the console writes it out.

    python3 tools/board_sample.py --write    # remake samples/fleet-monitor-board/sample-board.json and sample-roadmap.json

`GET /api/board` and `/api/roadmap` on the dev server serve those two files (SYNTHETIC: the board sample at Fri 30 Oct 12:00).

## The board's record on every screen (v19.5, `GET /api/work`)

One document from the board's record (`collector/work_source.py`): `static/work-logic.js` words it and works out no
figure; without a record each screen keeps its old view. **Board:** three views behind a switch, By goal (each goal's
bar of orders by status, each task's what-holds-it box and its orders), By agent (each job list in the kit's rank) and
Unplanned (the gaps with you, with the vault, the planner's). **Roadmap:** the phases oldest first with the kit's
upgrades, Now, then the phases planned and being planned with their four steps. **Design:** gaps found in build per
requirement against the last phase, open gaps over fourteen days with each change order marked, open questions.
**Efficiency:** each confirmed order by its tokens, the agents this week (own session beside subagents), four figures.
**Health:** at the top, stuck and held past the limit, the waits by age, orders confirmed each day, housekeeping, mail
by kind. **Lanes** name each agent's picked order, **Mail** each letter's kind with a filter, **History** the kit's
upgrades and orders confirmed. The dev server serves `samples/fleet-monitor-work/sample-work.json`
(`tools/work_sample.py --write`, synthetic, every case).

## The roadmap (`#/roadmap`, v11)

The eighth screen. Without a board record it draws `GET /api/roadmap` as v11 did: every phase on one spine, oldest at
the top, with three toggles (`Accomplished`, `Working`, `Planned`); the accomplished phases by the day they were signed
off with the factory upgrades among them; the purple Now line; the current phase as a card with the Board's bar and
first hold; then the planned phases along `after:`. A phase opens to its spec coverage.

## Fake SSE replay (`GET /events`, dev only)

    python3 tools/serve_sample.py --replay-interval 1     # seconds between scripted events (default 3)

Each `/events` connection gets its own replay: quiet for one interval, then one scripted step per interval,
forever, plus a `: ping` comment every 15 s. Steps, in order: a `tool_call` + `agent` changing a tool; `task.done`
+1; `context_pct` crossing 70; a working -> waiting -> working state change; a subagent appearing under
the sample's first trade; its progress; a `usage` update; a new `mail` message; `agent_removed` for the subagent; then a reset
step that puts the touched agents and usage back to the sample and re-stamps `last_update` on the agents that
were working (age-only changes, so nothing flashes and the board does not drift stale). Each loop starts from the
sample's state. Timestamps are `sample.now` plus seconds since the connection opened, so they agree with the
page's synced clock (which starts at `snapshot.now` when the page fetches the snapshot). The script is
`build_script()` in `tools/serve_sample.py`; delays are constants at the top. Nothing is written to disk.
Stopping the server (or the connection) in the browser's network panel shows `reconnecting…` after 5 s and a red
`offline since HH:MM:SS` with dimmed data after 30 s; reconnecting re-fetches `/api/snapshot`.

## Simulator scenarios (`--scenario`)

    python3 tools/serve_sample.py --scenario subagents     # two subagents, one interrupted (protocol v1.2)
    python3 tools/serve_sample.py --scenario long-tool     # one long tool call (protocol v1.3)
    python3 tools/serve_sample.py --scenario context       # every agent's context as tokens / limit (protocol v1.3)

Each scenario feeds wire lines to the real collector `Fleet` (`collector/agent_ingest.py`) under a fake clock and
streams what it emits, once per `/events` connection. `long-tool`: the sample's second trade started `Bash` 130 s before the page
opened and has sent nothing since, so it reads `running Bash 2m 10s` and stays Working (the sample's `pdf_extract`
beside it is still `stale 1m 34s`); 20 s in, the call ends and it goes idle.

`context`: the sample carries no tokens or limits, so this gives each sample agent the v2 Lanes reference's figures
(`vault 256k / 400k` … the first memory agent `— / 500k`) as v1.3 `context` lines through the real `Fleet`, and lays the context fields
it builds onto copies of the sample's agents (sent once as `agent` events; nothing else changes).

## Context as tokens / limit (Lanes)

Lanes' current column reads `ctx ▬▬ 64%  256k / 400k`: the agent's `context_tokens` over its own `context_limit` (from
the collector, never a constant in the page). Under 1 M tokens show as `256k`, from 1 M as `1.0M`; unknown tokens as
`— / 500k`. At 70 % or more the percentage and the token text turn red. When `context_pct` is null and both numbers are
known, the percentage is tokens / limit. `context_limit_kind: "window"` (no compaction window reported) appends
` window`; hovering the text says which limit it is. With no limit at all (the sample, an older collector) no token text
is shown. The current column is 440 px (360 px under 1100 px), its context meter 236 px (200 px), as in the reference.

## History (`#/history`)

A reading screen; nothing on it flashes or animates. Toolbar: the span control `1 h · 6 h · 24 h · 7 d · This week`
(default 7 d, remembered as `fleet.historySpan`), `‹` / `›` (Earlier / Later: one span at a time; `›` disabled at now,
`‹` disabled where the earlier window would start before the kept history, which the collector reports as
`retention_days`; on This week, one whole week at a time), the window text
(`Sun 04 Oct 19:18 → now`, or the week's two resets on This week, then `Following live · redraws each minute` in purple, or `Paused on a past window · ›
returns toward now`) and the legend. Rows share one time axis (`230px | 1fr | 220px`, `190 | 1fr | 170` under 1100 px):

- **Weekly usage** (260 px chart, SVG built with `createElementNS`): the used line, the dashed target line of each week in
  the window (0 % at its start to the target at its reset), the red fill between them, both lines dropping to 0 at a
  reset (marked `Weekly reset · Thu 08 Oct 05:00`), and, following live, the 2 px edge at now with the `+3.2 ahead` bracket.
  **This week** (v14.2) runs `week_start` to `reset_at` on a fixed axis, so the rest of the week shows, its bins after now
  empty: the dashed pace line runs 0 at the start to the target at the reset, and the projection, from now's reading to
  the reset at the week's average rate so far (the `projects N% at reset` figure), is a second dashed line in the used
  line's colour with its end value labelled.
  Left: the big number, the delta, `pace … · target 87% at reset`, `next reset … · in 3d 9h` (or the window's end), which
  sources the span's readings came from (`readings: live rate limits N · meter N`), and the line legend. Right: `used N
  pts`, `needed from now`, `last 3 h`, `projects N% at reset`. Following live, the left and right figures are the
  snapshot's usage (the same numbers as the other views); a past window reads its own end.
- **Burn per hour** (or per N min): one bar per bin, the peak in `--fg`, the dashed on-pace rate (`87 / 10080 × bin`
  points), `N of M hours above pace rate`.
- **Axis**: hours as on Lanes, days (`Tue 06`) for 7 d, or the reset day to the next for This week (`Thu 08` … `Thu 15`);
  `now` only when following live, under the now edge on This week.
- **Heatmap**: Core, Trades, Daemons, Memory; a cell's level is `√(calls / max)` against the busiest cell on screen (open
  type rows included), with waited-on-you and went-stale stripes and an offline dashed line. A trade's toggle (`209 runs`,
  `aria-expanded`) shows its specialist types by run count (remembered as `fleet.historyExpanded`). Right: the share of
  the span's used points (a trade's includes its types) and the call count; `SHARE OF CALLS` when the collector had no
  token figures.
- **The highlighted column**: the peak-burn bin, with a card (`+1.18 pts (2.3× pace) · busiest vault, 101 calls`); the
  pointer (or a tap) moves it and the card shows the bin's used % at its end, burn and ×pace, and the three busiest
  agents; leaving returns it to the peak. No global key handlers.
- Following live, `/api/history` is read again every 60 s (on the 1 s tick, only while the view is shown) and redrawn in
  place: the expanded rows and the scroll position stay. Below 820 px the share column and the card are hidden, the
  usage labels go above a full-width 190 px chart.

The reserved "Weekly consumption" and "Burn rate per hour" slots are gone from Strips, Wall and Lanes.

## Efficiency (`#/efficiency`, v15)

A reading screen after History, from `GET /api/efficiency` (`collector/efficiency.py`, `efficiency_source.py`;
`static/efficiency-logic.js`, `efficiency.js`). From the top: **the headline**, weighted tokens per requirement proven
this week, the change from last week, the share of the weekly limit a requirement costs with its error bar (r² and the
readings, or why there is no fit yet), tokens per task done beside it; **where the tokens went**, a bar a day by
activity (rework in the danger colour), 4 weeks (‹ › step four weeks) or All, with the phases as bands and the kit's
releases, trials and model changes as ticks; **agents**, one row each (model, tasks done and requirements proven,
tokens per requirement with per task on hover, rework share, mistakes per 10 tasks with the kinds on hover, overhead
share, a sparkline by week), sortable by any column, a trade opening to its subagents; **model changes and trials**,
each with its weeks before and after (`not enough to judge yet` under 10 requirements a side); **startup** per session
start; **outside the fleet**, the residual by week. The foot names the weights in use and what is approximate. History
gains **4 weeks** and **All** at daily bins and the same timeline; the Roadmap's planned and working cards read what the
phase will cost (an estimate).

**Inspections (v22.2).** A row a day, the newest first under the sum, from the record `factory board rule` writes
(`<tools_dir>/floor/rulings.jsonl`; `collector/inspection_figures.py`): the denials of all verdicts and of first looks, the
middle wait before an inspection started, then light beside strict (denied, the middle ruling's time, its tokens), the
faults filed as tasks, and the faults found later in work that was confirmed. Tokens are the runs of the inspector's
subagents whose description names the order (`wo-<n>:`), over the time it was ruled on. A dash was not measured.

**The ledger fault's rows (v19.2).** Before v19.2 the ledger kept one running total per agent, and two sessions of one
agent reporting in turn added a whole session's total as one minute's use. `factory ledger repair` (a dry run; then
`--apply`) marks every agent's minute above `monitor.ledger_minute_bound`, with that minute's weights, wake-ups and
runs; nothing is deleted. Every figure leaves a marked row out (Efficiency, History's weights, the meter's fit, whose
intervals holding one are dropped, the wake-ups, the figures tools), and the hours that hold one are hatched on every
timeline, named in `usage` (`incomplete_hours`) and `series` (`incomplete`), and flagged in the export (`marked` in
`ledger-<day>.csv`, `incomplete` in `base-<day>.csv`). The true use of those minutes is lost; nothing is invented for it.

## Lanes spans (15 m · 1 h · 6 h · 24 h)

The axis row holds the span control (`SPAN`, four ≥ 44 px buttons with `aria-pressed`, the active one underlined in
purple; remembered in `localStorage` as `fleet.lanesSpan`), the legend (`one tick per tool call`, or `tool calls per N
min · height √ scaled, shared across lanes · busiest bar N`, then the waiting and stale swatches) over the time labels,
and `CURRENT`. 15 m is unchanged (ticks; labels −15m −10m −5m). 1 h / 6 h / 24 h read `/api/history` at 1 / 5 / 15 min
bins and draw one bottom-anchored bar per bin, `2 + round(√(calls / max) × 24)` px high, `max` being the busiest bin of
all lanes on screen (drawn in `--fg`); working shows as a 2 px base line; waiting, stale and offline overlays are at
least 3 px wide. Labels are clock times every 10 min / 1 h / 3 h at the collector's UTC offset (a midnight reads `Fri
00:00`), each with a dashed gridline down every lane; a label within 3 % of the left edge, or past 92 % (the reference
keeps clear of the pinned `now`: its 18:00 at 94.6 % is absent), is dropped. A live `tool_call` adds 1 to the current
bar (it grows, no flash); as the clock passes the last bin the window slides left one whole bin; the history is read
again every 5 minutes, with every new snapshot (so after a reconnect) and on a span change. Overlays come from the
history up to the moment it was read and from the agent's own 15-minute history after that, so a state change shows at
once. Live subagents only: a subagent lane starts at its spawn. If the read fails the legend says `history
unavailable: …` and the lanes stay. Below 820 px the axis and the timelines are hidden as before.

Dev data: the v2 sample history is at 15-minute resolution, so the dev server spreads each bin's calls evenly over its
15 minutes: the 1 h and 6 h bars are flatter than real minute data. Its times are moved (by whole minutes) so its `now`
is the snapshot's, and its pre-rename names mapped to the snapshot's roster by rule (`<name>_agent`, `memory_<name>` and
`<name>_daemon` were `<name>`; a plural name was once singular); the second memory agent has no sample history. The
dev server reads the samples' roster and owner from the samples themselves and serves them as the `factory` block. A test checks that the store gives back the
sample's calls, flags, segments and runs exactly at its own 15-minute bins.

## Running tool (`tool_running`, collector protocol v1.3)

A `working` agent silent for more than 60 s is stale, unless the collector says a tool call of it is still in flight
(`agent.tool_running`): then it stays Working and its age reads `running <tool> <age>` (time since that call began), in
Strips (on two lines, the Updated column is 92 px), Wall and Lanes (where the separate tool text is left empty so the
tool is named once). There is no separate label for it; it takes the age slot and the age's muted style.

## Mail view (`#/mail`, `#/mail/<id>`)

Left: a summary (`3 unhandled · oldest 1h 12m`, oldest age in amber), the `Unhandled n` / `All n` filter, and the
messages newest first as buttons (sender, age, subject, tag; the age is amber when unhandled and at least 1 h;
handled ones are muted and read `· handled`). Right: the selected message (kicker, subject, from / to / received /
id, then **Handled** / **Mark unhandled**, **Copy for Claude Design**, **Copy text**, a polite live status, the body
and a `<details>` preview of the exact clipboard payload). `#/mail` selects the newest message of the current
filter; `#/mail/<id>` selects that one (a handled id switches the filter to All so it is visible). Marking a message
handled under Unhandled selects the next one down, else the one above, else shows `Inbox clear. Nothing unhandled
from the fleet.` A mail SSE event updates the list and viewer in place and keeps the selection. The Mail badge,
the `(W·M) FLEET` title, the Strips Mailbox panel and the Lanes mailbox card all read `snapshot.mail`, so they move
with every change.

Body Markdown is rendered by `parseMarkdown` in `logic.js` into a node tree and built with `createElement` /
`textContent` (never `innerHTML`). Supported: `##` headings, paragraphs, `-` and `1.` lists, inline code, fenced
code, `**bold**`. Everything else, including `<script>`, links and images, is shown as literal text.

Copy uses `navigator.clipboard.writeText` only (no `execCommand` fallback; it needs `localhost` or HTTPS). Success
shows `Copied for Claude Design · Markdown, N chars` (or `Copied text · N chars`) in purple for 2.6 s; if the API
is missing or rejects, `Clipboard blocked here. Open the preview below and select the text.` in red, and the
preview below holds the same text to select by hand. The payload's `Received:` is formatted from the message's own
ISO string, so it does not depend on the browser's timezone.

## Handled POST (`--enable-handled`, off by default)

    python3 tools/serve_sample.py --enable-handled

`POST /api/mail/{id}/handled` with `{"handled": true|false}` is built into the dev server but disabled unless the
flag is given. Why: it is the only thing in this repo that changes state, the collector that would own it does not
exist, and the sample must stay what the design says it is, so nothing is switched on by accident. Without the flag
it answers `403 {"error": "handled POST is disabled"}` and changes nothing; the page then reverts the button and
shows that error in red. With the flag: 404 unknown id, 400 bad JSON or body (anything but a JSON object whose
`handled` is a boolean), 413 body over 1 KB, otherwise 200 with the updated message. The change is in memory only:
`handled` and `handled_at` (the sample's clock, as in the replay) are updated, `GET /api/snapshot` reflects it, and a
`mail` event is sent to every connected `/events` client. The sample file is never written and a restart restores
it. The replay's own `msg-0419` can be marked too and stays marked while the replay loops.

## Change highlighting and subagents

`diffAgent`, `applyEvent`, `connectionState` and `removalPhase` are pure functions in `logic.js`. `app.js` adds a
`fl-cell` or `fl-row-*` class to the changed node once, removes it on `animationend` (and after 1.5 s regardless),
and adds nothing under `prefers-reduced-motion: reduce`. A removed subagent stays 8 s (dimmed, age `done`),
collapses over 300 ms, then leaves the board and the counts. Subagents are ordered by first appearance, not by
`state_since`, so a state change never moves a row.

## Clock and tick

The page never reads the browser's wall clock. "Now" is `snapshot.now` plus the time elapsed since the
snapshot arrived, measured on `performance.now()` (monotonic, so a wrong or stepped system clock cannot move
it); the pure helper is `syncedNow` in `logic.js`. At the moment the snapshot arrives the page shows exactly
the snapshot's moment (the sample reads `waiting 6m 40s`, `stale 1m 34s` and `Fri 09 Oct 09:01:42`), and from
then on it moves forward. The top-bar clock is shown at the snapshot's own UTC offset. Once per second a
timer re-derives everything from the same snapshot (display state and stale, the five counts, ages, mail
badge and page title, usage pace, the Lanes window, the Mailbox 1 h threshold) and updates existing nodes
in place, keyed by agent id: only text, class, width and position are written, nothing is rebuilt, and the
age text is the only thing that changes on a plain age tick. The pace tolerance is `PACE_TOLERANCE_PTS` at
the top of `app.js`.

## On your phone (v16.4)

The collector binds 127.0.0.1 (`monitor.bind`; leave it so). Tailscale Serve, on your tailnet only, puts it at a fixed private address.

The dashboard says it too (v17.11): **Health → Devices** shows these steps with this factory's port and the
`factory.toml` line to add while `monitor.public_host` is unset, and the phone's address beside the pairing code once it
is set. `factory-monitor.sh` prints "On a phone: Health, Devices." after the login line while it is unset.

1. Set `monitor.public_host` in `factory.toml` to the server's full MagicDNS name (the name Tailscale's admin page shows for it), and
   restart the monitor. `factory-monitor.sh` prints, after the login line, the one command to run once, yourself:
   `tailscale serve --bg --https=443 http://127.0.0.1:<port>`. The kit never runs `tailscale`.
   With `monitor.public_port` set (V20 addendum), the command is
   `tailscale serve --bg --https=<public_port> http://127.0.0.1:<port>` and the address
   `https://<public_host>:<public_port>/login`.
2. In your tailnet's admin page, turn HTTPS and MagicDNS on. On the phone, sign the Tailscale app in to the same tailnet.
3. On the desktop, sign in with the printed link: name the device and choose how long it is remembered (30 days,
   90 days, 1 year or never; `monitor.device_days` is the default). Then Health → Add a device: an 8-character code,
   valid 5 minutes, once.
4. On the phone, open `https://<public_host>/login` (with a port, `https://<public_host>:<public_port>/login`) and
   enter the code.

**A port of its own** (V20 addendum): set `monitor.public_port` when 443 on that name is used by something else, such as
another app the server already serves there; on any other port the collector answers only that name on that port.
Tailscale Serve is reachable on your tailnet only, while Tailscale Funnel is public on the internet, and the kit's
steps never use Funnel. Whatever the port, the collector stays bound to 127.0.0.1 and Serve is the only way in from
another device. The cookie is kept by name, not by port, as browsers keep cookies, so it is sent to that name's other
ports too: the address is private, but the app on 443 sees the cookie when you open it from the same browser.

**As an app** (V20 addendum): the page links a web manifest (`static/manifest.json`, with `static/icon.svg`), served like
the page's other files without the login cookie, so a browser can install the dashboard with its own name and icon
("Add to Home Screen", "Install"). It opens standalone at the address it was installed from. There is no service worker
and no offline cache: the page never shows figures it did not just read.

**Remembered devices** live in `<tools_dir>/monitor/devices.json` (mode 0600, the secret's SHA-256 only; no agent reads
or writes it), so a restart keeps them. A device past its expiry is dropped. **To revoke** one: Health → Revoke, or
`factory monitor devices --revoke <name|all>` from the terminal, which works with the monitor stopped; the device's next
request is refused. A wrong token or code counts; over 20 a minute, every login answers 429 for a minute, and 5 wrong
codes void the code outstanding.

## Places (v21.7, `GET /api/places`)

The tab after Lanes: how many places are open, who holds each and on which order, which are lent to the inspector, which
could be filled now, and the last 24 hours or 14 days. Purple is working, a purple outline is lent, and red stripes are a
place that has stood empty 10 minutes with an order ready for it. `tools/places_sample.py --write` writes its sample.

## Behind your sign-in proxy (v21.1)

If your other services already sit behind a sign-in proxy (a front door that signs you in with a security key, say),
the monitor can sit behind it too, and then no browser needs a token, a code or a remembered device. The kit does not
check a key itself (the collector is standard library only); it trusts the front door, safely:

- **Two headers, every request.** The proxy passes the monitor a secret only it and the monitor know, in
  `monitor.front_door_secret_header` (default `X-Factory-Front-Door`), and the user it signed in, in
  `monitor.front_door_user_header` (default `X-Forwarded-User`). A request is signed in when the secret matches,
  compared in constant time, **and** the user is on `monitor.front_door_users`. Both, on every request.
- **A user header by itself is not accepted, and why.** The factory's agents run on the same machine as the monitor,
  and any process there can send it a request with any header it likes. Only the secret, which no agent can read,
  makes the proxy's word count. A request that names a user with no secret, or a wrong one, is any unsigned request,
  and counts as a wrong try toward the logins' lock (20 a minute, then every token or code login answers 429 for a
  minute). The lock never shuts out the right secret and a listed user.
- **The secret is yours.** Run `factory monitor front-door` in your own shell (it refuses inside a Claude Code
  session): it writes a long random secret to `monitor.front_door_secret_file` (default
  `<tools_dir>/monitor/front-door.key`, mode 0600, beside the devices record; it must be under `layout.tools_dir`;
  no agent reads or writes it, and the install's restore point keeps no copy) and prints it once, for you to give the proxy. Run it again for a new one;
  the old stops working at the monitor's next request.
- **List who may come in**, in `factory.toml`, as your proxy names them:

      [monitor]
      front_door_users = ["owner@example.invalid"]

  Restart the monitor after changing the list or the header names.
- **Set the proxy up** to reach the monitor on its local address and port only (`http://127.0.0.1:<monitor.port>`),
  to add both headers to every request it passes, to **remove both from anything a browser sends**, to keep the `Host`
  the monitor expects (`monitor.public_host`) and to pass responses through unbuffered (the page's live updates are a
  stream). Keep the secret where only the proxy's own account can read it: never in a log, a unit file's command line
  or a repository.
- **Fail closed.** With no list, no secret file, a file anyone else can read or that is not yours, a link, or an empty
  or short secret, the front door is off: the token and remembered devices work as before, and Health's Devices panel
  and `factory status` say why. The host check, the origin check on every write (the proxy's public name is
  `monitor.public_host`; a write the front door signed in must carry its origin) and the limit on wrong tries stay.
- Health's Devices panel says how this browser is signed in: by the front door, with your user name, or as a
  remembered device. The secret and the header names are never written to a log, a record, an export or a page.

**Why remembered devices were asked again** (v21.1, K2): a browser sends the monitor every cookie it holds for that
host name, whatever the port, so the other apps on it send theirs too, and one with a quote or a space in its value
made the collector's cookie parser drop the monitor's own; the cookie is now found by its name whatever else comes with
it. A devices record the collector cannot read is no longer taken for an empty one: it keeps the devices it had, writes
nothing over the file, and Health says the record could not be read.

## One command to start the monitor

    tools/factory-monitor.sh [collector args]

Runs `tools/start-collector.sh` in a detached tmux session named by `monitor.tmux_session` (default `<slug>-monitor`,
read through `collector.py --print-tmux-session`, so `--config` among the arguments counts) and prints the
`open http://localhost:PORT/login#<token>` line on your terminal. Run it again and it prints `already running` and the
same line, re-read from the pane (never a second collector). A collector alive and silent is waited for (it may be
opening a large history), and after two seconds the script says so; if the collector dies, or prints no login line
within 120 s (`FACTORY_MONITOR_WAIT_SECONDS`), it exits non-zero, prints the pane output with the token line removed, and
kills the session. `factory up` starts the same session when the monitor is on and its session is gone (the login line
stays on the pane for this script to show), `factory status` names it, and `factory down` leaves it running. It refuses unless stdout is
a terminal. The token lives only in tmux's scrollback (server memory); it is never written to a file, the environment or
a command line. `tmux attach -t <session>` shows the collector. Since v20.2 the watcher restarts a collector whose heartbeat has stopped, at most 3 times an hour, so `tmux kill-session -t <session>` alone does not keep it stopped: set `[monitor] enabled = false` in `factory.toml` first, then kill the session.
Tests use a private tmux server, a stub collector and a toy `factory.toml` (`tests/test_factory_monitor.py`).

Tests never name a real factory: they run against a toy one (`tests/_samples.py`, `tests/_samples.js`), and read the
design samples through a translation that maps the samples' names, found from the samples' own structure, onto it.

## Tests

From the repo root, no npm and no installs:

    node --test tests/                                              # Node 18-20
    node --test tests/*.test.js                                     # Node 22+ (a directory argument is not accepted)
    /usr/bin/python3.12 -m unittest discover -s tests -p 'test_*.py'

`tests/app.smoke.test.js` runs `app.js` against a minimal DOM stub. It checks that rendering executes and
writes the expected text, not how it looks. Appearance needs a browser.
