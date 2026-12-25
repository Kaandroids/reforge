<p align="center">
  <img src="docs/images/logo.svg" width="112" alt="Reforge logo">
</p>

<h1 align="center">Reforge</h1>

<p align="center">
  <b>Rewrite a legacy system without losing what it was meant to do.</b><br>
  Spec-driven rewriting for Claude Code: Reforge reads the old system's intended behaviour into a checked specification,<br>
  then designs, plans, builds and proves the new system against it, phase by phase, each approved by you.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-d97757" alt="Claude Code plugin">
  <img src="https://img.shields.io/badge/python-standard%20library%20only-3776ab" alt="Python standard library only">
  <img src="https://img.shields.io/badge/tests-227-brightgreen" alt="227 tests">
</p>

<table align="center">
  <tr>
    <td align="center"><h3>30 / 30</h3>behaviours of a legacy system<br>found with the right state</td>
    <td align="center"><h3>17 / 17</h3>planted traps caught:<br>races, dead code, broken promises</td>
    <td align="center"><h3>4</h3>security holes caught in a<br>real design before approval</td>
  </tr>
</table>

<p align="center">
  <img src="docs/images/tour.gif" width="900" alt="A tour of a Reforge review page: the Map, a feature, the Architecture, a Build milestone, the status">
</p>

**Why.** Rewrites fail less on the new code than on the old system's
behaviour nobody wrote down: the rule hidden in a validator, the half-built
feature users rely on, the bug clients work around. Reforge first maps what
the old system is *meant* to do, with evidence from its code, documentation
and history, has independent agents check that map, and only then designs,
plans and builds the new system against it. Every change of behaviour is a
recorded decision; everything else must stay the same, and is tested.

**Spec-driven, starting from code you already have.** Spec-driven
development writes down what a system must do before the code, and holds
the code to it. For a new product the spec starts from an idea; for a
rewrite it already exists, scattered through the old code. Reforge recovers
it, has you decide what changes, and keeps one thread from there to the end:
every issue's acceptance criteria, every design and every test traces back
to a numbered behaviour, and a feature is done when each of its behaviours
is proven by a passing test. At the end the specification moves into the
new project, so its developers keep working spec first.

