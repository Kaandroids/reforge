---
phase: <01-map | 02-architecture | 03-plan>
status: in-review
revision: 1
date: <YYYY-MM-DD>
---
# <Phase name>: review

## What you are approving

<!-- One sentence. -->

## Summary

<!-- 5-10 lines stating the findings or decisions themselves, not describing the document. -->

## System diagram

<!-- All features and the dependencies between them. Each node links to its feature document below. -->

```mermaid
flowchart LR
```

## Features

| Feature | Document | Confidence | Notes |
|---|---|---|---|
| <name> | [as-is](../../features/<name>/as-is.md) | verified | |

## Decisions

<!-- ADRs proposed in this phase. Approving the phase accepts them. -->

| ADR | Decision | Rejected alternative |
|---|---|---|
| [0001](../../adr/0001-<slug>.md) | | |

## Questions for you

<!-- Numbered. Each one states the agent's recommendation and what depends on the answer. -->

1. **<Question>**
   Recommendation: <answer and reason>.
   Affects: <features or ADRs>.

## Not verified

<!-- Everything inferred or unknown, with what would be needed to verify it. -->

## Out of scope

<!-- What was deliberately not examined or decided. -->

## Changes since last review

<!-- Revision 1: "None." Later revisions: one line per change, with a link. -->
