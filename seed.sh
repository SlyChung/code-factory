#!/usr/bin/env bash
# seed.sh: copy the code factory's parts into this folder, once.
#
# Run it ON THE SERVER, not over the network drive:
#   bash ~/Projects/ELIOT/factory/seed.sh            dry run: lists what it would copy, changes nothing
#   bash ~/Projects/ELIOT/factory/seed.sh --apply    copies, scans, commits, then adds mailroom/ and monitor/
#
# It copies; it never moves or edits a source. The fleet keeps running from the originals.
# It never pushes. Pushing to GitHub is your step, after you've looked at the result.
#
# Overrides, if a source lives somewhere else:
#   MAILROOM_SRC=/path/to/mailroom  MONITOR_SRC=/path/to/monitor  BIN_SRC=/path/to/bin  bash seed.sh --apply

set -euo pipefail

FACTORY="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ELIOT="$(dirname "$FACTORY")"
VAULT="$ELIOT/_claude_docs/_claude_docs"
MAILROOM_SRC="${MAILROOM_SRC:-$HOME/mailroom}"
MONITOR_SRC="${MONITOR_SRC:-$ELIOT/monitor}"
BIN_SRC="${BIN_SRC:-$HOME/bin}"

APPLY=0
[[ "${1:-}" == "--apply" ]] && APPLY=1

# source|destination (destination relative to this folder).
# A source ending in / is a directory; its contents are copied into the destination directory.
COPIES=(
  # hooks
  "$ELIOT/_tools/write_fence/|hooks/write_fence/"
  "$ELIOT/_tools/enforcement_hook/bash_scan.py|hooks/write_fence/bash_scan.py"
  "$ELIOT/_tools/drain-inbox.sh|hooks/drain_inbox/drain-inbox.sh"
  # no install-drain-hook.sh exists: write_fence/install.sh installs the drain. Its only tests sit in the WO folder.
  "$ELIOT/orchestrator/work/usage-gate/tests/test_drain_inbox.py|hooks/drain_inbox/tests/test_drain_inbox.py"
  "$VAULT/tools/capcheck.py|hooks/capcheck/capcheck.py"
  "$VAULT/tools/hooks/pre-commit|hooks/capcheck/pre-commit"
  # agents: today's charters and settings, as the starting point for each base
  "$VAULT/CLAUDE.md|agents/vault/charter.md"
  "$VAULT/.claude/settings.json|agents/vault/settings.json"
  "$VAULT/_roots/orchestrator.md|agents/orchestrator/charter.md"
  "$ELIOT/orchestrator/.claude/settings.json|agents/orchestrator/settings.json"
  "$VAULT/_roots/inspector.md|agents/inspector/charter.md"
  "$ELIOT/inspector/.claude/settings.json|agents/inspector/settings.json"
  "$VAULT/_roots/pipelines.md|agents/trade/charter.md"
  "$ELIOT/pipelines/.claude/settings.json|agents/trade/settings.json"
  "$VAULT/_roots/sandman.md|agents/specialist/charter.md"
  "$ELIOT/daemons/sandman/.claude/settings.json|agents/specialist/settings.json"
  "$VAULT/_roots/README.md|agents/roots-README.md"
  # method
  "$VAULT/01 Method/shared/How the Fleet Works.md|method/How the Fleet Works.md"
  "$VAULT/01 Method/shared/Failure Modes.md|method/Failure Modes.md"
  "$VAULT/01 Method/shared/Testing.md|method/Testing.md"
  "$VAULT/01 Method/shared/Fleet Naming.md|method/Fleet Naming.md"
  "$VAULT/03 Registers/shared/What You May Do Without Asking.md|method/What You May Do Without Asking.md"
  "$VAULT/_roots/CODE_STYLE_V3.md|method/CODE_STYLE_V3.md"
  # mail
  "$ELIOT/correspondence/README.md|mail/PROTOCOL.md"
  # bin
  "$BIN_SRC/eliot-up.sh|bin/eliot-up.sh"
  "$BIN_SRC/eliot-agents.sh|bin/eliot-agents.sh"
  "$ELIOT/orchestrator/work/fleet-ops/|bin/fleet-ops/"
)

