---
status: draft
date: <YYYY-MM-DD>
---
# <Project>: connections

<!-- What Claude Code needs on this machine to build the new project: tools,
     logins, permissions, services and MCP servers. Every later phase checks
     these first (scripts/doctor.py). This document grows: a later phase that
     decides on a new tool adds its row. Never write a secret here; name the
     profile, account or variable instead. -->

## Connections

<!-- Check is a doctor.py spec: tool:<name>[>=<version>], gh-auth,
     gh-repo:<owner/name>[:admin], aws-identity[:<profile>], gcloud-auth,
     az-account, docker-daemon, kubectl-context[:<name>], mcp:<name>,
     env:<NAME>, http:<url>. Required is yes or no. -->

| ID | Connection | Check | Required | Needed for | Decided by |
|---|---|---|---|---|---|
| C1 | | tool:git | yes | | <project ADR link or the phase> |

## Access and least privilege

<!-- Which accounts, profiles and roles Claude Code uses, and what they may
     not do. For example: deploys only to dev and staging; production is
     deployed by CI. -->

## Claude Code permissions

<!-- Commands allowed without a prompt during Build, and where that list is
     kept (the new project's .claude/settings.local.json, ignored by git). -->

## Open questions
