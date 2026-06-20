"""Unit and property tests for the Spec Parser module."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from spec_parser import (
    RequirementEntry,
    TaskEntry,
    parse_requirements,
    parse_tasks,
    validate_requirements_structure,
    validate_tasks_structure,
)


class TestParseTasks:
    """Unit tests for the parse_tasks function."""

    def test_empty_content_returns_empty_list(self):
        """Empty input produces no tasks."""
        assert parse_tasks("") == []

    def test_single_top_level_task_completed(self):
        """A single completed top-level task is parsed correctly."""
        content = "- [x] Set up project\n"
        tasks = parse_tasks(content)
        assert len(tasks) == 1
        assert tasks[0] == TaskEntry(
            identifier="1",
            description="Set up project",
            completed=True,
            parent_id=None,
            section="Tasks",
        )

    def test_single_top_level_task_incomplete(self):
        """A single incomplete top-level task is parsed correctly."""
        content = "- [ ] Implement feature\n"
        tasks = parse_tasks(content)
        assert len(tasks) == 1
        assert tasks[0].completed is False
        assert tasks[0].identifier == "1"

    def test_multiple_top_level_tasks(self):
        """Multiple top-level tasks are numbered sequentially."""
        content = "- [x] First task\n- [ ] Second task\n- [x] Third task\n"
        tasks = parse_tasks(content)
        assert len(tasks) == 3
        assert tasks[0].identifier == "1"
        assert tasks[1].identifier == "2"
        assert tasks[2].identifier == "3"
        assert tasks[0].parent_id is None
        assert tasks[1].parent_id is None
        assert tasks[2].parent_id is None

    def test_sub_tasks_with_indentation(self):
        """Indented tasks are treated as sub-tasks with parent_id set."""
        content = "- [x] Parent task\n  - [ ] Sub-task A\n  - [x] Sub-task B\n"
        tasks = parse_tasks(content)
        assert len(tasks) == 3
        # Parent
        assert tasks[0].identifier == "1"
        assert tasks[0].parent_id is None
        # Sub-tasks
        assert tasks[1].identifier == "1.1"
        assert tasks[1].parent_id == "1"
        assert tasks[1].completed is False
        assert tasks[2].identifier == "1.2"
        assert tasks[2].parent_id == "1"
        assert tasks[2].completed is True

    def test_multiple_parents_with_subtasks(self):
        """Sub-task numbering resets for each parent."""
        content = (
            "- [x] First parent\n"
            "  - [ ] Sub 1\n"
            "  - [ ] Sub 2\n"
            "- [ ] Second parent\n"
            "  - [x] Sub A\n"
        )
        tasks = parse_tasks(content)
        assert len(tasks) == 5
        assert tasks[0].identifier == "1"
        assert tasks[1].identifier == "1.1"
        assert tasks[2].identifier == "1.2"
        assert tasks[3].identifier == "2"
        assert tasks[4].identifier == "2.1"
        assert tasks[4].parent_id == "2"

    def test_section_from_heading(self):
        """Tasks inherit section from the most recent heading."""
        content = (
            "## Setup\n\n"
            "- [x] Install deps\n\n"
            "## Implementation\n\n"
            "- [ ] Write code\n"
        )
        tasks = parse_tasks(content)
        assert len(tasks) == 2
        assert tasks[0].section == "Setup"
        assert tasks[1].section == "Implementation"

    def test_default_section_when_no_heading(self):
        """Without headings, default section is 'Tasks'."""
        content = "- [ ] Some task\n"
        tasks = parse_tasks(content)
        assert tasks[0].section == "Tasks"

    def test_uppercase_x_is_completed(self):
        """Uppercase X in checkbox is treated as completed."""
        content = "- [X] Done task\n"
        tasks = parse_tasks(content)
        assert tasks[0].completed is True

    def test_description_stripped_of_whitespace(self):
        """Task descriptions have leading/trailing whitespace stripped."""
        content = "- [ ]   Extra spaces around text   \n"
        tasks = parse_tasks(content)
        assert tasks[0].description == "Extra spaces around text"

    def test_deeper_indentation_still_sub_task(self):
        """4-space indentation is still treated as sub-task."""
        content = "- [x] Parent\n    - [ ] Deep sub-task\n"
        tasks = parse_tasks(content)
        assert len(tasks) == 2
        assert tasks[1].identifier == "1.1"
        assert tasks[1].parent_id == "1"

    def test_non_checkbox_lines_ignored(self):
        """Lines without checkbox syntax are ignored."""
        content = (
            "# Title\n"
            "Some description text\n"
            "- [x] Actual task\n"
            "  - Regular list item without checkbox\n"
            "- [ ] Another task\n"
        )
        tasks = parse_tasks(content)
        assert len(tasks) == 2
        assert tasks[0].identifier == "1"
        assert tasks[1].identifier == "2"

    def test_heading_levels_all_set_section(self):
        """Any heading level (# to ######) updates the section."""
        content = (
            "# H1 Section\n"
            "- [x] Task A\n"
            "### H3 Section\n"
            "- [ ] Task B\n"
        )
        tasks = parse_tasks(content)
        assert tasks[0].section == "H1 Section"
        assert tasks[1].section == "H3 Section"

    def test_realistic_tasks_md(self):
        """Parse a realistic tasks.md with multiple sections and nesting."""
        content = """\
# Implementation Plan

## Tasks

- [x] 1. Set up project structure
  - [x] 1.1 Create directories
  - [x] 1.2 Create config files
- [ ] 2. Implement core
  - [ ] 2.1 Implement parser
  - [x] 2.2 Implement generator
  - [ ] 2.3 Implement calculator
"""
        tasks = parse_tasks(content)
        assert len(tasks) == 7
        # Top-level identifiers
        assert tasks[0].identifier == "1"
        assert tasks[3].identifier == "2"
        # Sub-task identifiers
        assert tasks[1].identifier == "1.1"
        assert tasks[2].identifier == "1.2"
        assert tasks[4].identifier == "2.1"
        assert tasks[5].identifier == "2.2"
        assert tasks[6].identifier == "2.3"
        # Parent references
        assert tasks[4].parent_id == "2"
        assert tasks[5].parent_id == "2"
        # Section
        assert all(t.section == "Tasks" for t in tasks)


# Feature: mcp-gantt-tracker, Property 3: Hierarchy preservation in task parsing
class TestHierarchyPreservationProperty:
    """Property-based tests for hierarchy preservation in task parsing."""

    # Strategy for generating task descriptions (alphanumeric, no special markdown chars)
    _description_st = st.text(
        alphabet=st.characters(whitelist_categories=("L", "N", "Zs"), whitelist_characters="-_"),
        min_size=1,
        max_size=30,
    ).map(lambda s: s.strip()).filter(lambda s: len(s) > 0)

    # Strategy for generating a single parent task with 0 or more sub-tasks
    @staticmethod
    def _parent_with_subtasks_st():
        """Generate a parent task with 0+ sub-tasks as (parent_desc, parent_completed, [(sub_desc, sub_completed), ...])."""
        return st.tuples(
            # Parent description
            st.text(
                alphabet=st.characters(whitelist_categories=("L", "N", "Zs"), whitelist_characters="-_"),
                min_size=1,
                max_size=30,
            ).map(lambda s: s.strip()).filter(lambda s: len(s) > 0),
            # Parent completed status
            st.booleans(),
            # Sub-tasks: list of (description, completed) tuples
            st.lists(
                st.tuples(
                    st.text(
                        alphabet=st.characters(whitelist_categories=("L", "N", "Zs"), whitelist_characters="-_"),
                        min_size=1,
                        max_size=30,
                    ).map(lambda s: s.strip()).filter(lambda s: len(s) > 0),
                    st.booleans(),
                ),
                min_size=0,
                max_size=5,
            ),
        )

    @given(
        task_groups=st.lists(
            st.tuples(
                # Parent description
                st.text(
                    alphabet=st.characters(whitelist_categories=("L", "N", "Zs"), whitelist_characters="-_"),
                    min_size=1,
                    max_size=30,
                ).map(lambda s: s.strip()).filter(lambda s: len(s) > 0),
                # Parent completed status
                st.booleans(),
                # Sub-tasks list
                st.lists(
                    st.tuples(
                        st.text(
                            alphabet=st.characters(whitelist_categories=("L", "N", "Zs"), whitelist_characters="-_"),
                            min_size=1,
                            max_size=30,
                        ).map(lambda s: s.strip()).filter(lambda s: len(s) > 0),
                        st.booleans(),
                    ),
                    min_size=0,
                    max_size=5,
                ),
            ),
            min_size=1,
            max_size=10,
        )
    )
    @settings(max_examples=100)
    def test_hierarchy_preserved_after_parse(self, task_groups):
        """
        **Validates: Requirements 1.5**

        For any valid hierarchical task structure with up to 2 levels of nesting,
        serializing to tasks.md format and parsing back should preserve all
        parent-child relationships.
        """
        # Serialize the generated structure to tasks.md format
        lines = []
        for parent_desc, parent_completed, subtasks in task_groups:
            parent_check = "[x]" if parent_completed else "[ ]"
            lines.append(f"- {parent_check} {parent_desc}")
            for sub_desc, sub_completed in subtasks:
                sub_check = "[x]" if sub_completed else "[ ]"
                lines.append(f"  - {sub_check} {sub_desc}")

        content = "\n".join(lines) + "\n"

        # Parse the content
        parsed_tasks = parse_tasks(content)

        # Verify the number of parsed tasks matches the generated structure
        expected_total = sum(1 + len(subtasks) for _, _, subtasks in task_groups)
        assert len(parsed_tasks) == expected_total

        # Walk through the structure and verify hierarchy
        task_index = 0
        for parent_index, (parent_desc, parent_completed, subtasks) in enumerate(task_groups, start=1):
            parent_id = str(parent_index)

            # Verify parent task
            parent_task = parsed_tasks[task_index]
            assert parent_task.identifier == parent_id
            assert parent_task.parent_id is None, (
                f"Top-level task '{parent_task.description}' should have parent_id=None"
            )
            task_index += 1

            # Verify sub-tasks
            for sub_index, (sub_desc, sub_completed) in enumerate(subtasks, start=1):
                sub_task = parsed_tasks[task_index]
                expected_sub_id = f"{parent_id}.{sub_index}"
                assert sub_task.identifier == expected_sub_id, (
                    f"Sub-task should have identifier '{expected_sub_id}', got '{sub_task.identifier}'"
                )
                assert sub_task.parent_id == parent_id, (
                    f"Sub-task '{sub_task.description}' should have parent_id='{parent_id}', got '{sub_task.parent_id}'"
                )
                task_index += 1


# --- Strategies for Property-Based Tests ---

# Simple printable text that won't interfere with markdown parsing
_safe_text = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "P", "S", "Z"),
        blacklist_characters="#\n\r*_`[](){}|\\<>!~",
    ),
    min_size=1,
    max_size=50,
).map(lambda s: s.strip()).filter(lambda s: len(s) > 0 and "Requirement" not in s)

