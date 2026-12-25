#!/usr/bin/env python3
"""Reforge phase gate: a Claude Code PreToolUse hook for Write, Edit, MultiEdit and Bash.

Reads the hook input from stdin. Finds the Reforge workspace of the edited
file: the folder with .reforge.yml above it, or a registered workspace whose
new project or sources contain it (see register.py). Does nothing for other
files. It blocks:

  - any write to the old system's sources, which are read-only;
  - documents of a phase whose previous phase is not approved;
  - project ADRs before the Map phase is approved;
  - other files in the new project before the Connect phase is approved
    (its .claude/settings.local.json and .gitignore, which Connect writes,
    before the Plan phase is approved);
  - changes to documents of an approved phase, including the project ADRs its
    review page lists (an accepted ADR may only change its status line), also
    in a worktree's copy of them;
  - changes to a committed history entry;
  - content with a secret in it, anywhere in the workspace or the new project;
  - any change to Reforge's own files from a session working in a workspace;
  - an APPROVAL.md that says "approved" unless the user typed `/reforge:approve`
    in this session in the last 30 minutes and has not used it for another
    phase (see intent.py), when a subagent writes it, or while the lint
    reports errors.

For shell commands it blocks those that seem to write to the documents, a
source or Reforge itself, git commands that change files there, force pushes
in the new project, and, once Platform is approved, commits on and pushes to
the new project's main branch.

It cannot see a write hidden in a script file, an alias or a generated
command: the shell check reads only the command's text. The lint finds
changed approved documents afterwards; branch protection on the remote
guards the main branch.

Exit 0 allows the call; exit 2 blocks it and tells Claude why on stderr.
Internal failures exit 1, which shows a warning and does not block.
"""

from __future__ import annotations

import fnmatch
import json
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import intent  # noqa: E402
import leaks  # noqa: E402
import lint  # noqa: E402
import register  # noqa: E402

PHASES = ["01-map", "02-architecture", "03-plan", "04-connect", "05-platform", "06-build", "07-review"]
NAMES = {"01-map": "Map", "02-architecture": "Architecture", "03-plan": "Plan", "04-connect": "Connect",
         "05-platform": "Platform", "06-build": "Build", "07-review": "Review"}

# Documents written by each phase, relative to docs_dir.
WRITES = {
    "01-map": ["features/*/as-is.md", "phases/01-map/README.md", "phases/01-map/findings.md"],
    "02-architecture": ["drivers.md", "improvements.md", "architecture.md",
                        "features/*/to-be.md", "features/*/prototypes/*", "phases/02-architecture/README.md",
                        "phases/02-architecture/findings.md"],
    "03-plan": ["roadmap.md", "features/*/plan.md", "phases/03-plan/README.md"],
    "04-connect": ["phases/04-connect/README.md"],
    "05-platform": ["phases/05-platform/README.md"],
    "06-build": ["phases/06-build/README.md", "phases/06-build/M*.md", "phases/06-build/R*.md",
                 "phases/06-build/findings.md"],
    "07-review": ["phases/07-review/README.md", "phases/07-review/parity.md",
                  "phases/07-review/findings.md"],
}


class Blocked(Exception):
    pass


def find_project(path: Path) -> Path | None:
    for parent in [path, *path.parents]:
        if (parent / ".reforge.yml").is_file():
            return parent
    for ws in register.load():
        p = lint.paths_of(Path(ws))
        roots = [p.new_code, *p.sources.values()]
        if any(path == root or root in path.parents for root in roots):
            return Path(ws)
    return None


def new_content(tool: str, inp: dict, path: Path) -> str | None:
    """The file's content after the call, or None if it cannot be computed."""
    if tool == "Write":
        return inp.get("content", "")
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    edits = inp.get("edits") if tool == "MultiEdit" else [inp]
    for e in edits or []:
        old, new = e.get("old_string", ""), e.get("new_string", "")
        if old not in current:
            return None  # the tool will fail on its own
        current = current.replace(old, new) if e.get("replace_all") else current.replace(old, new, 1)
    return current


def phase_of(rel: str) -> str | None:
    for phase, patterns in WRITES.items():
        if any(fnmatch.fnmatch(rel, p) for p in patterns):
            return phase
    return None


