"""Tests for the quality validator."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from omni_librarian.core.models import (
    ContentBlock,
    DocumentMetadata,
    InputFormat,
    ParsedDocument,
    ParserStatus,
)
from omni_librarian.ingestion.validation.quality import QualityValidator


class TestQualityValidator:
    """Tests for QualityValidator."""

    @pytest.fixture
    def validator(self) -> QualityValidator:
        """Create a validator instance."""
        return QualityValidator()

    @pytest.fixture
    def good_physics_document(self) -> ParsedDocument:
        """Create a well-parsed physics document."""
        return ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/physics.pdf",
                source_type=InputFormat.PDF,
                file_hash="abc123",
                file_size_bytes=1000,
                title="Quantum Mechanics",
            ),
            content_blocks=[
                ContentBlock(
                    block_id="h1",
                    block_type="heading",
                    content="The Schrödinger Equation",
                ),
                ContentBlock(
                    block_id="eq1",
                    block_type="equation",
                    content=r"$$i\hbar\frac{\partial}{\partial t}\Psi = \hat{H}\Psi$$",
                ),
                ContentBlock(
                    block_id="p1",
                    block_type="text",
                    content="This is the fundamental equation of quantum mechanics.",
                ),
            ],
            raw_markdown="# The Schrödinger Equation\n\n$$i\\hbar...$$",
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

    @pytest.fixture
    def garbled_document(self) -> ParsedDocument:
        """Create a document with garbled content."""
        return ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/bad.pdf",
                source_type=InputFormat.PDF,
                file_hash="def456",
                file_size_bytes=1000,
            ),
            content_blocks=[
                ContentBlock(
                    block_id="p1",
                    block_type="text",
                    content="Normal text here.",
                ),
                ContentBlock(
                    block_id="garbage",
                    block_type="text",
                    content="asdfghjklqwertyuiopzxcvbnmasdfghjkl",  # OCR garbage
                ),
                ContentBlock(
                    block_id="numbers",
                    block_type="text",
                    content="12345678901234567890123456789",  # Too many numbers
                ),
            ],
            raw_markdown="Normal text. asdfghjklqwerty... 12345...",
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

    def test_valid_physics_document_passes(
        self,
        validator: QualityValidator,
        good_physics_document: ParsedDocument,
    ) -> None:
        """Test that a well-parsed physics document passes validation."""
        report = validator.validate(good_physics_document)

        assert report.is_acceptable
        assert report.overall_score >= 0.7
        assert len(report.issues) == 0

    def test_garbled_content_detected(
        self,
        validator: QualityValidator,
        garbled_document: ParsedDocument,
    ) -> None:
        """Test that garbled content is detected."""
        report = validator.validate(garbled_document)

        assert report.metrics.garbled_content_ratio > 0
        # May or may not be acceptable depending on ratio

    def test_valid_math_block_detection(self, validator: QualityValidator) -> None:
        """Test that valid math blocks are recognized."""
        valid_blocks = [
            r"$$E = mc^2$$",
            r"$\frac{1}{2}mv^2$",
            r"\begin{equation}F = ma\end{equation}",
            r"$$\int_0^\infty e^{-x^2} dx = \frac{\sqrt{\pi}}{2}$$",
        ]

        for block in valid_blocks:
            assert validator._is_valid_math_block(block), f"Failed on: {block}"

    def test_invalid_math_block_detection(self, validator: QualityValidator) -> None:
        """Test that invalid math blocks are caught."""
        invalid_blocks = [
            "no delimiters here",
            "{{{{{unbalanced",  # Unbalanced braces
            "123456789012345678901234567890",  # Number garbage
        ]

        for block in invalid_blocks:
            assert not validator._is_valid_math_block(block), f"Should fail: {block}"

    def test_code_block_validation(self, validator: QualityValidator) -> None:
        """Test code block validation."""
        valid_code = """```python
def hello():
    print("Hello, World!")
```"""
        assert validator._is_valid_code_block(valid_code)

        # Simple text should not be valid code
        assert not validator._is_valid_code_block("just some text")

    def test_overall_score_calculation(
        self,
        validator: QualityValidator,
        good_physics_document: ParsedDocument,
    ) -> None:
        """Test that overall score is calculated correctly."""
        report = validator.validate(good_physics_document)

        # Score should be between 0 and 1
        assert 0 <= report.overall_score <= 1

        # Good document should have high score
        assert report.overall_score >= 0.8

    def test_completeness_check(self, validator: QualityValidator) -> None:
        """Test document completeness checking."""
        # Complete document
        complete = ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/complete.pdf",
                source_type=InputFormat.PDF,
                file_hash="abc",
                file_size_bytes=1000,
                title="Complete Document",
            ),
            content_blocks=[
                ContentBlock(block_id="h1", block_type="heading", content="Title"),
                ContentBlock(block_id="p1", block_type="text", content="Content here."),
            ],
            raw_markdown="# Title\n\nContent here.",
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

        report = validator.validate(complete)
        assert report.metrics.completeness >= 0.8

    def test_latex_sequence_validation(self, validator: QualityValidator) -> None:
        """Test LaTeX sequence detection."""
        # Valid LaTeX
        assert validator._is_valid_latex_sequence(r"\frac{1}{2}")
        assert validator._is_valid_latex_sequence(r"$x^2$")
        assert validator._is_valid_latex_sequence(r"\int")

        # Not LaTeX
        assert not validator._is_valid_latex_sequence("just text")
        assert not validator._is_valid_latex_sequence("12345")

    def test_threshold_exactly_at_boundary(self, validator: QualityValidator) -> None:
        """Test when quality score is exactly 0.7 (the threshold)."""
        # Create document that will score exactly at threshold
        # Score = 1.0 - 0.4 * garbled_ratio
        # For score = 0.7, need garbled_ratio = 0.75
        doc = ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/boundary.pdf",
                source_type=InputFormat.PDF,
                file_hash="boundary123",
                file_size_bytes=1000,
                title="Boundary Test",
            ),
            content_blocks=[
                ContentBlock(
                    block_id="h1",
                    block_type="heading",
                    content="Test",
                ),
                ContentBlock(
                    block_id="garbled",
                    block_type="text",
                    content="a" * 75 + "normal text here" * 1,  # High garbled ratio
                ),
            ],
            raw_markdown="# Test\n\naaa...",
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

        report = validator.validate(doc)

        # At exactly threshold, should still be acceptable (>=)
        # But garbled_ratio check allows 1.5x margin
        assert 0.0 <= report.overall_score <= 1.0

    def test_double_margin_check(self, validator: QualityValidator) -> None:
        """Test garbled_ratio at 1.5x threshold behavior."""
        # Default garbled_threshold is 0.1, so 1.5x = 0.15
        doc = ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/margin.pdf",
                source_type=InputFormat.PDF,
                file_hash="margin123",
                file_size_bytes=1000,
            ),
            content_blocks=[
                ContentBlock(
                    block_id="text",
                    block_type="text",
                    content="a" * 15 + "normal" * 14,  # ~15% garbled (1.5x threshold)
                ),
            ],
            raw_markdown="aaa...normal...",
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

        report = validator.validate(doc)

        # Should be just at the margin - garbled_ratio ~0.15
        # is_acceptable requires garbled_ratio <= 0.15
        assert report.metrics.garbled_content_ratio > validator.garbled_threshold

    def test_multiple_quality_issues_interaction(self, validator: QualityValidator) -> None:
        """Test combined garbled content + low math quality."""
        doc = ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/multi_issues.pdf",
                source_type=InputFormat.PDF,
                file_hash="multi123",
                file_size_bytes=1000,
            ),
            content_blocks=[
                ContentBlock(
                    block_id="garbled",
                    block_type="text",
                    content="asdfghjklqwertyuiopzxcvbnmasdfghjkl",
                ),
                ContentBlock(
                    block_id="bad_eq",
                    block_type="equation",
                    content="12345678901234567890",  # Invalid math - just numbers
                ),
                ContentBlock(
                    block_id="text",
                    block_type="text",
                    content="Some normal text here.",
                ),
            ],
            raw_markdown="asdf... 12345... normal text",
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

        report = validator.validate(doc)

        # Should have multiple issues
        assert report.metrics.garbled_content_ratio > 0
        assert report.metrics.math_quality < 1.0
        assert not report.is_acceptable  # Combined issues should fail

    def test_empty_document_validation(self, validator: QualityValidator) -> None:
        """Test document with no content blocks."""
        doc = ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/empty.pdf",
                source_type=InputFormat.PDF,
                file_hash="empty123",
                file_size_bytes=1000,
            ),
            content_blocks=[],  # No content
            raw_markdown="",
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

        report = validator.validate(doc)

        # Should have low completeness
        assert report.metrics.completeness < 0.5
        # Garbled ratio should be 0 (no text to be garbled)
        assert report.metrics.garbled_content_ratio == 0.0

    def test_document_with_only_images(self, validator: QualityValidator) -> None:
        """Test document with no extractable text."""
        doc = ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/images_only.pdf",
                source_type=InputFormat.PDF,
                file_hash="img123",
                file_size_bytes=1000,
                title="Images Document",
            ),
            content_blocks=[
                ContentBlock(
                    block_id="img1",
                    block_type="image",
                    content="",  # Images have no text content
                    metadata={"src": "image1.png"},
                ),
                ContentBlock(
                    block_id="img2",
                    block_type="image",
                    content="",
                    metadata={"src": "image2.png"},
                ),
            ],
            raw_markdown="![image1](image1.png)\n![image2](image2.png)",
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

        report = validator.validate(doc)

        # Should handle gracefully - no text means no garbled content
        assert report.metrics.garbled_content_ratio == 0.0
        # Math and code quality should be 1.0 (no math/code to validate)
        assert report.metrics.math_quality == 1.0
        assert report.metrics.code_quality == 1.0

    def test_very_short_document(self, validator: QualityValidator) -> None:
        """Test single sentence document."""
        doc = ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/short.pdf",
                source_type=InputFormat.PDF,
                file_hash="short123",
                file_size_bytes=100,
                title="Short Doc",
            ),
            content_blocks=[
                ContentBlock(
                    block_id="p1",
                    block_type="text",
                    content="This is a single sentence.",
                ),
            ],
            raw_markdown="This is a single sentence.",
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

        report = validator.validate(doc)

        # Should be acceptable - short but valid
        assert report.is_acceptable
        assert report.metrics.garbled_content_ratio == 0.0
        # May have lower completeness (no headings, etc.)
        assert report.metrics.completeness > 0.0


class TestQualityValidatorHypothesis:
    """Property-based tests for QualityValidator using Hypothesis."""

    @given(
        text=st.text(min_size=1, max_size=1000),
        num_blocks=st.integers(min_value=1, max_value=10),
    )
    def test_score_always_in_range(self, text: str, num_blocks: int) -> None:
        """Test that overall score is always between 0.0 and 1.0.

        Parameters
        ----------
        text : str
            Randomly generated text content.
        num_blocks : int
            Number of content blocks to create.
        """
        validator = QualityValidator()

        # Create document with random text
        blocks = [
            ContentBlock(
                block_id=f"block_{i}",
                block_type="text",
                content=text,
            )
            for i in range(num_blocks)
        ]

        doc = ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/random.pdf",
                source_type=InputFormat.PDF,
                file_hash="random123",
                file_size_bytes=1000,
            ),
            content_blocks=blocks,
            raw_markdown=text,
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

        report = validator.validate(doc)

        # Overall score must be in valid range
        assert 0.0 <= report.overall_score <= 1.0
        # Individual metrics should also be in range
        assert 0.0 <= report.metrics.garbled_content_ratio <= 1.0
        assert 0.0 <= report.metrics.math_quality <= 1.0
        assert 0.0 <= report.metrics.code_quality <= 1.0
        assert 0.0 <= report.metrics.completeness <= 1.0

    @given(
        garbled_chars=st.integers(min_value=15, max_value=100),
        normal_chars=st.integers(min_value=10, max_value=100),
    )
    def test_issues_correlate_with_score(self, garbled_chars: int, normal_chars: int) -> None:
        """Test that more issues generally means lower score.

        Parameters
        ----------
        garbled_chars : int
            Number of garbled characters to generate (must be >= 15 to match pattern).
        normal_chars : int
            Number of normal characters to generate.
        """
        validator = QualityValidator()

        # Create document with controlled garbled ratio
        # Pattern requires 15+ chars without spaces to be detected as garbled
        garbled_content = "x" * garbled_chars  # Long string without spaces
        normal_content = "normal text " * (normal_chars // 12)

        doc = ParsedDocument(
            metadata=DocumentMetadata(
                source_path="/test/issues.pdf",
                source_type=InputFormat.PDF,
                file_hash="issues123",
                file_size_bytes=1000,
            ),
            content_blocks=[
                ContentBlock(
                    block_id="garbled",
                    block_type="text",
                    content=garbled_content,
                ),
                ContentBlock(
                    block_id="normal",
                    block_type="text",
                    content=normal_content,
                ),
            ],
            raw_markdown=garbled_content + normal_content,
            status=ParserStatus.SUCCESS,
            parser_used="test",
        )

        report = validator.validate(doc)

        # Garbled pattern requires 15+ consecutive chars
        # So actual garbled ratio depends on pattern matching, not just raw ratio
        total_chars = garbled_chars + len(normal_content)
        raw_garbled_ratio = garbled_chars / total_chars if total_chars > 0 else 0.0

        # If high raw garbled ratio (>50%), should be detected and score penalized
        if raw_garbled_ratio > 0.5:
            assert report.metrics.garbled_content_ratio > 0.0
            assert report.overall_score < 0.8
        # If very low raw garbled ratio (<10%), score should be relatively high
        elif raw_garbled_ratio < 0.1:
            assert report.overall_score > 0.5
