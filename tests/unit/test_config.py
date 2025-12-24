"""Tests for configuration management."""

import os
from pathlib import Path

import pytest
import toml

from omni_librarian.core.config import (
    ChunkingConfig,
    EmbeddingConfig,
    LibrarianConfig,
    MCPConfig,
    RerankerConfig,
    SynthesisConfig,
    create_default_config,
    get_config,
    reset_config_cache,
)


class TestEmbeddingConfig:
    """Tests for EmbeddingConfig model."""

    def test_default_config(self) -> None:
        """Test default embedding configuration."""
        config = EmbeddingConfig()

        assert config.model == "all-MiniLM-L6-v2"
        assert config.batch_size == 32

    def test_custom_config(self) -> None:
        """Test custom embedding configuration."""
        config = EmbeddingConfig(
            model="custom-model",
            batch_size=64,
        )

        assert config.model == "custom-model"
        assert config.batch_size == 64


class TestRerankerConfig:
    """Tests for RerankerConfig model."""

    def test_default_config(self) -> None:
        """Test default reranker configuration."""
        config = RerankerConfig()

        assert config.model == "cross-encoder/ms-marco-MiniLM-L-6-v2"
        assert config.top_n == 20

    def test_custom_config(self) -> None:
        """Test custom reranker configuration."""
        config = RerankerConfig(
            model="cross-encoder/custom",
            top_n=30,
        )

        assert config.model == "cross-encoder/custom"
        assert config.top_n == 30


class TestChunkingConfig:
    """Tests for ChunkingConfig model."""

    def test_default_config(self) -> None:
        """Test default chunking configuration."""
        config = ChunkingConfig()

        assert config.max_tokens == 512
        assert config.overlap_tokens == 50
        assert config.min_chunk_tokens == 100

    def test_custom_config(self) -> None:
        """Test custom chunking configuration."""
        config = ChunkingConfig(
            max_tokens=1024,
            overlap_tokens=100,
            min_chunk_tokens=200,
        )

        assert config.max_tokens == 1024
        assert config.overlap_tokens == 100
        assert config.min_chunk_tokens == 200


class TestSynthesisConfig:
    """Tests for SynthesisConfig model."""

    def test_default_config(self) -> None:
        """Test default synthesis configuration."""
        config = SynthesisConfig()

        assert config.default_format == "markdown"
        assert config.default_top_k == 10

    def test_custom_config(self) -> None:
        """Test custom synthesis configuration."""
        config = SynthesisConfig(
            default_format="directory",
            default_top_k=20,
        )

        assert config.default_format == "directory"
        assert config.default_top_k == 20


class TestMCPConfig:
    """Tests for MCPConfig model."""

    def test_default_config(self) -> None:
        """Test default MCP configuration."""
        config = MCPConfig()

        assert config.transport == "stdio"
        assert config.port == 8765

    def test_custom_config(self) -> None:
        """Test custom MCP configuration."""
        config = MCPConfig(
            transport="http",
            port=9000,
        )

        assert config.transport == "http"
        assert config.port == 9000


