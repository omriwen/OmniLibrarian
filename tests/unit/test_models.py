"""Tests for core domain models."""

from datetime import datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from omni_librarian.core.models import (
    Chunk,
    Collection,
    ContentBlock,
    DocumentMetadata,
    InputFormat,
    OutputFormat,
    ParsedDocument,
    ParserStatus,
    QualityMetrics,
    SearchResult,
    SynthesisRequest,
    SynthesisResult,
)


class TestEnums:
    """Tests for enum types."""

    def test_input_format_values(self) -> None:
        """Test all InputFormat enum values."""
        assert InputFormat.PDF == "pdf"
        assert InputFormat.EPUB == "epub"
        assert InputFormat.MARKDOWN == "markdown"
        assert InputFormat.LATEX == "latex"
        assert InputFormat.PLAINTEXT == "plaintext"
        assert InputFormat.HTML == "html"
        assert InputFormat.DOCX == "docx"

    def test_output_format_values(self) -> None:
        """Test all OutputFormat enum values."""
        assert OutputFormat.MARKDOWN == "markdown"
        assert OutputFormat.DIRECTORY == "directory"

    def test_parser_status_values(self) -> None:
        """Test all ParserStatus enum values."""
        assert ParserStatus.SUCCESS == "success"
        assert ParserStatus.PARTIAL_SUCCESS == "partial_success"
        assert ParserStatus.FALLBACK_USED == "fallback_used"
        assert ParserStatus.FAILURE == "failure"

    def test_enum_from_string(self) -> None:
        """Test creating enums from string values."""
        assert InputFormat("pdf") == InputFormat.PDF
        assert OutputFormat("markdown") == OutputFormat.MARKDOWN
        assert ParserStatus("success") == ParserStatus.SUCCESS

    def test_invalid_enum_value(self) -> None:
        """Test that invalid enum values raise ValueError."""
        with pytest.raises(ValueError):
            InputFormat("invalid")
        with pytest.raises(ValueError):
            OutputFormat("invalid")
        with pytest.raises(ValueError):
            ParserStatus("invalid")


class TestDocumentMetadata:
    """Tests for DocumentMetadata model."""

    def test_minimal_metadata(self) -> None:
        """Test creating metadata with minimal required fields."""
        metadata = DocumentMetadata(
            source_path="/test/doc.pdf",
            source_type=InputFormat.PDF,
            file_hash="abc123",
            file_size_bytes=1024,
        )

        assert metadata.source_path == "/test/doc.pdf"
        assert metadata.source_type == InputFormat.PDF
        assert metadata.file_hash == "abc123"
        assert metadata.file_size_bytes == 1024
        assert metadata.title is None
        assert metadata.authors == []
        assert metadata.abstract is None
        assert metadata.publication_date is None
        assert metadata.collection == "global"
        assert metadata.page_count is None
        assert metadata.word_count == 0
        assert metadata.equation_count == 0
        assert metadata.code_block_count == 0
        assert metadata.custom == {}

    def test_full_metadata(self) -> None:
        """Test creating metadata with all fields."""
        pub_date = datetime(2023, 1, 1)
        metadata = DocumentMetadata(
            source_path="/papers/quantum.pdf",
            source_type=InputFormat.PDF,
            file_hash="def456",
            file_size_bytes=2048000,
            title="Quantum Computing",
            authors=["Alice", "Bob"],
            abstract="A study of quantum algorithms.",
            publication_date=pub_date,
            collection="physics",
            page_count=150,
            word_count=45000,
            equation_count=120,
            code_block_count=30,
            custom={"doi": "10.1234/example", "journal": "Nature"},
        )

        assert metadata.title == "Quantum Computing"
        assert metadata.authors == ["Alice", "Bob"]
        assert metadata.abstract == "A study of quantum algorithms."
        assert metadata.publication_date == pub_date
        assert metadata.collection == "physics"
        assert metadata.page_count == 150
        assert metadata.word_count == 45000
        assert metadata.equation_count == 120
        assert metadata.code_block_count == 30
        assert metadata.custom["doi"] == "10.1234/example"
        assert metadata.custom["journal"] == "Nature"

    def test_metadata_created_at_auto_generated(self) -> None:
        """Test that created_at is automatically generated."""
        before = datetime.utcnow()
        metadata = DocumentMetadata(
            source_path="/test/doc.pdf",
            source_type=InputFormat.PDF,
            file_hash="abc123",
            file_size_bytes=1024,
        )
        after = datetime.utcnow()

        assert before <= metadata.created_at <= after

    def test_metadata_datetime_serialization(self) -> None:
        """Test that datetime fields serialize to ISO format."""
        metadata = DocumentMetadata(
            source_path="/test/doc.pdf",
            source_type=InputFormat.PDF,
            file_hash="abc123",
            file_size_bytes=1024,
            publication_date=datetime(2023, 6, 15, 12, 30),
        )

        data = metadata.model_dump()
        assert isinstance(data["created_at"], datetime)
        assert isinstance(data["publication_date"], datetime)


