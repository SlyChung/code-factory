# factory-fleet-monitor (mod)

A small, content-free Claude Code mod (a plugin whose JavaScript hooks run inside Claude Code) that
reports one agent's state to the fleet-monitor collector. It is loaded into every agent's session by
`bin/factory-up` when `launcher.plugin_dirs` names it (`"<kit>/monitor/mod"`).

## What it sends (wire protocol v1.4)

Newline-delimited UTF-8 JSON, every object `{"v":1,"event":...,"session":"<id>"}`, at most 4096 bytes a line.
**Every line carries `session`** (random 24 hex per process, `[A-Za-z0-9_-]`, <= 64 chars), because requests are
independent. Only these events and fields:

| event | fields (besides `v`, `event`, `session`) |
| :- | :- |
| `hello` | `agent`, `model` (`Opus`/`Sonnet`/`Haiku`/`Fable`, omitted if unrecognised), `start: true` (v1.4: on the hello owed for the session's real start, after `session.start`, until the collector accepts one; never on a hello re-sent after a 409 or a refused send, so a collector restart is no session start) |
| `ping` | none; about every 60 s while the session lives |
| `state` | `working` / `idle` / `waiting`; `loop` (v21.5, only with `waiting`, when the prompt is a subagent's): `idle` or `working`, what the main loop itself is |
| `tool` | tool NAME only (<= 64 chars); optional `subagent` (v1.2) = the id of the subagent whose loop made the call; `call` (v1.3) = this module's own sequence number for the call (1, 2, 3 ...; never the engine's `tool_use_id`); `resume: true` (v1.3) only on a call still in flight that is re-sent after a refused send (see Transport); `activity` (v1.4) = what the call was spent on, one of `mail`, `spec`, `code`, `tests`, `review`, `setup`, `orientation`, `startup`, `other` (see "Activities"); `did: true` (v17.9) when the call wrote a file outside a `handled/` folder, sent a letter or a message, or ran `git commit`, `merge` or `push` (`lib/activity.js` `didSomething`: the path and the command are compared and dropped, only the flag is sent) |
| `tool_done` | (v1.3) `call` of a call whose `tool.call` hook has settled (answered or failed); optional `subagent`. Nothing about the result |
| `task` | `title` (<= 80 chars, control chars stripped), `done`, `total`; optional `subagent` (v1.2): that subagent's own task list |
| `context` | `context_pct` 0-100, `tokens.input`, `tokens.output` (session totals); v1.4: `tokens.cache_read` and `tokens.cache_write` (the cache reads and writes, apart: `input` is then the uncached input only; v1.3 folded them into input), and a `context` line after each main-loop request, so the collector can give a request's tokens to the call before it; optional `subagent` (v1.2): that subagent's own usage, never added to the parent's. v1.3: `context_tokens` (the live window's input tokens: `session.measure`'s `context.tokens`), `context_limit` + `context_limit_kind` (`compaction` or `window`, see "Context limit"); `context_pct` is then tokens / limit (capped at 100), and absent while tokens are unknown |
| `subagent_start` / `subagent_stop` | `subagent` id, `name` (the agent TYPE, e.g. `Explore`); `subagent_start` also carries `task` = the subagent's `description` from `$.agent.list()` (cleaned, <= 80 chars). That description is the only subagent text ever sent |
| `rate_limit` | (v1.3, stage 4) `window: 'seven_day'`, `pct` (0-100, one decimal), optional `resets_at` (ISO): the account's weekly usage as the engine reports it (`session.measure` / `$.session.usage()` `rateLimits`, the `seven_day` entry only; `five_hour` and spend limits are not sent). Sent when the figure or the reset time changes, and with hello after a refused send |
| `bye` | none; also at a `/clear` (v19.2): the cleared session ends, and the next line, under a new id, gets the 409 that sends the new session's hello with `start: true`, its totals from nothing |

Any event (v17.8): `dropped`, the session's count of lines the whitelist refused so far (cumulative, 1 or more). It
rides the next line that can be sent after a refusal, and every `context` line after it; a session with none never
sends it. A session's running totals (`tokens.*`) are bounded at 10^12, as the collector bounds them; `MAX_TOKENS`
(10^8) bounds only `context_tokens` and `context_limit`.

Every message passes a whitelist validator (`lib/messages.js`); keys outside the table cannot be encoded.

### Activities (v1.4, v15 K2)

Each tool call is given one category inside the session, and only the category is sent. `lib/activity.js` compares
the call's path or command with the folders in `FACTORY_ACTIVITY_PATHS` (a JSON object `bin/factory-up` builds from
factory.toml: the agent's type and folder, the kit, the mail folder and its run queue, the vault, every crew
repository, and the agent's own `CLAUDE.md` and overlay), then drops it; `lib/extract.js` is still the only place the
event is read, and nothing of the path leaves it.

| activity | the call |
| :- | :- |
| `mail` | reads and writes in the mail folder; `SendMessage`; a command naming the mail folder |
| `spec` | reads and writes in the vault; a command naming it |
| `code` | an edit in a crew repository, outside its tests |
| `tests` | an edit in a repository's tests (`tests/`, `test/`, `__tests__/`, `test_*.py`, `*_test.py`, `*.test.js` ...); a command that runs a test runner (`pytest`, `python -m unittest`, `node --test`, `npm test`, `make test` ...) |
| `review` | every call of the inspector, and of a trade's `review` subagent, but its mail |
| `setup` | reads and writes in the run-request queue; a command that builds or checks an environment (`conda`, `pip install`, `factory check` ...) |
| `orientation` | a read of a crew repository's files, or of a folder holding one (the collector moves a turn's orientation to `code` or `tests` when an edit lands in the same turn) |
| `startup` | the session's calls until the first one that is not a read of its own rules (its `CLAUDE.md`, its overlay, the kit's `agents/` and `method/`) |
| `other` | anything else |

