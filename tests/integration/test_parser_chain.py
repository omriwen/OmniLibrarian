"""Integration tests for parser -> chunker -> storage pipeline compatibility."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from omni_librarian.core.models import (
    Chunk,
    ContentBlock,
    DocumentMetadata,
    InputFormat,
    ParsedDocument,
    ParserStatus,
)
from omni_librarian.ingestion.chunking import ChunkerConfig, SmartChunker
from omni_librarian.ingestion.engine import IngestionConfig, IngestionEngine
from omni_librarian.ingestion.validation.quality import QualityValidator


class TestParserToChunkerFlow:
    """Test integration between parser output and chunker input."""

    @pytest.fixture
    def chunker(self) -> SmartChunker:
        """Create a chunker instance."""
        return SmartChunker(ChunkerConfig())

    @pytest.fixture
    def validator(self) -> QualityValidator:
        """Create a quality validator instance."""
        return QualityValidator()

    def test_docling_to_chunker_flow(
        self,
        chunker: SmartChunker,
        sample_parsed_document: ParsedDocument,
    ) -> None:
        """
        Test that Docling parser output is compatible with chunker input.

        Verifies the data contract between parser and chunker:
        - ParsedDocument structure is valid
        - Chunker can process the content
        - Output chunks are properly formed
        """
        # Simulate Docling parser output
        docling_output = sample_parsed_document

        # Verify parser output structure
        assert docling_output.metadata is not None
        assert docling_output.content_blocks is not None
        assert docling_output.raw_markdown is not None
        assert isinstance(docling_output.quality_score, float)
        assert 0.0 <= docling_output.quality_score <= 1.0

        # Pass to chunker
        chunks = chunker.chunk(docling_output)

        # Verify chunker output
        assert len(chunks) > 0
        assert all(isinstance(c, Chunk) for c in chunks)

        # Verify chunk structure is valid for storage
        for chunk in chunks:
            assert chunk.id  # Required for storage
            assert chunk.text  # Required content
            assert chunk.token_count > 0  # Required for search
            assert chunk.metadata is not None  # Required for attribution

    def test_marker_to_chunker_flow(self, chunker: SmartChunker) -> None:
        """
        Test that Marker parser output is compatible with chunker input.

        Marker may produce different ContentBlock structures than Docling,
        so we verify compatibility.
        """
        # Simulate Marker parser output with different structure
        marker_metadata = DocumentMetadata(
            source_path="/test/marker_doc.pdf",
            source_type=InputFormat.PDF,
            file_hash="marker123",
            file_size_bytes=2048,
            title="Marker Parsed Document",
        )

        marker_output = ParsedDocument(
            metadata=marker_metadata,
            content_blocks=[
                ContentBlock(
                    block_id="m1",
                    block_type="text",
                    content="# Introduction\n\nThis document was parsed by Marker.",
                ),
                ContentBlock(
                    block_id="m2",
                    block_type="equation",
                    content=r"$$\nabla \times \mathbf{E} = -\frac{\partial \mathbf{B}}{\partial t}$$",
                    is_inline=False,
                ),
                ContentBlock(
                    block_id="m3",
                    block_type="code",
                    content="```python\nimport numpy as np\nresult = np.linalg.solve(A, b)\n```",
                    language="python",
                ),
            ],
            raw_markdown=(
                "# Introduction\n\n"
                "This document was parsed by Marker.\n\n"
                r"$$\nabla \times \mathbf{E} = -\frac{\partial \mathbf{B}}{\partial t}$$"
                "\n\n```python\nimport numpy as np\nresult = np.linalg.solve(A, b)\n```"
            ),
            quality_score=0.88,
            status=ParserStatus.SUCCESS,
            parser_used="marker-1.0",
        )

        # Pass to chunker
        chunks = chunker.chunk(marker_output)

        # Verify compatibility
        assert len(chunks) > 0

        # Verify special content flags
        has_math_chunk = any(c.contains_math for c in chunks)
        has_code_chunk = any(c.contains_code for c in chunks)

        assert has_math_chunk  # Should detect equation
        assert has_code_chunk  # Should detect code

    def test_chunker_output_preserves_metadata(
        self,
        chunker: SmartChunker,
        sample_parsed_document: ParsedDocument,
    ) -> None:
        """
        Test that chunks preserve essential metadata from parsed documents.

        This is critical for proper attribution and filtering during search.
        """
        chunks = chunker.chunk(sample_parsed_document)

        for chunk in chunks:
            # Metadata should be preserved
            assert chunk.metadata.source_path == sample_parsed_document.metadata.source_path
            assert chunk.metadata.source_type == sample_parsed_document.metadata.source_type
            assert chunk.metadata.file_hash == sample_parsed_document.metadata.file_hash
            assert chunk.metadata.title == sample_parsed_document.metadata.title
            assert chunk.metadata.authors == sample_parsed_document.metadata.authors
            assert chunk.metadata.collection == sample_parsed_document.metadata.collection


class TestChunkerOutputForStorage:
    """Test that chunker output has all fields required for storage."""

    @pytest.fixture
    def chunker(self) -> SmartChunker:
        """Create a chunker instance."""
        return SmartChunker(ChunkerConfig())

    def test_chunker_output_valid_for_storage(
        self,
        chunker: SmartChunker,
        sample_parsed_document: ParsedDocument,
    ) -> None:
        """
        Test that chunks have all required fields for ChromaDB storage.

        ChromaDB requires:
        - id: unique identifier
        - text/document: the content
        - metadata: dict of metadata
        - embedding: vector (optional, can be added later)
        """
        chunks = chunker.chunk(sample_parsed_document)

        assert len(chunks) > 0

        for i, chunk in enumerate(chunks):
            # Required: Unique ID
            assert chunk.id
            assert isinstance(chunk.id, str)

            # Required: Text content
            assert chunk.text
            assert isinstance(chunk.text, str)
            assert len(chunk.text.strip()) > 0

            # Required: Metadata (should be serializable to dict)
            assert chunk.metadata is not None
            metadata_dict = chunk.metadata.model_dump()
            assert isinstance(metadata_dict, dict)
            assert "source_path" in metadata_dict
            assert "source_type" in metadata_dict

            # Optional but important: Token count for search
            assert chunk.token_count > 0
            assert isinstance(chunk.token_count, int)

            # Optional: Heading context
            assert isinstance(chunk.headings, list)

            # Optional: Page range
            if chunk.page_range is not None:
                assert isinstance(chunk.page_range, tuple)
                assert len(chunk.page_range) == 2

            # Optional: Content flags
            assert isinstance(chunk.contains_math, bool)
            assert isinstance(chunk.contains_code, bool)

            # Embedding can be None (added during embedding stage)
            if chunk.embedding is not None:
                assert isinstance(chunk.embedding, list)
                assert all(isinstance(x, float) for x in chunk.embedding)

    def test_chunk_ids_are_unique(
        self,
        chunker: SmartChunker,
        sample_parsed_document: ParsedDocument,
    ) -> None:
        """Test that all chunk IDs are unique within a document."""
        chunks = chunker.chunk(sample_parsed_document)

        chunk_ids = [c.id for c in chunks]

        # All IDs should be unique
        assert len(chunk_ids) == len(set(chunk_ids))

    def test_chunks_serializable_to_json(
        self,
        chunker: SmartChunker,
        sample_parsed_document: ParsedDocument,
    ) -> None:
        """Test that chunks can be serialized to JSON for storage."""
        import json

        chunks = chunker.chunk(sample_parsed_document)

        for chunk in chunks:
            # Should be serializable via Pydantic
            json_str = chunk.model_dump_json()
            assert json_str

            # Should be deserializable
            data = json.loads(json_str)
            assert isinstance(data, dict)
            assert "id" in data
            assert "text" in data
            assert "metadata" in data

            # Should be reconstructable
            reconstructed = Chunk.model_validate(data)
            assert reconstructed.id == chunk.id
            assert reconstructed.text == chunk.text


class TestQualityGateTriggersFallback:
    """Test that quality validation triggers fallback parser when needed."""

    @pytest.fixture
    def engine(self) -> IngestionEngine:
        """Create ingestion engine with quality threshold."""
        config = IngestionConfig(
            quality_threshold=0.7,
            enable_fallback=True,
        )
        return IngestionEngine(config)

    @pytest.fixture
    def validator(self) -> QualityValidator:
        """Create quality validator."""
        return QualityValidator(
            garbled_threshold=0.1,
            math_quality_threshold=0.7,
            overall_threshold=0.7,
        )

    def test_quality_gate_triggers_fallback(
        self,
        engine: IngestionEngine,
        validator: QualityValidator,
        temp_dir: Path,
    ) -> None:
        """
        Test that low quality parsing triggers fallback to alternate parser.

        Simulates:
        1. Docling produces low quality output (high garbled content)
        2. Quality validator rejects it
        3. Marker is tried as fallback
        4. Marker produces acceptable quality
        5. Marker's output is used
        """
        test_pdf = temp_dir / "test.pdf"
        test_pdf.write_bytes(b"%PDF-1.4\ntest content")

        metadata = DocumentMetadata(
            source_path=str(test_pdf),
            source_type=InputFormat.PDF,
            file_hash="testhash",
            file_size_bytes=100,
        )

        # Docling output: High garbled content
        docling_doc = ParsedDocument(
            metadata=metadata,
            content_blocks=[
                ContentBlock(
                    block_id="garbled1",
                    block_type="text",
                    content="qwertyuiopasdfghjklzxcvbnm" * 20,  # Garbled
                )
            ],
            raw_markdown="qwertyuiopasdfghjklzxcvbnm" * 20,
            quality_score=0.4,
            status=ParserStatus.SUCCESS,
            parser_used="docling-2.0",
        )

        # Validate Docling output - should fail
        docling_report = validator.validate(docling_doc)
        assert not docling_report.is_acceptable
        assert docling_report.overall_score < 0.7

        # Marker output: Good quality
        marker_doc = ParsedDocument(
            metadata=metadata,
            content_blocks=[
                ContentBlock(
                    block_id="clean1",
                    block_type="heading",
                    content="# Clean Document",
                ),
                ContentBlock(
                    block_id="clean2",
                    block_type="text",
                    content="This is properly extracted content with good quality.",
                ),
            ],
            raw_markdown="# Clean Document\n\nThis is properly extracted content.",
            quality_score=0.9,
            status=ParserStatus.SUCCESS,
            parser_used="marker-1.0",
        )

        # Validate Marker output - should pass
        marker_report = validator.validate(marker_doc)
        assert marker_report.is_acceptable
        assert marker_report.overall_score >= 0.7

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

        # Use real validator in engine
        with (
            patch.dict(
                engine.PARSER_REGISTRY, {InputFormat.PDF: [mock_docling_cls, mock_marker_cls]}
            ),
            patch.object(engine._detector, "detect", return_value=InputFormat.PDF),
        ):
            result = engine.ingest(test_pdf)

            # Verify fallback was triggered
            assert result.parser_used == "marker-1.0"
            assert result.fallback_used is True
            assert result.quality_score == 0.9

            # Verify both parsers were called
            assert mock_docling.parse.call_count == 1
            assert mock_marker.parse.call_count == 1

    def test_quality_validator_detects_math_issues(
        self,
        validator: QualityValidator,
    ) -> None:
        """Test that quality validator detects poor math extraction."""
        metadata = DocumentMetadata(
            source_path="/test/math_doc.pdf",
            source_type=InputFormat.PDF,
            file_hash="mathhash",
            file_size_bytes=1000,
        )

        # Document with malformed math
        bad_math_doc = ParsedDocument(
            metadata=metadata,
            content_blocks=[
                ContentBlock(
                    block_id="eq1",
                    block_type="equation",
                    content="E mc2",  # Missing delimiters and proper formatting
                ),
                ContentBlock(
                    block_id="eq2",
                    block_type="equation",
                    content="{{{{{unbalanced",  # Unbalanced braces
                ),
            ],
            raw_markdown="E mc2\n\n{{{{{unbalanced",
            quality_score=0.5,
            status=ParserStatus.SUCCESS,
            parser_used="test-parser",
        )

        report = validator.validate(bad_math_doc)

        # Should detect math quality issues
        assert report.metrics.math_quality < 0.7
        assert not report.is_acceptable

    def test_quality_validator_detects_code_issues(
        self,
        validator: QualityValidator,
    ) -> None:
        """Test that quality validator detects poor code extraction."""
        metadata = DocumentMetadata(
            source_path="/test/code_doc.pdf",
            source_type=InputFormat.PDF,
            file_hash="codehash",
            file_size_bytes=1000,
        )

        # Document with malformed code
        bad_code_doc = ParsedDocument(
            metadata=metadata,
            content_blocks=[
                ContentBlock(
                    block_id="code1",
                    block_type="code",
                    content="deffunction",  # No proper syntax
                ),
                ContentBlock(
                    block_id="code2",
                    block_type="code",
                    content="x",  # Too short to be valid code
                ),
            ],
            raw_markdown="deffunction\n\nx",
            quality_score=0.5,
            status=ParserStatus.SUCCESS,
            parser_used="test-parser",
        )

        report = validator.validate(bad_code_doc)

        # Should detect code quality issues
        assert report.metrics.code_quality < 0.8
        # May or may not be acceptable depending on other factors

    def test_quality_validator_accepts_good_content(
        self,
        validator: QualityValidator,
        sample_parsed_document: ParsedDocument,
    ) -> None:
        """Test that quality validator accepts high quality content."""
        report = validator.validate(sample_parsed_document)

        # Should accept good quality document
        assert report.is_acceptable
        assert report.overall_score >= 0.7
        assert report.metrics.garbled_content_ratio < 0.1
