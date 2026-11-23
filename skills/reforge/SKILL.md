---
name: reforge
description: Rewrite an existing project on a new tech stack through gated phases (Map, Architecture, Plan, Platform, Build, Review). Use only when the user runs /reforge.
argument-hint: "[path | status | approve]"
disable-model-invocation: true
---

# Reforge

You run the Reforge workflow on a target project. Reforge moves the project
through fixed phases; each phase writes documentation, stops for the user's
approval, and hands off to the next phase through files.

Files in this skill, relative to this skill's base directory:

- `conventions.md`: rules every document follows. Read it before writing any
  document.
- `templates/`: the template for every document. Never invent a format.
- `phases/<nn>-<name>.md`: instructions for one phase. Load only the one you
  need.

## 1. Parse the arguments

Arguments: `$ARGUMENTS`

| Arguments | Meaning |
|---|---|
| empty | target = current working directory; continue where it stopped |
| a path | target = that path (resolve to absolute); continue or set up |
| `status` | target = current working directory; show status only, change nothing |
| `approve` | target = current working directory; approve the phase in review |

If the arguments are none of these, say what `/reforge` accepts and stop.

## 2. Find the project state

1. Check that the target directory exists. If not, say so and stop.
2. Look for `<target>/.reforge.yml`.
   - **Missing:** the project is not set up. For `status`, say so and stop.
     Otherwise follow `phases/00-setup.md`, then continue with step 3.
   - **Present:** read it. Every path in it is relative to the target.
3. Read `<target>/<docs_dir>/STATUS.md`. If it is missing although
   `.reforge.yml` exists, the setup was interrupted: follow
   `phases/00-setup.md` from the step "Create the documentation structure".


## 3. Act on the current phase

Take the current phase and its status from `STATUS.md`.

| Argument | Phase status | Action |
|---|---|---|
| `status` | any | Show the phase table and the next step, render the overview and give its link. Stop. |
| `approve` | in review | Follow `phases/approval.md`, with the "Approval" section of the phase file. |
| `approve` | anything else | Say there is nothing to approve and what the current state is. Stop. |
| empty or path | not started | Run the phase file from the start. |
| empty or path | in progress | Resume the phase (see "Resuming"). |
| empty or path | in review | Link the review page, ask the user to read it and either run `/reforge approve` or say what to change. On change requests, revise the documents and the "Changes since last review" section. |
| empty or path | approved | Start the next phase: set it to `in progress` in `STATUS.md`, then run its phase file. |

Phase files:

| # | Phase | File |
|---|---|---|
| 1 | Map | `phases/01-map.md` |
| 2 | Architecture | `phases/02-architecture.md` |
| 3 | Plan | `phases/03-plan.md` |
| 4 | Platform | `phases/04-platform.md` |
| 5 | Build | `phases/05-build.md` |
| 6 | Review | `phases/06-review.md` |

If the phase file does not exist, this version of Reforge has not implemented
that phase yet. Say so plainly, leave the state unchanged and stop.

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

After writing or revising a review page, and on `/reforge status`, render
the documents to HTML:

`python3 <this skill's base directory>/scripts/render.py <target> <phase>`

It writes `<docs_dir>/.review/<phase>.html` (ignored by git) and prints a
`file://` link. Give the user that link: the page shows the review page
first, with every linked document, ADR and diagram one click away. Without a
phase it renders an overview starting at `STATUS.md`. The Markdown files stay
the source of truth; never edit the HTML.

## Lint

`python3 <this skill's base directory>/scripts/lint.py <target>` checks the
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
- code in `new_code_dir` before Plan is approved (project ADRs in
  `<new_code_dir>/<adr_dir>` are allowed from Architecture on);
- any change to a document of an approved phase, including the project ADRs
  its review page lists, except an accepted ADR's status line;
- changes to a committed history entry;
- an `APPROVAL.md` with `status: approved` while the lint reports errors.

If `.reforge.yml` exists but the gate never blocks anything, it may not be
installed; tell the user to run `./install.sh` in the Reforge repository.

### Reopening an approved phase

Only when the user explicitly asks to change an approved phase:

1. Confirm with the user, naming the phase. Say that later phases stay
   blocked until it is approved again.
2. Set `phases/<phase>/APPROVAL.md` to `status: changes-requested` and add a
   History line with the reason.
3. Write a history entry. Set the phase to `in review` in `STATUS.md`.
4. Make the changes, update "Changes since last review" on the review page,
   and approve again with `/reforge approve`.

## Rules for every phase

- Write documents in the language set by `doc_language` in `.reforge.yml`.
  Headings from the templates stay as they are, so the lint can find them.
- Write documents under `docs_dir` and new code under `new_code_dir`. Never
  modify the existing system's code.
- Update `STATUS.md` whenever a phase changes status.
- Keep the two decision records apart (see "Two records" in
  `conventions.md`):
  - **History** (`<docs_dir>/history/`, from `templates/history.md`): write
    an entry, before moving on, every time the user answers a question,
    corrects or overrides you, or a phase changes status. Never edit a
    committed entry; a changed decision is a new entry that supersedes it.
  - **Project ADRs** (`<new_code_dir>/<adr_dir>/`, from `templates/adr.md`,
    indexed in its `README.md`): every decision about the new system, from
    Architecture on. They must read correctly with the workspace deleted: no
    links to it, no Reforge ids, the context stated in words.
- The new project never depends on Reforge. Nothing in `new_code_dir` refers
  to the workspace, its ids or its phases.
- Never mark a phase approved yourself. Only `/reforge approve` does that.
