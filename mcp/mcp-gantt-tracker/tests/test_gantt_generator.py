"""Unit and property tests for the Gantt Generator module."""

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from gantt_generator import generate_gantt_chart, escape_mermaid_chars
from spec_parser import TaskEntry


# --- Hypothesis strategies for property tests ---

# Strategy for generating section names (non-empty, no newlines)
_section_names_st = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "P", "Z"),
        blacklist_characters="\n\r",
    ),
    min_size=1,
    max_size=30,
).map(str.strip).filter(lambda s: len(s) > 0)


def _task_entry_st(section: str):
    """Strategy for generating a TaskEntry within a given section."""
    return st.builds(
        TaskEntry,
        identifier=st.text(
            alphabet=st.characters(whitelist_categories=("N",), whitelist_characters="."),
            min_size=1,
            max_size=5,
        ).filter(lambda s: len(s) > 0 and s[0].isdigit()),
        description=st.text(
            alphabet=st.characters(
                whitelist_categories=("L", "N", "Z"),
                blacklist_characters="\n\r;:",
            ),
            min_size=1,
            max_size=40,
        ).map(str.strip).filter(lambda s: len(s) > 0),
        completed=st.booleans(),
        parent_id=st.none(),
        section=st.just(section),
    )


@st.composite
def _multi_section_task_list(draw):
    """Generate a list of TaskEntry items spanning multiple sections (at least 2)."""
    num_sections = draw(st.integers(min_value=2, max_value=5))
    sections = draw(
        st.lists(_section_names_st, min_size=num_sections, max_size=num_sections, unique=True)
    )

    tasks = []
    for section in sections:
        num_tasks = draw(st.integers(min_value=1, max_value=5))
        for _ in range(num_tasks):
            task = draw(_task_entry_st(section))
            tasks.append(task)

    return tasks


class TestGenerateGanttChartEmpty:
    """Tests for empty task list handling."""

    def test_empty_task_list_returns_plain_text_message(self):
        """Empty task list returns 'No tasks found to visualize'."""
        result = generate_gantt_chart([], feature_name="my-feature")
        assert result == "No tasks found to visualize"


class TestGenerateGanttChartSingleTask:
    """Tests for single task Mermaid generation."""

    def test_single_task_generates_valid_mermaid_structure(self):
        """Single task generates valid Mermaid with gantt, title, dateFormat, section, task line."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="Implement feature",
                completed=False,
                parent_id=None,
                section="Setup",
            )
        ]
        result = generate_gantt_chart(tasks, feature_name="my-feature", start_date="2024-01-01")

        lines = result.splitlines()
        assert lines[0] == "gantt"
        assert lines[1] == "    title my-feature"
        assert lines[2] == "    dateFormat YYYY-MM-DD"
        # Blank line separator
        assert lines[3] == ""
        # Section heading
        assert lines[4] == "    section Setup"
        # Task line with active status and start_date
        assert lines[5] == "    Implement feature :active, task1, 2024-01-01, 1d"


class TestGenerateGanttChartMultipleTasks:
    """Tests for multiple tasks in one section."""

    def test_multiple_tasks_generate_sequential_task_ids(self):
        """Multiple tasks in one section generate sequential task IDs."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="Task A",
                completed=True,
                parent_id=None,
                section="Phase 1",
            ),
            TaskEntry(
                identifier="2",
                description="Task B",
                completed=False,
                parent_id=None,
                section="Phase 1",
            ),
            TaskEntry(
                identifier="3",
                description="Task C",
                completed=False,
                parent_id=None,
                section="Phase 1",
            ),
        ]
        result = generate_gantt_chart(tasks, feature_name="project", start_date="2024-03-01")

        assert "task1, 2024-03-01, 1d" in result
        assert "task2, after task1, 1d" in result
        assert "task3, after task2, 1d" in result


