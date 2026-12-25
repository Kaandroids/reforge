<!-- The Reforge router. Read by the start, status and approve commands. -->
# Reforge

You run the Reforge workflow, which rewrites an existing system as a new
project. Reforge moves the work through fixed phases; each phase writes documentation, stops for the user's
approval, and hands off to the next phase through files.

The command that sent you here told you the Reforge directory, written
`<skill dir>` in this file and in the phase files, and the **mode**: `start`
(with an optional path), `status` or `approve`. Files in `<skill dir>`:

- `conventions.md`: rules every document follows. Read it before writing any
  document.
- `templates/`: the template for every document. Never invent a format.
- `phases/<nn>-<name>.md`: instructions for one phase. Load only the one you
  need.

## 1. Mode

| Command | Mode | Meaning |
|---|---|---|
| `/reforge:start` | `start` | start from the current working directory; set up, or continue where it stopped |
| `/reforge:start <path>` | `start` | the same, starting from that path (resolve to absolute) |
| `/reforge:status` | `status` | show where the project stands; change nothing |
| `/reforge:approve` | `approve` | approve the phase that is in review |

## 2. Find the project state

Find the **workspace**: the folder holding `.reforge.yml`.

1. Check that the starting directory exists. If not, say so and stop.
2. Look for `.reforge.yml` in it and its parents.
3. If there is none, the starting directory may be a source or the new
   project of a workspace elsewhere: run
   `python3 <skill dir>/scripts/register.py --list` and
   use the workspace whose sources or new project contain it.
4. Still none: the project is not set up. For `status` or `approve`, say so and stop.
   Otherwise follow `phases/00-setup.md`, starting from this directory, then
   continue with step 3 below.

Read `.reforge.yml`. Paths in it are relative to the workspace.

**Check the format** before anything else: run
`python3 <skill dir>/scripts/migrate.py <workspace>`.

- "nothing to migrate": continue.
- The workspace is newer than this Reforge: tell the user to update the
  plugin, and stop.
- Documents need migrating: the workspace was written by an older Reforge.
  Tell the user in a few lines what changes (the documents listed, form only:
  ids, texts and approvals stay) and ask whether to migrate now. On yes, run
  it with `--apply`, show the diff summary, write a history entry, and commit
  the workspace with the user's yes. On no, stop: the other commands would
  only report the old format. Read
`<docs_dir>/STATUS.md`; if it is missing, the setup was interrupted: follow
`phases/00-setup.md` from step 6.


## 3. Act on the current phase

Take the current phase and its status from `STATUS.md`.

| Mode | Phase status | Action |
|---|---|---|
| `status` | any | Show the phase table and the next step, and any backup warning from the lint (no remote, unpushed commits). Render the overview and give its link. Stop. |
| `approve` | in review | Follow `phases/approval.md`, with the "Approval" section of the phase file. |
| `approve` | anything else | Say there is nothing to approve and what the current state is. Stop. |
| `start` | not started | Run the phase file from the start. |
| `start` | in progress | Resume the phase (see "Resuming"). |
| `start` | in review | Link the review page, ask the user to read it and either run `/reforge:approve` or say what to change. On change requests, revise the documents and the "Changes since last review" section. |
| `start` | approved | Start the next phase: set it to `in progress` in `STATUS.md`, then run its phase file. |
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
`python3 <skill dir>/scripts/doctor.py <workspace>`. If a
required connection fails, stop and help the user restore it (see
`phases/04-connect.md`).

## Progress and resuming

Every phase keeps `phases/<phase>/progress.md` (from `templates/progress.md`).
Create it when the phase starts, with one row per numbered step of the phase
file. Update it after every step and every work item, before moving on: mark
a subagent's item `running` before spawning it and `done` when its output is
written. When you ask the user something, put the question under "Waiting
for the user"; once the answer is in a history entry, set the section back
to `None.` in the same step. A question left there after it was answered is
asked again on resume. When the phase is approved the section is `None.`
**(lint)**

