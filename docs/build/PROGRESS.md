# Progress

One line per finished step, newest last: `YYYY-MM-DD · milestone · what was done · any choice made`.

2026-10-25 · setup · folder, seed.sh and this doc set written by the claude_code_dev design session
2026-10-25 · M0 · fence test: write to ELIOT root refused [OUT_OF_LANE], write inside factory/ allowed; test file deleted
2026-10-25 · M0 · seed.sh dry run: 1 missing (`_tools/install-drain-hook.sh` does not exist; `write_fence/install.sh` installs the drain). Usage gate found inside `_tools/write_fence/`
2026-10-25 · M0 · seed.sh edited · dropped the installer row; added the drain's only tests (`orchestrator/work/usage-gate/tests/test_drain_inbox.py`, drain-inbox.sh there is byte-identical to live); excluded `*.orig`/`*.bak`/`*-bak` backups, the live meter `usage/meter.json` and `mailroom.json` (instance config with real hosts); added a history scan for credential shapes since gitleaks is not installed. Excludes and history scan tested in scratch; dry run now 0 missing
2026-10-25 · M0 · open with the owner: `~/mailroom` is not a git repo (no history to keep); gitleaks absent. Usage gate seeds with the fence, split out in M4
2026-10-25 · M0 · the owner: mailroom comes in as a plain copy (no history); install gitleaks before --apply; millwright runs --apply once gitleaks is on PATH
2026-10-25 · M0 · seed.sh: history scan now skips seed.sh (its own patterns would flag the seed commit); co-author trailer on its commits
2026-10-25 · M0 · `seed.sh --apply`: 4c5fc96 seed (61 files), 0448465 mailroom (plain copy, 3 files), a7d69dd monitor subtree (history kept; 45 commits in all). Pre-commit scan clean
2026-10-25 · M0 · post-import scan stopped (exit 1) on file names only: 5× `monitor/**/tokens.css`, CSS design tokens, false positive of the `*token*` rule. Ran the skipped steps by hand: history grep 0 hits over 45 commits; gitleaks (apt build, `detect` only) history 38 commits no leaks, tree no leaks. No .env, mailroom.json, meter.json, backup or settings.local.json in any commit
2026-10-25 · M0 · noted for M6/M7: `.gitignore` `*token*` would silently ignore new tokens.css files under monitor/; the CI scan needs the same exception
2026-10-25 · M0 · `.gitignore` `build/` also matched `docs/build/`, so the seed left the build docs out; anchored `/build/` and `/dist/` to the root and committed docs/build
2026-10-25 · M0 · the owner copied ~/mailroom's full set into mailroom/ (19:52): .py/.service/.example.json byte-identical to the seed; mailroom.env (git-ignored, now mode 664) and mailroom.json (instance config, real hosts) on disk only. Added mailroom.json to .gitignore; asked the owner about the env file
2026-10-25 · M0 · the owner: mailroom.env and mailroom.json stay in factory/mailroom/, never pushed (departs from the BRIEF's "instance config beside the folder, never inside"; his call). chmod 600 on the env declined; it stays 664
2026-10-25 · M0 · local guard `.git/hooks/pre-commit` refuses any staged *.env, .env*, mailroom.json, *.pem, *.key, id_rsa*, id_ed25519*, even force-added. Scratch test 5/5 pass. Not versioned (lives in .git), so a fresh clone lacks it: M7's CI deny-list must block the same names