class TestEscapeMermaidChars:
    """Tests for Mermaid reserved character escaping."""

    def test_colon_is_removed_from_task_name(self):
        """Task with colon in name has it removed in output."""
        result = escape_mermaid_chars("Setup: Initialize project")
        assert ":" not in result
        assert result == "Setup Initialize project"

    def test_semicolon_is_removed_from_task_name(self):
        """Task with semicolon in name has it removed in output."""
        result = escape_mermaid_chars("Build app; deploy it")
        assert ";" not in result
        assert result == "Build app deploy it"

    def test_colons_removed_in_generated_chart(self):
        """Colon in task description is removed in generated Mermaid output."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="Step: one",
                completed=False,
                parent_id=None,
                section="Work",
            )
        ]
        result = generate_gantt_chart(tasks, feature_name="test")
        assert "Step one" in result
        assert "Step: one" not in result

    def test_semicolons_removed_in_generated_chart(self):
        """Semicolon in task description is removed in generated Mermaid output."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="Build; deploy",
                completed=False,
                parent_id=None,
                section="Work",
            )
        ]
        result = generate_gantt_chart(tasks, feature_name="test")
        assert "Build deploy" in result
        assert "Build; deploy" not in result


class TestCompletionStatusMarkers:
    """Tests for done/active status markers."""

    def test_completed_task_has_done_status(self):
        """Completed tasks have 'done' status marker."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="Finished task",
                completed=True,
                parent_id=None,
                section="Done section",
            )
        ]
        result = generate_gantt_chart(tasks, feature_name="proj")
        assert ":done, task1" in result

    def test_incomplete_task_has_active_status(self):
        """Incomplete tasks have 'active' status marker."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="Pending task",
                completed=False,
                parent_id=None,
                section="Active section",
            )
        ]
        result = generate_gantt_chart(tasks, feature_name="proj")
        assert ":active, task1" in result

    def test_mixed_completion_statuses(self):
        """Mixed list correctly assigns done and active statuses."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="First",
                completed=True,
                parent_id=None,
                section="Mix",
            ),
            TaskEntry(
                identifier="2",
                description="Second",
                completed=False,
                parent_id=None,
                section="Mix",
            ),
        ]
        result = generate_gantt_chart(tasks, feature_name="proj")
        assert ":done, task1" in result
        assert ":active, task2" in result


class TestSectionGrouping:
    """Tests for multiple sections producing multiple section headings."""

    def test_multiple_sections_produce_multiple_headings(self):
        """Multiple sections produce multiple `section` headings."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="Task in A",
                completed=False,
                parent_id=None,
                section="Section A",
            ),
            TaskEntry(
                identifier="2",
                description="Task in B",
                completed=True,
                parent_id=None,
                section="Section B",
            ),
        ]
        result = generate_gantt_chart(tasks, feature_name="multi")

        assert "    section Section A" in result
        assert "    section Section B" in result


class TestFeatureNameInTitle:
    """Tests for feature name appearing in the title line."""

    def test_feature_name_appears_in_title(self):
        """Feature name appears in title line."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="A task",
                completed=False,
                parent_id=None,
                section="S",
            )
        ]
        result = generate_gantt_chart(tasks, feature_name="awesome-feature")
        assert "    title awesome-feature" in result


class TestTaskSequencing:
    """Tests for start_date and 'after' syntax in task sequencing."""

    def test_first_task_starts_at_start_date(self):
        """First task starts at start_date."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="First",
                completed=False,
                parent_id=None,
                section="S",
            ),
            TaskEntry(
                identifier="2",
                description="Second",
                completed=False,
                parent_id=None,
                section="S",
            ),
        ]
        result = generate_gantt_chart(tasks, feature_name="seq", start_date="2024-06-15")

        lines = result.splitlines()
        # Find the line that defines task1 (contains ", task1,")
        task_lines = [l for l in lines if ", task1," in l]
        assert len(task_lines) == 1
        assert "2024-06-15" in task_lines[0]
        assert "after" not in task_lines[0]

    def test_subsequent_tasks_use_after_syntax(self):
        """Subsequent tasks use 'after' syntax referencing previous task."""
        tasks = [
            TaskEntry(
                identifier="1",
                description="First",
                completed=False,
                parent_id=None,
                section="S",
            ),
            TaskEntry(
                identifier="2",
                description="Second",
                completed=False,
                parent_id=None,
                section="S",
            ),
            TaskEntry(
                identifier="3",
                description="Third",
                completed=False,
                parent_id=None,
                section="S",
            ),
        ]
        result = generate_gantt_chart(tasks, feature_name="seq", start_date="2024-01-01")

        lines = result.splitlines()
        task2_lines = [l for l in lines if ", task2," in l]
        task3_lines = [l for l in lines if ", task3," in l]

        assert len(task2_lines) == 1
        assert "after task1" in task2_lines[0]
        assert len(task3_lines) == 1
        assert "after task2" in task3_lines[0]



