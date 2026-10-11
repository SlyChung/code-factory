# Fleet Monitor

A live dashboard for the Claude Code agent fleet: one web page, plain HTML, CSS and vanilla JS, served
by a small collector and viewed over an SSH tunnel. The approved design and spec are in `design/`
(do not edit). WO-57 builds the front end against `design/fleet-monitor-handoff/sample-snapshot.json`
only; nothing is live and nothing talks to a collector yet.

## Layout

- `static/index.html`, `static/app.css`, `static/app.js`: the page
- `static/logic.js`: pure logic, no DOM (browser `window.FleetLogic`, node `module.exports`)
- `static/tokens.css`: copied verbatim from `design/fleet-monitor-handoff/static/tokens.css`
- `static/fonts/plex.css`: self-hosted IBM Plex (provided separately)
- `tools/serve_sample.py`: stdlib-only dev server (127.0.0.1 only, read-only) for the sample data
- `tests/`: node built-in tests (`tests/*.test.js`) and python unittest (`tests/test_*.py`)
- `design/`: the design package, read-only

## Run the sample server

From the repo root (Python 3.10+, stdlib only):

    python3 tools/serve_sample.py            # http://localhost:8765
    python3 tools/serve_sample.py --port 9000

It serves `static/` at `/` and `/static/...`, and `GET /api/snapshot` returns
`design/fleet-monitor-handoff/sample-snapshot.json` unchanged. It binds 127.0.0.1 only, writes nothing,
refuses path traversal, and answers nothing else (no mail POST yet). Open
`http://localhost:PORT/` and use the Strips / Wall / Lanes tabs. The Mail tab is a placeholder.

## Fake SSE replay (`GET /events`, dev only)

    python3 tools/serve_sample.py --replay-interval 1     # seconds between scripted events (default 3)

Each `/events` connection gets its own replay: quiet for one interval, then one scripted step per interval,
forever, plus a `: ping` comment every 15 s. Steps, in order: a `tool_call` + `agent` changing a tool; `task.done`
+1; `context_pct` crossing 70; a working -> waiting -> working state change; a subagent appearing under
`pipelines`; its progress; a `usage` update; a new `mail` message; `agent_removed` for the subagent; then a reset
step that puts the touched agents and usage back to the sample and re-stamps `last_update` on the agents that
were working (age-only changes, so nothing flashes and the board does not drift stale). Each loop starts from the
sample's state. Timestamps are `sample.now` plus seconds since the connection opened, so they agree with the
page's synced clock (which starts at `snapshot.now` when the page fetches the snapshot). The script is
`build_script()` in `tools/serve_sample.py`; delays are constants at the top. Nothing is written to disk.
Stopping the server (or the connection) in the browser's network panel shows `reconnecting…` after 5 s and a red
`offline since HH:MM:SS` with dimmed data after 30 s; reconnecting re-fetches `/api/snapshot`.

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

## Tests

From the repo root, no npm and no installs:

    node --test tests/                                              # Node 18+
    /usr/bin/python3.12 -m unittest discover -s tests -p 'test_*.py'

`tests/app.smoke.test.js` runs `app.js` against a minimal DOM stub. It checks that rendering executes and
writes the expected text, not how it looks. Appearance needs a browser.
