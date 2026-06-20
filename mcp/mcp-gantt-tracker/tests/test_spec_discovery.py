"""Integration tests for the Spec Discovery module."""

import os
import tempfile

from spec_discovery import SpecInfo, discover_specs, validate_project_path


class TestValidateProjectPath:
    """Tests for validate_project_path."""

    def test_valid_directory_returns_none(self, tmp_path):
        result = validate_project_path(str(tmp_path))
        assert result is None

    def test_nonexistent_path_returns_error(self):
        result = validate_project_path("/nonexistent/path/that/does/not/exist")
        assert result is not None
        assert "Path does not exist or is not accessible" in result
        assert "/nonexistent/path/that/does/not/exist" in result

    def test_file_path_returns_error(self, tmp_path):
        file_path = tmp_path / "somefile.txt"
        file_path.write_text("content")
        result = validate_project_path(str(file_path))
        assert result is not None
        assert "Path does not exist or is not accessible" in result


class TestDiscoverSpecs:
    """Tests for discover_specs."""

    def test_no_kiro_specs_directory_returns_error(self, tmp_path):
        result = discover_specs(str(tmp_path))
        assert isinstance(result, str)
        assert "No specs directory found" in result
        assert ".kiro/specs/" in result

    def test_empty_specs_directory_returns_empty_list(self, tmp_path):
        specs_dir = tmp_path / ".kiro" / "specs"
        specs_dir.mkdir(parents=True)
        result = discover_specs(str(tmp_path))
        assert isinstance(result, list)
        assert result == []

    def test_discovers_single_spec(self, tmp_path):
        specs_dir = tmp_path / ".kiro" / "specs" / "my-feature"
        specs_dir.mkdir(parents=True)
        (specs_dir / "requirements.md").write_text("# Requirements")
        (specs_dir / "tasks.md").write_text("# Tasks")

        result = discover_specs(str(tmp_path))
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0].feature_name == "my-feature"
        assert result[0].path == str(specs_dir)
        assert result[0].has_requirements is True
        assert result[0].has_tasks is True

    def test_discovers_multiple_specs(self, tmp_path):
        specs_dir = tmp_path / ".kiro" / "specs"
        specs_dir.mkdir(parents=True)

        feature_a = specs_dir / "feature-a"
        feature_a.mkdir()
        (feature_a / "requirements.md").write_text("# Req")
        (feature_a / "tasks.md").write_text("# Tasks")

        feature_b = specs_dir / "feature-b"
        feature_b.mkdir()
        (feature_b / "tasks.md").write_text("# Tasks")

        result = discover_specs(str(tmp_path))
        assert isinstance(result, list)
        assert len(result) == 2

        names = [s.feature_name for s in result]
        assert "feature-a" in names
        assert "feature-b" in names

        spec_a = next(s for s in result if s.feature_name == "feature-a")
        assert spec_a.has_requirements is True
        assert spec_a.has_tasks is True

        spec_b = next(s for s in result if s.feature_name == "feature-b")
        assert spec_b.has_requirements is False
        assert spec_b.has_tasks is True

    def test_spec_without_any_files(self, tmp_path):
        specs_dir = tmp_path / ".kiro" / "specs" / "empty-spec"
        specs_dir.mkdir(parents=True)

        result = discover_specs(str(tmp_path))
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0].feature_name == "empty-spec"
        assert result[0].has_requirements is False
        assert result[0].has_tasks is False

    def test_ignores_files_in_specs_directory(self, tmp_path):
        specs_dir = tmp_path / ".kiro" / "specs"
        specs_dir.mkdir(parents=True)
        (specs_dir / "readme.txt").write_text("not a spec dir")

        feature = specs_dir / "real-feature"
        feature.mkdir()
        (feature / "tasks.md").write_text("# Tasks")

        result = discover_specs(str(tmp_path))
        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0].feature_name == "real-feature"