# --- Property Test Strategies ---

# Safe text for task descriptions: alphanumeric + spaces, avoiding semicolons and colons
# to simplify order verification in the output
_safe_task_text = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "Zs"),
        whitelist_characters=("-", "_", ".", "(", ")", "/"),
    ),
    min_size=1,
    max_size=50,
).map(lambda s: s.strip()).filter(lambda s: len(s) > 0)

# Simple alphanumeric feature names
_feature_name_strategy = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N")),
    min_size=1,
    max_size=30,
).map(lambda s: s.strip()).filter(lambda s: len(s) > 0)

# Section names: simple alphanumeric text
_section_name_strategy = st.text(
    alphabet=st.characters(whitelist_categories=("L", "N", "Zs")),
    min_size=1,
    max_size=30,
).map(lambda s: s.strip()).filter(lambda s: len(s) > 0)


@st.composite
def _task_list_strategy(draw):
    """Generate a non-empty list of TaskEntry items with consistent sections."""
    # Generate 1-3 section names
    num_sections = draw(st.integers(min_value=1, max_value=3))
    sections = [draw(_section_name_strategy) for _ in range(num_sections)]

    # Generate 1-20 tasks using those sections
    num_tasks = draw(st.integers(min_value=1, max_value=20))
    tasks = []
    for i in range(num_tasks):
        section = draw(st.sampled_from(sections))
        description = draw(_safe_task_text)
        completed = draw(st.booleans())
        task = TaskEntry(
            identifier=f"{i + 1}.1",
            description=description,
            completed=completed,
            parent_id=None,
            section=section,
        )
        tasks.append(task)

    return tasks


# --- Property Tests ---

