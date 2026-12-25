# Setup

Runs once, the first time `/reforge:start` meets a project. It settles three places
and how Reforge works in them, then creates the workspace:

- **Sources:** the old system, one or more repositories or folders. Read-only.
- **Workspace:** the folder holding `.reforge.yml` and the Reforge documents
  (history, status, maps, designs, plans).
- **New project:** where the new system is built, with its own ADRs. It never
  depends on the workspace.

The three may be anywhere; the user decides. Ask in the order below, one
topic at a time. Every question has a recommended option first and accepts
any other answer. Write nothing until step 6.

## 1. Sources

Start from the path `/reforge:start` was given, or the current directory, and look
at what it is:

- **An empty or new folder** (no code, no git history of its own): the user
  most likely means it as the workspace. Say so, and ask for the sources.
- **A repository or folder with code:** propose it as the first source and
  show its remote and branch.
- **Anything else** (a folder with unrelated files): ask what it is for.

Ask whether the old system has more parts: a frontend and a backend in
separate repositories, shared libraries, a documentation folder. For each
one, take a local path or a git URL.

- A local path is used where it is.
- A URL is cloned. Ask where to; recommend `<workspace>/sources/<name>`,
  ignored by the workspace's git.

Give every source a short kebab-case name (`backend`, `frontend`). Documents
cite code as `<name>/<path>:<line>`. Record each source's current commit, so
the lint can warn when it moves after mapping. Never change a source.

## 2. Workspace

Ask where the workspace goes. Options:

1. **The folder `/reforge:start` was started in**, when it is empty (recommended
   then): it becomes the workspace and its own git repository.
2. **A new folder next to the sources** (recommended otherwise):
   `<parent of the first source>/<project>-reforge`, its own git repository.
   No source repository is touched.
3. **Inside the first source repository**, under `docs/reforge`. Only
   sensible with a single source; Reforge then commits into that repository.
4. **Another path** the user gives.

Offer only the options that apply.

Then ask where the workspace is backed up. It holds every decision and the
whole history of the project; on one disk only, it can be lost.

1. **A new private GitHub repository** `<owner>/<project>-reforge`
   (recommended when `gh` is logged in): created with `gh repo create
   --private` in step 6.
2. **An existing remote** the user gives.
3. **None for now**, after saying what is at risk. The lint keeps warning.

When the workspace lives inside a source repository, it uses that
repository's remote; ask only whether pushing there is fine.

## 3. New project

Ask where the new system is built. Options:

1. **A new folder next to the workspace** (recommended):
   `<parent of the workspace>/<project>-next`, its own git repository. It is standalone from
   the start; nothing has to be exported later.
2. **An existing repository** the user names, for example an empty one
   already created on GitHub and cloned.
3. **A folder inside the workspace**, such as `new`. Simple, but the new
   project then shares the workspace's repository until it is moved out.

Whether a frontend and a backend become one repository or stay separate is
a design decision about the new system: it is asked in Architecture, not
here. If the user already knows, record it in the history entry so
Architecture starts from it.

## 4. Branches

For every repository Reforge will commit to (the workspace, the new
project) that already exists, ask which branch to use:

1. **A new branch** `reforge/<project>` (recommended for an existing
   repository: its main branch stays untouched).
2. **The current branch**, named in the question.
3. **Another name** the user gives.

A repository Reforge creates starts on `main`; do not ask.

## 5. Language, name and models

Ask once, showing the defaults, whether to keep them or change them:

| Setting | Default |
|---|---|
| `project_name` | the first source's directory name |
| `doc_language` | the language the user writes to you in |
| `docs_dir` | `docs/reforge`, inside the workspace |
| `adr_dir` | `docs/adr`, inside the new project |

Then ask which models the subagents use:

1. **Balanced** (recommended): agents that write (`reforge:mapper`,
   `reforge:designer`, `reforge:planner`, `reforge:devops`,
   `reforge:implementer`, `reforge:spec-writer`) on `sonnet`; agents that check or design
   (`reforge:map-verifier`, `reforge:architecture-reviewer`,
   `reforge:tech-designer`, `reforge:code-reviewer`,
   `reforge:security-reviewer`, `reforge:parity-reviewer`) on `opus`.
