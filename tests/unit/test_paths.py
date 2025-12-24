"""Tests for path management utilities."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from omni_librarian.utils.paths import (
    BASE_DIR_NAME,
    ensure_directories,
    get_base_path,
    get_cache_path,
    get_chromadb_path,
    get_claude_code_config_path,
    get_claude_desktop_config_path,
    get_config_path,
    get_data_path,
    get_logs_path,
)


class TestGetBasePath:
    """Tests for get_base_path function."""

    def test_default_base_path(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test default base path when LIBRARIAN_HOME is not set."""
        # Clear the cache first
        get_base_path.cache_clear()

        # Ensure LIBRARIAN_HOME is not set
        monkeypatch.delenv("LIBRARIAN_HOME", raising=False)

        base_path = get_base_path()

        assert base_path == Path.home() / BASE_DIR_NAME
        assert base_path == Path.home() / ".omni-librarian"

        # Clean up cache
        get_base_path.cache_clear()

    def test_env_override_base_path(self, monkeypatch: pytest.MonkeyPatch, temp_dir: Path) -> None:
        """Test that LIBRARIAN_HOME environment variable overrides default."""
        # Clear the cache first
        get_base_path.cache_clear()

        custom_path = temp_dir / "custom_librarian"
        monkeypatch.setenv("LIBRARIAN_HOME", str(custom_path))

        base_path = get_base_path()

        assert base_path == custom_path

        # Clean up cache
        get_base_path.cache_clear()

    def test_base_path_caching(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that get_base_path result is cached."""
        # Clear the cache first
        get_base_path.cache_clear()

        monkeypatch.delenv("LIBRARIAN_HOME", raising=False)

        # First call
        path1 = get_base_path()
        # Second call should return the same object (cached)
        path2 = get_base_path()

        assert path1 is path2

        # Clean up cache
        get_base_path.cache_clear()


class TestPathGetters:
    """Tests for various path getter functions."""

    def test_get_data_path(self, monkeypatch: pytest.MonkeyPatch, temp_dir: Path) -> None:
        """Test get_data_path returns correct subdirectory."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        data_path = get_data_path()

        assert data_path == temp_dir / "data"
        get_base_path.cache_clear()

    def test_get_config_path(self, monkeypatch: pytest.MonkeyPatch, temp_dir: Path) -> None:
        """Test get_config_path returns correct subdirectory."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        config_path = get_config_path()

        assert config_path == temp_dir / "config"
        get_base_path.cache_clear()

    def test_get_cache_path(self, monkeypatch: pytest.MonkeyPatch, temp_dir: Path) -> None:
        """Test get_cache_path returns correct subdirectory."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        cache_path = get_cache_path()

        assert cache_path == temp_dir / "cache"
        get_base_path.cache_clear()

    def test_get_logs_path(self, monkeypatch: pytest.MonkeyPatch, temp_dir: Path) -> None:
        """Test get_logs_path returns correct subdirectory."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        logs_path = get_logs_path()

        assert logs_path == temp_dir / "logs"
        get_base_path.cache_clear()

    def test_get_chromadb_path(self, monkeypatch: pytest.MonkeyPatch, temp_dir: Path) -> None:
        """Test get_chromadb_path returns correct subdirectory."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        chromadb_path = get_chromadb_path()

        assert chromadb_path == temp_dir / "data" / "chromadb"
        get_base_path.cache_clear()


class TestEnsureDirectories:
    """Tests for ensure_directories function."""

    def test_ensure_directories_creates_all(
        self,
        monkeypatch: pytest.MonkeyPatch,
        temp_dir: Path,
    ) -> None:
        """Test that ensure_directories creates all required directories."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        # Directories should not exist yet
        assert not (temp_dir / "data").exists()
        assert not (temp_dir / "config").exists()
        assert not (temp_dir / "cache").exists()
        assert not (temp_dir / "logs").exists()

        ensure_directories()

        # All directories should now exist
        assert temp_dir.exists()
        assert (temp_dir / "data").exists()
        assert (temp_dir / "config").exists()
        assert (temp_dir / "cache").exists()
        assert (temp_dir / "logs").exists()

        get_base_path.cache_clear()

    def test_ensure_directories_idempotent(
        self,
        monkeypatch: pytest.MonkeyPatch,
        temp_dir: Path,
    ) -> None:
        """Test that ensure_directories can be called multiple times safely."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        # Call multiple times
        ensure_directories()
        ensure_directories()
        ensure_directories()

        # Directories should still exist
        assert temp_dir.exists()
        assert (temp_dir / "data").exists()
        assert (temp_dir / "config").exists()
        assert (temp_dir / "cache").exists()
        assert (temp_dir / "logs").exists()

        get_base_path.cache_clear()

    def test_ensure_directories_with_existing_files(
        self,
        monkeypatch: pytest.MonkeyPatch,
        temp_dir: Path,
    ) -> None:
        """Test that ensure_directories works when directories already exist with files."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        # Create directories and files manually
        (temp_dir / "data").mkdir(parents=True)
        (temp_dir / "data" / "test.txt").write_text("test")

        # Should not raise error
        ensure_directories()

        # File should still exist
        assert (temp_dir / "data" / "test.txt").exists()

        get_base_path.cache_clear()


class TestClaudeDesktopConfigPath:
    """Tests for get_claude_desktop_config_path function."""

    def test_windows_path(self) -> None:
        """Test Claude Desktop config path on Windows."""
        with patch("platform.system", return_value="Windows"):
            with patch.dict(os.environ, {"APPDATA": r"C:\Users\TestUser\AppData\Roaming"}):
                path = get_claude_desktop_config_path()

                expected = Path(
                    r"C:\Users\TestUser\AppData\Roaming\Claude\claude_desktop_config.json"
                )
                assert path == expected

    def test_macos_path(self) -> None:
        """Test Claude Desktop config path on macOS."""
        with patch("platform.system", return_value="Darwin"):
            path = get_claude_desktop_config_path()

            expected = (
                Path.home()
                / "Library"
                / "Application Support"
                / "Claude"
                / "claude_desktop_config.json"
            )
            assert path == expected

    def test_linux_path(self) -> None:
        """Test Claude Desktop config path on Linux."""
        with patch("platform.system", return_value="Linux"):
            path = get_claude_desktop_config_path()

            expected = Path.home() / ".config" / "Claude" / "claude_desktop_config.json"
            assert path == expected

    def test_unknown_platform_path(self) -> None:
        """Test Claude Desktop config path on unknown platform (defaults to Linux-style)."""
        with patch("platform.system", return_value="FreeBSD"):
            path = get_claude_desktop_config_path()

            expected = Path.home() / ".config" / "Claude" / "claude_desktop_config.json"
            assert path == expected

    def test_windows_without_appdata(self) -> None:
        """Test Windows path when APPDATA environment variable is not set."""
        with patch("platform.system", return_value="Windows"):
            with patch.dict(os.environ, {}, clear=True):
                path = get_claude_desktop_config_path()

                # Should use empty string for APPDATA
                expected = Path("Claude") / "claude_desktop_config.json"
                assert path == expected


class TestClaudeCodeConfigPath:
    """Tests for get_claude_code_config_path function."""

    def test_claude_code_config_path(self) -> None:
        """Test that Claude Code config path is correct."""
        path = get_claude_code_config_path()

        expected = Path.home() / ".claude.json"
        assert path == expected


class TestCrossPlatformPaths:
    """Tests for cross-platform path handling."""

    def test_paths_are_pathlib_paths(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that all path functions return pathlib.Path objects."""
        get_base_path.cache_clear()
        monkeypatch.delenv("LIBRARIAN_HOME", raising=False)

        assert isinstance(get_base_path(), Path)
        assert isinstance(get_data_path(), Path)
        assert isinstance(get_config_path(), Path)
        assert isinstance(get_cache_path(), Path)
        assert isinstance(get_logs_path(), Path)
        assert isinstance(get_chromadb_path(), Path)
        assert isinstance(get_claude_desktop_config_path(), Path)
        assert isinstance(get_claude_code_config_path(), Path)

        get_base_path.cache_clear()

    def test_paths_use_forward_slash_separator(
        self,
        monkeypatch: pytest.MonkeyPatch,
        temp_dir: Path,
    ) -> None:
        """Test that pathlib.Path handles separators correctly across platforms."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        data_path = get_data_path()

        # pathlib.Path should handle separators correctly for the platform
        assert isinstance(data_path, Path)
        # Converting to string should use the correct separator for the platform
        path_str = str(data_path)
        assert "data" in path_str

        get_base_path.cache_clear()

    def test_path_resolution(self, monkeypatch: pytest.MonkeyPatch, temp_dir: Path) -> None:
        """Test that paths resolve correctly."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        base = get_base_path()
        data = get_data_path()

        # Data should be a subdirectory of base
        assert data.parent == base
        assert data.name == "data"

        get_base_path.cache_clear()

    def test_nested_directory_creation(
        self,
        monkeypatch: pytest.MonkeyPatch,
        temp_dir: Path,
    ) -> None:
        """Test creating nested directory structures."""
        get_base_path.cache_clear()
        monkeypatch.setenv("LIBRARIAN_HOME", str(temp_dir))

        chromadb_path = get_chromadb_path()

        # Create nested directories
        chromadb_path.mkdir(parents=True, exist_ok=True)

        # All parent directories should be created
        assert chromadb_path.exists()
        assert chromadb_path.parent.exists()  # data
        assert chromadb_path.parent.parent.exists()  # base

        get_base_path.cache_clear()
