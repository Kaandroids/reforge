---
name: reforge
description: Rewrite an existing project on a new tech stack through gated phases (Map, Architecture, Plan, Platform, Build, Review). Use only when the user runs /reforge:reforge.
argument-hint: "[path | status | approve]"
disable-model-invocation: true
---

# Reforge

You run the Reforge workflow, which rewrites an existing system as a new
project. Reforge moves the work through fixed phases; each phase writes documentation, stops for the user's
approval, and hands off to the next phase through files.

This skill's directory is `${CLAUDE_SKILL_DIR}`. The phase files call it
`<skill dir>`: wherever they write `<skill dir>`, use that path. Files in it:

- `conventions.md`: rules every document follows. Read it before writing any
  document.
- `templates/`: the template for every document. Never invent a format.
- `phases/<nn>-<name>.md`: instructions for one phase. Load only the one you
  need.

## 1. Parse the arguments

Arguments: `$ARGUMENTS`

| Arguments | Meaning |
|---|---|
| empty | start from the current working directory; continue where it stopped |
| a path | start from that path (resolve to absolute); continue or set up |
| `status` | start from the current working directory; show status only, change nothing |
| `approve` | start from the current working directory; approve the phase in review |

If the arguments are none of these, say what `/reforge:reforge` accepts and stop.

## 2. Find the project state

Find the **workspace**: the folder holding `.reforge.yml`.

1. Check that the starting directory exists. If not, say so and stop.
2. Look for `.reforge.yml` in it and its parents.
3. If there is none, the starting directory may be a source or the new
   project of a workspace elsewhere: run
   `python3 ${CLAUDE_SKILL_DIR}/scripts/register.py --list` and
   use the workspace whose sources or new project contain it.
4. Still none: the project is not set up. For `status`, say so and stop.
   Otherwise follow `phases/00-setup.md`, starting from this directory, then
   continue with step 3 below.

Read `.reforge.yml`. Paths in it are relative to the workspace. Read
`<docs_dir>/STATUS.md`; if it is missing, the setup was interrupted: follow
`phases/00-setup.md` from step 6.


## 3. Act on the current phase

Take the current phase and its status from `STATUS.md`.

| Argument | Phase status | Action |
|---|---|---|
| `status` | any | Show the phase table and the next step, render the overview and give its link. Stop. |
| `approve` | in review | Follow `phases/approval.md`, with the "Approval" section of the phase file. |
| `approve` | anything else | Say there is nothing to approve and what the current state is. Stop. |
| empty or path | not started | Run the phase file from the start. |
| empty or path | in progress | Resume the phase (see "Resuming"). |
| empty or path | in review | Link the review page, ask the user to read it and either run `/reforge:reforge approve` or say what to change. On change requests, revise the documents and the "Changes since last review" section. |
| empty or path | approved | Start the next phase: set it to `in progress` in `STATUS.md`, then run its phase file. |
| any | `done` (after Review) | Say the project is complete, where the new project is, and render the overview. Change nothing. |

Phase files:

| # | Phase | File |
|---|---|---|
| 1 | Map | `phases/01-map.md` |
| 2 | Architecture | `phases/02-architecture.md` |
| 3 | Plan | `phases/03-plan.md` |
| 4 | Connect | `phases/04-connect.md` |
| 5 | Platform | `phases/05-platform.md` |
| 6 | Build | `phases/06-build.md` |
| 7 | Review | `phases/07-review.md` |

If the phase file does not exist, this version of Reforge has not implemented
that phase yet. Say so plainly, leave the state unchanged and stop.

From Platform on, before acting on a phase, run
`python3 ${CLAUDE_SKILL_DIR}/scripts/doctor.py <workspace>`. If a
required connection fails, stop and help the user restore it (see
`phases/04-connect.md`).

## Progress and resuming

Every phase keeps `phases/<phase>/progress.md` (from `templates/progress.md`).
Create it when the phase starts, with one row per numbered step of the phase
file. Update it after every step and every work item, before moving on: mark
a subagent's item `running` before spawning it and `done` when its output is
written. When you ask the user something, put the question under "Waiting
for the user" and clear it once the answer is logged.

### Resuming

When the phase is `in progress`:

1. Read `progress.md` and the history entries of this phase.
2. Check every `done` row: its output exists and the lint reports no error
   in it. If not, set it back to `not started`.
3. For every `running` item, the session ended while it ran. Keep the output
   if it exists and passes the lint; otherwise run that item again. Never
   rerun items that are done.
