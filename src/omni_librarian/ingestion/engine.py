"""
Ingestion engine that orchestrates the document processing pipeline.

The engine coordinates:
1. Format detection
2. Parsing with fallback
3. Quality validation
4. Smart chunking
5. Caching (optional)

This is the main entry point for ingesting documents into the system.
"""

import hashlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from loguru import logger

from omni_librarian.core.exceptions import IngestionError, ParsingError
from omni_librarian.core.models import (
    Chunk,
    InputFormat,
    ParsedDocument,
)
from omni_librarian.ingestion.chunking import ChunkerConfig, SmartChunker
from omni_librarian.ingestion.parsers.base import ParserConfig
from omni_librarian.ingestion.parsers.detection import FormatDetector
from omni_librarian.ingestion.parsers.docling_parser import DoclingParser
from omni_librarian.ingestion.parsers.marker_parser import MarkerParser
from omni_librarian.ingestion.validation.quality import QualityValidator


@dataclass
class IngestionResult:
    """
    Result of ingesting a single document.

    Attributes
    ----------
    source_path : Path
        Path to the original document.
    chunks : list[Chunk]
        Extracted chunks ready for embedding.
    parsed_document : ParsedDocument
        The full parsed document.
    parser_used : str
        Name of the parser that was used.
    fallback_used : bool
        Whether fallback parser was needed.
    quality_score : float
        Quality score of the parse (0-1).
    """

    source_path: Path
    chunks: list[Chunk]
    parsed_document: ParsedDocument
    parser_used: str
    fallback_used: bool = False
    quality_score: float = 1.0
    warnings: list[str] = field(default_factory=list)


@dataclass
class IngestionConfig:
    """
    Configuration for the ingestion engine.

    Attributes
    ----------
    parser_config : ParserConfig
        Configuration for document parsers.
    chunker_config : ChunkerConfig
        Configuration for text chunking.
    quality_threshold : float
        Minimum quality score to accept parsing (0-1).
    enable_fallback : bool
        Whether to try fallback parser on quality failure.
    use_cache : bool
        Whether to cache parsed documents.
    """

    parser_config: ParserConfig = field(default_factory=ParserConfig)
    chunker_config: ChunkerConfig = field(default_factory=ChunkerConfig)
    quality_threshold: float = 0.7
    enable_fallback: bool = True
    use_cache: bool = True


