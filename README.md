# Reforge

An agentic workflow for rewriting production systems on a new tech stack and
infrastructure. Built on Claude Code skills, subagents and hooks.

Reforge moves a project through fixed phases. Each phase produces written
documentation, stops at a human approval gate, and hands off to the next phase
through files, never through conversation history.

> Status: every phase is written and covered by tests of the lint, gate and
> scripts. The phase instructions have not yet run end to end on a real
> project.

## Install

Reforge is a Claude Code plugin. In Claude Code:

```
/plugin marketplace add Kaandroids/reforge
/plugin install reforge@reforge-marketplace
```

or from a shell:

```sh
claude plugin marketplace add Kaandroids/reforge
claude plugin install reforge@reforge-marketplace
```

The plugin brings the `/reforge:reforge` command, its subagents
(`reforge:mapper`, `reforge:implementer`, ...) and two hooks: the phase gate
and the approval recorder. Both hooks do nothing outside Reforge projects.
Reforge needs `python3` (standard library only) and `git`.

Update:

```sh
claude plugin marketplace update reforge-marketplace
claude plugin update reforge@reforge-marketplace
```

then `/reload-plugins` in a running session.

**Coming from the earlier `install.sh` setup:** run `./install.sh --uninstall`
in that clone first. Otherwise the skill and agents load twice and the hooks
run twice.

## Usage

```
/reforge:reforge [path]      set up the project, or continue where it stopped
/reforge:reforge status      show the current phase
/reforge:reforge approve     approve the phase that is in review
```

On first run Reforge asks, each time with a recommended option you can
change:

1. **Sources:** where the old system is. One or more repositories or
   folders, for example a backend and a frontend. They are only read.
2. **Workspace:** where the Reforge documents live. Recommended: a new
   folder next to the sources, `<project>-reforge`.
3. **New project:** where the new system is built. Recommended: a new
   repository next to it, `<project>-next`, standalone from the start.
4. **Branches** in the repositories Reforge commits to.
5. **Language, names and the model of each subagent.**

The answers are saved in `<workspace>/.reforge.yml`. Run `/reforge:reforge` again
from the workspace, a source or the new project.

## Principles

1. **The old system's intent is the spec.** It is read from the code, the
   documentation and the history, never from running the old system: whether
   it works does not matter, what it was meant to do does.
2. **Improve, don't port.** The rewrite keeps what works, fixes defects,
   finishes what was half-built and uses the new stack to do better. Every
   change of behaviour is a recorded decision; everything else is parity.
   The target structure follows from the requirements and the stack, and the
   feature map traces every old entry point to its new home.
3. **Documentation is the product of every phase.** Nothing moves forward
   without a reviewed document.
4. **Handoffs are files.** Each phase starts with a clean context and reads only
   the previous phase's handoff and the documents it points to.
5. **Two decision records that never mix.** The history records every
   exchange between the agent and the user: what was found, what was
   proposed, what the user said, what was decided. Project ADRs record the
   decisions about the new system and belong to the new project.
6. **The new project stands alone.** The new code and its ADRs never refer to
   the Reforge workspace, so the project can be exported without it.
7. **Gates are enforced by hooks.** Approval is a file with a commit hash,
   written only after the user types `/reforge:reforge approve`; a hook blocks the
   next phase without it.
8. **No secrets leave the sources.** Documents name where a secret comes
   from, never its value; a hook blocks any write that would contain one.

## Phases

| # | Phase | Runs as | Output | Gate |
|---|---|---|---|---|
| 1 | Map | subagents (mapper, map verifier) | `as-is.md` per feature: intent and behaviour, read from code and docs | user approves the map |
| 2 | Architecture | interactive skill, designer and reviewer subagents | drivers, improvements, `to-be.md` per feature, project ADRs | user approves the architecture |
| 3 | Plan | interactive skill, planner subagents | roadmap, `plan.md` per feature agreed one by one, project ADRs; then milestones and issues in the tracker | user approves the plan |
| 4 | Connect | interactive skill | `connections.md`: tools, logins, permissions and MCP servers, checked by `doctor.py` | every required connection passes |
| 5 | Platform | interactive skill, devops subagent | infrastructure architecture, delivery workflow, skeleton, CI/CD, environments, IaC, observability | pipeline is green, user approves |
| 6 | Build | per milestone: technical design, then one worktree and pull request per issue, reviewer subagents | code, tests, design docs | each pull request reviewed and green; user approves each milestone |
| 7 | Review | parity and security reviewer subagents | parity report, cutover and rollback plan | user approves the release |