class TestLibrarianConfig:
    """Tests for main LibrarianConfig."""

    def test_default_config(self) -> None:
        """Test default configuration values."""
        config = LibrarianConfig()

        assert config.default_collection == "global"
        assert config.log_level == "INFO"
        assert isinstance(config.embeddings, EmbeddingConfig)
        assert isinstance(config.reranker, RerankerConfig)
        assert isinstance(config.chunking, ChunkingConfig)
        assert isinstance(config.synthesis, SynthesisConfig)
        assert isinstance(config.mcp, MCPConfig)

    def test_custom_config(self) -> None:
        """Test custom configuration values."""
        config = LibrarianConfig(
            default_collection="custom",
            log_level="DEBUG",
            embeddings=EmbeddingConfig(model="custom-model", batch_size=16),
            reranker=RerankerConfig(model="custom-reranker", top_n=15),
            chunking=ChunkingConfig(max_tokens=256, overlap_tokens=25, min_chunk_tokens=50),
            synthesis=SynthesisConfig(default_format="directory", default_top_k=5),
            mcp=MCPConfig(transport="http", port=9000),
        )

        assert config.default_collection == "custom"
        assert config.log_level == "DEBUG"
        assert config.embeddings.model == "custom-model"
        assert config.embeddings.batch_size == 16
        assert config.reranker.model == "custom-reranker"
        assert config.reranker.top_n == 15
        assert config.chunking.max_tokens == 256
        assert config.chunking.overlap_tokens == 25
        assert config.chunking.min_chunk_tokens == 50
        assert config.synthesis.default_format == "directory"
        assert config.synthesis.default_top_k == 5
        assert config.mcp.transport == "http"
        assert config.mcp.port == 9000

    def test_from_toml_nonexistent_file(self, temp_dir: Path) -> None:
        """Test loading config from non-existent TOML file returns defaults."""
        config_path = temp_dir / "nonexistent.toml"
        config = LibrarianConfig.from_toml(config_path)

        assert config.default_collection == "global"
        assert config.log_level == "INFO"

    def test_from_toml_valid_file(self, temp_dir: Path) -> None:
        """Test loading config from valid TOML file."""
        config_path = temp_dir / "config.toml"
        toml_data = {
            "default_collection": "custom",
            "log_level": "DEBUG",
            "embeddings": {
                "model": "custom-model",
                "batch_size": 16,
            },
            "reranker": {
                "model": "custom-reranker",
                "top_n": 15,
            },
            "chunking": {
                "max_tokens": 256,
                "overlap_tokens": 25,
                "min_chunk_tokens": 50,
            },
            "synthesis": {
                "default_format": "directory",
                "default_top_k": 5,
            },
            "mcp": {
                "transport": "http",
                "port": 9000,
            },
        }

        with config_path.open("w") as f:
            toml.dump(toml_data, f)

        config = LibrarianConfig.from_toml(config_path)

        assert config.default_collection == "custom"
        assert config.log_level == "DEBUG"
        assert config.embeddings.model == "custom-model"
        assert config.embeddings.batch_size == 16
        assert config.reranker.model == "custom-reranker"
        assert config.chunking.max_tokens == 256
        assert config.synthesis.default_format == "directory"
        assert config.mcp.transport == "http"
        assert config.mcp.port == 9000

    def test_from_toml_invalid_file(self, temp_dir: Path) -> None:
        """Test loading config from invalid TOML file raises error."""
        config_path = temp_dir / "invalid.toml"
        config_path.write_text("invalid toml content }{[")

        with pytest.raises(toml.TomlDecodeError):
            LibrarianConfig.from_toml(config_path)

    def test_to_toml(self, temp_dir: Path) -> None:
        """Test saving config to TOML file."""
        config = LibrarianConfig(
            default_collection="test",
            log_level="DEBUG",
            embeddings=EmbeddingConfig(model="test-model", batch_size=8),
        )

        config_path = temp_dir / "output" / "config.toml"
        config.to_toml(config_path)

        assert config_path.exists()

        loaded_data = toml.load(config_path)
        assert loaded_data["default_collection"] == "test"
        assert loaded_data["log_level"] == "DEBUG"
        assert loaded_data["embeddings"]["model"] == "test-model"
        assert loaded_data["embeddings"]["batch_size"] == 8

    def test_to_toml_creates_parent_dirs(self, temp_dir: Path) -> None:
        """Test that to_toml creates parent directories if they don't exist."""
        config = LibrarianConfig()
        config_path = temp_dir / "nested" / "path" / "config.toml"

        config.to_toml(config_path)

        assert config_path.exists()
        assert config_path.parent.exists()

    def test_env_prefix(self) -> None:
        """Test that environment variables with LIBRARIAN_ prefix are used."""
        # Set environment variable
        os.environ["LIBRARIAN_DEFAULT_COLLECTION"] = "env_collection"
        os.environ["LIBRARIAN_LOG_LEVEL"] = "WARNING"

        try:
            config = LibrarianConfig()

            assert config.default_collection == "env_collection"
            assert config.log_level == "WARNING"
        finally:
            # Clean up
            os.environ.pop("LIBRARIAN_DEFAULT_COLLECTION", None)
            os.environ.pop("LIBRARIAN_LOG_LEVEL", None)

    def test_nested_env_variables(self) -> None:
        """Test nested environment variable overrides with double underscore."""
        os.environ["LIBRARIAN_EMBEDDINGS__MODEL"] = "env-model"
        os.environ["LIBRARIAN_EMBEDDINGS__BATCH_SIZE"] = "64"
        os.environ["LIBRARIAN_CHUNKING__MAX_TOKENS"] = "1024"

        try:
            config = LibrarianConfig()

            assert config.embeddings.model == "env-model"
            assert config.embeddings.batch_size == 64
            assert config.chunking.max_tokens == 1024
        finally:
            # Clean up
            os.environ.pop("LIBRARIAN_EMBEDDINGS__MODEL", None)
            os.environ.pop("LIBRARIAN_EMBEDDINGS__BATCH_SIZE", None)
            os.environ.pop("LIBRARIAN_CHUNKING__MAX_TOKENS", None)

    def test_model_dump(self) -> None:
        """Test that model_dump returns a dictionary."""
        config = LibrarianConfig(
            default_collection="test",
            log_level="DEBUG",
        )

        data = config.model_dump()

        assert isinstance(data, dict)
        assert data["default_collection"] == "test"
        assert data["log_level"] == "DEBUG"
        assert "embeddings" in data
        assert "reranker" in data
        assert "chunking" in data
        assert "synthesis" in data
        assert "mcp" in data


