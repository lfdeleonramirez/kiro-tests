"""Unit and property tests for the Status Calculator module."""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from hypothesis import given, settings, assume
from hypothesis import strategies as st

from spec_parser import TaskEntry
from status_calculator import calculate_status, ProjectStatus, SectionStatus


class TestCalculateStatusEmpty:
    """Test empty task list returns all-zero status."""

    def test_empty_list_returns_zero_status(self):
        result = calculate_status([])
        assert result.total == 0
        assert result.completed == 0
        assert result.remaining == 0
        assert result.percentage == 0
        assert result.sections == []


class TestCalculateStatusLeafCounting:
    """Test that only leaf tasks are counted (parent tasks with children excluded)."""

    def test_single_leaf_task_incomplete(self):
        tasks = [
            TaskEntry(identifier="1", description="Task A", completed=False, parent_id=None, section="Section 1"),
        ]
        result = calculate_status(tasks)
        assert result.total == 1
        assert result.completed == 0
        assert result.remaining == 1
        assert result.percentage == 0

    def test_single_leaf_task_completed(self):
        tasks = [
            TaskEntry(identifier="1", description="Task A", completed=True, parent_id=None, section="Section 1"),
        ]
        result = calculate_status(tasks)
        assert result.total == 1
        assert result.completed == 1
        assert result.remaining == 0
        assert result.percentage == 100

    def test_parent_with_children_not_counted(self):
        """Parent task '1' has children '1.1' and '1.2', so parent is not counted."""
        tasks = [
            TaskEntry(identifier="1", description="Parent", completed=False, parent_id=None, section="Section 1"),
            TaskEntry(identifier="1.1", description="Child A", completed=True, parent_id="1", section="Section 1"),
            TaskEntry(identifier="1.2", description="Child B", completed=False, parent_id="1", section="Section 1"),
        ]
        result = calculate_status(tasks)
        # Only leaf tasks (1.1, 1.2) are counted
        assert result.total == 2
        assert result.completed == 1
        assert result.remaining == 1
        assert result.percentage == 50

    def test_mixed_parents_and_leaves(self):
        """Mix of parent tasks with children and standalone leaf tasks."""
        tasks = [
            TaskEntry(identifier="1", description="Parent 1", completed=False, parent_id=None, section="Section 1"),
            TaskEntry(identifier="1.1", description="Child 1.1", completed=True, parent_id="1", section="Section 1"),
            TaskEntry(identifier="1.2", description="Child 1.2", completed=True, parent_id="1", section="Section 1"),
            TaskEntry(identifier="2", description="Standalone leaf", completed=False, parent_id=None, section="Section 2"),
        ]
        result = calculate_status(tasks)
        # Leaf tasks: 1.1, 1.2, 2 (task "1" is a parent)
        assert result.total == 3
        assert result.completed == 2
        assert result.remaining == 1
        assert result.percentage == 67  # round(2/3 * 100) = 67


class TestCalculateStatusPercentage:
    """Test percentage rounding behavior."""

    def test_percentage_rounding(self):
        """Test that Python's built-in round() is used correctly."""
        # 1 out of 3 = 33.33... rounds to 33
        tasks = [
            TaskEntry(identifier="1", description="A", completed=True, parent_id=None, section="S"),
            TaskEntry(identifier="2", description="B", completed=False, parent_id=None, section="S"),
            TaskEntry(identifier="3", description="C", completed=False, parent_id=None, section="S"),
        ]
        result = calculate_status(tasks)
        assert result.percentage == 33

    def test_percentage_all_completed(self):
        tasks = [
            TaskEntry(identifier="1", description="A", completed=True, parent_id=None, section="S"),
            TaskEntry(identifier="2", description="B", completed=True, parent_id=None, section="S"),
        ]
        result = calculate_status(tasks)
        assert result.percentage == 100

    def test_percentage_none_completed(self):
        tasks = [
            TaskEntry(identifier="1", description="A", completed=False, parent_id=None, section="S"),
            TaskEntry(identifier="2", description="B", completed=False, parent_id=None, section="S"),
        ]
        result = calculate_status(tasks)
        assert result.percentage == 0


