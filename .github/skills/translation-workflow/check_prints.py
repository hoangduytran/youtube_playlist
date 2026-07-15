#!/usr/bin/env python3
"""Scan repo for `print()` usages and suggest using `debug_log()` instead.

Invoke from repository root or from this skills directory:

    python .github/skills/translation-workflow/check_prints.py

"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
import sys
from typing import Iterable, List, Set, Tuple

from src.blender_git_lg import debug_log

IGNORE_DIRS: Set[str] = {"venv", "env", "__pycache__", ".git", "node_modules"}
MAX_REPO_ROOT_DEPTH = 6
README_FILENAME = "README.md"
GIT_DIRNAME = ".git"
PRINT_FUNCTION_NAME = "print"

NO_PRINTS_MESSAGE = "No print() calls found."
PRINTS_FOUND_MESSAGE = "Found print() usages (file:line):"
RECOMMENDATION_MESSAGE = "\nRecommendation: replace run-time prints with `debug_log()` from `src.blender_git_lg`."
EXAMPLE_MESSAGE = "Example: from src.blender_git_lg import debug_log\ndebug_log(f\"...\")"


class ExitCode(IntEnum):
    success = 0
    prints_found = 1


@dataclass(frozen=True)
class PrintIssue:
    path: Path
    line: int


def _find_repo_root(start: Path) -> Path:
    repo_root = start
    for _ in range(MAX_REPO_ROOT_DEPTH):
        has_readme = (repo_root / README_FILENAME).exists()
        has_git_dir = (repo_root / GIT_DIRNAME).exists()
        should_stop = has_readme or has_git_dir
        if should_stop:
            return repo_root
        repo_root = repo_root.parent
    return Path.cwd()


def _is_ignored(path: Path) -> bool:
    is_in_ignored_dir = any(part in IGNORE_DIRS for part in path.parts)
    return is_in_ignored_dir


def _iter_python_files(repo_root: Path) -> Iterable[Path]:
    for path in repo_root.rglob("*.py"):
        if _is_ignored(path):
            continue
        yield path


def _parse_ast(source: str) -> ast.AST | None:
    try:
        return ast.parse(source)
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
        return None


def _find_print_calls(paths: Iterable[Path]) -> List[PrintIssue]:
    issues: List[PrintIssue] = []
    for path in paths:
        try:
            source = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        tree = _parse_ast(source)
        if tree is None:
            continue
        issues.extend(_scan_tree_for_prints(path, tree))
    return issues


def _scan_tree_for_prints(path: Path, tree: ast.AST) -> List[PrintIssue]:
    issues: List[PrintIssue] = []
    for node in ast.walk(tree):
        is_call = isinstance(node, ast.Call)
        if not is_call:
            continue
        func = node.func
        is_print_call = isinstance(func, ast.Name) and func.id == PRINT_FUNCTION_NAME
        if is_print_call:
            issues.append(PrintIssue(path=path, line=node.lineno))
    return issues


def _log_results(repo_root: Path, issues: List[PrintIssue]) -> None:
    has_no_issues = not issues
    if has_no_issues:
        debug_log(NO_PRINTS_MESSAGE)
        return
    debug_log(PRINTS_FOUND_MESSAGE)
    for issue in issues:
        debug_log(f"  {issue.path.relative_to(repo_root)}:{issue.line}")
    debug_log(RECOMMENDATION_MESSAGE)
    debug_log(EXAMPLE_MESSAGE)


def main() -> int:
    repo_root = _find_repo_root(Path(__file__).resolve())
    debug_log(f"Scanning repository at: {repo_root}")
    issues = _find_print_calls(_iter_python_files(repo_root))
    _log_results(repo_root, issues)
    has_no_issues = not issues
    return int(ExitCode.success if has_no_issues else ExitCode.prints_found)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
