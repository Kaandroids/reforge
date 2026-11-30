---
feature: shop
state: to-be
status: in-review
from: [orders]
deployment: monolith module
date: 2026-11-23
---
# shop: target state

## What it does

Same as [orders](../orders/as-is.md).

## Diagram

```mermaid
flowchart LR
  api([POST /shop]) --> svc[Service]
```

## Related ADRs

- [ADR 0001](../../../../new/docs/adr/0001-merge-orders-into-shop.md): rename

## Origin

| From | Entry points or behaviour taken over |
|---|---|
| [orders](../orders/as-is.md) | POST /orders |

## Changes from the current state

| Area | Current | Target | Source | Reason |
|---|---|---|---|---|
| Auth | 403 | 401 | orders#B1 | I1 |

## Screens and flows

None.

## Interfaces

POST /shop.

## Data

Same tables.

## Parity requirements

| Behaviour | Source | Verified by |
|---|---|---|
| Trims input | orders#B2 | characterization test |

## Open questions

None.