def previous(phase: str) -> str | None:
    i = PHASES.index(phase)
    return PHASES[i - 1] if i > 0 else None


def name(phase: str) -> str:
    return NAMES.get(phase, phase)


def frontmatter_status(text: str) -> str:
    m = re.search(r"\A---\n.*?^status:\s*(\S+)", text, re.S | re.M)
    return m.group(1) if m else ""


FREEZE_HINT = ("If the user wants to change it, ask them to confirm reopening {name}; then set "
               "phases/{phase}/APPROVAL.md to 'status: changes-requested', add a History line and a "
               "history entry, and edit again. Later phases stay blocked until {name} is approved "
               "again.")


def worktree_adr_dir(p, path: Path) -> Path | None:
    """The ADR folder of the worktree holding path: <worktrees>/<name>/<adr_dir
    relative to the new project>."""
    try:
        name_ = path.relative_to(p.worktrees).parts[0]
        return p.worktrees / name_ / p.adr_dir.relative_to(p.new_code)
    except (ValueError, IndexError):
        return None


def check_adr_freeze(p, path: Path, accepted: Path, content: str | None, is_approved) -> None:
    """Refuse a change to an ADR accepted in an approved phase; a change of its
    status line alone (superseded-by-NNNN) passes."""
    m = re.match(r"^(\d{4})-", accepted.name)
    if not m or not accepted.exists():
        return
    docs = lint.load_docs(p)
    phase = lint.adr_phases(p.docs_dir, docs, p.adr_dir).get(m.group(1))
    if not phase or not is_approved(phase):
        return
    if content is not None and \
            lint.normalise(content, True) == lint.normalise(accepted.read_text(encoding="utf-8"), True):
        return
    raise Blocked(f"ADR {m.group(1)} was accepted in the {name(phase)} phase and cannot change. "
                  f"A changed decision is a new ADR that supersedes it. "
                  + FREEZE_HINT.format(name=name(phase), phase=phase))


