# Install: mail health (the Health screen)

For the agents on the server. Do the steps in order; each names its owner. Run every command from the root of the
server's eliot-monitor checkout (the one pipelines merges into) unless a step says otherwise.

What ships: a sixth screen, **Health**, and `GET /api/health`. The collector now also reads the **names and sizes** of
the letter files in every mailbox (`_frozen/` and `everybody/` included), the `**Asking for:**` line of the letters in
`owner/` (only its kind is kept), and two vault files: the Decision Log (`factory:` lines) and Moved Paths. It writes
one new thing: the open-items count per day in the history store. **No letter body is read. No mod change.**

---

## 1. pipelines: test, merge, push

```sh
git fetch origin main feat/mail-health
git switch main
git pull --ff-only origin main
git tag -f pre-mail-health main
git switch --detach origin/feat/mail-health
node --test tests/*.test.js
(cd mod && node --test)
python3 -m unittest discover -s tests -p 'test_*.py'
```

Expected: `# fail 0` from both node runs (182 and 71 tests pass) and `OK (skipped=1)` from Python (322 tests; the skip
is the render test, which needs Playwright). `python3` must be 3.10 or later.

```sh
git switch main
git merge --no-ff origin/feat/mail-health -m "Merge feat/mail-health: the Health screen (mail health)"
node --test tests/*.test.js && (cd mod && node --test) && python3 -m unittest discover -s tests -p 'test_*.py'
git push origin main
```

Expected: the same results, then the push succeeds. Do not restart the collector; the owner does that in step 5.

## 2. inspector: review the collector diff before it runs live

```sh
git diff pre-mail-health origin/feat/mail-health -- collector/ tools/health_report.js
```

