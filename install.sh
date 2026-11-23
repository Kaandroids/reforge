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

uninstall() {
  for rel in "${links[@]}"; do
    dst="$claude_dir/$rel"
    if [ -L "$dst" ] && [ "$(readlink "$dst")" = "$repo/$rel" ]; then
      rm "$dst"
      echo "removed  $dst"
    fi
  done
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
  echo
  echo "Done. In Claude Code, open a project and run: /reforge"
}

case "${1:-}" in
  --uninstall) uninstall ;;
  "") install ;;
  *) echo "usage: $0 [--uninstall]" >&2; exit 2 ;;
esac
