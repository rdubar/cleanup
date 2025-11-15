"""Homebrew cleanup integration."""

from __future__ import annotations

import json
import re
import subprocess
from typing import Tuple

SIZE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(TB|GB|MB|KB|B)")


def _parse_size_bytes(text: str) -> int:
    match = SIZE_RE.search(text)
    if not match:
        return 0
    value = float(match.group(1))
    unit = match.group(2)
    factor = {
        "B": 1,
        "KB": 1024,
        "MB": 1024**2,
        "GB": 1024**3,
        "TB": 1024**4,
    }[unit]
    return int(value * factor)


def _parse_json_size(raw: str) -> int:
    try:
        data = json.loads(raw or "null")
    except json.JSONDecodeError:
        return 0

    total = 0

    def scan(value):
        nonlocal total
        if isinstance(value, dict):
            for key, inner in value.items():
                if key in {"disk_space", "disk_space_bytes", "bytes", "size"} and isinstance(inner, (int, float)):
                    total += int(inner)
                else:
                    scan(inner)
        elif isinstance(value, list):
            for item in value:
                scan(item)

    scan(data)
    return total


def _run_brew(args: list[str]) -> subprocess.CompletedProcess[str]:
    cmd = ["brew", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def _preview_cleanup() -> Tuple[str, int]:
    try:
        proc = _run_brew(["cleanup", "-n", "--json"])
        projected = _parse_json_size(proc.stdout)
        if projected:
            return proc.stdout, projected
    except subprocess.CalledProcessError:
        pass
    proc = _run_brew(["cleanup", "-n"])
    projected = _parse_size_bytes(proc.stdout)
    return proc.stdout, projected


def scan_and_cleanup(section, utils, confirm=True):
    try:
        preview_text, projected_bytes = _preview_cleanup()
    except FileNotFoundError:
        section.set_notes("Homebrew not installed.")
        return
    except subprocess.CalledProcessError as exc:
        section.set_notes(f"brew cleanup -n failed: {exc.stderr.strip()}")
        return

    print(
        "Homebrew cleanup runs `brew cleanup -s` and `brew autoremove`."
        " It only removes Homebrew-managed files but may uninstall unneeded dependencies."
    )
    print("Homebrew cleanup dry run:")
    print(preview_text)
    if projected_bytes:
        print(f"Projected savings: {utils.format_size(projected_bytes)}")

    proceed = confirm and utils.confirm("Run `brew cleanup -s` and `brew autoremove`?")
    if not proceed:
        section.add_item("brew cleanup -s", projected_bytes, "skipped")
        section.add_item("brew autoremove", 0, "skipped")
        section.set_notes("User skipped Homebrew cleanup.")
        return

    cleanup_proc = _run_brew(["cleanup", "-s"])
    section.add_item("brew cleanup -s", projected_bytes, "deleted", note=cleanup_proc.stdout.strip())

    autoremove_proc = _run_brew(["autoremove"])
    section.add_item("brew autoremove", 0, "deleted", note=autoremove_proc.stdout.strip())
