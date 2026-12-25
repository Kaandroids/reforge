---
feature: <name>
status: current
updated: <YYYY-MM-DD>
---
# <Feature>: specification

<!-- A document of the new project: what this feature does, rule by rule,
     and the test that proves each rule. It is the source of truth for the
     feature's behaviour: a change of behaviour changes this file first, in
     the same pull request as the test and the code. It stands on its own:
     no links to the Reforge workspace, no Reforge ids, no comparison with
     the old system. Describe the system as it is now, not how it came to
     be. -->

## Purpose

<!-- Two or three sentences: what the feature is for and who uses it. -->

## Behaviour

<!-- One row per rule a user or a client can observe: input, output, error,
     limit, state change. Id is <FEATURE>-<nnn>, numbered from 001 and never
     reused; a removed rule keeps its row, marked "removed" in Status. Test
     is the path of the test in this repository and, after a colon, the
     test's name; a rule without a test says why in Notes. -->

| Id | Rule | Test | Status | Notes |
|---|---|---|---|---|
| <FEATURE>-001 | | `<path>`: <test name> | current | |

## Interfaces

<!-- The endpoints, commands, events and screens of the feature, each with
     the Behaviour ids it carries. Link the technical designs and ADRs that
     describe them in detail rather than repeating them. -->

## Data

<!-- What the feature stores, who owns it, how long it is kept. -->

## Planned

<!-- Behaviour agreed but not built yet, with the issue that tracks it.
     `None.` when nothing is planned. -->

## Known gaps

<!-- Behaviour that is knowingly missing or only partly proven, and why.
     `None.` when there are none. -->
