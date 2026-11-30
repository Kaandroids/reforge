---
feature: notify
state: to-be
status: in-review
from: [mail]
deployment: monolith module
date: 2026-11-23
---
# notify: target state

## What it does

Same as [mail](../mail/as-is.md).

## Diagram

```mermaid
flowchart LR
  api([POST /notify]) --> svc[Service]
```

## Related ADRs

- [ADR 0001](../../../../new/docs/adr/0001-merge-orders-into-shop.md): rename

## Origin

| From | Entry points or behaviour taken over |
|---|---|
| [mail](../mail/as-is.md) | POST /mail |

## Changes from the current state

None.

## Screens and flows

None.

## Interfaces

POST /notify.

## Data

Same tables.

## Parity requirements

| Behaviour | Source | Verified by |
|---|---|---|
| Returns 403 for anonymous users | mail#B1 | characterization test |
| Trims input | mail#B2 | characterization test |

## Open questions

None.
