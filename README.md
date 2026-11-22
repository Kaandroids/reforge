# Reforge

An agentic workflow for rewriting production systems on a new tech stack and
infrastructure. Built on Claude Code skills, subagents and hooks.

Reforge moves a project through fixed phases. Each phase produces written
documentation, stops at a human approval gate, and hands off to the next phase
through files, never through conversation history.

> Status: design in progress. The documentation templates and conventions exist;
> skills, agents and hooks are not implemented yet.

## Principles

1. **The old system is the spec.** Behaviour parity is verified with
   characterization tests, not assumed.
2. **Documentation is the product of every phase.** Nothing moves forward
   without a reviewed document.
3. **Handoffs are files.** Each phase starts with a clean context and reads only
   the previous phase's handoff and the documents it points to.
4. **Decisions are recorded.** Every significant choice becomes an ADR,
   including answers the user gives during interactive phases.
5. **Gates are enforced by hooks.** Approval is a file with a commit hash, and a
   hook blocks the next phase without it.

## Phases

| # | Phase | Runs as | Output | Gate |
|---|---|---|---|---|
| 1 | Map | subagents (mapper, map verifier) | `as-is.md` per feature, system diagram | user approves the map |
| 2 | Architecture | interactive skill | `to-be.md` per feature, ADRs | user approves the architecture |
| 3 | Plan | interactive skill | milestones and issues per feature | user approves the plan |
| 4 | Platform | subagent | skeleton, CI/CD, environments | pipeline is green |
| 5 | Build | subagents, one worktree per issue | code, tests | tests and parity checks pass |
| 6 | Review | subagents (correctness, parity, security) | review findings | user merges the PR |

Interactive phases run in the main session because subagents cannot talk to the
user.

## Documentation layout in a target project

```
docs/reforge/
  STATUS.md                 current phase and approvals
  adr/
    README.md               index of all ADRs
    0001-<slug>.md
  features/
    <feature>/
      as-is.md              current state, written in Map
      to-be.md              target state, written in Architecture
      plan.md               milestones and issues, written in Plan
  phases/
    01-map/
      README.md             review page: the one file the user reads to approve
      HANDOFF.md            what the next phase reads
      APPROVAL.md           approval record
    02-architecture/
    03-plan/
```

## This repository

```
docs/conventions.md         rules every Reforge document follows
templates/                  document templates used by the skills
```
