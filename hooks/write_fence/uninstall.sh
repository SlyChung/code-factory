#!/usr/bin/env bash
# uninstall.sh -- put back the settings.json files that install.sh backed up.
#
# For each agent: show a diff of the current file against its settings.json.fence-bak, restore
# the backup over it, delete the backup. A directory with no backup is reported and skipped (an
# install that stopped part-way leaves some without one); it is an error if none has a backup.
# Stops on the first error. ELIOT_ROOT overrides the tree, as in install.sh.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ELIOT_ROOT="${ELIOT_ROOT:-$(cd "$HERE/../.." && pwd)}"

DIRS=(orchestrator inspector parsers pipelines trunk daemons/dragoman graph _claude_docs/_claude_docs)

restored=0
for d in "${DIRS[@]}"; do
  file="$ELIOT_ROOT/$d/.claude/settings.json"
  backup="$file.fence-bak"
  if [ ! -f "$backup" ]; then echo "== $d  no backup, skipped"; continue; fi
  echo "== $d  $file"
  diff -u "$file" "$backup" || true
  cp -p "$backup" "$file"
  rm "$backup"
  restored=$((restored + 1))
done

[ "$restored" -gt 0 ] || { echo "ERROR: no backups found; nothing was changed" >&2; exit 1; }
echo
echo "Restored $restored of ${#DIRS[@]} settings files. Each session must be restarted to drop the hook."