class IngestionEngine:
    """
    Main ingestion orchestrator for document processing.

    The engine handles the complete pipeline from raw documents to
    embedding-ready chunks, with automatic quality validation and
    parser fallback.

    Examples
    --------
    >>> engine = IngestionEngine()
    >>> result = engine.ingest(Path("physics_textbook.pdf"))
    >>> print(f"Created {len(result.chunks)} chunks")

    >>> # Batch ingestion
    >>> for result in engine.ingest_directory(Path("./papers")):
    ...     print(f"{result.source_path.name}: {len(result.chunks)} chunks")
    """

    # Parser priority by format
    PARSER_REGISTRY: dict[InputFormat, list[type]] = {
        InputFormat.PDF: [DoclingParser, MarkerParser],
        InputFormat.DOCX: [DoclingParser, MarkerParser],
    }

    def __init__(self, config: IngestionConfig | None = None) -> None:
        """
        Initialize the ingestion engine.

        Parameters
        ----------
        config : IngestionConfig | None
            Engine configuration. Uses defaults if None.
        """
        self.config = config or IngestionConfig()
        self._detector = FormatDetector()
        self._validator = QualityValidator()
        self._chunker = SmartChunker(self.config.chunker_config)
        self._cache: dict[str, ParsedDocument] = {}

        logger.info(
            f"IngestionEngine initialized "
            f"(quality_threshold={self.config.quality_threshold}, "
            f"fallback={self.config.enable_fallback})"
        )

    def ingest(self, source: Path) -> IngestionResult:
        """
        Ingest a single document.

        Parameters
        ----------
        source : Path
            Path to the document to ingest.

        Returns
        -------
        IngestionResult
            Result containing chunks and metadata.

        Raises
        ------
        FileNotFoundError
            If source file doesn't exist.
        IngestionError
            If ingestion fails after all attempts.
        """
        source = Path(source)
        if not source.exists():
            raise FileNotFoundError(f"Source file not found: {source}")

        logger.info(f"Ingesting: {source.name}")

        # Check cache
        if self.config.use_cache:
            cache_key = self._get_cache_key(source)
            if cache_key in self._cache:
                logger.debug(f"Using cached parse for {source.name}")
                cached_doc = self._cache[cache_key]
                return self._finalize_ingestion(source, cached_doc, "cached", False)

        # Detect format
        format_type = self._detector.detect(source)
        logger.debug(f"Detected format: {format_type.value}")

        # Get parser chain for format
        parser_chain = self._get_parser_chain(format_type)
        if not parser_chain:
            raise IngestionError(
                f"No parser available for format: {format_type.value}",
                details={"source": str(source)},
            )

        # Try parsers in order
        parsed_doc: ParsedDocument | None = None
        parser_used = ""
        fallback_used = False
        errors: list[tuple[str, str]] = []

        for i, parser_cls in enumerate(parser_chain):
            parser = parser_cls(self.config.parser_config)
            parser_name = parser.get_identifier()

            try:
                logger.info(f"Attempting parse with {parser_name}")
                result = parser.parse(source)

                # Validate quality
                report = self._validator.validate(result)

                if report.is_acceptable or not self.config.enable_fallback:
                    parsed_doc = result
                    parser_used = parser_name
                    fallback_used = i > 0
                    break

                logger.warning(
                    f"{parser_name} quality below threshold: "
                    f"{report.overall_score:.2f} < {self.config.quality_threshold}"
                )

                # Keep as best so far
                if parsed_doc is None or result.quality_score > parsed_doc.quality_score:
                    parsed_doc = result
                    parser_used = parser_name
                    fallback_used = i > 0

            except ParsingError as e:
                logger.warning(f"Parser {parser_name} failed: {e.message}")
                errors.append((parser_name, str(e)))

            except Exception as e:
                logger.error(f"Unexpected error with {parser_name}: {e}")
                errors.append((parser_name, str(e)))

        # Check if we got a result
        if parsed_doc is None:
            raise IngestionError(
                f"All parsers failed for {source.name}",
                details={"errors": errors},
            )

        # Cache the result
        if self.config.use_cache:
            cache_key = self._get_cache_key(source)
            self._cache[cache_key] = parsed_doc

        return self._finalize_ingestion(source, parsed_doc, parser_used, fallback_used)

    def ingest_directory(
        self,
        directory: Path,
        recursive: bool = True,
        extensions: set[str] | None = None,
    ) -> Iterator[IngestionResult]:
        """
        Ingest all documents in a directory.

        Parameters
        ----------
        directory : Path
            Directory to scan.
        recursive : bool
            Whether to scan subdirectories.
        extensions : set[str] | None
            File extensions to process. If None, uses all supported formats.

        Yields
        ------
        IngestionResult
            Result for each successfully processed document.
        """
        directory = Path(directory)
        if not directory.is_dir():
            raise NotADirectoryError(f"Not a directory: {directory}")

        # Get supported extensions
        if extensions is None:
            extensions = {".pdf", ".docx", ".epub", ".md", ".tex", ".txt", ".html"}

        # Collect files
        pattern = "**/*" if recursive else "*"
        files = [f for f in directory.glob(pattern) if f.suffix.lower() in extensions]

        logger.info(f"Found {len(files)} files to ingest in {directory}")

        for file_path in files:
            try:
                yield self.ingest(file_path)
            except Exception as e:
                logger.error(f"Failed to ingest {file_path}: {e}")
                continue

    def ingest_batch(self, sources: list[Path]) -> list[IngestionResult]:
        """
        Ingest a batch of documents.

        Parameters
        ----------
        sources : list[Path]
            List of file paths to ingest.

        Returns
        -------
        list[IngestionResult]
            Results for successfully processed documents.
        """
        results = []
        for source in sources:
            try:
                result = self.ingest(source)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to ingest {source}: {e}")
                continue

        return results

    def _get_parser_chain(self, format_type: InputFormat) -> list[type]:
        """Get ordered list of parsers for a format."""
        return self.PARSER_REGISTRY.get(format_type, [])

    def _get_cache_key(self, source: Path) -> str:
        """Generate cache key from file path and modification time."""
        stat = source.stat()
        key_data = f"{source.resolve()}:{stat.st_mtime}:{stat.st_size}"
        return hashlib.md5(key_data.encode()).hexdigest()

    def _finalize_ingestion(
        self,
        source: Path,
        parsed_doc: ParsedDocument,
        parser_used: str,
        fallback_used: bool,
    ) -> IngestionResult:
        """Finalize ingestion by chunking the parsed document."""
        # Chunk the document
        chunks = self._chunker.chunk(parsed_doc)

        logger.info(
            f"Ingestion complete: {source.name} -> "
            f"{len(chunks)} chunks (parser={parser_used}, "
            f"quality={parsed_doc.quality_score:.2f})"
        )

        return IngestionResult(
            source_path=source,
            chunks=chunks,
            parsed_document=parsed_doc,
            parser_used=parser_used,
            fallback_used=fallback_used,
            quality_score=parsed_doc.quality_score,
            warnings=parsed_doc.warnings,
        )

    def clear_cache(self) -> int:
        """
        Clear the parsing cache.

        Returns
        -------
        int
            Number of cached items cleared.
        """
        count = len(self._cache)
        self._cache.clear()
        logger.debug(f"Cleared {count} cached documents")
        return count

    def get_supported_formats(self) -> list[str]:
        """
        Get list of supported file formats.

        Returns
        -------
        list[str]
            Supported file extensions.
        """
        return [fmt.value for fmt in self.PARSER_REGISTRY]


# Convenience function for simple usage
def ingest_document(source: Path | str, **kwargs) -> IngestionResult:
    """
    Ingest a single document with default settings.

    Parameters
    ----------
    source : Path | str
        Path to the document.
    **kwargs
        Additional arguments passed to IngestionConfig.

    Returns
    -------
    IngestionResult
        Ingestion result with chunks.

    Examples
    --------
    >>> result = ingest_document("paper.pdf")
    >>> print(f"Extracted {len(result.chunks)} chunks")
    """
    config = IngestionConfig(**kwargs) if kwargs else None
    engine = IngestionEngine(config)
    return engine.ingest(Path(source))
