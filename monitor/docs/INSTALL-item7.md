# Install: item 7, letters awaiting a reply

For the agents on the server. Do the steps in order; each names its owner. Run every command from the root of the
server's eliot-monitor checkout (the one pipelines merges into) unless a step says otherwise.

What ships: the collector reads the **header lines** of letters in every mailbox under `correspondence/` and their
`handled/` (not `_frozen/`, not `everybody/`), and the page shows who is waiting on a letter reply. It writes nothing new
except owed spans in the history store. **No mod change.**

---

## 1. pipelines: test, merge, push

```sh
git fetch origin main feat/item7-awaiting
git switch main
git pull --ff-only origin main
git tag -f pre-item7 main
git merge-base --is-ancestor 9d62f2e main && echo "set two is on main" || echo "set two is NOT on main"
```

If it prints `set two is NOT on main`, this merge also brings set two (Lanes spans, History, protocol v1.3), because
PRs 2 to 4 were merged into their stack branches, not into main. Tell inspector before step 2: it then also reviews the
mod sections of SlyChung/eliot-monitor#2 and SlyChung/eliot-monitor#4 before the mod loads into any agent.

Test the branch:

```sh
git switch --detach origin/feat/item7-awaiting
node --test tests/*.test.js
(cd mod && node --test)
python3 -m unittest discover -s tests -p 'test_*.py'
```

Expected: `# fail 0` from both node runs (170 and 71 tests pass), and `OK (skipped=1)` from Python (291 tests; the skip is
the render test, which needs Playwright). `python3` must be 3.10 or later.

Merge, test again, push:

```sh
git switch main
git merge --no-ff origin/feat/item7-awaiting -m "Merge feat/item7-awaiting: letters awaiting a reply (item 7)"
node --test tests/*.test.js && (cd mod && node --test) && python3 -m unittest discover -s tests -p 'test_*.py'
git push origin main
```

Expected: the same results, then the push succeeds. Do not restart the collector; the owner does that in step 4.

## 2. inspector: review the collector diff before it runs live

```sh
git diff 5208453 origin/feat/item7-awaiting -- collector/
```

`5208453` is the set-two tip this branch starts from, so the diff is item 7 only. Review:

| File | Functions |
|---|---|
| `collector/letters_source.py` (new) | `read_headers`, `_may_be_header`, `_take` (what is read: at most 40 lines / 8 KB, 256-byte reads, stops at the first non-header line, no symlinks); `sender_of`, `ask_of`, `targets`, `names_letter`, `Letter` (what is kept); `LettersSource._mailboxes`, `_entries`, `_letters` (which folders and files); `scan`, `_judge`, `_verdict`, `status`, `owed_mail_ids`, `find_loops` |
| `collector/collector.py` | `App.__init__` (letters part), `App._asking`, `App.messages`, `App.poll_letters`, `App.poll_once`, `App.snapshot` (`sources.letters`), `Handler.do_GET` (`/api/mail/{id}` adds `asks`), `build_parser` (`--correspondence`, `--awaiting-mailboxes`, `--no-awaiting`), `main` (startup line: counts only) |
| `collector/agent_ingest.py` | `_Rec.__init__` (`awaiting`), `Fleet._agent_obj`, `Fleet.set_awaiting` |
| `collector/history_store.py` | `SCHEMA_VERSION`, `_schema` (table `owed`), `_recover`, `record_owed`, `prune`, `load_rows`, `query` (`owed`) |

The privacy tests that prove headers-only and no leaks:

```sh
cd tests && python3 -m unittest -v test_collector_letters.HeadersOnly test_collector_letters.WireContent test_letters_fixtures
```

- `HeadersOnly`: stops at the first non-header line; at most 40 lines; bytes read never exceed the header block plus
  one 256-byte read, and never 8 KB; unchanged letters are not read again; what is kept holds no subject, ask or body.
- `WireContent`: letters carrying canaries in body, subject, `Asking for`, `Decision needed`, file name and path;
  none appears in `/api/snapshot`, `/events`, stderr (including the request log and a failing scan), the real
  process's stdout/stderr, or the history file.
- `test_letters_fixtures`: the package's fixtures give exactly `expected.json` and `expected-all.json`.

Expected: every test `ok`. Reply to pipelines and the owner with approved or the findings.

## 3. vault: update the collector's Outside the Fence entry

In the Outside the Fence register you keep, replace the fleet monitor collector entry's reads and writes with this
text, unchanged:

```
Fleet monitor collector (eliot-monitor/collector)
Reads: the header lines of letters in every folder under correspondence/ and their handled/, except _frozen and everybody.
Writes: owed spans in the history store.
Approved by the owner 2026-10-11.
```

Keep the entry's other lines as they are (the history store's own entry, the meter, the socket). Tell the owner when done.

