---
feature: <name>
status: draft
date: <YYYY-MM-DD>
---
# <Feature>: plan

## Approach

<!-- How this feature will be built, in a few lines, citing its to-be.md and
     the ADRs that decided the approach. -->

## Related ADRs

<!-- At least one: the decisions taken while planning this feature. -->

- [ADR NNNN](<path to the project ADR>): <one line>

## Issues

<!-- One row per issue. ID is <feature>-<n>. Milestone is an id from
     roadmap.md. Covers lists every behaviour row (<old>#B<n>) and adopted
     improvement (I<n>) this issue delivers, plus interfaces such as
     `POST /orders`. Depends on lists issue ids, from any feature. Size: S, M, L.
     Merge: `user` when the change touches authentication, permissions,
     personal data, a data migration, secrets or infrastructure, so the user
     reviews its pull request under the pr-risk merge policy; `auto`
     otherwise. -->

| ID | Title | Milestone | Covers | Depends on | Size | Merge |
|---|---|---|---|---|---|---|
| <feature>-1 | | M1 | <old>#B<n>, I<n> | - | S | auto |

## Issue details

<!-- One subsection per issue, in the same order. -->

### <feature>-1: <title>

- **What:** the change, in a few lines.
- **Acceptance criteria:**
  - [ ] <observable result>
- **Tests:** the tests that prove it, from the parity requirements of
  to-be.md.
- **References:** to-be.md sections, as-is rows, ADRs.

## Risks

## Open questions
