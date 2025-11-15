"""Stats collection and reporting."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class SectionRun:
    """Information about a section execution."""

    recorder: "StatsRecorder"
    name: str
    description: str = ""
    start: datetime = field(default_factory=_now)
    end: Optional[datetime] = None
    items: List[Dict[str, Any]] = field(default_factory=list)
    notes: str | None = None

    def __enter__(self) -> "SectionRun":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close(error=str(exc) if exc else None)

    def add_item(self, path: str, size_bytes: int, status: str, note: str | None = None) -> None:
        self.items.append(
            {
                "path": path,
                "size_bytes": size_bytes,
                "status": status,
                "note": note,
            }
        )

    def set_notes(self, note: str) -> None:
        self.notes = note

    def close(self, *, error: str | None = None) -> None:
        if self.end is not None:
            return
        self.end = _now()
        duration = (self.end - self.start).total_seconds()
        total_removed = sum(item["size_bytes"] for item in self.items if item["status"] == "deleted")
        record = {
            "section": self.name,
            "description": self.description,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "duration_seconds": duration,
            "items": self.items,
            "total_removed_bytes": total_removed,
            "notes": self.notes,
        }
        if error:
            record["error"] = error
        self.recorder._finalize(record)


class StatsRecorder:
    """Aggregate stats across all sections."""

    def __init__(self) -> None:
        self.sections: list[dict[str, Any]] = []

    def start_section(self, name: str, description: str = "") -> SectionRun:
        return SectionRun(self, name, description)

    def _finalize(self, record: dict[str, Any]) -> None:
        self.sections.append(record)

    def as_dict(self) -> dict[str, Any]:
        total_removed = sum(section.get("total_removed_bytes", 0) for section in self.sections)
        return {
            "generated_at": _now().isoformat(),
            "total_removed_bytes": total_removed,
            "sections": self.sections,
        }

    def save(self, *, history_dir: str | None = None) -> Path:
        history_root = Path(history_dir or Path.home() / ".cleanup" / "history")
        history_root.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        output_path = history_root / f"{timestamp}.json"
        with output_path.open("w", encoding="utf-8") as fh:
            json.dump(self.as_dict(), fh, indent=2)
        return output_path

    # Summary helpers -----------------------------------------------------
    def print_section_summary(self, section: dict[str, Any]) -> None:
        name = section["section"]
        removed = section.get("total_removed_bytes", 0)
        print(f"[{name}] Removed {removed} bytes across {len(section.get('items', []))} item(s).")
        for item in section.get("items", []):
            print(f"  - {item['status'].upper():7} {item['path']} ({item['size_bytes']} bytes)")

    def print_overall_summary(self) -> None:
        print("\n=== Cleanup Summary ===")
        for section in self.sections:
            self.print_section_summary(section)
        total = sum(section.get("total_removed_bytes", 0) for section in self.sections)
        print(f"Total reclaimed: {total} bytes")
