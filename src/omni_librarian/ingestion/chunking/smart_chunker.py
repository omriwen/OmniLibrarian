"""
Context-aware document chunking that preserves math and code integrity.

This module implements "smart chunking" that never splits:
- Mathematical equations ($$...$$ or $...$)
- Code blocks (```...```)
- Derivation sequences (consecutive equations with explanatory text)

The chunker treats these as atomic blocks, ensuring that mathematical
derivations remain coherent for embedding and retrieval.
"""

import re
import uuid
from dataclasses import dataclass
from enum import Enum

from loguru import logger

from omni_librarian.core.models import Chunk, DocumentMetadata, ParsedDocument


class BlockType(str, Enum):
    """Types of content blocks in markdown."""

    TEXT = "text"
    HEADING = "heading"
    MATH_DISPLAY = "math_display"  # $$...$$
    MATH_INLINE = "math_inline"  # $...$
    CODE_BLOCK = "code_block"  # ```...```
    TABLE = "table"
    LIST = "list"
    BLOCKQUOTE = "blockquote"


@dataclass
class ContentBlock:
    """A block of content with type information."""

    content: str
    block_type: BlockType
    heading_level: int = 0  # For heading blocks
    language: str = ""  # For code blocks
    is_atomic: bool = False  # Should not be split

    @property
    def token_estimate(self) -> int:
        """Estimate token count (rough: 4 chars per token)."""
        return len(self.content) // 4


@dataclass
class ChunkerConfig:
    """
    Configuration for smart chunking.

    Attributes
    ----------
    max_tokens : int
        Maximum tokens per chunk (default: 512).
    overlap_tokens : int
        Token overlap between chunks (default: 50).
    min_chunk_tokens : int
        Minimum tokens for a valid chunk (default: 100).
    preserve_headings : bool
        Include section headings in each chunk (default: True).
    preserve_math_context : bool
        Keep explanatory text with equations (default: True).
    derivation_sequence_threshold : int
        Max equations in a derivation to keep together (default: 5).
    """

    max_tokens: int = 512
    overlap_tokens: int = 50
    min_chunk_tokens: int = 100
    preserve_headings: bool = True
    preserve_math_context: bool = True
    derivation_sequence_threshold: int = 5