| File | Functions |
|---|---|
| `collector/health_source.py` (new) | what is read: `HealthSource._mailboxes`, `_files` (names and sizes only, no symlinks, no folders inside a mailbox), `_ask_line` (item 7's `read_headers`: header block only), `_read_small` (the two vault files, no symlinks, at most 2 MB), `poll_open` (one listing of `owner/`); what is kept: `parse_name`, `Letter` (the slug is reduced to flags and a hash), `ask_kind`, `parse_moved_paths`, `parse_decision_log`; what is served: `build_days`, `select`, `document`; when: `due`, `poll`, `compute` |
| `collector/collector.py` | `App.__init__` (health part), `App.poll_health`, `App.health_doc`, `App.poll_once`, `Handler.do_GET` (`/api/health`, behind the login cookie), `build_parser` (`--vault`, `--no-health`), `main` (startup line: counts only) |
| `collector/history_store.py` | `SCHEMA_VERSION` 4, `_schema` (table `mail_open`: day, open, oldest), `record_mail_open`, `mail_opens` |

The privacy tests:

```sh
cd tests && python3 -m unittest -v test_health_source.Privacy test_health_source.RoundTrip test_collector_history.DataRule
```

- `Privacy`: only `owner/`'s letters are opened, and only their header block (two 256-byte reads at most); an unchanged
  letter is not opened again; canaries in slugs, subjects, ask lines, bodies, the Decision Log and the path never reach
  `/api/health`, the history file, stderr, or the real process's stdout and stderr.
- `RoundTrip`: a letter tree built from the package sample gives back the sample's per-day figures.
- `DataRule`: the history schema has no column that could hold text from a letter.

Expected: every test `ok`. Reply to pipelines and the owner with approved or the findings.

## 3. vault: the Outside the Fence entry, and the seven upgrades

**a.** In the Outside the Fence register, replace the fleet monitor collector entry's reads and writes with this text,
unchanged:

```
Fleet monitor collector (eliot-monitor/collector)
Reads: the header lines of letters in every folder under correspondence/ and their handled/, except _frozen and everybody (item 7).
Reads: the names and sizes of the letter files in every folder under correspondence/, _frozen and everybody included, and their handled/; the Asking for line of the letters in correspondence/owner/, kept only as its kind (mail health).
Reads: _claude_docs/_claude_docs/01 Method/shared/Decision Log.md (its factory: lines) and _claude_docs/_claude_docs/03 Registers/shared/Moved Paths.md (mail health).
Writes: owed spans and the daily open-items count in the history store.
Per the Fleet Mail Health handoff (the owner, 2026-10-12).
```

Keep the entry's other lines as they are.

**b.** Add these seven lines to `01 Method/shared/Decision Log.md`, each on its own line, anywhere in the log (the date
at the start of a line is the one used):

```
- 2026-09-28 factory: Rebuild | Rebuild: review after merge, caps, write only when blocked or done | kind: mail | moves: words, median, ack | status: in force
- 2026-09-29 factory: Write fence | Write fence installed | kind: not mail (safety) | status: in force
- 2026-10-05 factory: Usage gate | Usage gate at 87% | kind: not mail (usage) | status: in force
- 2026-10-06 factory: No reversible asks | No reversible asks to the owner; the done-or-blocked digest | kind: mail | moves: toA, decShare | status: in force
- 2026-10-07 factory: WO numbers | WO numbers in filenames; supersede instead of resend | kind: mail | moves: woFile, perWO | status: in force
- 2026-10-10 factory: Fleet move | Fleet move: names, envs, folders | kind: baseline | status: in force
- 2026-10-12 factory: Orchestrator-only WOs | Work orders only from the orchestrator; vault sends tasks | kind: mail | moves: released, plan | status: proposed
```

When the 10-12 rule is in force, change its `status: proposed` to `status: in force`. Later upgrades use the same form;
the `moves` ids are listed in `collector/README.md` ("Mail health") and `static/health-logic.js` (`METRICS`).

**c.** Check both files parse (from the eliot-monitor checkout; `V` is the vault root):

```sh
V="$(cd .. && pwd)/_claude_docs/_claude_docs"
python3 -B -c '
import sys; sys.path.insert(0, "collector")
import health_source as hs, agent_ingest
v = sys.argv[1]
ups, counts = hs.parse_decision_log(open(v + "/" + hs.DECISION_LOG, encoding="utf-8").read())
print(counts)
for u in ups: print(u["d"], u["kind"], u["status"] or "in force", u["short"], u["moves"])
print(hs.parse_moved_paths(open(v + "/" + hs.MOVED_PATHS, encoding="utf-8").read(), agent_ingest.ROSTER))' "$V"
```

Expected: `{'entries': 7, 'unknown_moves': 0, 'skipped': 0}` (more entries if the log already had `factory:` lines),
the seven lines newest first, and a map that holds at least `vault_agent → vault`, `memory_trunk → trunk`,
`dragoman_daemon → dragoman`, `sandman_daemon → sandman`. If a pair is missing, Moved Paths writes it in a form the
collector does not read (it reads `old → new` lines and `| old | new |` table rows): add it as `- old → new` and tell
the owner. Tell the owner when a, b and c are done.

## 4. pipelines: the baseline check, with and without graph (SPEC §10.5)

After step 3, on the server:

```sh
C="$(cd .. && pwd)/correspondence"; V="$(cd .. && pwd)/_claude_docs/_claude_docs"
python3 -B collector/health_source.py "$C" --vault "$V" > /tmp/health.json
python3 -B collector/health_source.py "$C" --vault "$V" --without graph > /tmp/health-no-graph.json
node tools/health_report.js /tmp/health.json /tmp/health-no-graph.json
rm /tmp/health.json /tmp/health-no-graph.json
```

Expected: two tables of counts (no letter text). Post them as a comment on the PR: they are compared with the 10-12
audit (the handoff's baselines: 134 / 118 / 102 distinct letters per working day, and so on). Working days should read
9 / 4 / 3. Differences in the ask kinds of the first two periods are expected (the audit read those by hand).

## 5. The owner: restart the collector

Only after steps 2 and 3. Find the running collector and note its options:

```sh
pgrep -af 'collector/collector.py'
```

Stop it (SIGTERM; it flushes the history and exits), using the PID from that line:

```sh
kill <PID>
```

Start the new one in tmux, so stdout stays a terminal (the login token is printed there once):

```sh
tmux new-session -s fleet-collector
cd <the eliot-monitor checkout>
tools/start-collector.sh <the options from pgrep, unchanged>
```

No new option is needed when the vault is at `<ELIOT>/_claude_docs/_claude_docs` (the default); otherwise add
`--vault <the vault root>`. The correspondence root is the existing `--correspondence` (or its default).

Expected, two lines:

```
serving on http://localhost:8765 (bound 127.0.0.1); ...; letters N mailboxes, M letters; health F letter files, 7 upgrades, A old names; handled POST disabled
open http://localhost:8765/login#<token>
```

`health` must show counts, not `no correspondence directory`; `7 upgrades` (or more) and `A old names` at least 4.
Detach with `Ctrl-b d`, then open the login link through the SSH tunnel as before (it is a new token).

## 6. The owner: verify, live

Put the new token into a shell variable without echoing it:

```sh
read -rs TOKEN
```

**a. The collector's counts agree with an independent count of the same files.** Yesterday's letter files and the open
items now:

```sh
C="$(cd .. && pwd)/correspondence"
Y=$(date -d yesterday +%F)
curl -s -H 'Host: localhost:8765' -b "eliot_monitor=$TOKEN" "http://127.0.0.1:8765/api/health?from=$Y" | python3 -c '
import json, sys
d = json.load(sys.stdin)
print("sources:", d["sources"]["mail"])
for r in d["days"]: print(r["d"], "files", r["files"], "to owner", r["toA"], "open", r["open"], "oldest", r["oldest"])'
echo "independent: files $(find "$C" -mindepth 2 -maxdepth 3 -type f -name "$Y-*.md" \( -path "$C/*/handled/*" -o ! -path "$C/*/*/*" \) | wc -l)," \
     "to owner $(find "$C/owner" -mindepth 1 -maxdepth 2 -type f -name "$Y-*.md" \( -path "$C/owner/handled/*" -o ! -path "$C/owner/*/*" \) | wc -l)," \
     "open now $(find "$C/owner" -mindepth 1 -maxdepth 1 -type f -name '*.md' ! -iname 'readme*' | wc -l)"
```

Expected: `sources` shows `'ok': True`, `'moved_paths': 'ok'`, `'decision_log': 'ok'`; yesterday's `files` and `to
owner` equal the independent counts (both are as of the last recompute, at start or 03:00), and today's `open` equals
`open now`. Days before today read `open None` until the collector has run through a day end.

**b. The screen.** Open `#/health`: the header clock reads `… · mail recomputed HH:MM` (the start time today, 03:00
from tomorrow), the window bar shows `30 d`, the upgrades list shows v1 to v7 with 10-06 selected, and the open-items
tile matches step a.

**c. No slug or ask line reaches the page's data:**

```sh
curl -s -H 'Host: localhost:8765' -b "eliot_monitor=$TOKEN" http://127.0.0.1:8765/api/health | python3 -c '
import os, re, sys
doc = sys.stdin.read()
root = sys.argv[1]
name = re.compile(r"^\d{4}-\d\d-\d\d-[a-z0-9_]+-(.{8,})\.md$")
ask = re.compile(r"^\*\*Asking for:\*\*\s*(.+)$", re.I)
slugs = hits = asks = ahits = 0
for box in os.listdir(root):
    for d in (os.path.join(root, box), os.path.join(root, box, "handled")):
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            m = name.match(f)
            if m:
                slugs += 1
                hits += m.group(1) in doc
            if box == "owner" and f.endswith(".md") and os.path.isfile(os.path.join(d, f)):
                with open(os.path.join(d, f), encoding="utf-8", errors="replace") as h:
                    for line in h.read().splitlines()[:40]:
                        a = ask.match(line.strip())
                        if a and len(a.group(1).strip()) >= 8:
                            asks += 1
                            ahits += a.group(1).strip() in doc
print("slugs:", slugs, "found:", hits, "| ask lines:", asks, "found:", ahits)' "$(cd .. && pwd)/correspondence"
unset TOKEN
```

Expected: `found: 0` twice. The check prints counts only, never a slug or an ask line.

## 7. Roll back

The owner, to return to the previous collector:

```sh
pgrep -af 'collector/collector.py'
kill <PID>
cd <the eliot-monitor checkout>
git switch --detach pre-mail-health
tools/start-collector.sh <the options from step 5, without --vault>
```

Expected: the startup line without a `health` part, and a new login link. The history file keeps its `mail_open` table;
the previous collector ignores it, so nothing needs deleting. The Decision Log lines and the fence entry can stay.

pipelines, to take mail health off main on GitHub as well:

```sh
git switch main
git revert -m 1 --no-edit "$(git log -1 --merges --format=%H --grep='feat/mail-health')"
node --test tests/*.test.js && (cd mod && node --test) && python3 -m unittest discover -s tests -p 'test_*.py'
git push origin main
```

The owner then returns the checkout to main with `git switch main` before the next restart.
