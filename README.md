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
- `tests/`: node built-in tests
- `design/`: the design package, read-only

## Tests

From the repo root (Node 18+, no npm): `node --test tests/`