def check(target: Path, path: Path, content: str | None, agent_id: str | None = None,
          session_id: str | None = None) -> None:
    p = lint.paths_of(target)
    docs_dir, new_code, adr_dir = p.docs_dir, p.new_code, p.adr_dir
    approved = None  # computed lazily: it runs git

    def is_approved(phase: str) -> bool:
        nonlocal approved
        if approved is None:
            approved = lint.valid_approvals(target)
        return phase in approved

    # A worktree under <workspace>/.worktrees is a checkout of the new project.
    in_worktree = p.worktrees is not None and p.worktrees in path.parents

    # Secrets first: nothing Reforge writes may hold one.
    if (docs_dir in path.parents or path == new_code or new_code in path.parents or in_worktree) and content:
        found = [h for h in leaks.scan(content, leaks.known_hashes(target, p.sources)) if h.level == "error"]
        if found:
            lines = "\n".join(f"  line {h.line}: {leaks.message(h)}" for h in found[:10])
            raise Blocked(f"{path.name} would contain {len(found)} secret(s). Remove the values; "
                          f"name the variable and where it is read instead.\n{lines}")

    # Project ADRs live in the new project but are written from Architecture on.
    if path.parent == adr_dir:
        if not is_approved("01-map"):
            raise Blocked("project ADRs are written from the Architecture phase on, but the Map "
                          "phase is not approved yet. Finish and approve Map first (/reforge:approve).")
        check_adr_freeze(p, path, path, content, is_approved)
        return
    # In a worktree, the accepted ADR is the one in the new project's checkout:
    # what reaches the main branch from the worktree must still match it.
    if in_worktree and path.parent == worktree_adr_dir(p, path):
        m = re.match(r"^(\d{4})-", path.name)
        accepted = next(iter(sorted(adr_dir.glob(f"{m.group(1)}-*.md"))), None) if m else None
        if accepted:
            check_adr_freeze(p, path, accepted, content, is_approved)

    in_docs = docs_dir in path.parents
    in_new = path == new_code or new_code in path.parents or in_worktree
    own = path.parent == target and path.name in (".reforge.yml", ".gitignore")
    if not in_docs and not in_new and not own:
        for src_name, src in p.sources.items():
            if path == src or src in path.parents:
                raise Blocked(f"{path} is in the source '{src_name}', the old system, which Reforge "
                              "only reads. Write workspace documents under docs_dir and new code "
                              "in the new project.")

    if in_new:
        # Connect writes Build's permissions into the new project, so these two
        # files open once Plan is approved.
        if path in (new_code / ".claude" / "settings.local.json", new_code / ".gitignore") \
                and is_approved("03-plan"):
            return
        if not is_approved("04-connect"):
            raise Blocked(f"{path} is in the new project, which is built from the Platform "
                          "phase on; the Connect phase is not approved yet.")
        return

    if docs_dir not in path.parents:
        return
    rel = path.relative_to(docs_dir).as_posix()

    if re.match(r"^history/[^/]+\.md$", rel):
        if path.exists() and content is not None:
            root = lint.git_root_of(target)
            if root:
                committed = lint.git(root, "show", f"HEAD:{path.resolve().relative_to(root).as_posix()}")
                if committed.returncode == 0 and committed.stdout.rstrip() != content.rstrip():
                    raise Blocked(f"{rel} is a committed history entry and cannot change. Write a new "
                                  "entry with 'supersedes' pointing to it instead.")
        return

    m = re.match(r"^phases/([^/]+)/APPROVAL\.md$", rel)
    if m:
        if content is not None and frontmatter_status(content) == "approved":
            if agent_id:
                raise Blocked("A subagent cannot record an approval. Only the main session does, "
                              "after the user runs /reforge:approve.")
            if not intent.fresh(session_id=session_id):
                raise Blocked("An approval is recorded only after the user types /reforge:approve "
                              "in this session (valid for 30 minutes). Do not approve on your own: "
                              "ask the user to review the phase and run /reforge:approve themselves.")
            other = intent.used_for(str(path))
            if other:
                raise Blocked(f"The user's /reforge:approve was already used for {other}. One "
                              "command approves one phase: ask the user to review this phase and "
                              "run /reforge:approve again.")
            try:
                report = lint.lint(target)
            except Exception as e:  # an approval is never recorded unchecked
                raise Blocked(f"Cannot record the approval of {m.group(1)}: the lint failed ({e!r}). "
                              "Report this as a Reforge bug.")
            # Approval marks this phase's ADRs accepted before APPROVAL.md exists.
            pending = f"phase '{m.group(1)}' has no approval"

            def links_to_this_approval(f) -> bool:
                # Documents of the approval (history entries, the handoff) may link
                # APPROVAL.md before it exists; the file being written resolves them.
                prefix = "link target does not exist: "
                if f.rule != "links" or not f.message.startswith(prefix):
                    return False
                link = f.message[len(prefix):].strip().split("#")[0]
                source = (target / f.path).parent
                try:
                    return (source / link).resolve() == path.resolve()
                except OSError:
                    return False

            errors = [f for f in report.findings
                      if f.level == "error"
                      and not (f.rule == "adr" and pending in f.message)
                      and not links_to_this_approval(f)]
            if not errors and m.group(1) == "04-connect":
                import doctor
                failing = [(spec, r) for spec, req in doctor.rows_from(target)
                           for r in [doctor.check(spec)] if req and not r.ok]
                if failing:
                    lines = "\n".join(f"  {s}: {r.detail} -> {r.fix}" for s, r in failing[:15])
                    raise Blocked(f"Cannot approve Connect: {len(failing)} required connection(s) "
                                  f"fail. Set them up first.\n{lines}")
            if errors:
                listing = "\n".join(f"  {f.path}:{f.line} [{f.rule}] {f.message}" for f in errors[:15])
                more = f"\n  ... and {len(errors) - 15} more" if len(errors) > 15 else ""
                raise Blocked(f"Cannot record the approval of {m.group(1)}: the lint reports "
                              f"{len(errors)} error(s). Fix them first.\n{listing}{more}")
            intent.use(str(path))
        return

    phase = phase_of(rel)
    if not phase:
        return

    before = previous(phase)
    if before and not is_approved(before):
        raise Blocked(f"{rel} belongs to the {name(phase)} phase, but the {name(before)} phase "
                      f"is not approved, or its approved documents changed since. Finish and "
                      f"approve {name(before)} first (/reforge:approve).")

    if is_approved(phase):
        raise Blocked(f"{rel} was approved in the {name(phase)} phase and cannot change. "
                      + FREEZE_HINT.format(name=name(phase), phase=phase))


