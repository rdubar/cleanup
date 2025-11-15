# cleanup

macOS cleanup assistant that focuses on developer artifacts like caches, logs, Xcode build leftovers, Mail plug-in clutter, and Homebrew residue. The tool is deliberately interactive: every section previews exactly what will be removed and does nothing unless you explicitly confirm it. Results are written to `~/.cleanup/history/<timestamp>.json` so you always have an audit trail.

## Quick start

1. Install dependencies with [uv](https://github.com/astral-sh/uv) (this repo already includes a `pyproject.toml`).
2. From the repo root, run:
   ```bash
   uv run python -m cleanup
   ```
3. Follow the prompts. You can opt out of any section by answering `n` (or pressing `Ctrl+C`).

`cleanup` only touches well-known directories under `~/Library` plus the safe Homebrew commands described below, and it relies on `send2trash` so files move to the Trash wherever possible.

You can also install the console script entrypoint via `uv tool install .` (or add it to another environment) to make the `cleanup` command available directly.

## Optional: add a convenience command

If `~/bin` is on your `PATH`, create a small shim so you can run `cleanup` from anywhere:

```bash
cat <<'SCRIPT' > ~/bin/cleanup
#!/bin/sh
cd /Users/rdubar/opt/cleanup && uv run python -m cleanup.cleanup "$@"
SCRIPT
chmod +x ~/bin/cleanup
```

Now `cleanup` will drop you into the same interactive flow without needing to `cd` into the repo first.


### Environment flags

- `CLEANUP_ENABLE_DOCKER=1`: enable the Docker module’s prune prompts (otherwise it only reports usage).
- `CLEANUP_ALLOW_CLOUD_EVICT=1`: allow the cloud module to run `brctl evict` on a selected CloudStorage folder.

---

## Specification (for contributors)

Everything below captures the working spec that drives the implementation. Keep it handy when adding modules or extending behavior.

# cleanup_spec.md
# Specification for the `cleanup` macOS Cleanup Tool

## Overview
This document defines the requirements, structure, and behavior of the `cleanup` macOS cleanup utility.  
It is intended for use with AI-assisted coding tools such as Codex or GitHub Copilot.

## Goals
- Safe, modular macOS cleanup tool
- Per-section confirmation
- Detailed statistics for every file/directory removed
- Reproducible with `uv`
- Extensible to Linux and Docker later

## Directory Structure
```
cleanup/
 ├─ cleanup.py
 ├─ stats.py
 ├─ utils.py
 ├─ modules/
 │   ├─ __init__.py
 │   ├─ caches.py
 │   ├─ xcode.py
 │   ├─ logs.py
 │   ├─ mail.py
 │   ├─ homebrew.py
 │   ├─ docker.py
 │   ├─ cloud.py
 │   └─ timemachine.py
 ├─ pyproject.toml
 └─ README.md
```

## Requirements for Each Cleanup Section
Each module must export:
```python
def scan_and_cleanup(stats, utils, confirm=True):
    ...
```

Each section must:
- Identify all items it can clean (with friendly names and paths)
- Calculate size before deletion
- Request confirmation (see confirmation flow below)
- Use safe delete helpers
- Return structured stats that the `stats` module can serialize

## Modules

### caches.py
Targets:
- Allowed roots:
  - ~/Library/Caches/*
  - ~/Library/Application Support/Code/User/workspaceStorage/*
- Skip:
  - Safari and iCloud caches entirely
  - Anything outside the `~/Library` tree
Implementation detail:
- Use a hard-coded allowlist of subdirectories (e.g., `com.apple.dt.Xcode`, `org.python.python`, `com.microsoft.VSCode`) so we never recurse into unknown vendor directories.

### xcode.py
Targets:
- DerivedData
- Archives
- DeviceSupport
Implementation detail:
- Resolve paths via `~/Library/Developer/Xcode`
- Report individual folders (e.g., each archive bundle) with sizes before prompting
- Offer per-folder confirmation plus a global "all" shortcut

### logs.py
Targets:
- ~/Library/Logs/*
- /Library/Logs/*
- DiagnosticReports
Implementation detail:
- Match DiagnosticReports via `~/Library/Logs/DiagnosticReports/*.crash` and `/Library/Logs/DiagnosticReports/*.crash`
- Explicitly skip `/Library/Logs/DiagnosticReports/RetainedLogs`
- Provide a dry-run summary before asking for confirmation

### mail.py
Safe-only:
- Mail logs
- Attachments cache
Implementation detail:
- Limit to `~/Library/Containers/com.apple.mail/Data/Library/Logs` and `~/Library/Containers/com.apple.mail/Data/Library/Application Support/Mail/Plug-ins`
- Never touch message stores or envelopes
- Prompt once per subdirectory

### homebrew.py
Use:
- brew cleanup -s
- brew autoremove
Confirmation flow:
- Run `brew cleanup -n --json` (fallback to parsing text) and present projected savings grouped by formula/cask.
- Ask for a single confirmation covering both `brew cleanup -s` and `brew autoremove`. If declined, skip both commands.
- Always display the exact commands that will run before prompting.

### docker.py
Targets:
- Output from `docker system df` (images, containers, volumes, build cache)
- Commands: `docker container prune`, `docker image prune -a`, `docker volume prune`
Implementation detail:
- Always show a `docker system df` summary; destructive commands only run when `CLEANUP_ENABLE_DOCKER=1`.
- Provide per-command confirmations so you can, for example, prune containers but leave volumes intact.

### cloud.py
Targets:
- Dropbox/OneDrive/Google Drive cache directories
- Top-level folders under `~/Library/CloudStorage` (evict to make them online-only)
Implementation detail:
- Delete only vendor cache directories via `safe_delete`.
- Evictions run `brctl evict <folder>` and require `CLEANUP_ALLOW_CLOUD_EVICT=1` so you can’t accidentally purge a synced folder.

### timemachine.py
Targets:
- Local Time Machine snapshots listed by `tmutil listlocalsnapshots /`
- Disk usage summary from `tmutil localsnapshotdiskusage /`
Implementation detail:
- Display snapshot identifiers and current disk usage.
- Require confirmation before calling `tmutil deletelocalsnapshots <id>` for each entry; record individual success or error per snapshot.

## utils.py Requirements
Must provide:
- get_size(path)
- format_size(bytes)
- safe_delete(path, dry_run=False, send_to_trash=False)
- confirm(prompt)
- validate_path(path, allowed_roots)
- list_candidates(paths) -> helper to expand globs and filter by allowlist
- prompt_choices(prompt, choices) for multi-item confirmation

## stats.py Requirements
Must:
- Store per-section stats in the shape:
  ```json
  {
    "section": "caches",
    "start": "<iso8601>",
    "end": "<iso8601>",
    "duration_seconds": 1.23,
    "items": [
      {"path": "/Users/me/.../DerivedData", "size_bytes": 1234, "status": "deleted"},
      {"path": "/Users/me/.../Archive.xcarchive", "size_bytes": 2345, "status": "skipped"}
    ],
    "total_removed_bytes": 3579,
    "notes": "optional free-form string"
  }
  ```
- Track sizes, durations, per-item status, and aggregate totals
- Write JSON to ~/.cleanup/history/<timestamp>.json (create directories as needed)
- Provide final summary helpers (`print_section_summary(stats)`, `print_overall_summary(stats)`)

## cleanup.py (Main Entrypoint)
Responsible for:
1. Loading modules
2. Running sections in order
3. Confirming before each section
4. Recording stats
5. Printing a final human-readable summary
6. Saving JSON stats file
Confirmation flow:
- Load all modules and build a list of sections (name + module ref + description)
- For each section:
  1. Show dry-run stats generated by the module (paths + sizes)
  2. Ask for confirmation via `utils.confirm`
  3. Only call `safe_delete` if confirmed; otherwise mark items as `skipped`

## pyproject.toml Minimum
```
[project]
name = "cleanup"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "send2trash"
]

[tool.uv]
```

## Safety Requirements
- No deletions without confirmation
- Never delete outside allowed directories
- Always use safe_delete
- Validate all paths before removal

## Future Extensions
- docker.py module
- linux.py module
- trash-based undo system

End of specification.