With no map (or one that does not parse), a call's category comes from the tool alone (`mail` for `SendMessage`,
`tests` and `setup` from the command, else `other`); every call is still sent.

### Context limit (v1.3)

`session.measure` gives `context.tokens` and `context.window` (the model's window). The agents run to per-agent
compaction windows (400k; 500k on some agents), which can be smaller than the window. The engine exposes that window through
`$.session.usage({ breakdown: 'summary' })` (`summary` estimates locally and sends no request; `full` is never used):
`context.breakdown.rawMaxTokens` is "the model's limit, or a smaller compaction window", and
`breakdown.autocompactSource` says which (`auto` = the model's own limit; `env`, `settings`, `clientdata`, `experiment`,
`model-default`, `unknown-model` name a compaction window). The mod reads ONLY those two fields of the breakdown (never
its categories, memory-file paths, tools, agents, skills or grid) and sends:

- `context_limit` = `rawMaxTokens`, `context_limit_kind: 'compaction'` when the source names a compaction window;
- `context_limit_kind: 'window'` when the source is `auto`, and `context_limit` = `context.window` when there is no
  breakdown at all (or the call fails).

It is read at `session.start` (so a fresh agent shows `— / 400k` before its first response) and again only when
`session.measure` reports a different model window (a `/model` switch). A subagent row gets the main loop's limit (the
compaction window is the process's, from the environment or settings; a subagent definition's own lower
`autoCompactWindow` is not visible to the mod) and its latest request's input tokens.

## What it never sends

Arguments, paths, commands, prompt text, model responses, tool results, the cwd, the plugin path,
notification text, transcript paths. The hook code copies a fixed handful of fields out of each event
(`lib/extract.js`) and the rest of the mod never sees the event. The only free text is a todo/task item's
own title (what the harness shows as the task), cut to 80 characters.

## Behaviour rules

- Every hook returns `next(e)` untouched; none answers, rewrites, delays or throws. Work is queued and done off the chain.
- `tool.check` is never hooked.
- Reads no files, spawns no processes. Failed sends are silent; the queue is bounded (64, oldest dropped); retry backoff 1, 2, 4, 8, 16, 30 s (cap).
- Agent name: `FACTORY_AGENT` (set by `bin/factory-up`) if it is a roster stem, `^[a-z][a-z0-9_]{0,63}$`; else the first path component of the session cwd relative to the root (`daemons/<x>` gives `<x>`), if it is a stem and not `monitor`. Otherwise the mod is **completely silent** (no request is made). The root is `$.plugin.root` minus `/monitor/mod`. The mod keeps no roster: a stem the factory does not have is refused by the collector (400 on its `hello`) and gets no row.
- Socket: `FACTORY_MONITOR_SOCKET` (set by `bin/factory-up` from `monitor.socket`, expanded, when `monitor.enabled`), else `$XDG_RUNTIME_DIR/factory-monitor/mod.sock`, else `~/.local/state/factory-monitor/mod.sock` (must fit ~100 bytes).

## Transport: HTTP over the Unix socket (accepted by the coordinator; collector converted to v1.1)

The mod environment has no Node and no raw socket. The only route to a Unix socket is
`$.http.fetch(url, { socketPath })`: one HTTP request per call. Each batch of NDJSON lines is sent as
`POST http://factory-monitor/v1/events` (the host name is never checked; the socket is the address), `content-type: application/x-ndjson`, body <= 64 KB and <= 200 lines
(larger batches are split into several requests), each line <= 4096 bytes. There is no persistent
connection; identity is the `session` on every line.

