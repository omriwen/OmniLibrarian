"""Tests for document format detection."""

import zipfile
from pathlib import Path

import pytest

from omni_librarian.core.models import InputFormat
from omni_librarian.ingestion.parsers.detection import FormatDetector


class TestFormatDetector:
    """Tests for FormatDetector."""

    @pytest.fixture
    def detector(self) -> FormatDetector:
        """Create a detector instance."""
        return FormatDetector()

    @pytest.fixture
    def temp_dir(self, tmp_path: Path) -> Path:
        """Create a temporary directory for test files."""
        return tmp_path

    def test_detect_pdf_by_extension(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test PDF detection by .pdf extension with valid header."""
        pdf_path = temp_dir / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        result = detector.detect(pdf_path)
        assert result == InputFormat.PDF

    def test_detect_pdf_invalid_header(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test PDF extension with invalid header logs warning but returns PDF."""
        pdf_path = temp_dir / "test.pdf"
        pdf_path.write_bytes(b"not a pdf")

        # Should return PDF format anyway (extension takes precedence)
        result = detector.detect(pdf_path)
        # Note: The implementation returns the format from extension even if verification fails
        assert result == InputFormat.PDF

    def test_detect_markdown_by_extension(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test markdown detection by .md extension."""
        md_path = temp_dir / "test.md"
        md_path.write_text("# Test")

        result = detector.detect(md_path)
        assert result == InputFormat.MARKDOWN

    def test_detect_markdown_alternate_extension(
        self, detector: FormatDetector, temp_dir: Path
    ) -> None:
        """Test markdown detection by .markdown extension."""
        md_path = temp_dir / "test.markdown"
        md_path.write_text("# Test")

        result = detector.detect(md_path)
        assert result == InputFormat.MARKDOWN

    def test_detect_latex_by_extension(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test LaTeX detection by .tex extension."""
        tex_path = temp_dir / "test.tex"
        tex_path.write_text(r"\documentclass{article}")

        result = detector.detect(tex_path)
        assert result == InputFormat.LATEX

    def test_detect_latex_alternate_extension(
        self, detector: FormatDetector, temp_dir: Path
    ) -> None:
        """Test LaTeX detection by .latex extension."""
        tex_path = temp_dir / "test.latex"
        tex_path.write_text(r"\documentclass{article}")

        result = detector.detect(tex_path)
        assert result == InputFormat.LATEX

    def test_detect_plaintext_by_extension(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test plaintext detection by .txt extension."""
        txt_path = temp_dir / "test.txt"
        txt_path.write_text("Plain text content")

        result = detector.detect(txt_path)
        assert result == InputFormat.PLAINTEXT

    def test_detect_html_by_extension(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test HTML detection by .html extension."""
        html_path = temp_dir / "test.html"
        html_path.write_text("<html><body>Test</body></html>")

        result = detector.detect(html_path)
        assert result == InputFormat.HTML

    def test_detect_html_alternate_extension(
        self, detector: FormatDetector, temp_dir: Path
    ) -> None:
        """Test HTML detection by .htm extension."""
        html_path = temp_dir / "test.htm"
        html_path.write_text("<html><body>Test</body></html>")

        result = detector.detect(html_path)
        assert result == InputFormat.HTML

    def test_detect_docx_by_extension(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test DOCX detection by .docx extension."""
        docx_path = temp_dir / "test.docx"
        # Create a minimal ZIP file (DOCX is ZIP-based)
        with zipfile.ZipFile(docx_path, "w") as zf:
            zf.writestr("word/document.xml", "<xml/>")

        result = detector.detect(docx_path)
        assert result == InputFormat.DOCX

    def test_detect_epub_zip_format(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test EPUB detection from ZIP structure with mimetype."""
        epub_path = temp_dir / "test.epub"

        with zipfile.ZipFile(epub_path, "w") as zf:
            zf.writestr("mimetype", "application/epub+zip")
            zf.writestr("META-INF/container.xml", "<container/>")

        result = detector.detect(epub_path)
        assert result == InputFormat.EPUB

    def test_detect_docx_zip_format(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test DOCX detection from ZIP structure with word/ directory."""
        docx_path = temp_dir / "test.unknown"  # No extension

        with zipfile.ZipFile(docx_path, "w") as zf:
            zf.writestr("word/document.xml", "<xml/>")
            zf.writestr("[Content_Types].xml", "<types/>")

        result = detector.detect(docx_path)
        assert result == InputFormat.DOCX

    def test_detect_corrupted_zip(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test handling of corrupted ZIP file."""
        corrupted_path = temp_dir / "corrupted.zip"
        # Write invalid ZIP data
        corrupted_path.write_bytes(b"PK\x03\x04" + b"corrupted data")

        result = detector.detect(corrupted_path)
        # Should fall back to plaintext on bad ZIP
        assert result == InputFormat.PLAINTEXT

    def test_detect_pdf_by_magic_bytes(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test PDF detection from magic bytes when extension is unknown."""
        pdf_path = temp_dir / "test.unknown"
        pdf_path.write_bytes(b"%PDF-1.4\nSome content")

        result = detector.detect(pdf_path)
        assert result == InputFormat.PDF

    def test_detect_unknown_format_fallback(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test unknown format falls back to plaintext."""
        unknown_path = temp_dir / "test.unknown"
        unknown_path.write_text("Some random content")

        result = detector.detect(unknown_path)
        assert result == InputFormat.PLAINTEXT

    def test_detect_case_insensitive_extension(
        self, detector: FormatDetector, temp_dir: Path
    ) -> None:
        """Test that extension detection is case-insensitive."""
        pdf_path = temp_dir / "test.PDF"
        pdf_path.write_bytes(b"%PDF-1.4\n")

        result = detector.detect(pdf_path)
        assert result == InputFormat.PDF

    def test_verify_pdf_success(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test PDF verification with valid header."""
        pdf_path = temp_dir / "valid.pdf"
        pdf_path.write_bytes(b"%PDF-1.7\n")

        assert detector._verify_pdf(pdf_path) is True

    def test_verify_pdf_failure(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test PDF verification with invalid header."""
        not_pdf_path = temp_dir / "not.pdf"
        not_pdf_path.write_bytes(b"Not a PDF")

        assert detector._verify_pdf(not_pdf_path) is False

    def test_verify_pdf_nonexistent_file(self, detector: FormatDetector) -> None:
        """Test PDF verification with nonexistent file."""
        result = detector._verify_pdf(Path("/nonexistent/file.pdf"))
        assert result is False

    def test_detect_zip_format_with_mimetype_error(
        self, detector: FormatDetector, temp_dir: Path
    ) -> None:
        """Test ZIP format detection when mimetype read fails."""
        zip_path = temp_dir / "test.zip"

        with zipfile.ZipFile(zip_path, "w") as zf:
            # Invalid UTF-8 in mimetype
            zf.writestr("mimetype", b"\xff\xfe invalid utf8")

        result = detector._detect_zip_format(zip_path)
        assert result == InputFormat.PLAINTEXT

    def test_detect_unknown_zip_format(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test detection of unknown ZIP-based format."""
        zip_path = temp_dir / "test.zip"

        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("random.txt", "random content")

        result = detector._detect_zip_format(zip_path)
        assert result == InputFormat.PLAINTEXT

    def test_get_mime_type_pdf(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test MIME type detection for PDF."""
        pdf_path = temp_dir / "test.pdf"
        pdf_path.write_bytes(b"%PDF")

        mime = detector.get_mime_type(pdf_path)
        assert mime == "application/pdf"

    def test_get_mime_type_markdown(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test MIME type detection for markdown."""
        md_path = temp_dir / "test.md"
        md_path.write_text("# Test")

        mime = detector.get_mime_type(md_path)
        assert mime == "text/markdown"

    def test_get_mime_type_unknown(self, detector: FormatDetector, temp_dir: Path) -> None:
        """Test MIME type for unknown file falls back to octet-stream."""
        unknown_path = temp_dir / "test.unknown_ext_12345"
        unknown_path.write_text("content")

        mime = detector.get_mime_type(unknown_path)
        assert mime == "application/octet-stream"

    def test_extension_map_completeness(self, detector: FormatDetector) -> None:
        """Test that all expected extensions are in the map."""
        expected = {
            ".pdf",
            ".epub",
            ".md",
            ".markdown",
            ".tex",
            ".latex",
            ".txt",
            ".text",
            ".html",
            ".htm",
            ".docx",
        }

        assert set(detector.EXTENSION_MAP.keys()) == expected

    def test_magic_bytes_map(self, detector: FormatDetector) -> None:
        """Test that magic bytes map contains expected signatures."""
        assert b"%PDF" in detector.MAGIC_BYTES
        assert detector.MAGIC_BYTES[b"%PDF"] == InputFormat.PDF

        assert b"PK\x03\x04" in detector.MAGIC_BYTES
        assert detector.MAGIC_BYTES[b"PK\x03\x04"] is None  # Needs further inspection
