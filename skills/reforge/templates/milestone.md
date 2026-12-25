---
milestone: <M1>
status: draft
date: <YYYY-MM-DD>
---
# <M1>: <milestone title>

<!-- The workspace's record of one Build milestone: what was built, through
     which pull requests, and which behaviour each test now proves. The new
     project knows nothing of this file. -->

## Summary

## Technical design

<!-- The design document in the new project and the ADRs decided for it. -->

## Issues

<!-- Every issue of this milestone from the feature plans. Status: merged,
     open, blocked, dropped (with the decision). -->

| Plan ID | Tracker | Pull request | Status | Review rounds |
|---|---|---|---|---|
| <feature>-1 | | | merged | |

## Parity covered

<!-- Each behaviour row and adopted improvement this milestone delivers, and
     the test in the new project that proves it. -->

<!-- Status is checked by the parity reviewer when the milestone closes:
     verified, changed-on-purpose, missing or failing. -->

| Behaviour | Test | Status |
|---|---|---|
| <old>#B<n> / I<n> | `<path in the new project>` | verified |

## End-to-end check

<!-- The application started as in production (docker compose when the
     project uses it) and the browser tests of this milestone's flows run
     against it on the main branch. One row per flow: its test, the result,
     and the screenshot next to the picture of the approved mockup (its
     .png next to the HTML) or prototype, so the user can compare them at
     acceptance. Screenshots live in the workspace's
     evidence/screens/<M>/, outside the documents, so a browser test may
     write them. Write `None.` when the milestone has no
     user interface, and say how its API was exercised instead. -->

| Flow | Test | Result | Screenshot | Mockup |
|---|---|---|---|---|
| | `<path in the new project>` | passing | [screenshot](../../../../evidence/screens/<M>/<flow>.png) | <[mockup](<path to the mockup .png>) or -> |

## Unsettled review findings

<!-- Findings from the code, security and parity reviews of this milestone
     that were neither applied nor rejected, from findings.md. The user sees
     them before accepting the milestone and decides each one. -->

## Deviations from the plan

## Open items
