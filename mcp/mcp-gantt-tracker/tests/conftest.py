"""Shared fixtures and generators for MCP Gantt Tracker tests."""

import sys
from pathlib import Path

import pytest

# Add the parent directory to the Python path so tests can import modules
sys.path.insert(0, str(Path(__file__).parent.parent))
