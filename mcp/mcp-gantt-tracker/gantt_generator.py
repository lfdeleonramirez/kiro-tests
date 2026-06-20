"""Gantt Generator module for producing Mermaid Gantt chart visualizations.

Pure functions that transform task data into Mermaid diagram syntax.
"""

from spec_parser import TaskEntry


def generate_gantt_chart(
    tasks: list[TaskEntry],
    feature_name: str,
    start_date: str = "2024-01-01",
) -> str:
    """Generate Mermaid gantt diagram from task entries.

    Returns valid Mermaid gantt syntax string.
    Handles reserved character escaping.
    Groups tasks by section.
    Returns plain-text message when task list is empty.
    """
    if not tasks:
        return "No tasks found to visualize"

    lines: list[str] = []
    lines.append("gantt")
    lines.append(f"    title {feature_name}")
    lines.append("    dateFormat YYYY-MM-DD")
    lines.append("")

    current_section: str | None = None
    task_counter = 0

    for task in tasks:
        # Emit section heading when section changes
        if task.section != current_section:
            current_section = task.section
            lines.append(f"    section {current_section}")

        task_counter += 1
        task_id = f"task{task_counter}"
        escaped_name = escape_mermaid_chars(task.description)
        status = "done" if task.completed else "active"

        if task_counter == 1:
            # First task starts at start_date
            lines.append(f"    {escaped_name} :{status}, {task_id}, {start_date}, 1d")
        else:
            # Subsequent tasks start after the previous one
            prev_task_id = f"task{task_counter - 1}"
            lines.append(f"    {escaped_name} :{status}, {task_id}, after {prev_task_id}, 1d")

    return "\n".join(lines)


def escape_mermaid_chars(text: str) -> str:
    """Remove or escape semicolons and colons from task names."""
    return text.replace(";", "").replace(":", "")
