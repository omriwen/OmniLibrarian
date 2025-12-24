"""Tests for the IngestionEngine class - single file ingestion."""

import hashlib
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest

from omni_librarian.core.exceptions import IngestionError, ParsingError
from omni_librarian.core.models import (
    Chunk,
    ContentBlock,
    DocumentMetadata,
    InputFormat,
    ParsedDocument,
    ParserStatus,
)
from omni_librarian.ingestion.engine import (
    IngestionConfig,
    IngestionEngine,
    IngestionResult,
)
from omni_librarian.ingestion.validation.quality import QualityReport


class TestIngestionEngine:
    """Tests for IngestionEngine single file ingestion."""

    @pytest.fixture
    def engine(self) -> IngestionEngine:
        """Create an ingestion engine instance."""
        config = IngestionConfig(
            quality_threshold=0.7,
            enable_fallback=True,
            use_cache=True,
        )
        return IngestionEngine(config)

    @pytest.fixture
    def mock_parsed_doc(self, sample_metadata: DocumentMetadata) -> ParsedDocument:
        """Create a mock parsed document."""
        return ParsedDocument(
            metadata=sample_metadata,
            content_blocks=[
                ContentBlock(
                    block_id="h1",
                    block_type="heading",
                    content="Test Document",
                ),
                ContentBlock(
                    block_id="p1",
                    block_type="text",
                    content="This is test content with sufficient length for quality scoring.",
                ),
            ],
            raw_markdown="# Test Document\n\nThis is test content.",
            quality_score=0.85,
            status=ParserStatus.SUCCESS,
            parser_used="test-parser",
        )

    @pytest.fixture
    def mock_chunks(self, sample_metadata: DocumentMetadata) -> list[Chunk]:
        """Create mock chunks."""
        return [
            Chunk(
                id="chunk-1",
                text="Test chunk 1",
                token_count=10,
                metadata=sample_metadata,
            ),
            Chunk(
                id="chunk-2",
                text="Test chunk 2",
                token_count=10,
                metadata=sample_metadata,
            ),
        ]

    @pytest.fixture
    def mock_quality_report_good(self) -> QualityReport:
        """Create a quality report that passes validation."""
        report = Mock(spec=QualityReport)
        report.is_acceptable = True
        report.overall_score = 0.85
        return report

    @pytest.fixture
    def mock_quality_report_bad(self) -> QualityReport:
        """Create a quality report that fails validation."""
        report = Mock(spec=QualityReport)
        report.is_acceptable = False
        report.overall_score = 0.5
        return report

    @patch("omni_librarian.ingestion.parsers.docling_parser.DoclingParser")
    def test_successful_ingestion_single_file(
        self,
        mock_docling_parser_cls: Mock,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
        mock_quality_report_good: QualityReport,
    ) -> None:
        """Test successful ingestion of a single PDF file."""
        # Create a test PDF file
        test_pdf = temp_dir / "test.pdf"
        test_pdf.write_text("fake pdf content", encoding="utf-8")

        # Configure mock parser
        mock_parser = MagicMock()
        mock_parser.parse.return_value = mock_parsed_doc
        mock_parser.get_identifier.return_value = "docling-2.0"
        mock_docling_parser_cls.return_value = mock_parser

        # Patch the parser registry to use our mock
        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_docling_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", return_value=mock_quality_report_good),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            # Perform ingestion
            result = engine.ingest(test_pdf)

            # Assertions
            assert isinstance(result, IngestionResult)
            assert result.source_path == test_pdf
            assert len(result.chunks) == 2
            assert result.parser_used == "docling-2.0"
            assert result.fallback_used is False
            assert result.quality_score == 0.85
            assert result.parsed_document == mock_parsed_doc

    def test_parser_fallback_chain(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
        mock_quality_report_bad: QualityReport,
        mock_quality_report_good: QualityReport,
    ) -> None:
        """Test that Marker is used when Docling fails or produces low quality."""
        test_pdf = temp_dir / "test.pdf"
        test_pdf.write_text("fake pdf content", encoding="utf-8")

        # Create a better document for the fallback parser
        fallback_doc = ParsedDocument(
            metadata=mock_parsed_doc.metadata,
            content_blocks=mock_parsed_doc.content_blocks,
            raw_markdown=mock_parsed_doc.raw_markdown,
            quality_score=0.9,
            status=ParserStatus.SUCCESS,
            parser_used="marker",
        )

        # Configure Docling parser to return low quality
        mock_docling_cls = MagicMock()
        mock_docling = MagicMock()
        mock_docling.parse.return_value = mock_parsed_doc
        mock_docling.get_identifier.return_value = "docling-2.0"
        mock_docling_cls.return_value = mock_docling

        # Configure Marker parser to return good quality
        mock_marker_cls = MagicMock()
        mock_marker = MagicMock()
        mock_marker.parse.return_value = fallback_doc
        mock_marker.get_identifier.return_value = "marker-1.0"
        mock_marker_cls.return_value = mock_marker

        with (
            patch.dict(
                engine.PARSER_REGISTRY,
                {InputFormat.PDF: [mock_docling_cls, mock_marker_cls]},
            ),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
            patch.object(
                engine._validator,
                "validate",
                side_effect=[mock_quality_report_bad, mock_quality_report_good],
            ),
        ):
            result = engine.ingest(test_pdf)

            # Assertions
            assert result.parser_used == "marker-1.0"
            assert result.fallback_used is True
            assert result.quality_score == 0.9

    def test_quality_threshold_boundary(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test that a document with score exactly at 0.7 is accepted."""
        test_pdf = temp_dir / "test.pdf"
        test_pdf.write_text("fake pdf content", encoding="utf-8")

        # Create document with exact threshold quality
        boundary_doc = ParsedDocument(
            metadata=mock_parsed_doc.metadata,
            content_blocks=mock_parsed_doc.content_blocks,
            raw_markdown=mock_parsed_doc.raw_markdown,
            quality_score=0.7,
            status=ParserStatus.SUCCESS,
            parser_used="docling-2.0",
        )

        # Quality report at boundary
        boundary_report = Mock(spec=QualityReport)
        boundary_report.is_acceptable = True
        boundary_report.overall_score = 0.7

        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.return_value = boundary_doc
        mock_parser.get_identifier.return_value = "docling-2.0"
        mock_parser_cls.return_value = mock_parser

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", return_value=boundary_report),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            result = engine.ingest(test_pdf)

            # Should accept document at exact threshold
            assert result.quality_score == 0.7
            assert result.fallback_used is False

    def test_cache_hit_returns_cached(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test that cached results are returned on subsequent reads."""
        test_pdf = temp_dir / "test.pdf"
        test_pdf.write_text("fake pdf content", encoding="utf-8")

        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.return_value = mock_parsed_doc
        mock_parser.get_identifier.return_value = "docling-2.0"
        mock_parser_cls.return_value = mock_parser

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
            patch.object(engine._validator, "validate", mock_validate),
        ):
            # First ingestion
            result1 = engine.ingest(test_pdf)
            assert mock_parser.parse.call_count == 1

            # Second ingestion should use cache
            result2 = engine.ingest(test_pdf)
            assert mock_parser.parse.call_count == 1  # Still 1, not 2
            assert result2.parser_used == "cached"

    def test_cache_invalidation_on_modification(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test that cache is invalidated when file is modified."""
        test_pdf = temp_dir / "test.pdf"
        test_pdf.write_text("fake pdf content v1", encoding="utf-8")

        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.return_value = mock_parsed_doc
        mock_parser.get_identifier.return_value = "docling-2.0"
        mock_parser_cls.return_value = mock_parser

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
            patch.object(engine._validator, "validate", mock_validate),
        ):
            # First ingestion
            result1 = engine.ingest(test_pdf)
            assert mock_parser.parse.call_count == 1

            # Modify file (change content triggers new mtime)
            import time

            time.sleep(0.01)  # Ensure mtime changes
            test_pdf.write_text("fake pdf content v2 modified", encoding="utf-8")

            # Second ingestion should re-parse due to file modification
            result2 = engine.ingest(test_pdf)
            assert mock_parser.parse.call_count == 2  # Re-parsed

    def test_cache_key_generation(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
    ) -> None:
        """Test that cache keys are generated consistently using MD5."""
        test_file = temp_dir / "test.pdf"
        test_file.write_text("content", encoding="utf-8")

        # Generate cache key
        cache_key1 = engine._get_cache_key(test_file)

        # Verify it's a valid MD5 hash (32 hex characters)
        assert len(cache_key1) == 32
        assert all(c in "0123456789abcdef" for c in cache_key1)

        # Generate again, should be identical
        cache_key2 = engine._get_cache_key(test_file)
        assert cache_key1 == cache_key2

        # Verify cache key includes path, mtime, and size
        stat = test_file.stat()
        expected_data = f"{test_file.resolve()}:{stat.st_mtime}:{stat.st_size}"
        expected_key = hashlib.md5(expected_data.encode()).hexdigest()
        assert cache_key1 == expected_key

    def test_all_parsers_fail(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
    ) -> None:
        """Test graceful error handling when all parsers fail."""
        test_pdf = temp_dir / "corrupt.pdf"
        test_pdf.write_text("corrupted file", encoding="utf-8")

        with (
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch("omni_librarian.ingestion.engine.DoclingParser") as mock_docling_cls,
            patch("omni_librarian.ingestion.engine.MarkerParser") as mock_marker_cls,
        ):
            # Both parsers raise errors
            mock_docling = MagicMock()
            mock_docling.parse.side_effect = ParsingError(
                "Docling failed", details={"reason": "corrupt"}
            )
            mock_docling.get_identifier.return_value = "docling-2.0"
            mock_docling_cls.return_value = mock_docling

            mock_marker = MagicMock()
            mock_marker.parse.side_effect = ParsingError(
                "Marker failed", details={"reason": "corrupt"}
            )
            mock_marker.get_identifier.return_value = "marker-1.0"
            mock_marker_cls.return_value = mock_marker

            # Should raise IngestionError
            with pytest.raises(IngestionError) as exc_info:
                engine.ingest(test_pdf)

            assert "All parsers failed" in str(exc_info.value)
            assert "corrupt.pdf" in str(exc_info.value)

    def test_unsupported_format_error(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
    ) -> None:
        """Test clear error message for unsupported file formats."""
        test_file = temp_dir / "unsupported.xyz"
        test_file.write_text("unknown format", encoding="utf-8")

        # Mock detector to return an unsupported format
        unsupported_format = Mock()
        unsupported_format.value = "xyz"

        with patch.object(engine._detector, "detect", return_value=unsupported_format):
            with pytest.raises(IngestionError) as exc_info:
                engine.ingest(test_file)

            error = exc_info.value
            assert "No parser available for format" in error.message
            assert "xyz" in error.message

    def test_file_not_found_error(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
    ) -> None:
        """Test that FileNotFoundError is raised for non-existent files."""
        nonexistent_file = temp_dir / "does_not_exist.pdf"

        with pytest.raises(FileNotFoundError) as exc_info:
            engine.ingest(nonexistent_file)

        assert "Source file not found" in str(exc_info.value)
        assert "does_not_exist.pdf" in str(exc_info.value)

    def test_clear_cache(
        self,
        engine: IngestionEngine,
    ) -> None:
        """Test cache clearing functionality."""
        # Manually populate cache
        engine._cache["key1"] = Mock(spec=ParsedDocument)
        engine._cache["key2"] = Mock(spec=ParsedDocument)
        engine._cache["key3"] = Mock(spec=ParsedDocument)

        assert len(engine._cache) == 3

        # Clear cache
        count = engine.clear_cache()

        assert count == 3
        assert len(engine._cache) == 0

    def test_get_supported_formats(
        self,
        engine: IngestionEngine,
    ) -> None:
        """Test that supported formats are returned correctly."""
        formats = engine.get_supported_formats()

        assert isinstance(formats, list)
        assert "pdf" in formats
        assert "docx" in formats

    def test_cache_disabled(
        self,
        temp_dir: Path,
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test that caching can be disabled via configuration."""
        config = IngestionConfig(use_cache=False)
        engine = IngestionEngine(config)

        test_pdf = temp_dir / "test.pdf"
        test_pdf.write_text("fake pdf content", encoding="utf-8")

        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.return_value = mock_parsed_doc
        mock_parser.get_identifier.return_value = "docling-2.0"
        mock_parser_cls.return_value = mock_parser

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
            patch.object(engine._validator, "validate", mock_validate),
        ):
            # First ingestion
            result1 = engine.ingest(test_pdf)
            assert mock_parser.parse.call_count == 1

            # Second ingestion should NOT use cache
            result2 = engine.ingest(test_pdf)
            assert mock_parser.parse.call_count == 2  # Re-parsed
            assert result2.parser_used == "docling-2.0"  # Not "cached"

    def test_fallback_disabled(
        self,
        temp_dir: Path,
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
        mock_quality_report_bad: QualityReport,
    ) -> None:
        """Test that fallback can be disabled via configuration."""
        config = IngestionConfig(enable_fallback=False, quality_threshold=0.7)
        engine = IngestionEngine(config)

        test_pdf = temp_dir / "test.pdf"
        test_pdf.write_text("fake pdf content", encoding="utf-8")

        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.return_value = mock_parsed_doc
        mock_parser.get_identifier.return_value = "docling-2.0"
        mock_parser_cls.return_value = mock_parser

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", return_value=mock_quality_report_bad),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            # Should accept low quality result without trying fallback
            result = engine.ingest(test_pdf)

            assert result.parser_used == "docling-2.0"
            assert result.fallback_used is False
