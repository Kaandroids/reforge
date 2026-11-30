---
status: in-review
date: 2026-11-23
---
# Fixture: roadmap

## Approach

Notify first, shop on top of it ([0002](../../new/docs/adr/0002-notify-first.md)).

## Order of work

| # | Feature | Why here | ADR |
|---|---|---|---|
| 1 | [notify](features/notify/plan.md) | shop depends on it | [0002](../../new/docs/adr/0002-notify-first.md) |
| 2 | [shop](features/shop/plan.md) | core flow | [0002](../../new/docs/adr/0002-notify-first.md) |

## Increments

| ID | Features | Milestones | Go-live criteria | Routing change | Data steps |
|---|---|---|---|---|---|
| R1 | notify | M1 | notify issues merged, parity verified | /notify to the new system | none |
| R2 | shop | M2 | shop issues merged, parity verified | /shop to the new system | copy orders |

## Milestones

| ID | Milestone | Goal | Done when | Features | Design review |
|---|---|---|---|---|---|
| M1 | Foundation | notify works | notify issues closed | notify | user |
| M2 | Shop | shop works | shop issues closed | shop | auto |

## Dependencies

```mermaid
flowchart LR
  notify[notify] --> shop[shop]
```

## Open questions

None.