class TestContentBlock:
    """Tests for ContentBlock model."""

    def test_minimal_content_block(self) -> None:
        """Test creating a minimal content block."""
        block = ContentBlock(
            block_id="block1",
            block_type="text",
            content="This is some text.",
        )

        assert block.block_id == "block1"
        assert block.block_type == "text"
        assert block.content == "This is some text."
        assert block.page_number is None
        assert block.section_path == []
        assert block.language is None
        assert block.is_inline is False

    def test_heading_block(self) -> None:
        """Test creating a heading block."""
        block = ContentBlock(
            block_id="h1",
            block_type="heading",
            content="Chapter 1: Introduction",
            page_number=1,
            section_path=["Chapter 1"],
        )

        assert block.block_type == "heading"
        assert block.content == "Chapter 1: Introduction"
        assert block.page_number == 1
        assert block.section_path == ["Chapter 1"]

    def test_equation_block(self) -> None:
        """Test creating an equation block."""
        block = ContentBlock(
            block_id="eq1",
            block_type="equation",
            content=r"$$E = mc^2$$",
            page_number=5,
            section_path=["Chapter 2", "Section 2.1"],
            is_inline=False,
        )

        assert block.block_type == "equation"
        assert block.content == r"$$E = mc^2$$"
        assert block.is_inline is False

    def test_code_block(self) -> None:
        """Test creating a code block."""
        block = ContentBlock(
            block_id="code1",
            block_type="code",
            content="def hello():\n    print('Hello')",
            language="python",
        )

        assert block.block_type == "code"
        assert block.language == "python"

    def test_inline_equation(self) -> None:
        """Test inline equation block."""
        block = ContentBlock(
            block_id="eq2",
            block_type="equation",
            content=r"$x^2 + y^2 = z^2$",
            is_inline=True,
        )

        assert block.is_inline is True


