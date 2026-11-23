---
id: <NNNN>
date: <YYYY-MM-DD>
phase: <setup | 01-map | 02-architecture | 03-plan | ...>
step: <the step of the phase>
status: recorded
supersedes: <NNNN or none>
---
# <The question, in a short sentence>

<!-- One file per exchange between the agent and the user: a question asked,
     a correction the user made, a phase changing status. Part of the Reforge
     workspace, never of the new project. Never edited once committed; a
     changed decision is a new entry that supersedes this one. -->

## Found

<!-- What the agent observed that led to the question, with references. -->

## Proposed

<!-- The options the agent offered, and its recommendation with the reason. -->

## User said

<!-- The user's answer, verbatim or closely quoted. -->

## Decision

<!-- The outcome in one or two sentences. -->

## Recorded in

<!-- The workspace documents and project ADRs this decision changed or created,
     as links, or None. -->