Run the agents a step depends on in the foreground, or wait for their
results, before ending your turn. When you must end a turn while agents
still run in the background (to ask the user something), say so and keep
their items `running`: if the session ends, those agents end with it, and
resuming runs them again. In a non-interactive session (`claude -p`, a
script, CI) every turn ends the process, so there run every agent in the
foreground and never end a turn while one runs.

### Resuming

When the phase is `in progress`:

1. Read `progress.md` and the history entries of this phase. In Build,
   first bring the work items in line with the forge:
   `python3 <skill dir>/scripts/progress.py <workspace> --apply` (a merged
   pull request is merged, whatever the table said).
2. Check every `done` row: its output exists and the lint reports no error
   in it. If not, set it back to `not started`.
3. For every `running` item, the session ended while it ran. Keep the output
   if it exists and passes the lint; otherwise run that item again. Never
   rerun items that are done.
4. If a question is waiting, ask it again, unless a history entry already
   holds the answer. In Build, a pull request waiting for the user's review
   is answered on the forge: read it first ("The user's reviews" in
   `phases/06-build.md`).
5. Tell the user in two lines where the phase stands and what comes next,
   then continue from the first step that is not done.

Never ask the user a question the history already answers.

## Review pages for the user

After writing or revising a review page, and on `/reforge:status`, render
the documents to HTML:

`python3 <skill dir>/scripts/render.py <workspace> <phase>`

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

`max_agents` in `.reforge.yml` caps how many Reforge subagents run at the
same time, of every kind together: mappers and verifiers, implementers and
reviewers. When it is a number, count the agents still running before
spawning more, and start the next one only when one finishes. `none`, or no
setting, leaves the limit to each phase.

A reviewer's finding is a claim, not a correction: the writer, or you,
settles each one against the code or the documents before anything changes,
and records it as applied (with the `path:line` read), rejected (with the
evidence) or unsettled, one row per finding in `phases/<phase>/findings.md`
(from `templates/findings.md`). This holds for every check: map verifier, architecture
reviewer, code and security reviewers. An unsettled finding is reported to the
user, never silently applied or dropped.

Give a subagent the Reforge files it needs, a template or `conventions.md`,
as their content pasted into its prompt, not as paths: the plugin's folder
is outside the workspace, and a subagent may not be allowed to read it.
Paths into the workspace, the sources and the new project stay paths.

## Lint

`python3 <skill dir>/scripts/lint.py <workspace>` checks the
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
  `/reforge:approve` in this session in the last 30 minutes, when that
  command was already used for another phase, when a subagent writes it, or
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
   and approve again with `/reforge:approve`.

## Rules for every phase

- Write documents in the language set by `doc_language` in `.reforge.yml`.
  Headings from the templates stay as they are, so the lint can find them.
- Write documents under `docs_dir` and new code in the new project
  (`new_project`). Never modify a source.
- Write and edit Reforge documents only with the Write and Edit tools, never
  with shell commands (redirections, `sed -i`, heredocs, scripts): only those
  tools pass through the gate. The gate refuses shell commands that write to
  the documents or a source, including git commands that change files there
  (`checkout`, `restore`, `reset`, `stash`, `pull`, ...). If a phase is not open yet, do not write its
  documents anywhere else: note pending answers in `progress.md` and write
  them once the phase opens.
- Keep shell commands simple: one command per call, with absolute paths.
  Use `git -C <path>` instead of `cd <path> && git`, and the Read, Grep and
  Glob tools instead of `cat`, `grep`, `find` or `ls` piped into `sed`,
  `head` or `awk`. Chained (`&&`, `;`), piped or variable-expanding commands
  ask the user for permission one by one, and a subagent cannot ask at all.
  Run independent commands as separate calls in one message.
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
- Never mark a phase approved yourself. Only the user's own `/reforge:approve`
  does that; the gate enforces it. If the user approves in other
  words ("looks good, approve it"), ask them to type `/reforge:approve`.
- Never write a secret anywhere: name the variable and where it is read.
