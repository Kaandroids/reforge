# Phase 6: Build

Build the new system increment by increment, in the order of `roadmap.md`,
and within each increment milestone by milestone. Each milestone starts with
a technical design, then every issue is built in its own worktree and reaches
the main branch through the workflow decided in Platform (`build` in
`.reforge.yml`). Each increment ends with its own review and go-live, while
the old system keeps serving what has not moved yet. A big bang is a single
increment. Run the doctor first (see `router.md`).

Output:

```
in the new project:
  docs/design/<M>-<slug>.md          technical design per milestone, from templates/design.md
  docs/release/<R>-cutover.md        go-live and rollback per increment, from templates/cutover.md
  <adr_dir>/NNNN-<slug>.md           project ADRs decided during design
  the code and its tests, merged through pull requests
in the workspace:
  phases/06-build/<M>.md             milestone report, from templates/milestone.md
  phases/06-build/<R>.md             increment report, from templates/increment.md
  phases/06-build/README.md          review page for the whole phase
```

## Ground rules

- **Never commit to the main branch directly.** Every change, designs and
  ADRs included, reaches it through the agreed workflow.
- **Worktrees live in `<workspace>/.worktrees/<name>`**, one per issue or
  design, created from the up-to-date main branch:
  `git -C <new_project> fetch` then
  `git -C <new_project> worktree add <workspace>/.worktrees/<name> -b <branch> origin/<main_branch>`.
  Remove a worktree once its pull request is merged or closed.
- **The new project stands alone.** Code, tests, commit messages, pull
  request texts and design documents never mention Reforge, the workspace
  or its ids. Traceability (which test proves which behaviour) lives in the
  milestone report, in the workspace.
- **Check every pull request body** with `scripts/leaks.py` before
  creating it.
- **Progress:** one work item per issue in `progress.md`, with its state
  (`designing`, `building`, `in review`, `waiting for merge`, `merged`,
  `blocked`) and its pull request. Resuming checks open pull requests with
  `gh pr view` before doing anything else.

## For each increment

Run every milestone of the increment as below, then close the increment
(after the milestone steps).

## For each milestone

### 1. Technical design

1. Create a worktree on `design/<M>`.
2. Spawn `reforge:tech-designer` with the worktree, the milestone's issues
   (from the feature plans), the `to-be.md` files they implement,
   `architecture.md`, `infrastructure.md`, `CONTRIBUTING.md`, the accepted
   ADRs and the current code on the main branch. It writes
   `docs/design/<M>-<slug>.md` and lists the decisions it could not make.
3. Depending on `design_approval`:
   - `always`: show the user the design in a few lines (modules,
     interfaces, data changes, testing approach) with its open decisions,
     recommendation first, and ask for approval or changes;
   - `ask`: ask whether they want to review this milestone's design;
   - `never`: bring only the open decisions to the user.
4. Record every answer as a history entry and every decision about the
   system as a project ADR in the same worktree. Set the design to
   `accepted`, commit, push and open the pull request. It is merged like any
   other (by the user under `pr-user`). Then update the main checkout:
   `git -C <new_project> pull`.

### 2. Build the issues

Repeat until every issue of the milestone is merged:

