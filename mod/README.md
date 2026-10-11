# eliot-fleet-monitor (mod)

A small, content-free Claude Code mod (a plugin whose JavaScript hooks run inside Claude Code) that
reports one agent's state to the fleet-monitor collector. **Status: built and unit-tested with a stub
host; NOT loaded anywhere** (independent review, WO-59, comes first).

## What it sends (wire protocol v1.2)

Newline-delimited UTF-8 JSON, every object `{"v":1,"event":...,"session":"<id>"}`, at most 4096 bytes a line.
**Every line carries `session`** (random 24 hex per process, `[A-Za-z0-9_-]`, <= 64 chars), because requests are
independent. Only these events and fields:

| event | fields (besides `v`, `event`, `session`) |
| :- | :- |
| `hello` | `agent`, `model` (`Opus`/`Sonnet`/`Haiku`/`Fable`, omitted if unrecognised) |
| `ping` | none; about every 60 s while the session lives |
| `state` | `working` / `idle` / `waiting` |
| `tool` | tool NAME only (<= 64 chars); optional `subagent` (v1.2) = the id of the subagent whose loop made the call |
| `task` | `title` (<= 80 chars, control chars stripped), `done`, `total`; optional `subagent` (v1.2): that subagent's own task list |
| `context` | `context_pct` 0-100, `tokens.input`, `tokens.output` (session totals; cache reads/writes folded into input); optional `subagent` (v1.2): that subagent's own usage, never added to the parent's |
| `subagent_start` / `subagent_stop` | `subagent` id, `name` (the agent TYPE, e.g. `Explore`); `subagent_start` also carries `task` = the subagent's `description` from `$.agent.list()` (cleaned, <= 80 chars). That description is the only subagent text ever sent |
| `bye` | none |

Every message passes a whitelist validator (`lib/messages.js`); keys outside the table cannot be encoded.

## What it never sends

Arguments, paths, commands, prompt text, model responses, tool results, the cwd, the plugin path,
notification text, transcript paths. The hook code copies a fixed handful of fields out of each event
(`lib/extract.js`) and the rest of the mod never sees the event. The only free text is a todo/task item's
own title (what the harness shows as the task), cut to 80 characters.

## Behaviour rules

- Every hook returns `next(e)` untouched; none answers, rewrites, delays or throws. Work is queued and done off the chain.
- `tool.check` is never hooked.
- Reads no files, spawns no processes. Failed sends are silent; the queue is bounded (64, oldest dropped); retry backoff 1, 2, 4, 8, 16, 30 s (cap).
- Agent name: `ELIOT_AGENT` if in {vault, orchestrator, inspector, pipelines, parsers, dragoman, sandman, trunk, graph}; else the first path component of the session cwd relative to the ELIOT root (`daemons/<x>` gives `<x>`), if in that set. Otherwise the mod is **completely silent** (no request is made). The ELIOT root is `$.plugin.root` minus `/monitor/mod`.
- Socket: `ELIOT_MONITOR_SOCKET`, else `$XDG_RUNTIME_DIR/eliot-monitor/mod.sock`, else `~/.local/state/eliot-monitor/mod.sock` (must fit ~100 bytes).

## Transport: HTTP over the Unix socket (accepted by the coordinator; collector converted to v1.1)

The mod environment has no Node and no raw socket. The only route to a Unix socket is
`$.http.fetch(url, { socketPath })`: one HTTP request per call. Each batch of NDJSON lines is sent as
`POST http://eliot-monitor/v1/events`, `content-type: application/x-ndjson`, body <= 64 KB and <= 200 lines
(larger batches are split into several requests), each line <= 4096 bytes. There is no persistent
connection; identity is the `session` on every line.

| status | meaning / mod action |
| :- | :- |
| 204 (any 2xx) | accepted |
| 409 (`need hello`) | collector does not know the session (e.g. restarted): `hello` + current `state`/`task`/`context` go at the front of the next request; unsent lines are kept. If the request that already started with `hello` gets 409, it backs off instead of spinning |
| 400 / 411 / 413 / other 4xx | that batch is dropped, never resent |
| 5xx / network failure / socket absent | silent; bounded queue (256, oldest dropped) kept; retry after 1, 2, 4, 8, 16, 30 s (cap); the next request restarts with `hello` + state |

Keepalive: after init the mod arms a `$.clock.after(60000)` timer that sends `ping` and re-arms itself
(stopped after `bye`). Fallback: on every hook event, if 60 s or more have passed since the last ping
(`$.clock.now()`), a `ping` is queued. Whether the timer path can call `$.http.fetch` after its hook has returned
is UNVERIFIED (the types only call a timer callback "one `clock.after` dispatch"). If it cannot, the fallback is
what keeps a session alive, and an IDLE session (no hook events) will not send pings and will time out at the collector.

## Loading it (the owner does this, after WO-59)

One line in `~/bin/eliot-up.sh`: `export CLAUDE_CODE_PLUGIN_DIRS=~/Projects/ELIOT/monitor/mod`
(colon-separated if others exist). It is not loaded now because the review has not happened.
Layout is the required one: `.claude-plugin/plugin.json`, `hooks/hooks.json` -> `./register.js`,
`lib/*.js`. `package.json` (`"type":"module"`, no dependencies) exists so `node --test` can import the same files.
`claude plugin validate mod/` passes (one warning: no author).

