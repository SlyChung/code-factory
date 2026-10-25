#!/usr/bin/env bash
# install.sh -- add the write-fence PreToolUse hook to all eight agents' settings.json.
#
# For each agent: back the file up next to itself (settings.json.fence-bak, refusing to
# overwrite an existing backup), add ONE entry under hooks.PreToolUse and rewrite the mail
# hook's (drain-inbox.sh) absolute home path to the $HOME form, check that undoing those two
# edits gives back exactly the original JSON, then write the file and print a diff.
# The hook command is the `settings_command` in policy.json with {agent} filled in.
# Stops on the first error. `uninstall.sh` restores the backups.
#
# ELIOT_ROOT overrides the tree (for testing against a copy); default is two levels above here.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ELIOT_ROOT="${ELIOT_ROOT:-$(cd "$HERE/../.." && pwd)}"

# agent name (the --agent argument) : directory holding .claude/settings.json
AGENTS=(
  "orchestrator:orchestrator"
  "inspector:inspector"
  "parsers:parsers"
  "pipelines:pipelines"
  "trunk:trunk"
  "dragoman:daemons/dragoman"
  "graph:graph"
  "vault:_claude_docs/_claude_docs"
)

for pair in "${AGENTS[@]}"; do
  agent="${pair%%:*}"
  file="$ELIOT_ROOT/${pair#*:}/.claude/settings.json"
  backup="$file.fence-bak"

  echo "== $agent  $file"
  [ -f "$file" ]      || { echo "ERROR: $file does not exist" >&2; exit 1; }
  [ ! -e "$backup" ]  || { echo "ERROR: $backup already exists; run uninstall.sh first or move it" >&2; exit 1; }

  cp -p "$file" "$backup"
  tmp="$(mktemp "$file.XXXXXX")"

  if ! python3 - "$HERE/policy.json" "$agent" "$backup" "$tmp" <<'PY'
import copy, json, sys
policy_path, agent, source, out = sys.argv[1:5]
command = json.load(open(policy_path))["settings_command"].replace("{agent}", agent)
timeout = json.load(open(policy_path))["harness_timeout_seconds"]
original = json.load(open(source))
if any("write_fence" in h.get("command", "")
       for e in original.get("hooks", {}).get("PreToolUse", []) for h in e.get("hooks", [])):
    sys.exit("the write fence is already in this file")
import os
home = os.path.expanduser("~") + "/"
new = copy.deepcopy(original)
new.setdefault("hooks", {}).setdefault("PreToolUse", []).append(
    {"hooks": [{"type": "command", "command": command, "timeout": timeout}]})
# the mail hook's command gets the same $HOME form; no other Stop command is touched
def stop_commands(settings):
    return [h for e in settings.get("hooks", {}).get("Stop", []) for h in e.get("hooks", [])
            if "drain-inbox.sh" in h.get("command", "")]
for h in stop_commands(new):
    if h["command"].startswith(home):
        h["command"] = "$HOME/" + h["command"][len(home):]
# nothing else may change: take both edits back out and compare with the original
check = copy.deepcopy(new)
for h in stop_commands(check):
    if h["command"].startswith("$HOME/"):
        h["command"] = home + h["command"][len("$HOME/"):]
check["hooks"]["PreToolUse"].pop()
if not check["hooks"]["PreToolUse"]:
    del check["hooks"]["PreToolUse"]
if not check["hooks"] and "hooks" not in original:
    del check["hooks"]
if check != original:
    sys.exit("internal check failed: the edit changed more than the one entry")
with open(out, "w") as handle:
    json.dump(new, handle, indent=2)
    handle.write("\n")
PY
  then
    rm -f "$tmp" "$backup"
    echo "ERROR: could not edit $file; it is unchanged" >&2
    exit 1
  fi

  chmod --reference="$file" "$tmp"
  mv "$tmp" "$file"
  diff -u "$backup" "$file" || true   # diff exits 1 when the files differ; that is the point
done

echo
echo "Installed on ${#AGENTS[@]} agents. Backups are settings.json.fence-bak beside each file."
echo "Each session must be restarted to load the hook."
