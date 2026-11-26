# Documentation conventions

Rules for every document Reforge produces. Agents follow them when writing; the
documentation lint (`scripts/lint.py`) checks the ones marked **(lint)**.

## General

- **Templates are fixed.** Every document starts from a file in `templates/` and
  keeps its sections in order. A section with nothing to say contains `None.`;
  it is not removed. **(lint)**
- **One fact, one place.** A piece of information lives in exactly one document.
  Other documents link to it instead of repeating it.
- **Frontmatter is required** when the template has one. Its `status` is
  `draft`, `in-review` or `approved`; ADRs, approvals, history entries and
  progress files use the
  values their templates list. **(lint)**
- **No placeholders left.** Template placeholders such as `<name>` are
  replaced. **(lint)**
- **Links resolve.** Relative links point to existing files. **(lint)**

## Evidence

- The old system is read, never run. Its intent is established from the
  code, the project's own documentation, comments, tests and git history.
- The sources (the old system) are read-only. **(gate)**
- Every claim about the existing system carries a reference in the form
  `<source>/path/to/File.java:42` (code or documentation), with the source
  name from `.reforge.yml`, or a commit hash.
  **(lint: the file and line exist)**
- Every finding carries a confidence label:

  | Label | Meaning |
  |---|---|
  | `verified` | Stated by the code or the project's documentation |
  | `inferred` | Concluded from naming, structure or indirect evidence |
  | `unknown` | Could not be determined; listed under open questions |

- Every reviewer finding (map verifier, architecture reviewer, code and
  security reviewers) is recorded with its outcome and the evidence read to
  settle it in `phases/<phase>/findings.md`. **(lint)**
- Uncertainty is never hidden in prose. It goes in the "Not verified" section of
  the review page and the "Open questions" section of the feature document.

## Secrets

- No document, history entry, ADR, issue or file of the new project holds a
  secret: passwords, keys, tokens, private keys, credentials in URLs, or the
  values of secret settings in the sources. **(lint, gate)**
- Write where a secret comes from instead: the variable or setting name and
  the `<source>/<path>:<line>` that reads it, for example "the SMTP password,
  from `SMTP_PASSWORD`, read at `backend/src/main/resources/application.yml:14`".
- A secret hard-coded in the old system is a `risk` behaviour row, described
  without its value.
- The lint knows the sources' own secret values by their SHA-256 hashes only,
  cached in the Claude config directory, and reports any document that
  contains one.

## Review pages

- The review page (`phases/<phase>/README.md`) is the only document the user must
  read to approve a phase. It fits on roughly one screen and links to detail.
- Every open question includes the agent's recommended answer. A
  recommendation says what is best on the merits, never what the old system
  happens to do; when one option is today's behaviour, it is labelled as such.
- On a revision round, "Changes since last review" lists every change so the user
  does not have to re-read the whole page.

## Approval

- Approval is recorded in `APPROVAL.md` with the date, the commit hash of the
  approved documents and the user's notes.
- If an approved document changes after that commit, the approval is void and the
  phase must be reviewed again. **(lint)**

## Two records: project ADRs and history

Reforge keeps two kinds of decision records, and they never mix.

| | Project ADRs | History |
|---|---|---|
| What | Decisions about the new system | Every exchange between the agent and the user |
| Where | `<new_project>/<adr_dir>/NNNN-<slug>.md` | `<docs_dir>/history/NNNN-<slug>.md` |
| Belongs to | The new project; exported with it | The Reforge workspace |
| Read by | Developers, build and review agents | The user and their team, to see how decisions were reached |

- **The new project never depends on Reforge.** Nothing in the new project,
  project ADRs included, links to the workspace or uses its ids (behaviour
  rows `auth#B3`, improvements `I3`, drivers `D1`, history `H0003`) or its
  phases. **(lint, for ADRs)** Links go one way only: workspace documents
  may link project ADRs, never the reverse.
- **Every question the user answers is a history entry.** So is every
  correction the user makes and every phase status change.