# Strategy for a single acceptance criterion (no newlines, no special md chars)
_criterion_text = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "P", "S", "Z"),
        blacklist_characters="#\n\r*_`[](){}|\\<>!~",
    ),
    min_size=1,
    max_size=80,
).map(lambda s: s.strip()).filter(lambda s: len(s) > 0 and "Requirement" not in s)

# Strategy for generating a valid RequirementEntry
_requirement_entry_strategy = st.builds(
    RequirementEntry,
    identifier=st.integers(min_value=1, max_value=99).map(str),
    title=_safe_text,
    user_story=_safe_text,
    acceptance_criteria=st.lists(_criterion_text, min_size=1, max_size=5),
)


def _serialize_requirements(requirements: list[RequirementEntry]) -> str:
    """Serialize a list of RequirementEntry items into requirements.md format."""
    lines: list[str] = []
    for req in requirements:
        lines.append(f"### Requirement {req.identifier}: {req.title}")
        lines.append("")
        lines.append(f"**User Story:** {req.user_story}")
        lines.append("")
        lines.append("#### Acceptance Criteria")
        lines.append("")
        for idx, criterion in enumerate(req.acceptance_criteria, start=1):
            lines.append(f"{idx}. {criterion}")
        lines.append("")
    return "\n".join(lines)


