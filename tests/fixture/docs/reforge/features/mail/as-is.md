---
feature: mail
state: as-is
status: in-review
confidence: verified
date: 2026-11-23
---
# mail: current state

## Purpose

Handles mail.

## Expected behaviour

| ID | Expected behaviour | Type | Evidence | State | Confidence |
|---|---|---|---|---|---|
| B1 | Anonymous callers get unauthorized | error | `src/MailSender.java:3` | defect | verified |
| B2 | Input is trimmed before it is stored | rule | `src/MailSender.java:5` | works | verified |

## Screens and flows

None.

## Diagram

```mermaid
flowchart LR
  api([POST /mail]) --> svc[Service]
  svc --> db[(mail)]
  svc -. calls .-> ext{{Other}}
```

## Evidence

### Entry points

| Entry point | Type | Reference | Confidence |
|---|---|---|---|
| POST /mail | endpoint | `src/MailSender.java:12` | verified |

### Data

| Store | Access | Owner | Personal data | Reference |
|---|---|---|---|---|
| mail | read / write | mail | email address | `src/MailSender.java:20-25` |

### Dependencies

| Depends on | Kind | How | Reference |
|---|---|---|---|
| [orders](../orders/as-is.md) | feature | direct call | `src/MailSender.java:14` |

## Open questions

None.