# --------------------------------------------------------------------------- #
# Shell commands

# How a shell command writes files. Quoted text is masked first, so a search
# pattern such as grep "length() > 500" or grep "rm -rf" is not a write.
# A redirection writes only to its target.
REDIRECT = re.compile(r"(?<![<>&\d])>>?(?!&)\s*")
# A writing program counts only where a command starts: at the beginning, after
# a pipe or subshell, or run by xargs, sudo, env or find -exec.
COMMAND_START = r"(?:^|[|&;(]|\bxargs\s+(?:-\S+\s+)*|\bsudo\s+|\benv\s+|-exec(?:dir)?\s+)\s*"
WRITING_PROGRAM = re.compile(
    COMMAND_START + r"(?:tee|cp|mv|rm|touch|truncate|dd|ln|install|rsync|unlink|"
    r"sed\s+(?:-[a-zA-Z]*\s+)*-[a-zA-Z]*i|perl\s+-[a-zA-Z]*i)\b|\s-delete\b")
# Script code that writes, in python3 -c "..." or a heredoc: read unmasked.
WRITING_CODE = re.compile(r"write_text|write_bytes|\.write\(|open\([^)]*['\"][wa+]")


def mask_quotes(text: str) -> str:
    """The text with the inside of every quoted string replaced by x, so
    positions stay the same."""
    return re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", lambda m: m.group(0)[0] + "x" * (len(m.group(0)) - 2)
                  + m.group(0)[-1], text)
# Reforge's own scripts, run from this folder, are always fine.
SCRIPTS_DIR = Path(__file__).resolve().parent
# The plugin itself: skills/reforge/scripts sits three levels below its root.
PLUGIN_ROOT = SCRIPTS_DIR.parent.parent.parent
OWN_FILES = "Reforge's own files"
OWN_SCRIPTS = {"lint", "render", "register", "migrate", "doctor", "leaks", "intent", "gate", "progress"}
# git subcommands that change the files of the repository they run in.
GIT_WRITES = {"checkout", "restore", "reset", "stash", "clean", "apply", "am", "rm", "mv",
              "cherry-pick", "revert", "merge", "rebase", "pull", "switch"}


def own_script(part: str, cwd: Path) -> bool:
    m = re.match(r"^\s*python3?\s+(\S+)", part)
    if not m:
        return False
    script = (cwd / m.group(1)).resolve()
    return script.parent == SCRIPTS_DIR and script.stem in OWN_SCRIPTS


def git_repo_written(part: str, cwd: Path) -> Path | None:
    """The folder a git command changes files in, or None: for git commands
    that only read, or write history, the index or a new branch."""
    g = git_words(part, cwd)
    if g is None or g[1] not in GIT_WRITES:
        return None
    repo, sub, rest = g
    if sub in ("checkout", "switch") and rest and rest[0] in ("-b", "-c") and len(rest) <= 2:
        return None  # a new branch at HEAD: no file changes
    return repo


# git subcommands that add commits to the branch checked out.
GIT_COMMITS = {"commit", "merge", "cherry-pick", "revert", "am", "rebase"}
PUSH_VALUE_OPTIONS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}


def git_words(part: str, cwd: Path) -> tuple[Path, str, list[str]] | None:
    """(repository, subcommand, arguments) of a git command, or None."""
    try:
        words = shlex.split(part)
    except ValueError:
        words = part.split()
    if not words or words[0] != "git":
        return None
    repo, i = cwd, 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] == "-C" and i + 1 < len(words):
            repo = (repo / words[i + 1]).resolve()
            i += 2
        elif words[i] == "-c":
            i += 2
        else:
            i += 1
    if i >= len(words):
        return None
    return repo, words[i], words[i + 1:]


def current_branch(repo: Path) -> str | None:
    r = lint.git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    return r.stdout.strip() if r.returncode == 0 else None


