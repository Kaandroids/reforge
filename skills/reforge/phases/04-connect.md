# Phase 4: Connect

Make sure Claude Code can do the work that follows: the tools, logins,
permissions, services and MCP servers the new project needs are installed,
authenticated and reachable from this machine. What is needed follows from
the decisions so far; nothing is assumed.

This phase is interactive and runs in the main session.

Output, under `<docs_dir>`:

```
connections.md                   what is needed, why, and how it is checked
phases/04-connect/README.md      review page
```

## Ground rules

- **Never handle credentials.** Logins, tokens and passwords are entered by
  the user. Give them the exact command to run, prefixed with `!` so its
  output lands in the conversation, for example `! gh auth login`.
- **Ask before changing the machine.** Installing a tool (`brew install ...`),
  adding an MCP server (`claude mcp add ...`) or writing settings happens
  only after the user's yes, each time.
- **Least privilege.** Prefer accounts and roles that can reach dev and
  staging only. Production is deployed by CI, not from this machine.
- **No secrets in documents.** Name the profile, account or variable, never
  its value.

## 1. Start from the handoff

Read `phases/03-plan/HANDOFF.md`, `architecture.md`, `roadmap.md` and the
accepted project ADRs.

## 2. Derive what is needed

From the decisions, list every connection the next phases need:

- **Version control:** `tool:git`, `gh-auth`, and the new project's
  repository with admin rights when the delivery workflow will set branch
  protection (`gh-repo:<owner/name>:admin`). If the new project has no
  remote yet, note it: Platform creates it.
- **Build and test:** the language toolchain at the versions the ADRs name
  (`tool:java>=21`, `tool:mvn`, `tool:node>=20`, ...), `docker-daemon` when
  tests or images need it.
- **Infrastructure:** the cloud CLI and credentials (`aws-identity:<profile>`,
  `gcloud-auth`, `az-account`), the IaC tool, `kubectl-context` when the
  platform is Kubernetes. If Architecture left the provider open, mark these
  as decided in Platform and leave them out for now.
- **Tracker:** `gh-repo:<tracker_repo>` when issues live on GitHub.
- **MCP servers** that help: for example GitHub, the error tracker, the
  cloud provider's. Each is optional unless a phase depends on it.
- **Environment variables** the build or tools read (`env:<NAME>`).

Show the list as a table with why each is needed and whether it is
required. Ask the user to confirm, add or remove. Record the answer as a
history entry. Write `connections.md`.

## 3. Check

Run `python3 <skill dir>/scripts/doctor.py <workspace>`.
It prints one line per connection: `ok`, `FAIL` (required) or `warn`
(optional), with what to do.

## 4. Set up what is missing

Go through the failures one at a time, in the order: tools, logins,
permissions, MCP servers.

- **A tool:** propose the install command with the version; run it after
  the user's yes.
- **A login:** give the user the `!` command. Wait for them; then check again.
- **Permissions:** say which right is missing and who can grant it.
- **An MCP server:** propose the `claude mcp add` command; run it after the
  user's yes. Authentication is the user's, through `/mcp`.

When the user prefers to skip something optional, record it. A required
connection cannot be skipped; if the user cannot provide it, ask whether to
change the decision that needs it, which means reopening the phase that made
it.

Run the check again until every required connection passes.

## 5. Permissions for Build

Propose the commands Build will run often (the build, the tests, the
linter, `git` and `gh` in the new project) as a Claude Code allowlist, so the
work is not interrupted by prompts. Include what the user's reviews need
(`gh pr view`, `gh pr edit`, `gh pr comment`, `gh label create`, and
`gh api repos/<owner>/<repo>/pulls` for line comments) and, when the system
has a user interface, what the end-to-end check runs (starting the
application, for example `docker compose`, and the browser tests). With the user's yes, write them to the
new project's `.claude/settings.local.json` and make sure the new project's
`.gitignore` ignores that file. Describe the list in `connections.md`.
Leave `gh pr merge` out for now: Platform decides who merges and adjusts
the list.

## 6. Write the review page

Write `phases/04-connect/README.md` from `templates/phase-review.md`: what is
connected, through which accounts, what was skipped and why, and the doctor's
output as of now. Set the phase to `in review` and render the review page.

## Approval

Follow `phases/approval.md`. The gate refuses the approval while a required
connection fails. The handoff goes from Connect to Platform:

- **Goal of the next phase:** the infrastructure architecture, the delivery
  workflow and the platform itself (skeleton, CI/CD, environments, IaC,
  observability) in the new project.
- **What to read:** `connections.md`, `architecture.md`, the accepted ADRs.

## Adding a connection later

Any later phase that decides on a new tool or service adds its row to
`connections.md`, with the decision that needs it, and follows steps 3 and 4
for that row before using it.

## Checking before every later phase

From Platform on, every `/reforge:start` runs the doctor before doing anything
else. If a required connection fails, stop and help the user restore it:
logins expire, daemons stop.
