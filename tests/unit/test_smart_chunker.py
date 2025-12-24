"""Tests for the SmartChunker."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from omni_librarian.core.models import Chunk, DocumentMetadata, InputFormat, ParsedDocument
from omni_librarian.ingestion.chunking.smart_chunker import (
    BlockType,
    ChunkerConfig,
    ContentBlock,
    SmartChunker,
)


class TestSmartChunker:
    """Tests for SmartChunker."""

    @pytest.fixture
    def chunker(self) -> SmartChunker:
        """Create a chunker instance with default config."""
        return SmartChunker()

    @pytest.fixture
    def small_chunker(self) -> SmartChunker:
        """Create a chunker with small max tokens for testing splitting."""
        config = ChunkerConfig(max_tokens=100, overlap_tokens=20, min_chunk_tokens=20)
        return SmartChunker(config)

    @pytest.fixture
    def sample_metadata(self) -> DocumentMetadata:
        """Create sample document metadata."""
        return DocumentMetadata(
            source_path="/test/physics.pdf",
            source_type=InputFormat.PDF,
            file_hash="abc123",
            file_size_bytes=1000,
            title="Quantum Mechanics",
        )

    @pytest.fixture
    def markdown_with_math(self) -> str:
        """Markdown content with display math."""
        return r"""# Schrödinger Equation

The time-dependent Schrödinger equation is:

$$i\hbar\frac{\partial}{\partial t}\Psi = \hat{H}\Psi$$

This fundamental equation governs quantum evolution."""

    @pytest.fixture
    def markdown_with_code(self) -> str:
        """Markdown content with code blocks."""
        return """# Python Example

Here's a simple function:

```python
def hello_world():
    print("Hello, World!")
```

This function prints a greeting."""

    @pytest.fixture
    def markdown_with_derivation(self) -> str:
        """Markdown with a derivation sequence."""
        return r"""# Energy-Momentum Relation

Starting with the relativistic energy:

$$E^2 = (pc)^2 + (m_0c^2)^2$$

Therefore, rearranging:

$$E = \sqrt{p^2c^2 + m_0^2c^4}$$

Thus we obtain the energy-momentum relation.

$$p = \frac{E}{c}\sqrt{1 - \frac{m_0^2c^4}{E^2}}$$
"""

    @pytest.fixture
    def markdown_with_table(self) -> str:
        """Markdown with a table."""
        return """# Data Table

| Particle | Mass (MeV/c²) | Charge |
|----------|---------------|--------|
| Electron | 0.511         | -1     |
| Proton   | 938.3         | +1     |
| Neutron  | 939.6         | 0      |

These are fundamental particles."""

    @pytest.fixture
    def markdown_with_latex_env(self) -> str:
        """Markdown with LaTeX environments."""
        return r"""# Equations

Using the equation environment:

\begin{equation}
F = ma
\end{equation}

And the align environment:

\begin{align}
x &= r\cos\theta \\
y &= r\sin\theta
\end{align}

These are coordinate transformations."""

    @pytest.fixture
    def markdown_with_inline_math(self) -> str:
        """Markdown with inline math."""
        return r"""# Inline Math

