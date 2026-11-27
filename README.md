# Reforge

A Claude Code plugin that rewrites an existing system as a new, standalone
project: on a new stack, improved where you choose, with every decision
recorded and every phase approved by you.

Reforge moves the work through fixed phases. Each phase produces written
documentation, stops at your approval, and hands off to the next phase through
files, never through conversation history. Hooks enforce the order: a phase
cannot start until the previous one is approved.

> Status: every phase is written, and the lint, gate and scripts are covered by
> tests. Setup, Map, Architecture and Plan have run on real systems and are
> measured by the eval (`eval/`); Connect, Platform, Build and Review have not
> yet run end to end.

## Quick start

1. **Install** the plugin, in Claude Code:

   ```
   /plugin marketplace add Kaandroids/reforge
   /plugin install reforge@reforge-marketplace
   ```

   or from a shell: `claude plugin marketplace add Kaandroids/reforge`, then
   `claude plugin install reforge@reforge-marketplace`.

2. **Start** in an empty folder, which becomes the Reforge workspace:

   ```sh
   mkdir my-project-reforge && cd my-project-reforge
   claude
   ```

   and type `/reforge:start`.

3. **Answer the setup questions.** Each comes with a recommended option you can
   change:
   - **Sources:** the old system's repositories or folders, for example a
     backend and a frontend. Local paths or git URLs. They are only read.
   - **Workspace:** where the Reforge documents live. Recommended: the folder
     you started in, backed up to a private GitHub repository: it holds every
     decision and the whole history of the project.
   - **New project:** where the new system is built. Recommended: a new
     repository next to the workspace, standalone from the start.
   - **Branches** in the repositories Reforge commits to.
   - **Language, names and the model of each subagent.** The agents that
     check (verifiers and reviewers) stay on a strong model: they catch the
     errors every later phase would build on.
   - **How many subagents run at once**, or no limit. A limit spreads the
     same work over time, so a plan with a usage limit lasts.

The answers are saved in `.reforge.yml` in the workspace. From then on, run
`/reforge:start` again from the workspace, a source or the new project, and it
continues where it stopped.

**Requirements:** Claude Code, `git`, `python3` (standard library only). The
GitHub CLI (`gh`) when sources or the new project live on GitHub. Later phases
check and help set up whatever else your decisions need.

## Commands

```
/reforge:start [path]   set up, or continue where it stopped
/reforge:status         show where the project stands, with a link to the HTML overview
/reforge:approve        approve the phase that is in review
```

## Phases

| # | Phase | What happens | You approve |
|---|---|---|---|
| 1 | Map | Subagents read the old system's code, documentation and history, never run it, and describe each feature: what it was meant to do, how it does it, what looks wrong. | the map |
| 2 | Architecture | You set the goals and constraints; Reforge proposes options for the stack, the structure and every improvement, and you decide. Each feature gets a target design. | the architecture |
| 3 | Plan | A roadmap and, per feature, issues with acceptance criteria, agreed one feature at a time. Then milestones and issues are created in your tracker. | the plan |
| 4 | Connect | Reforge works out which tools, logins, permissions and MCP servers the rest needs, checks them, and helps you set up what is missing. | the connections |
| 5 | Platform | Infrastructure architecture, delivery workflow (merge policy, reviews), CI/CD, environments, infrastructure as code, observability; then the project skeleton. | the platform, with green CI |
| 6 | Build | Increment by increment, and in each, milestone by milestone: a technical design, then each issue in its own worktree and pull request, reviewed by code and security reviewer subagents. Each increment ends with its parity and security proof, a staging rehearsal of its data and coexistence, and a go-live plan your team carries out. | each milestone and increment |
| 7 | Review | The close-out: every behaviour and improvement proven across the whole system, a security review of the whole, production evidence for the requirements, nothing left on the old system. | the hand-over |

Every phase records its progress, so `/reforge:start` resumes an interrupted phase
without redoing work or asking answered questions again. Every review comes
with an HTML page that renders the documents and diagrams.

## Principles

1. **The old system's intent is the spec.** It is read from the code, the
   documentation and the history. Whether the old system works does not
   matter; what it was meant to do does.
2. **Move in increments.** Features move to the new system in increments
   while the old one keeps serving the rest, behind routing, with shared
   identity and data designed up front. A big bang is a single increment.
3. **Improve, don't port.** The rewrite keeps what works, fixes defects,
   finishes what was half-built and uses the new stack to do better. Every
   change of behaviour is a recorded decision; everything else must stay the
   same, and is tested.
4. **Documentation is the product of every phase.** Nothing moves forward
   without a reviewed document.
5. **Handoffs are files.** Each phase starts with a clean context and reads
   only the previous phase's handoff and the documents it points to.
6. **Two decision records that never mix.** The history records every exchange
   between the agent and you: what was found, what was proposed, what you
   said, what was decided. Project ADRs record the decisions about the new
   system and belong to the new project.
7. **The new project stands alone.** Its code, ADRs and documents never refer
   to the Reforge workspace; you can hand it over without Reforge.

## What Reforge never does without you

- **Approve a phase.** Only your own `/reforge:approve` does, for one phase,
  in the session you typed it in; a hook refuses approvals the agent writes by
  itself or a subagent writes, and approvals while the documentation checks
  fail.
- **Change Reforge itself.** A session working in a workspace cannot edit
  Reforge's gate, lint, scripts or instructions; when Reforge seems wrong, the
  agent tells you instead.
- **Change the old system.** Sources are read-only; a hook blocks writes.
- **Handle credentials.** Logins are yours; Reforge gives you the command.
- **Write documents behind the gate's back.** Shell commands that write to
  the documents or the sources are refused; documents go through the gate.
