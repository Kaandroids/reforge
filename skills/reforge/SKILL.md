---
name: start
description: "Reforge: rewrite an existing system as a new, standalone project through gated phases. Sets up a workspace on first run, then continues the current phase. Use only when the user runs /reforge:start."
argument-hint: "[path]"
disable-model-invocation: true
allowed-tools: Read(/${CLAUDE_PLUGIN_ROOT}/**), Glob(/${CLAUDE_PLUGIN_ROOT}/**), Grep(/${CLAUDE_PLUGIN_ROOT}/**), Bash(python3 ${CLAUDE_PLUGIN_ROOT}/skills/reforge/scripts/*)
---

Reforge, mode `start`. Starting path: `$ARGUMENTS` (empty: the current working directory).

The Reforge directory is `${CLAUDE_PLUGIN_ROOT}/skills/reforge`: use this
path wherever Reforge's files write `<skill dir>`. Read
`${CLAUDE_PLUGIN_ROOT}/skills/reforge/router.md` and follow it in this mode.
