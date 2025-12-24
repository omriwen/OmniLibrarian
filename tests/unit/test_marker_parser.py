"""Tests for Marker PDF parser."""

from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from omni_librarian.core.exceptions import ParsingError
from omni_librarian.core.models import (
    InputFormat,
    ParserStatus,
)
from omni_librarian.ingestion.parsers.base import ParserConfig
from omni_librarian.ingestion.parsers.marker_parser import MarkerParser


class TestMarkerParser:
    """Tests for MarkerParser."""

    @pytest.fixture
    def parser(self) -> MarkerParser:
        """Create a parser instance."""
        return MarkerParser()

    @pytest.fixture
    def parser_with_llm(self) -> MarkerParser:
        """Create a parser with LLM enhancement enabled."""
        config = ParserConfig(use_llm=True)
        return MarkerParser(config)

    @pytest.fixture
    def parser_no_ocr(self) -> MarkerParser:
        """Create a parser with OCR disabled."""
        config = ParserConfig(enable_ocr=False)
        return MarkerParser(config)

    @pytest.fixture
    def mock_marker_result(self) -> Mock:
        """Create a mock Marker conversion result."""
        result = Mock()
        result.markdown = """# Test Document

This is a test paragraph with some content.

## Mathematical Equations

$$E = mc^2$$

The famous Einstein equation.

## Code Example

```python
def hello():
    print("Hello, World!")
```

## Table Example

| Column 1 | Column 2 |
|----------|----------|
| Value 1  | Value 2  |
"""
        result.metadata = {"title": "Test Document"}
        return result

    def test_parser_name(self, parser: MarkerParser) -> None:
        """Test that parser name is correct."""
        assert parser.name == "marker"

    def test_parser_version(self, parser: MarkerParser) -> None:
        """Test that parser version is set."""
        assert parser.version == "1.0.0"

    def test_supported_formats(self, parser: MarkerParser) -> None:
        """Test that parser only supports PDF."""
        assert parser.supported_formats == {InputFormat.PDF}

    def test_supports_pdf(self, parser: MarkerParser) -> None:
        """Test that parser supports PDF format."""
        assert parser.supports(InputFormat.PDF) is True

    def test_does_not_support_epub(self, parser: MarkerParser) -> None:
        """Test that parser does not support EPUB."""
        assert parser.supports(InputFormat.EPUB) is False

    def test_get_identifier(self, parser: MarkerParser) -> None:
        """Test parser identifier format."""
        assert parser.get_identifier() == "marker-1.0.0"

    def test_config_initialization_default(self, parser: MarkerParser) -> None:
        """Test that default config disables LLM."""
        assert parser.config.use_llm is False

    def test_config_initialization_llm_enabled(self, parser_with_llm: MarkerParser) -> None:
        """Test that LLM config is respected."""
        assert parser_with_llm.config.use_llm is True

    def test_parse_success(
        self,
        parser: MarkerParser,
        mock_marker_result: Mock,
        tmp_path: Path,
    ) -> None:
        """Test successful PDF parsing."""
        # Create test PDF
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\nTest content")

        # Mock Marker components
        with patch("marker.converters.pdf.PdfConverter") as mock_converter_class:
            with patch("marker.models.create_model_dict") as mock_create_model:
                mock_model_dict = {"models": "dict"}
                mock_create_model.return_value = mock_model_dict

                mock_converter = Mock()
                mock_converter.return_value = mock_marker_result
                mock_converter_class.return_value = mock_converter

                result = parser.parse(pdf_path)

                # Verify conversion was called
                mock_converter.assert_called_once()

                # Verify result
                assert result.status == ParserStatus.SUCCESS
                assert result.parser_used == "marker-1.0.0"
                assert result.metadata.source_path == str(pdf_path)
                assert result.metadata.source_type == InputFormat.PDF
                assert len(result.content_blocks) > 0
                assert result.raw_markdown == mock_marker_result.markdown

    def test_parse_with_llm_enabled(
        self,
        parser_with_llm: MarkerParser,
        mock_marker_result: Mock,
        tmp_path: Path,
    ) -> None:
        """Test parsing with LLM enhancement enabled."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        with patch("marker.converters.pdf.PdfConverter") as mock_converter_class:
            with patch("marker.models.create_model_dict") as mock_create_model:
                mock_create_model.return_value = {}
                mock_converter = Mock()
                mock_converter.return_value = mock_marker_result
                mock_converter_class.return_value = mock_converter

                result = parser_with_llm.parse(pdf_path)

                # Verify LLM flag was passed
                call_kwargs = mock_converter.call_args[1]
                assert call_kwargs.get("use_llm") is True

    def test_parse_with_ocr_enabled(
        self,
        parser: MarkerParser,
        mock_marker_result: Mock,
        tmp_path: Path,
    ) -> None:
        """Test parsing with OCR enabled."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        with patch("marker.converters.pdf.PdfConverter") as mock_converter_class:
            with patch("marker.models.create_model_dict") as mock_create_model:
                mock_create_model.return_value = {}
                mock_converter = Mock()
                mock_converter.return_value = mock_marker_result
                mock_converter_class.return_value = mock_converter

                # Default config has OCR enabled
                result = parser.parse(pdf_path)

                # Verify force_ocr flag was passed
                call_kwargs = mock_converter.call_args[1]
                assert call_kwargs.get("force_ocr") is True

    def test_parse_with_ocr_disabled(
        self,
        parser_no_ocr: MarkerParser,
        mock_marker_result: Mock,
        tmp_path: Path,
    ) -> None:
        """Test parsing with OCR disabled."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        with patch("marker.converters.pdf.PdfConverter") as mock_converter_class:
            with patch("marker.models.create_model_dict") as mock_create_model:
                mock_create_model.return_value = {}
                mock_converter = Mock()
                mock_converter.return_value = mock_marker_result
                mock_converter_class.return_value = mock_converter

                result = parser_no_ocr.parse(pdf_path)

                # Verify force_ocr flag was not passed or is False
                call_kwargs = mock_converter.call_args[1]
                assert call_kwargs.get("force_ocr") is not True

    def test_parse_nonexistent_file(
        self,
        parser: MarkerParser,
    ) -> None:
        """Test parsing nonexistent file raises error."""
        with pytest.raises(FileNotFoundError):
            parser.parse(Path("/nonexistent/file.pdf"))

    def test_parse_import_error(self, parser: MarkerParser, tmp_path: Path) -> None:
        """Test handling of Marker import error."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        with patch("builtins.__import__", side_effect=ImportError("marker not found")):
            with pytest.raises(ParsingError) as exc_info:
                parser.parse(pdf_path)

            assert "Marker not installed" in str(exc_info.value)
            assert "uv add marker-pdf" in str(exc_info.value)

    def test_parse_conversion_error(
        self,
        parser: MarkerParser,
        tmp_path: Path,
    ) -> None:
        """Test handling of conversion errors."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        with patch("marker.converters.pdf.PdfConverter") as mock_converter_class:
            with patch("marker.models.create_model_dict") as mock_create_model:
                mock_create_model.return_value = {}
                mock_converter = Mock()
                mock_converter.side_effect = RuntimeError("Conversion failed")
                mock_converter_class.return_value = mock_converter

                with pytest.raises(ParsingError) as exc_info:
                    parser.parse(pdf_path)

                assert "Marker parsing failed" in str(exc_info.value)
                assert exc_info.value.parser_name == "marker"

    def test_parse_from_stream(
        self,
        parser: MarkerParser,
        mock_marker_result: Mock,
        tmp_path: Path,
    ) -> None:
        """Test parsing from binary stream creates temp file."""
        stream = BytesIO(b"%PDF-1.4\nTest content")

        # Mock parse to return a result when called with a temp file path
        original_parse = parser.parse

        def mock_parse(source):
            # Only process Path objects, not BinaryIO
            if isinstance(source, Path):
                # This is the temp file, mock the actual conversion
                with patch("marker.converters.pdf.PdfConverter") as mock_converter_class:
                    with patch("marker.models.create_model_dict") as mock_create_model:
                        mock_create_model.return_value = {}
                        mock_converter = Mock()
                        mock_converter.return_value = mock_marker_result
                        mock_converter_class.return_value = mock_converter
                        # Call original parse with the path
                        return original_parse(source)
            else:
                # BinaryIO - let it call _parse_from_stream naturally
                return parser._parse_from_stream(source)

        with patch.object(parser, "parse", side_effect=mock_parse):
            result = parser._parse_from_stream(stream)

            # Verify parsing succeeded
            assert result.status == ParserStatus.SUCCESS

    def test_parse_from_stream_cleanup(
        self,
        parser: MarkerParser,
        mock_marker_result: Mock,
        tmp_path: Path,
    ) -> None:
        """Test that temp file is cleaned up after stream parsing."""
        stream = BytesIO(b"%PDF-1.4\nTest")

        # Track temp file creation
        created_temp_file = None

        def mock_parse(source):
            nonlocal created_temp_file
            if isinstance(source, Path):
                created_temp_file = source
                # Mock the actual parsing
                with patch("marker.converters.pdf.PdfConverter") as mock_converter_class:
                    with patch("marker.models.create_model_dict") as mock_create_model:
                        mock_create_model.return_value = {}
                        mock_converter = Mock()
                        mock_converter.return_value = mock_marker_result
                        mock_converter_class.return_value = mock_converter
                        # Directly construct result without calling original parse
                        import hashlib

                        from omni_librarian.core.models import DocumentMetadata

                        metadata = DocumentMetadata(
                            source_path=str(source),
                            source_type=InputFormat.PDF,
                            file_hash=hashlib.sha256(b"test").hexdigest(),
                            file_size_bytes=source.stat().st_size,
                        )
                        from omni_librarian.core.models import ParsedDocument, ParserStatus

                        return ParsedDocument(
                            metadata=metadata,
                            content_blocks=[],
                            raw_markdown="test",
                            parser_used="marker-1.0.0",
                            status=ParserStatus.SUCCESS,
                        )
            return parser._parse_from_stream(source)

        with patch.object(parser, "parse", side_effect=mock_parse):
            result = parser._parse_from_stream(stream)

            # Verify temp file was deleted
            assert created_temp_file is not None
            assert not created_temp_file.exists()

    def test_parse_from_stream_cleanup_on_error(
        self,
        parser: MarkerParser,
    ) -> None:
        """Test that temp file is cleaned up even on error."""
        stream = BytesIO(b"%PDF-1.4\n")

        created_temp_file = None

        def mock_parse(source):
            nonlocal created_temp_file
            if isinstance(source, Path):
                created_temp_file = source
                raise RuntimeError("Conversion failed")
            return parser._parse_from_stream(source)

        with patch.object(parser, "parse", side_effect=mock_parse):
            with pytest.raises(RuntimeError):
                parser._parse_from_stream(stream)

            # Verify temp file was deleted even on error
            assert created_temp_file is not None
            assert not created_temp_file.exists()

    def test_parse_markdown_to_blocks_headings(self, parser: MarkerParser) -> None:
        """Test parsing headings from markdown."""
        markdown = "# Heading 1\n\n## Heading 2\n\n### Heading 3"

        blocks = parser._parse_markdown_to_blocks(markdown)

        heading_blocks = [b for b in blocks if b.block_type == "heading"]
        assert len(heading_blocks) == 3
        assert heading_blocks[0].content == "# Heading 1"
        assert heading_blocks[1].content == "## Heading 2"

    def test_parse_markdown_to_blocks_code(self, parser: MarkerParser) -> None:
        """Test parsing code blocks from markdown."""
        markdown = """