class TestParsedDocument:
    """Tests for ParsedDocument model."""

    def test_minimal_parsed_document(
        self,
        sample_metadata: DocumentMetadata,
    ) -> None:
        """Test creating a minimal parsed document."""
        doc = ParsedDocument(
            metadata=sample_metadata,
            content_blocks=[],
            raw_markdown="# Title\n\nContent",
        )

        assert doc.metadata == sample_metadata
        assert doc.content_blocks == []
        assert doc.raw_markdown == "# Title\n\nContent"
        assert doc.table_of_contents == []
        assert doc.quality_score == 1.0
        assert doc.status == ParserStatus.SUCCESS
        assert doc.warnings == []
        assert doc.parser_used == ""

    def test_full_parsed_document(
        self,
        sample_metadata: DocumentMetadata,
        sample_content_blocks: list[ContentBlock],
    ) -> None:
        """Test creating a full parsed document."""
        doc = ParsedDocument(
            metadata=sample_metadata,
            content_blocks=sample_content_blocks,
            table_of_contents=[
                {"level": 1, "title": "Chapter 1", "block_id": "h1"},
            ],
            raw_markdown="# Chapter 1\n\nSome content.",
            quality_score=0.95,
            status=ParserStatus.SUCCESS,
            warnings=["Minor formatting issue"],
            parser_used="docling-2.0",
        )

        assert len(doc.content_blocks) == len(sample_content_blocks)
        assert doc.quality_score == 0.95
        assert doc.status == ParserStatus.SUCCESS
        assert len(doc.warnings) == 1
        assert doc.parser_used == "docling-2.0"

    def test_quality_score_validation(
        self,
        sample_metadata: DocumentMetadata,
    ) -> None:
        """Test that quality_score is validated between 0 and 1."""
        with pytest.raises(ValidationError):
            ParsedDocument(
                metadata=sample_metadata,
                content_blocks=[],
                raw_markdown="",
                quality_score=1.5,  # Invalid: > 1.0
            )

        with pytest.raises(ValidationError):
            ParsedDocument(
                metadata=sample_metadata,
                content_blocks=[],
                raw_markdown="",
                quality_score=-0.1,  # Invalid: < 0.0
            )

    def test_parser_status_types(
        self,
        sample_metadata: DocumentMetadata,
    ) -> None:
        """Test different parser status values."""
        for status in ParserStatus:
            doc = ParsedDocument(
                metadata=sample_metadata,
                content_blocks=[],
                raw_markdown="",
                status=status,
            )
            assert doc.status == status


class TestChunk:
    """Tests for Chunk model."""

    def test_minimal_chunk(
        self,
        sample_metadata: DocumentMetadata,
    ) -> None:
        """Test creating a minimal chunk."""
        chunk = Chunk(
            id="chunk1",
            text="This is a chunk of text.",
            token_count=6,
            metadata=sample_metadata,
        )

        assert chunk.id == "chunk1"
        assert chunk.text == "This is a chunk of text."
        assert chunk.token_count == 6
        assert chunk.metadata == sample_metadata
        assert chunk.headings == []
        assert chunk.page_range is None
        assert chunk.contains_math is False
        assert chunk.contains_code is False
        assert chunk.embedding is None

    def test_chunk_with_metadata(
        self,
        sample_metadata: DocumentMetadata,
    ) -> None:
        """Test chunk with additional metadata."""
        chunk = Chunk(
            id="chunk2",
            text="Code example: x = 42",
            token_count=5,
            metadata=sample_metadata,
            headings=["Chapter 1", "Section 1.2"],
            page_range=(10, 12),
            contains_math=False,
            contains_code=True,
            embedding=[0.1, 0.2, 0.3],
        )

        assert chunk.headings == ["Chapter 1", "Section 1.2"]
        assert chunk.page_range == (10, 12)
        assert chunk.contains_math is False
        assert chunk.contains_code is True
        assert chunk.embedding == [0.1, 0.2, 0.3]


class TestSearchResult:
    """Tests for SearchResult model."""

    def test_search_result_creation(
        self,
        sample_metadata: DocumentMetadata,
    ) -> None:
        """Test creating a search result."""
        chunk = Chunk(
            id="chunk1",
            text="Sample text",
            token_count=2,
            metadata=sample_metadata,
        )

        result = SearchResult(
            chunk=chunk,
            distance=0.25,
            rerank_score=0.95,
        )

        assert result.chunk == chunk
        assert result.distance == 0.25
        assert result.rerank_score == 0.95

    def test_search_result_without_rerank(
        self,
        sample_metadata: DocumentMetadata,
    ) -> None:
        """Test search result without reranking."""
        chunk = Chunk(
            id="chunk1",
            text="Sample text",
            token_count=2,
            metadata=sample_metadata,
        )

        result = SearchResult(
            chunk=chunk,
            distance=0.15,
        )

        assert result.rerank_score is None


