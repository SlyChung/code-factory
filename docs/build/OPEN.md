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

**Draft 3 (V2, 2026-10-29).** The inspector no longer samples, so the protocol's line about its sample is
gone: the stem now *informs, never directs what the inspector checks, never gates*. Draft 3 gives the
orchestrator two requests to the inspector (a tests commit to accept, a task proposed done). **Until decided
they go as `a reply`,** a question the inspector answers with its verdict, so the stem list does not change.
Option 2, with the orchestrator as a sender, would fit them; option 3 would leave them on `a reply`.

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

### Q9 · Whether the vault keeps checking scripts under the read hook (raised V0, 2026-10-29)

**The conflict.** The owner chose (2026-10-29) to enforce the vault's code-blindness with an allowed list for its
Bash, since a script can read any file. The vault charter from the design package tells it to check its claims,
"that includes your own checking scripts".

**The options:** drop scripts from the vault, which checks its own pages with the file tools (one charter line
changes); or run its scripts in a sandbox that sees only the vault and the mail folder (it keeps scripts; another
root-owned kit piece, and the machine must support it).

**Until decided (default):** drop scripts; the charter change is listed at V2. **What it touches:** V2's vault
charter, V5's read hook.

**Built at V5 to the default:** the read hook holds the vault's Bash to `VAULT_COMMANDS` in
`hooks/read_fence/hook.py` (file and text commands, `git` with a list of subcommands, no interpreter, shell, `sed`,
`awk`, `xargs` or wrapper). Choosing the sandbox instead would add it to that list behind a root-owned wrapper.

### Q10 · Who commits the vault's `Conformance/` folder (raised V0, 2026-10-29)

**The conflict.** The vault is one git repository and its only editor is the vault, except `Conformance/`, which only
the inspector writes. Two agents committing to one repository collide on its index and sweep up each other's files.

**The options:** `Conformance/` is its own small repository inside the vault folder, ignored by the vault's and
committed only by the inspector (one writer per repository; `factory init` makes one more repository); or the
inspector writes and the vault's commits carry the folder (one repository; the vault commits files it didn't write,
and conformance waits for its next commit).

**Until decided (default):** its own repository. **What it touches:** V3's vault skeleton, V5's lanes. Built at V3 and V5; the v10 review asks the owner to confirm it, since the brief did not leave it open.

### Q11 · How a later task changes a frozen requirement (raised by the v10 review, 2026-10-29)

**The gap.** Requirement IDs belong to their task and tests stay forever, so a later task that changes a built
behaviour meets the old frozen test, which then reads as "broken after done". The design says only that a test that
needs changing goes back through the inspector.

**What v10 does:** nothing more than that; `method/spec-system.md` no longer states a `replaces:` field (the build had
added one nobody decided; nothing implemented it). **The option:** a task names the requirements it supersedes
(`replaces: [clock-t2-r1]`); its tests stage may change or retire those tests through the inspector, and the old
requirement is closed as replaced, not broken. **It would touch:** `method/spec-system.md`, the inspector's charter,
the trade's.

### Q12 · Whether the inspector checks every commit since the last one it saw (raised by the v10 review, 2026-10-29)

**What v10 does (the build's default, kept until decided):** on each merge poke the inspector looks at every commit
since the last one it checked in that repository and runs the tests at the newest (`agents/inspector/charter.md`,
"Every merge"), so a poke lost while its session was down is caught by the next. **The option:** it checks only the
commit the poke names. **It would touch:** the inspector's charter, one paragraph.

## Closed

- **The inspector and the vault's commits** (2026-10-29): the owner. The inspector never reads the vault's git
  history and is never poked by a vault commit; it reads a spec section's current text when it judges a task. The
  merge trigger (V7) is set on crew repositories only, and `factory apply` refuses the vault's.
- **Red suites between a tests commit and its code** (2026-10-29): the owner, option A, with the guards the
  millwright proposed. Not-yet-built requirement IDs live in a pending list beside the tests; a listed test runs as
  strictly expected to fail, so it turns red the moment it passes; a listed ID with no test is an error; the
  inspector refuses done while any of a task's IDs is listed. Built at V3 and V7.
- **How the vault's code-blindness is enforced** (2026-10-29): the owner, option A. The read hook refuses `Read`,
  `Grep` and `Glob` on crew repositories, and the vault's Bash is an allowed list; anything else is refused. Built at V5.

- **Q3 · `git rm` of a settings file passed the fence** (M2 → closed 2026-10-27, before M8): the default, on
  claude_code_dev's word for the owner. The scanner reports `git rm`'s operands as deletes (`--cached` too; with
  `-r` a folder), so the fence judges each one; a pathspec git matches itself (a quoted wildcard, `:` magic,
  `--pathspec-from-file`) is refused as unresolved, and `-n` changes nothing. Deleting a folder now judges every
  settings file, hook folder and factory file inside it first, so `git rm -r` and plain `rm -r` of a folder that
  holds a settings file are both refused. Fence suite +21 cases, 12 of them failing on the old code first.
- **Q5 · The mailroom's poke typed the caller's text into a terminal** (F4; M6 → closed 2026-10-27, before M8):
  the default, on claude_code_dev's word for the owner. The poke types `New mail: <mail folder>/<box>/<file>`
  and nothing else: the folder is the server's, the box a checked mailbox name, the file a slug. The subject stays
  in the letter. Changed in `mailroom/mailroom.py` and in `factory new`'s poke; a test for each, with shell text
  and a newline in the subject, failed on the old code first. The live `~/mailroom` is the owner's to update.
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
