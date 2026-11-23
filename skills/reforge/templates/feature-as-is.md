---
feature: <name>
state: as-is
status: draft
confidence: <verified | inferred | unknown>
date: <YYYY-MM-DD>
---
# <Feature>: current state

## What it does

<!-- Behaviour from the user's or caller's point of view, in a few lines. -->

## Diagram

<!-- One diagram, at most 12 nodes, shapes per conventions.md in the Reforge skill. -->

```mermaid
flowchart LR
```

## Entry points

<!-- Endpoints, scheduled jobs, event listeners. -->

| Entry point | Type | Reference | Confidence |
|---|---|---|---|
| | | `path/File.java:42` | verified |

## Data

<!-- Tables or collections this feature reads and writes, and which feature owns them. -->

| Store | Access | Owner | Reference |
|---|---|---|---|
| | read / write | | |

## Dependencies

<!-- Other features and external systems, with the direction of the call. -->

| Depends on | Kind | How | Reference |
|---|---|---|---|
| | feature / external | | |

## Implicit behaviour and risks

<!-- Side effects, ordering assumptions, config-driven behaviour, anything a rewrite
     could silently lose, and anything that looks wrong. Describe, do not decide:
     whether to keep or improve it is decided in Architecture.
     ID: B1, B2, ... unique in this document. Other documents cite a row as
     <feature>#B<n>, for example auth#B3.
     Kind: intended (looks deliberate), defect (looks wrong), incomplete
     (half-finished), risk (security, data integrity, reliability), unclear. -->

| ID | Behaviour | Kind | Reference | Confidence |
|---|---|---|---|---|
| B1 | | intended / defect / incomplete / risk / unclear | `path/File.java:42` | verified |

## Open questions

<!-- Everything labelled unknown, and what would resolve it. -->