1. **Pick** the issues whose dependencies are merged, at most `parallel` at
   a time, in plan order. `max_agents` still caps the agents (see "Subagents
   and models" in `router.md`): one issue runs an implementer, then two
   reviewers at once, so an issue waits when starting its agents would go
   over the limit.
2. **Implement:** for each, create a worktree on
   `issue/<tracker number or plan id>-<slug>` and spawn `reforge:implementer`
   with the worktree, the issue (its details and acceptance criteria from
   the plan, the tracker number), the design, the parity requirements of
   the behaviour it covers (from `to-be.md`, in words), the ADRs and
   `CONTRIBUTING.md`. It writes the code and tests, runs the build, tests
   and linters, and commits.
3. **Review:** spawn `reforge:code-reviewer` and `reforge:security-reviewer`
   in parallel on the branch. Send blocking findings back to an implementer
   on the same worktree. At most two rounds; then bring what is left to the
   user.
4. **Publish:** push the branch and open the pull request: what changed,
   how it was tested, `Closes #<n>` when there is a tracker. Wait for CI;
   fix failures through the implementer.
5. **Merge,** by the merge policy:
   - `pr-user`: tell the user the pull request is ready, with a two-line
     summary and the review result. Mark it `waiting for merge` and continue
     with other issues meanwhile. The user merges.
   - `pr-auto`: merge with `gh pr merge --squash` once CI and both reviewers
     pass.
   - `develop`: the branch goes into `develop` instead of a pull request;
     the milestone ends with one pull request from `develop` to the main
     branch, merged by the user.
6. **Record** the issue in the milestone report: pull request, review
   rounds, and for each behaviour row and improvement it covers, the test
   that proves it.

An issue that cannot be built as planned (a wrong assumption, a missing
decision) is `blocked`: tell the user what is wrong and the options. A
change to the plan or the design is a history entry, and a project ADR when
it changes the system.

### 3. Close the milestone

When every issue is merged (or dropped by the user's decision):

1. Run the full test suite on the main branch and check CI is green there.
2. Complete `phases/06-build/<M>.md`: issues, parity covered, deviations,
   open items. Run the lint.
3. Show the user the milestone in a few lines and the report, rendered.
   Ask them to accept it or say what is missing. Record the answer as a
   history entry. Set the report to `approved` once accepted.

Then start the next milestone of the increment.

## Close the increment

When every milestone of the increment is accepted:

### 1. Prove it

1. **Parity:** spawn `reforge:parity-reviewer` for each feature of the
   increment, in parallel. Every behaviour row and adopted improvement of
   those features is `verified` or `changed-on-purpose`; close the rest as
   in `phases/07-review.md` ("Close the gaps": fix it, or the user accepts
   it).
2. **Security:** spawn `reforge:security-reviewer` on what the increment
   added.
3. **Data:** rehearse the increment's data steps on staging with a copy of
   the data (anonymised when it holds personal data): time them and verify
   them with the checks the plan names (counts, checksums, samples). Copying
   data and running the steps happen with the user's yes.
4. **Coexistence:** on staging, with old and new side by side, check the
   routing change, that data written on either side is seen on the other as
   designed, and that a user signed in on one side stays signed in on the
   other. Running this against staging happens with the user's yes.

### 2. Prepare the go-live

Write `docs/release/<R>-cutover.md` in the new project from
`templates/cutover.md`, through a pull request like any change: the routing
change that makes the increment live, its data steps, what to watch, and the
rollback, which is routing back to the old system plus what happens to data
written by the new system meanwhile. It stands on its own.

### 3. Report and go live

Complete `phases/06-build/<R>.md` from `templates/increment.md` and run the
lint. Show the user the increment in a few lines with the rendered report
and ask them to accept it. Record the answer as a history entry and set the
report to `approved`.

Reforge does not switch production. The user's team runs the go-live. When
the user reports it done, record date and result in the report's Go-live
section and a history entry, and set the increment's features to `Live in`
`new` in `STATUS.md` (`both` while traffic is split). If the go-live was
rolled back, record that, set them back to `old`, and agree with the user
what to fix before trying again.

Then start the next increment.

## Write the review page

When every increment is live, write `phases/06-build/README.md` from
`templates/phase-review.md`: what was built per increment and milestone,
the go-lives, the deviations from the plan, the open items. Set the phase to
`in review` and render the review page.

## Approval

Follow `phases/approval.md`. The approval records the workspace commit and
the new project's main branch commit. The handoff goes from Build to Review:

- **Goal of the next phase:** the close-out: proof across the whole system
  that it does what the old one was meant to do, plus the agreed
  improvements; a security review of the whole; and confirmation that the old
  system no longer serves anything.
- **What to read:** the increment and milestone reports, `improvements.md`,
  the `to-be.md` files.
