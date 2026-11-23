# Setup

Runs once per target project, the first time `/reforge` meets it. Creates
`.reforge.yml` and the documentation structure. Changes nothing else.

## Check the target

1. The target must be a git repository (`git -C <target> rev-parse`).
   Approvals record commit hashes and the Build phase uses worktrees.
   If it is not one, ask the user whether to run `git init` there. If they
   decline, stop.
2. If the working tree has uncommitted changes, tell the user. Mapping reads
   the code as it is on disk, so the map may describe changes that are not
   committed. Ask whether to continue.

## Choose the settings

Detect a short project name from the directory name.

Ask the user with one question whether to use the defaults or customize them.
Show the defaults in the question:

| Setting | Default | Meaning |
|---|---|---|
| `project_name` | directory name | used in document titles |
| `new_code_dir` | `new` | where the rewritten system is built |
| `docs_dir` | `docs/reforge` | where all Reforge documents live |
| `doc_language` | the language the user writes to you in | language of the documents |

If they choose to customize, ask about each setting, giving the default as the
recommended option. The user can type any value.

Validate the answers before writing anything:

- Both directories are relative paths inside the target, without `..`.
- `new_code_dir` and `docs_dir` are different and neither contains the other.
- If a directory already exists and is not empty, show what is in it and ask
  whether to use it anyway or choose another name.

## Write the configuration

Copy `templates/config.yml` to `<target>/.reforge.yml` and fill in the
settings.

## Create the documentation structure

Under `<target>/<docs_dir>/`:

```
STATUS.md          from templates/status.md
log.md             from templates/log.md; first entry records the chosen settings
adr/README.md      from templates/adr-index.md, with no ADR rows
features/          empty, add .gitkeep
phases/            empty, add .gitkeep
```

In `STATUS.md`, set the current phase to Map, set Map to `in progress` and
leave the features table empty.

Do not create `new_code_dir` yet. The Platform phase creates it.

## Finish

1. Show what was created and the chosen settings in a short table.
2. Ask whether to commit the setup. Approvals refer to commits, so a clean
   start helps. Commit only if the user agrees.
3. Continue with the Map phase.
