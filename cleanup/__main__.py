"""Allow running the package directly via `python -m cleanup`."""

from __future__ import annotations

from .cleanup import main


if __name__ == "__main__":  # pragma: no cover - convenience shim
    main()
