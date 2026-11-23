#!/usr/bin/env bash
# Installs Reforge for the current user by linking it into the Claude Code
# config directory. Updating is `git pull` in this repository.
#
#   ./install.sh              install
#   ./install.sh --uninstall  remove the links

set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
claude_dir="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"

links=("skills/reforge")
for agent in "$repo"/agents/*.md; do
  [ -e "$agent" ] && links+=("agents/$(basename "$agent")")
done

# Two hooks in the user's settings.json: the phase gate (PreToolUse), and the
# approval intent recorder (UserPromptSubmit). Both find Reforge workspaces on
# their own and do nothing elsewhere.
gate_hook() {  # gate_hook add|remove
  python3 - "$1" "$claude_dir/settings.json" "$claude_dir/skills/reforge/scripts" <<'PY'
import json, shutil, sys
from pathlib import Path
action, settings, scripts = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
hooks = [("PreToolUse", "Write|Edit|MultiEdit", "gate.py"),
         ("UserPromptSubmit", None, "intent.py")]
data = {}
if settings.exists():
    try:
        data = json.loads(settings.read_text() or "{}")
    except json.JSONDecodeError as e:
        sys.exit(f"error: {settings} is not valid JSON ({e}); fix it and run again")
before = json.dumps(data, sort_keys=True)
all_hooks = data.setdefault("hooks", {})
for event, matcher, script in hooks:
    marker = f"reforge/scripts/{script}"
    entries = [m for m in all_hooks.get(event, [])
               if not any(marker in h.get("command", "") for h in m.get("hooks", []))]
    if action == "add":
        entry = {"hooks": [{"type": "command", "command": f'python3 "{scripts}/{script}"'}]}
        if matcher:
            entry = {"matcher": matcher, **entry}
        entries.append(entry)
    if entries:
        all_hooks[event] = entries
    else:
        all_hooks.pop(event, None)
if not all_hooks:
    data.pop("hooks", None)
if json.dumps(data, sort_keys=True) == before:
    sys.exit(0)
if settings.exists():
    shutil.copy(settings, settings.with_name(settings.name + ".reforge-backup"))
settings.parent.mkdir(parents=True, exist_ok=True)
settings.write_text(json.dumps(data, indent=2) + "\n")
print(("added    " if action == "add" else "removed  ") + f"Reforge hooks in {settings}")
PY
}

uninstall() {
  for rel in "${links[@]}"; do
    dst="$claude_dir/$rel"
    if [ -L "$dst" ] && [ "$(readlink "$dst")" = "$repo/$rel" ]; then
      rm "$dst"
      echo "removed  $dst"
    fi
  done
  gate_hook remove
}

install() {
  for rel in "${links[@]}"; do
    src="$repo/$rel"
    dst="$claude_dir/$rel"
    mkdir -p "$(dirname "$dst")"
    if [ -e "$dst" ] && [ ! -L "$dst" ]; then
      echo "error: $dst exists and is not a link; move it away and run again" >&2
      exit 1
    fi
    ln -sfn "$src" "$dst"
    echo "linked   $dst -> $src"
  done
  gate_hook add
  echo
  echo "Done. Restart Claude Code, open a project and run: /reforge"
}

case "${1:-}" in
  --uninstall) uninstall ;;
  "") install ;;
  *) echo "usage: $0 [--uninstall]" >&2; exit 2 ;;
esac
