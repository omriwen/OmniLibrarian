"""
Base parser interface and data structures.

This module defines the abstract interface that all document parsers must implement,
ensuring consistent behavior across different document formats while preserving
mathematical equations and code blocks.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from omni_librarian.core.models import (
    InputFormat,
    ParsedDocument,
)


@dataclass
class ParserConfig:
    """
    Configuration for parser behavior.

    Attributes
    ----------
    enable_ocr : bool
        Enable OCR for scanned documents (default: True).
    extract_tables : bool
        Extract and format tables (default: True).
    extract_images : bool
        Extract images - usually disabled for RAG (default: False).
    extract_equations : bool
        Extract and preserve mathematical equations (default: True).
    preserve_code_blocks : bool
        Preserve code blocks with language detection (default: True).
    max_pages : int | None
        Maximum pages to process (None = all).
    page_range : tuple[int, int] | None
        Specific page range to process.
    language_hint : str | None
        Language hint for OCR.
    use_llm : bool
        Use LLM enhancement for better accuracy (default: False).
    """

    enable_ocr: bool = True
    extract_tables: bool = True
    extract_images: bool = False
    extract_equations: bool = True
    preserve_code_blocks: bool = True
    max_pages: int | None = None
    page_range: tuple[int, int] | None = None
    language_hint: str | None = None
    use_llm: bool = False


class BaseParser(ABC):
    """
    Abstract base class for document parsers.

    All parsers must implement this interface to ensure consistent
    behavior and enable fallback chains.

    Notes
    -----
    The key design principle is "Math & Code Safety":
    - Mathematical equations must be preserved as LaTeX
    - Code blocks must retain formatting and language hints
    - Structured elements (tables, figures) must be handled properly

    Subclasses should handle format-specific parsing while maintaining
    these guarantees.
    """

    def __init__(self, config: ParserConfig | None = None) -> None:
        """
        Initialize the parser.

        Parameters
        ----------
        config : ParserConfig | None
            Parser configuration. Uses defaults if None.
        """
        self.config = config or ParserConfig()

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the parser name/identifier."""
        ...

    @property
    @abstractmethod
    def version(self) -> str:
        """Return the parser version."""
        ...

    @property
    @abstractmethod
    def supported_formats(self) -> set[InputFormat]:
        """Return set of supported input formats."""
        ...

    @abstractmethod
    def parse(self, source: Path | str | BinaryIO) -> ParsedDocument:
        """
        Parse a document and return structured content.

        Parameters
        ----------
        source : Path | str | BinaryIO
            Document source (file path, URL, or binary stream).

        Returns
        -------
        ParsedDocument
            Parsed document with metadata and content blocks.

        Raises
        ------
        ParsingError
            If parsing fails.
        """
        ...

    def supports(self, format: InputFormat) -> bool:
        """
        Check if this parser supports the given format.

        Parameters
        ----------
        format : InputFormat
            The input format to check.

        Returns
        -------
        bool
            True if format is supported.
        """
        return format in self.supported_formats

    def validate_source(self, source: Path | str) -> Path:
        """
        Validate and normalize the source path.

        Parameters
        ----------
        source : Path | str
            Source file path.

        Returns
        -------
        Path
            Normalized path.

        Raises
        ------
        FileNotFoundError
            If file doesn't exist.
        """
        path = Path(source) if isinstance(source, str) else source
        if not path.exists():
            raise FileNotFoundError(f"Source file not found: {path}")
        return path

    def get_identifier(self) -> str:
        """Get parser identifier for caching."""
        return f"{self.name}-{self.version}"


# =============================================================================
# MATH-SAFE PARSING STRATEGY DOCUMENTATION
# =============================================================================
#
# The "General" parser (Docling) remains effective for physics/math-heavy content
# through a multi-layered approach:
#
# 1. MODEL TRAINING
# -----------------
# IBM's Docling model (Granite-Docling-258M) was specifically trained on:
#
# - SynthFormulaNet: A dataset of synthetic mathematical expressions paired
#   with their ground-truth LaTeX representations. This teaches the model to
#   recognize and correctly transcribe mathematical notation.
#
# - SynthCodeNet: Code snippets from 50+ programming languages, teaching the
#   model to recognize code blocks and preserve their formatting.
#
# This training data is critical - most general-purpose OCR models (like
# PyMuPDF4LLM) fail on math because they were never trained on mathematical
# notation. Docling was.
#
# 2. ARCHITECTURE DESIGN
# ----------------------
# Docling uses a hybrid approach:
#
# - Vision encoder (SigLIP2) for visual understanding of page layout
# - Language model (Granite 165M) for text understanding
# - DocTags intermediate format that explicitly represents equations
#
# The DocTags format has dedicated tags for mathematical content, allowing
# the model to explicitly mark equations rather than trying to render them
# as regular text.
#
# 3. QUALITY VALIDATION
# ---------------------
# After parsing, we validate math quality by checking:
#
# - Presence of LaTeX delimiters ($, $$, \begin{equation})
# - Balanced braces in math expressions
# - Absence of garbled sequences (common OCR failures)
# - Reasonable math-to-text ratio for technical documents
#
# If quality is below threshold (0.7), we fallback to Marker.
#
# 4. FALLBACK STRATEGY
# --------------------
# If Docling fails quality checks, we use Marker with --use_llm flag:
#
# - Marker uses Gemini 2.0 Flash for LLM-guided extraction
# - --force_ocr option converts inline math to LaTeX
# - --format_lines handles special formatting like bold/underlines
#
# 5. CHUNKING PRESERVATION
# ------------------------
# Even perfect parsing is useless if we split equations during chunking.
# Our SmartChunker:
#
# - Never splits mid-equation (treats equations as atomic blocks)
# - Keeps derivation sequences together (consecutive equations)
# - Preserves explanatory text with its equations
# - Detects derivation markers ("therefore", "thus", "from equation")
#
# 6. STORAGE FORMAT
# -----------------
# All content is stored as Markdown with LaTeX math:
#
# - Inline math: $E = mc^2$
# - Display math: $$\int_0^\infty e^{-x^2} dx = \frac{\sqrt{\pi}}{2}$$
# - Code blocks: ```python\n...\n```
#
# This format is:
# - Human-readable
# - AI-consumable (all major LLMs understand LaTeX)
# - Version-controllable
# - Searchable (equations are text, not images)
#
# =============================================================================
