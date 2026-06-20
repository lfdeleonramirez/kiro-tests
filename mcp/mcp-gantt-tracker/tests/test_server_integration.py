"""Integration tests for the MCP server tool registration and invocation."""

import os

import pytest
import mcp.types as types

from server import handle_list_tools, handle_call_tool


@pytest.mark.asyncio
async def test_list_tools_returns_three_tools():
    """Test that handle_list_tools returns exactly 3 tools with correct names."""
    tools = await handle_list_tools()

    assert len(tools) == 3
    tool_names = [tool.name for tool in tools]
    assert "get_gantt_chart" in tool_names
    assert "get_project_status" in tool_names
    assert "list_specs" in tool_names


@pytest.mark.asyncio
async def test_get_gantt_chart_success(tmp_path):
    """Test get_gantt_chart end-to-end with a temp spec directory containing tasks."""
    tasks_content = """# Tasks

## Task 1: Setup

- [x] 1.1 Initialize project
- [ ] 1.2 Configure linting

## Task 2: Implementation

- [x] 2.1 Build core module
- [ ] 2.2 Add error handling
"""
    tasks_file = tmp_path / "tasks.md"
    tasks_file.write_text(tasks_content, encoding="utf-8")

    result = await handle_call_tool("get_gantt_chart", {"spec_dir_path": str(tmp_path)})

    # Result should be a list of TextContent on success
    assert isinstance(result, list)
    assert len(result) == 1
    text = result[0].text
    assert "gantt" in text
    assert "dateFormat" in text
    assert "section" in text


@pytest.mark.asyncio
async def test_get_project_status_success(tmp_path):
    """Test get_project_status end-to-end with a temp spec directory."""
    tasks_content = """# Tasks

## Task 1: Setup

- [x] 1.1 Initialize project
- [x] 1.2 Configure linting

## Task 2: Implementation

- [x] 2.1 Build core module
- [ ] 2.2 Add error handling
"""
    tasks_file = tmp_path / "tasks.md"
    tasks_file.write_text(tasks_content, encoding="utf-8")

    result = await handle_call_tool(
        "get_project_status", {"spec_dir_path": str(tmp_path)}
    )

    assert isinstance(result, list)
    assert len(result) == 1
    text = result[0].text
    assert "Project Status" in text
    assert "Total tasks:" in text
    assert "Completed:" in text
    assert "Remaining:" in text
    assert "Progress:" in text


@pytest.mark.asyncio
async def test_list_specs_success(tmp_path):
    """Test list_specs end-to-end with a temp project structure."""
    # Create .kiro/specs/my-feature/tasks.md
    spec_dir = tmp_path / ".kiro" / "specs" / "my-feature"
    spec_dir.mkdir(parents=True)
    (spec_dir / "tasks.md").write_text("- [ ] 1.1 A task\n", encoding="utf-8")
    (spec_dir / "requirements.md").write_text("# Requirements\n", encoding="utf-8")

    result = await handle_call_tool(
        "list_specs", {"project_root_path": str(tmp_path)}
    )

    assert isinstance(result, list)
    assert len(result) == 1
    text = result[0].text
    assert "my-feature" in text


@pytest.mark.asyncio
async def test_get_gantt_chart_missing_param():
    """Test get_gantt_chart with empty args returns error for missing parameter."""
    result = await handle_call_tool("get_gantt_chart", {})

    assert isinstance(result, types.CallToolResult)
    assert result.isError is True
    error_text = result.content[0].text
    assert "Missing required parameter" in error_text
    assert "spec_dir_path" in error_text


@pytest.mark.asyncio
async def test_get_gantt_chart_invalid_path():
    """Test get_gantt_chart with a nonexistent path returns error."""
    result = await handle_call_tool(
        "get_gantt_chart", {"spec_dir_path": "/nonexistent/path/to/spec"}
    )

    assert isinstance(result, types.CallToolResult)
    assert result.isError is True
    error_text = result.content[0].text
    assert "Invalid path" in error_text


@pytest.mark.asyncio
async def test_get_gantt_chart_no_tasks_md(tmp_path):
    """Test get_gantt_chart with valid dir but no tasks.md returns error."""
    result = await handle_call_tool(
        "get_gantt_chart", {"spec_dir_path": str(tmp_path)}
    )

    assert isinstance(result, types.CallToolResult)
    assert result.isError is True
    error_text = result.content[0].text
    assert "No tasks.md file found" in error_text


@pytest.mark.asyncio
async def test_get_project_status_missing_param():
    """Test get_project_status with empty args returns error for missing parameter."""
    result = await handle_call_tool("get_project_status", {})

    # get_project_status returns list[TextContent] with isError attribute on the content
    assert isinstance(result, list)
    assert len(result) == 1
    text = result[0].text
    assert "Missing required parameter" in text
    assert "spec_dir_path" in text


@pytest.mark.asyncio
async def test_list_specs_invalid_path():
    """Test list_specs with a nonexistent path returns error."""
    result = await handle_call_tool(
        "list_specs", {"project_root_path": "/nonexistent/path/to/project"}
    )

    assert isinstance(result, types.CallToolResult)
    assert result.isError is True
    error_text = result.content[0].text
    assert "Path does not exist" in error_text


@pytest.mark.asyncio
async def test_list_specs_no_kiro_specs(tmp_path):
    """Test list_specs with valid dir but no .kiro/specs/ returns error."""
    result = await handle_call_tool(
        "list_specs", {"project_root_path": str(tmp_path)}
    )

    assert isinstance(result, types.CallToolResult)
    assert result.isError is True
    error_text = result.content[0].text
    assert "No specs directory found" in error_text
