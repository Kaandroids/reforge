---
phase: <01-map | 02-architecture | 03-plan>
status: in-progress
updated: <YYYY-MM-DD HH:MM>
---
# <Phase>: progress

<!-- Where the phase stands, so an interrupted session can resume without
     redoing work or asking the user again. Updated after every step and every
     work item, before moving on. The documents and history/ are the truth; this
     file says which of them are finished. -->

## Steps

<!-- One row per numbered step of the phase file. -->

| # | Step | Status | Output |
|---|---|---|---|
| 1 | <step> | not started / in progress / done | <link or None.> |

## Work items

<!-- One row per unit of parallel work: a feature to map, verify, design or
     plan. In Build, one row per issue, never a group of issues, updated at
     every change of state: designing, building, in review, waiting for
     merge, changes requested, merged, blocked. -->

| Item | Task | Status | Output |
|---|---|---|---|
| <feature> | <map / verify / design / plan / review with user> | not started / running / done / failed | <link> |

## Running

<!-- Processes started for this phase that still run: what, pid, how to stop
     it. Build and Review only; `None.` when nothing runs. -->

## Waiting for the user

<!-- The question asked when the session stopped, if it was not answered yet. -->
