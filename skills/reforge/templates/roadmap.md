---
status: draft
date: <YYYY-MM-DD>
---
# <Project>: roadmap

<!-- The order of work across features and the milestones every feature plan
     assigns its issues to. Decisions here are ADRs. -->

## Approach

<!-- A few lines: what is built first and why (dependencies, risk, value, the
     migration strategy), citing drivers and ADRs. -->

## Order of work

| # | Feature | Why here | ADR |
|---|---|---|---|
| 1 | [<feature>](features/<feature>/plan.md) | | <project ADR link> |

## Increments

<!-- Groups of features that go live together, in order. The old system keeps
     serving every feature not yet live. A big bang is a single increment
     holding every feature. Each increment lists its milestones (from the table
     below), what must hold before it goes live, the routing change that makes
     it live, and the data steps. Every target feature is in exactly one
     increment; every milestone in exactly one increment. -->

| ID | Features | Milestones | Go-live criteria | Routing change | Data steps |
|---|---|---|---|---|---|
| R1 | <feature>, <feature> | M1, M2 | | | |

## Milestones

<!-- Shared by all features; these become the tracker's milestones. Design
     review: `user` for a milestone whose technical design the user approves
     before it is built (the foundation, the data model, authentication, new
     screens), `auto` otherwise; used when design_approval is `critical`. -->

| ID | Milestone | Goal | Done when | Features | Design review |
|---|---|---|---|---|---|
| M1 | | | | | user |

## Dependencies

<!-- Features and the dependencies between them, in build order. -->

```mermaid
flowchart LR
```

## Open questions
