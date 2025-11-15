"""Cloud storage cache cleanup."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

CACHE_TARGETS = [
    ("Dropbox cache", "~/Dropbox/.dropbox.cache"),
    ("OneDrive cache", "~/Library/Application Support/OneDrive"),
    ("Google Drive cache", "~/Library/Application Support/Google/DriveFS"),
    ("iCloud sync logs", "~/Library/Application Support/CloudDocs/session"),
]

CLOUD_ROOT = "~/Library/CloudStorage"
BRCTL_PATH = "/System/Library/PrivateFrameworks/CloudDocsDaemon.framework/Versions/A/Support/brctl"
EVICT_FLAG = "CLEANUP_ALLOW_CLOUD_EVICT"
DU_BIN = "/usr/bin/du"


def _flag_enabled() -> bool:
    return os.environ.get(EVICT_FLAG, "").lower() in {"1", "true", "yes", "on"}


def _gather_cache_targets(utils):
    candidates = []
    for label, path in CACHE_TARGETS:
        expanded = utils.expand_path(path)
        if expanded.exists():
            size = utils.get_size(expanded)
            if size:
                candidates.append((label, expanded, size))
    return candidates


def _cloud_roots(utils):
    root = utils.expand_path(CLOUD_ROOT)
    if not root.exists():
        return []
    return [child for child in root.iterdir() if child.is_dir()]


def _dir_size(path: Path, utils) -> int:
    """Prefer du -sk for large folders to avoid python-side walks."""
    if os.path.exists(DU_BIN):
        try:
            proc = subprocess.run(
                [DU_BIN, "-sk", str(path)],
                capture_output=True,
                text=True,
                check=True,
            )
            first = proc.stdout.strip().split("\t", 1)[0]
            if first.isdigit():
                return int(first) * 1024
        except (subprocess.CalledProcessError, ValueError):
            pass
    return utils.get_size(path)


def _evict_path(path: Path) -> str:
    cmd = [BRCTL_PATH, "evict", str(path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, cmd, proc.stdout, proc.stderr)
    return proc.stdout.strip()


def scan_and_cleanup(section, utils, confirm=True):
    cache_targets = _gather_cache_targets(utils)
    cloud_roots = _cloud_roots(utils)
    if not cache_targets and not cloud_roots:
        section.set_notes("No cloud caches or CloudStorage folders found.")
        return

    if cache_targets:
        print(
            "Cloud cache cleanup targets supporting files from Dropbox, OneDrive, Google Drive, etc."
            " Only vendor caches/logs are removed—your synced files remain untouched."
        )
        for label, path, size in cache_targets:
            print(f" - {label}: {path} ({utils.format_size(size)})")
        proceed_caches = confirm and utils.confirm(f"Delete {len(cache_targets)} cache folders listed above?")
        for label, path, size in cache_targets:
            if proceed_caches:
                utils.safe_delete(path, send_to_trash=True, allowed_roots=[str(path)])
                section.add_item(str(path), size, "deleted", note=label)
            else:
                section.add_item(str(path), size, "skipped", note=label)
        if not proceed_caches:
            section.set_notes("Cloud caches skipped.")

    if not cloud_roots:
        return

    print("\nCloudStorage folders detected (evicting makes them download-on-demand):")
    for root in cloud_roots:
        size = _dir_size(root, utils)
        print(f" - {root.name}: {utils.format_size(size)} at {root}")

    if not Path(BRCTL_PATH).exists():
        print("Cannot evict files because brctl helper is missing.")
        section.add_item(BRCTL_PATH, 0, "skipped", note="brctl not available")
        return

    if not _flag_enabled():
        print(f"Eviction disabled; set {EVICT_FLAG}=1 to enable brctl evict.")
        section.add_item("cloud_evict", 0, "skipped", note=f"Enable {EVICT_FLAG} to evict.")
        return

    choices = [root.name for root in cloud_roots] + ["skip"]
    if not confirm:
        section.add_item("cloud_evict", 0, "skipped", note="Confirmation disabled.")
        return

    selection = utils.prompt_choices("Select a CloudStorage folder to evict (makes files online-only) or skip", choices)
    if selection == "skip":
        section.add_item("cloud_evict", 0, "skipped")
        section.set_notes("User skipped CloudStorage eviction.")
        return

    target = next(root for root in cloud_roots if root.name == selection)
    initial_size = _dir_size(target, utils)
    try:
        output = _evict_path(target)
    except FileNotFoundError:
        section.add_item(str(target), 0, "error", note="brctl not found")
        return
    except subprocess.CalledProcessError as exc:
        section.add_item(str(target), 0, "error", note=exc.stderr.strip())
        return

    section.add_item(str(target), initial_size, "evicted", note=output or "brctl evict")
