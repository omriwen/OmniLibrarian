"""
Marker-based PDF parser as fallback with LLM enhancement option.

Marker is a deep-learning based PDF converter that can optionally use
LLM enhancement (via Gemini or other models) for improved accuracy
on complex documents.

This parser serves as a fallback when Docling fails quality checks,
especially for scanned documents or unusual layouts.
"""

import hashlib
import re
import tempfile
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


class MarkerParser(BaseParser):
    """
    PDF parser using Marker with optional LLM enhancement.

    Marker provides:
    - Deep learning-based OCR for scanned documents
    - LLM enhancement for better math/text extraction
    - Multi-format output (markdown, JSON)

    Use this as a fallback when Docling's quality is insufficient.

    Examples
    --------
    >>> config = ParserConfig(use_llm=True)  # Enable LLM enhancement
    >>> parser = MarkerParser(config)
    >>> doc = parser.parse(Path("scanned_notes.pdf"))
    """

    VERSION = "1.0.0"

    def __init__(self, config: ParserConfig | None = None) -> None:
        """
        Initialize Marker parser.

        Parameters
        ----------
        config : ParserConfig | None
            Parser configuration. If use_llm=True, enables Gemini enhancement.
        """
        super().__init__(config)
        self._validator = QualityValidator()
        logger.debug(f"MarkerParser initialized (use_llm={self.config.use_llm})")

    @property
    def name(self) -> str:
        """Return parser name."""
        return "marker"

    @property
    def version(self) -> str:
        """Return parser version."""
        return self.VERSION

    @property
    def supported_formats(self) -> set[InputFormat]:
        """Return supported formats."""
        return {InputFormat.PDF}

    def parse(self, source: Path | str | BinaryIO) -> ParsedDocument:
        """
        Parse a PDF using Marker.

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
        # Handle binary stream
        if isinstance(source, BinaryIO):
            return self._parse_from_stream(source)

        path = self.validate_source(source)
        logger.info(f"Parsing {path.name} with Marker (use_llm={self.config.use_llm})")

        try:
            # Import marker
            from marker.converters.pdf import PdfConverter  # type: ignore[import-untyped]
            from marker.models import create_model_dict  # type: ignore[import-untyped]

            # Create model dictionary
            model_dict = create_model_dict()

            # Create converter
            converter = PdfConverter(artifact_dict=model_dict)

            # Configure based on settings
            converter_kwargs = {}
            if self.config.use_llm:
                converter_kwargs["use_llm"] = True
            if self.config.enable_ocr:
                converter_kwargs["force_ocr"] = True

            # Convert document
            rendered = converter(str(path), **converter_kwargs)

            # Extract markdown
            raw_markdown = rendered.markdown

            # Parse markdown into content blocks
            content_blocks = self._parse_markdown_to_blocks(raw_markdown)

            # Extract metadata
            metadata = self._extract_metadata(path, rendered, content_blocks)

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
                f"Marker not installed: {e}. Install with: uv add marker-pdf",
                source_path=str(path),
                parser_name=self.name,
            ) from e
        except Exception as e:
            raise ParsingError(
                f"Marker parsing failed: {e}",
                source_path=str(path),
                parser_name=self.name,
                details={"error_type": type(e).__name__},
            ) from e

    def _parse_from_stream(self, stream: BinaryIO) -> ParsedDocument:
        """Parse from binary stream by creating temp file."""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(stream.read())
            tmp_path = Path(tmp.name)

        try:
            return self.parse(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)

    def _parse_markdown_to_blocks(self, markdown: str) -> list[ContentBlock]:
        """Parse markdown into typed content blocks."""
        blocks = []
        block_counter = 0

        # Patterns for different block types
        patterns = {
            "heading": re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE),
            "code_block": re.compile(r"```(\w*)\n([\s\S]*?)```", re.MULTILINE),
            "math_display": re.compile(r"\$\$([\s\S]*?)\$\$", re.MULTILINE),
            "latex_env": re.compile(
                r"\\begin\{(equation|align|gather|multline)\*?\}([\s\S]*?)"
                r"\\end\{\1\*?\}",
                re.MULTILINE,
            ),
            "table": re.compile(r"^\|.+\|$[\s\S]*?(?=\n\n|\Z)", re.MULTILINE),
        }

        # Find all special blocks with their positions
        special_blocks: list[tuple[int, int, str, str]] = []

        for block_type, pattern in patterns.items():
            for match in pattern.finditer(markdown):
                special_blocks.append((match.start(), match.end(), block_type, match.group()))

        # Sort by position
        special_blocks.sort(key=lambda x: x[0])

        # Remove overlapping
        filtered_blocks = []
        last_end = 0
        for start, end, btype, content in special_blocks:
            if start >= last_end:
                filtered_blocks.append((start, end, btype, content))
                last_end = end

        # Process text and special blocks
        current_pos = 0
        for start, end, block_type, content in filtered_blocks:
            # Add text before this block
            if start > current_pos:
                text = markdown[current_pos:start].strip()
                if text:
                    blocks.append(
                        ContentBlock(
                            block_id=f"block_{block_counter}",
                            block_type="text",
                            content=text,
                        )
                    )
                    block_counter += 1

            # Add special block
            block_type_map = {
                "heading": "heading",
                "code_block": "code",
                "math_display": "equation",
                "latex_env": "equation",
                "table": "table",
            }

            blocks.append(
                ContentBlock(
                    block_id=f"block_{block_counter}",
                    block_type=block_type_map.get(block_type, "text"),
                    content=content,
                    language=self._extract_code_language(content)
                    if block_type == "code_block"
                    else None,
                )
            )
            block_counter += 1
            current_pos = end

        # Add remaining text
        if current_pos < len(markdown):
            text = markdown[current_pos:].strip()
            if text:
                blocks.append(
                    ContentBlock(
                        block_id=f"block_{block_counter}",
                        block_type="text",
                        content=text,
                    )
                )

        return blocks

    def _extract_code_language(self, content: str) -> str | None:
        """Extract language from code block."""
        match = re.match(r"```(\w+)", content)
        return match.group(1) if match else None

    def _extract_metadata(
        self,
        path: Path,
        rendered,
        blocks: list[ContentBlock],
    ) -> DocumentMetadata:
        """Extract metadata from document."""
        # Calculate file hash
        with path.open("rb") as f:
            file_hash = hashlib.sha256(f.read()).hexdigest()

        # Get file size
        file_size = path.stat().st_size

        # Extract title from first heading or metadata
        title = None
        if hasattr(rendered, "metadata") and rendered.metadata:
            title = rendered.metadata.get("title")

        if not title:
            for block in blocks[:5]:
                if block.block_type == "heading":
                    # Extract just the heading text
                    title = re.sub(r"^#+\s*", "", block.content).strip()
                    break

        # Count content types
        equation_count = sum(1 for b in blocks if b.block_type == "equation")
        code_count = sum(1 for b in blocks if b.block_type == "code")
        word_count = sum(len(b.content.split()) for b in blocks)

        return DocumentMetadata(
            source_path=str(path),
            source_type=InputFormat.PDF,
            file_hash=file_hash,
            file_size_bytes=file_size,
            title=title,
            word_count=word_count,
            equation_count=equation_count,
            code_block_count=code_count,
        )