# Feature: mcp-gantt-tracker, Property 2: Requirements parsing round-trip
class TestRequirementsParsingRoundTrip:
    """Property-based tests for requirements parsing round-trip."""

    @settings(max_examples=100)
    @given(
        requirements=st.lists(
            _requirement_entry_strategy,
            min_size=1,
            max_size=5,
        ).filter(
            # Ensure unique identifiers so parsing doesn't get confused
            lambda reqs: len(set(r.identifier for r in reqs)) == len(reqs)
        )
    )
    def test_requirements_round_trip(self, requirements: list[RequirementEntry]):
        """
        **Validates: Requirements 1.2**

        For any valid list of RequirementEntry items, serializing to
        requirements.md markdown format and parsing back should yield
        equivalent entries with identical identifiers, titles, user stories,
        and acceptance criteria.
        """
        # Serialize to markdown
        markdown = _serialize_requirements(requirements)

        # Parse back
        parsed = parse_requirements(markdown)

        # Verify round-trip preserves all fields
        assert len(parsed) == len(requirements)

        for original, result in zip(requirements, parsed):
            assert result.identifier == original.identifier
            assert result.title == original.title
            assert result.user_story == original.user_story
            assert result.acceptance_criteria == original.acceptance_criteria


class TestParseRequirements:
    """Unit tests for the parse_requirements function."""

    def test_empty_content_returns_empty_list(self):
        """Empty input produces no requirements."""
        assert parse_requirements("") == []

    def test_single_requirement(self):
        """A single requirement with user story and criteria is parsed correctly."""
        content = (
            "### Requirement 1: Parse Kiro Spec Files\n"
            "\n"
            "**User Story:** As a developer, I want to parse spec files.\n"
            "\n"
            "#### Acceptance Criteria\n"
            "\n"
            "1. The parser shall extract task entries\n"
            "2. The parser shall preserve hierarchy\n"
        )
        reqs = parse_requirements(content)
        assert len(reqs) == 1
        assert reqs[0].identifier == "1"
        assert reqs[0].title == "Parse Kiro Spec Files"
        assert reqs[0].user_story == "As a developer, I want to parse spec files."
        assert len(reqs[0].acceptance_criteria) == 2
        assert reqs[0].acceptance_criteria[0] == "The parser shall extract task entries"
        assert reqs[0].acceptance_criteria[1] == "The parser shall preserve hierarchy"

    def test_multiple_requirements(self):
        """Multiple requirements are parsed in order."""
        content = (
            "### Requirement 1: First Feature\n"
            "\n"
            "**User Story:** As a user, I want the first feature.\n"
            "\n"
            "#### Acceptance Criteria\n"
            "\n"
            "1. Criterion A\n"
            "\n"
            "### Requirement 2: Second Feature\n"
            "\n"
            "**User Story:** As a user, I want the second feature.\n"
            "\n"
            "#### Acceptance Criteria\n"
            "\n"
            "1. Criterion B\n"
            "2. Criterion C\n"
        )
        reqs = parse_requirements(content)
        assert len(reqs) == 2
        assert reqs[0].identifier == "1"
        assert reqs[0].title == "First Feature"
        assert reqs[0].user_story == "As a user, I want the first feature."
        assert len(reqs[0].acceptance_criteria) == 1
        assert reqs[1].identifier == "2"
        assert reqs[1].title == "Second Feature"
        assert reqs[1].user_story == "As a user, I want the second feature."
        assert len(reqs[1].acceptance_criteria) == 2

    def test_requirement_with_no_criteria(self):
        """A requirement without acceptance criteria returns empty list for criteria."""
        content = (
            "### Requirement 1: Basic Feature\n"
            "\n"
            "**User Story:** As a user, I want something.\n"
        )
        reqs = parse_requirements(content)
        assert len(reqs) == 1
        assert reqs[0].acceptance_criteria == []

    def test_realistic_requirements_md(self):
        """Parse a realistic requirements.md format similar to the spec."""
        content = """\
# Requirements Document

## Introduction

Some introductory text about the project.

## Requirements

### Requirement 1: Parse Kiro Spec Files

**User Story:** As a developer, I want the MCP server to parse my Kiro spec files, so that I can track project progress without manual data entry.

#### Acceptance Criteria

1. WHEN a valid tasks.md file path is provided, THE Spec_Parser SHALL extract all Task_Entry items
2. WHEN a valid requirements.md file path is provided, THE Spec_Parser SHALL extract all Requirement_Entry items
3. IF a provided file path does not exist, THEN THE Spec_Parser SHALL return an error message

### Requirement 2: Generate Gantt Chart Visualization

**User Story:** As a developer, I want to see a Gantt chart of my project tasks, so that I can visually understand the project timeline.

#### Acceptance Criteria

1. WHEN a list of Task_Entry items is provided, THE Gantt_Generator SHALL produce a Gantt_Chart in Mermaid format
2. THE Gantt_Generator SHALL mark completed tasks with Mermaid status "done"
"""
        reqs = parse_requirements(content)
        assert len(reqs) == 2
        assert reqs[0].identifier == "1"
        assert reqs[0].title == "Parse Kiro Spec Files"
        assert "parse my Kiro spec files" in reqs[0].user_story
        assert len(reqs[0].acceptance_criteria) == 3
        assert reqs[1].identifier == "2"
        assert reqs[1].title == "Generate Gantt Chart Visualization"
        assert len(reqs[1].acceptance_criteria) == 2

    def test_content_without_requirement_headings(self):
        """Content without ### Requirement headings returns empty list."""
        content = (
            "# Some Document\n"
            "\n"
            "## Section\n"
            "\n"
            "Just plain text, no requirements.\n"
        )
        reqs = parse_requirements(content)
        assert reqs == []


