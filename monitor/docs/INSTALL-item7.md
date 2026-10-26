# Install: item 7, letters awaiting a reply

For the agents of a factory that turns on letters awaiting a reply. Do the steps in order; each names its owner. Run
every command from the kit's `monitor/` folder unless a step says otherwise.

What ships: the collector reads the **header lines** of letters in every mailbox under the correspondence folder and
their `handled/` (not the frozen folder, not the broadcast mailbox), and the page shows who is waiting on a letter
reply. It writes nothing new except owed spans in the history store. **No mod change.**

The commands below use four values from `factory.toml`. Set them once in the shell:

```sh
PORT=8766                    # monitor.port
COOKIE=<slug>_monitor        # monitor.cookie_name
OWNER=<owner.mailbox>        # the owner's mailbox
C=<project.root>/<layout.correspondence>
```

---

## 1. the monitor's owner: test

```sh
node --test tests/
(cd mod && node --test)
python3 -m unittest discover -s tests -p 'test_*.py'
```

Expected: `# fail 0` from both node runs, and `OK` from Python, with one skip at most: the render test, which needs
Playwright. `python3` must be 3.11 or later.

## 2. inspector: review the collector before it runs live

Review:

| File | Functions |
|---|---|
| `collector/letters_source.py` | `read_headers`, `_may_be_header`, `_take` (what is read: at most 40 lines / 8 KB, 256-byte reads, stops at the first non-header line, no symlinks); `sender_of`, `ask_of`, `targets`, `names_letter`, `Letter` (what is kept); `LettersSource._mailboxes`, `_entries`, `_letters` (which folders and files); `scan`, `_judge`, `_verdict`, `status`, `owed_mail_ids`, `find_loops` |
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
- `test_letters_fixtures`: the package's fixtures, translated to the tests' toy factory, give exactly `expected.json`
  and `expected-all.json`.

Expected: every test `ok`. Reply to the monitor's owner and the owner with approved or the findings.

## 3. vault: update the collector's Outside the Fence entry

In the Outside the Fence register you keep, replace the fleet monitor collector entry's reads and writes with this
text, unchanged but for the date:

```
Fleet monitor collector (monitor/collector)
Reads: the header lines of letters in every folder under the correspondence folder and their handled/, except the frozen folder and the broadcast mailbox.
Writes: owed spans in the history store.
Approved by the owner <date>.
```

Keep the entry's other lines as they are (the history store's own entry, the meter, the socket). Tell the owner when
done.

## 4. the owner: restart the collector

Only after steps 2 and 3. Stop the running collector (SIGTERM; it flushes the history and exits) and start it again:

```sh
tmux kill-session -t "$(python3 collector/collector.py --print-tmux-session)"
tools/factory-monitor.sh
```

The correspondence folder comes from `layout.correspondence`; give `--correspondence DIR` only to override it. Leave
`--awaiting-mailboxes` out (default: every mailbox).

Expected, two lines:

```
serving on http://localhost:PORT (bound 127.0.0.1); meter ...; socket ...; history ...; letters N mailboxes, M letters; health ...; handled POST disabled
open http://localhost:PORT/login#<token>
```

`letters` must read `N mailboxes, M letters`, not `no correspondence directory`. Open the login link through the SSH
tunnel as before (it is a new token).

## 5. the owner: verify, live

Put the new token into a shell variable without echoing it:

```sh
read -rs TOKEN
```

**a. The expected chips appear.** The collector's own view and an independent scan of the same files must agree:

```sh
curl -s -H "Host: localhost:$PORT" -b "$COOKIE=$TOKEN" "http://127.0.0.1:$PORT/api/snapshot" | python3 -c '
import json, sys
s = json.load(sys.stdin)
print("sources.letters:", s["sources"].get("letters"))
for a in s["agents"]:
    for e in a.get("awaiting", []):
        print(a["id"], "->", e["to"], e["count"], e["since"])'
python3 -B -c '
import sys; sys.path.insert(0, "collector")
import factory_site, letters_source, usage_source
factory_site.use(factory_site.from_config(factory_site.load_config(None)))
tz = usage_source.display_tz()[0]
r = letters_source.LettersSource(sys.argv[1], tz).scan()
for a, rows in sorted(r["awaiting"].items()):
    for e in rows:
        print(a, "->", e["to"], e["count"], e["since"])' "$C"
```

Expected: `sources.letters` shows `ok: True`, and both lists have the same lines (order may differ). On the page every
listed agent shows a chip `awaiting <to> · <age>` in Strips, Wall and Lanes, and Mail shows "Who is waiting on whom".

**b. Moving a letter into `handled/` clears its chip within one poll interval (30 s).** Use a throwaway mailbox and a
roster agent as the sender (`A`, any stem from `[agents.*]`):

```sh
A=<a roster agent>
mkdir -p "$C/item7_install_check/handled"
printf '**From:** %s\n**Asking for:** an install check\n' "$A" > "$C/item7_install_check/2026-10-12-$A-install-check.md"
sleep 35
curl -s -H "Host: localhost:$PORT" -b "$COOKIE=$TOKEN" "http://127.0.0.1:$PORT/api/snapshot" | grep -c item7_install_check
mv "$C/item7_install_check/2026-10-12-$A-install-check.md" "$C/item7_install_check/handled/"
sleep 35
curl -s -H "Host: localhost:$PORT" -b "$COOKIE=$TOKEN" "http://127.0.0.1:$PORT/api/snapshot" | grep -c item7_install_check
rm -r "$C/item7_install_check"
```

Expected: the first count is `1` (the agent shows `awaiting item7_install_check · …` on the page), the second is `0`
(the chip is gone).

**c. `/api/snapshot` contains no subject outside the owner's mailbox:**

```sh
curl -s -H "Host: localhost:$PORT" -b "$COOKIE=$TOKEN" "http://127.0.0.1:$PORT/api/snapshot" | python3 -c '
import os, re, sys
snap = sys.stdin.read()
root, skip = sys.argv[1], set(sys.argv[2:])
rx = re.compile(r"^\*\*Subject:\*\*\s*(.+)$", re.I)
n = hits = 0
for box in os.listdir(root):
    if box in skip:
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
print("subjects outside the owner mailbox:", n, "found in the snapshot:", hits)' "$C" "$OWNER" <layout.frozen> <layout.broadcast>
```

Expected: `found in the snapshot: 0`. The check prints counts only, never a subject. Then `unset TOKEN`.

## 6. Roll back

The owner, to turn the feature off without changing the code: restart the collector (step 4) with `--no-awaiting`.

Expected: the startup line reads `letters off`, and a new login link. The history file keeps its `owed` table;
the collector ignores it while the feature is off, so nothing needs deleting.
