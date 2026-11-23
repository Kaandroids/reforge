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

If the target is not the current working directory, tell the user once:
Reforge works, but gate hooks only apply when Claude Code is started inside the
target project.

## 3. Act on the current phase

Take the current phase and its status from `STATUS.md`.

| Argument | Phase status | Action |
|---|---|---|
| `status` | any | Show the phase table and the next step. Stop. |
| `approve` | in review | Follow `phases/approval.md`, with the "Approval" section of the phase file. |
| `approve` | anything else | Say there is nothing to approve and what the current state is. Stop. |
| empty or path | not started / in progress | Run the phase file. |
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

## Rules for every phase

- Write documents in the language set by `doc_language` in `.reforge.yml`.
  Headings from the templates stay as they are, so the lint can find them.
- Write documents under `docs_dir` and new code under `new_code_dir`. Never
  modify the existing system's code.
- Update `STATUS.md` whenever a phase changes status.
- Keep the decision log, `<docs_dir>/log.md` (from `templates/log.md`).
  Append an entry, before moving on, every time you ask the user something
  and get an answer, the user corrects or overrides you, or a phase changes
  status. Say what you found, what you proposed, what the user said and what
  was decided, and link the ADR, improvement or document it went into. Never
  edit an earlier entry; a changed decision is a new entry that supersedes it.
  If the log is missing in a project set up by an earlier Reforge version,
  create it and make the first entry say that earlier phases predate it.
- Never mark a phase approved yourself. Only `/reforge approve` does that.
