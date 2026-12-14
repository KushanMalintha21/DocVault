#!/usr/bin/env python3
"""Verify that every Markdown file in the repository is documented.

Checks, in order:
  1. Every .md file on disk is listed in the registry table in docs/README.md.
  2. Every registry entry points to a file that exists.
  3. No path is registered twice.
  4. Every Markdown file (except those in HEADER_EXEMPT) has the standard header
     line with Status, Owner and Last updated (YYYY-MM-DD).
  5. The Status in the file header equals the Status in the registry.

Exit code 0 when all checks pass, 1 otherwise. Standard library only.
See CLAUDE.md (Markdown documentation rules) and docs/README.md.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
INDEX_PATH = REPO_ROOT / "docs" / "README.md"
REGISTRY_START = "<!-- registry:start -->"
REGISTRY_END = "<!-- registry:end -->"

EXCLUDED_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    ".terraform", ".pytest_cache", ".mypy_cache", ".ruff_cache", "cdk.out",
    "htmlcov", ".next", "coverage",
}
HEADER_EXEMPT = {"CHANGELOG.md"}
VALID_STATUSES = {
    "Draft", "Active", "Deprecated", "Proposed", "Accepted", "Superseded",
}

STATUS_RE = re.compile(r"\*\*Status:\*\*\s*([A-Za-z]+)")
OWNER_RE = re.compile(r"\*\*Owner:\*\*\s*\S")
UPDATED_RE = re.compile(r"\*\*Last updated:\*\*\s*(\d{4}-\d{2}-\d{2})")
HEADER_SCAN_LINES = 12


def find_markdown_files() -> list[str]:
    found: list[str] = []
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS]
        for name in filenames:
            if name.lower().endswith(".md"):
                full = Path(dirpath) / name
                found.append(full.relative_to(REPO_ROOT).as_posix())
    return sorted(found)


def parse_registry() -> tuple[dict[str, str], list[str], list[str]]:
    """Return (path -> status, duplicate paths, errors)."""
    errors: list[str] = []
    if not INDEX_PATH.exists():
        return {}, [], [f"Missing registry file: {INDEX_PATH.relative_to(REPO_ROOT)}"]

    text = INDEX_PATH.read_text(encoding="utf-8")
    start = text.find(REGISTRY_START)
    end = text.find(REGISTRY_END)
    if start == -1 or end == -1 or end < start:
        return {}, [], ["docs/README.md: registry start/end markers not found or out of order"]

    block = text[start + len(REGISTRY_START):end]
    registry: dict[str, str] = {}
    duplicates: list[str] = []
    for line in block.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 4:
            continue
        match = re.fullmatch(r"`([^`]+\.md)`", cells[0])
        if not match:
            continue  # header or separator row
        path = match.group(1)
        status = cells[3]
        if status not in VALID_STATUSES:
            errors.append(f"Registry: '{path}' has invalid status '{status}'")
        if path in registry:
            duplicates.append(path)
        registry[path] = status
    return registry, duplicates, errors


def read_header(path: str) -> tuple[str | None, list[str]]:
    """Return (status, problems) from the header line of a Markdown file."""
    problems: list[str] = []
    lines = (REPO_ROOT / path).read_text(encoding="utf-8").splitlines()
    head = "\n".join(lines[:HEADER_SCAN_LINES])
    status_match = STATUS_RE.search(head)
    if not status_match:
        problems.append(f"{path}: missing '**Status:**' in header")
    if not OWNER_RE.search(head):
        problems.append(f"{path}: missing '**Owner:**' in header")
    if not UPDATED_RE.search(head):
        problems.append(f"{path}: missing '**Last updated:** YYYY-MM-DD' in header")
    status = status_match.group(1) if status_match else None
    if status is not None and status not in VALID_STATUSES:
        problems.append(f"{path}: invalid header status '{status}'")
    if not lines or not lines[0].startswith("# "):
        problems.append(f"{path}: first line must be a single H1 ('# Title')")
    return status, problems


def main() -> int:
    errors: list[str] = []
    on_disk = find_markdown_files()
    registry, duplicates, parse_errors = parse_registry()
    errors.extend(parse_errors)

    for path in duplicates:
        errors.append(f"Registry: '{path}' is listed more than once")

    for path in on_disk:
        if path not in registry:
            errors.append(f"Not registered in docs/README.md: {path}")

    for path in registry:
        if path not in on_disk:
            errors.append(f"Registered but file not found: {path}")

    for path in on_disk:
        if path in HEADER_EXEMPT:
            continue
        header_status, problems = read_header(path)
        errors.extend(problems)
        reg_status = registry.get(path)
        if header_status and reg_status and header_status != reg_status:
            errors.append(
                f"{path}: header status '{header_status}' does not match "
                f"registry status '{reg_status}'"
            )

    if errors:
        print("Markdown registry check FAILED:\n")
        for err in errors:
            print(f"  - {err}")
        print(f"\n{len(errors)} problem(s). See CLAUDE.md, Markdown documentation rules.")
        return 1

    print(f"Markdown registry check passed: {len(on_disk)} files documented.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
