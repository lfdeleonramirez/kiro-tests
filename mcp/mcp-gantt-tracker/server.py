"""MCP Gantt Tracker Server.

A Model Context Protocol server that provides Gantt chart visualization
and progress tracking for Kiro spec-driven projects.

Exposes three tools:
- get_gantt_chart: Generate a Mermaid Gantt chart from a spec directory
- get_project_status: Get project progress summary from a spec directory
- list_specs: Discover all spec directories in a project
"""

import asyncio
import os

from mcp.server import NotificationOptions, Server
from mcp.server.models import InitializationOptions
from mcp.server.stdio import stdio_server
import mcp.types as types

from spec_parser import parse_tasks, validate_tasks_structure
from gantt_generator import generate_gantt_chart
from status_calculator import calculate_status
from spec_discovery import validate_project_path, discover_specs

server = Server("mcp-gantt-tracker")


@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """Return tool definitions for all available tools."""
    return [
        types.Tool(
            name="get_gantt_chart",
            description="Generate a Mermaid Gantt chart from a Kiro spec directory. "
            "Reads the tasks.md file and produces a visual Gantt chart showing task progress.",
            inputSchema={
                "type": "object",
                "properties": {
                    "spec_dir_path": {
                        "type": "string",
                        "description": "Path to a .kiro/specs/{feature}/ directory",
                    }
                },
                "required": ["spec_dir_path"],
            },
        ),
        types.Tool(
            name="get_project_status",
            description="Get project progress summary from a Kiro spec directory. "
            "Returns total, completed, remaining task counts and completion percentage.",
            inputSchema={
                "type": "object",
                "properties": {
                    "spec_dir_path": {
                        "type": "string",
                        "description": "Path to a .kiro/specs/{feature}/ directory",
                    }
                },
                "required": ["spec_dir_path"],
            },
        ),
        types.Tool(
            name="list_specs",
            description="Discover all spec directories in a project. "
            "Scans the .kiro/specs/ directory and returns available features.",
            inputSchema={
                "type": "object",
                "properties": {
                    "project_root_path": {
                        "type": "string",
                        "description": "Path to the project root directory",
                    }
                },
                "required": ["project_root_path"],
            },
        ),
    ]


@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent] | types.CallToolResult:
    """Route tool calls to appropriate handlers."""
    if arguments is None:
        arguments = {}

    if name == "get_gantt_chart":
        spec_dir_path = arguments.get("spec_dir_path")
        if not spec_dir_path:
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        type="text",
                        text="Missing required parameter: spec_dir_path. Expected: a valid path to a .kiro/specs/{feature}/ directory.",
                    )
                ],
                isError=True,
            )

        if not os.path.isdir(spec_dir_path):
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        type="text",
                        text=f"Invalid path: {spec_dir_path}. Expected a valid directory path.",
                    )
                ],
                isError=True,
            )

        tasks_file = os.path.join(spec_dir_path, "tasks.md")
        if not os.path.isfile(tasks_file):
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        type="text",
                        text=f"No tasks.md file found in {spec_dir_path}",
                    )
                ],
                isError=True,
            )

        with open(tasks_file, "r", encoding="utf-8") as f:
            content = f.read()

        validation_error = validate_tasks_structure(content)
        if validation_error:
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        type="text",
                        text=validation_error,
                    )
                ],
                isError=True,
            )

        tasks = parse_tasks(content)
        feature_name = os.path.basename(spec_dir_path)
        gantt_output = generate_gantt_chart(tasks, feature_name)

        return [
            types.TextContent(
                type="text",
                text=gantt_output,
            )
        ]

    elif name == "get_project_status":
        spec_dir_path = arguments.get("spec_dir_path")
        if not spec_dir_path:
            return [
                types.TextContent(
                    type="text",
                    text="Missing required parameter: spec_dir_path. Expected: a valid path to a .kiro/specs/{feature}/ directory.",
                    isError=True,
                )
            ]

        if not os.path.isdir(spec_dir_path):
            return [
                types.TextContent(
                    type="text",
                    text=f"Invalid path: {spec_dir_path}. Expected a valid directory path.",
                    isError=True,
                )
            ]

        tasks_file = os.path.join(spec_dir_path, "tasks.md")
        if not os.path.isfile(tasks_file):
            return [
                types.TextContent(
                    type="text",
                    text=f"No tasks.md file found in {spec_dir_path}",
                    isError=True,
                )
            ]

        with open(tasks_file, "r", encoding="utf-8") as f:
            content = f.read()

        tasks = parse_tasks(content)
        status = calculate_status(tasks)
        feature_name = os.path.basename(spec_dir_path)

        # Format per-section breakdown
        section_lines = []
        for section in status.sections:
            section_lines.append(
                f"  {section.section_name}: {section.completed}/{section.total} ({section.percentage}%)"
            )

        output = (
            f"Project Status: {feature_name}\n"
            f"Total tasks: {status.total}\n"
            f"Completed: {status.completed}\n"
            f"Remaining: {status.remaining}\n"
            f"Progress: {status.percentage}%\n"
            f"\n"
            f"Per-section breakdown:\n"
            + "\n".join(section_lines)
        )

        return [
            types.TextContent(
                type="text",
                text=output,
            )
        ]

    elif name == "list_specs":
        project_root_path = arguments.get("project_root_path")
        if not project_root_path:
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        type="text",
                        text="Missing required parameter: project_root_path. Expected: a valid path to the project root directory.",
                    )
                ],
                isError=True,
            )

        # Validate the project path
        path_error = validate_project_path(project_root_path)
        if path_error:
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        type="text",
                        text=path_error,
                    )
                ],
                isError=True,
            )

        # Discover specs
        result = discover_specs(project_root_path)
        if isinstance(result, str):
            # Error string returned
            return types.CallToolResult(
                content=[
                    types.TextContent(
                        type="text",
                        text=result,
                    )
                ],
                isError=True,
            )

        # Format the list of specs
        if not result:
            return [
                types.TextContent(
                    type="text",
                    text=f"No specs found in {project_root_path}/.kiro/specs/",
                )
            ]

        lines = [f"Discovered specs in {project_root_path}:\n"]
        for spec in result:
            files = []
            if spec.has_requirements:
                files.append("requirements.md")
            if spec.has_tasks:
                files.append("tasks.md")
            files_str = ", ".join(files) if files else "no files"
            lines.append(f"- {spec.feature_name}")
            lines.append(f"  Files: {files_str}")

        return [
            types.TextContent(
                type="text",
                text="\n".join(lines),
            )
        ]

    else:
        return [
            types.TextContent(
                type="text",
                text=f"Unknown tool: {name}",
            )
        ]


async def main():
    """Run the MCP server using stdio transport."""
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="mcp-gantt-tracker",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


if __name__ == "__main__":
    asyncio.run(main())