- **Every decision about the new system is also a project ADR**, from the
  Architecture phase on: stack, structure, feature boundaries, behaviour
  that is kept or changed on purpose, the technical approach of each feature
  plan. The history entry links it. Decisions about the process (which
  tracker, issue size, the feature split for mapping, approvals) stay in
  history only. Map writes no ADRs; it describes.

## Project ADRs

- One decision per ADR. It states its context in words, so it reads
  correctly after the project is exported.
- An agent writes an ADR as `proposed`. It becomes `accepted` when the user
  approves the phase whose review page lists it. **(lint)**
- An accepted ADR is never edited. A changed decision is a new ADR; the old one
  is marked `superseded-by-<id>`. **(lint)** Narrowing, extending or making an
  exception to an accepted ADR is a change too: the new ADR restates the whole
  decision and supersedes the old one, so two ADRs never say different things
  about the same question.
- An ADR is for a decision that shapes the system. A rule of a single feature
  is a row of its `to-be.md`.
- The ADR index (`<adr_dir>/README.md`) lists every ADR and matches the files
  on disk. **(lint)**
- Every `to-be.md` and every `plan.md` links to at least one ADR. **(lint)**
- Accepted ADRs are binding for build and review agents. Code that contradicts an
  accepted ADR is a review finding.

## History

- One file per entry, numbered `0001`, `0002`, ... without gaps, from
  `templates/history.md`. **(lint)** Other workspace documents cite an
  entry as `H0003`. **(lint: it exists)**
- A committed entry is never edited. **(lint)** A changed decision is a new
  entry with `supersedes`.
- An entry records that a decision was made, who made it and from which
  options, and links to where it lives. The reasoning about the system stays
  in the project ADR.

## Improvements

- Map describes and classifies; it does not decide whether to keep or fix.
  Every row in an `as-is.md` "Expected behaviour" table states what the
  product is meant to do, in product language, and has an id (`B1`, `B2`,
  ...) and a state saying how the code does against it: `works`, `defect`,
  `incomplete`, `risk` or `unclear`. How the old code is organised is not a
  finding. **(lint)** Other documents cite a row as `<feature>#B<n>`.
- `improvements.md` lists every keep, fix or improve decision. Every
  `defect`, `incomplete` and `risk` row is cited in its Source column, with a
  decision. **(lint)** Every decided row links its history entry; `adopt`
  and `keep` rows also link their project ADR. **(lint)**
- Every behaviour row of every `as-is.md` is cited in a `to-be.md` (parity
  requirement or change) or under "Dropped" in `architecture.md`. **(lint)**
- A `to-be.md` changes behaviour only by citing an improvement id or an ADR.
  Everything else is a parity requirement.

## Feature map

- The feature map in `architecture.md` is the one place that says how old
  features become target features.
- Every old feature appears in "Old to new". **(lint)**
- Every `from` entry in a `to-be.md` names an existing `as-is.md`, and matches
  the feature map. **(lint)**
- Every entry point in every `as-is.md` belongs to exactly one target feature
  or is listed under "Dropped". The architecture reviewer checks this.
- Dropping behaviour and changing feature boundaries are user decisions and
  each one is a project ADR.

## Diagrams

- Diagrams are Mermaid blocks inside the Markdown file. Markdown is the source of
  truth; any richer view is derived from it.
- Every `as-is.md` and `to-be.md` contains exactly one diagram. **(lint)**
- Default type is `flowchart LR`: entry points, components, data, external
  systems. Use `sequenceDiagram` when the feature is a multi-step process.
- At most 12 nodes. A feature that does not fit is too large and is split.
  **(lint)**
- Shapes are the same in every diagram:

  | Element | Mermaid | Example |
  |---|---|---|
  | Entry point (endpoint, job, event) | stadium | `api([POST /orders])` |
  | Component | rectangle | `svc[OrderService]` |
  | Data store | cylinder | `db[(orders)]` |
  | External system | hexagon | `psp{{Payment provider}}` |
  | Queue or topic | parallelogram | `q[/order-events/]` |

- The review page of each phase contains one system diagram showing all features
  and the dependencies between them.
