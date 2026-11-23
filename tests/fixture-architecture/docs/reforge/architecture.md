---
status: in-review
date: 2026-11-23
---
# Fixture: target architecture

## Overview

A modular monolith (D1).

## Stack

| Layer | Choice | ADR |
|---|---|---|
| App | Spring | [0001](../../new/docs/adr/0001-merge-orders-into-shop.md) |

## System diagram

```mermaid
flowchart LR
  shop[shop] --> notify[notify]
```

## Feature map

### Old to new

| Old feature | Becomes | Notes |
|---|---|---|
| [orders](features/orders/as-is.md) | shop | |
| [mail](features/mail/as-is.md) | notify | |

### Target features

| Target feature | From | Scope | ADR |
|---|---|---|---|
| [shop](features/shop/to-be.md) | orders | orders API | [0001](../../new/docs/adr/0001-merge-orders-into-shop.md) |
| [notify](features/notify/to-be.md) | mail | mail | [0001](../../new/docs/adr/0001-merge-orders-into-shop.md) |

### Dropped

None.

## Cross-cutting concerns

None.

## Migration and coexistence

Incremental: notify first, then shop, behind a reverse proxy
([0001](../../new/docs/adr/0001-merge-orders-into-shop.md)).

## Data migration

None.

## Environments and deployment

None.

## Open questions

None.