> **Status:** every phase is written, and the lint, gate and scripts are
> covered by 227 tests. Every phase, Review and going live included, has run
> end to end on two systems: ShopLite, the eval's planted legacy system, and
> [Shortforge](https://github.com/Kaandroids/shortforge), a rewrite of the
> PHP URL shortener YOURLS. See [Results](#results) and
> [Limitations](#limitations).

## Contents

- [How it works](#how-it-works)
- [The specification thread](#the-specification-thread)
- [Results](#results)
- [Example output](#example-output)
- [Quick start](#quick-start)
- [Phases](#phases)
- [Principles](#principles)
- [What Reforge never does without you](#what-reforge-never-does-without-you)
- [Layout](#layout)
- [Limitations](#limitations)
- [Development](#development)
- [Engineering notes](docs/engineering-notes.md)

## How it works

Reforge moves the work through fixed phases. Each phase produces written
documentation, stops at your approval, and hands off to the next phase through
files, never through conversation history.

```mermaid
flowchart TB
  subgraph decide [Understand and decide]
    direction LR
    map([1 Map]) -->|approve| arch([2 Architecture]) -->|approve| plan([3 Plan])
  end
  subgraph deliver [Build and hand over]
    direction LR
    conn([4 Connect]) -->|approve| plat([5 Platform]) -->|approve| build([6 Build]) -->|approve| review([7 Review])
  end
  decide -->|approve| deliver
```

Inside a phase, the main session coordinates and specialised subagents do
the work: agents that **write** (mapper, designer, planner, implementer,
spec writer, on a cheaper model) and agents that **check** (map verifier, architecture
reviewer, code, security and parity reviewers, on a strong model). A
reviewer's finding is a claim too: it is settled against the code before
anything changes, and recorded with the evidence read.

```mermaid
flowchart LR
  user([You]) -->|answers, /reforge:approve| main[Main session]
  main -->|spawns| writers[Writers: mapper, designer, planner, implementer]
  main -->|spawns| checkers[Checkers: verifier, reviewers]
  writers --> docs[(Workspace documents)]
  checkers -->|findings| main
  gate{{Gate hook}} -.->|guards every write| docs
  lint{{Lint}} -.->|checks before review and approval| docs
```

Deterministic code holds the agents to the process:

- **The gate** (`PreToolUse` hook) refuses a write that breaks the phase
  order, changes an approved document, contains a secret, writes to the old
  system or to Reforge itself, or records an approval you did not give. Your
  `/reforge:approve` is recorded by a second hook and approves one phase, in
  the session you typed it in.
- **The lint** checks what can be checked: templates followed, every claim
  citing a `<source>/<path>:<line>` that exists, every behaviour of the old
  system either carried into the new design or dropped by decision, every
  finding settled with evidence, approved documents unchanged since their
  approval commit.
- **The review page** renders a phase's documents and diagrams as one HTML
  page, the only thing you must read to approve.

## The specification thread

Each phase turns the specification into the next, more concrete form, and
each form is checked against the one before:

```mermaid
flowchart LR
  asis[As-is spec<br>Map] --> tobe[Target spec<br>Architecture]
  tobe --> ac[Acceptance criteria<br>Plan]
  ac --> design[Technical design<br>Build]
  design --> tests[Code and tests<br>Build]
  tests --> proof[Parity proof<br>Build and Review]
  proof --> living[Living spec in the<br>new project, Review]
```

| Form | Where | Checked by |
|---|---|---|
| **As-is spec**: each feature's intended behaviour, row by row (`orders#B6`), with the evidence and how the code does against it | `features/<f>/as-is.md` | a verifier agent against the code; the lint for every cited line |
| **Target spec**: what each feature will do, every old behaviour kept, changed by a decision (an improvement or ADR) or dropped by one | `features/<f>/to-be.md` | the architecture reviewer for lost behaviour; the lint for every behaviour accounted for |
| **Acceptance criteria**: issues that cover every behaviour and adopted improvement | `features/<f>/plan.md`, the tracker | the lint for coverage and dependencies |
| **Technical design**: modules, interfaces, data and mockups per milestone, before any code | `docs/design/` in the new project | you, when agreed |
| **Code and tests**: one issue per pull request | the new project | code and security reviewers, CI |
| **Parity proof**: each behaviour `verified` or `changed-on-purpose` by a named, passing test, or a gap you accepted | milestone reports, `phases/07-review/parity.md` | parity reviewers, the lint |
| **Living spec**: every rule the system follows now, with the test that proves it, in the project's own words and ids | `docs/spec/` in the new project | the specification's pull request |

The workspace keeps the record of how the spec was reached: the history,
the decisions and the proofs. The new project keeps the spec itself, and a
rule in its `CONTRIBUTING.md`: a change of behaviour changes the spec
first, then the test, then the code, in one pull request.

## Results

### Shortforge: YOURLS rewritten, every phase

[YOURLS](https://github.com/YOURLS/YOURLS) 1.10.6, a self-hosted URL
shortener in PHP and MySQL, rewritten as
[Shortforge](https://github.com/Kaandroids/shortforge) (TypeScript, React,
PostgreSQL, Docker) by Reforge 0.6.0, run headless with Claude playing the
user and taking Reforge's recommendation on every question. Its first
release went live on a local test installation standing in for production.

| What | Result |
|---|---|
| Map | 8 features of the old system, 443 behaviour rows, each citing the line it rests on |
| Architecture and Plan | 7 target features, 32 project ADRs; 51 issues in 6 milestones, 46 of them in the first release |
| Build | all 46 issues merged, in 66 pull requests with the designs and fixes, CI green; about 3,700 unit and integration tests and 134 browser tests; screenshots of every new screen next to its mockup |
| Parity | **83** behaviours verified and **295** changed on purpose, each by a named, passing test; **2** accepted gaps, both planned for the second release |
| Security | no critical or high finding; one medium (a sign-in lockout an attacker could hold) fixed before go-live; of seven low findings, three fixed and four accepted with reasons |
| Data | a rehearsed import of a real YOURLS database: links and click history, on MariaDB and MySQL |
| Cost, API prices | **482 USD** in total: Map 28, Architecture 27, Plan 9, Build and Review the rest |

The run found its own weak spots, fixed in the next release: Build's
progress table fell behind the merged pull requests, mockups were HTML that
a pull request does not show, and publishing the issues waited for a second
yes after the Plan approval. Reforge's workflow was not helped from outside:
CI failures and review findings were handled by the run itself.

### ShopLite: the eval

Measured with the eval in [`eval/`](eval/README.md): ShopLite, a small legacy
system (Flask and plain JavaScript) with 17 planted traps, run headless on
Reforge 0.5.4 and scored against an answer key.

| What | Result |
|---|---|
| Map: behaviours found with the right state | **30 / 30** in three complete runs |
| Map: planted traps caught | **17 / 17**: an endpoint the client never calls, an invoice the docs promise but nobody built, a discount boundary the code gets wrong against README and test, a race, intent stated only in a commit message, a time zone, three security risks |
| Verifier: planted errors named | **5 / 5** |
| Settling findings: true applied, false rejected | **5 / 5** and **4 / 4**, each with the line that shows why |
| Architecture: defects and risks decided as fixes | **14 / 14**, judgement calls decided **5 / 5**, working behaviour kept **11 / 11** |
| Plan | 26 issues (19 medium), 4 milestones, 19 project ADRs |
| Cost and time, API prices | Map about 6 USD and 11 minutes; setup to Plan 23 USD and 50 minutes |
| End to end, through the first Build milestone (Reforge 0.5.5) | a private GitHub repository with 23 tracker issues; 11 pull requests merged, 22 / 22 CI runs green, 329 tests in the new project; 55 review findings (37 applied, 8 rejected with evidence, 10 left open); parity of the built feature **31 / 31** rows proven by a named test; 52 USD in total |
| End to end, through Review (Reforge 0.5.6) | 23 issues and a Hardening milestone, 45 pull requests, 1,095 tests; parity **98 / 98** rows (44 verified, 54 changed on purpose) and **25 / 25** improvements; 135 USD in total |

On a real system (a Spring Boot and Angular application of about 180 files),
the Map described 319 behaviours of seven features, and the architecture
reviewer found four security holes in the first draft of the new design,
among them an account takeover through Google sign-in, all fixed before
approval.

How these numbers were reached, and what broke on the way, is in the
[engineering notes](docs/engineering-notes.md).

## Example output

A row of the Map (`features/orders/as-is.md`): the expectation in product
language, the evidence it rests on, and how the code does against it.

| ID | Expected behaviour | Type | Evidence | State | Confidence |
|---|---|---|---|---|---|
| B6 | Orders of 100 EUR or more get 10 % off (README, form text, test). The code discounts only above 100, so exactly 100.00 pays full price. | rule | `backend/orders.py:16`, `backend/tests/test_orders.py:8` | defect | verified |

A finding of the verifier and how it was settled (`phases/01-map/findings.md`):

| ID | Reviewer | Document | Finding | Outcome | Evidence |
|---|---|---|---|---|---|
| F3 | map-verifier | customers | Missed: an old error stays under the form after a successful add | applied | `frontend/js/customers.js:36` |

The decision that fixes a risk (`improvements.md`), linked to the project ADR
that records it in the new project:

| ID | Improvement | Kind | Source | Decision |
|---|---|---|---|---|
| I9 | Simultaneous requests cannot break rules: atomic status changes | harden | orders#B15 | adopt |

![The Architecture review page](docs/images/review-architecture.png)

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

### Commands

```
/reforge:start [path]   set up, or continue where it stopped
/reforge:status         show where the project stands, with a link to the HTML overview
/reforge:approve        approve the phase that is in review
```

## Phases

| # | Phase | What happens | You approve |
|---|---|---|---|
| 1 | Map | Subagents read the old system's code, documentation and history, never run it, and describe each feature: what it was meant to do, how it does it, what looks wrong, and which kinds of personal data it stores. Independent verifiers check every document against the code. | the map |
| 2 | Architecture | You set the goals and constraints, including which laws apply to the personal data found; Reforge proposes options for the stack, the structure and every improvement, and you decide. Each feature gets a target design, with its screens and low-fidelity prototypes of the new ones; a reviewer checks it for lost behaviour and contradictions. | the architecture and the prototypes |
| 3 | Plan | A roadmap and, per feature, issues with acceptance criteria, agreed one feature at a time; each issue marked for your review or not, each milestone for a design review or not. Then milestones and issues are created in your tracker. | the plan |
| 4 | Connect | Reforge works out which tools, logins, permissions and MCP servers the rest needs, checks them, and helps you set up what is missing. | the connections |
| 5 | Platform | Infrastructure architecture, delivery workflow (who merges: you, the agents, or you for the risky changes; which designs you approve), CI/CD, environments, infrastructure as code, observability; then the project skeleton. | the platform, with green CI |
| 6 | Build | Increment by increment, and in each, milestone by milestone: a technical design with mockups of its screens, then each issue in its own worktree and pull request, reviewed by code and security reviewer subagents and by you as agreed; your review comments go back to the implementer. Each milestone ends with an end-to-end run of the application, screenshots next to the mockups, and a parity check of what it built. Each increment ends with its parity and security proof, a staging rehearsal of its data and coexistence, and a go-live plan your team carries out. | the designs and pull requests you chose, each milestone and increment |
| 7 | Review | The close-out: every behaviour and improvement proven across the whole system, a security review of the whole, production evidence for the requirements, the specification handed to the new project (`docs/spec/`, every rule with its test), nothing left on the old system. | the hand-over |

Every phase records its progress, so `/reforge:start` resumes an interrupted phase
without redoing work or asking answered questions again.

## Principles

1. **The old system's intent is the spec.** It is read from the code, the
   documentation and the history. Whether the old system works does not
   matter; what it was meant to do does.
2. **Spec first, to the end.** The code follows the spec, never the other
   way round: a behaviour changes in the spec, by a recorded decision,
   before any code changes, and it is done when a passing test proves it.
3. **Move in increments.** Features move to the new system in increments
   while the old one keeps serving the rest, behind routing, with shared
   identity and data designed up front. A big bang is a single increment.
4. **Improve, don't port.** The rewrite keeps what works, fixes defects,
   finishes what was half-built and uses the new stack to do better. Every
   change of behaviour is a recorded decision; everything else must stay the
   same, and is tested.
5. **Documentation is the product of every phase.** Nothing moves forward
   without a reviewed document.
6. **Handoffs are files.** Each phase starts with a clean context and reads
   only the previous phase's handoff and the documents it points to.
7. **Two decision records that never mix.** The history records every exchange
   between the agent and you: what was found, what was proposed, what you
   said, what was decided. Project ADRs record the decisions about the new
   system and belong to the new project.
8. **The new project stands alone.** Its code, ADRs, specification and
   documents never refer to the Reforge workspace; you can hand it over
   without Reforge.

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
  From Build on, the new project's main branch changes only through pull
  requests: a hook refuses commits on it, pushes to it, and force pushes.

## Layout

<details>
<summary>The workspace and the new project, file by file</summary>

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
  docs/spec/                living specification per feature, every rule with its test (Review)
```

The workspace can also live inside a single source repository, and the new
project inside the workspace; setup offers both.

</details>

## Limitations

- **No real production yet.** Every phase has run on two systems, but both
  went live on a local test installation: a big bang with no live users. An
  increment that shares traffic and data with a running old system, and
  staging checks against real infrastructure, have not met a real system
  yet.
- **The living specification is new.** Handing `docs/spec/` to the new
  project was added after the Shortforge run and has not run end to end.
- **Built for medium and large systems.** For a small application the full
  process (seven phases, an approval each, a document per feature) costs more
  than it saves.
- **Cost depends on the system and your plan.** On API prices, the Map of a
  20-file system is about 6 USD and setup to Plan about 23 USD; Build, with
  an implementer and two reviewers per issue, costs far more: about 4 USD
  per issue on ShopLite and about 9 on Shortforge, 482 USD for the whole
  YOURLS rewrite. On a plan with a usage limit, `max_agents` spreads the
  work over time.
- **The gate is a heuristic for shell commands.** It reads a command's text
  before it runs; a write hidden in a script file, an alias or a generated
  command is not seen. The lint catches changed approved documents
  afterwards, and branch protection on the remote is the real guard for the
  main branch.
- **The eval measures one small system.** It catches regressions in Map,
  Architecture and Plan; it is not proof of quality on every codebase.
  Shortforge shows a whole run on a real one, without an answer key.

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

```sh
python3 -m unittest discover -s tests                    # all tests
python3 skills/reforge/scripts/lint.py <workspace>       # check a workspace's documents
python3 skills/reforge/scripts/lint.py <workspace> --file <doc>  # only one document
python3 skills/reforge/scripts/render.py <workspace> [phase]
python3 skills/reforge/scripts/doctor.py <workspace>     # check its connections
```

The gate's shell check is a heuristic, measured on `tests/shell_corpus.txt`:
shell commands labelled with what they write. When a run shows the gate
refusing a read or letting a write through, add the command there.

### Trying a change end to end

<details>
<summary>Run the eval, or try a change on a system of your own</summary>

The tests cover the scripts; the phases themselves only show their
behaviour on a real system. Hooks and the `reforge:*` agents come from the
plugin Claude Code loaded at startup, so a change is tried only in a session
started with `--plugin-dir` (or after the release is installed); a session
running the marketplace copy still runs the old gate and agents.

For a repeatable measurement, run the eval (see [`eval/README.md`](eval/README.md)):
it builds ShopLite, a small legacy system with planted traps, runs Reforge on
it headless and scores Map, Architecture and Plan against an answer key.

```sh
python3 eval/run.py /tmp/eval-1 --until plan     # about 25 USD on 0.5.4
python3 eval/run.py /tmp/e2e-1 --until build --budget 70 --repo you/throwaway
                                                 # through the first Build milestone: about 52 USD on 0.5.5
python3 eval/run.py /tmp/e2e-1 --resume --until build   # continue after a usage limit
python3 eval/mutate.py /tmp/eval-1 /tmp/mut-1    # verifier catch rate, settling of false findings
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

</details>

### This repository

<details>
<summary>Every folder and script, and what it does</summary>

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
    progress.py             brings Build's work items in line with the pull requests
    doctor.py               checks tools, logins, permissions and MCP servers
    register.py             lets the gate find a workspace's sources and new project
    migrate.py              upgrades a workspace's documents to the current format
    render.py               renders the documents to an HTML page
agents/                     the subagents, available as reforge:<name>
tests/                      tests for the scripts, with fixture projects
eval/                       ShopLite, its answer key, and the scripts that run and score Reforge on it
docs/                       engineering notes and the README's images
```

</details>

## License

[MIT](LICENSE) © 2026 Kaan Kara