class TestCalculateStatusSections:
    """Test per-section breakdown."""

    def test_single_section(self):
        tasks = [
            TaskEntry(identifier="1", description="A", completed=True, parent_id=None, section="Section 1"),
            TaskEntry(identifier="2", description="B", completed=False, parent_id=None, section="Section 1"),
        ]
        result = calculate_status(tasks)
        assert len(result.sections) == 1
        section = result.sections[0]
        assert section.section_name == "Section 1"
        assert section.total == 2
        assert section.completed == 1
        assert section.remaining == 1
        assert section.percentage == 50

    def test_multiple_sections(self):
        tasks = [
            TaskEntry(identifier="1", description="A", completed=True, parent_id=None, section="Section 1"),
            TaskEntry(identifier="2", description="B", completed=True, parent_id=None, section="Section 1"),
            TaskEntry(identifier="3", description="C", completed=False, parent_id=None, section="Section 2"),
        ]
        result = calculate_status(tasks)
        assert len(result.sections) == 2

        # Find sections by name
        s1 = next(s for s in result.sections if s.section_name == "Section 1")
        s2 = next(s for s in result.sections if s.section_name == "Section 2")

        assert s1.total == 2
        assert s1.completed == 2
        assert s1.percentage == 100

        assert s2.total == 1
        assert s2.completed == 0
        assert s2.percentage == 0

    def test_section_totals_sum_to_overall_total(self):
        """The sum of all per-section totals must equal the overall total."""
        tasks = [
            TaskEntry(identifier="1", description="Parent", completed=False, parent_id=None, section="Section 1"),
            TaskEntry(identifier="1.1", description="Child A", completed=True, parent_id="1", section="Section 1"),
            TaskEntry(identifier="1.2", description="Child B", completed=False, parent_id="1", section="Section 1"),
            TaskEntry(identifier="2", description="Standalone", completed=True, parent_id=None, section="Section 2"),
        ]
        result = calculate_status(tasks)
        section_total_sum = sum(s.total for s in result.sections)
        assert section_total_sum == result.total

    def test_section_invariants_hold(self):
        """Each section satisfies total = completed + remaining."""
        tasks = [
            TaskEntry(identifier="1", description="A", completed=True, parent_id=None, section="Alpha"),
            TaskEntry(identifier="2", description="B", completed=False, parent_id=None, section="Alpha"),
            TaskEntry(identifier="3", description="C", completed=True, parent_id=None, section="Beta"),
        ]
        result = calculate_status(tasks)
        for section in result.sections:
            assert section.total == section.completed + section.remaining



# Feature: mcp-gantt-tracker, Property 9: Leaf-only counting
# Validates: Requirements 3.3


@st.composite
def hierarchical_task_structures(draw):
    """Generate hierarchical task structures with parent-child relationships.

    Generates between 1 and 10 top-level tasks, each with 0-4 sub-tasks.
    This ensures we have a mix of leaf-only tasks and parent tasks with children.
    """
    section_names = draw(
        st.lists(
            st.text(
                alphabet=st.characters(whitelist_categories=("L", "N", "Zs"), min_codepoint=32, max_codepoint=126),
                min_size=1,
                max_size=20,
            ),
            min_size=1,
            max_size=3,
        )
    )

    num_top_level = draw(st.integers(min_value=1, max_value=10))
    tasks = []

    for i in range(1, num_top_level + 1):
        section = draw(st.sampled_from(section_names))
        completed = draw(st.booleans())
        parent_id = str(i)

        # Decide how many sub-tasks this parent has (0 means it's a leaf itself)
        num_subtasks = draw(st.integers(min_value=0, max_value=4))

        tasks.append(
            TaskEntry(
                identifier=parent_id,
                description=f"Task {i}",
                completed=completed,
                parent_id=None,
                section=section,
            )
        )

        for j in range(1, num_subtasks + 1):
            sub_completed = draw(st.booleans())
            sub_section = section  # Sub-tasks belong to same section as parent
            tasks.append(
                TaskEntry(
                    identifier=f"{parent_id}.{j}",
                    description=f"Sub-task {i}.{j}",
                    completed=sub_completed,
                    parent_id=parent_id,
                    section=sub_section,
                )
            )

    return tasks


class TestPropertyLeafOnlyCounting:
    """Property test: status calculation counts only leaf tasks."""

    @given(tasks=hierarchical_task_structures())
    @settings(max_examples=100)
    def test_leaf_only_counting(self, tasks: list[TaskEntry]):
        """For any hierarchical task structure, calculate_status counts only leaf tasks.

        **Validates: Requirements 3.3**

        A leaf task is one whose identifier is NOT referenced as a parent_id by any
        other task. Parent tasks that have sub-tasks SHALL NOT be counted separately.
        """
        # Manually calculate expected leaf count
        parent_ids = {task.parent_id for task in tasks if task.parent_id is not None}
        expected_leaf_tasks = [task for task in tasks if task.identifier not in parent_ids]
        expected_total = len(expected_leaf_tasks)
        expected_completed = sum(1 for task in expected_leaf_tasks if task.completed)

        # Run calculate_status
        result = calculate_status(tasks)

        # Verify total equals manually calculated leaf count
        assert result.total == expected_total, (
            f"Expected total={expected_total} (leaf tasks only), got {result.total}"
        )
        # Verify completed equals manually calculated leaf completed count
        assert result.completed == expected_completed, (
            f"Expected completed={expected_completed}, got {result.completed}"
        )
        # Verify remaining is total - completed
        assert result.remaining == expected_total - expected_completed


