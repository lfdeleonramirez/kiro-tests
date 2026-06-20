# MCP Gantt Tracker

A Model Context Protocol (MCP) server that provides Gantt chart visualization and progress tracking for Kiro spec-driven projects.

## Overview

The MCP Gantt Tracker reads `.kiro/specs/` directories, parses `tasks.md` and `requirements.md` files, and exposes tools that AI assistants can invoke to provide visual project tracking and status updates.

## Tools

- **get_gantt_chart** — Generate a Mermaid Gantt chart from a spec directory
- **get_project_status** — Get project progress summary from a spec directory
- **list_specs** — Discover all spec directories in a project

## Installation

```bash
pip install -r requirements.txt
```

## Usage

Run as a stdio-based MCP server:

```bash
python server.py
```

## Project Structure

```
mcp-gantt-tracker/
├── server.py              # MCP server entry point and tool registration
├── spec_parser.py         # Parse tasks.md and requirements.md files
├── gantt_generator.py     # Generate Mermaid Gantt chart syntax
├── status_calculator.py   # Calculate project progress statistics
├── spec_discovery.py      # Discover spec directories in a project
├── tests/                 # Test suite
│   ├── conftest.py
│   ├── test_spec_parser.py
│   ├── test_gantt_generator.py
│   ├── test_status_calculator.py
│   ├── test_spec_discovery.py
│   └── test_server_integration.py
├── requirements.txt
└── README.md
```

## Testing

```bash
pytest tests/
```