# Feature: mcp-gantt-tracker, Property 4: Gantt chart structural validity and task order preservation
@given(
    tasks=_task_list_strategy(),
    feature_name=_feature_name_strategy,
)
@settings(max_examples=100)
def test_gantt_chart_structural_validity_and_task_order(tasks, feature_name):
    """Property 4: Gantt chart structural validity and task order preservation.

    For any non-empty list of TaskEntry items and any valid feature name:
    1. The generated Mermaid output begins with the `gantt` keyword
    2. Includes a `title` matching the feature name
    3. Includes a `dateFormat` declaration
    4. Contains at least one `section` heading
    5. Extracting task names from the output in order yields the same task names
       in the same order as the input list (after applying escape_mermaid_chars)

    **Validates: Requirements 2.1, 2.2, 2.6, 6.1, 6.2, 6.3, 6.5**
    """
    output = generate_gantt_chart(tasks, feature_name)
    lines = output.splitlines()

    # 1. Output begins with the `gantt` keyword
    assert lines[0].strip() == "gantt", (
        f"Expected output to begin with 'gantt', got: {lines[0]!r}"
    )

    # 2. Includes a `title` matching the feature name
    title_lines = [line for line in lines if line.strip().startswith("title ")]
    assert len(title_lines) >= 1, "Expected at least one 'title' line in output"
    title_value = title_lines[0].strip().removeprefix("title ").strip()
    assert title_value == feature_name, (
        f"Expected title '{feature_name}', got '{title_value}'"
    )

    # 3. Includes a `dateFormat` declaration
    date_format_lines = [line for line in lines if "dateFormat" in line]
    assert len(date_format_lines) >= 1, "Expected a 'dateFormat' declaration in output"

    # 4. Contains at least one `section` heading
    section_lines = [line for line in lines if line.strip().startswith("section ")]
    assert len(section_lines) >= 1, "Expected at least one 'section' heading in output"

    # 5. Extracting task names in order yields same order as input
    # Task lines follow the pattern: "    <task_name> :<status>, <id>, ..."
    task_name_pattern = re.compile(
        r"^\s+(.+?)\s*:(done|active),\s*task\d+,"
    )
    extracted_names = []
    for line in lines:
        match = task_name_pattern.match(line)
        if match:
            extracted_names.append(match.group(1).strip())

    # Strip trailing/leading whitespace for comparison since Mermaid rendering
    # treats trailing spaces as insignificant
    expected_names = [escape_mermaid_chars(t.description).strip() for t in tasks]

    assert extracted_names == expected_names, (
        f"Task order mismatch.\n"
        f"Expected: {expected_names}\n"
        f"Got:      {extracted_names}"
    )