def main_branch_violation(target: Path, part: str, cwd: Path, platform_approved) -> str | None:
    """Why a git command breaks the new project's branch rules, or None.

    Force pushes are refused in the new project at any time. Once Platform is
    approved, the main branch changes only through pull requests: no commits
    on it (commit, merge, rebase, ...) and no pushes to it. Before that,
    Platform makes the initial commit and pushes it."""
    g = git_words(part, cwd)
    if g is None:
        return None
    repo, sub, rest = g
    p = lint.paths_of(target)
    if not (repo == p.new_code or p.new_code in repo.parents
            or (p.worktrees is not None and p.worktrees in repo.parents)):
        return None
    if sub == "push" and any(a in ("-f", "--force", "--mirror") or a.startswith("--force")
                             or (not a.startswith("-") and a.startswith("+")) for a in rest):
        return ("a force push rewrites the history of the new project's remote. Push without "
                "force; if a branch really needs rewriting, ask the user to do it.")
    if sub not in GIT_COMMITS and sub != "push":
        return None
    if not platform_approved():
        return None
    main = ((lint.read_config(target).get("build") or {}).get("main_branch")) or "main"
    branch = current_branch(repo)
    if sub in GIT_COMMITS:
        if branch == main and not any(a in ("--abort", "--quit") for a in rest):
            return (f"this would commit on '{main}', the new project's main branch, which changes "
                    "only through pull requests. Work on an issue branch in a worktree under "
                    "<workspace>/.worktrees and open a pull request.")
        return None
    if "--all" in rest:
        return (f"'git push --all' also pushes '{main}', which changes only through pull requests. "
                "Push the issue branch by name.")
    positional, skip = [], False
    for a in rest:
        if skip:
            skip = False
        elif a in PUSH_VALUE_OPTIONS:
            skip = True
        elif not a.startswith("-"):
            positional.append(a)
    refspecs = positional[1:]
    dests = []
    for spec in refspecs:
        src, _, dst = spec.lstrip("+").partition(":")
        dst = dst or src
        if dst == "HEAD":
            dst = branch or ""
        dests.append(dst.removeprefix("refs/heads/"))
    if not refspecs and branch:
        dests.append(branch)  # git pushes the current branch by default
    if main in dests:
        return (f"this pushes to '{main}', the new project's main branch, which changes only "
                "through pull requests. Push the issue branch and open a pull request.")
    return None


def command_parts(command: str, cwd: Path):
    """(part, working directory) for each simple command, following cd."""
    for part in re.split(r"&&|\|\||;|\n", command):
        m = re.match(r"^\s*(?:cd|pushd)\s+(['\"]?)([^\s'\"$`]+)\1\s*$", part)
        if m:
            cwd = (cwd / Path(m.group(2)).expanduser()).resolve()
            continue
        yield part, cwd


def shell_writes_protected(target: Path, command: str, cwd: Path,
                           extra: dict[str, Path] | None = None) -> str | None:
    """The protected place a shell command seems to write to, or None.

    A heuristic, on purpose simple: a part of the command that writes anything
    and names the workspace documents or a source (by absolute path, or by a
    path relative to the working directory) is refused, so that documents are
    written through Write/Edit and this gate. Reading, git commands that
    leave the files alone, and Reforge's own scripts pass; a git command that
    changes files (checkout, reset, stash, pull, ...) is refused in a
    repository holding the documents or in a source."""
    p = lint.paths_of(target)
    places = {"the Reforge documents": p.docs_dir}
    places.update({f"the source '{n}'": d for n, d in p.sources.items()
                   if d != p.target and d not in p.target.parents})  # a source holding the workspace: too broad
    places.update(extra or {})
    for part, cwd in command_parts(command, cwd):
        if not part.strip() or own_script(part, cwd):
            continue
        repo = git_repo_written(part, cwd)
        if repo is not None:
            for label, place in places.items():
                if repo == place or place in repo.parents or repo in place.parents:
                    return label
            continue
        if re.match(r"^\s*git\b", part):
            continue  # reading, the index, history: fine
        cleaned = re.sub(r"&>\s*/dev/null|\d*>\s*/dev/null|\d*>&\d+", " ", part)
        masked = mask_quotes(cleaned)
        if WRITING_PROGRAM.search(masked) or WRITING_CODE.search(cleaned):
            written = cleaned  # the program may write to any path it names
        else:
            targets = []
            for m in REDIRECT.finditer(masked):
                end = re.match(r"[^\s;&|<>]*", masked[m.end():]).end()
                targets.append(cleaned[m.end():m.end() + end].strip("'\""))
            if not targets:
                continue
            written = " ".join(t if t.startswith("/") else f" {t}" for t in targets)
        for label, place in places.items():
            # Working inside the place: a relative path written to is in it.
            if (cwd == place or place in cwd.parents) and re.search(r"(?:^|\s)(?!/)[^\s-]", written):
                return label
            mentions = [str(place)]
            try:
                rel = str(place.relative_to(cwd))
                if rel != ".":
                    mentions.append(rel)
            except ValueError:
                pass
            if any(re.search(rf"(?<![\w/.-]){re.escape(m)}(?![\w-])", written) for m in mentions):
                return label
            # Absolute paths in the command, resolved (symlinks such as /tmp or
            # /var on macOS), inside the protected place.
            for token in re.findall(r"(?<![\w.-])(/[^\s'\"<>|;&()]+)", written):
                try:
                    resolved = Path(token).resolve()
                except (OSError, RuntimeError):
                    continue
                if resolved == place or place in resolved.parents:
                    return label
    return None


