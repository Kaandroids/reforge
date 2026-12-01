# Phase 2: Architecture

Design the target system. The rewrite is not a port: it keeps what the old
system does right, fixes what it does wrong, finishes what it left
half-built, and uses the new stack to do better. The old structure is
evidence, not a blueprint: the target structure follows from the user's
requirements and the chosen stack. Every change of behaviour is a decision
the user makes, and every significant choice is recorded with its reason.

This phase is interactive and runs in the main session.

Output, under `<docs_dir>`:

```
drivers.md                       requirements the design answers to, from templates/drivers.md
improvements.md                  what is fixed, improved or kept, from templates/improvements.md
architecture.md                  target system overview and feature map, from templates/architecture.md
history/NNNN-<slug>.md           one per exchange with the user, from templates/history.md

and in the new project, <new_project>/<adr_dir>/:

NNNN-<slug>.md                   one project ADR per decision about the new system
README.md                        the ADR index, from templates/adr-index.md
features/<feature>/to-be.md      one per target feature, from templates/feature-to-be.md
phases/02-architecture/README.md review page
```

## 1. Start from the handoff

Read `phases/01-map/HANDOFF.md` and what it points to: the Map review page,
then each `as-is.md`. Do not explore the code again unless a design question
needs it; when it does, cite what you read.

## 2. Establish the drivers

Ask the user what the rewrite is for and what it must satisfy. Ask in a few
rounds of questions rather than one long form, and offer a recommendation
based on the map wherever you have one. Cover:

- **Goals:** why rewrite (maintainability, scale, cost, hiring, security,
  end of life of a dependency, new product direction).
- **Target stack:** languages, frameworks and data stores the user wants, or
  "recommend one". Note team skills and anything already ruled out.
- **Infrastructure:** cloud provider or on-premises, containers, managed
  services, serverless, budget.
- **Non-functional requirements:** expected load and growth, availability,
  latency, data protection and residency, compliance, observability.
- **Constraints:** timeline, team size, what must stay compatible (API
  clients, database, URLs, integrations), whether old and new run side by side
  during migration.

