---
feature: orders
state: as-is
status: in-review
confidence: verified
date: 2026-11-23
---
# orders: current state

## What it does

Handles orders.

## Intent

| Intent | Evidence | Confidence |
|---|---|---|
| Accept requests from signed-in users | `src/OrderController.java:2` | verified |

## Diagram

```mermaid
flowchart LR
  api([POST /orders]) --> svc[Service]
  svc --> db[(orders)]
  svc -. calls .-> ext{{Other}}
```

## Entry points

| Entry point | Type | Reference | Confidence |
|---|---|---|---|
| POST /orders | endpoint | `src/OrderController.java:12` | verified |

## Data

| Store | Access | Owner | Reference |
|---|---|---|---|
| orders | read / write | orders | `src/OrderController.java:20-25` |

## Dependencies

| Depends on | Kind | How | Reference |
|---|---|---|---|
| [mail](../mail/as-is.md) | feature | direct call | `src/OrderController.java:14` |

## Implicit behaviour and risks

| ID | Behaviour | Kind | Reference | Confidence |
|---|---|---|---|---|
| B1 | Returns 403 for anonymous users | defect | `src/OrderController.java:3` | verified |
| B2 | Trims input | intended | `src/OrderController.java:5` | verified |

## Open questions

None.
