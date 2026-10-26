# Headless renders of the fleet-monitor page

The PNGs are not committed (they are ignored): `tools/render.py` writes them here on demand, from the samples in
`samples/`. The table below is what one run produces.

`running-*.png` (stage 1) are captured from `tools/serve_sample.py --scenario long-tool` once the label is on screen;
`context-*.png` (stage 2) from `--scenario context` once `256k / 400k` and `— / 500k` are on screen.

Regenerate (from the repo root, takes about a minute):

    .venv-render/bin/python tools/render.py

`.venv-render/` is a gitignored venv with `playwright==1.49.1`; the browser is the system Chromium
(`/usr/bin/chromium-browser`, override with `FACTORY_RENDER_CHROMIUM`). Exit status is non-zero on any HTTP
response >= 400, console error, page error or failed request, or if the page is not live within 10 s.

## Settings

- Page: `http://127.0.0.1:<port>/#/<view>` served in-process by `tools/serve_sample.py` (`make_server(0, ...)`),
  which answers with `samples/fleet-monitor-handoff/sample-snapshot.json`.
- Viewports: desktop 1440x900, phone 390x844, device scale factor 1, **full-page** screenshots (full-page, with
  differing heights).
- Theme: a fresh browser context per shot; the page's own `#theme-toggle` is clicked for light. View: the hash route.
- Replay: the 12 base shots use `--replay-interval` 3600 s (nothing scripted happens), so they are
  deterministic from the sample. The clock is live (it is checked to advance), so its text and the "N s ago" values
  differ between runs.
- `after-replay-strips-desktop-dark.png`: replay interval 2 s; captured the moment the scripted subagent row
  (`label_threads`) appears (about 12 s in), while its new-row flash is running.
- Transport: if Chromium refuses `http://` pages (seen in the agent sandbox), `tools/render.py` routes requests to
  the same server through Playwright and replaces `EventSource` with a shim fed from the server's real stream.
  The run prints which transport it used.

## Files

| File | View | Theme | Width | Notes |
|---|---|---|---|---|
| strips-desktop-dark.png | Strips | dark | 1440 | replay paused |
| strips-desktop-light.png | Strips | light | 1440 | replay paused |
| strips-phone-dark.png | Strips | dark | 390 | replay paused |
| wall-desktop-dark.png | Wall | dark | 1440 | replay paused |
| wall-desktop-light.png | Wall | light | 1440 | replay paused |
| wall-phone-dark.png | Wall | dark | 390 | replay paused |
| lanes-desktop-dark.png | Lanes | dark | 1440 | replay paused |
| lanes-desktop-light.png | Lanes | light | 1440 | replay paused |
| lanes-phone-dark.png | Lanes | dark | 390 | replay paused |
| mail-desktop-dark.png | Mail | dark | 1440 | replay paused |
| mail-desktop-light.png | Mail | light | 1440 | replay paused |
| mail-phone-dark.png | Mail | dark | 390 | replay paused |
| after-replay-strips-desktop-dark.png | Strips | dark | 1440 | replay 2 s, subagent just appeared |
| running-strips-desktop-dark.png | Strips | dark | 1440 | `--scenario long-tool`: the second trade `running Bash 2m 1Xs` |
| running-wall-desktop-dark.png | Wall | dark | 1440 | same |
| running-lanes-desktop-dark.png | Lanes | dark | 1440 | same |
| running-lanes-phone-dark.png | Lanes | dark | 390 | same |
| running-strips-phone-dark.png | Strips | dark | 390 | same |
| context-lanes-desktop-dark.png | Lanes | dark | 1440 | `--scenario context`: tokens / limit from the v2 reference |
| context-lanes-desktop-light.png | Lanes | light | 1440 | same |
| context-lanes-phone-dark.png | Lanes | dark | 390 | same |
| lanes-1h-desktop-dark.png | Lanes, 1 h | dark | 1440 | replay paused; `/api/history` from the sample history |
| lanes-6h-desktop-dark.png | Lanes, 6 h | dark | 1440 | same |
| lanes-24h-desktop-dark.png | Lanes, 24 h | dark | 1440 | same |
| history-desktop-dark.png | History, 7 d | dark | 1440 | `--moment history --history-week` (synthetic week, see the root README) |
| history-desktop-light.png | History, 7 d | light | 1440 | same |
| history-phone-dark.png | History, 7 d | dark | 390 | same; checked for no horizontal scroll |
| history-1h-desktop-dark.png | History, 1 h | dark | 1440 | same |
| history-6h-desktop-dark.png | History, 6 h | dark | 1440 | same |
| history-24h-desktop-dark.png | History, 24 h | dark | 1440 | same |
| history-reset-desktop-dark.png | History, Since reset | dark | 1440 | same |
| strips-awaiting-desktop-dark.png | Strips | dark | 1440 | item 7, `--awaiting` (the merged awaiting sample) |
| strips-awaiting-desktop-light.png | Strips | light | 1440 | same |
| strips-awaiting-phone-dark.png | Strips | dark | 390 | same |
| wall-awaiting-desktop-dark.png | Wall | dark | 1440 | same |
| wall-awaiting-desktop-light.png | Wall | light | 1440 | same |
| wall-awaiting-phone-dark.png | Wall | dark | 390 | same |
| lanes-awaiting-desktop-dark.png | Lanes, 15 m | dark | 1440 | same |
| lanes-awaiting-desktop-light.png | Lanes, 15 m | light | 1440 | same |
| lanes-awaiting-phone-dark.png | Lanes | dark | 390 | same |
| lanes-awaiting-6h-desktop-dark.png | Lanes, 6 h | dark | 1440 | same; the band turns red at 07:40 |
| mail-waits-desktop-dark.png | Mail, `#/mail/msg-0412` | dark | 1440 | same; who is waiting on whom (ledger) |
| mail-waits-desktop-light.png | Mail | light | 1440 | same |
| mail-waits-phone-dark.png | Mail | dark | 390 | same; the graph as a list |
| history-awaiting-desktop-dark.png | History, 7 d | dark | 1440 | `--awaiting --moment history --history-week`: owed bands from the sample owed spans |
| history-awaiting-desktop-light.png | History, 7 d | light | 1440 | same |
| history-awaiting-phone-dark.png | History, 7 d | dark | 390 | same |
| history-awaiting-24h-desktop-dark.png | History, 24 h | dark | 1440 | same |

Every item 7 capture waits for its chips, bands or graph and is checked for no horizontal page scroll.
