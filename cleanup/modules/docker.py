"""Docker cleanup helpers."""

from __future__ import annotations

import json
import os
import re
import subprocess

DOCKER_FLAG = "CLEANUP_ENABLE_DOCKER"


def _flag_enabled() -> bool:
    value = os.environ.get(DOCKER_FLAG, "")
    return value.lower() in {"1", "true", "yes", "on"}


def _run_docker(args: list[str]) -> subprocess.CompletedProcess[str]:
    cmd = ["docker", *args]
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def _parse_df() -> list[dict[str, str]] | None:
    try:
        proc = _run_docker(["system", "df", "--format", "{{json .}}"])
    except subprocess.CalledProcessError:
        return None
    entries: list[dict[str, str]] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
            entries.append(data)
        except json.JSONDecodeError:
            continue
    return entries or None


SIZE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(TB|GB|MB|KB|B)", re.I)


def _parse_size_to_bytes(text: str) -> int:
    match = SIZE_RE.search(text or "")
    if not match:
        return 0
    value = float(match.group(1))
    unit = match.group(2).upper()
    factors = {
        "B": 1,
        "KB": 1024,
        "MB": 1024**2,
        "GB": 1024**3,
        "TB": 1024**4,
    }
    return int(value * factors[unit])


PRUNE_ACTIONS = [
    ("docker container prune --force", ["docker", "container", "prune", "--force"]),
    ("docker image prune --all --force", ["docker", "image", "prune", "--all", "--force"]),
    ("docker volume prune --force", ["docker", "volume", "prune", "--force"]),
]


def _exec_prune(cmd: list[str]) -> tuple[str, int]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, cmd, proc.stdout, proc.stderr)
    reclaimed = 0
    for line in proc.stdout.splitlines():
        if "reclaimed space" in line.lower():
            reclaimed = _parse_size_to_bytes(line)
    return proc.stdout.strip(), reclaimed


def scan_and_cleanup(section, utils, confirm=True):
    try:
        entries = _parse_df()
        if entries is None:
            raw = _run_docker(["system", "df"])
            entries = []
            print(raw.stdout)
        else:
            print("Docker disk usage summary:")
            for entry in entries:
                type_name = entry.get("Type")
                size = entry.get("Size")
                reclaimable = entry.get("Reclaimable")
                total = entry.get("TotalCount")
                print(f" - {type_name}: size={size}, reclaimable={reclaimable}, total={total}")
    except FileNotFoundError:
        section.set_notes("Docker not installed.")
        return
    except subprocess.CalledProcessError as exc:
        section.set_notes(f"Docker command failed: {exc.stderr.strip()}")
        return

    enabled = _flag_enabled()
    if not enabled:
        print(f"Skipping Docker prune; set {DOCKER_FLAG}=1 to enable this section.")
        section.set_notes(f"Disabled without {DOCKER_FLAG} flag.")
        return

    print(
        "Docker cleanup can remove stopped containers, dangling images, and unused volumes."
        " These commands are irreversible and may delete build caches."
    )
    if not confirm or not utils.confirm("Proceed with Docker prune actions?"):
        for label, _ in PRUNE_ACTIONS:
            section.add_item(label, 0, "skipped")
        section.set_notes("User skipped Docker cleanup.")
        return

    for label, cmd in PRUNE_ACTIONS:
        if utils.confirm(f"Run `{label}`?"):
            try:
                output, reclaimed = _exec_prune(cmd)
            except subprocess.CalledProcessError as exc:
                section.add_item(label, 0, "error", note=exc.stderr.strip())
                continue
            section.add_item(label, reclaimed, "deleted", note=output)
        else:
            section.add_item(label, 0, "skipped")
