# Install: mail health (the Health screen)

For the agents of a factory that turns on mail health. Do the steps in order; each names its owner. Run every command
from the kit's `monitor/` folder unless a step says otherwise.

What ships: a sixth screen, **Health**, and `GET /api/health`. The collector also reads the **names and sizes** of the
letter files in every mailbox (the frozen folder and the broadcast mailbox included), the `**Asking for:**` line of the
letters in the owner's mailbox (only its kind is kept), and two vault files: the decision log (`factory:` lines,
`vault.decision_log`) and the moved-paths register (`vault.moved_paths`). It writes one new thing: the open-items count
per day in the history store. **No letter body is read. No mod change.**

The commands below use these values from `factory.toml`. Set them once in the shell:

```sh
PORT=8766                    # monitor.port
COOKIE=<slug>_monitor        # monitor.cookie_name
OWNER=<owner.mailbox>        # the owner's mailbox
C=<project.root>/<layout.correspondence>
V=<project.root>/<layout.vault>
```

---

## 1. the monitor's owner: test

```sh
node --test tests/
(cd mod && node --test)
python3 -m unittest discover -s tests -p 'test_*.py'
```

Expected: `# fail 0` from both node runs and `OK` from Python, with one skip at most: the render test, which needs
Playwright. `python3` must be 3.11 or later.

## 2. inspector: review the collector before it runs live

| File | Functions |
|---|---|
| `collector/health_source.py` | what is read: `HealthSource._mailboxes`, `_files` (names and sizes only, no symlinks, no folders inside a mailbox), `_ask_line` (item 7's `read_headers`: header block only), `_read_small` (the two vault files, no symlinks, at most 2 MB), `poll_open` (one listing of the owner's mailbox); what is kept: `parse_name`, `Letter` (the slug is reduced to flags and a hash), `ask_kind`, `parse_moved_paths`, `parse_decision_log`; what is served: `build_days`, `select`, `document`; when: `due`, `poll`, `compute` |
| `collector/collector.py` | `App.__init__` (health part), `App.poll_health`, `App.health_doc`, `App.poll_once`, `Handler.do_GET` (`/api/health`, behind the login cookie), `build_parser` (`--vault`, `--no-health`), `main` (startup line: counts only) |
| `collector/history_store.py` | `SCHEMA_VERSION` 4, `_schema` (table `mail_open`: day, open, oldest), `record_mail_open`, `mail_opens` |

The privacy tests:

```sh
cd tests && python3 -m unittest -v test_health_source.Privacy test_health_source.RoundTrip test_collector_history.DataRule
```

- `Privacy`: only the owner's letters are opened, and only their header block (two 256-byte reads at most); an
  unchanged letter is not opened again; canaries in slugs, subjects, ask lines, bodies, the decision log and the path
  never reach `/api/health`, the history file, stderr, or the real process's stdout and stderr.
- `RoundTrip`: a letter tree built from the sample gives back the sample's per-day figures.
- `DataRule`: the history schema has no column that could hold text from a letter.

Expected: every test `ok`. Reply to the monitor's owner and the owner with approved or the findings.

## 3. vault: the Outside the Fence entry, and the upgrades

**a.** In the Outside the Fence register, replace the fleet monitor collector entry's reads and writes with this text,
unchanged but for the names in angle brackets:

```
Fleet monitor collector (monitor/collector)
Reads: the header lines of letters in every folder under the correspondence folder and their handled/, except the frozen folder and the broadcast mailbox (letters awaiting a reply).
Reads: the names and sizes of the letter files in every folder under the correspondence folder, the frozen folder and the broadcast mailbox included, and their handled/; the Asking for line of every letter, kept only as its kind (the letters in <owner mailbox>/) and as a count of work packages and inspections from a sender the protocol does not allow (mail health; v11).
Reads: the factory: lines of the notes in <vault.decisions>, and of <vault.decision_log> and <vault.moved_paths> when they are set (mail health).
Writes: owed spans and the daily open-items count in the history store.
Approved by the owner <date>.
```

Keep the entry's other lines as they are.

**b.** Each change to how the factory works that should show on the Health screen is one line in the decision log, in
this form, anywhere in the log (the date at the start of a line is the one used):

```
- 2026-01-15 factory: Short name | What changed, in a few words | kind: mail | moves: words, median | status: in force
```

`kind` is `mail`, `baseline`, or `not mail (<what>)`; `moves` names the metrics the change is expected to move; `status`
is `in force` or `proposed` (change it when the rule takes effect). The `moves` ids are listed in `collector/README.md`
("Mail health") and `static/health-logic.js` (`METRICS`).

**c.** Check both files parse:

```sh
python3 -B -c '
import sys; sys.path.insert(0, "collector")
import factory_site, health_source as hs
config = factory_site.load_config(None)
factory_site.use(factory_site.from_config(config))
site = factory_site.SITE
ups, counts = hs.read_upgrades(sys.argv[1])
print(counts)
for u in ups: print(u["d"], u["kind"], u["status"] or "in force", u["short"], u["moves"])
if site.moved_paths:
    print(hs.parse_moved_paths(open(sys.argv[1] + "/" + site.moved_paths, encoding="utf-8").read(), site.roster))' "$V"
```

