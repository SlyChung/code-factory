# Open questions

Questions the owner has parked to decide later. One entry each: what is open, what the kit does until he
decides, and what the answer would change. **An answer closes the entry:** move it to Closed with the date
and the answer, and log the change in PROGRESS.

## Open

### Q1 · What the `an inspection` stem means (raised M3, 2026-10-25)

**The conflict.** ELIOT's mail protocol defined `an inspection` as a request "from the orchestrator or
vault" to certify something against its spec. The 10-12 inspector role, and the kit's inspector charter, say
the inspector samples merged work and **nobody directs its sampling**. Both cannot be true.

**Until decided:** `mail/PROTOCOL.md` reads it as information from the vault or the owner that the inspector
may use when choosing its sample; never a direction, never a gate. The mailroom still recognises the stem and
still refuses to send it (unchanged).

**The options put to the owner:**
1. **Information only** (the draft's reading, above).
2. **A direction:** the vault or the orchestrator may ask for a named change to be inspected; the inspector
   charter gains an exception to "nobody directs your sampling".
3. **Retire it:** nobody sends it; the protocol drops it, and the mailroom's stem list changes too (a
   behaviour change, so M6 at the earliest).

**What the answer touches:** `mail/PROTOCOL.md` (the stem table), possibly `agents/inspector/charter.md`,
and for option 3 `mailroom/mailroom.py` and `tests/test_method_mail.py` (the stems must match).

### Q3 · `git rm` of a settings file passes the fence (raised M2, confirmed M4)

**What happens.** The scanner reads `git rm <path>` as a change to the repository root, never as deleting
the named file, so the settings rule never fires: an agent could delete its own `.claude/settings.json`.
Confirmed against the kit's scanner, read-only (M4). Plain `rm` of the same file is caught.

**Until decided:** unchanged (M4 is "behaviour unchanged"). **Default if approved:** the scanner reports
`git rm`'s operands as deletes, so the fence judges each one; the suite gains the cases. A tightening.

### Q4 · The live fence refuses some commands whose only "writes" are inside quoted text (raised M2, M4)

**What happens.** Three times the live fence refused a command because text inside a quoted heredoc or a
`python3 -c` string read as a redirect, a command substitution or an `rm`. Nothing ran each time.

**What M4 found.** The live `hook.py` and scanner are byte-identical to the seeded copies. Fed the same
command text in isolation, the kit's scanner reports no write at all. So the cause is outside the text as
I can reconstruct it (the exact payload the harness passes, or the working directory). Not reproduced, so
not fixed.

**M5: a reproducing shape.** A quoted heredoc (`python3 - <<'EOF'`) whose body held a shell script as
Python string text, including `case "$1 $2" in`, was refused `[UNRESOLVED]`: "the command name `$1` is
computed at run time". So the live scanner reads a quoted heredoc's body as commands. The next step is to
feed that shape to the kit's scanner in a test.

**Until decided:** nothing changes; the millwright writes such text with the Write and Edit tools.
**Default:** capture the exact payload of the next live refusal (the hook would need to log it, which is a
change to the live fence and the owner's), then fix in the kit's scanner with a test.

### Q5 · The mailroom's poke types the caller's text into a terminal (F4; noted M6, 2026-10-25)

**What happens.** After filing a letter, the mailroom types `New mail from <sender>: <subject> -- <path>`
into the recipient's tmux pane with `send-keys -l`, then Enter. The subject is the caller's text: a design
session's words arrive in an agent's prompt as if typed there. `-l` stops key names from being read, but not
the words themselves.

**Until decided:** unchanged (M6 is "no behaviour change"). **Default if approved:** the poke names only the
path (`New mail: correspondence/<box>/<file>`), which the agent then reads as a letter; the subject stays in
the file. One function in `mailroom/mailroom.py`, a test, and the same change in `fleet-agent-new`'s poke.

### Q6 · Serving the monitor over Tailscale (noted M6, 2026-10-25)

**Today:** the collector binds `127.0.0.1` and is viewed over an SSH tunnel, behind a login token printed
once on the owner's terminal. **The option:** `tailscale serve` in front of it (HTTPS on the tailnet, no
tunnel), keeping the bind and the token. That's a change to a running service and the machine's network
setup, so it's the owner's call, and the tailnet name stays instance config (`public_hosts`-style), never
in the kit. Not built.

### Q8 · Only the fence is pinned per factory (noted M7c, 2026-10-26)

**What happens.** `factory apply kit vN` pins the release's `hooks/` into each factory's `<tools_dir>/hooks`,
and the dispatcher runs the fence from there. The drain and the status line still run from the kit checkout
(`{{hooks}}` in the settings templates). Two factories that share one checkout and run different releases
therefore run their own fence but the checkout's drain and status line: whichever release was applied last.

**Until decided:** unchanged. Only the fence is pinned, as M7c asked. **The option:** `{{hooks}}` points at
the pin, so every hook a factory runs is its own release's. The cost: a factory that hasn't run
`factory apply` yet would have no drain until it does, so `factory init` would have to pin too. Its
settings would change, so existing agents would get it through a release manifest.

## Closed

- **Fix orders' stem** (M3, 2026-10-25): the inspector's fix order to the orchestrator is `a work package`,
  beside the vault's tasks and the orchestrator's work orders. The owner.
- **Q2 · Who may write the fence's policy** (M4 → closed M5, 2026-10-25): settled by the BRIEF, which
  withdraws the orchestrator's old right to change the fence. Nobody writes `factory.toml`, the kit's
  `hooks/`, the installed `fence.hook_dir` or the update window; the orchestrator keeps only other agents'
  settings and roots. Changes to the fence arrive as kit releases, installed by the owner (`fleet-apply kit`).
- **Q7 · The monitor's design package** (M6 → closed M7, 2026-10-25): The owner chose to remove
  `monitor/design/` from the kit. The tests and the sample server read invented samples in
  `monitor/samples/` (35 files, 0 deny-list hits); the 53 renders that showed real names are deleted and
  made on demand; the deny-list scan covers all of `monitor/`; the history sweep drops both from every commit.
