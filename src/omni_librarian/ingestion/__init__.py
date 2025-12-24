"""
Ingestion layer: Document parsing, chunking, and pipeline orchestration.

This module provides the complete document ingestion pipeline:

1. Format Detection: Automatic detection of PDF, EPUB, DOCX, etc.
2. Parsing: Layout-aware parsing with Docling (primary) and Marker (fallback)
3. Quality Validation: Ensures math and code are correctly extracted
4. Smart Chunking: Markdown-aware chunking that preserves equation blocks

Usage
-----
>>> from omni_librarian.ingestion import IngestionEngine, ingest_document
>>>
>>> # Simple usage
>>> result = ingest_document("physics_textbook.pdf")
>>> print(f"Extracted {len(result.chunks)} chunks")
>>>
>>> # Advanced usage
>>> engine = IngestionEngine()
>>> for result in engine.ingest_directory("./papers"):
...     print(f"{result.source_path.name}: {len(result.chunks)} chunks")
"""

from omni_librarian.ingestion.chunking import ChunkerConfig, SmartChunker
from omni_librarian.ingestion.engine import (
    IngestionConfig,
    IngestionEngine,
    IngestionResult,
    ingest_document,
)
from omni_librarian.ingestion.parsers import (
    BaseParser,
    DoclingParser,
    FormatDetector,
    MarkerParser,
    ParserConfig,
    ParserFactory,
)
from omni_librarian.ingestion.validation.quality import QualityReport, QualityValidator

__all__ = [
    # Engine
    "IngestionEngine",
    "IngestionConfig",
    "IngestionResult",
    "ingest_document",
    # Parsers
    "BaseParser",
    "DoclingParser",
    "FormatDetector",
    "MarkerParser",
    "ParserConfig",
    "ParserFactory",
    # Chunking
    "ChunkerConfig",
    "SmartChunker",
    # Validation
    "QualityReport",
    "QualityValidator",
]
