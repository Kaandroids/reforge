---
feature: orders
state: as-is
status: in-review
confidence: verified
date: 2026-11-23
---
# orders: current state

## Purpose

Handles orders.

## Expected behaviour

| ID | Expected behaviour | Type | Evidence | State | Confidence |
|---|---|---|---|---|---|
| B1 | Anonymous callers get unauthorized | error | `src/OrderController.java:3` | defect | verified |
| B2 | Input is trimmed before it is stored | rule | `src/OrderController.java:5` | works | verified |

## Screens and flows

None.

## Diagram

```mermaid
flowchart LR
  api([POST /orders]) --> svc[Service]
  svc --> db[(orders)]
  svc -. calls .-> ext{{Other}}
```

## Evidence

### Entry points

| Entry point | Type | Reference | Confidence |
|---|---|---|---|
| POST /orders | endpoint | `src/OrderController.java:12` | verified |

### Data

| Store | Access | Owner | Personal data | Reference |
|---|---|---|---|---|
| orders | read / write | orders | name, delivery address | `src/OrderController.java:20-25` |

### Dependencies

| Depends on | Kind | How | Reference |
|---|---|---|---|
| [mail](../mail/as-is.md) | feature | direct call | `src/OrderController.java:14` |

## Open questions

None.
