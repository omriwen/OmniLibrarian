"""
Document parsers with math and code preservation.

Parser Strategy for Physics/Math-Heavy Content:
================================================

The parsing strategy is designed to ensure mathematical equations and code
blocks are preserved accurately, which is critical for physics content.

Primary Parser: Docling (IBM Granite-Docling-258M)
--------------------------------------------------
- Trained on SynthFormulaNet: Synthetic math expressions with ground-truth LaTeX
- Trained on SynthCodeNet: 50+ programming languages
- 258M parameters, runs on standard laptop
- Output: DocTags intermediate format -> Markdown with preserved LaTeX

Why Docling excels for physics:
1. Formula Recognition: Trained specifically on mathematical expressions
2. Layout Preservation: Understands equation placement and numbering
3. Table Handling: Critical for physics data tables
4. No Hallucination: Unlike Nougat, doesn't fabricate content

Fallback Parser: Marker
-----------------------
- Used when Docling quality score < 0.7
- Options: --force_ocr for inline math, --use_llm for enhanced accuracy
- Good for scanned physics textbooks

Quality Validation:
-------------------
Before accepting parsed content, we check:
1. Garbled content ratio (OCR errors) < 10%
2. Math blocks have balanced braces
3. LaTeX delimiters present ($, \\begin{equation}, etc.)
4. Code blocks have recognizable patterns

If quality is below threshold, we automatically fallback to Marker.
"""

from omni_librarian.ingestion.parsers.base import BaseParser, ParserConfig
from omni_librarian.ingestion.parsers.detection import FormatDetector
from omni_librarian.ingestion.parsers.docling_parser import DoclingParser
from omni_librarian.ingestion.parsers.factory import ParserFactory, create_default_factory
from omni_librarian.ingestion.parsers.marker_parser import MarkerParser

__all__ = [
    "BaseParser",
    "DoclingParser",
    "FormatDetector",
    "MarkerParser",
    "ParserConfig",
    "ParserFactory",
    "create_default_factory",
]