## 4. The owner: restart the collector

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
tools/start-collector.sh <the options from pgrep, unchanged> --correspondence "$(cd .. && pwd)/correspondence"
```

`--correspondence` is the new option. `$(cd .. && pwd)/correspondence` is the default (`<ELIOT>/correspondence`, next to
the `--mail-dir` default); if the old options include `--eliot-root R`, use `--correspondence R/correspondence` instead.
Leave `--awaiting-mailboxes` out (default: every mailbox).

Expected, two lines:

```
serving on http://localhost:8765 (bound 127.0.0.1); meter ...; socket ...; history ...; letters N mailboxes, M letters; handled POST disabled
open http://localhost:8765/login#<token>
```

`letters` must read `N mailboxes, M letters`, not `no correspondence directory`. Detach with `Ctrl-b d`, then open the
login link through the SSH tunnel as before (it is a new token).

## 5. The owner: verify, live

Put the new token into a shell variable without echoing it:

```sh
read -rs TOKEN
```

**a. The expected chips appear.** The collector's own view and an independent scan of the same files must agree:

```sh
curl -s -H 'Host: localhost:8765' -b "eliot_monitor=$TOKEN" http://127.0.0.1:8765/api/snapshot | python3 -c '
import json, sys
s = json.load(sys.stdin)
print("sources.letters:", s["sources"].get("letters"))
for a in s["agents"]:
    for e in a.get("awaiting", []):
        print(a["id"], "->", e["to"], e["count"], e["since"])'
python3 -B -c '
import sys; sys.path.insert(0, "collector")
import letters_source, usage_source
tz = usage_source.display_tz()[0]
r = letters_source.LettersSource(sys.argv[1], tz).scan()
for a, rows in sorted(r["awaiting"].items()):
    for e in rows:
        print(a, "->", e["to"], e["count"], e["since"])' "$(cd .. && pwd)/correspondence"
```

Expected: `sources.letters` shows `ok: True`, and both lists have the same lines (order may differ). On the page every
listed agent shows a chip `awaiting <to> · <age>` in Strips, Wall and Lanes, and Mail shows "Who is waiting on whom".

**b. Moving a letter into `handled/` clears its chip within one poll interval (30 s).** Use a throwaway mailbox:

```sh
C="$(cd .. && pwd)/correspondence"
mkdir -p "$C/item7_install_check/handled"
printf '**From:** graph\n**Asking for:** an install check\n' > "$C/item7_install_check/2026-10-12-graph-install-check.md"
sleep 35
curl -s -H 'Host: localhost:8765' -b "eliot_monitor=$TOKEN" http://127.0.0.1:8765/api/snapshot | grep -c item7_install_check
mv "$C/item7_install_check/2026-10-12-graph-install-check.md" "$C/item7_install_check/handled/"
sleep 35
curl -s -H 'Host: localhost:8765' -b "eliot_monitor=$TOKEN" http://127.0.0.1:8765/api/snapshot | grep -c item7_install_check
rm -r "$C/item7_install_check"
```

Expected: the first count is `1` (graph shows `awaiting item7_install_check · …` on the page), the second is `0` (the
chip is gone).

**c. `/api/snapshot` contains no subject outside `owner/`:**

```sh
curl -s -H 'Host: localhost:8765' -b "eliot_monitor=$TOKEN" http://127.0.0.1:8765/api/snapshot | python3 -c '
import os, re, sys
snap = sys.stdin.read()
root = sys.argv[1]
rx = re.compile(r"^\*\*Subject:\*\*\s*(.+)$", re.I)
n = hits = 0
for box in os.listdir(root):
    if box in ("owner", "_frozen", "everybody"):
        continue
    for d in (os.path.join(root, box), os.path.join(root, box, "handled")):
        if not os.path.isdir(d):
            continue
        for f in os.listdir(d):
            p = os.path.join(d, f, "README.md") if os.path.isdir(os.path.join(d, f)) else os.path.join(d, f)
            if not p.endswith(".md") or not os.path.isfile(p):
                continue
            with open(p, encoding="utf-8", errors="replace") as h:
                for line in h.read().splitlines()[:40]:
                    m = rx.match(line.strip())
                    if m and len(m.group(1).strip()) >= 8:
                        n += 1
                        hits += m.group(1).strip() in snap
print("subjects outside owner/:", n, "found in the snapshot:", hits)' "$(cd .. && pwd)/correspondence"
```

Expected: `found in the snapshot: 0`. The check prints counts only, never a subject. Then `unset TOKEN`.

## 6. Roll back

The owner, to return to the previous collector:

```sh
pgrep -af 'collector/collector.py'
kill <PID>
cd <the eliot-monitor checkout>
git switch --detach pre-item7
tools/start-collector.sh <the options from step 4, without --correspondence>
```

Expected: the startup line without a `letters` part, and a new login link. The history file keeps its new `owed` table;
the previous collector ignores it, so nothing needs deleting.

pipelines, to take item 7 off main on GitHub as well:

```sh
git switch main
git revert -m 1 --no-edit "$(git log -1 --merges --format=%H --grep='feat/item7-awaiting')"
node --test tests/*.test.js && (cd mod && node --test) && python3 -m unittest discover -s tests -p 'test_*.py'
git push origin main
```

The owner then returns the checkout to main with `git switch main` before the next restart.