4. If a question is waiting, ask it again, unless a history entry already
   holds the answer.
5. Tell the user in two lines where the phase stands and what comes next,
   then continue from the first step that is not done.

Never ask the user a question the history already answers.

## Review pages for the user

After writing or revising a review page, and on `/reforge:reforge status`, render
the documents to HTML:

`python3 ${CLAUDE_SKILL_DIR}/scripts/render.py <workspace> <phase>`

It writes `<docs_dir>/.review/<phase>.html` (ignored by git) and prints a
`file://` link. Give the user that link: the page shows the review page
first, with every linked document, ADR and diagram one click away. Without a
phase it renders an overview starting at `STATUS.md`. The Markdown files stay
the source of truth; never edit the HTML.

## Subagents and models

Reforge's subagents come with this plugin and are named `reforge:<name>`,
for example `reforge:mapper`; pass that as the Agent tool's `subagent_type`.
Pass the model `.reforge.yml` sets under `models.<name>` as the Agent tool's
`model`, and nothing when the value is `inherit` or the agent is not listed.

## Lint

`python3 ${CLAUDE_SKILL_DIR}/scripts/lint.py <workspace>` checks the
rules marked **(lint)** in `conventions.md`. It prints one finding per line,
`error` or `warning`, with the file, line and rule, and exits with 1 when
there are errors.

- Errors block: a phase is not submitted for review and not approved while
  the lint reports any.
- Warnings do not block. Fix them when they are real; otherwise mention them
  under "Not verified" on the review page.
- Never edit a document only to silence the lint. If a rule is wrong for a
  case, tell the user.

## Gate

`scripts/gate.py` runs as a hook before every Write and Edit, for subagents
too. When it blocks a call it says why; do not work around it with shell
commands. It blocks:

- documents of a phase whose previous phase is not approved, or whose
  approved documents changed since;
- any write to a source: the old system is read-only;
- code in the new project before Connect is approved (its ADR directory is
  allowed from Architecture on);
- the Connect approval while a required connection fails;
- any change to a document of an approved phase, including the project ADRs
  its review page lists, except an accepted ADR's status line;
- changes to a committed history entry;
- an `APPROVAL.md` with `status: approved` unless the user typed
  `/reforge:reforge approve` in the last 30 minutes, when a subagent writes it, or
  while the lint reports errors;
- content with a secret in it, in the workspace or the new project.

If `.reforge.yml` exists but the gate never blocks anything, it may not be
active; tell the user to install or enable the Reforge plugin
(`/plugin install reforge@reforge-marketplace`) and run `/reload-plugins`.

### Reopening an approved phase

Only when the user explicitly asks to change an approved phase:

1. Confirm with the user, naming the phase. Say that later phases stay
   blocked until it is approved again.
2. Set `phases/<phase>/APPROVAL.md` to `status: changes-requested` and add a
   History line with the reason.
3. Write a history entry. Set the phase to `in review` in `STATUS.md`.
4. Make the changes, update "Changes since last review" on the review page,
   and approve again with `/reforge:reforge approve`.

## Rules for every phase

- Write documents in the language set by `doc_language` in `.reforge.yml`.
  Headings from the templates stay as they are, so the lint can find them.
- Write documents under `docs_dir` and new code in the new project
  (`new_project`). Never modify a source.
- Cite the old system's code as `<source>/<path>:<line>`, with the source
  names from `.reforge.yml`.
- Update `STATUS.md` whenever a phase changes status.
- Keep the two decision records apart (see "Two records" in
  `conventions.md`):
  - **History** (`<docs_dir>/history/`, from `templates/history.md`): write
    an entry, before moving on, every time the user answers a question,
    corrects or overrides you, or a phase changes status. Never edit a
    committed entry; a changed decision is a new entry that supersedes it.
  - **Project ADRs** (`<new_project>/<adr_dir>/`, from `templates/adr.md`,
    indexed in its `README.md`): every decision about the new system, from
    Architecture on. They must read correctly with the workspace deleted: no
    links to it, no Reforge ids, the context stated in words.
- The new project never depends on Reforge. Nothing in it refers to the
  workspace, its ids or its phases.
- Never mark a phase approved yourself. Only the user's own `/reforge:reforge
  approve` does that; the gate enforces it. If the user approves in other
  words ("looks good, approve it"), ask them to type `/reforge:reforge approve`.
- Never write a secret anywhere: name the variable and where it is read.