```python
def test():
    pass
```
"""

        blocks = parser._parse_markdown_to_blocks(markdown)

        code_blocks = [b for b in blocks if b.block_type == "code"]
        assert len(code_blocks) == 1
        assert "def test():" in code_blocks[0].content
        assert code_blocks[0].language == "python"

    def test_parse_markdown_to_blocks_equations(self, parser: MarkerParser) -> None:
        """Test parsing equations from markdown."""
        markdown = "Text before\n\n$$E = mc^2$$\n\nText after"

        blocks = parser._parse_markdown_to_blocks(markdown)

        equation_blocks = [b for b in blocks if b.block_type == "equation"]
        assert len(equation_blocks) == 1
        assert "E = mc^2" in equation_blocks[0].content

    def test_parse_markdown_to_blocks_latex_environment(self, parser: MarkerParser) -> None:
        """Test parsing LaTeX equation environments."""
        markdown = r"""
\begin{equation}
F = ma
\end{equation}
"""

        blocks = parser._parse_markdown_to_blocks(markdown)

        equation_blocks = [b for b in blocks if b.block_type == "equation"]
        assert len(equation_blocks) == 1
        assert "F = ma" in equation_blocks[0].content

    def test_parse_markdown_to_blocks_tables(self, parser: MarkerParser) -> None:
        """Test parsing tables from markdown."""
        markdown = """
