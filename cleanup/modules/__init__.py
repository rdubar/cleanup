"""Cleanup sections."""

from importlib import import_module

SECTION_SPECS = [
    ("caches", "Developer-related caches"),
    ("xcode", "Xcode DerivedData, Archives, and DeviceSupport"),
    ("logs", "User and system log files"),
    ("mail", "Mail logs and safe attachments caches"),
    ("homebrew", "Homebrew cleanup and autoremove"),
    ("docker", "Docker data files and pruning helpers"),
    ("cloud", "Cloud storage caches and eviction helpers"),
    ("timemachine", "Time Machine local snapshots"),
]


def load_modules():
    """Yield (name, description, module)."""
    for name, description in SECTION_SPECS:
        module = import_module(f"cleanup.modules.{name}")
        yield name, description, module
