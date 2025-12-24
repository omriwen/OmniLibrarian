"""End-to-end integration tests for the complete ingestion pipeline."""

from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

import pytest

from omni_librarian.core.models import (
    Chunk,
    ContentBlock,
    DocumentMetadata,
    InputFormat,
    ParsedDocument,
    ParserStatus,
)
from omni_librarian.ingestion.engine import IngestionConfig, IngestionEngine
from omni_librarian.ingestion.validation.quality import QualityReport


class TestIngestionE2E:
    """End-to-end tests for complete document ingestion pipeline."""

    @pytest.fixture
    def engine(self) -> IngestionEngine:
        """Create an ingestion engine with default config."""
        config = IngestionConfig(
            quality_threshold=0.7,
            enable_fallback=True,
            use_cache=False,  # Disable cache for clearer test scenarios
        )
        return IngestionEngine(config)

    @pytest.fixture
    def mock_markdown_parsed_doc(self, temp_dir: Path) -> ParsedDocument:
        """Create a realistic parsed document from markdown."""
        metadata = DocumentMetadata(
            source_path=str(temp_dir / "sample.md"),
            source_type=InputFormat.MARKDOWN,
            file_hash="md5hash",
            file_size_bytes=1024,
            title="Sample Markdown Document",
            word_count=150,
            equation_count=2,
            code_block_count=1,
        )

        content_blocks = [
            ContentBlock(
                block_id="h1",
                block_type="heading",
                content="# Quantum Mechanics",
            ),
            ContentBlock(
                block_id="p1",
                block_type="text",
                content="The Schrödinger equation describes quantum systems.",
                section_path=["Quantum Mechanics"],
            ),
            ContentBlock(
                block_id="eq1",
                block_type="equation",
                content=r"$$i\hbar\frac{\partial\Psi}{\partial t} = \hat{H}\Psi$$",
                section_path=["Quantum Mechanics"],
                is_inline=False,
            ),
            ContentBlock(
                block_id="code1",
                block_type="code",
                content="```python\ndef solve_schrodinger(H):\n    return eigh(H)\n```",
                section_path=["Quantum Mechanics"],
                language="python",
            ),
        ]

        return ParsedDocument(
            metadata=metadata,
            content_blocks=content_blocks,
            raw_markdown="\n\n".join(b.content for b in content_blocks),
            quality_score=0.95,
            status=ParserStatus.SUCCESS,
            parser_used="markdown-parser",
        )

    def test_ingest_markdown_file_e2e(
        self,
        engine: IngestionEngine,
        sample_markdown_file: Path,
        mock_markdown_parsed_doc: ParsedDocument,
    ) -> None:
        """
        Test complete pipeline: Markdown file -> parse -> chunk -> ready for storage.

        This tests the happy path where a markdown file is successfully parsed
        and chunked into embedding-ready chunks.
        """
        # Mock the parser to return our parsed document
        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.return_value = mock_markdown_parsed_doc
        mock_parser.get_identifier.return_value = "markdown-parser"
        mock_parser_cls.return_value = mock_parser

        # Mock quality validation to pass
        mock_quality_report = Mock(spec=QualityReport)
        mock_quality_report.is_acceptable = True
        mock_quality_report.overall_score = 0.95

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.MARKDOWN: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.MARKDOWN),
            patch.object(engine._validator, "validate", return_value=mock_quality_report),
        ):
            # Execute the full pipeline
            result = engine.ingest(sample_markdown_file)

            # Verify the result
            assert result.source_path == sample_markdown_file
            assert len(result.chunks) > 0
            assert result.parser_used == "markdown-parser"
            assert result.fallback_used is False
            assert result.quality_score == 0.95

            # Verify chunks have correct structure for storage
            for chunk in result.chunks:
                assert isinstance(chunk, Chunk)
                assert chunk.id  # Has ID
                assert chunk.text  # Has text content
                assert chunk.token_count > 0  # Token count calculated
                assert chunk.metadata == mock_markdown_parsed_doc.metadata
                # Chunks should detect special content
                if "$$" in chunk.text:
                    assert chunk.contains_math
                if "```" in chunk.text:
                    assert chunk.contains_code

    def test_ingest_with_fallback_e2e(
        self,
        engine: IngestionEngine,
        sample_pdf_with_math: Path,
    ) -> None:
        """
        Test fallback scenario: Primary parser fails -> fallback succeeds.

        This simulates the case where Docling produces low quality output
        but Marker succeeds.
        """
        # Create metadata for PDF
        metadata = DocumentMetadata(
            source_path=str(sample_pdf_with_math),
            source_type=InputFormat.PDF,
            file_hash="pdfhash",
            file_size_bytes=2048,
            title="Math Document",
        )

        # Docling result: Low quality
        docling_doc = ParsedDocument(
            metadata=metadata,
            content_blocks=[
                ContentBlock(
                    block_id="garbled",
                    block_type="text",
                    content="asdfghjklqwertyuiopzxcvbnm" * 10,  # Garbled text
                )
            ],
            raw_markdown="asdfghjklqwertyuiopzxcvbnm" * 10,
            quality_score=0.3,
            status=ParserStatus.SUCCESS,
            parser_used="docling-2.0",
        )

        # Marker result: High quality
        marker_doc = ParsedDocument(
            metadata=metadata,
            content_blocks=[
                ContentBlock(
                    block_id="eq1",
                    block_type="equation",
                    content=r"$$E = mc^2$$",
                ),
                ContentBlock(
                    block_id="p1",
                    block_type="text",
                    content="This is the famous mass-energy equivalence.",
                ),
            ],
            raw_markdown="$$E = mc^2$$\n\nThis is the famous mass-energy equivalence.",
            quality_score=0.9,
            status=ParserStatus.SUCCESS,
            parser_used="marker-1.0",
        )

        # Mock parsers
        mock_docling_cls = MagicMock()
        mock_docling = MagicMock()
        mock_docling.parse.return_value = docling_doc
        mock_docling.get_identifier.return_value = "docling-2.0"
        mock_docling_cls.return_value = mock_docling

        mock_marker_cls = MagicMock()
        mock_marker = MagicMock()
        mock_marker.parse.return_value = marker_doc
        mock_marker.get_identifier.return_value = "marker-1.0"
        mock_marker_cls.return_value = mock_marker

        # Mock quality validation: docling fails, marker passes
        mock_quality_bad = Mock(spec=QualityReport)
        mock_quality_bad.is_acceptable = False
        mock_quality_bad.overall_score = 0.3

        mock_quality_good = Mock(spec=QualityReport)
        mock_quality_good.is_acceptable = True
        mock_quality_good.overall_score = 0.9

        with (
            patch.dict(
                engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_docling_cls, mock_marker_cls]}
            ),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
            patch.object(
                engine._validator,
                "validate",
                side_effect=[mock_quality_bad, mock_quality_good],
            ),
        ):
            # Execute pipeline with fallback
            result = engine.ingest(sample_pdf_with_math)

            # Verify fallback was used
            assert result.parser_used == "marker-1.0"
            assert result.fallback_used is True
            assert result.quality_score == 0.9
            assert len(result.chunks) > 0

            # Verify both parsers were called
            assert mock_docling.parse.call_count == 1
            assert mock_marker.parse.call_count == 1

            # Verify chunks came from marker result
            all_text = " ".join(c.text for c in result.chunks)
            assert "E = mc^2" in all_text or "E=mc^2" in all_text.replace(" ", "")

    def test_ingest_directory_e2e(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
    ) -> None:
        """
        Test directory ingestion: Multiple files processed in batch.

        Creates a directory with multiple markdown files and verifies
        all are processed correctly.
        """
        # Create multiple markdown files
        file1 = temp_dir / "doc1.md"
        file1.write_text("# Document 1\n\nContent for document 1.", encoding="utf-8")

        file2 = temp_dir / "doc2.md"
        file2.write_text("# Document 2\n\nContent for document 2.", encoding="utf-8")

        file3 = temp_dir / "doc3.md"
        file3.write_text("# Document 3\n\nContent for document 3.", encoding="utf-8")

        # Mock parser for markdown
        def create_mock_parsed_doc(source_path: Path) -> ParsedDocument:
            content = source_path.read_text(encoding="utf-8")
            metadata = DocumentMetadata(
                source_path=str(source_path),
                source_type=InputFormat.MARKDOWN,
                file_hash=f"hash_{source_path.name}",
                file_size_bytes=len(content),
                title=source_path.stem,
            )
            return ParsedDocument(
                metadata=metadata,
                content_blocks=[
                    ContentBlock(
                        block_id="h1",
                        block_type="heading",
                        content=content.split("\n")[0],
                    ),
                    ContentBlock(
                        block_id="p1",
                        block_type="text",
                        content=content.split("\n\n")[1] if len(content.split("\n\n")) > 1 else "",
                    ),
                ],
                raw_markdown=content,
                quality_score=0.9,
                status=ParserStatus.SUCCESS,
                parser_used="markdown-parser",
            )

        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.side_effect = create_mock_parsed_doc
        mock_parser.get_identifier.return_value = "markdown-parser"
        mock_parser_cls.return_value = mock_parser

        mock_quality_report = Mock(spec=QualityReport)
        mock_quality_report.is_acceptable = True
        mock_quality_report.overall_score = 0.9

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.MARKDOWN: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.MARKDOWN),
            patch.object(engine._validator, "validate", return_value=mock_quality_report),
        ):
            # Ingest directory
            results = list(engine.ingest_directory(temp_dir, recursive=False))

            # Verify all files were processed
            assert len(results) == 3

            # Verify each result
            source_names = {r.source_path.name for r in results}
            assert source_names == {"doc1.md", "doc2.md", "doc3.md"}

            for result in results:
                assert len(result.chunks) > 0
                assert result.parser_used == "markdown-parser"
                assert result.quality_score == 0.9

    def test_ingest_with_chunk_metadata_preservation(
        self,
        engine: IngestionEngine,
        sample_markdown_file: Path,
        mock_markdown_parsed_doc: ParsedDocument,
    ) -> None:
        """
        Test that chunk metadata is correctly preserved through the pipeline.

        Verifies that chunks maintain references to source document metadata
        and section hierarchies.
        """
        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.return_value = mock_markdown_parsed_doc
        mock_parser.get_identifier.return_value = "markdown-parser"
        mock_parser_cls.return_value = mock_parser

        mock_quality_report = Mock(spec=QualityReport)
        mock_quality_report.is_acceptable = True
        mock_quality_report.overall_score = 0.95

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.MARKDOWN: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.MARKDOWN),
            patch.object(engine._validator, "validate", return_value=mock_quality_report),
        ):
            result = engine.ingest(sample_markdown_file)

            # Verify metadata preservation
            for chunk in result.chunks:
                # Chunk should have reference to document metadata
                assert chunk.metadata.source_path == str(sample_markdown_file)
                assert chunk.metadata.source_type == InputFormat.MARKDOWN
                assert chunk.metadata.title == "Sample Markdown Document"

                # Should have heading context preserved
                if chunk.headings:
                    assert isinstance(chunk.headings, list)
                    assert all(isinstance(h, str) for h in chunk.headings)

    def test_ingest_error_handling_all_parsers_fail(
        self,
        engine: IngestionEngine,
        corrupted_file: Path,
    ) -> None:
        """
        Test error handling when all parsers fail.

        Verifies that appropriate errors are raised when no parser
        can successfully process the document.
        """
        from omni_librarian.core.exceptions import IngestionError, ParsingError

        # Mock parsers that all fail
        mock_docling_cls = MagicMock()
        mock_docling = MagicMock()
        mock_docling.parse.side_effect = ParsingError("Docling failed", details={})
        mock_docling.get_identifier.return_value = "docling-2.0"
        mock_docling_cls.return_value = mock_docling

        mock_marker_cls = MagicMock()
        mock_marker = MagicMock()
        mock_marker.parse.side_effect = ParsingError("Marker failed", details={})
        mock_marker.get_identifier.return_value = "marker-1.0"
        mock_marker_cls.return_value = mock_marker

        with (
            patch.dict(
                engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_docling_cls, mock_marker_cls]}
            ),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
        ):
            # Should raise IngestionError
            with pytest.raises(IngestionError) as exc_info:
                engine.ingest(corrupted_file)

            # Verify error message
            assert "All parsers failed" in str(exc_info.value)
            assert corrupted_file.name in str(exc_info.value)

    def test_ingest_large_document_chunking(
        self,
        engine: IngestionEngine,
        temp_dir: Path,
        large_document_content: str,
    ) -> None:
        """
        Test ingestion and chunking of large documents.

        Verifies that large documents are properly split into
        multiple chunks without losing content.
        """
        # Create large markdown file
        large_file = temp_dir / "large_doc.md"
        large_file.write_text(large_document_content, encoding="utf-8")

        # Create parsed document
        metadata = DocumentMetadata(
            source_path=str(large_file),
            source_type=InputFormat.MARKDOWN,
            file_hash="largehash",
            file_size_bytes=len(large_document_content),
            title="Large Document",
            word_count=5000,
        )

        parsed_doc = ParsedDocument(
            metadata=metadata,
            content_blocks=[
                ContentBlock(
                    block_id="content",
                    block_type="text",
                    content=large_document_content,
                )
            ],
            raw_markdown=large_document_content,
            quality_score=0.9,
            status=ParserStatus.SUCCESS,
            parser_used="markdown-parser",
        )

        mock_parser_cls = MagicMock()
        mock_parser = MagicMock()
        mock_parser.parse.return_value = parsed_doc
        mock_parser.get_identifier.return_value = "markdown-parser"
        mock_parser_cls.return_value = mock_parser

        mock_quality_report = Mock(spec=QualityReport)
        mock_quality_report.is_acceptable = True
        mock_quality_report.overall_score = 0.9

        with (
            patch.dict(engine.PARSER_REGISTRY, {InputFormat.MARKDOWN: [mock_parser_cls]}),
            patch.object(engine._detector, "detect", return_value=InputFormat.MARKDOWN),
            patch.object(engine._validator, "validate", return_value=mock_quality_report),
        ):
            result = engine.ingest(large_file)

            # Should create multiple chunks
            assert len(result.chunks) > 1

            # Verify no chunk exceeds token limit
            for chunk in result.chunks:
                assert chunk.token_count <= engine.config.chunker_config.max_tokens * 1.5

            # Verify math blocks not split (skip overlap chunks which may have partial blocks)
            for chunk in result.chunks:
                # Skip chunks with overlap prefix - they may contain partial blocks from prev chunk
                if chunk.text.startswith("[...]"):
                    continue
                if "$$" in chunk.text:
                    # Count $$ delimiters - should be even (balanced)
                    assert chunk.text.count("$$") % 2 == 0

            # Verify code blocks not split (skip overlap chunks which may have partial blocks)
            for chunk in result.chunks:
                # Skip chunks with overlap prefix - they may contain partial blocks from prev chunk
                if chunk.text.startswith("[...]"):
                    continue
                if "```" in chunk.text:
                    # Count ``` delimiters - should be even (balanced)
                    assert chunk.text.count("```") % 2 == 0
