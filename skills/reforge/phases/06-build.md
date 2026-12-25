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
- **Scratch files and processes.** Helper scripts, rehearsal copies and
  their data go in `<workspace>/.scratch/` (ignored by git, like
  `.worktrees/`), never in `/tmp` or another place the user does not know
  of. Every process you start (a test installation, a server, an old
  system for a rehearsal) is listed with its pid and how to stop it under
  "Running" in `progress.md` while it runs, and stopped when the step that
  needed it ends, unless the user asks to keep it.
- **Progress:** one work item per issue in `progress.md`, never a group of
  issues in one row, with its state (`designing`, `building`, `in review`,
  `waiting for merge`, `changes requested`, `merged`, `blocked`) and its
  pull request. Update the row at every change of state, before the next
  step: a session that stops between two issues resumes from this table.
- **The forge is the truth.** After every merge, before picking the next
  issues, and first thing when resuming, run
  `python3 <skill dir>/scripts/progress.py <workspace> --apply`: it reads
  every pull request of the new project and moves each work item forward
  to `merged`, `waiting for merge` or `in review`, adding a row for a
  published issue that has a pull request but none yet. It never moves an
  item back and never decides a closed pull request. Then check every open
  pull request, as in "The user's reviews" below. An issue created during
  Build (a design that splits work, a fix the user asks for) gets its own
  row in `phases/03-plan/issues.md` as soon as it exists.

## Before the first milestone

When the tracker is not `none`, every milestone and issue of the plan is
in the tracker: `phases/03-plan/issues.md` has a link on every row. If not,
publish the rest first, as in "Publish milestones and issues" in
`phases/03-plan.md` (the Plan approval already agreed to it). Branches and
pull requests name tracker numbers, so nothing is built before they exist.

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
   When the milestone has a user interface, the designer also writes a
   mockup of every new or changed screen (see "Interfaces" in
   `templates/design.md`), from the prototypes approved in Architecture.
   **Render each mockup to a picture** next to it,
   `docs/design/<M>-screens/<screen>.png`, at 1280 px wide and full page:
   `npx playwright screenshot --full-page --viewport-size=1280,800 file://<mockup>.html <mockup>.png`
   (or headless Chrome's `--screenshot`). The design already embeds each
   picture under its screen in "Interfaces"; check every embed resolves, so
   the pull request and the repository show the screens without anyone
   opening the HTML. Commit the pictures with the design.
3. Depending on `design_approval`:
   - `always`: show the user the design in a few lines (modules,
     interfaces, data changes, testing approach) and the mockup pictures,
     with its open decisions, recommendation first, and ask for approval or
     changes;
   - `critical`: as `always` for a milestone whose Design review is `user`
     in `roadmap.md`, as `never` for the others;
   - `ask`: ask whether they want to review this milestone's design;
   - `never`: bring only the open decisions to the user.
4. Record every answer as a history entry and every decision about the
   system as a project ADR in the same worktree. Set the design to
   `accepted`, commit, push and open the pull request. It is merged like any
   other (by the user under `pr-user`, and under `pr-risk` when the
   milestone's Design review is `user`). Then update the main checkout:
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
   - `pr-user`: hand the pull request to the user (below). The user merges.
   - `pr-risk`: hand it to the user when the issue's Merge column in its
     `plan.md` is `user` or a reviewer reported a security finding on it,
     even a settled one; otherwise as `pr-auto`.
   - `pr-auto`: merge with `gh pr merge --squash` once CI and both reviewers
     pass.
   - `develop`: the branch goes into `develop` instead of a pull request;
     the milestone ends with one pull request from `develop` to the main
     branch, merged by the user.
6. **Record** the issue in the milestone report: pull request, review
   rounds, and for each behaviour row and improvement it covers, the test
   that proves it. Then run `progress.py` (see "The forge is the truth"
   above) before picking the next issues.

**Handing a pull request to the user:** label it `waiting-for-user`
(`gh pr edit <n> --add-label waiting-for-user`, creating the label once),
tell them in two lines what it changes and what the reviewers found, and
mark the item `waiting for merge`. Continue with the issues that do not
depend on it meanwhile. The pull requests are opened with the user's own
account, so the forge neither notifies them nor lets them approve or
request changes on them: their review is a merge, or comments that ask for
changes. Request a review from someone else only when the user names a
reviewer.

### The user's reviews

Before picking issues, after every merge and when resuming, read the state
of every pull request marked `waiting for merge` or `changes requested`:
`gh pr view <n> --json state,reviewDecision,reviews,comments`, and the
line comments with `gh api repos/<owner>/<repo>/pulls/<n>/comments`. Only
comments newer than your last hand-over count.

- **Merged:** mark the item `merged`, update the main checkout and go on.
- **Changes requested, or comments that ask for a change:** mark it
  `changes requested`. Send the comments, verbatim, to a
  `reforge:implementer` on the same worktree; then the two reviewers, push,
  CI, and hand it back to the user with what changed, answering each
  comment on the pull request in one line. A comment that
  questions the design or the plan is a decision: bring it to the user as
  in "blocked" below. Record each round in the milestone report.
- **Closed without merging:** ask the user whether the issue is dropped or
  rebuilt another way; record the answer as a history entry.
- **No answer yet:** leave it.

**Waiting:** when no issue can start because every remaining one waits for
the user (a review, a merge, a decision), do not end the turn silently and
do not poll. List what waits, each pull request with its link, under
"Waiting for the user" in `progress.md`, tell the user the same, and stop.
`/reforge:start` resumes from the first step of "The user's reviews".

An issue that cannot be built as planned (a wrong assumption, a missing
decision) is `blocked`: tell the user what is wrong and the options. A
change to the plan or the design is a history entry, and a project ADR when
it changes the system.

### 3. Close the milestone

When every issue is merged (or dropped by the user's decision):

1. Run the full test suite on the main branch and check CI is green there.
2. **End to end:** start the application on the main branch as in
   production (`docker compose up` when the project uses it; otherwise as
   its README says), run the browser tests of this milestone's flows
   (Playwright, or what the project chose) and save a screenshot of every
   screen the milestone added or changed to `<workspace>/evidence/screens/<M>/`
   (outside `docs_dir`: the browser writes them, not Write or Edit).
   A failure is fixed through an issue like any other before the milestone
   closes. Stop the application afterwards.
3. **Parity:** spawn `reforge:parity-reviewer` for each feature this
   milestone delivered, in parallel, limited to the behaviour rows and
   improvements the milestone's issues cover. A row that is `missing` or
   `failing` is fixed before the milestone closes, or goes to the user as
   in `phases/07-review.md` ("Close the gaps"). The whole system is checked
   again when the increment closes.
4. Complete `phases/06-build/<M>.md`: issues, parity covered, the
   end-to-end check with each screenshot next to its mockup picture
   (a link to both PNG files, never to the mockup's HTML alone), the unsettled
   review findings from `findings.md`, deviations, open items. Run the
   lint.
5. Show the user the milestone in a few lines and the report, rendered,
   with the screenshots, and every unsettled finding with your
   recommendation. Ask them to accept it or say what is missing; what is
   missing becomes issues of this milestone, built as above. Record the
   answer as a history entry. Set the report to `approved` once accepted.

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
