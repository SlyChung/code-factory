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
refuses path traversal, and answers nothing else (no SSE, no mail POST yet). Open
`http://localhost:PORT/` and use the Strips / Wall / Lanes tabs. Ages are computed against `snapshot.now`,
not the clock, so the sample always reads `waiting 6m 40s` and `stale 1m 34s`; the top-bar clock is still
the real clock until the tick step. The Mail tab is a placeholder.

## Tests

From the repo root, no npm and no installs:

    node --test tests/                                              # Node 18+
    /usr/bin/python3.12 -m unittest discover -s tests -p 'test_*.py'

`tests/app.smoke.test.js` runs `app.js` against a minimal DOM stub. It checks that rendering executes and
writes the expected text, not how it looks. Appearance needs a browser.