Expected: `'unknown_moves': 0, 'skipped_entries': 0`, the upgrades newest first, and (when `vault.moved_paths` is set) a map that holds every old name of an
agent (the `aliases` of its `[agents.*]` table) to its stem. If a pair is missing, the register writes it in a form the
collector does not read (it reads `old → new` lines and `| old | new |` table rows): add it as `- old → new` and tell
the owner. Tell the owner when a, b and c are done.

## 4. the monitor's owner: the baseline check, with and without one agent

After step 3 (`NAME` is the agent whose letters to leave out):

```sh
python3 -B collector/health_source.py > /tmp/health.json
python3 -B collector/health_source.py --without NAME > /tmp/health-without.json
node tools/health_report.js /tmp/health.json /tmp/health-without.json
rm /tmp/health.json /tmp/health-without.json
```

Expected: two tables of counts (no letter text), side by side for comparison with any earlier audit.

## 5. the owner: restart the collector

Only after steps 2 and 3:

```sh
tmux kill-session -t "$(python3 collector/collector.py --print-tmux-session)"
tools/factory-monitor.sh
```

The vault comes from `layout.vault` and the correspondence folder from `layout.correspondence`; give `--vault DIR` or
`--correspondence DIR` only to override them.

Expected, two lines:

```
serving on http://localhost:PORT (bound 127.0.0.1); ...; letters N mailboxes, M letters; health F letter files, U upgrades, A old names; handled POST disabled
open http://localhost:PORT/login#<token>
```

`health` must show counts, not `no correspondence directory`; `U upgrades` the number of `factory:` lines and `A old
names` the number of pairs in step 3c. Open the login link through the SSH tunnel as before (it is a new token).

## 6. the owner: verify, live

Put the new token into a shell variable without echoing it:

```sh
read -rs TOKEN
```

**a. The collector's counts agree with an independent count of the same files.** Yesterday's letter files and the open
items now:

```sh
Y=$(date -d yesterday +%F)
curl -s -H "Host: localhost:$PORT" -b "$COOKIE=$TOKEN" "http://127.0.0.1:$PORT/api/health?from=$Y" | python3 -c '
import json, sys
d = json.load(sys.stdin)
print("sources:", d["sources"]["mail"])
for r in d["days"]: print(r["d"], "files", r["files"], "to the owner", r["toA"], "open", r["open"], "oldest", r["oldest"])'
echo "independent: files $(find "$C" -mindepth 2 -maxdepth 3 -type f -name "$Y-*.md" \( -path "$C/*/handled/*" -o ! -path "$C/*/*/*" \) | wc -l)," \
     "to the owner $(find "$C/$OWNER" -mindepth 1 -maxdepth 2 -type f -name "$Y-*.md" \( -path "$C/$OWNER/handled/*" -o ! -path "$C/$OWNER/*/*" \) | wc -l)," \
     "open now $(find "$C/$OWNER" -mindepth 1 -maxdepth 1 -type f -name '*.md' ! -iname 'readme*' | wc -l)"
```

Expected: `sources` shows `'ok': True`, `'moved_paths': 'ok'`, `'decision_log': 'ok'`; yesterday's `files` and `to the
owner` equal the independent counts (both are as of the last recompute, at start or `monitor.recompute_at`), and
today's `open` equals `open now`. Days before today read `open None` until the collector has run through a day end.

**b. The screen.** Open `#/health`: the header clock reads `… · mail recomputed HH:MM` (the start time today, the
recompute time from tomorrow), the window bar shows `30 d`, the upgrades list shows the decision log's upgrades, and the
open-items tile matches step a.

**c. No slug or ask line reaches the page's data:**

```sh
curl -s -H "Host: localhost:$PORT" -b "$COOKIE=$TOKEN" "http://127.0.0.1:$PORT/api/health" | python3 -c '
import os, re, sys
doc = sys.stdin.read()
root, owner = sys.argv[1], sys.argv[2]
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
            if box == owner and f.endswith(".md") and os.path.isfile(os.path.join(d, f)):
                with open(os.path.join(d, f), encoding="utf-8", errors="replace") as h:
                    for line in h.read().splitlines()[:40]:
                        a = ask.match(line.strip())
                        if a and len(a.group(1).strip()) >= 8:
                            asks += 1
                            ahits += a.group(1).strip() in doc
print("slugs:", slugs, "found:", hits, "| ask lines:", asks, "found:", ahits)' "$C" "$OWNER"
unset TOKEN
```

Expected: `found: 0` twice. The check prints counts only, never a slug or an ask line.

## 7. Roll back

The owner, to turn the screen's data off without changing the code: restart the collector (step 5) with `--no-health`.

Expected: the startup line reads `health off`, `GET /api/health` answers 503, and a new login link. The history file
keeps its `mail_open` table; nothing needs deleting. The decision log lines and the fence entry can stay.
