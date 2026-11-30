# Phase 5: Platform

Decide where and how the new system runs and how work reaches it, then build
that platform: the project skeleton, CI/CD, environments, infrastructure as
code and observability. After this phase, an empty but deployable project
exists and every change to it goes through the agreed workflow.

This phase is interactive and runs in the main session. Run the doctor first
(see `router.md`).

Output:

```
in the new project:
  docs/architecture/infrastructure.md   from templates/infrastructure.md
  CONTRIBUTING.md                       the delivery workflow, for people and agents
  the skeleton, CI/CD, IaC and observability configuration
  <adr_dir>/NNNN-<slug>.md              one project ADR per decision
in the workspace:
  phases/05-platform/README.md          review page
  .reforge.yml                          the build settings (step 3)
```

Every decision below is a history entry; every decision about the new
system is also a project ADR. Ask each topic with two or three realistic
options, what each costs, which drivers it serves, and your recommendation
first. Skip what Architecture already decided; cite its ADR instead.

## 1. Start from the handoff

Read `phases/04-connect/HANDOFF.md`, `connections.md`, `architecture.md`,
`drivers.md` and the accepted ADRs.

## 2. Infrastructure architecture

Decide, as the architect of the running system:

- **Runtime:** containers on a managed service, Kubernetes, serverless, a
  platform-as-a-service, virtual machines.
- **Managed services:** database, cache, queue, object storage, email, and
  their sizes.
- **Network:** public endpoints, private networking, TLS, domains.
- **Environments:** which exist (dev, staging, prod, previews), how they
  differ, how data is kept apart.
- **Region and data residency**, from the drivers.
- **Cost:** a monthly estimate per environment, with the assumptions.

Write `docs/architecture/infrastructure.md` in the new project, with a
deployment diagram. Like every new-project document it stands on its own:
no links to the workspace, no Reforge ids.

## 3. Delivery workflow

Ask, recommendation first:

- **How code reaches the main branch:**
  1. Protected main and a pull request per issue; reviewer agents review,
     CI must pass, **the user merges** (recommended).
  2. The same, but the pull request merges itself once CI passes and the
     reviewer agents approve; the user reviews each milestone as a whole.
  3. By risk: the user reviews and merges the pull requests of issues
     marked `user` in the Merge column of the plans (authentication,
     permissions, personal data, data migrations, secrets, infrastructure)
     and those with a security finding; the rest merge themselves as in 2.
  4. Agents commit to a `develop` branch; one pull request per milestone
     from `develop` to main, merged by the user.
- **Review rules:** approvals required, CODEOWNERS, a pull request template,
  branch naming (`issue/<number>-<slug>`), commit message style.
- **How many issues are built in parallel**, each in its own worktree
  (recommended: 2 or 3; more makes reviewing harder). When `max_agents` is
  set, say that it still applies: each issue in review runs two reviewers
  at once.
- **Technical design approval:** whether the user approves the technical
  design, with the mockups of new screens, at the start of every milestone
  (`always`), only for the milestones marked `user` in the Design review
  column of `roadmap.md` (`critical`), when asked (`ask`) or never
  (`never`). Recommended: `always` for a small project, `critical` when
  there are many milestones.

Record the workflow as a project ADR and in `CONTRIBUTING.md`. Save the
settings in `.reforge.yml`:

```yaml
build:
  merge: pr-user | pr-risk | pr-auto | develop
  parallel: 2
  design_approval: always | critical | ask | never
  main_branch: main
```

Then bring Build's permissions in line with the workflow. Connect wrote them
to the new project's `.claude/settings.local.json` before the merge policy
was known: with `pr-auto` or `pr-risk`, allow `gh pr merge`; with `pr-user`
or `develop`, deny it, since the user merges. Under `pr-risk` the session
merges only the pull requests the policy leaves to it; the rule is in
`phases/06-build.md`, the permission cannot tell them apart. Change the list with the user's yes and
update its description in `connections.md`.

