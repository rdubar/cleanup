"""Time Machine local snapshot cleanup."""

from __future__ import annotations

import subprocess

TMUTIL = "/usr/bin/tmutil"


def _run_tmutil(args: list[str]) -> subprocess.CompletedProcess[str]:
    cmd = [TMUTIL, *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def _list_snapshots() -> list[str]:
    try:
        proc = _run_tmutil(["listlocalsnapshots", "/"])
    except FileNotFoundError:
        raise RuntimeError("tmutil not available")
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(exc.stderr.strip() or "tmutil listlocalsnapshots failed")
    snapshots = [
        line.strip()
        for line in proc.stdout.splitlines()
        if line.strip() and "TimeMachine" in line
    ]
    return snapshots


def _disk_usage() -> str | None:
    try:
        proc = _run_tmutil(["localsnapshotdiskusage", "/"])
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    return proc.stdout.strip()


def _delete_snapshot(snapshot: str) -> tuple[bool, str]:
    proc = subprocess.run(
        [TMUTIL, "deletelocalsnapshots", snapshot.split(".")[-1]],
        capture_output=True,
        text=True,
    )
    success = proc.returncode == 0
    note = proc.stdout.strip() or proc.stderr.strip()
    return success, note


def scan_and_cleanup(section, utils, confirm=True):
    try:
        snapshots = _list_snapshots()
    except RuntimeError as exc:
        section.set_notes(str(exc))
        return

    if not snapshots:
        section.set_notes("No Time Machine local snapshots detected.")
        return

    usage_text = _disk_usage()
    print("Time Machine local snapshots:")
    for snap in snapshots:
        print(f" - {snap}")
    if usage_text:
        print(f"\nCurrent disk usage:\n{usage_text}")
    else:
        print("\nDisk usage detail unavailable (requires macOS 10.13+).")

    if not confirm or not utils.confirm(f"Delete {len(snapshots)} local snapshot(s)?"):
        for snap in snapshots:
            section.add_item(snap, 0, "skipped")
        section.set_notes("User skipped Time Machine cleanup.")
        return

    for snap in snapshots:
        success, note = _delete_snapshot(snap)
        status = "deleted" if success else "error"
        section.add_item(snap, 0, status, note=note)
