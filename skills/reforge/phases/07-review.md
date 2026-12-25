# Phase 7: Review

Close the project. Every increment is live by now (Build took each one
through its own review and go-live). Review proves across the whole system
that it does what the old one was meant to do, plus the improvements the
user chose; reviews its security as a whole; checks the non-functional
requirements against production evidence; hands the specification over to
the new project, so it keeps working spec first; and confirms the old
system no longer serves anything. The last approval hands the project over.
Run the doctor first (see `router.md`).

Output:

```
in the new project:
  docs/spec/<feature>.md          living specification per feature, from templates/spec.md
  docs/spec/README.md             the index and how behaviour changes, spec first
in the workspace:
  phases/07-review/parity.md      parity report, from templates/parity.md
  phases/07-review/README.md      review page
```

## 1. Start from the handoff

Read `phases/06-build/HANDOFF.md`, the milestone reports, `improvements.md`
and the `to-be.md` files. Update the new project's main checkout:
`git -C <new_project> pull`.

## 2. Parity

Spawn one `reforge:parity-reviewer` per target feature, up to five at a
time and within `max_agents`, in parallel, with the feature's `to-be.md`, its `as-is.md` files,
`improvements.md`, the milestone reports and the new project's path.
Assemble their tables into `phases/07-review/parity.md`.

## 3. Security

Spawn `reforge:security-reviewer` on the whole new project, with the ADRs,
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

## 6. Hand over the specification

Reforge has worked spec first: the to-be documents said what each feature
must do, and every issue, design and test followed them. Those documents
live in the workspace, which the new project knows nothing of. Hand the
specification over, so the project's developers can go on working the same
way after Reforge.

1. Create a worktree on `spec/handover` from the up-to-date main branch.
2. Spawn one `reforge:spec-writer` per target feature, up to five at a time
   and within `max_agents`, in parallel, with the worktree, the feature,
   its `to-be.md`, its rows of `parity.md`, its accepted gaps and what is
   planned for later increments, and `templates/spec.md`. Each writes
   `docs/spec/<feature>.md`.
3. Settle every difference a writer reports between the to-be document
   and the code like a review finding (see "Subagents and models" in
   `router.md`): a difference the code is right about is a history entry; a
   difference that is a defect is a gap, closed as in "Close the gaps"
   above.
4. Write `docs/spec/README.md` yourself: one line per feature linking its
   spec, and **how behaviour changes**: the spec first, then the test, then
   the code, in one pull request; every rule names the test that proves
   it; a removed rule stays, marked `removed`. Add the same rule, in a few
   lines with a link to `docs/spec/README.md`, to `CONTRIBUTING.md`, and a
   line to the pull request template when the project has one.
5. Check the specs stand alone: `python3 <skill dir>/scripts/leaks.py
   <workspace> <the spec files>`, and search them for workspace ids
   (`#B`, `I<n>`, `D<n>`, `H0`) and the word Reforge; fix what turns up.
6. Commit, push and open the pull request, merged by the merge policy
   like a design. Then update the main checkout.

## 7. The old system

Check with the user that every target feature is `Live in` `new` in
`STATUS.md` and that the old system receives no traffic any more (routing,
logs, scheduled jobs). Whatever still runs there is listed with what keeps
it: a feature that was dropped, a client that was not switched, a job
nobody moved. Switching the old system off and archiving its data is the
user's team's work; list it as an open item.

## 8. Write the review page

Write `phases/07-review/README.md` from `templates/phase-review.md`:

- **What you are approving:** that the new system has replaced the old one,
  as the parity report, the security review and the production evidence
  show.
- **Summary:** the increments and their go-lives, the parity counts per
  result, the accepted gaps, the security findings and their state, the
  non-functional evidence, the specification handed over (features, rules,
  rules without a test, its pull request), what remains of the old system.

Set the documents to `in-review`, the phase to `in review`, and render the
review page.

## Approval

Follow `phases/approval.md`. No handoff follows; instead:

1. Set every phase to `approved` and the current phase to `done` in
   `STATUS.md`.
2. Remove leftover worktrees: `git -C <new_project> worktree prune`.
   Stop every process still listed as running in Build's or Review's
   `progress.md`, unless the user asks to keep it.
3. Tell the user where the new project is, that it stands on its own, that
   its behaviour is specified in `docs/spec/` and changes spec first from
   now on, and that the workspace remains as the record of how it was
   made: the history, the decisions, the maps and the proofs.
