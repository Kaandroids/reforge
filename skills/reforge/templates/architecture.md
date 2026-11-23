---
status: draft
date: <YYYY-MM-DD>
---
# <Project>: target architecture

<!-- The system-level design. Decisions live in ADRs; this document links them
     and shows how they fit together. -->

## Overview

<!-- A few lines: the system shape and why, citing driver ids. -->

## Stack

| Layer | Choice | ADR |
|---|---|---|
| | | <project ADR link> |

## System diagram

<!-- Every target feature, data store and external system. At most 12 nodes;
     shapes per conventions.md in the Reforge skill. -->

```mermaid
flowchart LR
```

## Feature map

<!-- How the old features become the new ones. Every old feature appears in the
     first table; every target feature in the second. -->

### Old to new

| Old feature | Becomes | Notes |
|---|---|---|
| [<old>](features/<old>/as-is.md) | <new>, <new> / dropped | |

### Target features

| Target feature | From | Scope | ADR |
|---|---|---|---|
| [<new>](features/<new>/to-be.md) | <old>, <old> / new | | |

### Dropped

<!-- Entry points or behaviour that will not exist in the new system, each with
     the user's decision. -->

| What | From | Reason | ADR |
|---|---|---|---|
| | <old>#B<n> or entry point | | |

## Cross-cutting concerns

<!-- Authentication, authorization, error handling, observability, configuration,
     secrets. One short paragraph each, linking the ADR. -->

## Migration and coexistence

<!-- How the new system replaces the old one. Big bang: everything switches in one
     go (one increment). Incremental: features move in increments while the old
     system keeps serving the rest; then describe how both live side by side,
     each part linking its ADR:
     - Routing: which requests go to the old system and which to the new one,
       and where that is decided (reverse proxy, gateway, frontend).
     - Data: shared database, or separate with synchronisation; how ownership
       of each store moves from old to new.
     - Identity: how a user signed in on one side stays signed in on the other.
     - Frontend: one frontend talking to both, or pages moving per increment. -->

## Data migration

<!-- How existing data reaches the new stores, and the order. -->

## Environments and deployment

## Open questions
