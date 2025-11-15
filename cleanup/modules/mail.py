"""Cleanup Mail logs and safe caches."""

from __future__ import annotations

from pathlib import Path

MAIL_TARGETS = [
    ("Mail logs", "~/Library/Containers/com.apple.mail/Data/Library/Logs"),
    (
        "Mail plug-ins",
        "~/Library/Containers/com.apple.mail/Data/Library/Application Support/Mail/Plug-ins",
    ),
]

ALLOWED_ROOTS = [
    "~/Library/Containers/com.apple.mail/Data/Library/Logs",
    "~/Library/Containers/com.apple.mail/Data/Library/Application Support/Mail/Plug-ins",
]


def _gather(utils):
    entries = []
    for label, base in MAIL_TARGETS:
        root = utils.expand_path(base)
        if not root.exists():
            continue
        for child in root.iterdir():
            size = utils.get_size(child)
            if size == 0:
                continue
            entries.append((label, child, size))
    return entries


def scan_and_cleanup(section, utils, confirm=True):
    entries = _gather(utils)
    if not entries:
        section.set_notes("No Mail items found.")
        return

    print(
        "Mail cleanup only touches logs and plug-in caches under the Mail container."
        " Message stores and envelopes are explicitly excluded."
    )
    for label, path, size in entries:
        print(f"{label}: {path.name} ({utils.format_size(size)})")
        delete = confirm and utils.confirm(f"Delete {path.name} from {label}?")
        if delete:
            utils.safe_delete(path, allowed_roots=ALLOWED_ROOTS, send_to_trash=True)
            section.add_item(str(path), size, "deleted", note=label)
        else:
            section.add_item(str(path), size, "skipped", note=label)
