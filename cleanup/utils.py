"""Utility helpers shared across cleanup modules."""

from __future__ import annotations

import glob
import os
import shutil
import sys
from pathlib import Path
from typing import Iterable, List, Sequence

from send2trash import send2trash


def expand_path(path: str) -> Path:
    """Return an expanded absolute Path."""
    return Path(os.path.realpath(os.path.expanduser(path)))


def get_size(path: str | os.PathLike[str]) -> int:
    """Calculate disk usage for a file or directory."""
    total = 0
    root = expand_path(str(path))
    if not root.exists():
        return 0
    if root.is_file():
        return root.stat().st_size
    for dirpath, dirnames, filenames in os.walk(root, onerror=lambda e: None):
        for name in dirnames:
            fp = Path(dirpath, name)
            try:
                total += fp.stat().st_size
            except OSError:
                continue
        for name in filenames:
            fp = Path(dirpath, name)
            try:
                total += fp.stat().st_size
            except OSError:
                continue
    return total


def format_size(num_bytes: int) -> str:
    """Convert bytes into a human-readable string."""
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(num_bytes)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def validate_path(path: str | os.PathLike[str], allowed_roots: Sequence[str | os.PathLike[str]]) -> bool:
    """Ensure path resolves inside one of the allowed roots."""
    candidate = expand_path(str(path))
    for root in allowed_roots:
        allowed = expand_path(str(root))
        try:
            candidate.relative_to(allowed)
            return True
        except ValueError:
            continue
    return False


def safe_delete(
    path: str | os.PathLike[str],
    *,
    dry_run: bool = False,
    send_to_trash: bool = False,
    allowed_roots: Sequence[str | os.PathLike[str]] | None = None,
) -> bool:
    """Delete a file or directory after validation."""
    target = expand_path(str(path))
    if allowed_roots and not validate_path(target, allowed_roots):
        raise ValueError(f"Refusing to delete {target}; outside allowed roots.")
    if not target.exists():
        return False
    if dry_run:
        return True
    if send_to_trash:
        send2trash(str(target))
        return True
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()
    return True


def confirm(prompt: str, *, default: bool = False) -> bool:
    """Prompt the user for confirmation."""
    env = os.environ.get("CLEANUP_ASSUME_YES")
    if env is not None:
        return env.lower() in {"1", "true", "yes", "y"}
    suffix = " [Y/n]" if default else " [y/N]"
    while True:
        sys.stdout.write(f"{prompt}{suffix} ")
        sys.stdout.flush()
        try:
            response = input().strip().lower()
        except EOFError:
            return default
        if not response:
            return default
        if response in {"y", "yes"}:
            return True
        if response in {"n", "no"}:
            return False
        print("Please respond with 'y' or 'n'.")


def list_candidates(paths: Iterable[str], allowed_roots: Sequence[str | os.PathLike[str]] | None = None) -> List[str]:
    """Expand glob patterns and filter via allowed roots."""
    results: list[str] = []
    for pattern in paths:
        expanded = glob.glob(os.path.expanduser(pattern))
        for candidate in expanded:
            resolved = str(expand_path(candidate))
            if allowed_roots and not validate_path(resolved, allowed_roots):
                continue
            if os.path.exists(resolved):
                results.append(resolved)
    # Remove duplicates while preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for item in results:
        if item not in seen:
            unique.append(item)
            seen.add(item)
    return unique


def prompt_choices(prompt: str, choices: Sequence[str]) -> str:
    """Prompt the user to pick from a numbered list."""
    if not choices:
        raise ValueError("No choices supplied.")
    env_choice = os.environ.get("CLEANUP_CHOICE")
    if env_choice in choices:
        return env_choice
    for idx, choice in enumerate(choices, 1):
        print(f"{idx}. {choice}")
    while True:
        selection = input(f"{prompt} [1-{len(choices)}]: ").strip()
        if not selection:
            continue
        if selection.isdigit():
            idx = int(selection) - 1
            if 0 <= idx < len(choices):
                return choices[idx]
        else:
            # allow direct text match
            for choice in choices:
                if selection.lower() == choice.lower():
                    return choice
        print("Invalid selection. Try again.")
