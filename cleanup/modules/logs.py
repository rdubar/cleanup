"""Cleanup log files."""

from __future__ import annotations

from pathlib import Path

TARGET_DIRS = [
    ("User Logs", "~/Library/Logs"),
    ("System Logs", "/Library/Logs"),
    ("DiagnosticReports (user)", "~/Library/Logs/DiagnosticReports"),
    ("DiagnosticReports (system)", "/Library/Logs/DiagnosticReports"),
]

SKIP_NAMES = {"RetainedLogs"}
ALLOWED_ROOTS = ["~/Library/Logs", "/Library/Logs"]


def _gather_candidates(utils):
    items = []
    for label, directory in TARGET_DIRS:
        root = utils.expand_path(directory)
        if not root.exists():
            continue
        for child in root.iterdir():
            if child.name in SKIP_NAMES:
                continue
            size = utils.get_size(child)
            if size == 0:
                continue
            items.append((label, child, size))
    return items


def scan_and_cleanup(section, utils, confirm=True):
    candidates = _gather_candidates(utils)
    if not candidates:
        section.set_notes("No logs to clean.")
        return

    print(
        "Log cleanup targets user/system logs and DiagnosticReports under ~/Library and /Library."
        " Removing them frees space but makes old crash logs unavailable for debugging."
    )
    print("Dry-run log summary:")
    for label, path, size in candidates:
        print(f" - {label}: {path.name} ({utils.format_size(size)})")

    proceed = confirm and utils.confirm(f"Delete {len(candidates)} log items?")
    for label, path, size in candidates:
        if proceed:
            utils.safe_delete(path, allowed_roots=ALLOWED_ROOTS, send_to_trash=True)
            section.add_item(str(path), size, "deleted", note=label)
        else:
            section.add_item(str(path), size, "skipped", note=label)
    if not proceed:
        section.set_notes("User skipped log cleanup.")