## Events and fields used (source: `claude-code.d.ts` written by Claude Code 2.1.296's plugin-authoring skill)

Read from the declaration file, `/tmp/claude-1000/bundled-skills/2.1.296/<hash>/plugin-authoring/types/claude-code.d.ts`
(the engine writes it when the skill loads; later it is also laid in `<mod>/.claude-plugin/types/`).

| hook | fields read | used for |
| :- | :- | :- |
| `session.start` | none | init (hello goes out with first flush) |
| `session.end` | `reason` | `bye` (not on `clear`) |
| `turn.start` | none | state `working` |
| `turn.step` | `agentId` of the step; the RESULT's `usage` counts only (a streaming hook that forwards every chunk and the result untouched; ignores main-loop steps) | subagent tokens and context |
| `turn.complete` | `agentId`, `usage.{input_tokens,output_tokens,cache_read_input_tokens,cache_creation_input_tokens}` | state `idle` (main loop), token session totals (input includes cache reads/writes) |
| `session.measure` | `context.percent`, `context.window` | `context_pct` |
| `tool.call` | `tool`, `agentId`; `todos[].{content,status}` for TodoWrite; `subject`, `taskId`, `status` for TaskCreate/TaskUpdate; TaskCreate result `result.task.{id,subject}` | `tool` event, task title and counts |
| `classic.PermissionRequest` | none | state `waiting` |
| `classic.PermissionDenied` | none | `waiting` back to `working` |
| `classic.Notification` | `notification_type` (`permission_prompt`, `elicitation_dialog` = waiting; `idle_prompt` = idle) | state |
| `classic.SubagentStart` / `SubagentStop` | `agent_id`, `agent_type` | `subagent_*` |

Env read via `$.env.get` (literals): `ELIOT_AGENT`, `ELIOT_MONITOR_SOCKET`, `XDG_RUNTIME_DIR`, `HOME`.
Other `$` calls: `$.agent.list` (subagent description, type, status), `$.session.cwd`, `$.session.model`, `$.plugin.root`, `$.http.fetch`, `$.clock.after`.

## Not available / different from the protocol's assumptions

- No raw socket (see above).
- (Corrected for the installed build, WO-58 follow-up.) Events inside a subagent's loop carry `agentId`, the same id as `classic.SubagentStart`'s `agent_id`, and `$.agent.list()` gives its `description`, `type`, `status` and `parentId`. So subagent tool calls, task lists and usage ARE attributed (protocol v1.2 `subagent` field), and `subagent_start` carries the description as `task`.
- A subagent nested under another is sent flat (its own id; no parent is sent). An `agentId` that `$.agent.list()` does not name (engine forks such as compaction) is never sent.
- Removal: `SubagentStop` sends `subagent_stop`; so does a status of `completed`, `failed` or `killed` (or the list no longer naming a row it named before), checked on hook events (at most once a second), after a subagent's `turn.complete` (plus one recheck 2 s later) and on each ping. The collector also drops a subagent with no event of its own for the session timeout.
- A subagent's tokens are summed from its `turn.step` usage (one request each) and, for a turn with no step seen, from `turn.complete`; they never enter the parent's count. Its `context_pct` is its latest request's input size over the main loop's context window (`session.measure`, else 200000): an estimate, since the subagent's own model window is not known.
- Data rule: never sent are the Agent call's `prompt`, any argument, result or answer. `mod/test/subagents.test.js` fails if a wire line carries `prompt`, a `description` key, or text from any argument.
- Token counts come from `turn.complete` (summed per turn), not `turn.step`; a streaming hook was avoided on purpose.
- Weekly usage: `$.session.usage().rateLimits` and `session.measure`'s `rateLimits` carry `{kind:'seven_day', percentUsed, resetsAt}` (also `five_hour`), so a mod CAN reach it. It is deliberately NOT sent: protocol v1 has no field for it.

## Tests

`cd mod && node --test` (node:test, no npm; `node --test mod/test/` from the repo root also works). Stub host with a virtual clock, plus a reference collector (HTTP on a Unix socket in a temp dir, `test/_server.js`) returning 204/409/400/411/413 and enforcing the 64 KB / 200 line / 4096 byte limits.

## Not verified

Never run inside Claude Code. Unverified: that a `$.clock.after` timer may call `$.http.fetch` / `$.clock.now` after the hook returned (the 60 s ping; fallback above); that `$.http.fetch` with `socketPath` works to a collector socket;
that a `$` call made from a `clock.after` timer after the hook returned is allowed to run; that
`classic.PermissionRequest` fires for every permission dialog; behaviour at `session.end` (the final flush is not awaited, so `bye` may not leave before exit);
whether an organization's web-fetch policy refuses the request; hot reload re-init. Also unverified for subagents: that a `turn.step` hook written as an async generator (`yield* next(e)`) loads under `claude plugin validate` and the engine and adds no latency; that `$.agent.list()` already names a subagent when `SubagentStart` fires; the `status` values a background or interrupted subagent actually reaches.