class TestValidateTasksStructure:
    """Unit tests for the validate_tasks_structure function."""

    def test_valid_content_returns_none(self):
        """Valid tasks content with checkboxes returns None."""
        content = "- [x] Task one\n- [ ] Task two\n"
        assert validate_tasks_structure(content) is None

    def test_content_without_checkboxes_returns_error(self):
        """Content without markdown checkboxes returns an error string."""
        content = "# Tasks\n\nSome text without any checkboxes\n- Regular list item\n"
        result = validate_tasks_structure(content)
        assert result is not None
        assert isinstance(result, str)
        assert "checkbox" in result.lower() or "No markdown checkbox" in result

    def test_empty_string_returns_error(self):
        """Empty string returns an error since no checkboxes exist."""
        result = validate_tasks_structure("")
        assert result is not None
        assert isinstance(result, str)

    def test_only_headings_returns_error(self):
        """Content with only headings but no checkboxes returns error."""
        content = "## Section A\n## Section B\n"
        result = validate_tasks_structure(content)
        assert result is not None

    def test_unchecked_checkbox_is_valid(self):
        """A single unchecked checkbox is still valid structure."""
        content = "- [ ] Incomplete task\n"
        assert validate_tasks_structure(content) is None


class TestValidateRequirementsStructure:
    """Unit tests for the validate_requirements_structure function."""

    def test_valid_content_returns_none(self):
        """Valid requirements content with headings returns None."""
        content = "### Requirement 1: Some Feature\n\nDetails here.\n"
        assert validate_requirements_structure(content) is None

    def test_content_without_requirement_headings_returns_error(self):
        """Content without ### Requirement headings returns an error string."""
        content = "# Document Title\n\n## Section\n\nJust text, no requirements.\n"
        result = validate_requirements_structure(content)
        assert result is not None
        assert isinstance(result, str)
        assert "requirement" in result.lower() or "No requirement headings" in result

    def test_empty_string_returns_error(self):
        """Empty string returns an error since no requirement headings exist."""
        result = validate_requirements_structure("")
        assert result is not None
        assert isinstance(result, str)

    def test_heading_without_requirement_keyword_returns_error(self):
        """A ### heading that doesn't say 'Requirement' is not valid."""
        content = "### Some Other Heading\n\nBody text.\n"
        result = validate_requirements_structure(content)
        assert result is not None

    def test_multiple_requirements_is_valid(self):
        """Multiple requirement headings is valid structure."""
        content = (
            "### Requirement 1: First\n\n"
            "### Requirement 2: Second\n\n"
        )
        assert validate_requirements_structure(content) is None

