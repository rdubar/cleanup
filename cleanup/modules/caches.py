"""Cleanup cache directories with a hard-coded allowlist."""

from __future__ import annotations

import os
from pathlib import Path

ALLOWED_ROOTS = [
    "~/Library/Caches",
    "~/Library/Application Support/Code/User/workspaceStorage",
]

ALLOWLIST = [
    "~/Library/Caches/com.apple.dt.Xcode",
    "~/Library/Caches/org.python.python",
    "~/Library/Caches/pip",
    "~/Library/Caches/com.microsoft.VSCode",
    "~/Library/Application Support/Code/User/workspaceStorage",
]


def _collect_candidates(utils):
    items = []
    for target in ALLOWLIST:
        expanded = utils.expand_path(target)
        if expanded.exists():
            size = utils.get_size(expanded)
            items.append((expanded, size))
    return items


def scan_and_cleanup(section, utils, confirm=True):
    candidates = _collect_candidates(utils)
    if not candidates:
        section.set_notes("No cache directories found.")
        return

    print(
        "Cache cleanup targets developer tooling caches (pip, VS Code, Xcode) located in ~/Library."
        " It never touches Safari/iCloud caches or anything outside the allowlist."
    )
    print("The following cache directories can be removed:")
    for path, size in candidates:
        display = path.name or str(path)
        print(f" - {display}: {utils.format_size(size)}")
    proceed = confirm and utils.confirm(f"Delete {len(candidates)} cache directories?")
    for path, size in candidates:
        if proceed:
            utils.safe_delete(path, allowed_roots=ALLOWED_ROOTS, send_to_trash=True)
            section.add_item(str(path), size, "deleted")
        else:
            section.add_item(str(path), size, "skipped")
    if not proceed:
        section.set_notes("User skipped cache cleanup.")
