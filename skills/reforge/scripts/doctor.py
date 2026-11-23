#!/usr/bin/env python3
"""Reforge connection check: are the tools, logins, permissions and services
the work needs available to Claude Code on this machine?

    python3 doctor.py <workspace>                 check every row of connections.md
    python3 doctor.py --check <spec> [<spec>...]  check the given specs only
    add --json for machine-readable output

Checks are read-only and come from a fixed list of spec types, never from
free text, so a document cannot make this script run an arbitrary command:

    tool:<name>[>=<version>]      a command is installed, optionally at least that version
    gh-auth                       the GitHub CLI is logged in
    gh-repo:<owner/name>[:admin]  the repository is reachable (with admin rights)
    aws-identity[:<profile>]      AWS credentials work
    gcloud-auth                   gcloud has an active account
    az-account                    the Azure CLI is logged in
    docker-daemon                 the Docker daemon answers
    kubectl-context[:<name>]      kubectl has a (named) current context
    mcp:<name>                    Claude Code has the MCP server configured and connected
    env:<NAME>                    an environment variable is set (its value is never shown)
    http:<url>                    the URL answers

Exit status: 0 all required checks pass, 1 a required check fails, 2 usage.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from dataclasses import dataclass, asdict
from pathlib import Path

TIMEOUT = 30


@dataclass
class Result:
    spec: str
    ok: bool
    detail: str
    fix: str
    required: bool = True


SPEC = re.compile(
    r"^(?:tool:[A-Za-z0-9_.+-]+(?:>=[0-9][0-9.]*)?|gh-auth|gh-repo:[\w.-]+/[\w.-]+(?::admin)?|"
    r"aws-identity(?::[\w.-]+)?|gcloud-auth|az-account|docker-daemon|kubectl-context(?::[\w.@:/-]+)?|"
    r"mcp:[\w.-]+|env:[A-Za-z_][A-Za-z0-9_]*|http:https?://\S+)$")

INSTALL_HINTS = {
    "gh": "brew install gh", "git": "xcode-select --install or brew install git",
    "terraform": "brew install terraform", "tofu": "brew install opentofu",
    "pulumi": "brew install pulumi/tap/pulumi", "docker": "install Docker Desktop or colima",
    "kubectl": "brew install kubectl", "helm": "brew install helm", "aws": "brew install awscli",
    "gcloud": "brew install --cask google-cloud-sdk", "az": "brew install azure-cli",
    "node": "brew install node (or fnm/nvm)", "npm": "comes with node", "pnpm": "npm i -g pnpm",
    "java": "brew install openjdk (or sdkman)", "mvn": "brew install maven", "gradle": "brew install gradle",
    "python3": "brew install python", "go": "brew install go", "dotnet": "brew install --cask dotnet-sdk",
}


def valid(spec: str) -> bool:
    return bool(SPEC.match(spec.strip()))


def run(cmd: list[str]) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None


def version_of(tool: str) -> str | None:
    for args in (["--version"], ["version"], ["-version"]):
        res = run([tool, *args])
        if res is None:
            continue
        m = re.search(r"(\d+(?:\.\d+)+|\d+)", (res.stdout or "") + (res.stderr or ""))
        if m:
            return m.group(1)
    return None


def at_least(have: str, want: str) -> bool:
    a = [int(x) for x in have.split(".") if x.isdigit()]
    b = [int(x) for x in want.split(".") if x.isdigit()]
    n = max(len(a), len(b))
    return (a + [0] * (n - len(a))) >= (b + [0] * (n - len(b)))


def check(spec: str) -> Result:
    spec = spec.strip()
    if not valid(spec):
        return Result(spec, False, "unknown check type", "use one of the types listed in doctor.py")
    kind, _, arg = spec.partition(":")

    if kind == "tool":
        name, _, want = arg.partition(">=")
        if not shutil.which(name):
            return Result(spec, False, "not installed", INSTALL_HINTS.get(name, f"install {name}"))
        if want:
            have = version_of(name)
            if not have:
                return Result(spec, False, "installed, version unknown", f"check `{name} --version`")
            if not at_least(have, want):
                return Result(spec, False, f"version {have}, need {want} or later",
                              INSTALL_HINTS.get(name, f"upgrade {name}"))
            return Result(spec, True, f"version {have}", "")
        return Result(spec, True, "installed", "")

    def needs(tool: str, fix: str) -> Result | None:
        return None if shutil.which(tool) else Result(spec, False, f"{tool} is not installed", fix)

    if kind == "gh-auth":
        miss = needs("gh", INSTALL_HINTS["gh"])
        if miss:
            return miss
        res = run(["gh", "auth", "status"])
        ok = res is not None and res.returncode == 0
        return Result(spec, ok, "logged in" if ok else "not logged in", "" if ok else "! gh auth login")

    if kind == "gh-repo":
        miss = needs("gh", INSTALL_HINTS["gh"])
        if miss:
            return miss
        repo, _, admin = arg.partition(":")
        res = run(["gh", "api", f"repos/{repo}", "--jq", ".permissions.admin"])
        if res is None or res.returncode != 0:
            return Result(spec, False, "not reachable", f"check the name and your access: gh repo view {repo}")
        if admin and res.stdout.strip() != "true":
            return Result(spec, False, "reachable, but no admin rights",
                          "ask an owner for admin rights, or set the repository rules yourself")
        return Result(spec, True, "reachable" + (" with admin rights" if admin else ""), "")

    if kind == "aws-identity":
        miss = needs("aws", INSTALL_HINTS["aws"])
        if miss:
            return miss
        cmd = ["aws", "sts", "get-caller-identity", "--output", "json"]
        if arg:
            cmd += ["--profile", arg]
        res = run(cmd)
        ok = res is not None and res.returncode == 0
        fix = f"! aws sso login{' --profile ' + arg if arg else ''}  (or aws configure)"
        return Result(spec, ok, "credentials work" if ok else "no working credentials", "" if ok else fix)

    if kind == "gcloud-auth":
        miss = needs("gcloud", INSTALL_HINTS["gcloud"])
        if miss:
            return miss
        res = run(["gcloud", "auth", "list", "--filter=status:ACTIVE", "--format=value(account)"])
        ok = res is not None and res.returncode == 0 and bool(res.stdout.strip())
        return Result(spec, ok, "active account" if ok else "no active account", "" if ok else "! gcloud auth login")

    if kind == "az-account":
        miss = needs("az", INSTALL_HINTS["az"])
        if miss:
            return miss
        res = run(["az", "account", "show", "--output", "none"])
        ok = res is not None and res.returncode == 0
        return Result(spec, ok, "logged in" if ok else "not logged in", "" if ok else "! az login")

    if kind == "docker-daemon":
        miss = needs("docker", INSTALL_HINTS["docker"])
        if miss:
            return miss
        res = run(["docker", "info", "--format", "{{.ServerVersion}}"])
        ok = res is not None and res.returncode == 0
        return Result(spec, ok, f"daemon {res.stdout.strip()}" if ok else "daemon not running",
                      "" if ok else "start Docker Desktop (or colima start)")

    if kind == "kubectl-context":
        miss = needs("kubectl", INSTALL_HINTS["kubectl"])
        if miss:
            return miss
        res = run(["kubectl", "config", "current-context"])
        ctx = res.stdout.strip() if res is not None and res.returncode == 0 else ""
        ok = bool(ctx) and (not arg or ctx == arg)
        return Result(spec, ok, f"context {ctx or 'none'}",
                      "" if ok else f"kubectl config use-context {arg or '<context>'}")

    if kind == "mcp":
        miss = needs("claude", "the Claude Code CLI must be on PATH")
        if miss:
            return miss
        res = run(["claude", "mcp", "list"])
        out = res.stdout if res is not None else ""
        line = next((l for l in out.splitlines() if re.match(rf"^\s*{re.escape(arg)}\b", l)), "")
        if not line:
            return Result(spec, False, "not configured", f"claude mcp add {arg} ...  (ask the user first)")
        ok = not re.search(r"fail|error|✗|needs auth|disconnected", line, re.I)
        return Result(spec, ok, "connected" if ok else "configured, not connected",
                      "" if ok else f"run /mcp in Claude Code and authenticate {arg}")

    if kind == "env":
        ok = bool(os.environ.get(arg))
        return Result(spec, ok, "set" if ok else "not set", "" if ok else f"export {arg}=... in your shell profile")

    if kind == "http":
        try:
            req = urllib.request.Request(arg, method="HEAD")
            with urllib.request.urlopen(req, timeout=10) as r:
                return Result(spec, True, f"HTTP {r.status}", "")
        except urllib.error.HTTPError as e:
            return Result(spec, True, f"HTTP {e.code}", "")
        except Exception as e:  # noqa: BLE001
            return Result(spec, False, f"unreachable ({type(e).__name__})", "check the network or VPN")

    return Result(spec, False, "unknown check type", "")


def rows_from(workspace: Path) -> list[tuple[str, bool]]:
    """(spec, required) from the "Connections" table of connections.md."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lint
    p = lint.paths_of(workspace)
    path = p.docs_dir / "connections.md"
    if not path.exists():
        return []
    doc = lint.parse_doc(path)
    sec = lint.section(doc, "Connections")
    out = []
    if not sec:
        return out
    for header, rows in lint.tables_in(doc, sec[0], sec[1]):
        c_check, c_req = lint.column(header, "Check"), lint.column(header, "Required")
        for _, row in rows:
            spec = lint.cell(row, c_check).strip().strip("`").strip()  # keep underscores
            if spec and "<" not in spec:
                out.append((spec, lint.plain(lint.cell(row, c_req)).lower() != "no"))
    return out


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    args = [a for a in argv[1:] if a != "--json"]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    if args[0] == "--check":
        specs = [(s, True) for s in args[1:]]
    else:
        specs = rows_from(Path(args[0]).resolve())
        if not specs:
            print("no connections listed", file=sys.stderr)
    results = []
    for spec, required in specs:
        r = check(spec)
        r.required = required
        results.append(r)
    if as_json:
        print(json.dumps([asdict(r) for r in results], indent=2))
    else:
        for r in results:
            mark = "ok  " if r.ok else ("FAIL" if r.required else "warn")
            print(f"{mark}  {r.spec:32}  {r.detail}" + (f"  ->  {r.fix}" if r.fix and not r.ok else ""))
    return 1 if any(r.required and not r.ok for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
