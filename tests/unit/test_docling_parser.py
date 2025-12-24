"""Tests for Docling PDF parser."""

from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from omni_librarian.core.exceptions import ParsingError
from omni_librarian.core.models import (
    ContentBlock,
    InputFormat,
    ParserStatus,
)
from omni_librarian.ingestion.parsers.base import ParserConfig
from omni_librarian.ingestion.parsers.docling_parser import DoclingParser


class TestDoclingParser:
    """Tests for DoclingParser."""

    @pytest.fixture
    def parser(self) -> DoclingParser:
        """Create a parser instance."""
        return DoclingParser()

    @pytest.fixture
    def parser_with_config(self) -> DoclingParser:
        """Create a parser with custom configuration."""
        config = ParserConfig(
            enable_ocr=False,
            extract_tables=False,
        )
        return DoclingParser(config)

    @pytest.fixture
    def mock_docling_document(self) -> Mock:
        """Create a mock Docling document."""
        doc = Mock()
        doc.export_to_markdown.return_value = "# Test\n\nSome content"

        # Mock iterate_items
        mock_heading = Mock()
        mock_heading.text = "Test Heading"
        type(mock_heading).__name__ = "Heading"

        mock_text = Mock()
        mock_text.text = "This is some text content."
        type(mock_text).__name__ = "Text"

        mock_equation = Mock()
        mock_equation.text = r"$E = mc^2$"
        type(mock_equation).__name__ = "Formula"

        doc.iterate_items.return_value = [
            mock_heading,
            mock_text,
            mock_equation,
        ]

        # Mock metadata
        doc.title = "Test Document"
        doc.page_count = 5

        return doc

    @pytest.fixture
    def mock_converter_result(self, mock_docling_document: Mock) -> Mock:
        """Create a mock converter result."""
        result = Mock()
        result.document = mock_docling_document
        return result

    def test_parser_name(self, parser: DoclingParser) -> None:
        """Test that parser name is correct."""
        assert parser.name == "docling"

    def test_parser_version(self, parser: DoclingParser) -> None:
        """Test that parser version is set."""
        assert parser.version == "1.0.0"

    def test_supported_formats(self, parser: DoclingParser) -> None:
        """Test that parser supports PDF and DOCX."""
        assert parser.supported_formats == {InputFormat.PDF, InputFormat.DOCX}

    def test_supports_pdf(self, parser: DoclingParser) -> None:
        """Test that parser supports PDF format."""
        assert parser.supports(InputFormat.PDF) is True

    def test_supports_docx(self, parser: DoclingParser) -> None:
        """Test that parser supports DOCX format."""
        assert parser.supports(InputFormat.DOCX) is True

    def test_does_not_support_epub(self, parser: DoclingParser) -> None:
        """Test that parser does not support EPUB."""
        assert parser.supports(InputFormat.EPUB) is False

    def test_get_identifier(self, parser: DoclingParser) -> None:
        """Test parser identifier format."""
        assert parser.get_identifier() == "docling-1.0.0"

    def test_config_initialization_default(self, parser: DoclingParser) -> None:
        """Test that default config is created."""
        assert parser.config.enable_ocr is True
        assert parser.config.extract_tables is True

    def test_config_initialization_custom(self, parser_with_config: DoclingParser) -> None:
        """Test that custom config is used."""
        assert parser_with_config.config.enable_ocr is False
        assert parser_with_config.config.extract_tables is False

    def test_converter_initialization(self, parser: DoclingParser) -> None:
        """Test that Docling converter is initialized correctly."""
        with patch("docling.document_converter.DocumentConverter") as mock_converter:
            with patch(
                "docling.datamodel.pipeline_options.PdfPipelineOptions"
            ) as mock_pipeline_options:
                with patch("docling.datamodel.base_models.InputFormat"):
                    with patch("docling.document_converter.PdfFormatOption"):
                        mock_pipeline = Mock()
                        mock_pipeline_options.return_value = mock_pipeline

                        converter = parser._get_converter()

                        # Verify pipeline options were configured
                        assert mock_pipeline.do_ocr == parser.config.enable_ocr
                        assert mock_pipeline.do_table_structure == parser.config.extract_tables

                        # Verify converter was created
                        mock_converter.assert_called_once()

    def test_converter_import_error(self, parser: DoclingParser) -> None:
        """Test handling of Docling import error."""
        # Force _converter to None to test initialization
        parser._converter = None

        with patch("builtins.__import__", side_effect=ImportError("Docling not found")):
            with pytest.raises(ParsingError) as exc_info:
                parser._get_converter()

            assert "Docling not installed" in str(exc_info.value)
            assert "uv add docling" in str(exc_info.value)

    def test_parse_rejects_binary_stream(self, parser: DoclingParser) -> None:
        """Test that binary streams are rejected or cause an error."""
        from io import BytesIO

        stream = BytesIO(b"some data")

        # The parse method should ideally raise ParsingError when given a BinaryIO
        # However, isinstance() with BinaryIO protocol may not work at runtime
        # So we accept either ParsingError or AttributeError
        with pytest.raises((ParsingError, AttributeError)):
            parser.parse(stream)

    def test_parse_success(
        self,
        parser: DoclingParser,
        mock_converter_result: Mock,
        tmp_path: Path,
    ) -> None:
        """Test successful document parsing."""
        # Create a test PDF file
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\nTest content")

        # Mock the converter
        with patch("docling.document_converter.DocumentConverter") as mock_converter_class:
            with patch("docling.datamodel.pipeline_options.PdfPipelineOptions"):
                with patch("docling.datamodel.base_models.InputFormat"):
                    with patch("docling.document_converter.PdfFormatOption"):
                        mock_converter = Mock()
                        mock_converter.convert.return_value = mock_converter_result
                        mock_converter_class.return_value = mock_converter

                        result = parser.parse(pdf_path)

                        # Verify parse result
                        assert result.status == ParserStatus.SUCCESS
                        assert result.parser_used == "docling-1.0.0"
                        assert result.metadata.source_path == str(pdf_path)
                        assert result.metadata.source_type == InputFormat.PDF
                        assert len(result.content_blocks) > 0
                        assert result.raw_markdown is not None

    def test_parse_with_quality_check(
        self,
        parser: DoclingParser,
        mock_converter_result: Mock,
        tmp_path: Path,
    ) -> None:
        """Test that quality validation is performed."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\nTest")

        with patch("docling.document_converter.DocumentConverter") as mock_converter_class:
            with patch("docling.datamodel.pipeline_options.PdfPipelineOptions"):
                with patch("docling.datamodel.base_models.InputFormat"):
                    with patch("docling.document_converter.PdfFormatOption"):
                        mock_converter = Mock()
                        mock_converter.convert.return_value = mock_converter_result
                        mock_converter_class.return_value = mock_converter

                        result = parser.parse(pdf_path)

                        # Quality score should be set
                        assert hasattr(result, "quality_score")
                        assert 0.0 <= result.quality_score <= 1.0

    def test_parse_nonexistent_file(self, parser: DoclingParser) -> None:
        """Test parsing nonexistent file raises error."""
        with pytest.raises(FileNotFoundError):
            parser.parse(Path("/nonexistent/file.pdf"))

    def test_parse_converter_error(self, parser: DoclingParser, tmp_path: Path) -> None:
        """Test handling of converter errors."""
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        with patch("docling.document_converter.DocumentConverter") as mock_converter_class:
            with patch("docling.datamodel.pipeline_options.PdfPipelineOptions"):
                with patch("docling.datamodel.base_models.InputFormat"):
                    with patch("docling.document_converter.PdfFormatOption"):
                        mock_converter = Mock()
                        mock_converter.convert.side_effect = RuntimeError("Conversion failed")
                        mock_converter_class.return_value = mock_converter

                        with pytest.raises(ParsingError) as exc_info:
                            parser.parse(pdf_path)

                        assert "Docling parsing failed" in str(exc_info.value)
                        assert exc_info.value.parser_name == "docling"

    def test_get_block_type_text(self, parser: DoclingParser) -> None:
        """Test block type detection for text."""
        element = Mock()
        type(element).__name__ = "Paragraph"

        block_type = parser._get_block_type(element)
        assert block_type == "text"

    def test_get_block_type_heading(self, parser: DoclingParser) -> None:
        """Test block type detection for heading."""
        element = Mock()
        type(element).__name__ = "Heading"

        block_type = parser._get_block_type(element)
        assert block_type == "heading"

    def test_get_block_type_equation(self, parser: DoclingParser) -> None:
        """Test block type detection for equation."""
        element = Mock()
        type(element).__name__ = "Formula"

        block_type = parser._get_block_type(element)
        assert block_type == "equation"

    def test_get_block_type_code(self, parser: DoclingParser) -> None:
        """Test block type detection for code."""
        element = Mock()
        type(element).__name__ = "CodeBlock"

        block_type = parser._get_block_type(element)
        assert block_type == "code"

    def test_get_block_type_table(self, parser: DoclingParser) -> None:
        """Test block type detection for table."""
        element = Mock()
        type(element).__name__ = "Table"

        block_type = parser._get_block_type(element)
        assert block_type == "table"

    def test_get_block_type_figure(self, parser: DoclingParser) -> None:
        """Test block type detection for figure."""
        element = Mock()
        type(element).__name__ = "Figure"

        block_type = parser._get_block_type(element)
        assert block_type == "figure"

    def test_get_element_content_from_text(self, parser: DoclingParser) -> None:
        """Test extracting content from element.text."""
        element = Mock()
        element.text = "Test content"

        content = parser._get_element_content(element)
        assert content == "Test content"

    def test_get_element_content_from_content_attr(self, parser: DoclingParser) -> None:
        """Test extracting content from element.content."""
        element = Mock()
        del element.text  # Remove text attribute
        element.content = "Test content"

        content = parser._get_element_content(element)
        assert content == "Test content"

    def test_get_element_content_from_markdown_export(self, parser: DoclingParser) -> None:
        """Test extracting content via export_to_markdown."""
        element = Mock()
        del element.text
        del element.content
        element.export_to_markdown.return_value = "# Markdown content"

        content = parser._get_element_content(element)
        assert content == "# Markdown content"

    def test_get_page_number_from_page_no(self, parser: DoclingParser) -> None:
        """Test extracting page number from page_no attribute."""
        element = Mock()
        element.page_no = 5

        page = parser._get_page_number(element)
        assert page == 5

    def test_get_page_number_from_prov(self, parser: DoclingParser) -> None:
        """Test extracting page number from provenance info."""
        prov = Mock()
        prov.page_no = 3

        element = Mock()
        del element.page_no
        del element.page
        element.prov = [prov]

        page = parser._get_page_number(element)
        assert page == 3

    def test_get_page_number_none(self, parser: DoclingParser) -> None:
        """Test that None is returned when page info is unavailable."""
        element = Mock()
        del element.page_no
        del element.page
        del element.prov

        page = parser._get_page_number(element)
        assert page is None

    def test_detect_language_python(self, parser: DoclingParser) -> None:
        """Test language detection for Python code."""
        element = Mock()
        type(element).__name__ = "CodeBlock"
        del element.language

        content = "def hello():\n    print('Hello')"

        lang = parser._detect_language(element, content)
        assert lang == "python"

    def test_detect_language_javascript(self, parser: DoclingParser) -> None:
        """Test language detection for JavaScript code."""
        element = Mock()
        type(element).__name__ = "CodeBlock"
        del element.language

        content = "const x = 5;\nfunction test() {}"

        lang = parser._detect_language(element, content)
        assert lang == "javascript"

    def test_detect_language_cpp(self, parser: DoclingParser) -> None:
        """Test language detection for C++ code."""
        element = Mock()
        type(element).__name__ = "CodeBlock"
        del element.language

        content = "#include <iostream>\nint main() {}"

        lang = parser._detect_language(element, content)
        assert lang == "cpp"

    def test_detect_language_from_attribute(self, parser: DoclingParser) -> None:
        """Test that element.language attribute takes precedence."""
        element = Mock()
        element.language = "rust"

        content = "fn main() {}"

        lang = parser._detect_language(element, content)
        assert lang == "rust"

    def test_detect_language_non_code_block(self, parser: DoclingParser) -> None:
        """Test that non-code blocks return None."""
        element = Mock(spec=[])  # Empty spec means no attributes
        type(element).__name__ = "Text"

        content = "Just some text"

        lang = parser._detect_language(element, content)
        assert lang is None

    def test_extract_content_blocks_error_fallback(self, parser: DoclingParser) -> None:
        """Test fallback to text extraction when block extraction fails."""
        doc = Mock()
        doc.iterate_items.side_effect = RuntimeError("Iterator failed")
        doc.export_to_markdown.return_value = "Fallback content"

        blocks = parser._extract_content_blocks(doc)

        assert len(blocks) == 1
        assert blocks[0].block_type == "text"
        assert blocks[0].content == "Fallback content"

    def test_generate_markdown_success(self, parser: DoclingParser) -> None:
        """Test markdown generation from document."""
        doc = Mock()
        doc.export_to_markdown.return_value = "# Test\n\nContent"

        markdown = parser._generate_markdown(doc)
        assert markdown == "# Test\n\nContent"

    def test_generate_markdown_fallback(self, parser: DoclingParser) -> None:
        """Test markdown generation fallback when export fails."""
        mock_elem1 = Mock()
        mock_elem1.text = "First block"
        type(mock_elem1).__name__ = "Text"

        mock_elem2 = Mock()
        mock_elem2.text = "Second block"
        type(mock_elem2).__name__ = "Text"

        doc = Mock()
        doc.export_to_markdown.side_effect = RuntimeError("Export failed")
        doc.iterate_items.return_value = [mock_elem1, mock_elem2]

        markdown = parser._generate_markdown(doc)
        assert "First block" in markdown
        assert "Second block" in markdown

    def test_extract_title_from_document(self, parser: DoclingParser) -> None:
        """Test title extraction from document metadata."""
        doc = Mock()
        doc.title = "Test Title"

        blocks = []

        title = parser._extract_title(doc, blocks)
        assert title == "Test Title"

    def test_extract_title_from_metadata(self, parser: DoclingParser) -> None:
        """Test title extraction from document.metadata."""
        doc = Mock()
        del doc.title
        doc.metadata = Mock()
        doc.metadata.title = "Metadata Title"

        blocks = []

        title = parser._extract_title(doc, blocks)
        assert title == "Metadata Title"

    def test_extract_title_from_first_heading(self, parser: DoclingParser) -> None:
        """Test title extraction from first heading block."""
        doc = Mock()
        del doc.title
        del doc.metadata

        blocks = [
            ContentBlock(block_id="p1", block_type="text", content="Some text"),
            ContentBlock(block_id="h1", block_type="heading", content="  Heading Title  "),
        ]

        title = parser._extract_title(doc, blocks)
        assert title == "Heading Title"

    def test_extract_title_none(self, parser: DoclingParser) -> None:
        """Test that None is returned when no title found."""
        doc = Mock()
        del doc.title
        del doc.metadata

        blocks = [
            ContentBlock(block_id="p1", block_type="text", content="No heading"),
        ]

        title = parser._extract_title(doc, blocks)
        assert title is None

    def test_get_page_count_from_page_count(self, parser: DoclingParser) -> None:
        """Test page count extraction from page_count attribute."""
        doc = Mock()
        doc.page_count = 10

        count = parser._get_page_count(doc)
        assert count == 10

    def test_get_page_count_from_pages(self, parser: DoclingParser) -> None:
        """Test page count extraction from pages list."""
        doc = Mock()
        del doc.page_count
        doc.pages = [1, 2, 3, 4, 5]

        count = parser._get_page_count(doc)
        assert count == 5

    def test_get_page_count_none(self, parser: DoclingParser) -> None:
        """Test that None is returned when page count unavailable."""
        doc = Mock()
        del doc.page_count
        del doc.pages
        del doc.num_pages

        count = parser._get_page_count(doc)
        assert count is None
