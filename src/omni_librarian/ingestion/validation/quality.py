"""
Quality validation for parsed documents.

This module validates parsing quality with special focus on mathematical
equations and code blocks - critical for physics and technical content.
"""

import re
from dataclasses import dataclass, field

from omni_librarian.core.models import ParsedDocument, QualityMetrics


@dataclass
class QualityReport:
    """
    Quality assessment report for parsed content.

    Attributes
    ----------
    overall_score : float
        Weighted overall quality (0-1).
    is_acceptable : bool
        Whether the parsing is acceptable for use.
    issues : list[str]
        Critical issues that may affect usability.
    warnings : list[str]
        Non-critical warnings.
    metrics : QualityMetrics
        Detailed quality metrics.
    """

    overall_score: float
    is_acceptable: bool
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metrics: QualityMetrics = field(default_factory=QualityMetrics)


class QualityValidator:
    """
    Validate parsing quality with focus on math and code preservation.

    This validator checks for common parsing failures:
    - Garbled/corrupted text from OCR errors
    - Malformed mathematical expressions
    - Broken code blocks
    - Missing content

    The validator is critical for physics content because math-heavy
    documents are particularly susceptible to OCR failures.
    """

    # Patterns indicating garbled/corrupted content
    GARBLED_PATTERNS = [
        r"[a-z]{15,}",  # Very long words without spaces (OCR garbage)
        r"[\x00-\x08\x0b\x0c\x0e-\x1f]",  # Control characters
        r"\?\?\?{3,}",  # Multiple question marks (encoding issues)
        r"[^\x00-\x7F]{10,}",  # Long non-ASCII sequences (may be valid, context-dependent)
        r"[0-9]{20,}",  # Very long number sequences
    ]

    # Valid LaTeX math patterns (presence indicates good math extraction)
    VALID_MATH_PATTERNS = [
        r"\$[^$]+\$",  # Inline math
        r"\$\$[^$]+\$\$",  # Display math
        r"\\begin\{equation",  # LaTeX equation environment
        r"\\begin\{align",  # LaTeX align environment
        r"\\frac\{",  # Fractions
        r"\\int",  # Integrals
        r"\\sum",  # Summations
        r"\\partial",  # Partial derivatives
        r"\\nabla",  # Nabla/gradient
        r"\\vec\{",  # Vectors
        r"\\hat\{",  # Unit vectors
    ]

    # Code block indicators
    CODE_PATTERNS = [
        r"```\w*\n",  # Fenced code blocks
        r"def\s+\w+\s*\(",  # Python functions
        r"class\s+\w+[\s:(]",  # Class definitions
        r"function\s+\w+\s*\(",  # JS functions
        r"import\s+\w+",  # Import statements
        r"from\s+\w+\s+import",  # Python imports
        r"#include\s*<",  # C/C++ includes
    ]

    def __init__(
        self,
        garbled_threshold: float = 0.1,
        math_quality_threshold: float = 0.7,
        code_quality_threshold: float = 0.8,
        overall_threshold: float = 0.7,
    ) -> None:
        """
        Initialize the validator with thresholds.

        Parameters
        ----------
        garbled_threshold : float
            Maximum acceptable ratio of garbled content.
        math_quality_threshold : float
            Minimum math quality score.
        code_quality_threshold : float
            Minimum code quality score.
        overall_threshold : float
            Minimum overall score for acceptance.
        """
        self.garbled_threshold = garbled_threshold
        self.math_quality_threshold = math_quality_threshold
        self.code_quality_threshold = code_quality_threshold
        self.overall_threshold = overall_threshold

    def validate(self, document: ParsedDocument) -> QualityReport:
        """
        Validate parsing quality of a document.

        Parameters
        ----------
        document : ParsedDocument
            The parsed document to validate.

        Returns
        -------
        QualityReport
            Comprehensive quality report.
        """
        issues: list[str] = []
        warnings: list[str] = []

        # Calculate individual metrics
        garbled_ratio = self._check_garbled_content(document)
        math_quality = self._check_math_quality(document)
        code_quality = self._check_code_quality(document)
        completeness = self._check_completeness(document)

        metrics = QualityMetrics(
            garbled_content_ratio=garbled_ratio,
            math_quality=math_quality,
            code_quality=code_quality,
            completeness=completeness,
        )

        # Check against thresholds
        if garbled_ratio > self.garbled_threshold:
            issues.append(f"High garbled content ratio: {garbled_ratio:.1%}")

        if math_quality < self.math_quality_threshold and self._appears_to_have_math(document):
            # Only warn if document appears to have math
            warnings.append(f"Math quality below threshold: {math_quality:.1%}")

        if code_quality < self.code_quality_threshold and self._appears_to_have_code(document):
            # Only warn if document appears to have code
            warnings.append(f"Code quality below threshold: {code_quality:.1%}")

        if completeness < 0.9:
            warnings.append(f"Content may be incomplete: {completeness:.1%}")

        # Calculate overall score
        overall_score = self._calculate_overall_score(metrics)
        metrics.overall_score = overall_score

        is_acceptable = (
            overall_score >= self.overall_threshold
            and garbled_ratio <= self.garbled_threshold * 1.5  # Allow small margin
        )

        return QualityReport(
            overall_score=overall_score,
            is_acceptable=is_acceptable,
            issues=issues,
            warnings=warnings,
            metrics=metrics,
        )

    def _check_garbled_content(self, document: ParsedDocument) -> float:
        """Calculate ratio of garbled/corrupted content."""
        total_chars = 0
        garbled_chars = 0

        for block in document.content_blocks:
            text = block.content
            total_chars += len(text)

            for pattern in self.GARBLED_PATTERNS:
                matches = re.findall(pattern, text)
                for match in matches:
                    # Don't count valid LaTeX commands as garbled
                    if not self._is_valid_latex_sequence(match):
                        garbled_chars += len(match)

        return garbled_chars / total_chars if total_chars > 0 else 0.0

    def _check_math_quality(self, document: ParsedDocument) -> float:
        """Check quality of mathematical content extraction."""
        equation_blocks = [b for b in document.content_blocks if b.block_type == "equation"]

        if not equation_blocks:
            # No explicit equation blocks - check for inline math in text
            all_text = " ".join(b.content for b in document.content_blocks)
            if not any(re.search(p, all_text) for p in self.VALID_MATH_PATTERNS[:2]):
                return 1.0  # No math to validate

            # Has inline math - check its quality
            return self._validate_inline_math(all_text)

        # Validate equation blocks
        valid_count = 0
        for block in equation_blocks:
            if self._is_valid_math_block(block.content):
                valid_count += 1

        return valid_count / len(equation_blocks)

    def _is_valid_math_block(self, content: str) -> bool:
        """Check if a math block appears valid."""
        # Should have LaTeX delimiters
        has_delimiters = any(
            [
                "$" in content,
                "\\begin" in content,
                "\\(" in content,
            ]
        )

        # Should have balanced braces
        open_braces = content.count("{")
        close_braces = content.count("}")
        balanced = abs(open_braces - close_braces) <= 2

        # Should not have obvious OCR errors
        has_garbage = any(
            [
                re.search(r"[0-9]{15,}", content),  # Impossible number strings
                re.search(r"[^a-zA-Z0-9\\{}$\s_^()\[\].,;:'\"-]{5,}", content),  # Strange symbols
            ]
        )

        return has_delimiters and balanced and not has_garbage

    def _validate_inline_math(self, text: str) -> float:
        """Validate inline math expressions in text."""
        # Find all inline math
        inline_patterns = [
            r"\$([^$]+)\$",  # $...$
            r"\\\((.+?)\\\)",  # \(...\)
        ]

        valid = 0
        total = 0

        for pattern in inline_patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                total += 1
                if self._is_valid_math_block(f"${match}$"):
                    valid += 1

        return valid / total if total > 0 else 1.0

    def _check_code_quality(self, document: ParsedDocument) -> float:
        """Check quality of code block extraction."""
        code_blocks = [b for b in document.content_blocks if b.block_type == "code"]

        if not code_blocks:
            return 1.0  # No code to validate

        valid_count = 0
        for block in code_blocks:
            if self._is_valid_code_block(block.content):
                valid_count += 1

        return valid_count / len(code_blocks)

    def _is_valid_code_block(self, content: str) -> bool:
        """Check if a code block appears valid."""
        # Should be fenced or have code-like patterns
        is_fenced = content.strip().startswith("```")

        # Check for code patterns
        has_code_pattern = any(re.search(pattern, content) for pattern in self.CODE_PATTERNS)

        # Check for reasonable structure
        lines = content.strip().split("\n")
        has_structure = len(lines) > 1 or len(content) > 20

        return is_fenced or (has_code_pattern and has_structure)

    def _check_completeness(self, document: ParsedDocument) -> float:
        """Estimate document completeness."""
        score = 0.0

        # Has title
        if document.metadata.title:
            score += 0.2

        # Has content
        if document.content_blocks:
            score += 0.4

        # Has structure (headings)
        if any(b.block_type == "heading" for b in document.content_blocks):
            score += 0.2

        # Not truncated
        if document.content_blocks:
            last_content = document.content_blocks[-1].content.lower()
            truncation_markers = ["...", "[truncated]", "continues", "to be continued"]
            if not any(marker in last_content[-100:] for marker in truncation_markers):
                score += 0.2

        return score

    def _calculate_overall_score(self, metrics: QualityMetrics) -> float:
        """Calculate weighted overall quality score."""
        # Weights for different aspects
        weights = {
            "garbled": -0.4,  # Penalty
            "math": 0.25,
            "code": 0.15,
            "completeness": 0.2,
        }

        score = 1.0  # Start perfect

        # Apply garbled penalty
        score += weights["garbled"] * metrics.garbled_content_ratio

        # Apply bonuses/penalties for quality metrics
        score += weights["math"] * (metrics.math_quality - 1.0)
        score += weights["code"] * (metrics.code_quality - 1.0)
        score += weights["completeness"] * (metrics.completeness - 1.0)

        return max(0.0, min(1.0, score))

    def _is_valid_latex_sequence(self, text: str) -> bool:
        """Check if a sequence is valid LaTeX."""
        latex_indicators = ["\\", "{", "}", "^", "_", "$"]
        return any(indicator in text for indicator in latex_indicators)

    def _appears_to_have_math(self, document: ParsedDocument) -> bool:
        """Check if document appears to contain mathematical content."""
        all_text = " ".join(b.content for b in document.content_blocks)
        return any(re.search(p, all_text) for p in self.VALID_MATH_PATTERNS)

    def _appears_to_have_code(self, document: ParsedDocument) -> bool:
        """Check if document appears to contain code."""
        return any(b.block_type == "code" for b in document.content_blocks)
