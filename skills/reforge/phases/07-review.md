# Phase 7: Review

Prove that the new system does what the old one was meant to do, plus the
improvements the user chose; review its security as a whole; check the
non-functional requirements; and prepare the cutover. The last approval
hands the project over. Run the doctor first (see `SKILL.md`).

Output:

```
in the workspace:
  phases/07-review/parity.md      parity report, from templates/parity.md
  phases/07-review/README.md      review page
in the new project:
  docs/release/cutover.md         cutover and rollback plan, from templates/cutover.md
```

## 1. Start from the handoff

Read `phases/06-build/HANDOFF.md`, the milestone reports, `improvements.md`
and the `to-be.md` files. Update the new project's main checkout:
`git -C <new_project> pull`.

## 2. Parity

Spawn one `reforge-parity-reviewer` per target feature, up to five at a
time, in parallel, with the feature's `to-be.md`, its `as-is.md` files,
`improvements.md`, the milestone reports and the new project's path.
Assemble their tables into `phases/07-review/parity.md`.

## 3. Security

Spawn `reforge-security-reviewer` on the whole new project, with the ADRs,
`infrastructure.md` and the security drivers. Add its findings to the
report.

## 4. Non-functional requirements

For every driver with a target (load, latency, availability, data
protection, compliance), find the evidence: a test, a benchmark, a
configuration, a staging measurement. Where none exists, propose how to get
it; running load against staging happens only after the user's yes, never
against production.

## 5. Close the gaps

For every `missing` or `failing` row and every blocking security finding,
ask the user, recommendation first:

- **Fix it:** add an issue (to the tracker, in a `Hardening` milestone) and
  build it with the issue steps of `phases/06-build.md` (implement, review,
  pull request, merge by the policy). Then check the row again.
- **Accept it:** the gap stays, for a reason the user gives. It becomes a
  history entry, cited in the row's Notes, and `accepted-gap`.

Repeat until no row is `missing` or `failing`.

## 6. Data migration rehearsal

If `architecture.md` plans a data migration, rehearse it on staging with a
copy of the data (anonymised when it holds personal data), and record how
long it took and how it was verified. Creating the copy and running the
migration happen only after the user's yes.

## 7. Cutover plan

Write `docs/release/cutover.md` in the new project from
`templates/cutover.md`, on a branch, through a pull request like any other
change: preconditions, steps, data migration, traffic switch, monitoring,
rollback, communication, release notes. It stands on its own. Ask the user
to review it.

Reforge does not perform the cutover. Production is changed by the user's
team, through CI.

## 8. Write the review page

Write `phases/07-review/README.md` from `templates/phase-review.md`:

- **What you are approving:** that the new system is ready to replace the
  old one, as the parity report, the security review and the cutover plan
  show.
- **Summary:** the parity counts per result, the accepted gaps, the security
  findings and their state, the non-functional evidence, the cutover in a
  few lines.

Set the documents to `in-review`, the phase to `in review`, and render the
review page.

## Approval

Follow `phases/approval.md`. No handoff follows; instead:

1. Set every phase to `approved` and the current phase to `done` in
   `STATUS.md`.
2. Remove leftover worktrees: `git -C <new_project> worktree prune`.
3. Tell the user where the new project is, that it stands on its own, and
   that the workspace remains as the record of how it was made: the
   history, the decisions, the maps and the proofs.
