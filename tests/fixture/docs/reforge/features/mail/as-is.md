---
feature: mail
state: as-is
status: in-review
confidence: verified
date: 2026-11-23
---
# mail: current state

## What it does

Handles mail.

## Intent

| Intent | Evidence | Confidence |
|---|---|---|
| Accept requests from signed-in users | `src/OrderController.java:2` | verified |

## Diagram

```mermaid
flowchart LR
  api([POST /mail]) --> svc[Service]
  svc --> db[(mail)]
  svc -. calls .-> ext{{Other}}
```

## Entry points

| Entry point | Type | Reference | Confidence |
|---|---|---|---|
| POST /mail | endpoint | `src/MailSender.java:12` | verified |

## Data

| Store | Access | Owner | Reference |
|---|---|---|---|
| mail | read / write | mail | `src/MailSender.java:20-25` |

## Dependencies

| Depends on | Kind | How | Reference |
|---|---|---|---|
| [orders](../orders/as-is.md) | feature | direct call | `src/MailSender.java:14` |

## Implicit behaviour and risks

| ID | Behaviour | Kind | Reference | Confidence |
|---|---|---|---|---|
| B1 | Returns 403 for anonymous users | defect | `src/MailSender.java:3` | verified |
| B2 | Trims input | intended | `src/MailSender.java:5` | verified |

## Open questions

None.
