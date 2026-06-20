"""Spec Parser module for reading and parsing Kiro spec files.

Pure functions for parsing tasks.md and requirements.md into structured data.
"""

import re
from dataclasses import dataclass


@dataclass
class TaskEntry:
    """A single unit of work extracted from a tasks.md file."""

    identifier: str  # e.g., "1.1" or "2.3"
    description: str  # Task text without checkbox markup
    completed: bool  # True if [x], False if [ ]
    parent_id: str | None  # None for top-level, parent identifier for sub-tasks
    section: str  # Parent requirement/section heading


@dataclass
class RequirementEntry:
    """A single requirement extracted from a requirements.md file."""

    identifier: str  # e.g., "1", "2"
    title: str  # Requirement heading text
    user_story: str  # User story text
    acceptance_criteria: list[str]  # List of criteria strings


# Regex for markdown checkbox lines: optional leading whitespace, then `- [x]` or `- [ ]`
_CHECKBOX_RE = re.compile(
    r"^(?P<indent>\s*)- \[(?P<status>[xX ])\]\s+(?P<text>.+)$"
)

# Regex for markdown headings (## or more)
_HEADING_RE = re.compile(r"^(?P<hashes>#{1,6})\s+(?P<text>.+)$")


def parse_tasks(content: str) -> list[TaskEntry]:
    """Parse tasks.md content into structured TaskEntry items."""
    lines = content.splitlines()
    tasks: list[TaskEntry] = []
    current_section = "Tasks"
    top_level_count = 0
    sub_task_count = 0
    current_parent_id: str | None = None

    for line in lines:
        # Check for heading to update section context
        heading_match = _HEADING_RE.match(line)
        if heading_match:
            current_section = heading_match.group("text").strip()
            continue

        # Check for checkbox task
        checkbox_match = _CHECKBOX_RE.match(line)
        if checkbox_match:
            indent = checkbox_match.group("indent")
            status = checkbox_match.group("status")
            text = checkbox_match.group("text").strip()
            completed = status.lower() == "x"
            indent_len = len(indent)

            if indent_len < 2:
                # Top-level task
                top_level_count += 1
                sub_task_count = 0
                identifier = str(top_level_count)
                current_parent_id = identifier
                tasks.append(
                    TaskEntry(
                        identifier=identifier,
                        description=text,
                        completed=completed,
                        parent_id=None,
                        section=current_section,
                    )
                )
            else:
                # Sub-task (indented 2+ spaces)
                sub_task_count += 1
                identifier = f"{current_parent_id}.{sub_task_count}"
                tasks.append(
                    TaskEntry(
                        identifier=identifier,
                        description=text,
                        completed=completed,
                        parent_id=current_parent_id,
                        section=current_section,
                    )
                )

    return tasks


def parse_requirements(content: str) -> list[RequirementEntry]:
    """Parse requirements.md content into structured RequirementEntry items."""
    requirements: list[RequirementEntry] = []
    lines = content.split("\n")

    # Pattern for requirement headings: ### Requirement N: Title
    heading_pattern = re.compile(r"^###\s+Requirement\s+(\d+):\s*(.+)$")

    i = 0
    while i < len(lines):
        match = heading_pattern.match(lines[i])
        if match:
            identifier = match.group(1)
            title = match.group(2).strip()
            i += 1

            # Extract user story
            user_story = ""
            while i < len(lines):
                line = lines[i].strip()
                if line.startswith("**User Story:**"):
                    # Extract the user story text after the marker
                    user_story = line[len("**User Story:**"):].strip()
                    i += 1
                    # Continue reading subsequent lines as part of the user story
                    # until we hit a blank line or a heading or acceptance criteria
                    while i < len(lines):
                        next_line = lines[i].strip()
                        if next_line == "" or next_line.startswith("#") or next_line.startswith("#### Acceptance Criteria"):
                            break
                        user_story += " " + next_line
                        i += 1
                    break
                elif line.startswith("#"):
                    # Hit another heading without finding user story
                    break
                else:
                    i += 1

            # Extract acceptance criteria
            acceptance_criteria: list[str] = []
            # Find the acceptance criteria section
            while i < len(lines):
                line = lines[i].strip()
                if line.startswith("#### Acceptance Criteria") or line.startswith("**Acceptance Criteria"):
                    i += 1
                    break
                elif heading_pattern.match(line) or (line.startswith("### ") and not line.startswith("#### ")):
                    # Hit next requirement heading without finding criteria section
                    break
                else:
                    i += 1

            # Read numbered criteria items
            while i < len(lines):
                line = lines[i].strip()
                # Stop at next requirement heading or next major section
                if heading_pattern.match(line) or (line.startswith("### ") and not line.startswith("#### ")):
                    break
                # Match numbered criteria (e.g., "1. ...", "2. ...")
                criteria_match = re.match(r"^\d+\.\s+(.+)$", line)
                if criteria_match:
                    criterion = criteria_match.group(1)
                    i += 1
                    # Continue reading continuation lines for multi-line criteria
                    while i < len(lines):
                        next_line = lines[i].strip()
                        if next_line == "" or re.match(r"^\d+\.\s+", next_line) or next_line.startswith("#") or heading_pattern.match(next_line):
                            break
                        criterion += " " + next_line
                        i += 1
                    acceptance_criteria.append(criterion)
                else:
                    i += 1

            requirements.append(RequirementEntry(
                identifier=identifier,
                title=title,
                user_story=user_story,
                acceptance_criteria=acceptance_criteria,
            ))
        else:
            i += 1

    return requirements


def validate_tasks_structure(content: str) -> str | None:
    """Return error message if content lacks expected structure, else None."""
    checkbox_pattern = re.compile(r"- \[[ x]\]")
    if not checkbox_pattern.search(content):
        return "No markdown checkbox items found"
    return None


def validate_requirements_structure(content: str) -> str | None:
    """Return error message if content lacks expected structure, else None."""
    requirement_pattern = re.compile(r"^###\s+Requirement", re.MULTILINE)
    if not requirement_pattern.search(content):
        return "No requirement headings found"
    return None