# --- Strategies for Task Parsing Round-Trip ---

# Simple printable text without special characters that could interfere with markdown parsing
_task_safe_text = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "Zs"),
        whitelist_characters="-_.,!?'",
    ),
    min_size=1,
    max_size=40,
).map(lambda s: s.strip()).filter(lambda s: len(s) > 0)


@st.composite
def _task_entries_strategy(draw):
    """Generate a list of TaskEntry items organized into sections with valid hierarchy.

    Produces a structure of top-level tasks (optionally with sub-tasks) grouped under sections.
    """
    num_sections = draw(st.integers(min_value=1, max_value=3))
    tasks = []
    top_level_count = 0

    for _ in range(num_sections):
        section_name = draw(_task_safe_text)
        num_top_level = draw(st.integers(min_value=1, max_value=4))

        for _ in range(num_top_level):
            top_level_count += 1
            parent_id = str(top_level_count)
            completed = draw(st.booleans())
            description = draw(_task_safe_text)

            tasks.append(TaskEntry(
                identifier=parent_id,
                description=description,
                completed=completed,
                parent_id=None,
                section=section_name,
            ))

            # Optionally add sub-tasks
            num_sub_tasks = draw(st.integers(min_value=0, max_value=3))
            for sub_idx in range(1, num_sub_tasks + 1):
                sub_completed = draw(st.booleans())
                sub_description = draw(_task_safe_text)
                tasks.append(TaskEntry(
                    identifier=f"{parent_id}.{sub_idx}",
                    description=sub_description,
                    completed=sub_completed,
                    parent_id=parent_id,
                    section=section_name,
                ))

    return tasks


