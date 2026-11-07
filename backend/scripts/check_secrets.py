#!/usr/bin/env python3
"""Block secrets before they reach git (NFR-01). Standard library only.

Usage (from the repo root):

    python3 backend/scripts/check_secrets.py --staged   # what the pre-commit hook runs
    python3 backend/scripts/check_secrets.py --all      # every tracked file (or a walk, no git)
    python3 backend/scripts/check_secrets.py FILE...    # specific files

Three checks per file:
1. forbidden file names (``.env``, private keys, keystores) - never committable;
2. known secret formats (Google/Gemini, OpenAI, Anthropic, GitHub, AWS, Slack, PEM keys)
   and generic ``*_KEY = "<long value>"`` assignments;
3. the literal values of every ``*KEY*``/``*TOKEN*``/``*SECRET*``/``*PASSWORD*`` variable in
   the local ``.env`` - so the team's real key is caught whatever its format.

A line containing ``secretscan: allow`` is skipped (use for documented fake values only).
CI also runs gitleaks with ``.gitleaks.toml``; this hook is the local, pre-commit layer.
Exit code: 0 clean, 1 secrets found.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOW_PRAGMA = "secretscan: allow"
MAX_BYTES = 2_000_000

# File names that must never be committed, whatever they contain.
FORBIDDEN_NAMES = re.compile(
    r"(^|/)(\.env(\.[^/]*)?|id_(rsa|dsa|ecdsa|ed25519)|[^/]*\.(pem|key|p12|pfx|jks|keystore))$"
)
ALLOWED_NAMES = re.compile(r"(^|/)\.env\.(example|sample|template)$")

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Google API key (AQ.)", re.compile(r"\bAQ\.[A-Za-z0-9_\-]{30,}")),
    ("Google API key (AIza)", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("OpenAI API key", re.compile(r"\bsk-(proj-|svcacct-)?[A-Za-z0-9_\-]{20,}")),
    ("GitHub token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("AWS access key id", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("Private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    (
        "Hard-coded credential",
        re.compile(
            r"(?i)\b[\w-]*(api[_-]?key|secret|token|passw(or)?d)[\w-]*\b\s*[:=]\s*"
            r"['\"]?(?=[A-Za-z0-9_\-./+]*\d)(?=[A-Za-z0-9_\-./+]*[A-Za-z])"
            r"[A-Za-z0-9_\-./+]{20,}"
        ),
    ),
]

ENV_SECRET_NAME = re.compile(r"(?i)(key|token|secret|passw)")
SKIP_DIRS = {".git", ".venv", "node_modules", "dist", "__pycache__", ".pytest_cache",
             ".ruff_cache", "data", "out"}


def local_env_secrets(env_file: Path) -> list[str]:
    """Non-trivial values of secret-looking variables in the local .env."""
    values: list[str] = []
    try:
        lines = env_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        value = value.split(" #", 1)[0].strip().strip("'\"")
        if ENV_SECRET_NAME.search(name) and len(value) >= 8:
            values.append(value)
    return values


def scan_text(path: str, text: str, env_values: list[str]) -> list[str]:
    problems: list[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if ALLOW_PRAGMA in line:
            continue
        for label, pattern in PATTERNS:
            if pattern.search(line):
                problems.append(f"{path}:{lineno}: {label}")
        for value in env_values:
            if value in line:
                problems.append(f"{path}:{lineno}: value of a secret from your local .env")
    return problems


def scan_name(path: str) -> list[str]:
    norm = path.replace(os.sep, "/")
    if FORBIDDEN_NAMES.search(norm) and not ALLOWED_NAMES.search(norm):
        return [f"{path}: this file must never be committed (secrets file)"]
    return []


def scan_blob(path: str, data: bytes, env_values: list[str]) -> list[str]:
    problems = scan_name(path)
    if len(data) > MAX_BYTES or b"\0" in data[:8192]:
        return problems  # binary or huge: name check only
    return problems + scan_text(path, data.decode("utf-8", errors="replace"), env_values)


def _git(*args: str) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True
    ).stdout


def staged_files() -> list[tuple[str, bytes]]:
    names = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split(b"\0")
    return [(n.decode(), _git("show", f":{n.decode()}")) for n in names if n]


def all_files() -> list[tuple[str, bytes]]:
    try:
        names = [n.decode() for n in _git("ls-files", "-z").split(b"\0") if n]
    except (OSError, subprocess.CalledProcessError):
        names = []
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for f in filenames:
                names.append(str(Path(dirpath, f).relative_to(ROOT)))
    out = []
    for n in names:
        p = ROOT / n
        if p.is_file():
            out.append((n, p.read_bytes()))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true", help="scan the git index (pre-commit)")
    group.add_argument("--all", action="store_true", help="scan every tracked file")
    parser.add_argument("files", nargs="*")
    args = parser.parse_args(argv)

    env_values = local_env_secrets(ROOT / ".env")
    if args.staged:
        blobs = staged_files()
    elif args.all or not args.files:
        blobs = all_files()
    else:
        blobs = [(f, Path(f).read_bytes()) for f in args.files]

    problems = [p for name, data in blobs for p in scan_blob(name, data, env_values)]
    if problems:
        print("Secret scan FAILED - nothing was committed:", file=sys.stderr)
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        print(
            "Move the value into .env (git-ignored) and read it from the environment.\n"
            f"Documented fake values only: add '{ALLOW_PRAGMA}' on that line.",
            file=sys.stderr,
        )
        return 1
    print(f"Secret scan OK ({len(blobs)} files).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
