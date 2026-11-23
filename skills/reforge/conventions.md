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
  `draft`, `in-review` or `approved`; ADRs, approvals and the log use the
  values their templates list. **(lint)**
- **No placeholders left.** Template placeholders such as `<name>` are
  replaced. **(lint)**
- **Links resolve.** Relative links point to existing files. **(lint)**

## Evidence

- Every claim about existing code carries a reference in the form
  `path/to/File.java:42`. **(lint: the file and line exist)**
- Every finding carries a confidence label:

  | Label | Meaning |
  |---|---|
  | `verified` | Read in the code or observed by running it |
  | `inferred` | Concluded from naming, structure or indirect evidence |
  | `unknown` | Could not be determined; listed under open questions |

- Uncertainty is never hidden in prose. It goes in the "Not verified" section of
  the review page and the "Open questions" section of the feature document.

## Review pages

- The review page (`phases/<phase>/README.md`) is the only document the user must
  read to approve a phase. It fits on roughly one screen and links to detail.
- Every open question includes the agent's recommended answer.
- On a revision round, "Changes since last review" lists every change so the user
  does not have to re-read the whole page.

## Approval

- Approval is recorded in `APPROVAL.md` with the date, the commit hash of the
  approved documents and the user's notes.
- If an approved document changes after that commit, the approval is void and the
  phase must be reviewed again. **(lint)**

## ADRs

- Write an ADR when at least one of these is true:
  - the decision is expensive to reverse;
  - it affects more than one feature;
  - the user chose between design alternatives. Keep, fix or improve choices
    are recorded in `improvements.md` instead, unless one of the other two
    criteria applies.
- One decision per ADR.
- An agent writes an ADR as `proposed`. It becomes `accepted` when the user
  approves the phase that introduced it.
- An accepted ADR is never edited. A changed decision is a new ADR; the old one
  is marked `superseded-by-<id>`. **(lint)**
- `adr/README.md` lists every ADR and matches the files on disk. **(lint)**
- Every `to-be.md` links to at least one ADR. **(lint)**
- Every ADR cites the drivers (`D1`, ...) it serves.
- Accepted ADRs are binding for build and review agents. Code that contradicts an
  accepted ADR is a review finding.

## Decision log

- `log.md` is the chronological record of the work between the agent and
  the user: what was found, what was proposed, what the user said, what was
  decided. Every question asked of the user produces an entry.
- It is append-only: committed entries are never edited. **(lint)** Entries
  are numbered `L001`, `L002`, ... without gaps. **(lint)** A changed
  decision is a new entry with `Supersedes`.
- Every `L0NN` cited anywhere exists in the log. **(lint)**
- The log records that a decision was made and links to where it lives. It
  does not replace ADRs or `improvements.md`: the reasoning and consequences
  stay there.
- Every ADR and every decided improvement links the log entry it came from.

## Improvements

- Map describes and classifies; it does not decide whether to keep or fix.
  Every row in an `as-is.md` "Implicit behaviour and risks" table has an id
  (`B1`, `B2`, ...) and a kind: `intended`, `defect`, `incomplete`, `risk`
  or `unclear`. **(lint)** Other documents cite a row as `<feature>#B<n>`.
- `improvements.md` is the one place where keeping, fixing or improving is
  decided. Every `defect`, `incomplete` and `risk` row is cited in its
  Source column, with a decision. **(lint)**
- Every behaviour row of every `as-is.md` is cited in a `to-be.md` (parity
  requirement or change) or under "Dropped" in `architecture.md`. **(lint)**
- A `to-be.md` changes behaviour only by citing an improvement id or an ADR.
  Everything else is a parity requirement.
- An improvement needs an ADR only when it is expensive to reverse or
  affects more than one feature.

## Feature map

- The feature map in `architecture.md` is the one place that says how old
  features become target features.
- Every old feature appears in "Old to new". **(lint)**
- Every `from` entry in a `to-be.md` names an existing `as-is.md`, and matches
  the feature map. **(lint)**
- Every entry point in every `as-is.md` belongs to exactly one target feature
  or is listed under "Dropped". The architecture reviewer checks this.
- Dropping behaviour and changing feature boundaries are user decisions and
  each one is an ADR.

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