# Never copied, whatever a directory holds.
EXCLUDES=(--exclude='.git' --exclude='__pycache__' --exclude='.venv' --exclude='*.env' --exclude='.env*'
          --exclude='./data' --exclude='*.log' --exclude='node_modules' --exclude='.pytest_cache'
          # hand-made backups (git keeps history now), the gate's live meter, the mailroom's instance config
          --exclude='*.orig' --exclude='*.bak' --exclude='*-bak' --exclude='usage/meter.json' --exclude='mailroom.json')

# Copy a directory's contents, leaving out EXCLUDES. tar is on every machine; rsync isn't.
copy_dir() { mkdir -p "$2"; (cd "$1" && tar -cf - "${EXCLUDES[@]}" .) | (cd "$2" && tar -xf -); }

say()  { printf '%-9s %s\n' "$1" "$2"; }
fail() { printf 'STOP      %s\n' "$1" >&2; exit 1; }

command -v tar >/dev/null || fail "tar is not installed"
command -v git   >/dev/null || fail "git is not installed"

if [[ $APPLY -eq 1 ]] && git -C "$FACTORY" rev-parse --verify HEAD >/dev/null 2>&1; then
  fail "this folder already has commits; the seed runs once. Nothing was changed."
fi

echo "factory  $FACTORY"
echo "eliot    $ELIOT"
[[ $APPLY -eq 1 ]] && echo "mode     apply" || echo "mode     dry run (add --apply to copy)"
echo

# 1. Copy
missing=0
for pair in "${COPIES[@]}"; do
  src="${pair%%|*}"; dst="${pair#*|}"
  if [[ ! -e "$src" ]]; then
    say MISSING "$src"; missing=$((missing+1)); continue
  fi
  say copy "${src#$ELIOT/} -> $dst"
  if [[ $APPLY -eq 1 ]]; then
    mkdir -p "$FACTORY/$(dirname "$dst")"
    if [[ -d "$src" ]]; then copy_dir "$src" "$FACTORY/$dst"
    else cp -p "$src" "$FACTORY/$dst"; fi
  fi
done

# The usage gate has no known path yet: list candidates, copy nothing.
echo
echo "usage gate: candidates to add to COPIES by hand (nothing copied):"
find "$ELIOT/_tools" "$HOME/.claude" -maxdepth 3 -type f \( -iname '*usage*' -o -iname '*meter*' \) \
  ! -path '*/projects/*' 2>/dev/null | sed 's/^/          /' || true

for src in "$MAILROOM_SRC" "$MONITOR_SRC"; do
  if [[ -d "$src/.git" ]]; then say subtree "$src (history kept)"
  elif [[ -d "$src" ]];   then say copy "$src (not a git repo: plain copy, no history)"
  else say MISSING "$src"; missing=$((missing+1)); fi
done

echo
echo "$missing missing. Fix a path with the overrides at the top, or edit COPIES."
[[ $APPLY -eq 1 ]] || exit 0