Interactive phases run in the main session because subagents cannot talk to the
user. Every phase records its progress, so `/reforge:reforge` resumes an interrupted
phase where it stopped. Every review comes with an HTML page that renders the
documents and diagrams; `/reforge:reforge` gives its link.

## Layout

The recommended layout, for an old system with two repositories:

```
Old-Backend/                source "backend" (read-only)
Old-Frontend/               source "frontend" (read-only)
project-reforge/            the workspace, its own repository
  .reforge.yml              sources, locations, branches, models
  docs/reforge/             (docs_dir)
    STATUS.md               current phase and approvals
    history/                every exchange with the user, one file each
      0001-<slug>.md
    drivers.md              requirements the design answers to (Architecture)
    improvements.md         what is fixed, improved or kept on purpose (Architecture)
    architecture.md         target system and old-to-new feature map (Architecture)
    roadmap.md              order of work and milestones (Plan)
    features/
      <feature>/
        as-is.md            intent and behaviour, written in Map
        to-be.md            target state, written in Architecture
        plan.md             issues with acceptance criteria, written in Plan
    phases/
      01-map/
        README.md           review page: the one file the user reads to approve
        progress.md         where the phase stands, for resuming
        HANDOFF.md          what the next phase reads
        APPROVAL.md         approval record
      02-architecture/
      03-plan/
        issues.md           milestones and issues created in the tracker
      06-build/
        M1.md               milestone report: pull requests, which test proves which behaviour
      07-review/
        parity.md           proof per kept behaviour and improvement
    .review/                rendered HTML review pages (ignored by git)
  .worktrees/               checkouts of the new project, one per issue (ignored by git)
project-next/               the new project (new_project), its own repository
  docs/adr/                 project ADRs (adr_dir), from Architecture on
  docs/design/              technical design per milestone (Build)
  docs/architecture/        infrastructure (Platform)
  docs/release/cutover.md   cutover and rollback plan (Review)
    README.md               index of the project's ADRs
    0001-<slug>.md
```

The workspace can also live inside a single source repository, and the new
project inside the workspace; setup offers both.

## Development

Load the plugin from a working copy for one session, and check it:

```sh
claude --plugin-dir /path/to/reforge
claude plugin validate /path/to/reforge
```

After editing, `/reload-plugins` picks up the changes. Bump `version` in
`.claude-plugin/plugin.json` for every release: installed copies update only
when it changes.

```sh
python3 -m unittest discover -s tests      # lint, gate, render and layout tests
python3 skills/reforge/scripts/lint.py <project>
python3 skills/reforge/scripts/render.py <project> [phase]
```

## This repository

```
.claude-plugin/
  plugin.json                   the plugin manifest
  marketplace.json              this repository as a marketplace with one plugin
hooks/hooks.json                the phase gate and the approval recorder
skills/reforge/
  SKILL.md                      /reforge:reforge entry point: reads state, runs a phase
  conventions.md                rules every Reforge document follows
  phases/                       instructions per phase (00-setup, 01-map, ...)
  scripts/lint.py               documentation lint (Python 3, standard library)
  scripts/gate.py               phase gate, a PreToolUse hook
  scripts/render.py             renders the documents to an HTML review page
  scripts/register.py           registers a workspace so the gate finds its sources and new project
  scripts/intent.py             records the user's /reforge:reforge approve, a UserPromptSubmit hook
  scripts/leaks.py              secret detection for the lint, the gate and issue bodies
  scripts/doctor.py             checks tools, logins, permissions and MCP servers
  templates/                    document templates
agents/                         subagents used by the phases (reforge:<name>)
tests/                          lint and gate tests, fixture project
```
