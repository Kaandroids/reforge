---
feature: <name>
state: to-be
status: draft
from: [<old feature>, <old feature>]   # [] for a new feature
deployment: <monolith module | microservice | ...>
date: <YYYY-MM-DD>
---
# <Feature>: target state

## What it does

<!-- Target behaviour. State explicitly if it is identical to the current state. -->

## Diagram

<!-- One diagram, at most 12 nodes, same shapes as the as-is diagram so the two can be compared. -->

```mermaid
flowchart LR
```

## Related ADRs

<!-- At least one. -->

- [ADR 0001](<path to the project ADR>): <one line>

## Origin

<!-- Which old features, or which of their entry points, this feature takes over.
     Must match the feature map in architecture.md. -->

| From | Entry points or behaviour taken over |
|---|---|
| [<old>](../<old>/as-is.md) | |

## Changes from the current state

<!-- What changes and why. Link to as-is.md instead of restating it. Source is
     the as-is row (<old>#B<n>) when there is one; Reason cites the improvement
     id (I3) or ADR that decided the change. -->

| Area | Current | Target | Source | Reason |
|---|---|---|---|---|
| | | | <old>#B<n> | I<n> / ADR NNNN |

## Screens and flows

<!-- The screens of the target user interface for this feature. Change is
     `same` (as the old screen it names), `changed` or `new`. A changed or new
     screen that shapes the work (a new flow, a layout the user will judge) has
     a low-fidelity prototype, prototypes/<screen>.html next to this document,
     approved with the Architecture review; small changes need none. The
     detailed look is designed per milestone in Build. Write `None.` when the
     feature has no user interface. -->

| Screen | Change | Old screen | Prototype | Flows |
|---|---|---|---|---|
| | same / changed / new | <old> screen name or - | [prototype](prototypes/<screen>.html) or - | |

## Interfaces

<!-- APIs, events and contracts this feature exposes and consumes. -->

## Data

<!-- Target ownership and schema, and how existing data gets there. -->

## Parity requirements

<!-- Behaviour that must stay identical, and how it will be verified. Every item
     under "Expected behaviour" in the source as-is.md files appears
     here or under "Changes from the current state". -->

| Behaviour | Source | Verified by |
|---|---|---|
| | <old>#B<n> | acceptance test / contract test / unit test / manual check |

## Open questions