| status | meaning / mod action |
| :- | :- |
| 204 (any 2xx) | accepted |
| 409 (`need hello`) | collector does not know the session (e.g. restarted): `hello` + current `state`/`task`/`context` (+ live subagents, + calls still in flight as `tool` with `resume: true`) are sent at once, in the same pump, ahead of the unsent lines. If the request that already started with `hello` gets 409, it backs off instead of spinning |
| 400 / 411 / 413 / other 4xx | that batch is dropped, never resent |
| 5xx / network failure / socket absent | silent; bounded queue (256, oldest dropped) kept; the next send restarts with `hello` + state |

**Delivery does not rely on `$.clock.after` (stage 1).** The controller pumps the transport at the end of every hook
event, so what is queued goes out from the event path: `session.start` alone sends `hello` + `state` (`idle`), so a fresh
or idle agent appears at once, and after ANY refused or failed send the next hook event re-sends `hello` + the current
state first, then the queue. While sends keep failing, an event-driven retry is made at most once per second
(`RETRY_FLOOR_MS`, measured on `$.clock.now()`), so a burst of tool calls is not a burst of failing requests. One
request is in flight at a time; lines that arrive meanwhile go in a follow-up pass. The backoff timer (1, 2, 4, 8, 16,
30 s) is still armed after a failure, as a best-effort extra path only: if a timer cannot fetch, nothing depends on it.
A running call whose own `tool` line is still queued is not also listed as `resume`.

Keepalive: after init the mod arms a `$.clock.after(60000)` timer that sends `ping` and re-arms itself
(stopped after `bye`). Fallback: on every hook event, if 60 s or more have passed since the last ping
(`$.clock.now()`), a `ping` is queued. Whether the timer path can call `$.http.fetch` after its hook has returned
is UNVERIFIED (the types only call a timer callback "one `clock.after` dispatch"). If it cannot, the fallback is
what keeps a session alive, and an IDLE session (no hook events) will not send pings and will time out at the collector
(it still appears at once, from `session.start`). A session with a tool call in flight is given 30 minutes at the
collector instead of 5 (collector `RUNNING_TIMEOUT`), because one long tool produces no hook event until it ends.

## Loading it

`bin/factory-up` exports `CLAUDE_CODE_PLUGIN_DIRS` from `launcher.plugin_dirs` (colon-separated; `<kit>/...` is inside
the kit), with `FACTORY_AGENT` and `FACTORY_MONITOR_SOCKET`, in the command each agent's tmux session runs.
Layout is the required one: `.claude-plugin/plugin.json`, `hooks/hooks.json` -> `./register.js`,
`lib/*.js`. `package.json` (`"type":"module"`, no dependencies) exists so `node --test` can import the same files.
`claude plugin validate mod/` passes (one warning: no author).

## Events and fields used (source: `claude-code.d.ts` written by Claude Code 2.1.296's plugin-authoring skill)

Read from the declaration file, `/tmp/claude-1000/bundled-skills/2.1.296/<hash>/plugin-authoring/types/claude-code.d.ts`
(the engine writes it when the skill loads; later it is also laid in `<mod>/.claude-plugin/types/`).

| hook | fields read | used for |
| :- | :- | :- |
| `session.start` | none | init; hello + state are sent at once |
| `session.end` | `reason` | `bye`; on `clear` (v19.2) a `bye` and a new session id: totals from nothing, a start hello owed |
| `turn.start` | v21.5: `agentId` | state `working` (main loop) |
| `turn.step` | `agentId` of the step; the RESULT's `usage` counts only (a streaming hook that forwards every chunk and the result untouched) | subagent tokens and context; v1.4: the main loop's tokens per request |
| `turn.complete` | `agentId`, `usage.{input_tokens,output_tokens,cache_read_input_tokens,cache_creation_input_tokens}` | state `idle` (main loop); the turn's tokens only when none of its requests was counted from `turn.step` |
| `session.measure` | `context.percent`, `context.window`, `context.tokens` | `context_pct`, `context_tokens`; a new window re-reads the limit |
| `tool.call` | `tool`, `agentId`; v1.4: `file_path`, `path`, `notebook_path` and `command`, compared with the activity map inside `lib/extract.js` and dropped; `todos[].{content,status}` for TodoWrite; `subject`, `taskId`, `status` for TaskCreate/TaskUpdate; TaskCreate result `result.task.{id,subject}`. The hook now awaits `next(e)` for every tool (to see the call end) and hands its result, or its rejection, back unchanged; nothing of the result is read except TaskCreate's `result.task.{id,subject}` as before | `tool` event (with `call`), `tool_done` when `next(e)` settles, task title and counts |
| `classic.PermissionRequest` | none | state `waiting` |
| `classic.PermissionDenied` | none | `waiting` back to `working` |
| `classic.Notification` | `notification_type` (`permission_prompt`, `elicitation_dialog` = waiting; `idle_prompt` = idle) | state |
| `classic.SubagentStart` / `SubagentStop` | `agent_id`, `agent_type` | `subagent_*` |