class TestConfigFunctions:
    """Tests for configuration utility functions."""

    def test_get_config_singleton(self, temp_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that get_config returns cached singleton."""
        # Create a config file
        config_path = temp_dir / "config.toml"
        toml_data = {
            "default_collection": "singleton_test",
            "log_level": "DEBUG",
        }
        with config_path.open("w") as f:
            toml.dump(toml_data, f)

        # Mock get_config_path to return our temp dir
        def mock_get_config_path() -> Path:
            return temp_dir

        # Clear cache before test
        reset_config_cache()

        # Import and patch
        import omni_librarian.core.config as config_module

        monkeypatch.setattr(config_module, "get_config_path", mock_get_config_path)

        # First call
        config1 = get_config()
        # Second call should return the same instance (cached)
        config2 = get_config()

        assert config1 is config2
        assert config1.default_collection == "singleton_test"

        # Clean up
        reset_config_cache()

    def test_reset_config_cache(self, temp_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that reset_config_cache clears the cache."""
        # Create initial config
        config_path = temp_dir / "config.toml"
        toml_data = {"default_collection": "initial"}
        with config_path.open("w") as f:
            toml.dump(toml_data, f)

        # Mock get_config_path
        def mock_get_config_path() -> Path:
            return temp_dir

        import omni_librarian.core.config as config_module

        monkeypatch.setattr(config_module, "get_config_path", mock_get_config_path)

        # Clear cache before test
        reset_config_cache()

        # Get initial config
        config1 = get_config()
        assert config1.default_collection == "initial"

        # Update config file
        toml_data = {"default_collection": "updated"}
        with config_path.open("w") as f:
            toml.dump(toml_data, f)

        # Without reset, should still get cached version
        config2 = get_config()
        assert config2.default_collection == "initial"

        # After reset, should get updated version
        reset_config_cache()
        config3 = get_config()
        assert config3.default_collection == "updated"

        # Clean up
        reset_config_cache()

    def test_create_default_config(self, temp_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test creating default config file."""

        # Mock get_config_path
        def mock_get_config_path() -> Path:
            return temp_dir

        import omni_librarian.core.config as config_module

        monkeypatch.setattr(config_module, "get_config_path", mock_get_config_path)

        config_path = temp_dir / "config.toml"
        assert not config_path.exists()

        create_default_config()

        assert config_path.exists()

        # Load and verify
        loaded_config = LibrarianConfig.from_toml(config_path)
        assert loaded_config.default_collection == "global"
        assert loaded_config.log_level == "INFO"

    def test_create_default_config_does_not_overwrite(
        self,
        temp_dir: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Test that create_default_config doesn't overwrite existing config."""

        # Mock get_config_path
        def mock_get_config_path() -> Path:
            return temp_dir

        import omni_librarian.core.config as config_module

        monkeypatch.setattr(config_module, "get_config_path", mock_get_config_path)

        config_path = temp_dir / "config.toml"

        # Create existing config
        existing_data = {"default_collection": "existing"}
        with config_path.open("w") as f:
            toml.dump(existing_data, f)

        # Try to create default config
        create_default_config()

        # Should not overwrite
        loaded_data = toml.load(config_path)
        assert loaded_data["default_collection"] == "existing"
