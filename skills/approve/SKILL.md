---
name: approve
description: "Reforge: approve the phase that is in review, after the user has read its review page. Use only when the user runs /reforge:approve."
disable-model-invocation: true
allowed-tools: Read(/${CLAUDE_PLUGIN_ROOT}/**), Glob(/${CLAUDE_PLUGIN_ROOT}/**), Grep(/${CLAUDE_PLUGIN_ROOT}/**), Bash(python3 ${CLAUDE_PLUGIN_ROOT}/skills/reforge/scripts/*)
---

Reforge, mode `approve`.

The Reforge directory is `${CLAUDE_PLUGIN_ROOT}/skills/reforge`: use this
path wherever Reforge's files write `<skill dir>`. Read
`${CLAUDE_PLUGIN_ROOT}/skills/reforge/router.md` and follow it in this mode.