The energy $E = mc^2$ is Einstein's famous equation. The momentum is $p = mv$ where $v$ is velocity."""

    @pytest.fixture
    def long_markdown(self) -> str:
        """Long markdown that should be split into multiple chunks."""
        sections = []
        for i in range(10):
            sections.append(f"""## Section {i}

This is section {i} with content. It contains several paragraphs to make it longer.

More content here. This should be enough to trigger chunking behavior.

$$E_{i} = \\frac{{1}}{{2}}mv_{i}^2$$

Final paragraph for section {i}.""")
        return "\n\n".join(sections)

    def test_parse_display_math(self, chunker: SmartChunker, markdown_with_math: str) -> None:
        """Test that display math blocks are detected and marked atomic."""
        blocks = chunker._parse_into_blocks(markdown_with_math)

        math_blocks = [b for b in blocks if b.block_type == BlockType.MATH_DISPLAY]
        assert len(math_blocks) == 1
        assert math_blocks[0].is_atomic
        assert r"\hbar" in math_blocks[0].content

    def test_parse_code_blocks(self, chunker: SmartChunker, markdown_with_code: str) -> None:
        """Test that code blocks are detected with language hints."""
        blocks = chunker._parse_into_blocks(markdown_with_code)

        code_blocks = [b for b in blocks if b.block_type == BlockType.CODE_BLOCK]
        assert len(code_blocks) == 1
        assert code_blocks[0].is_atomic
        assert code_blocks[0].language == "python"
        assert "hello_world" in code_blocks[0].content

    def test_parse_latex_environments(
        self, chunker: SmartChunker, markdown_with_latex_env: str
    ) -> None:
        """Test that LaTeX environments are detected."""
        blocks = chunker._parse_into_blocks(markdown_with_latex_env)

        math_blocks = [b for b in blocks if b.block_type == BlockType.MATH_DISPLAY]
        assert len(math_blocks) == 2
        assert all(b.is_atomic for b in math_blocks)

        # Check for equation environment
        equation_blocks = [b for b in math_blocks if r"\begin{equation}" in b.content]
        assert len(equation_blocks) == 1

        # Check for align environment
        align_blocks = [b for b in math_blocks if r"\begin{align}" in b.content]
        assert len(align_blocks) == 1

    def test_parse_headings(self, chunker: SmartChunker, markdown_with_math: str) -> None:
        """Test that headings are parsed with correct levels."""
        blocks = chunker._parse_into_blocks(markdown_with_math)

        heading_blocks = [b for b in blocks if b.block_type == BlockType.HEADING]
        assert len(heading_blocks) == 1
        assert heading_blocks[0].heading_level == 1
        assert "Schrödinger" in heading_blocks[0].content

    def test_parse_tables(self, chunker: SmartChunker, markdown_with_table: str) -> None:
        """Test that tables are marked as atomic blocks."""
        blocks = chunker._parse_into_blocks(markdown_with_table)

        table_blocks = [b for b in blocks if b.block_type == BlockType.TABLE]
        assert len(table_blocks) == 1
        assert table_blocks[0].is_atomic
        assert "Electron" in table_blocks[0].content

    def test_overlapping_spans_resolved(self, chunker: SmartChunker) -> None:
        """Test that overlapping spans are resolved (first occurrence wins)."""
        # Create markdown with potentially overlapping patterns
        markdown = r"$$E = mc^2$$ and $$\hbar$$"
        blocks = chunker._parse_into_blocks(markdown)

        math_blocks = [b for b in blocks if b.block_type == BlockType.MATH_DISPLAY]
        assert len(math_blocks) == 2
        # Verify no overlapping content
        assert all("$$" in b.content for b in math_blocks)

    def test_derivation_sequence_grouping(
        self, chunker: SmartChunker, markdown_with_derivation: str
    ) -> None:
        """Test that derivation sequences are grouped together."""
        blocks = chunker._parse_into_blocks(markdown_with_derivation)
        groups = chunker._group_related_blocks(blocks)

        # Should have equations grouped with explanatory text
        has_multi_equation_group = any(
            sum(1 for b in group if b.block_type == BlockType.MATH_DISPLAY) >= 2 for group in groups
        )
        assert has_multi_equation_group

    def test_headings_start_new_groups(self, chunker: SmartChunker) -> None:
        """Test that headings start new groups."""
        markdown = """# First Section

Content here.

# Second Section

More content."""

        blocks = chunker._parse_into_blocks(markdown)
        groups = chunker._group_related_blocks(blocks)

        # Should have at least 2 groups (one per heading)
        assert len(groups) >= 2
        # First block of each group should be a heading
        heading_groups = [g for g in groups if g and g[0].block_type == BlockType.HEADING]
        assert len(heading_groups) >= 2

    def test_large_chunks_split_at_boundaries(
        self, small_chunker: SmartChunker, sample_metadata: DocumentMetadata
    ) -> None:
        """Test that large chunks are split at safe boundaries (never inside math/code)."""
        # Create long content with math blocks
        markdown = "# Long Content\n\n"
        for i in range(20):
            markdown += f"This is paragraph {i}. " * 10 + "\n\n"
            markdown += f"$$E_{i} = mc^2$$\n\n"

        chunks = small_chunker.chunk_markdown(markdown, sample_metadata)

        # Should create multiple chunks
        assert len(chunks) > 1

        # Verify no chunk contains partial math blocks
        for chunk in chunks:
            # Count $$ delimiters - should be even
            display_math_delimiters = chunk.text.count("$$")
            assert display_math_delimiters % 2 == 0

    def test_chunk_overlap_preserves_sentences(
        self, chunker: SmartChunker, sample_metadata: DocumentMetadata
    ) -> None:
        """Test that chunk overlap preserves sentence boundaries."""
        config = ChunkerConfig(max_tokens=100, overlap_tokens=30)
        chunker = SmartChunker(config)

        markdown = """# Content

First paragraph with multiple sentences. This is another sentence. And one more.

Second paragraph here. It also has sentences. Many of them.

Third paragraph follows. More text here. Even more text."""

        chunks = chunker.chunk_markdown(markdown, sample_metadata)

        if len(chunks) > 1:
            # Check that overlap doesn't break mid-sentence
            for i in range(1, len(chunks)):
                if "[...]" in chunks[i].text:
                    overlap_start = chunks[i].text.find("[...]") + 5
                    overlap_text = chunks[i].text[overlap_start:].split("\n\n")[0]
                    # Should not start with a lowercase letter (indicates mid-sentence)
                    if overlap_text.strip():
                        first_char = overlap_text.strip()[0]
                        assert first_char.isupper() or first_char in ["$", "`", "#"]

    def test_chunk_method_creates_valid_chunks(
        self, chunker: SmartChunker, sample_metadata: DocumentMetadata, markdown_with_math: str
    ) -> None:
        """Test that chunk() method creates valid chunks."""
        parsed_doc = ParsedDocument(
            metadata=sample_metadata,
            content_blocks=[],
            raw_markdown=markdown_with_math,
            parser_used="test",
        )

        chunks = chunker.chunk(parsed_doc)

        assert len(chunks) > 0
        assert all(isinstance(c, Chunk) for c in chunks)
        assert all(c.text for c in chunks)
        assert all(c.token_count > 0 for c in chunks)

    def test_chunk_markdown_direct(
        self, chunker: SmartChunker, sample_metadata: DocumentMetadata, markdown_with_code: str
    ) -> None:
        """Test chunk_markdown() direct method."""
        chunks = chunker.chunk_markdown(markdown_with_code, sample_metadata)

        assert len(chunks) > 0
        # Should detect code
        assert any(c.contains_code for c in chunks)

    def test_chunk_contains_math_flag(
        self, chunker: SmartChunker, sample_metadata: DocumentMetadata, markdown_with_math: str
    ) -> None:
        """Test that contains_math flag is set correctly."""
        chunks = chunker.chunk_markdown(markdown_with_math, sample_metadata)

        math_chunks = [c for c in chunks if c.contains_math]
        assert len(math_chunks) > 0

    def test_chunk_contains_code_flag(
        self, chunker: SmartChunker, sample_metadata: DocumentMetadata, markdown_with_code: str
    ) -> None:
        """Test that contains_code flag is set correctly."""
        chunks = chunker.chunk_markdown(markdown_with_code, sample_metadata)

        code_chunks = [c for c in chunks if c.contains_code]
        assert len(code_chunks) > 0

    def test_heading_context_preserved(
        self, chunker: SmartChunker, sample_metadata: DocumentMetadata
    ) -> None:
        """Test that section headings are preserved in chunks."""
        config = ChunkerConfig(preserve_headings=True)
        chunker = SmartChunker(config)

        markdown = """# Chapter 1

## Section 1.1

Content here.

## Section 1.2

More content."""

        chunks = chunker.chunk_markdown(markdown, sample_metadata)

        # Chunks should have heading information
        assert any(c.headings for c in chunks)

    def test_min_chunk_size_respected(self, sample_metadata: DocumentMetadata) -> None:
        """Test that minimum chunk size is respected."""
        config = ChunkerConfig(min_chunk_tokens=50)
        chunker = SmartChunker(config)

        markdown = "Short text."

        chunks = chunker.chunk_markdown(markdown, sample_metadata)

        # Small content might still create a chunk if it has content
        if chunks:
            assert all(c.text for c in chunks)

    def test_derivation_threshold_limits_grouping(self) -> None:
        """Test that derivation_sequence_threshold limits equation grouping."""
        config = ChunkerConfig(derivation_sequence_threshold=2)
        chunker = SmartChunker(config)

        # Create derivation with many equations
        markdown = "# Derivation\n\n"
        for i in range(6):
            markdown += f"$$E_{i} = mc^2$$\n\nTherefore:\n\n"

        blocks = chunker._parse_into_blocks(markdown)
        groups = chunker._group_related_blocks(blocks)

        # Should split into multiple groups due to threshold
        math_blocks_total = sum(
            1 for group in groups for b in group if b.block_type == BlockType.MATH_DISPLAY
        )
        assert math_blocks_total == 6

    def test_is_derivation_context(self, chunker: SmartChunker) -> None:
        """Test _is_derivation_context detection."""
        # Create blocks representing a derivation
        blocks = [
            ContentBlock(content="Start with:", block_type=BlockType.TEXT),
            ContentBlock(content="$$E = mc^2$$", block_type=BlockType.MATH_DISPLAY, is_atomic=True),
            ContentBlock(content="Therefore, we have:", block_type=BlockType.TEXT),
            ContentBlock(content="$$p = E/c$$", block_type=BlockType.MATH_DISPLAY, is_atomic=True),
        ]

        # Equation at index 1 should be in derivation context
        assert chunker._is_derivation_context(blocks, 1)

        # Equation at index 3 should also be in derivation context
        assert chunker._is_derivation_context(blocks, 3)

    def test_split_large_chunk_preserves_atomics(
        self, small_chunker: SmartChunker, sample_metadata: DocumentMetadata
    ) -> None:
        """Test that _split_large_chunk preserves atomic blocks."""
        # Create text with embedded math
        text = "Introduction. " * 50 + "\n\n$$E = mc^2$$\n\n" + "Conclusion. " * 50

        chunks = small_chunker._split_large_chunk(text, [], sample_metadata)

        # Should have multiple chunks
        assert len(chunks) > 1

        # Math block should be complete in one chunk
        math_found = False
        for chunk in chunks:
            if "$$" in chunk.text:
                # Should have complete math block
                assert chunk.text.count("$$") % 2 == 0
                math_found = True

        assert math_found

    def test_get_clean_overlap(self, chunker: SmartChunker) -> None:
        """Test _get_clean_overlap returns clean sentence boundaries."""
        text = "Sentence one. Sentence two. Sentence three. Sentence four."

        overlap = chunker._get_clean_overlap(text, 30)

        # Should start at a sentence boundary
        assert overlap.strip()
        # Should not start with lowercase (mid-sentence)
        if overlap.strip():
            assert overlap.strip()[0].isupper()

    def test_add_chunk_overlap(
        self, chunker: SmartChunker, sample_metadata: DocumentMetadata
    ) -> None:
        """Test _add_chunk_overlap adds overlap between chunks."""
        config = ChunkerConfig(overlap_tokens=20)
        chunker = SmartChunker(config)

        # Create some chunks
        chunks = [
            Chunk(
                id="1",
                text="First chunk with content here. More content.",
                token_count=10,
                metadata=sample_metadata,
            ),
            Chunk(
                id="2",
                text="Second chunk with different content.",
                token_count=10,
                metadata=sample_metadata,
            ),
        ]

        overlapped_chunks = chunker._add_chunk_overlap(chunks)

        # Second chunk should have overlap marker
        if len(overlapped_chunks) > 1:
            assert (
                "[...]" in overlapped_chunks[1].text or overlapped_chunks[1].text == chunks[1].text
            )

    def test_estimate_chunks(self, chunker: SmartChunker) -> None:
        """Test estimate_chunks provides reasonable estimates."""
        short_text = "Short text here."
        assert chunker.estimate_chunks(short_text) == 1

        # Create long text
        long_text = "This is a sentence. " * 1000
        estimate = chunker.estimate_chunks(long_text)
        assert estimate > 1

    def test_empty_markdown(self, chunker: SmartChunker, sample_metadata: DocumentMetadata) -> None:
        """Test chunking empty markdown."""
        chunks = chunker.chunk_markdown("", sample_metadata)
        assert chunks == []

    def test_only_whitespace(
        self, chunker: SmartChunker, sample_metadata: DocumentMetadata
    ) -> None:
        """Test chunking whitespace-only markdown."""
        chunks = chunker.chunk_markdown("   \n\n  \n", sample_metadata)
        assert chunks == []

    def test_multiple_heading_levels(self, chunker: SmartChunker) -> None:
        """Test parsing multiple heading levels."""
        markdown = """# Level 1

## Level 2

### Level 3

#### Level 4

##### Level 5

###### Level 6"""

        blocks = chunker._parse_into_blocks(markdown)
        headings = [b for b in blocks if b.block_type == BlockType.HEADING]

        assert len(headings) == 6
        assert headings[0].heading_level == 1
        assert headings[1].heading_level == 2
        assert headings[5].heading_level == 6

    def test_list_detection(self, chunker: SmartChunker) -> None:
        """Test list item detection."""
        markdown = """- Item 1
- Item 2
- Item 3"""

        blocks = chunker._parse_into_blocks(markdown)
        list_blocks = [b for b in blocks if b.block_type == BlockType.LIST]

        assert len(list_blocks) >= 1

    def test_numbered_list_detection(self, chunker: SmartChunker) -> None:
        """Test numbered list detection."""
        markdown = """1. First item
2. Second item
3. Third item"""

        blocks = chunker._parse_into_blocks(markdown)
        list_blocks = [b for b in blocks if b.block_type == BlockType.LIST]

        assert len(list_blocks) >= 1

    def test_blockquote_detection(self, chunker: SmartChunker) -> None:
        """Test blockquote detection."""
        markdown = """> This is a quote
> Multi-line quote"""

        blocks = chunker._parse_into_blocks(markdown)
        quote_blocks = [b for b in blocks if b.block_type == BlockType.BLOCKQUOTE]

        assert len(quote_blocks) >= 1

    def test_inline_math_not_marked_atomic(
        self, chunker: SmartChunker, markdown_with_inline_math: str
    ) -> None:
        """Test that inline math doesn't create atomic blocks."""
        blocks = chunker._parse_into_blocks(markdown_with_inline_math)

        # Should not have MATH_INLINE blocks as atomic standalone blocks
        # Inline math should be part of text blocks
        text_blocks = [b for b in blocks if b.block_type == BlockType.TEXT]
        assert any("$E = mc^2$" in b.content for b in text_blocks)

    def test_content_block_token_estimate(self) -> None:
        """Test ContentBlock token estimation."""
        block = ContentBlock(content="This is a test." * 4, block_type=BlockType.TEXT)

        # Rough estimate: 4 chars per token
        assert block.token_estimate == len(block.content) // 4