Env read via `$.env.get` (literals): `FACTORY_AGENT`, `FACTORY_MONITOR_SOCKET`, `FACTORY_ACTIVITY_PATHS` (v1.4), `XDG_RUNTIME_DIR`, `HOME`.
Other `$` calls: `$.agent.list` (subagent description, type, status), `$.session.cwd`, `$.session.model`,
`$.session.usage({ breakdown: 'summary' })` (v1.3: `context.window`, `breakdown.rawMaxTokens`, `breakdown.autocompactSource` only), `$.plugin.root`, `$.http.fetch`, `$.clock.after`, `$.clock.now`.

## Not available / different from the protocol's assumptions

- No raw socket (see above).
- (Corrected for the installed build.) Events inside a subagent's loop carry `agentId`, the same id as `classic.SubagentStart`'s `agent_id`, and `$.agent.list()` gives its `description`, `type`, `status` and `parentId`. So subagent tool calls, task lists and usage ARE attributed (protocol v1.2 `subagent` field), and `subagent_start` carries the description as `task`.
- A subagent nested under another is sent flat (its own id; no parent is sent). An `agentId` that `$.agent.list()` does not name (engine forks such as compaction) is never sent.
- Removal: `SubagentStop` sends `subagent_stop`; so does a status of `completed`, `failed` or `killed` (or the list no longer naming a row it named before), checked on hook events (at most once a second), after a subagent's `turn.complete` (plus one recheck 2 s later) and on each ping. The collector also drops a subagent with no event of its own for the session timeout.
- A subagent's tokens are summed from its `turn.step` usage (one request each) and, for a turn with no step seen, from `turn.complete`; they never enter the parent's count. Its `context_pct` is its latest request's input size over the main loop's context window (`session.measure`, else 200000): an estimate, since the subagent's own model window is not known.
- Data rule: never sent are the Agent call's `prompt`, any argument, result or answer. `mod/test/subagents.test.js` fails if a wire line carries `prompt`, a `description` key, or text from any argument.
- Token counts (v1.4) come from `turn.step`, one request at a time, for the main loop as for a subagent; `turn.complete` adds a turn's usage only when none of its steps was seen.
- Calls in flight (v1.3) are forgotten when the main loop's turn completes (a background tool returns at once, so none
  can still be running), when their subagent row ends (no `tool_done` is sent for a removed row), and past 64 at once
  (oldest first).
- Weekly usage (stage 4): `$.session.usage().rateLimits` and `session.measure`'s `rateLimits` carry `{kind:'seven_day', percentUsed, resetsAt}` (also `five_hour`). The `seven_day` entry's `percentUsed` and `resetsAt` are now sent as v1.3 `rate_limit` (nothing else of the rate limits); the collector prefers it over the usage meter while a session reports it.

## Tests

`cd mod && node --test` (node:test, no npm; `node --test mod/test/` from the repo root also works). Stub host with a virtual clock, plus a reference collector (HTTP on a Unix socket in a temp dir, `test/_server.js`) returning 204/409/400/411/413 and enforcing the 64 KB / 200 line / 4096 byte limits.

## Not verified

Never run inside Claude Code. Unverified: that a promise continuation of the dispatch chain (where every send now
starts) may call `$.http.fetch` after the hook returned (the same is already assumed for `$.session.cwd` etc. at init); that a `$.clock.after` timer may call `$.http.fetch` / `$.clock.now` after the hook returned (the 60 s ping; fallback above); that `$.http.fetch` with `socketPath` works to a collector socket;
that a `$` call made from a `clock.after` timer after the hook returned is allowed to run; that
`classic.PermissionRequest` fires for every permission dialog; behaviour at `session.end` (the final flush is not awaited, so `bye` may not leave before exit);
whether an organization's web-fetch policy refuses the request; hot reload re-init. Also unverified for subagents: that a `turn.step` hook written as an async generator (`yield* next(e)`) loads under `claude plugin validate` and the engine and adds no latency; that `$.agent.list()` already names a subagent when `SubagentStart` fires; the `status` values a background or interrupted subagent actually reaches.
