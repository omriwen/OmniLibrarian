"""
Parser factory with priority-based fallback chains.

The factory manages parser registration and selection, ensuring that
the best parser is used for each format with automatic fallback when
parsing quality is insufficient.
"""

from pathlib import Path
from typing import Any

from loguru import logger

from omni_librarian.core.exceptions import ParsingError
from omni_librarian.core.models import InputFormat, ParsedDocument, ParserStatus
from omni_librarian.ingestion.parsers.base import BaseParser, ParserConfig
from omni_librarian.ingestion.parsers.detection import FormatDetector


class ParserFactory:
    """
    Factory for creating and managing document parsers.

    The factory maintains a registry of parsers organized by format and
    priority, enabling automatic fallback when primary parsers fail.

    Examples
    --------
    >>> factory = create_default_factory()
    >>> document = factory.parse(Path("physics_textbook.pdf"))
    """

    def __init__(self) -> None:
        """Initialize empty parser registry."""
        # Format -> [(priority, parser_class, config)]
        self._registry: dict[
            InputFormat, list[tuple[int, type[BaseParser], ParserConfig | None]]
        ] = {}
        self._detector = FormatDetector()

    def register(
        self,
        parser_cls: type[BaseParser],
        formats: list[InputFormat],
        priority: int = 0,
        config: ParserConfig | None = None,
    ) -> None:
        """
        Register a parser for specific formats.

        Parameters
        ----------
        parser_cls : type[BaseParser]
            The parser class to register.
        formats : list[InputFormat]
            Formats this parser handles.
        priority : int
            Priority (lower = higher priority, tried first).
        config : ParserConfig | None
            Default config for this parser.

        Notes
        -----
        Multiple parsers can be registered for the same format.
        They will be tried in priority order until one succeeds.
        """
        for fmt in formats:
            if fmt not in self._registry:
                self._registry[fmt] = []

            self._registry[fmt].append((priority, parser_cls, config))
            # Keep sorted by priority (lower first)
            self._registry[fmt].sort(key=lambda x: x[0])

            logger.debug(f"Registered {parser_cls.__name__} for {fmt.value} (priority {priority})")

    def get_parser(
        self,
        format: InputFormat,
        config: ParserConfig | None = None,
    ) -> BaseParser:
        """
        Get the highest-priority parser for a format.

        Parameters
        ----------
        format : InputFormat
            The format to get a parser for.
        config : ParserConfig | None
            Override config (uses registered config if None).

        Returns
        -------
        BaseParser
            Instantiated parser.

        Raises
        ------
        ValueError
            If no parser is registered for the format.
        """
        if format not in self._registry or not self._registry[format]:
            raise ValueError(f"No parser registered for format: {format.value}")

        _, parser_cls, default_config = self._registry[format][0]
        return parser_cls(config or default_config)

    def parse(
        self,
        source: Path,
        config: ParserConfig | None = None,
        quality_threshold: float = 0.7,
    ) -> ParsedDocument:
        """
        Parse a document with automatic fallback.

        This is the main entry point for parsing. It:
        1. Detects the document format
        2. Tries parsers in priority order
        3. Falls back if quality is below threshold

        Parameters
        ----------
        source : Path
            Path to the document.
        config : ParserConfig | None
            Parser configuration.
        quality_threshold : float
            Minimum quality score to accept (0-1).

        Returns
        -------
        ParsedDocument
            Parsed document with content and metadata.

        Raises
        ------
        ParsingError
            If all parsers fail.
        """
        # Detect format
        format = self._detector.detect(source)
        logger.info(f"Detected format: {format.value} for {source.name}")

        if format not in self._registry or not self._registry[format]:
            raise ParsingError(
                f"No parser registered for format: {format.value}",
                source_path=str(source),
            )

        # Try parsers in priority order
        errors: list[tuple[str, str]] = []
        best_result: ParsedDocument | None = None
        best_score: float = 0.0

        for _priority, parser_cls, default_config in self._registry[format]:
            parser = parser_cls(config or default_config)
            parser_name = parser.get_identifier()

            try:
                logger.info(f"Attempting parse with {parser_name}")
                result = parser.parse(source)

                # Check quality
                if result.quality_score >= quality_threshold:
                    logger.info(
                        f"Parse successful with {parser_name} (score: {result.quality_score:.2f})"
                    )
                    return result

                # Track best result even if below threshold
                logger.warning(
                    f"{parser_name} quality below threshold: {result.quality_score:.2f} < {quality_threshold}"
                )

                if result.quality_score > best_score:
                    best_score = result.quality_score
                    best_result = result
                    best_result.status = ParserStatus.FALLBACK_USED

            except Exception as e:
                logger.warning(f"Parser {parser_name} failed: {e}")
                errors.append((parser_name, str(e)))

        # Return best result if we have one
        if best_result is not None:
            logger.warning(f"Using best available result (score: {best_score:.2f})")
            return best_result

        # All parsers failed
        raise ParsingError(
            f"All parsers failed for {source.name}",
            source_path=str(source),
            details={"errors": errors},
        )

    def list_parsers(self, format: InputFormat | None = None) -> list[dict[str, Any]]:
        """
        List registered parsers.

        Parameters
        ----------
        format : InputFormat | None
            Filter by format, or None for all.

        Returns
        -------
        list[dict[str, Any]]
            List of parser info dicts.
        """
        result = []

        formats_to_check = [format] if format else list(self._registry.keys())

        for fmt in formats_to_check:
            if fmt not in self._registry:
                continue

            for priority, parser_cls, config in self._registry[fmt]:
                result.append(
                    {
                        "format": fmt.value,
                        "parser": parser_cls.__name__,
                        "priority": priority,
                        "has_config": config is not None,
                    }
                )

        return result