- **Write secrets.** Documents name where a secret comes from, never its
  value; a hook blocks any write that would contain one, and issue texts are
  checked before they are published.
- **Spend money or change shared settings.** Installing tools, creating
  repositories, changing repository rules, creating cloud resources and
  deploying happen only after your explicit yes. Production is deployed by CI,
  never from your machine. Every go-live is your team's; you report it and
  Reforge records it.
- **Merge code** unless you chose automatic merging in the Platform phase.

## Layout

The recommended layout, for an old system with two repositories:

```
Old-Backend/                source "backend" (read-only)
Old-Frontend/               source "frontend" (read-only)
my-project-reforge/         the workspace, its own repository
  .reforge.yml              sources, locations, branches, models, agent limit, build settings
  docs/reforge/
    STATUS.md               where the project stands
    history/                every exchange with you, one file each
    drivers.md              goals and constraints (Architecture)
    improvements.md         what is fixed, improved or kept on purpose (Architecture)
    architecture.md         target system and old-to-new feature map (Architecture)
    roadmap.md              order of work and milestones (Plan)
    connections.md          tools, logins and services the work needs (Connect)
    features/<feature>/
      as-is.md              intent and behaviour of the old system (Map)
      to-be.md              target design (Architecture)
      plan.md               issues with acceptance criteria (Plan)
    phases/<phase>/
      README.md             review page: the one document to read before approving
      progress.md           where the phase stands, for resuming
      findings.md           every reviewer finding and how it was settled, with evidence
      HANDOFF.md            what the next phase reads
      APPROVAL.md           the approval, with commit hashes
    phases/06-build/M1.md   milestone report: pull requests, which test proves which behaviour
    phases/06-build/R1.md   increment report: parity, security, coexistence, go-live
    phases/07-review/parity.md  proof per kept behaviour and improvement
    .review/                rendered HTML review pages (ignored by git)
  .worktrees/               checkouts of the new project, one per issue (ignored by git)
my-project-next/            the new project, its own repository
  docs/adr/                 project ADRs, with their index README.md
  docs/architecture/        infrastructure (Platform)
  docs/design/              technical design per milestone (Build)
  docs/release/R1-cutover.md  go-live and rollback per increment (Build)
```

The workspace can also live inside a single source repository, and the new
project inside the workspace; setup offers both.

## Updating

```sh
claude plugin marketplace update reforge-marketplace
claude plugin update reforge@reforge-marketplace
```

then restart Claude Code, or run `/reload-plugins`. A workspace started with
an older Reforge keeps working: when its document format is older, the next
command offers to migrate it. A migration changes the form of the documents,
never their content, so approvals stay valid.

## Development

Load the plugin from a working copy for one session, and validate it:

```sh
claude --plugin-dir /path/to/reforge
claude plugin validate /path/to/reforge
```

After editing, `/reload-plugins` picks up the changes. Uninstall the
marketplace copy while testing a working copy: a `--plugin-dir` plugin replaces
an installed one of the same name. Bump `version` in
`.claude-plugin/plugin.json` for every release; installed copies update only
when it changes.

### Trying a change end to end

The tests cover the scripts; the phases themselves only show their
behaviour on a real system. Hooks and the `reforge:*` agents come from the
plugin Claude Code loaded at startup, so a change is tried only in a session
started with `--plugin-dir` (or after the release is installed); a session
running the marketplace copy still runs the old gate and agents.

For a repeatable measurement, run the eval instead (see `eval/README.md`):
it builds ShopLite, a small legacy system with planted traps, runs Reforge on
it headless and scores Map, Architecture and Plan against an answer key.

```sh
python3 eval/run.py /tmp/eval-1 --until plan     # about 25 USD on 0.5.4
```

By hand, on a system of your own:

1. Start `claude --plugin-dir /path/to/reforge` in an empty folder next to
   a small system, and run `/reforge:start`.
2. Answer the setup questions as a user would; keep the checking agents on
   a strong model and use `max_agents` to limit usage.
3. Approve each phase yourself with `/reforge:approve`: the agent cannot,
   by design, so a trial past Map needs you at every review page.
4. Afterwards, compare the verifiers' findings with how they were settled,
   and the gate's refusals with what was actually attempted.

```sh
python3 -m unittest discover -s tests                    # all tests
python3 skills/reforge/scripts/lint.py <workspace>       # check a workspace's documents
python3 skills/reforge/scripts/lint.py <workspace> --file <doc>  # only one document
python3 skills/reforge/scripts/render.py <workspace> [phase]
python3 skills/reforge/scripts/doctor.py <workspace>     # check its connections
```

## This repository

```
.claude-plugin/
  plugin.json               the plugin manifest
  marketplace.json          this repository as a marketplace with one plugin
hooks/hooks.json            the phase gate and the approval recorder
skills/status/SKILL.md      /reforge:status
skills/approve/SKILL.md     /reforge:approve
skills/reforge/
  SKILL.md                  /reforge:start
  router.md                 finds the workspace and runs the current phase, for all commands
  conventions.md            rules every Reforge document follows
  phases/                   instructions per phase: 00-setup, 01-map ... 07-review, approval
  templates/                document templates
  scripts/
    lint.py                 documentation checks
    gate.py                 phase gate (PreToolUse hook)
    intent.py               records your /reforge:approve (UserPromptSubmit hook)
    leaks.py                secret detection
    doctor.py               checks tools, logins, permissions and MCP servers
    register.py             lets the gate find a workspace's sources and new project
    migrate.py              upgrades a workspace's documents to the current format
    render.py               renders the documents to an HTML page
agents/                     the subagents, available as reforge:<name>
tests/                      tests for the scripts, with fixture projects
eval/                       ShopLite, its answer key, and the scripts that run and score Reforge on it
```
