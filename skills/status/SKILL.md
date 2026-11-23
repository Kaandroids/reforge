---
name: status
description: "Reforge: show where the project stands and link the HTML overview. Changes nothing. Use only when the user runs /reforge:status."
disable-model-invocation: true
allowed-tools: Read(/${CLAUDE_PLUGIN_ROOT}/**), Glob(/${CLAUDE_PLUGIN_ROOT}/**), Grep(/${CLAUDE_PLUGIN_ROOT}/**), Bash(python3 ${CLAUDE_PLUGIN_ROOT}/skills/reforge/scripts/*)
---

Reforge, mode `status`.

The Reforge directory is `${CLAUDE_PLUGIN_ROOT}/skills/reforge`: use this
path wherever Reforge's files write `<skill dir>`. Read
`${CLAUDE_PLUGIN_ROOT}/skills/reforge/router.md` and follow it in this mode.
