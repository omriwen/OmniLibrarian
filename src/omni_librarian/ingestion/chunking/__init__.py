"""Context-aware document chunking that preserves math and code integrity."""

from omni_librarian.ingestion.chunking.smart_chunker import ChunkerConfig, SmartChunker

__all__ = [
    "SmartChunker",
    "ChunkerConfig",
]
