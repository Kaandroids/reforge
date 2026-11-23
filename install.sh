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

# The phase gate is a PreToolUse hook in the user's settings.json. It finds the
# Reforge project from the edited file's path, so it works in every project and
# does nothing outside Reforge projects.
gate_hook() {  # gate_hook add|remove
  python3 - "$1" "$claude_dir/settings.json" "$claude_dir/skills/reforge/scripts/gate.py" <<'PY'
import json, shutil, sys
from pathlib import Path
action, settings, gate = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
marker = "reforge/scripts/gate.py"
data = {}
if settings.exists():
    try:
        data = json.loads(settings.read_text() or "{}")
    except json.JSONDecodeError as e:
        sys.exit(f"error: {settings} is not valid JSON ({e}); fix it and run again")
pre = data.setdefault("hooks", {}).setdefault("PreToolUse", [])
kept = [m for m in pre if not any(marker in h.get("command", "") for h in m.get("hooks", []))]
if action == "add":
    kept.append({"matcher": "Write|Edit|MultiEdit",
                 "hooks": [{"type": "command", "command": f'python3 "{gate}"'}]})
if kept == pre:
    sys.exit(0)
if settings.exists():
    shutil.copy(settings, settings.with_name(settings.name + ".reforge-backup"))
data["hooks"]["PreToolUse"] = kept
if not kept:
    del data["hooks"]["PreToolUse"]
if not data["hooks"]:
    del data["hooks"]
settings.parent.mkdir(parents=True, exist_ok=True)
settings.write_text(json.dumps(data, indent=2) + "\n")
print(("added    " if action == "add" else "removed  ") + f"phase gate hook in {settings}")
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