# 2. Scan: refuse before anything is committed.
scan() {
  local bad=0
  # Files that should never be in a repository.
  while IFS= read -r f; do say SECRET? "file name: ${f#$FACTORY/}"; bad=1; done < <(
    find "$FACTORY" -path "$FACTORY/.git" -prune -o -type f \( -name '*.env' -o -name '.env*' -o -name '*.pem' \
      -o -name '*.key' -o -name 'id_rsa*' -o -name 'id_ed25519*' -o -iname '*token*' \) -print)
  # Common credential shapes.
  while IFS= read -r f; do say SECRET? "content: ${f#$FACTORY/}"; bad=1; done < <(
    grep -rIlE --exclude-dir=.git --exclude=seed.sh \
      'BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{36}|github_pat_|sk-ant-|xox[baprs]-|AKIA[0-9A-Z]{16}' "$FACTORY" || true)
  # The mailroom's own secrets, wherever they might be pasted. Values are never printed.
  for envf in "$MAILROOM_SRC/mailroom.env" "$MAILROOM_SRC/.env"; do
    [[ -r "$envf" ]] || continue
    while IFS='=' read -r _ val; do
      val="${val%\"}"; val="${val#\"}"
      [[ ${#val} -ge 16 ]] || continue
      while IFS= read -r f; do say SECRET? "mailroom secret value in: ${f#$FACTORY/}"; bad=1; done < <(
        grep -rIlF --exclude-dir=.git -- "$val" "$FACTORY" || true)
    done < <(grep -E '^[A-Za-z_]+=' "$envf")
  done
  if command -v gitleaks >/dev/null; then
    gitleaks dir "$FACTORY" --redact >/dev/null 2>&1 || gitleaks detect --no-git -s "$FACTORY" --redact >/dev/null 2>&1 \
      || { say SECRET? "gitleaks found something: run it by hand to see"; bad=1; }
  fi
  return $bad
}

echo
echo "scanning before the first commit"
scan || fail "possible secrets above. Remove them, delete .git if one was made, and run --apply again."

# 3. Commit the copies.
cd "$FACTORY"
[[ -d .git ]] || git init -q -b main
git add -A
git commit -q -m "seed: copy the factory's parts as they were on $(date +%F)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
say commit "$(git rev-parse --short HEAD) seed"

# 4. Mailroom and monitor, with history where they have it.
bring_in() {
  local src="$1" prefix="$2"
  [[ -d "$src" ]] || return 0
  if [[ -d "$src/.git" ]]; then
    local branch; branch="$(git -C "$src" rev-parse --abbrev-ref HEAD)"
    git subtree add -q --prefix="$prefix" "$src" "$branch"
    say subtree "$prefix <- $src ($branch)"
  else
    copy_dir "$src" "$prefix"
    git add -A "$prefix"
    git commit -q -m "seed: copy $prefix (no history; the source is not a git repo)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
    say copy "$prefix <- $src"
  fi
}
bring_in "$MAILROOM_SRC" mailroom
bring_in "$MONITOR_SRC"  monitor

# 5. Scan again, now including what the subtrees brought.
echo
echo "scanning the whole tree"
if ! scan; then
  echo
  echo "Possible secrets came in with mailroom/ or monitor/. Nothing is pushed."
  echo "To start over: rm -rf $FACTORY/.git, delete the copied folders, fix, and run --apply again."
  exit 1
fi
if command -v gitleaks >/dev/null; then
  gitleaks git "$FACTORY" --redact >/dev/null 2>&1 || gitleaks detect -s "$FACTORY" --redact >/dev/null 2>&1 \
    || echo "gitleaks flagged something in the imported history: run it by hand before pushing."
fi
# Without gitleaks, still look through every imported commit for the same credential shapes. Names commits, never values.
hist="$(git -C "$FACTORY" log -p --all --format='commit %h' -- . ':(exclude)seed.sh' \
  | grep -E '^commit |BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{36}|github_pat_|sk-ant-|xox[baprs]-|AKIA[0-9A-Z]{16}' \
  | awk '/^commit /{c=$2; next} {print c}' | sort -u || true)"
if [[ -n "$hist" ]]; then
  echo "$hist" | sed 's/^/SECRET?   history: /'
  echo "Possible secrets in imported history. Nothing is pushed; look at those commits before going on."
  exit 1
fi
say clean "history: $(git -C "$FACTORY" rev-list --all --count) commits scanned"

echo
echo "Seeded. Nothing was pushed. Next, when you're happy with it:"
echo "  gh repo create code-factory --private --source $FACTORY --push"
echo "  (or: git remote add origin git@github.com:<you>/code-factory.git && git push -u origin main)"