2. **Same as this session** for all of them (`inherit`).
3. **Custom:** ask per agent.

Do not offer every agent on a cheap model. The agents that check
(`reforge:map-verifier` and the reviewers) are where errors are caught; on a
weak model the errors reach every later phase. In a trial run, about a third
of the rows a `sonnet` mapper wrote were wrong and only the verifier found
them. If the user wants to spend less, recommend a lower `max_agents` (the
same work, spread over time) or fewer, coarser features, not weaker checks.
For a custom choice that puts a checking agent on a weaker model, say so.

Then ask whether to limit how many subagents run at the same time. Map,
Architecture, Plan and Build run several in parallel, and each uses its own
share of the plan's usage limit: ten agents at once can use up a five-hour
limit in minutes.

1. **No limit** (recommended on a plan without a tight usage limit): agents
   run as many in parallel as the phase allows.
2. **A limit:** at most N agents at once, of every kind together (for example
   3). Slower, but the usage is spread out.

Write the answer as `max_agents` (`none` or the number). The user can change
`models` and `max_agents` in `.reforge.yml` at any time.

## 6. Check and create

Validate before writing anything:

- Every source exists, and none lies inside the new project.
- The workspace's `docs_dir` and the new project do not contain each other:
  the new project must be usable without the workspace.
- A folder that exists and is not empty is used only if the user confirms
  it after seeing what is in it.

Show the plan in one table (sources, workspace, new project, branches,
models) and ask for a final yes. Then:

1. Create the workspace and the new project folders that do not exist, and
   run `git init -b main` in each new one. Clone URL sources. Create the
   branches chosen in step 4. Create or add the workspace's remote chosen in
   step 2.
2. Write `<workspace>/.reforge.yml` from `templates/config.yml`.
3. Under `<workspace>/<docs_dir>/` create:

   ```
   STATUS.md               from templates/status.md
   history/0001-setup.md   from templates/history.md: every answer of this setup
   features/               empty, add .gitkeep
   phases/                 empty, add .gitkeep
   .gitignore              one line: .review/  (rendered HTML pages)
   ```

   In the workspace's `.gitignore`, add `.worktrees/` (checkouts of the new
   project used from Platform on) and the folders of sources cloned into
   the workspace.
4. In `STATUS.md`, set the current phase to Map, set Map to `in progress`
   and leave the features table empty.
5. **Give Claude Code access to the sources and the new project.** They lie
   outside the workspace, so every read there would otherwise ask for
   permission, and subagents would stall. With the user's yes, write
   `<workspace>/.claude/settings.local.json` with:

   ```json
   { "permissions": { "additionalDirectories": ["<source path>", "<new project path>"] } }
   ```

   (absolute paths, one per source), merged into the file if it exists, and
   add `.claude/settings.local.json` to the workspace's `.gitignore`. It
   applies from the next session; for this one, ask the user to run
   `/add-dir <path>` for each, or to restart Claude Code in the workspace.

   This access is required, not a convenience: without it the mappers
   cannot list or search the sources and the Map phase stalls. If the user
   declines or the write is refused, do not go on to Map. Show the user the
   paths and ask them to run `/add-dir <path>` for each, or to add them to
   the settings file themselves, and wait until they say it is done.
6. Register the workspace, so the phase gate recognises files in the new
   project and the sources:
   `python3 <skill dir>/scripts/register.py <workspace>`.
7. Run the lint; fix any setup error it reports.
8. Ask whether to commit the setup in the workspace. Approvals refer to
   commits, so a clean start helps. Commit only if the user agrees, and push
   when the workspace has a remote.

Do not create anything else in the new project yet. Architecture adds its
ADR directory; the Platform phase adds the rest.

## Finish

Tell the user where everything is, in a few lines, and that the next
`/reforge:start` can be run from the workspace, a source or the new project.
Continue with the Map phase.
