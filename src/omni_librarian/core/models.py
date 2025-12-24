"""
Core domain models for omni-librarian.

All data structures used across the application are defined here using Pydantic
for validation and serialization.
"""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class InputFormat(str, Enum):
    """Supported input document formats."""

    PDF = "pdf"
    EPUB = "epub"
    MARKDOWN = "markdown"
    LATEX = "latex"
    PLAINTEXT = "plaintext"
    HTML = "html"
    DOCX = "docx"


class OutputFormat(str, Enum):
    """Output format for synthesized context."""

    MARKDOWN = "markdown"  # Single consolidated .md file
    DIRECTORY = "directory"  # Directory of linked .md files


class ParserStatus(str, Enum):
    """Result status from parsing operation."""

    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"  # Some content extracted with warnings
    FALLBACK_USED = "fallback_used"  # Primary parser failed, fallback succeeded
    FAILURE = "failure"


class DocumentMetadata(BaseModel):
    """Metadata attached to ingested documents."""

    source_path: str
    source_type: InputFormat
    file_hash: str  # SHA-256 for cache invalidation
    file_size_bytes: int
    title: str | None = None
    authors: list[str] = Field(default_factory=list)
    abstract: str | None = None
    publication_date: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    collection: str = "global"
    page_count: int | None = None
    word_count: int = 0
    equation_count: int = 0
    code_block_count: int = 0
    custom: dict[str, Any] = Field(default_factory=dict)

    class Config:
        """Pydantic config."""

        json_encoders = {datetime: lambda v: v.isoformat()}


class ContentBlock(BaseModel):
    """A single block of content with metadata."""

    block_id: str
    block_type: str  # "text", "heading", "equation", "code", "table", "figure"
    content: str
    page_number: int | None = None
    section_path: list[str] = Field(default_factory=list)  # ["Chapter 1", "Section 1.2"]
    language: str | None = None  # For code blocks
    is_inline: bool = False  # For inline equations vs display equations


class ParsedDocument(BaseModel):
    """The result of parsing a document."""

    metadata: DocumentMetadata
    content_blocks: list[ContentBlock]
    table_of_contents: list[dict[str, Any]] = Field(default_factory=list)
    raw_markdown: str  # Full document as markdown
    quality_score: float = Field(ge=0.0, le=1.0, default=1.0)
    status: ParserStatus = ParserStatus.SUCCESS
    warnings: list[str] = Field(default_factory=list)
    parser_used: str = ""


class Chunk(BaseModel):
    """A text chunk ready for embedding and storage."""

    id: str
    text: str
    token_count: int
    metadata: DocumentMetadata
    headings: list[str] = Field(default_factory=list)  # Section hierarchy
    page_range: tuple[int, int] | None = None
    contains_math: bool = False
    contains_code: bool = False
    embedding: list[float] | None = None


class SearchResult(BaseModel):
    """A search result with relevance scores."""

    chunk: Chunk
    distance: float  # Vector distance (lower is better for cosine)
    rerank_score: float | None = None  # Cross-encoder score (higher is better)


class Collection(BaseModel):
    """A named collection of documents."""

    name: str
    description: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    document_count: int = 0
    chunk_count: int = 0


class SynthesisRequest(BaseModel):
    """Request for context synthesis."""

    topic: str
    collections: list[str] = Field(default_factory=lambda: ["global"])
    top_k: int = 10  # Final number of chunks to include
    rerank_top_n: int = 20  # Number of candidates for reranking
    output_format: OutputFormat = OutputFormat.MARKDOWN
    output_path: Path | None = None


class SynthesisResult(BaseModel):
    """Result of context synthesis."""

    topic: str
    chunks: list[SearchResult]
    content: str  # The synthesized markdown content
    output_path: Path | None = None
    sources: list[str] = Field(default_factory=list)  # Source file paths


class QualityMetrics(BaseModel):
    """Quality metrics for parsed content."""

    garbled_content_ratio: float = 0.0  # Ratio of detected garbage
    math_quality: float = 1.0  # Quality of math extraction (0-1)
    code_quality: float = 1.0  # Quality of code extraction (0-1)
    completeness: float = 1.0  # Estimated completeness (0-1)
    overall_score: float = 1.0  # Weighted overall score (0-1)