def check_shell(data: dict) -> None:
    command = (data.get("tool_input") or {}).get("command", "")
    cwd = Path(data.get("cwd") or ".").resolve()
    target = find_project(cwd)
    candidates = [target] if target else [Path(w) for w in register.load()]
    for ws in candidates:
        approved = []

        def platform_approved() -> bool:
            if not approved:
                approved.append("05-platform" in lint.valid_approvals(ws))
            return approved[0]

        for part, here in command_parts(command, cwd):
            why = main_branch_violation(ws, part.strip(), here, platform_approved)
            if why:
                raise Blocked(why)
        # Inside a workspace, Reforge itself is read-only too (see check_own_files).
        label = shell_writes_protected(ws, command, cwd, {OWN_FILES: PLUGIN_ROOT} if target else None)
        if label == OWN_FILES:
            raise Blocked(OWN_FILES_MESSAGE)
        if label:
            raise Blocked(f"this shell command seems to write to {label}. Write Reforge documents "
                          "with the Write or Edit tool, so this gate can check them (phase order, "
                          "approved documents, secrets); sources are read-only. Reading, git commits "
                          "and Reforge's own scripts are fine in the shell; git commands that change "
                          "files (checkout, reset, stash, pull, ...) are not, in the workspace or a "
                          "source.")


OWN_FILES_MESSAGE = (
    "a Reforge session cannot change Reforge's own files (its gate, lint, scripts, phase "
    "instructions or agents). If Reforge seems wrong, stop and tell the user what blocked you "
    "and why; they decide whether Reforge needs a fix.")


def check_own_files(data: dict, path: Path) -> None:
    """A session working in a Reforge workspace must not edit the plugin: in a trial
    run, an agent blocked by the gate changed the gate to let its approval through."""
    cwd = Path(data.get("cwd") or ".").resolve()
    if (path == PLUGIN_ROOT or PLUGIN_ROOT in path.parents) and find_project(cwd):
        raise Blocked(OWN_FILES_MESSAGE)


def main() -> int:
    try:
        data = json.load(sys.stdin)
        tool = data.get("tool_name", "")
        inp = data.get("tool_input") or {}
        if tool == "Bash":
            check_shell(data)
            return 0
        if tool not in ("Write", "Edit", "MultiEdit") or not inp.get("file_path"):
            return 0
        path = Path(inp["file_path"])
        if not path.is_absolute():
            path = Path(data.get("cwd") or ".") / path
        path = path.resolve()
        check_own_files(data, path)
        target = find_project(path)
        if not target:
            return 0
        check(target, path, new_content(tool, inp, path), data.get("agent_id"), data.get("session_id"))
        return 0
    except Blocked as b:
        print(f"Reforge gate: {b}", file=sys.stderr)
        return 2
    except Exception as e:  # never break editing because of a gate bug
        print(f"Reforge gate failed and did not check this edit: {e!r}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