| Column 1 | Column 2 |
|----------|----------|
| Value 1  | Value 2  |
"""

        blocks = parser._parse_markdown_to_blocks(markdown)

        table_blocks = [b for b in blocks if b.block_type == "table"]
        assert len(table_blocks) == 1
        assert "Column 1" in table_blocks[0].content

    def test_parse_markdown_to_blocks_mixed_content(self, parser: MarkerParser) -> None:
        """Test parsing mixed content types."""
        markdown = """# Title

Regular text paragraph.

$$x^2 + y^2 = z^2$$

```python
print("code")
```

More text.
"""

        blocks = parser._parse_markdown_to_blocks(markdown)

        # Should have heading, text, equation, code, and more text
        assert len(blocks) >= 4

        block_types = [b.block_type for b in blocks]
        assert "heading" in block_types
        assert "equation" in block_types
        assert "code" in block_types
        assert "text" in block_types

    def test_parse_markdown_to_blocks_empty_content_skipped(self, parser: MarkerParser) -> None:
        """Test that empty content blocks are not created."""
        markdown = "\n\n\n# Heading\n\n\n\nText\n\n\n"

        blocks = parser._parse_markdown_to_blocks(markdown)

        # Should only have heading and text, no empty blocks
        assert len(blocks) == 2

    def test_extract_code_language_python(self, parser: MarkerParser) -> None:
        """Test extracting Python language from code block."""
        content = "```python\ncode here\n```"

        lang = parser._extract_code_language(content)
        assert lang == "python"

    def test_extract_code_language_javascript(self, parser: MarkerParser) -> None:
        """Test extracting JavaScript language from code block."""
        content = "```javascript\ncode here\n```"

        lang = parser._extract_code_language(content)
        assert lang == "javascript"

    def test_extract_code_language_none(self, parser: MarkerParser) -> None:
        """Test that None is returned when no language specified."""
        content = "```\ncode here\n```"

        lang = parser._extract_code_language(content)
        assert lang is None

    def test_extract_metadata_with_title_from_result(
        self, parser: MarkerParser, tmp_path: Path
    ) -> None:
        """Test metadata extraction with title from Marker result."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        rendered = Mock()
        rendered.metadata = {"title": "Document Title"}

        blocks = []

        metadata = parser._extract_metadata(pdf_path, rendered, blocks)

        assert metadata.title == "Document Title"
        assert metadata.source_type == InputFormat.PDF
        assert metadata.file_size_bytes > 0

    def test_extract_metadata_with_title_from_heading(
        self, parser: MarkerParser, tmp_path: Path
    ) -> None:
        """Test metadata extraction with title from first heading."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        rendered = Mock()
        rendered.metadata = None

        from omni_librarian.core.models import ContentBlock

        blocks = [
            ContentBlock(block_id="h1", block_type="heading", content="# Heading Title"),
        ]

        metadata = parser._extract_metadata(pdf_path, rendered, blocks)

        assert metadata.title == "Heading Title"

    def test_extract_metadata_counts(self, parser: MarkerParser, tmp_path: Path) -> None:
        """Test that metadata includes correct content counts."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        rendered = Mock()
        rendered.metadata = None

        from omni_librarian.core.models import ContentBlock

        blocks = [
            ContentBlock(block_id="t1", block_type="text", content="Word count test"),
            ContentBlock(block_id="e1", block_type="equation", content="$$x=1$$"),
            ContentBlock(block_id="e2", block_type="equation", content="$$y=2$$"),
            ContentBlock(block_id="c1", block_type="code", content="code()"),
        ]

        metadata = parser._extract_metadata(pdf_path, rendered, blocks)

        assert metadata.equation_count == 2
        assert metadata.code_block_count == 1
        assert metadata.word_count >= 3

    def test_extract_metadata_file_hash(self, parser: MarkerParser, tmp_path: Path) -> None:
        """Test that file hash is calculated."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\nSome content")

        rendered = Mock()
        rendered.metadata = None

        metadata = parser._extract_metadata(pdf_path, rendered, [])

        assert metadata.file_hash is not None
        assert len(metadata.file_hash) == 64  # SHA-256 hex digest

    def test_quality_validation_performed(
        self,
        parser: MarkerParser,
        mock_marker_result: Mock,
        tmp_path: Path,
    ) -> None:
        """Test that quality validation is performed on parsed document."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        with patch("marker.converters.pdf.PdfConverter") as mock_converter_class:
            with patch("marker.models.create_model_dict") as mock_create_model:
                mock_create_model.return_value = {}
                mock_converter = Mock()
                mock_converter.return_value = mock_marker_result
                mock_converter_class.return_value = mock_converter

                result = parser.parse(pdf_path)

                # Quality score should be set
                assert hasattr(result, "quality_score")
                assert 0.0 <= result.quality_score <= 1.0
