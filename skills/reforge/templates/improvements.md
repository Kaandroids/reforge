---
status: draft
date: <YYYY-MM-DD>
---
# <Project>: improvements

<!-- Everything the rewrite does better than the old system, and what it
     deliberately keeps as it is. One row per item, decided by the user.
     to-be.md files cite these ids in "Changes from the current state". -->

## Decisions

| ID | Improvement | Kind | Source | Decision | Features | History | ADR |
|---|---|---|---|---|---|---|---|
| I1 | | fix / complete / harden / enhance / modernize | <feature>#B<n>, D<n> or proposed | adopt / keep / later / reject | | [H0NNN](history/0NNN-<slug>.md) | <project ADR link> |

<!-- Kind:
       fix        the old behaviour is a defect
       complete   the old feature is half-finished
       harden     security, data integrity or reliability risk
       enhance    new capability or better behaviour for users
       modernize  practice the target stack makes cheap: tests, observability, API contracts
     Decision:
       adopt      built in the rewrite
       keep       old behaviour kept on purpose; it becomes a parity requirement
       later      not in the rewrite; listed for after it
       reject     not wanted -->

## Details

<!-- One subsection per item whose options need more than a table row. -->

### I1: <title>

- **Problem:** what the old system does, with the as-is reference.
- **Options:** keep as is / minimal fix / fuller improvement, with effort and
  what each changes for callers.
- **Recommendation:** which option and why, citing drivers.
- **Breaking change:** what clients must change, or `None.`
- **Decision:** the user's choice and comment.

## Later

<!-- Items decided "later", as a short backlog for after the rewrite. -->
