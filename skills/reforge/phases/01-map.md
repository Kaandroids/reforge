# Phase 1: Map

Describe the existing system feature by feature: what it was meant to do,
and how the code does it, with evidence. Whether the old system runs, or runs
correctly, does not matter; the map captures its intent. That intent is the
specification the rewrite is built from, so a wrong or missing fact here
becomes a bug later.

Evidence comes from reading, never from running: source code, the project's
own documentation (README, docs, API specifications, comments, examples),
configuration, database migrations, existing tests, and the git history
(commit messages, how a file evolved). Never start the system, its tests or
its build.

Output, under `<docs_dir>`:

```
features/<feature>/as-is.md      one per feature, from templates/feature-as-is.md
phases/01-map/README.md          review page, from templates/phase-review.md
phases/01-map/findings.md        the verifiers' findings and how each was settled
```

The sources are read-only. Map every source listed in `.reforge.yml`, and
nothing else: not the workspace, not the new project. A feature may span
several sources, for example an endpoint in `backend` and the page that
calls it in `frontend`; map it as one feature.

## 1. Survey

Get an overview before splitting the work. Read the project's documentation
first (README, docs, API specifications), then the build files, the top-level
layout, the configuration and the entry points (routes, controllers,
scheduled jobs, message listeners, CLI commands). Skim the git log for the
project's history and intent. For a large codebase, delegate the sweep to an
Explore agent and keep only its conclusions.

Note: what the product is for, languages and frameworks, the data stores, the
external systems, roughly how many entry points there are, and which
documentation exists and how far it can be trusted (current, outdated,
contradicting the code).

## 2. Agree on the feature list

Split the system into features. A feature is one business capability seen
from the caller's side ("orders", "invoicing", "user accounts"), not a
technical layer ("controllers", "database"). Each feature must fit in one
diagram of at most 12 nodes; split anything larger.

Give every feature a short kebab-case name and its scope: the directories,
packages, pages and entry points that belong to it. Every entry point found
in the survey belongs to exactly one feature, or is listed as shared
infrastructure that is out of scope. The scope is the index the mapper and
the verifier start from, so they do not each rediscover the code: list the
entry points (routes, pages, jobs) by name, not only the folders.

Size the split to the system. A small system (roughly under 150 source
files) needs few, coarse features, often three to six; a feature per
controller only multiplies agents, prompts and cross-references.

Show the list to the user as a table (name, one-line description, scope) and
ask them to confirm it or change it. A wrong split is expensive to fix after
mapping, so do not skip this. Write the answer as a history entry, then add the features to the features table in
`STATUS.md`.

## 3. Map each feature

Spawn one `reforge:mapper` agent per feature, up to five at a time and within
`max_agents` (see "Subagents and models" in `router.md`), in a single message
so they run in parallel. Each agent starts with no context, so give it
everything in the prompt:

- the absolute path of the workspace;
- the feature name, its one-line description and its scope;
- the other features' names and scopes, so it can name dependencies without
  mapping them;
- the sources: each name and absolute path, and that code is cited as
  `<source>/<path>:<line>`;
- the absolute path to write: `<workspace>/<docs_dir>/features/<feature>/as-is.md`;
- the content of `templates/feature-as-is.md` and `conventions.md`, pasted
  into the prompt (see "Subagents and models" in `router.md`);
- `doc_language`;
- the lint command to check its own document before it returns:
  `python3 <skill dir>/scripts/lint.py <workspace> --file <document>`.

## 4. Verify each feature

When a mapper finishes, run
`python3 <skill dir>/scripts/lint.py <workspace> --file <document>` on its
document first. If it reports errors, send them back to that mapper (or fix
them yourself when they are few) and run it again: a verifier's time is for
claims the lint cannot check, not for broken references.

Then spawn a `reforge:map-verifier` for that feature with
the same workspace path, sources, feature name and scope, and the path of
the document. Use a strong model for the verifier (see `models` in
`.reforge.yml`): it is where the map's errors are caught, and a weak check
lets them through to every later phase.
Do not pass the mapper's summary: the verifier must check the document against
the code, not against the mapper's account of it.

A finding is a claim too: the verifier can be wrong. Every finding is
settled against the code before the document changes:

- **Up to five findings:** settle them yourself. Read the cited line, then
  correct the document, add what was missed, or reject the finding.
- **More than five:** spawn a new `reforge:mapper` (a fresh agent, not the
  one that wrote the document: resuming it reloads its whole context) with
  the document path, the findings and the same inputs, and the instruction
  to settle each finding (see "Answering findings" in its instructions).

Each finding ends as one of: **applied**, with the `path:line` read to
confirm it; **rejected**, with the evidence; or **unsettled**: the claim's
confidence is lowered and it goes to the feature's open questions. An
answer without a `path:line` is not settled: send it back once, then treat
it as unsettled.

Record every finding and its outcome in `phases/01-map/findings.md`
(from `templates/findings.md`), one row each, as you settle it. Counts in
`progress.md` are not a record: a reader must be able to check which line
confirmed each change.

Run at most one extra verification round per feature; whatever is still
unsettled goes to "Not verified" on the review page.

## 5. Write the review page

Write `phases/01-map/README.md` from `templates/phase-review.md`:

- **What you are approving:** that the feature documents describe what the
  product is meant to do, correctly and completely enough to design the
  rewrite from.
- **Summary:** in product language: what the product does for whom, its
  features, what does not work as intended (defects, half-built
  capabilities, risks users would notice), and the biggest unknowns. Then,
  briefly, the stack and size, and the categories of personal data the
  product stores, from the features' Data tables, without legal judgement.
  Not how the old code is organised.
- **System diagram:** every feature and the dependencies between them, plus
  shared data stores and external systems. Same shapes as in `conventions.md`.
- **Features:** one row per feature, linking to its `as-is.md`, with its
  lowest confidence label.
- **Decisions:** Map proposes no project ADRs; write `None.` The feature
  list and other answers are history entries.
- **Questions for you:** questions about facts only the user can answer
  (is this behaviour intended, is this code used, what is the business rule),
  each with a recommendation. Do not ask whether to keep or fix something:
  that is decided in Architecture, where all improvements are weighed
  together. A defect or risk goes in the summary, not in a question.
- **Not verified:** every `inferred` or `unknown` item, collected from the
  feature documents, with what would verify it.
- **Out of scope:** shared infrastructure and anything deliberately skipped.
- Link `findings.md` from the summary, with the counts per outcome.

Set every `as-is.md` and the review page to `status: in-review`. Set Map to
`in review` in `STATUS.md`.

Run the lint (see "Lint" in `router.md`) and fix every error before
submitting the page.

Render the review page to HTML (see "Review pages for the user" in
`router.md`). Tell the user in a few lines what was found, give the HTML link,
and say
that `/reforge:approve` approves the phase and any other reply is taken as a
change request.

## Approval

Follow `phases/approval.md`. The handoff for this phase goes from Map to
Architecture. In it, state:

- **Goal of the next phase:** a `to-be.md` for every feature and ADRs for the
  decisions that shape them.
- **Binding decisions:** the user's answers from `APPROVAL.md`.
- **Open items:** everything from "Not verified" that is still open.
- **Constraints:** the defects, incomplete features and risks found, by
  reference to the feature documents, as input for the improvements step.
- **What to read:** the system diagram on the review page, then each feature's
  `as-is.md`.
