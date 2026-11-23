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

## Milestones

| ID | Milestone | Goal | Done when | Features |
|---|---|---|---|---|
| M1 | Foundation | notify works | notify issues closed | notify |
| M2 | Shop | shop works | shop issues closed | shop |

## Dependencies

```mermaid
flowchart LR
  notify[notify] --> shop[shop]
```

## Open questions

None.