# Feature: mcp-gantt-tracker, Property 7: Reserved character escaping
# Strategy for generating task descriptions that include reserved characters (semicolons/colons)
_reserved_chars_st = st.sampled_from([";", ":"])
_description_with_reserved_st = st.text(
    alphabet=st.characters(min_codepoint=32, max_codepoint=126, exclude_characters="\n\r"),
    min_size=1,
    max_size=30,
).flatmap(
    lambda base: _reserved_chars_st.flatmap(
        lambda rc: st.just(base[: len(base) // 2] + rc + base[len(base) // 2:])
    )
)


class TestReservedCharacterEscapingProperty:
    """Property test for reserved character escaping in generated Mermaid output."""

    # Feature: mcp-gantt-tracker, Property 7: Reserved character escaping
    @given(
        descriptions=st.lists(
            _description_with_reserved_st,
            min_size=1,
            max_size=10,
        ),
        completed_flags=st.lists(st.booleans(), min_size=1, max_size=10),
    )
    @settings(max_examples=100)
    def test_reserved_characters_not_in_task_name_positions(self, descriptions, completed_flags):
        """Property 7: For any TaskEntry whose description contains Mermaid-reserved
        characters (semicolons or colons), the generated Mermaid output does not
        contain unescaped reserved characters within task name positions.

        **Validates: Requirements 6.4**
        """
        # Ensure same length lists
        min_len = min(len(descriptions), len(completed_flags))
        descriptions = descriptions[:min_len]
        completed_flags = completed_flags[:min_len]

        # Build task list with descriptions containing reserved chars
        tasks = [
            TaskEntry(
                identifier=str(i + 1),
                description=descriptions[i],
                completed=completed_flags[i],
                parent_id=None,
                section="Test Section",
            )
            for i in range(min_len)
        ]

        output = generate_gantt_chart(tasks, feature_name="test-feature")

        # Parse task lines: they follow the pattern `    {task_name} :{status}, ...`
        # Extract the part before the first ` :` to get the task name
        task_line_pattern = re.compile(r"^    (.+?) :(done|active),")
        for line in output.splitlines():
            match = task_line_pattern.match(line)
            if match:
                task_name = match.group(1)
                assert ";" not in task_name, (
                    f"Task name contains unescaped semicolon: '{task_name}'"
                )
                assert ":" not in task_name, (
                    f"Task name contains unescaped colon: '{task_name}'"
                )



# Feature: mcp-gantt-tracker, Property 6: Section grouping
@given(tasks=_multi_section_task_list())
@settings(max_examples=100)
def test_property_section_grouping(tasks: list[TaskEntry]):
    """
    Property 6: Section grouping

    For any list of TaskEntry items belonging to multiple sections, the generated
    Mermaid output contains a `section` heading for each unique section name, and
    tasks appear under their corresponding section heading.

    **Validates: Requirements 2.4**
    """
    feature_name = "Test Feature"
    output = generate_gantt_chart(tasks, feature_name)

    # Extract all section lines from the output
    section_lines = re.findall(r"^\s*section\s+(.+)$", output, re.MULTILINE)

    # Get unique section names from input (preserving order of first appearance)
    unique_sections = list(dict.fromkeys(task.section for task in tasks))

    # Each unique section name should appear as a section heading
    for section_name in unique_sections:
        assert section_name in section_lines, (
            f"Section '{section_name}' not found in output section lines. "
            f"Found sections: {section_lines}"
        )

    # The number of section lines should match the number of unique sections
    assert len(section_lines) == len(unique_sections), (
        f"Expected {len(unique_sections)} section lines but found {len(section_lines)}. "
        f"Expected sections: {unique_sections}, Found: {section_lines}"
    )


# Feature: mcp-gantt-tracker, Property 5: Completion status mapping
class TestCompletionStatusMappingProperty:
    """Property test verifying that completion states map correctly to Mermaid status markers.

    **Validates: Requirements 2.3**
    """

    @given(
        tasks=st.lists(
            st.builds(
                TaskEntry,
                identifier=st.from_regex(r"[1-9][0-9]{0,2}(\.[1-9][0-9]{0,1})?", fullmatch=True),
                description=st.text(
                    alphabet=st.characters(
                        whitelist_categories=("L", "N", "Zs"),
                        min_codepoint=32,
                        max_codepoint=126,
                    ),
                    min_size=1,
                    max_size=30,
                ).map(str.strip).filter(lambda s: len(s) > 0 and ";" not in s and ":" not in s),
                completed=st.booleans(),
                parent_id=st.none(),
                section=st.text(
                    alphabet=st.characters(
                        whitelist_categories=("L", "N", "Zs"),
                        min_codepoint=32,
                        max_codepoint=126,
                    ),
                    min_size=1,
                    max_size=20,
                ).map(str.strip).filter(lambda s: len(s) > 0),
            ),
            min_size=1,
            max_size=20,
        ),
        feature_name=st.text(
            alphabet=st.characters(whitelist_categories=("L", "N"), min_codepoint=65, max_codepoint=122),
            min_size=1,
            max_size=15,
        ),
    )
    @settings(max_examples=100)
    def test_completion_status_mapping(self, tasks: list[TaskEntry], feature_name: str):
        """For any list of TaskEntry items with mixed completion states, the generated
        Mermaid output annotates each completed task with 'done' status and each
        incomplete task with 'active' status.

        **Validates: Requirements 2.3**
        """
        output = generate_gantt_chart(tasks, feature_name)

        # Parse task lines from the output
        # Task lines follow the pattern: `    {name} :{status}, {id}, ...`
        task_line_pattern = re.compile(r"^\s+.+\s+:(done|active),\s+task\d+,")

        task_lines = [line for line in output.splitlines() if task_line_pattern.match(line)]

        # We should have exactly as many task lines as input tasks
        assert len(task_lines) == len(tasks), (
            f"Expected {len(tasks)} task lines but found {len(task_lines)}"
        )

        # Verify each task line has the correct status marker
        for i, (task, line) in enumerate(zip(tasks, task_lines)):
            expected_status = "done" if task.completed else "active"
            match = task_line_pattern.match(line)
            assert match is not None, f"Task line {i} did not match expected pattern: {line}"
            actual_status = match.group(1)
            assert actual_status == expected_status, (
                f"Task {i} (completed={task.completed}): "
                f"expected status '{expected_status}' but got '{actual_status}'"
            )