class SmartChunker:
    """
    Markdown-aware text chunker that preserves math and code integrity.

    This chunker is specifically designed for physics and technical content:
    - Never splits mathematical equations mid-expression
    - Keeps derivation sequences together when possible
    - Preserves code block formatting
    - Maintains section context through headings

    Examples
    --------
    >>> chunker = SmartChunker(ChunkerConfig(max_tokens=512))
    >>> chunks = chunker.chunk(parsed_document)
    >>> for chunk in chunks:
    ...     print(f"Chunk {chunk.id}: {chunk.token_count} tokens")
    """

    # Regex patterns for block detection
    PATTERNS = {
        "math_display": re.compile(r"\$\$[\s\S]*?\$\$", re.MULTILINE),
        "math_inline": re.compile(r"(?<!\$)\$(?!\$)([^\$\n]+?)\$(?!\$)"),
        "code_block": re.compile(r"```(\w*)\n([\s\S]*?)```", re.MULTILINE),
        "heading": re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE),
        "latex_env": re.compile(
            r"\\begin\{(equation|align|gather|multline)\*?\}[\s\S]*?"
            r"\\end\{\1\*?\}",
            re.MULTILINE,
        ),
        "table": re.compile(r"^\|.+\|$[\s\S]*?(?=\n\n|\Z)", re.MULTILINE),
        "list_item": re.compile(r"^[\s]*[-*+]\s+.+$", re.MULTILINE),
        "numbered_list": re.compile(r"^[\s]*\d+\.\s+.+$", re.MULTILINE),
        "blockquote": re.compile(r"^>.*$", re.MULTILINE),
    }

    # Derivation markers that indicate equations should stay together
    DERIVATION_MARKERS = [
        "therefore",
        "thus",
        "hence",
        "so we have",
        "which gives",
        "this gives",
        "we get",
        "we obtain",
        "it follows",
        "from equation",
        "substituting",
        "rearranging",
        "simplifying",
        "expanding",
        "integrating",
        "differentiating",
    ]

    def __init__(self, config: ChunkerConfig | None = None) -> None:
        """
        Initialize the smart chunker.

        Parameters
        ----------
        config : ChunkerConfig | None
            Chunking configuration. Uses defaults if None.
        """
        self.config = config or ChunkerConfig()
        logger.debug(f"SmartChunker initialized with max_tokens={self.config.max_tokens}")

    def chunk(self, document: ParsedDocument) -> list[Chunk]:
        """
        Chunk a parsed document into embedding-ready chunks.

        Parameters
        ----------
        document : ParsedDocument
            The parsed document to chunk.

        Returns
        -------
        list[Chunk]
            List of chunks ready for embedding.
        """
        logger.info(f"Chunking document: {document.metadata.source_path}")

        # Parse markdown into blocks
        blocks = self._parse_into_blocks(document.raw_markdown)
        logger.debug(f"Parsed {len(blocks)} content blocks")

        # Group blocks that should stay together
        block_groups = self._group_related_blocks(blocks)
        logger.debug(f"Created {len(block_groups)} block groups")

        # Create chunks from block groups
        chunks = self._create_chunks(block_groups, document.metadata)
        logger.info(f"Created {len(chunks)} chunks from document")

        return chunks

    def chunk_markdown(self, markdown: str, metadata: DocumentMetadata) -> list[Chunk]:
        """
        Chunk raw markdown content directly.

        Parameters
        ----------
        markdown : str
            Raw markdown content.
        metadata : DocumentMetadata
            Document metadata for the chunks.

        Returns
        -------
        list[Chunk]
            List of chunks ready for embedding.
        """
        blocks = self._parse_into_blocks(markdown)
        block_groups = self._group_related_blocks(blocks)
        return self._create_chunks(block_groups, metadata)

    def _parse_into_blocks(self, markdown: str) -> list[ContentBlock]:
        """Parse markdown into typed content blocks."""
        blocks: list[ContentBlock] = []

        # Find all special blocks first (math, code, etc.)
        special_spans: list[tuple[int, int, ContentBlock]] = []

        # Display math ($$...$$)
        for match in self.PATTERNS["math_display"].finditer(markdown):
            block = ContentBlock(
                content=match.group(),
                block_type=BlockType.MATH_DISPLAY,
                is_atomic=True,
            )
            special_spans.append((match.start(), match.end(), block))

        # LaTeX environments
        for match in self.PATTERNS["latex_env"].finditer(markdown):
            block = ContentBlock(
                content=match.group(),
                block_type=BlockType.MATH_DISPLAY,
                is_atomic=True,
            )
            special_spans.append((match.start(), match.end(), block))

        # Code blocks
        for match in self.PATTERNS["code_block"].finditer(markdown):
            block = ContentBlock(
                content=match.group(),
                block_type=BlockType.CODE_BLOCK,
                language=match.group(1) or "",
                is_atomic=True,
            )
            special_spans.append((match.start(), match.end(), block))

        # Sort by position
        special_spans.sort(key=lambda x: x[0])

        # Remove overlapping spans (keep first occurrence)
        filtered_spans: list[tuple[int, int, ContentBlock]] = []
        last_end = 0
        for start, end, block in special_spans:
            if start >= last_end:
                filtered_spans.append((start, end, block))
                last_end = end

        # Now process text between special blocks
        current_pos = 0
        for start, end, special_block in filtered_spans:
            # Process text before this special block
            if start > current_pos:
                text_between = markdown[current_pos:start]
                text_blocks = self._parse_text_section(text_between)
                blocks.extend(text_blocks)

            # Add the special block
            blocks.append(special_block)
            current_pos = end

        # Process remaining text
        if current_pos < len(markdown):
            text_blocks = self._parse_text_section(markdown[current_pos:])
            blocks.extend(text_blocks)

        return blocks

    def _parse_text_section(self, text: str) -> list[ContentBlock]:
        """Parse a text section into blocks (headings, paragraphs, etc.)."""
        blocks: list[ContentBlock] = []

        # Split by paragraph
        paragraphs = re.split(r"\n\n+", text)

        for para in paragraphs:
            para = para.strip()
            if not para:
                continue

            # Check for heading
            heading_match = self.PATTERNS["heading"].match(para)
            if heading_match:
                blocks.append(
                    ContentBlock(
                        content=para,
                        block_type=BlockType.HEADING,
                        heading_level=len(heading_match.group(1)),
                    )
                )
                continue

            # Check for table
            if para.startswith("|") and "|" in para:
                blocks.append(
                    ContentBlock(
                        content=para,
                        block_type=BlockType.TABLE,
                        is_atomic=True,
                    )
                )
                continue

            # Check for list
            if self.PATTERNS["list_item"].match(para) or self.PATTERNS["numbered_list"].match(para):
                blocks.append(
                    ContentBlock(
                        content=para,
                        block_type=BlockType.LIST,
                    )
                )
                continue

            # Check for blockquote
            if para.startswith(">"):
                blocks.append(
                    ContentBlock(
                        content=para,
                        block_type=BlockType.BLOCKQUOTE,
                    )
                )
                continue

            # Regular text
            blocks.append(
                ContentBlock(
                    content=para,
                    block_type=BlockType.TEXT,
                )
            )

        return blocks

    def _group_related_blocks(self, blocks: list[ContentBlock]) -> list[list[ContentBlock]]:
        """
        Group blocks that should stay together.

        Groups:
        - Derivation sequences (equation -> explanation -> equation)
        - Headings with immediately following content
        - Short consecutive equations
        """
        if not blocks:
            return []

        groups: list[list[ContentBlock]] = []
        current_group: list[ContentBlock] = []
        in_derivation = False
        equation_count = 0

        for i, block in enumerate(blocks):
            # Always start new group with heading (unless very short)
            if block.block_type == BlockType.HEADING:
                if current_group:
                    groups.append(current_group)
                current_group = [block]
                in_derivation = False
                equation_count = 0
                continue

            # Track derivation sequences
            if block.block_type == BlockType.MATH_DISPLAY:
                equation_count += 1

                # Check if this is part of a derivation
                if self._is_derivation_context(blocks, i):
                    in_derivation = True

                # If too many equations, split
                if equation_count > self.config.derivation_sequence_threshold:
                    if current_group:
                        groups.append(current_group)
                    current_group = [block]
                    equation_count = 1
                    continue

            # Check if text mentions derivation
            if block.block_type == BlockType.TEXT and any(
                marker in block.content.lower() for marker in self.DERIVATION_MARKERS
            ):
                in_derivation = True

            # Check if group is getting too large
            current_tokens = sum(b.token_estimate for b in current_group) + block.token_estimate

            if (
                current_tokens > self.config.max_tokens * 0.8
                and not in_derivation
                and not block.is_atomic
            ):
                # Group is large - split if not in derivation and not atomic
                if current_group:
                    groups.append(current_group)
                current_group = [block]
                in_derivation = False
                equation_count = 0 if block.block_type != BlockType.MATH_DISPLAY else 1
                continue

            current_group.append(block)

            # Reset derivation tracking after completing one
            if (
                in_derivation
                and block.block_type == BlockType.TEXT
                and i + 1 < len(blocks)
                and blocks[i + 1].block_type != BlockType.MATH_DISPLAY
            ):
                in_derivation = False

        if current_group:
            groups.append(current_group)

        return groups

    def _is_derivation_context(self, blocks: list[ContentBlock], index: int) -> bool:
        """Check if equation at index is part of a derivation."""
        # Look at surrounding blocks
        start = max(0, index - 2)
        end = min(len(blocks), index + 3)

        equation_count = 0
        has_derivation_text = False

        for i in range(start, end):
            if blocks[i].block_type == BlockType.MATH_DISPLAY:
                equation_count += 1
            if blocks[i].block_type == BlockType.TEXT and any(
                marker in blocks[i].content.lower() for marker in self.DERIVATION_MARKERS
            ):
                has_derivation_text = True

        return equation_count >= 2 or has_derivation_text

    def _create_chunks(
        self,
        block_groups: list[list[ContentBlock]],
        metadata: DocumentMetadata,
    ) -> list[Chunk]:
        """Create chunks from block groups."""
        chunks: list[Chunk] = []
        current_headings: list[str] = []  # Track section hierarchy

        for group in block_groups:
            # Update headings
            for block in group:
                if block.block_type == BlockType.HEADING:
                    # Update heading hierarchy
                    level = block.heading_level
                    heading_text = block.content.lstrip("#").strip()

                    # Remove headings at same or lower level
                    current_headings = [h for i, h in enumerate(current_headings) if i < level - 1]
                    # Add new heading
                    while len(current_headings) < level:
                        current_headings.append("")
                    current_headings[level - 1] = heading_text

            # Build chunk content
            content_parts = []

            # Add heading context if configured
            if self.config.preserve_headings and current_headings:
                heading_context = " > ".join(h for h in current_headings if h)
                if heading_context:
                    content_parts.append(f"[Section: {heading_context}]\n")

            # Add block content
            for block in group:
                content_parts.append(block.content)

            chunk_text = "\n\n".join(content_parts)

            # Check if chunk is too large and needs splitting
            token_estimate = len(chunk_text) // 4

            if token_estimate > self.config.max_tokens:
                # Split large chunk carefully
                sub_chunks = self._split_large_chunk(chunk_text, current_headings, metadata)
                chunks.extend(sub_chunks)
            elif token_estimate >= self.config.min_chunk_tokens:
                # Create chunk
                chunk = self._create_single_chunk(chunk_text, current_headings, metadata, group)
                chunks.append(chunk)
            else:
                # Chunk too small - try to merge with next
                # For now, create it anyway if it has content
                if chunk_text.strip():
                    chunk = self._create_single_chunk(chunk_text, current_headings, metadata, group)
                    chunks.append(chunk)

        # Add overlap between chunks
        chunks = self._add_chunk_overlap(chunks)

        return chunks

    def _split_large_chunk(
        self,
        text: str,
        headings: list[str],
        metadata: DocumentMetadata,
    ) -> list[Chunk]:
        """Split a chunk that exceeds max tokens while preserving atomic blocks."""
        chunks: list[Chunk] = []

        # Find atomic blocks that cannot be split
        atomic_spans = []
        for pattern_name in ["math_display", "code_block", "latex_env"]:
            for match in self.PATTERNS[pattern_name].finditer(text):
                atomic_spans.append((match.start(), match.end()))

        # Sort and merge overlapping spans
        atomic_spans.sort()
        merged_spans: list[tuple[int, int]] = []
        for start, end in atomic_spans:
            if merged_spans and start <= merged_spans[-1][1]:
                merged_spans[-1] = (merged_spans[-1][0], max(end, merged_spans[-1][1]))
            else:
                merged_spans.append((start, end))

        # Split at safe boundaries
        max_chars = self.config.max_tokens * 4
        current_pos = 0

        while current_pos < len(text):
            # Find next split point
            end_pos = min(current_pos + max_chars, len(text))

            # Check if we're in an atomic span
            in_atomic = False
            for span_start, span_end in merged_spans:
                if span_start <= end_pos <= span_end:
                    # Don't split here - extend to end of atomic block
                    end_pos = span_end
                    in_atomic = True
                    break

            if not in_atomic and end_pos < len(text):
                # Find a good split point (paragraph boundary)
                split_point = text.rfind("\n\n", current_pos, end_pos)
                if split_point > current_pos + max_chars // 2:
                    end_pos = split_point + 2

            chunk_text = text[current_pos:end_pos].strip()
            if chunk_text:
                chunk = Chunk(
                    id=str(uuid.uuid4()),
                    text=chunk_text,
                    token_count=len(chunk_text) // 4,
                    metadata=metadata,
                    headings=[h for h in headings if h],
                    contains_math=bool(
                        self.PATTERNS["math_display"].search(chunk_text)
                        or self.PATTERNS["latex_env"].search(chunk_text)
                    ),
                    contains_code=bool(self.PATTERNS["code_block"].search(chunk_text)),
                )
                chunks.append(chunk)

            current_pos = end_pos

        return chunks

    def _create_single_chunk(
        self,
        text: str,
        headings: list[str],
        metadata: DocumentMetadata,
        blocks: list[ContentBlock],
    ) -> Chunk:
        """Create a single chunk from text and metadata."""
        # Detect content types
        contains_math = any(
            b.block_type in (BlockType.MATH_DISPLAY, BlockType.MATH_INLINE) for b in blocks
        ) or bool(
            self.PATTERNS["math_display"].search(text) or self.PATTERNS["latex_env"].search(text)
        )

        contains_code = any(b.block_type == BlockType.CODE_BLOCK for b in blocks)

        return Chunk(
            id=str(uuid.uuid4()),
            text=text.strip(),
            token_count=len(text) // 4,
            metadata=metadata,
            headings=[h for h in headings if h],
            contains_math=contains_math,
            contains_code=contains_code,
        )

    def _add_chunk_overlap(self, chunks: list[Chunk]) -> list[Chunk]:
        """Add overlap text from previous chunk to each chunk."""
        if not chunks or self.config.overlap_tokens <= 0:
            return chunks

        overlap_chars = self.config.overlap_tokens * 4

        for i in range(1, len(chunks)):
            prev_text = chunks[i - 1].text
            if len(prev_text) > overlap_chars:
                # Get overlap from end of previous chunk
                overlap_text = self._get_clean_overlap(
                    prev_text[-overlap_chars * 2 :], overlap_chars
                )
                if overlap_text:
                    chunks[i].text = f"[...]{overlap_text}\n\n{chunks[i].text}"
                    chunks[i].token_count = len(chunks[i].text) // 4

        return chunks

    def _get_clean_overlap(self, text: str, target_chars: int) -> str:
        """Get clean overlap text that doesn't break mid-sentence."""
        if len(text) <= target_chars:
            return text

        # Find a good break point
        overlap_region = text[-target_chars:]

        # Try to find sentence boundary
        for sep in [". ", ".\n", "\n\n"]:
            pos = overlap_region.find(sep)
            if pos > len(overlap_region) // 4:  # At least 25% into the region
                return overlap_region[pos + len(sep) :].strip()

        # Fall back to word boundary
        space_pos = overlap_region.find(" ")
        if space_pos > 0:
            return overlap_region[space_pos + 1 :].strip()

        return overlap_region.strip()

    def estimate_chunks(self, text: str) -> int:
        """
        Estimate number of chunks without full processing.

        Parameters
        ----------
        text : str
            Document text to estimate.

        Returns
        -------
        int
            Estimated chunk count.
        """
        token_estimate = len(text) // 4
        return max(1, token_estimate // self.config.max_tokens)