# Feature: mcp-gantt-tracker, Property 8: Status calculation invariants
# Validates: Requirements 3.1, 3.2, 3.4


@st.composite
def task_entries_with_hierarchy(draw):
    """Generate TaskEntry lists with varying identifiers, completion states,
    parent_ids, and sections. Includes cases with parent-child relationships
    to test leaf-only counting in the status calculation invariants.
    """
    section_names = draw(
        st.lists(
            st.sampled_from(["Section A", "Section B", "Section C", "Requirements", "Setup"]),
            min_size=1,
            max_size=4,
            unique=True,
        )
    )

    num_top_level = draw(st.integers(min_value=0, max_value=10))
    tasks = []

    for i in range(1, num_top_level + 1):
        section = draw(st.sampled_from(section_names))
        completed = draw(st.booleans())
        parent_id = str(i)

        # Decide whether this task has sub-tasks (making it a parent)
        num_subtasks = draw(st.integers(min_value=0, max_value=4))

        tasks.append(
            TaskEntry(
                identifier=parent_id,
                description=f"Task {i}",
                completed=completed,
                parent_id=None,
                section=section,
            )
        )

        for j in range(1, num_subtasks + 1):
            sub_completed = draw(st.booleans())
            tasks.append(
                TaskEntry(
                    identifier=f"{parent_id}.{j}",
                    description=f"Sub-task {i}.{j}",
                    completed=sub_completed,
                    parent_id=parent_id,
                    section=section,
                )
            )

    return tasks


class TestPropertyStatusCalculationInvariants:
    """Property-based tests for status calculation invariants.

    **Validates: Requirements 3.1, 3.2, 3.4**

    For any list of TaskEntry items:
    1. total = completed + remaining
    2. percentage = round(completed / total * 100) when total > 0, else 0
    3. Sum of all per-section totals equals the overall total
    4. Each per-section status independently satisfies total = completed + remaining
       and has valid percentage
    """

    @given(tasks=task_entries_with_hierarchy())
    @settings(max_examples=100)
    def test_status_calculation_invariants(self, tasks: list[TaskEntry]):
        """For any list of TaskEntry items, all status calculation invariants hold.

        **Validates: Requirements 3.1, 3.2, 3.4**
        """
        result = calculate_status(tasks)

        # Invariant 1: total = completed + remaining
        assert result.total == result.completed + result.remaining, (
            f"Overall: total({result.total}) != completed({result.completed}) + remaining({result.remaining})"
        )

        # Invariant 2: percentage = round(completed / total * 100) when total > 0, else 0
        if result.total > 0:
            expected_pct = round(result.completed / result.total * 100)
            assert result.percentage == expected_pct, (
                f"Overall: percentage({result.percentage}) != expected({expected_pct}) "
                f"for completed={result.completed}, total={result.total}"
            )
        else:
            assert result.percentage == 0, (
                f"Overall: percentage should be 0 when total is 0, got {result.percentage}"
            )

        # Invariant 3: Sum of per-section totals equals the overall total
        section_total_sum = sum(s.total for s in result.sections)
        assert section_total_sum == result.total, (
            f"Sum of section totals({section_total_sum}) != overall total({result.total})"
        )

        # Invariant 4: Each per-section status independently satisfies invariants
        for section in result.sections:
            # total = completed + remaining
            assert section.total == section.completed + section.remaining, (
                f"Section '{section.section_name}': total({section.total}) != "
                f"completed({section.completed}) + remaining({section.remaining})"
            )
            # valid percentage
            if section.total > 0:
                expected_section_pct = round(section.completed / section.total * 100)
                assert section.percentage == expected_section_pct, (
                    f"Section '{section.section_name}': percentage({section.percentage}) != "
                    f"expected({expected_section_pct}) for completed={section.completed}, "
                    f"total={section.total}"
                )
            else:
                assert section.percentage == 0, (
                    f"Section '{section.section_name}': percentage should be 0 when total is 0, "
                    f"got {section.percentage}"
                )
