"""
Automatic document format detection.

Detects input format from file extension and magic bytes for reliable
format identification before parsing.
"""

import mimetypes
import zipfile
from pathlib import Path

from loguru import logger

from omni_librarian.core.models import InputFormat


class FormatDetector:
    """
    Detect document format using file extension and magic bytes.

    The detector uses multiple signals to reliably identify formats:
    1. File extension (primary)
    2. Magic bytes (verification for binary formats)
    3. ZIP container inspection (for EPUB, DOCX)
    """

    # Extension to format mapping
    EXTENSION_MAP: dict[str, InputFormat] = {
        ".pdf": InputFormat.PDF,
        ".epub": InputFormat.EPUB,
        ".md": InputFormat.MARKDOWN,
        ".markdown": InputFormat.MARKDOWN,
        ".tex": InputFormat.LATEX,
        ".latex": InputFormat.LATEX,
        ".txt": InputFormat.PLAINTEXT,
        ".text": InputFormat.PLAINTEXT,
        ".html": InputFormat.HTML,
        ".htm": InputFormat.HTML,
        ".docx": InputFormat.DOCX,
    }

    # Magic bytes for binary format detection
    MAGIC_BYTES: dict[bytes, InputFormat | None] = {
        b"%PDF": InputFormat.PDF,
        b"PK\x03\x04": None,  # ZIP-based format - needs further inspection
    }

    def detect(self, path: Path) -> InputFormat:
        """
        Detect document format from file path.

        Parameters
        ----------
        path : Path
            Path to the document file.

        Returns
        -------
        InputFormat
            Detected input format.

        Notes
        -----
        Uses extension first, then verifies with magic bytes for
        binary formats. Falls back to plaintext if unknown.
        """
        # Try extension first
        ext = path.suffix.lower()
        if ext in self.EXTENSION_MAP:
            format_from_ext = self.EXTENSION_MAP[ext]

            # Verify binary formats with magic bytes
            if format_from_ext == InputFormat.PDF:
                if self._verify_pdf(path):
                    return InputFormat.PDF
                logger.warning(f"File {path} has .pdf extension but invalid header")

            return format_from_ext

        # Fall back to magic bytes detection
        detected = self._detect_from_magic(path)
        logger.info(f"Detected format from magic bytes: {detected}")
        return detected

    def _verify_pdf(self, path: Path) -> bool:
        """Verify file is actually a PDF by checking header."""
        try:
            with path.open("rb") as f:
                header = f.read(4)
            return header == b"%PDF"
        except OSError:
            return False

    def _detect_from_magic(self, path: Path) -> InputFormat:
        """Detect format from magic bytes."""
        try:
            with path.open("rb") as f:
                header = f.read(8)
        except OSError:
            return InputFormat.PLAINTEXT

        for magic, fmt in self.MAGIC_BYTES.items():
            if header.startswith(magic):
                if fmt is None and magic == b"PK\x03\x04":
                    # ZIP-based format - inspect contents
                    return self._detect_zip_format(path)
                if fmt is not None:
                    return fmt

        # Default to plaintext
        return InputFormat.PLAINTEXT

    def _detect_zip_format(self, path: Path) -> InputFormat:
        """
        Detect format within ZIP container.

        EPUB and DOCX are both ZIP-based formats with specific structures.
        """
        try:
            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()

                # EPUB: Has mimetype file with 'epub' content
                if "mimetype" in names:
                    try:
                        mimetype = zf.read("mimetype").decode("utf-8").strip()
                        if "epub" in mimetype.lower():
                            return InputFormat.EPUB
                    except (KeyError, UnicodeDecodeError):
                        pass

                # DOCX: Has word/ directory
                if any("word/" in name for name in names):
                    return InputFormat.DOCX

                # Other ZIP - treat as unknown
                logger.warning(f"Unknown ZIP format in {path}")

        except zipfile.BadZipFile:
            logger.warning(f"Invalid ZIP file: {path}")

        return InputFormat.PLAINTEXT

    def get_mime_type(self, path: Path) -> str:
        """
        Get MIME type for a file.

        Parameters
        ----------
        path : Path
            Path to the file.

        Returns
        -------
        str
            MIME type string.
        """
        mime_type, _ = mimetypes.guess_type(str(path))
        return mime_type or "application/octet-stream"