def create_default_factory() -> ParserFactory:
    """
    Create a parser factory with default parser registrations.

    This configures the recommended parser stack:
    - PDF: Docling (primary), Marker (fallback)
    - DOCX: Docling (primary), Marker (fallback)
    - EPUB: EpubParser (primary) - not yet implemented
    - Markdown: MarkdownParser - not yet implemented
    - LaTeX: LaTeXParser - not yet implemented

    Returns
    -------
    ParserFactory
        Configured factory instance.

    Notes
    -----
    Lazy imports are used to avoid loading heavy dependencies
    (like Docling/Marker) until actually needed.
    """
    factory = ParserFactory()

    # Import parsers lazily to avoid loading heavy deps at import time
    from omni_librarian.ingestion.parsers.docling_parser import DoclingParser
    from omni_librarian.ingestion.parsers.marker_parser import MarkerParser

    # Register PDF parsers
    factory.register(
        DoclingParser,
        formats=[InputFormat.PDF],
        priority=0,  # Primary parser
    )
    factory.register(
        MarkerParser,
        formats=[InputFormat.PDF],
        priority=10,  # Fallback parser
        config=ParserConfig(use_llm=True),  # Enable LLM for better fallback quality
    )

    # Register DOCX parsers
    factory.register(
        DoclingParser,
        formats=[InputFormat.DOCX],
        priority=0,
    )

    logger.info("Parser factory created with Docling (primary) and Marker (fallback)")

    return factory


# =============================================================================
# PARSER PRIORITY STRATEGY
# =============================================================================
#
# For PDF (physics-heavy content):
#   Priority 0: DoclingParser - Best math/code preservation
#   Priority 10: MarkerParser - Good fallback with LLM option
#
# Why this order?
#
# 1. Docling is trained on SynthFormulaNet (math) and SynthCodeNet (code)
#    specifically designed for technical document understanding.
#
# 2. Marker is a good general-purpose converter but may miss some
#    mathematical notation that Docling catches.
#
# 3. If Docling's quality score is below 0.7, we automatically try Marker
#    with LLM enhancement for a second opinion.
#
# For EPUB (technical ebooks):
#   Priority 0: EpubParser - Native EPUB handling with MathML support
#   Priority 10: MarkerParser - Fallback for problematic EPUBs
#
# For LaTeX:
#   Priority 0: LaTeXParser - Preserves equations as-is (they're already LaTeX!)
#
# =============================================================================
