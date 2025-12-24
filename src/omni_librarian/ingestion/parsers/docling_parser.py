"""
Docling-based PDF parser with excellent math and code preservation.

Docling (IBM's Document Intelligence) uses Granite-Docling-258M, a vision-language
model specifically trained on:
- SynthFormulaNet: Mathematical expressions -> LaTeX
- SynthCodeNet: Code in 50+ languages

This makes it ideal for physics and technical documents where equation
and code fidelity is critical.
"""

import hashlib
from pathlib import Path
from typing import BinaryIO

from loguru import logger

from omni_librarian.core.exceptions import ParsingError
from omni_librarian.core.models import (
    ContentBlock,
    DocumentMetadata,
    InputFormat,
    ParsedDocument,
    ParserStatus,
)
from omni_librarian.ingestion.parsers.base import BaseParser, ParserConfig
from omni_librarian.ingestion.validation.quality import QualityValidator


class DoclingParser(BaseParser):
    """
    PDF parser using IBM's Docling for math-safe extraction.

    Docling provides superior handling of:
    - Mathematical equations (converted to LaTeX)
    - Code blocks (with language detection)
    - Tables (structured extraction)
    - Complex layouts (multi-column, figures)

    Examples
    --------
    >>> parser = DoclingParser()
    >>> doc = parser.parse(Path("physics_textbook.pdf"))
    >>> print(doc.metadata.equation_count)
    142
    """

    VERSION = "1.0.0"

    def __init__(self, config: ParserConfig | None = None) -> None:
        """
        Initialize Docling parser.

        Parameters
        ----------
        config : ParserConfig | None
            Parser configuration. Uses defaults if None.
        """
        super().__init__(config)
        self._converter = None
        self._validator = QualityValidator()
        logger.debug("DoclingParser initialized")

    @property
    def name(self) -> str:
        """Return parser name."""
        return "docling"

    @property
    def version(self) -> str:
        """Return parser version."""
        return self.VERSION

    @property
    def supported_formats(self) -> set[InputFormat]:
        """Return supported formats."""
        return {InputFormat.PDF, InputFormat.DOCX}

    def _get_converter(self):
        """Lazy initialization of Docling converter."""
        if self._converter is None:
            try:
                from docling.datamodel.base_models import InputFormat as DoclingInputFormat
                from docling.datamodel.pipeline_options import PdfPipelineOptions
                from docling.document_converter import DocumentConverter, PdfFormatOption

                # Configure pipeline for optimal math/code extraction
                pipeline_options = PdfPipelineOptions()
                pipeline_options.do_ocr = self.config.enable_ocr
                pipeline_options.do_table_structure = self.config.extract_tables

                self._converter = DocumentConverter(
                    format_options={
                        DoclingInputFormat.PDF: PdfFormatOption(
                            pipeline_options=pipeline_options,
                        )
                    }
                )
                logger.info("Docling converter initialized")
            except ImportError as e:
                raise ParsingError(
                    f"Docling not installed: {e}. Install with: uv add docling",
                    parser_name=self.name,
                ) from e
        return self._converter

    def parse(self, source: Path | str | BinaryIO) -> ParsedDocument:
        """
        Parse a document using Docling.

        Parameters
        ----------
        source : Path | str | BinaryIO
            Document source (file path or binary stream).

        Returns
        -------
        ParsedDocument
            Parsed document with metadata and content blocks.

        Raises
        ------
        ParsingError
            If parsing fails.
        """
        # Validate source
        if isinstance(source, BinaryIO):
            raise ParsingError(
                "Docling requires file path, not binary stream",
                parser_name=self.name,
            )

        path = self.validate_source(source)
        logger.info(f"Parsing {path.name} with Docling")

        try:
            converter = self._get_converter()

            # Convert document
            result = converter.convert(str(path))

            # Extract document from result
            doc = result.document

            # Build content blocks
            content_blocks = self._extract_content_blocks(doc)

            # Generate markdown
            raw_markdown = self._generate_markdown(doc)

            # Extract metadata
            metadata = self._extract_metadata(path, doc, content_blocks)

            # Create parsed document
            parsed_doc = ParsedDocument(
                metadata=metadata,
                content_blocks=content_blocks,
                raw_markdown=raw_markdown,
                parser_used=self.get_identifier(),
                status=ParserStatus.SUCCESS,
            )

            # Validate quality
            report = self._validator.validate(parsed_doc)
            parsed_doc.quality_score = report.overall_score
            parsed_doc.warnings = report.warnings + report.issues

            if not report.is_acceptable:
                parsed_doc.status = ParserStatus.PARTIAL_SUCCESS

            logger.info(
                f"Parsed {path.name}: {len(content_blocks)} blocks, "
                f"quality={report.overall_score:.2f}"
            )

            return parsed_doc

        except ImportError as e:
            raise ParsingError(
                f"Docling import error: {e}",
                source_path=str(path) if isinstance(source, (Path, str)) else None,
                parser_name=self.name,
            ) from e
        except Exception as e:
            raise ParsingError(
                f"Docling parsing failed: {e}",
                source_path=str(path) if isinstance(source, (Path, str)) else None,
                parser_name=self.name,
                details={"error_type": type(e).__name__},
            ) from e

    def _extract_content_blocks(self, doc) -> list[ContentBlock]:
        """Extract content blocks from Docling document."""
        blocks = []
        block_counter = 0

        try:
            # Iterate through document elements
            for item in doc.iterate_items():
                element = item[1] if isinstance(item, tuple) else item

                block_type = self._get_block_type(element)
                content = self._get_element_content(element)

                if not content.strip():
                    continue

                block = ContentBlock(
                    block_id=f"block_{block_counter}",
                    block_type=block_type,
                    content=content,
                    page_number=self._get_page_number(element),
                    language=self._detect_language(element, content),
                )
                blocks.append(block)
                block_counter += 1

        except Exception as e:
            logger.warning(f"Error extracting content blocks: {e}")
            # Fall back to text extraction
            try:
                text = doc.export_to_markdown()
                blocks.append(
                    ContentBlock(
                        block_id="block_0",
                        block_type="text",
                        content=text,
                    )
                )
            except Exception:
                pass

        return blocks

    def _get_block_type(self, element) -> str:
        """Determine block type from Docling element."""
        element_type = type(element).__name__.lower()

        type_mapping = {
            "text": "text",
            "paragraph": "text",
            "heading": "heading",
            "title": "heading",
            "table": "table",
            "code": "code",
            "codeblock": "code",
            "formula": "equation",
            "equation": "equation",
            "math": "equation",
            "figure": "figure",
            "image": "figure",
            "list": "list",
        }

        for key, value in type_mapping.items():
            if key in element_type:
                return value

        return "text"

    def _get_element_content(self, element) -> str:
        """Extract content from Docling element."""
        # Try various methods to get content
        if hasattr(element, "text"):
            return str(element.text)
        if hasattr(element, "content"):
            return str(element.content)
        if hasattr(element, "export_to_markdown"):
            return element.export_to_markdown()
        if hasattr(element, "__str__"):
            return str(element)
        return ""

    def _get_page_number(self, element) -> int | None:
        """Get page number from element if available."""
        if hasattr(element, "page_no"):
            return element.page_no
        if hasattr(element, "page"):
            return element.page
        if hasattr(element, "prov") and element.prov:
            # Docling provenance info
            prov = element.prov[0] if isinstance(element.prov, list) else element.prov
            if hasattr(prov, "page_no"):
                return prov.page_no
        return None

    def _detect_language(self, element, content: str) -> str | None:
        """Detect programming language for code blocks."""
        if hasattr(element, "language"):
            return element.language

        # Basic heuristic detection
        if self._get_block_type(element) != "code":
            return None

        language_hints = {
            "def ": "python",
            "import ": "python",
            "from ": "python",
            "function ": "javascript",
            "const ": "javascript",
            "let ": "javascript",
            "#include": "cpp",
            "public class": "java",
            "func ": "go",
            "fn ": "rust",
        }

        for hint, lang in language_hints.items():
            if hint in content[:100]:
                return lang

        return None

    def _generate_markdown(self, doc) -> str:
        """Generate markdown from Docling document."""
        try:
            return doc.export_to_markdown()
        except Exception as e:
            logger.warning(f"Markdown export failed: {e}")
            # Fall back to concatenating block content
            parts = []
            for item in doc.iterate_items():
                element = item[1] if isinstance(item, tuple) else item
                content = self._get_element_content(element)
                if content.strip():
                    parts.append(content)
            return "\n\n".join(parts)

    def _extract_metadata(
        self,
        path: Path,
        doc,
        blocks: list[ContentBlock],
    ) -> DocumentMetadata:
        """Extract metadata from document."""
        # Calculate file hash
        with path.open("rb") as f:
            file_hash = hashlib.sha256(f.read()).hexdigest()

        # Get file size
        file_size = path.stat().st_size

        # Try to extract title
        title = self._extract_title(doc, blocks)

        # Count content types
        equation_count = sum(1 for b in blocks if b.block_type == "equation")
        code_count = sum(1 for b in blocks if b.block_type == "code")
        word_count = sum(len(b.content.split()) for b in blocks)

        # Try to get page count
        page_count = self._get_page_count(doc)

        return DocumentMetadata(
            source_path=str(path),
            source_type=InputFormat.PDF,
            file_hash=file_hash,
            file_size_bytes=file_size,
            title=title,
            page_count=page_count,
            word_count=word_count,
            equation_count=equation_count,
            code_block_count=code_count,
        )

    def _extract_title(self, doc, blocks: list[ContentBlock]) -> str | None:
        """Extract document title."""
        # Try document metadata
        if hasattr(doc, "title") and doc.title:
            return doc.title
        if hasattr(doc, "metadata"):
            meta = doc.metadata
            if hasattr(meta, "title") and meta.title:
                return meta.title

        # Fall back to first heading
        for block in blocks[:5]:
            if block.block_type == "heading":
                return block.content.strip()

        return None

    def _get_page_count(self, doc) -> int | None:
        """Get document page count."""
        if hasattr(doc, "page_count"):
            return doc.page_count
        if hasattr(doc, "pages"):
            return len(doc.pages)
        if hasattr(doc, "num_pages"):
            return doc.num_pages
        return None
