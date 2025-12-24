"""Tests for the IngestionEngine class - batch and directory ingestion."""

from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest

from omni_librarian.core.exceptions import ParsingError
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
)


class TestIngestionBatch:
    """Tests for IngestionEngine batch and directory ingestion."""

    @pytest.fixture
    def engine(self) -> IngestionEngine:
        """Create an ingestion engine instance."""
        config = IngestionConfig(
            quality_threshold=0.7,
            enable_fallback=True,
            use_cache=False,  # Disable cache for simpler batch testing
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
                    content="This is test content.",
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
                text="Test chunk",
                token_count=10,
                metadata=sample_metadata,
            ),
        ]

    @pytest.fixture
    def mock_parser_setup(self, mock_parsed_doc: ParsedDocument) -> tuple[MagicMock, MagicMock]:
        """Create a properly configured mock parser for testing."""
        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.return_value = mock_parsed_doc
        mock_parser.get_identifier.return_value = "docling-2.0"
        mock_parser_cls.return_value = mock_parser
        return mock_parser_cls, mock_parser

    def test_ingest_directory_recursive(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parser_setup: tuple[MagicMock, MagicMock],
        mock_chunks: list[Chunk],
    ) -> None:
        """Test recursive directory ingestion finds files in subdirectories."""
        # Create directory structure
        subdir1 = temp_dir / "subdir1"
        subdir2 = temp_dir / "subdir1" / "subdir2"
        subdir1.mkdir()
        subdir2.mkdir()

        # Create files at different levels
        file1 = temp_dir / "doc1.pdf"
        file2 = subdir1 / "doc2.pdf"
        file3 = subdir2 / "doc3.pdf"

        file1.write_text("content1", encoding="utf-8")
        file2.write_text("content2", encoding="utf-8")
        file3.write_text("content3", encoding="utf-8")

        mock_parser_cls, mock_parser = mock_parser_setup

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", mock_validate),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            # Ingest recursively
            results = list(engine.ingest_directory(temp_dir, recursive=True))

            # Should find all 3 files
            assert len(results) == 3
            result_paths = {r.source_path for r in results}
            assert file1 in result_paths
            assert file2 in result_paths
            assert file3 in result_paths

    def test_ingest_directory_non_recursive(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parser_setup: tuple[MagicMock, MagicMock],
        mock_chunks: list[Chunk],
    ) -> None:
        """Test non-recursive directory ingestion only processes top-level files."""
        # Create directory structure
        subdir = temp_dir / "subdir"
        subdir.mkdir()

        # Create files
        file1 = temp_dir / "doc1.pdf"
        file2 = subdir / "doc2.pdf"

        file1.write_text("content1", encoding="utf-8")
        file2.write_text("content2", encoding="utf-8")

        mock_parser_cls, mock_parser = mock_parser_setup

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", mock_validate),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            # Ingest non-recursively
            results = list(engine.ingest_directory(temp_dir, recursive=False))

            # Should find only top-level file
            assert len(results) == 1
            assert results[0].source_path == file1

    def test_ingest_directory_empty(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
    ) -> None:
        """Test that empty directory returns empty list."""
        results = list(engine.ingest_directory(temp_dir, recursive=True))
        assert len(results) == 0

    def test_ingest_directory_filter_extensions(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parser_setup: tuple[MagicMock, MagicMock],
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test that directory ingestion filters by file extensions."""
        # Create files with different extensions
        pdf_file = temp_dir / "doc.pdf"
        docx_file = temp_dir / "doc.docx"
        txt_file = temp_dir / "doc.txt"
        xyz_file = temp_dir / "doc.xyz"

        pdf_file.write_text("pdf", encoding="utf-8")
        docx_file.write_text("docx", encoding="utf-8")
        txt_file.write_text("txt", encoding="utf-8")
        xyz_file.write_text("xyz", encoding="utf-8")

        mock_parser_cls, mock_parser = mock_parser_setup

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", mock_validate),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            # Ingest with PDF-only filter
            results = list(engine.ingest_directory(temp_dir, recursive=False, extensions={".pdf"}))

            # Should find only PDF file
            assert len(results) == 1
            assert results[0].source_path == pdf_file

    def test_ingest_directory_not_a_directory_error(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
    ) -> None:
        """Test that NotADirectoryError is raised for non-directory paths."""
        # Create a file, not a directory
        not_a_dir = temp_dir / "file.pdf"
        not_a_dir.write_text("content", encoding="utf-8")

        with pytest.raises(NotADirectoryError) as exc_info:
            list(engine.ingest_directory(not_a_dir))

        assert "Not a directory" in str(exc_info.value)

    def test_ingest_directory_permission_error(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parser_setup: tuple[MagicMock, MagicMock],
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test that permission errors are handled gracefully during directory scan."""
        # Create a file that will succeed
        good_file = temp_dir / "good.pdf"
        good_file.write_text("content", encoding="utf-8")

        # Create a file that will fail
        bad_file = temp_dir / "bad.pdf"
        bad_file.write_text("content", encoding="utf-8")

        mock_parser_cls, mock_parser = mock_parser_setup

        # Configure parser to fail for bad_file, succeed for good_file
        def parse_side_effect(path: Path) -> ParsedDocument:
            if path.name == "bad.pdf":
                raise PermissionError("Access denied")
            return mock_parsed_doc

        mock_parser.parse.side_effect = parse_side_effect

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", mock_validate),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            # Should continue processing despite permission error
            results = list(engine.ingest_directory(temp_dir, recursive=False))

            # Only good_file should succeed
            assert len(results) == 1
            assert results[0].source_path == good_file

    def test_ingest_batch_partial_failure(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parser_setup: tuple[MagicMock, MagicMock],
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test batch ingestion where some files succeed and others fail."""
        # Create test files
        file1 = temp_dir / "good1.pdf"
        file2 = temp_dir / "bad.pdf"
        file3 = temp_dir / "good2.pdf"

        file1.write_text("content1", encoding="utf-8")
        file2.write_text("content2", encoding="utf-8")
        file3.write_text("content3", encoding="utf-8")

        mock_parser_cls, mock_parser = mock_parser_setup

        # Configure parser to fail for bad.pdf
        def parse_side_effect(path: Path) -> ParsedDocument:
            if path.name == "bad.pdf":
                raise ParsingError("Corrupt file", details={"path": str(path)})
            return mock_parsed_doc

        mock_parser.parse.side_effect = parse_side_effect

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", mock_validate),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            # Batch ingest
            results = engine.ingest_batch([file1, file2, file3])

            # Should have 2 successful results (file2 failed)
            assert len(results) == 2
            result_paths = {r.source_path for r in results}
            assert file1 in result_paths
            assert file3 in result_paths
            assert file2 not in result_paths

    def test_ingest_batch_all_fail(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
    ) -> None:
        """Test batch ingestion where all files fail returns empty list."""
        # Create test files
        file1 = temp_dir / "fail1.pdf"
        file2 = temp_dir / "fail2.pdf"

        file1.write_text("content1", encoding="utf-8")
        file2.write_text("content2", encoding="utf-8")

        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.side_effect = ParsingError("All parsers failed")
        mock_parser.get_identifier.return_value = "docling-2.0"
        mock_parser_cls.return_value = mock_parser

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
        ):
            # Batch ingest
            results = engine.ingest_batch([file1, file2])

            # Should return empty list
            assert len(results) == 0

    def test_ingest_batch_empty_list(
        self,
        engine: IngestionEngine,
    ) -> None:
        """Test that batch ingestion with empty list returns empty results."""
        results = engine.ingest_batch([])
        assert len(results) == 0

    def test_ingest_batch_mixed_formats(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parser_setup: tuple[MagicMock, MagicMock],
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test batch ingestion with mixed file formats."""
        # Create different format files
        pdf_file = temp_dir / "doc.pdf"
        docx_file = temp_dir / "doc.docx"

        pdf_file.write_text("pdf content", encoding="utf-8")
        docx_file.write_text("docx content", encoding="utf-8")

        mock_parser_cls, mock_parser = mock_parser_setup

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        # Mock detector to return appropriate format
        def detect_side_effect(path: Path) -> InputFormat:
            if path.suffix == ".pdf":
                return InputFormat.PDF
            elif path.suffix == ".docx":
                return InputFormat.DOCX
            return InputFormat.PDF

        with (
            patch.dict(
                engine.PARSER_REGISTRY,
                {InputFormat.PDF: [mock_parser_cls], InputFormat.DOCX: [mock_parser_cls]},
            ),
            patch.object(engine._detector, "detect", side_effect=detect_side_effect),
            patch.object(engine._validator, "validate", mock_validate),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            results = engine.ingest_batch([pdf_file, docx_file])

            # Both should succeed
            assert len(results) == 2
            result_paths = {r.source_path for r in results}
            assert pdf_file in result_paths
            assert docx_file in result_paths

    def test_ingest_directory_with_hidden_files(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parser_setup: tuple[MagicMock, MagicMock],
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test directory ingestion handles hidden files properly."""
        # Create regular and hidden files
        regular_file = temp_dir / "regular.pdf"
        hidden_file = temp_dir / ".hidden.pdf"

        regular_file.write_text("regular", encoding="utf-8")
        hidden_file.write_text("hidden", encoding="utf-8")

        mock_parser_cls, mock_parser = mock_parser_setup

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", mock_validate),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            results = list(engine.ingest_directory(temp_dir, recursive=False))

            # Both files should be processed (glob pattern includes hidden files)
            assert len(results) == 2

    def test_ingest_batch_preserves_order(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parser_setup: tuple[MagicMock, MagicMock],
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test that batch ingestion preserves input order for successful files."""
        # Create files
        file1 = temp_dir / "a.pdf"
        file2 = temp_dir / "b.pdf"
        file3 = temp_dir / "c.pdf"

        file1.write_text("content1", encoding="utf-8")
        file2.write_text("content2", encoding="utf-8")
        file3.write_text("content3", encoding="utf-8")

        mock_parser_cls, mock_parser = mock_parser_setup

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", mock_validate),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            # Batch ingest in specific order
            input_order = [file3, file1, file2]
            results = engine.ingest_batch(input_order)

            # Results should be in same order as input
            assert len(results) == 3
            assert results[0].source_path == file3
            assert results[1].source_path == file1
            assert results[2].source_path == file2

    def test_ingest_directory_case_insensitive_extensions(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        mock_parser_setup: tuple[MagicMock, MagicMock],
        mock_parsed_doc: ParsedDocument,
        mock_chunks: list[Chunk],
    ) -> None:
        """Test directory ingestion handles case-insensitive file extensions."""
        # Create files with different names but mixed case extensions
        # Note: On Windows, filesystems are case-insensitive, so we use different filenames
        lower_file = temp_dir / "doc1.pdf"
        upper_file = temp_dir / "doc2.PDF"
        mixed_file = temp_dir / "doc3.Pdf"

        lower_file.write_text("lower", encoding="utf-8")
        upper_file.write_text("upper", encoding="utf-8")
        mixed_file.write_text("mixed", encoding="utf-8")

        mock_parser_cls, mock_parser = mock_parser_setup

        mock_validate = Mock()
        mock_validate.return_value.is_acceptable = True

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(engine._validator, "validate", mock_validate),
            patch.object(engine._chunker, "chunk", return_value=mock_chunks),
        ):
            results = list(engine.ingest_directory(temp_dir, recursive=False, extensions={".pdf"}))

            # All three should be found (case-insensitive matching)
            assert len(results) == 3