## 4. CI

Decide the provider (GitHub Actions when the project is on GitHub) and the
checks every pull request runs: build, tests, lint and formatting, the
end-to-end tests when the system has a user interface (the application
started as in production, `docker compose` when it uses it, and browser
tests such as Playwright against it), a secret scan (gitleaks or similar; the new project does not use Reforge's scanner),
dependency vulnerability scanning, and the coverage gate if any.

## 5. Environments and deployment

Decide how a change travels: which branch deploys where, automatically or
on approval; the deployment strategy (rolling, blue-green, canary); database
migrations during deploys; rollback. Configuration and secrets per
environment: a secret manager or the CI provider's environment secrets, and
how CI authenticates to the cloud (OIDC, no long-lived keys). Production is
deployed by CI only.

## 6. Infrastructure as code

Decide the tool (Terraform, OpenTofu, Pulumi, CDK, ...), where the state is
kept and locked, and how the code is laid out per environment.

## 7. Observability

Decide logging (structured, where it goes), metrics, tracing, error
tracking, uptime checks and the first alerts, with the vendor or the
self-hosted option.

## 8. Connections

Every tool and service decided above that is not in `connections.md` yet is
added now and set up, as `phases/04-connect.md` ("Adding a connection
later") describes. Run the doctor until everything required passes.

## 9. Build the platform

1. Create a worktree of the new project for the platform work:
   `git -C <new_project> worktree add <workspace>/.worktrees/platform -b platform/skeleton`
   (add `.worktrees/` to the workspace's `.gitignore`). If the new project
   has no commit yet, make an empty initial commit on the main branch first.
2. Spawn `reforge:devops` with the worktree path, `infrastructure.md`, the
   ADRs of this phase, `architecture.md` and `CONTRIBUTING.md`. It builds the
   skeleton for the chosen stack (build files, layout, a health endpoint,
   test setup, and when the system has a user interface the end-to-end
   setup with one browser test that opens the start page), the CI workflows, the IaC code for every environment, the
   observability configuration, the pull request template and CODEOWNERS,
   and a README for the new project. It commits on its branch and reports.
3. If the new project has no remote yet, propose creating it (`gh repo
   create`, private by default) and pushing; do it only after the user's yes.
4. Open the pull request (check its body with `scripts/leaks.py` first) and
   wait for CI. Fix failures with the devops agent until CI passes.
5. The user merges this first pull request, whatever the merge policy.
6. **Repository rules:** show the branch protection and settings that the
   workflow needs, and apply them with `gh api` only after the user's yes.
7. **Infrastructure:** run the IaC plan for dev (and staging if decided) and
   show the user what it would create and roughly what it costs. Applying
   creates real resources and costs money: apply only after the user's
   explicit yes, environment by environment, or let the user apply it.
   Never apply production from this machine.
8. Deploy the skeleton to dev through the pipeline and check the health
   endpoint, when the user has applied dev.
9. Remove the worktree.

## 10. Write the review page

Write `phases/05-platform/README.md` from `templates/phase-review.md`:

- **What you are approving:** the infrastructure, the delivery workflow and
  the platform as built.
- **Summary:** runtime and services, environments and their state (planned,
  applied, deployed), the CI checks with a link to the green run, the merge
  policy, the monthly cost estimate.
- **System diagram:** the deployment diagram.
- **Decisions:** every ADR of this phase.

Set the phase to `in review` and render the review page.

## Approval

Follow `phases/approval.md`. Approve only with a green CI run on the main
branch; link it in `APPROVAL.md`. The handoff goes from Platform to Build:

- **Goal of the next phase:** the milestones of `roadmap.md`, built issue by
  issue through the agreed workflow.
- **Binding decisions:** every accepted ADR, one line each; the build
  settings in `.reforge.yml`.
- **What to read:** `CONTRIBUTING.md` and `infrastructure.md` in the new
  project, `roadmap.md`, the first milestone's plans.
