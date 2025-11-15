"""Main entrypoint for the cleanup utility."""

from __future__ import annotations

import sys
import traceback

from . import utils
from .modules import load_modules
from .stats import StatsRecorder


def run(confirm: bool = True) -> int:
    recorder = StatsRecorder()
    print(
        """
cleanup inspects caches, logs, and other developer leftovers.
Nothing is deleted without a preview + confirmation, and items are sent to the Trash when possible.
You stay in control: answer "n" (or Ctrl+C) to skip any step—data outside the approved directories is never touched.
"""
    )
    for name, description, module in load_modules():
        print(f"\n=== {name.upper()} ===")
        with recorder.start_section(name, description) as section:
            try:
                module.scan_and_cleanup(section, utils, confirm=confirm)
            except Exception as exc:  # pragma: no cover - defensive
                section.set_notes(f"Errored: {exc}")
                traceback.print_exc()
    history_path = recorder.save()
    recorder.print_overall_summary()
    print(f"\nStats written to {history_path}")
    return 0


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
