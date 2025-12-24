"""Configuration management for omni-librarian."""

from functools import lru_cache
from pathlib import Path

import toml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

from omni_librarian.utils.paths import get_config_path


class EmbeddingConfig(BaseModel):
    """Configuration for embedding model."""

    model: str = "all-MiniLM-L6-v2"
    batch_size: int = 32


class RerankerConfig(BaseModel):
    """Configuration for cross-encoder reranker."""

    model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    top_n: int = 20  # Number of candidates to rerank


class ChunkingConfig(BaseModel):
    """Configuration for document chunking."""

    max_tokens: int = 512
    overlap_tokens: int = 50
    min_chunk_tokens: int = 100


class SynthesisConfig(BaseModel):
    """Configuration for context synthesis."""

    default_format: str = "markdown"
    default_top_k: int = 10


class MCPConfig(BaseModel):
    """Configuration for MCP server."""

    transport: str = "stdio"  # stdio or http
    port: int = 8765  # Only used for http transport


class LibrarianConfig(BaseSettings):
    """Main configuration for omni-librarian."""

    # General settings
    default_collection: str = "global"
    log_level: str = "INFO"

    # Component configs
    embeddings: EmbeddingConfig = Field(default_factory=EmbeddingConfig)
    reranker: RerankerConfig = Field(default_factory=RerankerConfig)
    chunking: ChunkingConfig = Field(default_factory=ChunkingConfig)
    synthesis: SynthesisConfig = Field(default_factory=SynthesisConfig)
    mcp: MCPConfig = Field(default_factory=MCPConfig)

    class Config:
        """Pydantic settings config."""

        env_prefix = "LIBRARIAN_"
        env_nested_delimiter = "__"

    @classmethod
    def from_toml(cls, path: Path) -> "LibrarianConfig":
        """Load configuration from TOML file."""
        if not path.exists():
            return cls()

        data = toml.load(path)
        return cls(**data)

    def to_toml(self, path: Path) -> None:
        """Save configuration to TOML file."""
        data = self.model_dump()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w") as f:
            toml.dump(data, f)


@lru_cache
def get_config() -> LibrarianConfig:
    """Get the global configuration instance (cached)."""
    config_path = get_config_path() / "config.toml"
    return LibrarianConfig.from_toml(config_path)


def reset_config_cache() -> None:
    """Clear the config cache to reload from disk."""
    get_config.cache_clear()


def create_default_config() -> None:
    """Create default configuration file if it doesn't exist."""
    config_path = get_config_path() / "config.toml"
    if not config_path.exists():
        config = LibrarianConfig()
        config.to_toml(config_path)


DEFAULT_CONFIG_TOML = """# Omni-Librarian Configuration

[general]
default_collection = "global"
log_level = "INFO"

[embeddings]
# Local sentence-transformers model for embeddings
model = "all-MiniLM-L6-v2"
batch_size = 32

[reranker]
# Cross-encoder model for reranking search results
model = "cross-encoder/ms-marco-MiniLM-L-6-v2"
top_n = 20

[chunking]
# Smart chunking preserves math and code blocks
max_tokens = 512
overlap_tokens = 50
min_chunk_tokens = 100

[synthesis]
# Context synthesis settings
default_format = "markdown"  # or "directory"
default_top_k = 10

[mcp]
# MCP server settings
transport = "stdio"  # or "http"
port = 8765
"""
