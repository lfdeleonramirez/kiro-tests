"""Status Calculator module for computing project progress statistics.

Pure functions for calculating aggregate and per-section project status.
"""

from dataclasses import dataclass

from spec_parser import TaskEntry


@dataclass
class SectionStatus:
    """Status breakdown for a single section."""

    section_name: str
    total: int
    completed: int
    remaining: int
    percentage: int  # 0-100, rounded to nearest integer


@dataclass
class ProjectStatus:
    """Aggregate project status with per-section breakdown."""

    total: int
    completed: int
    remaining: int
    percentage: int  # 0-100, rounded to nearest integer
    sections: list[SectionStatus]


def calculate_status(tasks: list[TaskEntry]) -> ProjectStatus:
    """Calculate aggregate and per-section project status.

    Counts only leaf tasks (sub-tasks counted individually,
    parent tasks with sub-tasks are not counted separately).
    """
    if not tasks:
        return ProjectStatus(
            total=0,
            completed=0,
            remaining=0,
            percentage=0,
            sections=[],
        )

    # Identify parent task identifiers (tasks that have children)
    parent_ids = {task.parent_id for task in tasks if task.parent_id is not None}

    # Filter to leaf tasks only (tasks whose identifier is NOT a parent)
    leaf_tasks = [task for task in tasks if task.identifier not in parent_ids]

    # Calculate overall counts
    total = len(leaf_tasks)
    completed = sum(1 for task in leaf_tasks if task.completed)
    remaining = total - completed
    percentage = round(completed / total * 100) if total > 0 else 0

    # Calculate per-section breakdown
    sections_dict: dict[str, list[TaskEntry]] = {}
    for task in leaf_tasks:
        if task.section not in sections_dict:
            sections_dict[task.section] = []
        sections_dict[task.section].append(task)

    sections: list[SectionStatus] = []
    for section_name, section_tasks in sections_dict.items():
        section_total = len(section_tasks)
        section_completed = sum(1 for t in section_tasks if t.completed)
        section_remaining = section_total - section_completed
        section_percentage = round(section_completed / section_total * 100) if section_total > 0 else 0
        sections.append(
            SectionStatus(
                section_name=section_name,
                total=section_total,
                completed=section_completed,
                remaining=section_remaining,
                percentage=section_percentage,
            )
        )

    return ProjectStatus(
        total=total,
        completed=completed,
        remaining=remaining,
        percentage=percentage,
        sections=sections,
    )