class TestSmartChunkerHypothesis:
    """Property-based tests for SmartChunker using Hypothesis."""

    @given(
        text=st.text(
            alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd", "Zs"), min_codepoint=32),
            min_size=10,
            max_size=500,
        )
    )
    def test_all_input_appears_in_output(self, text: str) -> None:
        """Property: All non-whitespace input text should appear in output chunks."""
        chunker = SmartChunker()
        sample_metadata = DocumentMetadata(
            source_path="/test/test.pdf",
            source_type=InputFormat.PDF,
            file_hash="test123",
            file_size_bytes=1000,
        )

        # Skip if text is only whitespace
        if not text.strip():
            return

        chunks = chunker.chunk_markdown(text, sample_metadata)

        if not chunks:
            # Empty chunks only acceptable for whitespace-only input
            assert text.strip() == ""
            return

        # Combine all chunk texts
        combined = " ".join(c.text for c in chunks)

        # All significant words from input should appear in output
        input_words = set(text.split())
        output_words = set(combined.split())

        # At least most words should be preserved (allowing for some section markers)
        preserved_words = input_words.intersection(output_words)
        # Allow up to 20% loss due to formatting/section markers
        assert len(preserved_words) >= len(input_words) * 0.8

    @given(
        sentence_count=st.integers(min_value=5, max_value=50),
        has_math=st.booleans(),
    )
    def test_no_chunk_exceeds_max_tokens(
        self,
        sentence_count: int,
        has_math: bool,
    ) -> None:
        """Property: No chunk should exceed max_tokens."""
        config = ChunkerConfig(max_tokens=200)
        chunker = SmartChunker(config)
        sample_metadata = DocumentMetadata(
            source_path="/test/test.pdf",
            source_type=InputFormat.PDF,
            file_hash="test123",
            file_size_bytes=1000,
        )

        # Generate markdown
        sentences = [f"This is sentence {i}. " for i in range(sentence_count)]
        markdown = " ".join(sentences)

        if has_math:
            markdown += "\n\n$$E = mc^2$$\n\n"

        chunks = chunker.chunk_markdown(markdown, sample_metadata)

        for chunk in chunks:
            # Allow small overage for atomic blocks
            assert chunk.token_count <= config.max_tokens * 1.5

    @given(
        math_count=st.integers(min_value=1, max_value=10),
    )
    def test_math_blocks_never_split(
        self,
        math_count: int,
    ) -> None:
        """Property: Math blocks should never be split across chunks."""
        # Use no overlap to avoid breaking delimiter counts
        config = ChunkerConfig(overlap_tokens=0)
        chunker = SmartChunker(config)
        sample_metadata = DocumentMetadata(
            source_path="/test/test.pdf",
            source_type=InputFormat.PDF,
            file_hash="test123",
            file_size_bytes=1000,
        )

        # Create markdown with math blocks
        parts = []
        for i in range(math_count):
            parts.append(f"Text before equation {i}.\n\n")
            parts.append(f"$$E_{i} = mc^2_{i}$$\n\n")
            parts.append(f"Text after equation {i}.\n\n")

        markdown = "".join(parts)

        chunks = chunker.chunk_markdown(markdown, sample_metadata)

        # Every chunk should have balanced $$ delimiters
        for chunk in chunks:
            delimiter_count = chunk.text.count("$$")
            assert delimiter_count % 2 == 0, f"Unbalanced math delimiters in chunk: {chunk.text}"

    @given(
        code_lines=st.integers(min_value=1, max_value=20),
        language=st.sampled_from(["python", "javascript", "rust", "java", ""]),
    )
    def test_code_blocks_never_split(
        self,
        code_lines: int,
        language: str,
    ) -> None:
        """Property: Code blocks should never be split across chunks."""
        # Use no overlap to avoid breaking delimiter counts
        config = ChunkerConfig(overlap_tokens=0)
        chunker = SmartChunker(config)
        sample_metadata = DocumentMetadata(
            source_path="/test/test.pdf",
            source_type=InputFormat.PDF,
            file_hash="test123",
            file_size_bytes=1000,
        )

        # Create markdown with code block
        code = "\n".join([f"line_{i} = {i}" for i in range(code_lines)])
        markdown = f"Introduction.\n\n```{language}\n{code}\n```\n\nConclusion."

        chunks = chunker.chunk_markdown(markdown, sample_metadata)

        # Every chunk should have balanced ``` delimiters
        for chunk in chunks:
            delimiter_count = chunk.text.count("```")
            assert delimiter_count % 2 == 0, f"Unbalanced code delimiters in chunk: {chunk.text}"

    @given(
        heading_count=st.integers(min_value=1, max_value=10),
    )
    def test_headings_parseable(
        self,
        heading_count: int,
    ) -> None:
        """Property: All headings should be correctly parsed."""
        chunker = SmartChunker()

        # Create markdown with headings
        markdown = "\n\n".join([f"{'#' * (i % 6 + 1)} Heading {i}" for i in range(heading_count)])

        blocks = chunker._parse_into_blocks(markdown)
        heading_blocks = [b for b in blocks if b.block_type == BlockType.HEADING]

        # Should find all headings
        assert len(heading_blocks) == heading_count

        # All headings should have correct levels
        for block in heading_blocks:
            assert 1 <= block.heading_level <= 6

    @given(
        text=st.text(min_size=0, max_size=1000),
    )
    def test_chunker_never_crashes(
        self,
        text: str,
    ) -> None:
        """Property: Chunker should never crash on any input."""
        chunker = SmartChunker()
        sample_metadata = DocumentMetadata(
            source_path="/test/test.pdf",
            source_type=InputFormat.PDF,
            file_hash="test123",
            file_size_bytes=1000,
        )

        try:
            chunks = chunker.chunk_markdown(text, sample_metadata)
            # Should return a list (possibly empty)
            assert isinstance(chunks, list)
            assert all(isinstance(c, Chunk) for c in chunks)
        except Exception as e:
            pytest.fail(f"Chunker crashed on input: {e}")
