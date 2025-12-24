"""
Omni-Librarian: Second Brain for AI Coding Assistants.

This package bridges "Passive Knowledge" (documents on disk) with
"Active Context" (the specific rules needed for the current task).

Core Components:
    - Library: Vector storage with ChromaDB for document embeddings
    - Ingestion: Math & Code safe parsing with Docling/Marker
    - Bridge: Context synthesis with cross-encoder reranking
    - MCP: FastMCP server for Claude Desktop/Code integration
"""

__version__ = "0.1.0"
__author__ = "Omri"

from omni_librarian.core.models import (
    Chunk,
    Collection,
    DocumentMetadata,
    OutputFormat,
    SearchResult,
    SynthesisRequest,
    SynthesisResult,
)

__all__ = [
    "__version__",
    "Chunk",
    "Collection",
    "DocumentMetadata",
    "OutputFormat",
    "SearchResult",
    "SynthesisRequest",
    "SynthesisResult",
]