**Personal data and the law.** When the Map found personal data (the
Personal data column of the features' Data tables and the Map summary),
list the categories and where they are stored, and ask the user which legal
requirements apply to them (for example retention, deletion and access
requests, consent, where data may be stored). If the user is not sure, ask
which laws and regulations apply, from where the product runs, who its users
are, its sector and its contracts with customers. Which laws apply is the
user's decision: do not assume or recommend one you cannot know, and do not
present your knowledge of a law as settled. The user's answer is a driver;
where it shapes the system, an ADR cites it. When the user says none apply,
record that as a driver too. A workspace mapped before the Personal data
column existed has none: ask the user which personal data the product holds.

Write them to `drivers.md`, each with an id (`D1`, `D2`, ...) and its source:
the user, or an `as-is.md` finding, and record the user's answers as history
entries. Show the list and let the user correct it before designing
anything.

## 3. Choose the improvements

Build `improvements.md`. Collect candidates from two sources:

1. **The map.** Every "Expected behaviour" row in the `as-is.md` files whose
   State is `defect`, `incomplete`, `risk` or `unclear`, and every defect or
   risk the Map review page names. Cite each by its row id,
   `<feature>#B<n>`, in the Source column.
2. **Your own proposals.** What a good system of this kind, on the target
   stack, has and the old one lacks, as far as the drivers call for it: a
   consistent error model, input validation, authorization checks, rate
   limits, idempotency, transactions and concurrency control, automated tests,
   observability, API documentation, security headers, secrets handling,
   accessibility of user-facing output. Also user-facing enhancements the map
   suggests (a feature that is almost there, a limit that is missing). Do not
   pad the list: every proposal names the driver or finding behind it.

For each candidate, give the options (keep as is, minimal fix, fuller
improvement), the effort, whether it is a breaking change for clients such as
a frontend or API consumers, and your recommendation.

**Recommend what the product should do, not what it does today.** The point
of this step is a better system:

- Base the recommendation on the drivers, on what serves the users, and on
  how a well-designed product of this kind behaves. Ask yourself what you
  would build if there were no old system.
- Recommend keeping the current behaviour only for a reason of its own: a
  driver, a compatibility need, clients that depend on it, a cost out of
  proportion. "It works like this today" is never the reason.
- Mark the option that is today's behaviour as such ("today's behaviour"),
  separately from the recommendation, so the user sees at a glance whether
  you recommend a change.

Present them to the user grouped by kind, a few at a time, with the
recommendation first. Ask about each item from the map individually. Your own
proposals may be offered as a multi-select list per group. Record every
decision: `adopt`, `keep`, `later` or `reject`.

- `keep` makes the old behaviour a parity requirement, even when it looks
  wrong. Clients may depend on it.
- An adopted breaking change needs a compatibility note: who must change and
  when, in the migration strategy decided next.
- Every decision is a history entry. `adopt` and `keep` decisions shape the
  new system and are also project ADRs, linked from their row in
  `improvements.md`; `later` and `reject` stay in history. Closely related
  decisions the user made in one answer may share an ADR when they cannot be
  reversed separately.

Adopted improvements can change the drivers (for example, a test coverage
target) and the system shape; take them into account in the next step.

## 4. Decide the system shape

Decide the cross-cutting questions first, because the feature design depends
on them. Typical ones:

- architectural style (modular monolith, services, serverless, ...);
- stack per layer;
- data: one database or several, schema ownership, migration of existing data;
- API style and compatibility with current clients;
- authentication and authorization;
- deployment, environments, configuration and secrets;
- observability and error handling;
- the user interface, when the system has one: component library, design
  tokens (colours, type, spacing), light and dark themes, the accessibility
  target, and whether screens stay as they are or are redesigned;
- migration strategy: big bang (everything switches at once) or incremental
  (features move in increments while the old system serves the rest), and
  for incremental, how old and new live side by side (below).

For each one:

1. Lay out two or three realistic alternatives, with what each costs and which
   drivers it serves or hurts.
2. Recommend one and say why, citing driver ids. Prefer the simplest design
   that satisfies the drivers: do not propose services, queues or extra stores
   that no driver asks for.
3. Ask the user to choose, with the recommendation as the first option.
4. Write the history entry, then the project ADR as `proposed`, and add it
   to the ADR index. The ADR states the requirements behind it in words;
   the driver ids stay in the history entry.

Skip questions the drivers already settle, and record those choices as ADRs
anyway, citing the drivers that settle them.

**An ADR is for a decision that shapes the system:** one a developer must
know before changing the code, that is costly to reverse, or that rules out
an alternative someone will propose again. A rule of one feature (a field's
format, a default, a message text, a limit) is a row of that feature's
`to-be.md`, cited by the improvement or history entry that decided it, not an
ADR. A small system usually needs ten to fifteen ADRs; thirty means feature
rules have become ADRs.

### Migration and coexistence

Recommend big bang only when the system is small, its users can accept one
switch, and a rollback of everything is acceptable. Otherwise recommend
incremental. For incremental, decide with the user, each an ADR:

- **Routing:** which requests reach the old system and which the new one,
  and where that is decided (a reverse proxy or gateway in front of both,
  the frontend, DNS per subdomain).
- **Data:** a shared database during the migration, or separate databases
  with synchronisation; and how ownership of each store moves to the new
  system, increment by increment (together with the data migration).
- **Identity:** how a user signed in on one side stays signed in on the
  other (shared token signing keys, a shared session store, a common
  identity provider). This is the most often forgotten part.
- **Frontend:** one frontend talking to both backends, or pages moving with
  their increment.

Write the result to "Migration and coexistence" in `architecture.md`.

## 5. Define the target features

Design the target features from the drivers and decisions, not by copying the
old split. A target feature may come from one old feature, merge several, take
part of one, or be new. An old feature, or part of it, may be dropped, but only
when the user agrees.

Write the feature map in `architecture.md`: one row per old feature and what
becomes of it, and one row per target feature with its `from` list. Every
entry point in every `as-is.md` must end up in exactly one target feature or
in the dropped list with a reason. Check this yourself, entry point by entry
point.

Show the map to the user and ask them to confirm or change it. Every change of
feature boundaries is an ADR.

Then complete the rest of `architecture.md` (stack, system diagram,
cross-cutting concerns, data migration, environments) by linking to the ADRs
rather than restating them.

## 6. Write the target features

Spawn one `reforge:designer` agent per target feature, up to five at a time
and within `max_agents`, in parallel. Give each, with absolute paths:

- the target project path and `doc_language`;
- the feature name, its `from` list and its scope from the feature map;
- the paths of `drivers.md`, `improvements.md`, `architecture.md`, the
  relevant ADRs and every `as-is.md` in its `from` list;
- the path to write;
- the content of `templates/feature-to-be.md` and `conventions.md`, pasted
  into the prompt.

Each designer fills "Screens and flows" from the `as-is.md` screens and the
decisions, and writes a low-fidelity prototype for every new or changed
screen that shapes the work: one self-contained HTML file per screen in
`features/<feature>/prototypes/`, clickable between the screens of a flow,
using the interface ADR's look only roughly. Screens that stay the same get
no prototype.

A designer that finds a decision it cannot make within the ADRs reports it
instead of making it. Collect the questions of all designers first, bring
them to the user together, record the answers (as ADRs only when they shape
the system, see step 4), and then revise each affected `to-be.md` once. A
revision per answer multiplies agent runs without improving the documents.

## 7. Review the design

When the designers finish, spawn one `reforge:architecture-reviewer` with the
target path and the paths of `drivers.md`, `improvements.md`,
`architecture.md`, the ADR directory and `features/`. It reports coverage gaps, missing parity requirements,
contradictions with ADRs and drivers nothing answers. Settle each finding
against the documents (see "Subagents and models" in `router.md`) and record
it in `phases/02-architecture/findings.md` (from `templates/findings.md`);
bring anything that needs a decision to the user. One extra review round at
most; what remains goes to the review page, which links `findings.md`.

Before the review ends, every agent of this phase has finished: do not end
your turn with a designer or the reviewer still running in the background
(see "Progress and resuming" in `router.md`).

## 8. Write the review page

Write `phases/02-architecture/README.md` from `templates/phase-review.md`:

- **What you are approving:** the target architecture, the feature map, the
  improvement decisions and the ADRs listed below.
- **Summary:** the stack, the system shape, how the features changed, the
  improvements adopted (and the notable ones kept or postponed), the
  breaking changes, the migration strategy and the biggest risks, each with
  the driver behind it.
- **System diagram:** the target system, from `architecture.md`.
- **Features:** one row per target feature, linking its `to-be.md`, with its
  `from` list in the notes.
- **Screens:** when there are prototypes, one row per prototype with its
  link and what it changes. Approving the phase approves them as the
  direction of the interface; the detailed look comes per milestone.
- **Decisions:** every ADR proposed in this phase.
- **Questions for you**, **Not verified**, **Out of scope** as usual.

Set the documents to `status: in-review`, the phase to `in review` in
`STATUS.md`, and add the target features to the features table. Run the lint
and fix every error before submitting the page. Render the review page to HTML and give the user the link, what to read
first and how to approve.

## Approval

Follow `phases/approval.md`. Approving accepts every ADR proposed in this
phase. The handoff goes from Architecture to Plan:

- **Goal of the next phase:** a `plan.md` per target feature with milestones
  and issues, in an order that respects the dependencies and the migration
  strategy.
- **Binding decisions:** every accepted ADR, one line each.
- **Constraints:** the drivers that limit planning (timeline, team, parallel
  run).
- **Open items:** unresolved questions and unverified behaviour.
- **What to read:** `architecture.md` for the shape and the feature map,
  `improvements.md` for what changes on purpose, each `to-be.md` for the work,
  `as-is.md` only for parity details.
