---
feature: <name>
state: as-is
status: draft
confidence: <verified | inferred | unknown>
date: <YYYY-MM-DD>
---
# <Feature>: current state

## Purpose

<!-- What this feature is for and who uses it, in a few lines of product
     language. No implementation details. -->

## Expected behaviour

<!-- What the product is meant to do, one statement per row, written as the
     product should behave ("A user can ...", "A free account may create at most
     ...", "An unknown letter returns not found"), not as the code is built.
     This table is the specification of the rewrite: every later phase decides,
     plans and tests against these rows.

     One expectation per row: when the UI and the API differ, write two rows.
     A claim that something is absent names what was searched where.

     ID: B1, B2, ... unique in this document. Other documents cite a row as
     <feature>#B<n>, for example letters#B3.
     Type: capability (who can do what), rule (limits, validation, permissions,
     defaults), error (what the user or caller gets when something goes wrong),
     side effect (emails, quotas, audit, events).
     Evidence: where the expectation comes from (documentation, UI text, API,
     validation, error message, test, commit) and where the code handles it.
     State, how the code does against the expectation: works, defect (does it
     wrong), incomplete (half-built), risk (works, but can fail: data loss,
     security, races), unclear (cannot tell). Describe, do not decide: keeping or
     fixing is decided in Architecture. -->

| ID | Expected behaviour | Type | Evidence | State | Confidence |
|---|---|---|---|---|---|
| B1 | | capability / rule / error / side effect | `<source>/path/File.java:42` | works / defect / incomplete / risk / unclear | verified |

## Screens and flows

<!-- The screens of the old user interface that belong to this feature and the
     flows between them, read from the code: routes, templates, forms, links
     and redirects. One row per screen. Actions are what the user can do there;
     Leads to names the screens those actions open. Write `None.` when the
     feature has no user interface. The behaviour behind a screen is a row of
     "Expected behaviour"; this table is the map of the interface. -->

| Screen | Route or file | Shows | Actions | Leads to |
|---|---|---|---|---|
| | `<source>/path/page.html` | | | |

## Diagram

<!-- One diagram, at most 12 nodes, shapes per conventions.md in the Reforge skill. -->

```mermaid
flowchart LR
```

## Evidence

<!-- The technical facts the behaviour was read from. Supporting material for
     the rows above, not findings of their own. -->

### Entry points

<!-- Endpoints, pages, scheduled jobs, event listeners. -->

| Entry point | Type | Reference | Confidence |
|---|---|---|---|
| | | `<source>/path/File.java:42` | verified |

### Data

<!-- Tables or collections this feature reads and writes, and which feature owns them.
     Personal data: the categories of data about people the store holds (for example
     "email address, IP address, user agent"), never values; "none" if it holds none.
     Facts only: no legal judgement. -->

| Store | Access | Owner | Personal data | Reference |
|---|---|---|---|---|
| | read / write | | | |

### Dependencies

<!-- Other features and external systems, with the direction of the call. -->

| Depends on | Kind | How | Reference |
|---|---|---|---|
| | feature / external | | |

## Open questions

<!-- Everything labelled unknown, and what would resolve it. -->
