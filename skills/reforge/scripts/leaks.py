#!/usr/bin/env python3
"""Secret detection for Reforge documents.

Two methods:

- Known formats: private keys, cloud and service tokens, JWTs, credentials in
  URLs. High confidence: errors.
- The sources' own secrets: values of secret-looking keys in the old system's
  configuration files (.env, application*.yml, *.properties, ...). Only their
  SHA-256 hashes are kept, in the Claude config directory, never the values.
  A document containing one of them verbatim is an error.

A generic `password = value` assignment is reported as a warning only.

    python3 leaks.py <workspace> <file>...   check files (for example an issue
                                               body before publishing); exit 1
                                               if a secret is found
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

KNOWN = [
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[0-9A-Za-z-]{10,}\b")),
    ("Stripe key", re.compile(r"\b(?:sk|rk)_(?:live|test)_[0-9A-Za-z]{16,}\b")),
    ("OpenAI-style key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}\b")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("credentials in a URL", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s/:@<>]+:([^\s/@<>]{3,})@")),
]

SECRET_KEY = re.compile(
    r"(pass(word|wd)?|pwd|secret|token|api[_.-]?key|apikey|private[_.-]?key|client[_.-]?secret|"
    r"credential|auth[_.-]?key|access[_.-]?key|signing[_.-]?key|jwt[_.-]?key)", re.I)
# A lookahead, so "Example: api_key = x" finds both "Example" and "api_key".
ASSIGNMENT = re.compile(
    r"""(?=(?<![\w.-])(?P<key>[A-Za-z_][\w.-]*)\s*[:=]\s*["']?(?P<value>[^\s"'`,;#]+))""")
PLACEHOLDER = re.compile(
    r"^(\$\{[^}]*\}|\$[A-Z_]+|%[A-Z_]+%|<[^>]*>|\*+|x+|\.\.\.|changeme|change-me|secret|password|"
    r"redacted|\[redacted\]|none|null|true|false|example|your[_-].*|todo|tbd)$", re.I)

CONFIG_NAME = re.compile(
    r"(^\.env(\..*)?$|\.properties$|^application.*\.(ya?ml)$|\.(toml|ini|cfg|conf)$|"
    r"(secret|credential|config|settings)[^/]*\.(json|ya?ml)$)", re.I)
SKIP_DIRS = {".git", "node_modules", "target", "build", "dist", "vendor", ".venv", "venv",
             "__pycache__", ".idea", ".gradle", ".next", "out"}
MAX_FILE = 512 * 1024


@dataclass
class Hit:
    line: int
    kind: str
    sample: str
    level: str  # error | warning


def mask(value: str) -> str:
    return (value[:4] + "…") if len(value) > 6 else "…"


def sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def is_placeholder(value: str) -> bool:
    return bool(PLACEHOLDER.match(value.strip().strip("\"'")))


def candidate_values(key: str, value: str) -> list[str]:
    """The literal secret in a config value, including a Spring-style default:
    ${GEMINI_API_KEY:AIza...} -> AIza..."""
    value = value.strip().strip("\"'")
    m = re.match(r"^\$\{[^:}]+:(.+)\}$", value)
    if m:
        value = m.group(1)
    if len(value) < 6 or is_placeholder(value) or value.startswith(("${", "$")):
        return []
    return [value]


# --------------------------------------------------------------------------- #
# The sources' own secrets, as hashes

def source_secret_hashes(sources: dict[str, Path]) -> set[str]:
    hashes = set()
    for root in sources.values():
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                if not CONFIG_NAME.search(name):
                    continue
                path = Path(dirpath) / name
                try:
                    if path.stat().st_size > MAX_FILE:
                        continue
                    text = path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for line in text.splitlines():
                    for m in ASSIGNMENT.finditer(line):
                        if SECRET_KEY.search(m.group("key")):
                            hashes.update(sha(v) for v in candidate_values(m.group("key"), m.group("value")))
                    # JSON: "apiKey": "value"
                    for m in re.finditer(r'"([^"]+)"\s*:\s*"([^"]+)"', line):
                        if SECRET_KEY.search(m.group(1)):
                            hashes.update(sha(v) for v in candidate_values(m.group(1), m.group(2)))
    return hashes


def cache_path(workspace: Path) -> Path:
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return base / "reforge" / "cache" / (sha(str(workspace.resolve()))[:16] + "-secrets.json")


def fingerprint(sources: dict[str, Path]) -> str:
    parts = []
    for name, root in sorted(sources.items()):
        head = root / ".git" / "HEAD"
        try:
            parts.append(f"{name}:{root}:{head.read_text().strip()}:{int(root.stat().st_mtime)}")
        except OSError:
            parts.append(f"{name}:{root}:-")
    return sha("|".join(parts))


def known_hashes(workspace: Path, sources: dict[str, Path]) -> set[str]:
    """Hashes of the sources' secret values, cached per workspace."""
    path = cache_path(workspace)
    fp = fingerprint(sources)
    try:
        data = json.loads(path.read_text())
        if data.get("fingerprint") == fp:
            return set(data.get("hashes", []))
    except (OSError, ValueError):
        pass
    hashes = source_secret_hashes(sources)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"fingerprint": fp, "hashes": sorted(hashes)}))
    except OSError:
        pass
    return hashes


# --------------------------------------------------------------------------- #
# Detection

TOKEN = re.compile(r"[^\s'\"`<>()\[\]{},;|]+")


def scan(text: str, hashes: set[str] | None = None) -> list[Hit]:
    hits = []
    for n, line in enumerate(text.splitlines(), start=1):
        found = False
        for kind, rx in KNOWN:
            for m in rx.finditer(line):
                value = m.group(1) if rx.groups else m.group(0)
                if kind == "credentials in a URL" and is_placeholder(value):
                    continue
                hits.append(Hit(n, kind, mask(value), "error"))
                found = True
        if hashes:
            for m in TOKEN.finditer(line):
                for value in {m.group(0), m.group(0).rstrip(".:!?")}:
                    if len(value) >= 6 and sha(value) in hashes:
                        hits.append(Hit(n, "a secret from the sources' configuration", mask(value), "error"))
                        found = True
        if not found:
            for m in ASSIGNMENT.finditer(line):
                value = m.group("value")
                if SECRET_KEY.search(m.group("key")) and candidate_values(m.group("key"), value) \
                        and re.search(r"\d", value) and re.search(r"[A-Za-z]", value) and len(value) >= 8:
                    hits.append(Hit(n, f"possible secret assigned to '{m.group('key')}'", mask(value), "warning"))
    return hits


def message(hit: Hit) -> str:
    return (f"{hit.kind} ({hit.sample}): write where the secret comes from "
            "(variable name, file and line), never its value")


def main(argv: list[str]) -> int:
    if len(argv) < 3 or argv[1] in ("-h", "--help"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lint
    ws = Path(argv[1]).resolve()
    p = lint.paths_of(ws)
    hashes = known_hashes(ws, p.sources)
    errors = 0
    for name in argv[2:]:
        for hit in scan(Path(name).read_text(encoding="utf-8", errors="replace"), hashes):
            print(f"{hit.level:7}  {name}:{hit.line}  [secrets] {message(hit)}")
            errors += hit.level == "error"
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
