---
phase: 02-architecture
status: in-review
revision: 1
date: 2026-11-23
---
# Architecture: review

## What you are approving

The target architecture.

## Summary

Orders becomes shop, mail becomes notify (H0003).

## System diagram

```mermaid
flowchart LR
  shop[shop] --> notify[notify]
```

## Features

| Feature | Document | Confidence | Notes |
|---|---|---|---|
| shop | [to-be](../../features/shop/to-be.md) | verified | from orders |
| notify | [to-be](../../features/notify/to-be.md) | verified | from mail |

## Decisions

| ADR | Decision | Rejected alternative |
|---|---|---|
| [0001](../../../../new/docs/adr/0001-merge-orders-into-shop.md) | Rename orders to shop | Keep the name |

## Questions for you

None.

## Not verified

None.

## Out of scope

None.

## Changes since last review

None.
