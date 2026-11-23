# Phase 6: Build

Build the new system milestone by milestone, in the order of `roadmap.md`.
Each milestone starts with a technical design, then every issue is built in
its own worktree and reaches the main branch through the workflow decided in
Platform (`build` in `.reforge.yml`). Run the doctor first (see `SKILL.md`).

Output:

```
in the new project:
  docs/design/<M>-<slug>.md          technical design per milestone, from templates/design.md
  <adr_dir>/NNNN-<slug>.md           project ADRs decided during design
  the code and its tests, merged through pull requests
in the workspace:
  phases/06-build/<M>.md             milestone report, from templates/milestone.md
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
   a time, in plan order.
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

Then start the next milestone.

## Write the review page

When every milestone is accepted, write `phases/06-build/README.md` from
`templates/phase-review.md`: what was built per milestone, the parity
coverage so far, the deviations from the plan, the open items. Set the
phase to `in review` and render the review page.

## Approval

Follow `phases/approval.md`. The approval records the workspace commit and
the new project's main branch commit. The handoff goes from Build to Review:

- **Goal of the next phase:** proof that the new system does what the old
  one was meant to do, plus the agreed improvements; a security review of the
  whole; a cutover plan.
- **What to read:** the milestone reports, `improvements.md`, the
  `to-be.md` files.
