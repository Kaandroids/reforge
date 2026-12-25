# Phase 3: Plan

Turn the approved design into work. Every target feature gets a plan of
issues with acceptance criteria, agreed with the user one feature at a time.
Only after the phase is approved are milestones and issues created in the
tracker. Every answer is a history entry; every decision about how the new
system is built is also a project ADR.

This phase is interactive and runs in the main session.

Output, under `<docs_dir>`:

```
roadmap.md                       order of work and milestones, from templates/roadmap.md
features/<feature>/plan.md       one per target feature, from templates/plan.md
history/NNNN-<slug>.md           one per exchange with the user
<new_project>/<adr_dir>/NNNN-<slug>.md    project ADRs for technical decisions
phases/03-plan/README.md         review page
phases/03-plan/issues.md         after approval: what was created in the tracker
```

## 1. Start from the handoff

Read `phases/02-architecture/HANDOFF.md` and what it points to:
`architecture.md`, `improvements.md`, the accepted ADRs and each target
feature's `to-be.md`. Read an `as-is.md` only for a detail a plan needs.

## 2. Agree on how to plan

Ask the user, with a recommendation each:

- **Tracker:** GitHub issues in the new project's GitHub repository (detect
  it from the new project's `git remote`; if it has none yet, offer to
  create one with `gh repo create`, with the user's yes), another
  repository, or none (the plans are the tracker). Save the answer in `.reforge.yml` as `tracker` and
  `tracker_repo`.
- **Capacity and timeline:** who builds it and by when, if the drivers do
  not already say.
- **Issue size:** what one issue should be. Recommend **M** as the default:
  one reviewable pull request of one to two days' work that delivers a
  behaviour end to end (endpoint, rules, tests, and the page when it belongs
  to it). S only for work that truly stands alone; L only when it cannot be
  split without leaving a half-built behaviour. Small issues multiply
  reviews, branches and agent runs: in a trial on a small system, 176 issues
  with 42 % S were planned where about half as many M issues would have done.

These are process decisions: each answer is a history entry, not a project
ADR.

## 3. Agree on the roadmap

Propose the increments, the order of work and the milestones, from the
feature dependencies, the migration strategy and the drivers.

- **Increments** are groups of target features that go live together while
  the old system keeps serving the rest. With a big bang, there is a single
  increment holding every feature. Otherwise cut increments along low
  coupling: features whose dependencies are already live (or in the same
  increment) and whose data the increment can own. Early increments should
  be small and low-risk, to prove the routing, data and identity setup.
- For each increment give its milestones, what must hold before it goes
  live, the routing change that makes it live, and the data steps.
- **Milestones** belong to exactly one increment. Typical orders put the
  foundation first (project skeleton, authentication, shared data), then
  features in dependency order, highest risk or highest value early.
- **Design review** per milestone: `user` for the milestones whose
  technical design the user should see before they are built (the
  foundation, the data model, authentication, new screens), `auto` for the
  rest. Platform decides whether this is used (`design_approval:
  critical`).

Offer one or two alternatives with what they trade.

Ask the user to choose or change it. Write `roadmap.md`, the history entry,
and a project ADR when the order follows from a technical dependency or
risk that developers need to know. Add every target feature to the features
table in `STATUS.md` with `plan` `not started`, its increment, and `Live in`
`old`.

Increments need their own issues besides the features': the routing change,
the data steps, and the coexistence tests on staging. The planners add them
to the plan of the increment's first feature, or the roadmap names a
feature for them.

## 4. Draft the feature plans

Spawn one `reforge:planner` agent per target feature, up to five at a time
and within `max_agents`, in parallel. Give each, with absolute paths:

- the target project path and `doc_language`;
- the feature name, its `to-be.md`, the `as-is.md` files in its `from` list;
- `drivers.md`, `improvements.md`, `architecture.md`, `roadmap.md`, the
  accepted ADRs and the ADRs of this phase;
- the issue size agreed in step 2;
- the path to write;
- the content of `templates/plan.md` and `conventions.md`, pasted into the
  prompt.

A planner leaves decisions it cannot make under "Open questions" and reports
them.

## 5. Agree on each feature plan with the user