def _serialize_tasks_to_markdown(tasks: list[TaskEntry]) -> str:
    """Serialize a list of TaskEntry items into tasks.md markdown format."""
    lines = []
    current_section = None

    for task in tasks:
        # Add section heading when section changes
        if task.section != current_section:
            if current_section is not None:
                lines.append("")
            lines.append(f"## {task.section}")
            lines.append("")
            current_section = task.section

        checkbox = "[x]" if task.completed else "[ ]"
        if task.parent_id is None:
            # Top-level task
            lines.append(f"- {checkbox} {task.description}")
        else:
            # Sub-task (indented)
            lines.append(f"  - {checkbox} {task.description}")

    return "\n".join(lines) + "\n"


# Feature: mcp-gantt-tracker, Property 1: Task parsing round-trip
class TestTaskParsingRoundTrip:
    """Property-based tests for task parsing round-trip."""

    @given(tasks=_task_entries_strategy())
    @settings(max_examples=100)
    def test_task_parsing_round_trip(self, tasks: list[TaskEntry]):
        """
        **Validates: Requirements 1.1**

        For any valid list of TaskEntry items, serializing them to tasks.md
        markdown format and parsing back should preserve identifiers,
        descriptions, and completion states.
        """
        # Serialize to markdown
        markdown = _serialize_tasks_to_markdown(tasks)

        # Parse back
        parsed = parse_tasks(markdown)

        # Verify same number of tasks
        assert len(parsed) == len(tasks)

        # Verify round-trip preserves identifiers, descriptions, and completion states
        for original, roundtripped in zip(tasks, parsed):
            assert roundtripped.identifier == original.identifier
            assert roundtripped.description == original.description
            assert roundtripped.completed == original.completed
