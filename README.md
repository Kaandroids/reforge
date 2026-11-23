# Reforge

An agentic workflow for rewriting production systems on a new tech stack and
infrastructure. Built on Claude Code skills, subagents and hooks.

Reforge moves a project through fixed phases. Each phase produces written
documentation, stops at a human approval gate, and hands off to the next phase
through files, never through conversation history.

> Status: in progress. Setup, Map and Architecture, the lint and the phase
> gate are written; the other phases are being implemented one by one.

## Install

```sh
git clone <this repository> reforge
cd reforge
./install.sh
```

`install.sh` links the skill and agents into `~/.claude` and adds the phase
gate hook to `~/.claude/settings.json` (a backup is kept next to it). The gate
does nothing outside Reforge projects. Restart Claude Code, open any project
and run `/reforge`. Update with `git pull`; remove with
`./install.sh --uninstall`.

## Usage

```
/reforge [path]      set up the project, or continue where it stopped
/reforge status      show the current phase
/reforge approve     approve the phase that is in review
```

On first run Reforge asks whether to use the defaults or customize them and
saves the answers in `.reforge.yml` at the project root:

| Setting | Default |
|---|---|
| `new_code_dir` | `new` |
| `docs_dir` | `docs/reforge` |
| `doc_language` | the language you write in |

## Principles

1. **The old system is the spec.** Behaviour parity is verified with
   characterization tests, not assumed.
2. **Improve, don't port.** The rewrite keeps what works, fixes defects,
   finishes what was half-built and uses the new stack to do better. Every
   change of behaviour is a recorded decision; everything else is parity.
   The target structure follows from the requirements and the stack, and the
   feature map traces every old entry point to its new home.
3. **Documentation is the product of every phase.** Nothing moves forward
   without a reviewed document.
4. **Handoffs are files.** Each phase starts with a clean context and reads only
   the previous phase's handoff and the documents it points to.
5. **Decisions are recorded.** Every exchange with the user is logged in
   `log.md`: what the agent found, what it proposed, what the user said and
   what was decided. Significant design choices also become ADRs.
6. **Gates are enforced by hooks.** Approval is a file with a commit hash, and a
   hook blocks the next phase without it.

## Phases

| # | Phase | Runs as | Output | Gate |
|---|---|---|---|---|
| 1 | Map | subagents (mapper, map verifier) | `as-is.md` per feature, system diagram | user approves the map |
| 2 | Architecture | interactive skill | `to-be.md` per feature, ADRs | user approves the architecture |
| 3 | Plan | interactive skill | milestones and issues per feature | user approves the plan |
| 4 | Platform | subagent | skeleton, CI/CD, environments | pipeline is green |
| 5 | Build | subagents, one worktree per issue | code, tests | tests and parity checks pass |
| 6 | Review | subagents (correctness, parity, security) | review findings | user merges the PR |

Interactive phases run in the main session because subagents cannot talk to the
user.

## Layout in a target project

```
.reforge.yml                settings chosen on first run
new/                        the rewritten system (new_code_dir)
docs/reforge/               (docs_dir)
  STATUS.md                 current phase and approvals
  log.md                    decision log: found, proposed, user said, decided
  drivers.md                requirements the design answers to (Architecture)
  improvements.md           what is fixed, improved or kept on purpose (Architecture)
  architecture.md           target system and old-to-new feature map (Architecture)
  adr/
    README.md               index of all ADRs
    0001-<slug>.md
  features/
    <feature>/
      as-is.md              current state, written in Map
      to-be.md              target state, written in Architecture
      plan.md               milestones and issues, written in Plan
  phases/
    01-map/
      README.md             review page: the one file the user reads to approve
      HANDOFF.md            what the next phase reads
      APPROVAL.md           approval record
    02-architecture/
    03-plan/
```

## Development

```sh
python3 -m unittest discover -s tests      # lint and gate tests
python3 skills/reforge/scripts/lint.py <project>
```

## This repository

```
install.sh                      links the skill and agents into ~/.claude
skills/reforge/
  SKILL.md                      /reforge entry point: reads state, runs a phase
  conventions.md                rules every Reforge document follows
  phases/                       instructions per phase (00-setup, 01-map, ...)
  scripts/lint.py               documentation lint (Python 3, standard library)
  scripts/gate.py               phase gate, a PreToolUse hook
  templates/                    document templates
agents/                         subagents used by the phases (reforge-*)
tests/                          lint and gate tests, fixture project
```