Go through the features in roadmap order, one at a time. For each:

1. Show the plan in a compact form: the approach, the issues with their
   milestones and sizes, and every open decision with your recommendation.
   If many issues are S, merge them into the issues they belong to before
   showing the plan. Show which issues are marked Merge `user`.
2. Ask the user to approve it or say what to change. Questions with clear
   alternatives go as options, recommendation first.
3. Record every answer as a history entry. Every technical decision (the
   approach the user approves, how an interface is split, a spike for an
   unknown) is also a project ADR, linked from the plan's "Related ADRs".
   The approved approach is itself such a decision: a plan always links at
   least one ADR from this phase.
4. Apply the changes: small ones yourself, larger ones by running the
   planner again with the decisions.
5. Set the feature's `plan` to `agreed` in `STATUS.md` and its work item to
   `done` in `progress.md`, then move to the next feature.

If the user wants to move a feature boundary or change a design decision,
that belongs to Architecture: explain that it means reopening it (see
"Reopening an approved phase" in `router.md`) and ask how to proceed.

## 6. Write the review page

Run the lint first: it checks that every behaviour and adopted improvement
in each `to-be.md` is covered by an issue, that milestones and dependencies
exist and that there are no dependency cycles. Fix every error.

Write `phases/03-plan/README.md` from `templates/phase-review.md`:

- **What you are approving:** the roadmap, the feature plans and the
  decisions below; and that, on approval, the milestones and issues are
  created in the tracker (name the repository, and give the number of
  milestones, of issues per milestone and the labels), or that there is no
  tracker. The approval is the yes to that list: no second question
  follows.
- **Summary:** the order of work, the milestones with their issue counts,
  the total size, the riskiest issues; the milestones whose design the user
  reviews and the number of issues marked Merge `user`, which the user
  reviews under the `pr-risk` merge policy.
- **System diagram:** the dependency diagram from `roadmap.md`.
- **Features:** one row per feature linking its `plan.md`, with its issue
  count.
- **Decisions:** every ADR of this phase.

Set the documents to `in-review` and the phase to `in review` in
`STATUS.md`. Render the review page to HTML and give the user the link.

## Approval

Follow `phases/approval.md`, then publish at once, in the same turn. The handoff goes from Plan to
Connect:

- **Goal of the next phase:** every tool, login, permission and service the
  remaining phases need is set up on this machine and checked.
- **Binding decisions:** every accepted ADR, one line each.
- **What to read:** `architecture.md` for the stack and the infrastructure
  decisions, `roadmap.md`, the tracker settings in `.reforge.yml`.

### Publish milestones and issues

Skip this when the tracker is `none`.

1. Check access: `gh auth status` and `gh repo view <tracker_repo>`. If it
   fails, tell the user what to run (for example `! gh auth login`) and
   stop; `/reforge:start` resumes publishing later.
2. Creating issues is visible to everyone with access to the repository,
   so it needs the user's explicit yes: the approval of a review page that
   listed what will be created (see "Write the review page") is that yes.
   Ask again only when the list changed after the review page was written
   (other milestones, another repository), showing the new list: a publish
   that waits for a second yes stalls Build, which needs the issue numbers.
3. Create `phases/03-plan/issues.md` from `templates/issues.md` if it does
   not exist. It is the resume point: skip every row that already has a
   tracker link. One row per issue, never a range of issues in one row:
   Build matches pull requests to work items through it.
4. Create the labels and milestones that do not exist yet (match milestones
   by title). Record each link as soon as it exists.
5. Create the issues in dependency order, so each body can reference the
   issues it depends on by number. Before creating one, search the
   repository for an open issue with the `reforge` label and the same title;
   reuse it if found. The body holds the issue's details from `plan.md`, its
   acceptance criteria, and the paths of the documents it comes from.
   Write the body to a temporary file and check it first:
   `python3 <skill dir>/scripts/leaks.py <workspace> <file>`.
   If it reports a secret, do not create the issue: fix the plan and tell
   the user. Record
   each link in `issues.md` immediately.
6. Write a history entry with the result and commit `issues.md`. Give the user the link to the
   repository's milestones.
