"""Path management for omni-librarian data directories."""

import os
from functools import lru_cache
from pathlib import Path

# Default base directory name
BASE_DIR_NAME = ".omni-librarian"


@lru_cache
def get_base_path() -> Path:
    """
    Get the base path for omni-librarian data.

    Priority:
    1. LIBRARIAN_HOME environment variable
    2. ~/.omni-librarian (default)

    Returns
    -------
    Path
        The base directory path for all omni-librarian data.
    """
    if env_home := os.environ.get("LIBRARIAN_HOME"):
        return Path(env_home)
    return Path.home() / BASE_DIR_NAME


def get_data_path() -> Path:
    """
    Get the path for data storage (ChromaDB, etc.).

    Returns
    -------
    Path
        The data directory path.
    """
    return get_base_path() / "data"


def get_config_path() -> Path:
    """
    Get the path for configuration files.

    Returns
    -------
    Path
        The config directory path.
    """
    return get_base_path() / "config"


def get_cache_path() -> Path:
    """
    Get the path for cached parsed documents.

    Returns
    -------
    Path
        The cache directory path.
    """
    return get_base_path() / "cache"


def get_logs_path() -> Path:
    """
    Get the path for log files.

    Returns
    -------
    Path
        The logs directory path.
    """
    return get_base_path() / "logs"


def ensure_directories() -> None:
    """
    Ensure all required directories exist.

    Creates the following directories if they don't exist:
    - Base directory (~/.omni-librarian)
    - Data directory (for ChromaDB)
    - Config directory (for config.toml)
    - Cache directory (for parsed document cache)
    - Logs directory (for log files)
    """
    directories = [
        get_base_path(),
        get_data_path(),
        get_config_path(),
        get_cache_path(),
        get_logs_path(),
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)


def get_chromadb_path() -> Path:
    """
    Get the path for ChromaDB persistent storage.

    Returns
    -------
    Path
        The ChromaDB directory path.
    """
    return get_data_path() / "chromadb"


def get_claude_desktop_config_path() -> Path:
    """
    Get the path to Claude Desktop's configuration file.

    Platform-specific:
    - Windows: %APPDATA%\\Claude\\claude_desktop_config.json
    - macOS: ~/Library/Application Support/Claude/claude_desktop_config.json
    - Linux: ~/.config/Claude/claude_desktop_config.json

    Returns
    -------
    Path
        The Claude Desktop config file path.
    """
    import platform

    system = platform.system()

    if system == "Windows":
        appdata = os.environ.get("APPDATA", "")
        return Path(appdata) / "Claude" / "claude_desktop_config.json"
    elif system == "Darwin":  # macOS
        return (
            Path.home()
            / "Library"
            / "Application Support"
            / "Claude"
            / "claude_desktop_config.json"
        )
    else:  # Linux and others
        return Path.home() / ".config" / "Claude" / "claude_desktop_config.json"


def get_claude_code_config_path() -> Path:
    """
    Get the path to Claude Code's configuration file.

    Returns
    -------
    Path
        The Claude Code config file path (~/.claude.json).
    """
    return Path.home() / ".claude.json"