class TestCollection:
    """Tests for Collection model."""

    def test_minimal_collection(self) -> None:
        """Test creating a minimal collection."""
        collection = Collection(name="physics")

        assert collection.name == "physics"
        assert collection.description == ""
        assert collection.document_count == 0
        assert collection.chunk_count == 0
        assert isinstance(collection.created_at, datetime)

    def test_full_collection(self) -> None:
        """Test creating a full collection."""
        created = datetime(2023, 1, 1, 12, 0)
        collection = Collection(
            name="quantum-computing",
            description="Papers on quantum algorithms",
            created_at=created,
            document_count=25,
            chunk_count=1500,
        )

        assert collection.name == "quantum-computing"
        assert collection.description == "Papers on quantum algorithms"
        assert collection.created_at == created
        assert collection.document_count == 25
        assert collection.chunk_count == 1500


class TestSynthesisRequest:
    """Tests for SynthesisRequest model."""

    def test_minimal_request(self) -> None:
        """Test creating a minimal synthesis request."""
        request = SynthesisRequest(topic="quantum entanglement")

        assert request.topic == "quantum entanglement"
        assert request.collections == ["global"]
        assert request.top_k == 10
        assert request.rerank_top_n == 20
        assert request.output_format == OutputFormat.MARKDOWN
        assert request.output_path is None

    def test_full_request(self) -> None:
        """Test creating a full synthesis request."""
        output_path = Path("/output/context.md")
        request = SynthesisRequest(
            topic="machine learning optimization",
            collections=["ai", "ml"],
            top_k=15,
            rerank_top_n=30,
            output_format=OutputFormat.DIRECTORY,
            output_path=output_path,
        )

        assert request.topic == "machine learning optimization"
        assert request.collections == ["ai", "ml"]
        assert request.top_k == 15
        assert request.rerank_top_n == 30
        assert request.output_format == OutputFormat.DIRECTORY
        assert request.output_path == output_path


class TestSynthesisResult:
    """Tests for SynthesisResult model."""

    def test_synthesis_result(
        self,
        sample_metadata: DocumentMetadata,
    ) -> None:
        """Test creating a synthesis result."""
        chunk = Chunk(
            id="chunk1",
            text="Sample text",
            token_count=2,
            metadata=sample_metadata,
        )
        search_result = SearchResult(chunk=chunk, distance=0.2)

        result = SynthesisResult(
            topic="test topic",
            chunks=[search_result],
            content="# Test Topic\n\nSynthesized content.",
            output_path=Path("/output/context.md"),
            sources=["/papers/paper1.pdf", "/papers/paper2.pdf"],
        )

        assert result.topic == "test topic"
        assert len(result.chunks) == 1
        assert result.content == "# Test Topic\n\nSynthesized content."
        assert result.output_path == Path("/output/context.md")
        assert len(result.sources) == 2


class TestQualityMetrics:
    """Tests for QualityMetrics model."""

    def test_default_metrics(self) -> None:
        """Test default quality metrics."""
        metrics = QualityMetrics()

        assert metrics.garbled_content_ratio == 0.0
        assert metrics.math_quality == 1.0
        assert metrics.code_quality == 1.0
        assert metrics.completeness == 1.0
        assert metrics.overall_score == 1.0

    def test_custom_metrics(self) -> None:
        """Test custom quality metrics."""
        metrics = QualityMetrics(
            garbled_content_ratio=0.05,
            math_quality=0.9,
            code_quality=0.85,
            completeness=0.95,
            overall_score=0.88,
        )

        assert metrics.garbled_content_ratio == 0.05
        assert metrics.math_quality == 0.9
        assert metrics.code_quality == 0.85
        assert metrics.completeness == 0.95
        assert metrics.overall_score == 0.88

    def test_metrics_validation(self) -> None:
        """Test that quality metrics are validated."""
        # Valid metrics should work
        metrics = QualityMetrics(
            garbled_content_ratio=0.0,
            math_quality=1.0,
            code_quality=1.0,
            completeness=1.0,
            overall_score=1.0,
        )
        assert metrics.overall_score == 1.0
