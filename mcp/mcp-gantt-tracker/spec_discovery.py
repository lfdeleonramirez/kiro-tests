"""Spec Discovery module for scanning the filesystem to find spec directories.

Functions for discovering .kiro/specs/ directories and their contents.
"""

import os
from dataclasses import dataclass


@dataclass
class SpecInfo:
    """Information about a discovered spec directory."""

    feature_name: str  # Directory name
    path: str  # Full path to spec directory
    has_requirements: bool  # Whether requirements.md exists
    has_tasks: bool  # Whether tasks.md exists


def validate_project_path(path: str) -> str | None:
    """Return error message if path is invalid, else None."""
    if not os.path.exists(path) or not os.path.isdir(path):
        return f"Path does not exist or is not accessible: {path}"
    return None


def discover_specs(project_root: str) -> list[SpecInfo] | str:
    """Scan .kiro/specs/ for all spec directories.

    Returns a list of SpecInfo objects for each spec found, or an error string
    if the .kiro/specs/ directory does not exist.
    """
    specs_dir = os.path.join(project_root, ".kiro", "specs")

    if not os.path.isdir(specs_dir):
        return f"No specs directory found at {project_root}/.kiro/specs/"

    specs: list[SpecInfo] = []

    for entry in sorted(os.listdir(specs_dir)):
        entry_path = os.path.join(specs_dir, entry)
        if os.path.isdir(entry_path):
            has_requirements = os.path.isfile(
                os.path.join(entry_path, "requirements.md")
            )
            has_tasks = os.path.isfile(os.path.join(entry_path, "tasks.md"))
            specs.append(
                SpecInfo(
                    feature_name=entry,
                    path=entry_path,
                    has_requirements=has_requirements,
                    has_tasks=has_tasks,
                )
            )

    return specs
