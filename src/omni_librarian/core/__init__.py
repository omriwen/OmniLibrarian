"""Core domain models, configuration, and exceptions."""

from omni_librarian.core.config import LibrarianConfig, get_config
from omni_librarian.core.exceptions import (
    IngestionError,
    OmniLibrarianError,
    ParsingError,
    SearchError,
    StorageError,
    SynthesisError,
)
from omni_librarian.core.models import (
    Chunk,
    Collection,
    DocumentMetadata,
    InputFormat,
    OutputFormat,
    ParsedDocument,
    ParserStatus,
    SearchResult,
    SynthesisRequest,
    SynthesisResult,
)

__all__ = [
    # Config
    "get_config",
    "LibrarianConfig",
    # Exceptions
    "OmniLibrarianError",
    "IngestionError",
    "ParsingError",
    "StorageError",
    "SearchError",
    "SynthesisError",
    # Models
    "Chunk",
    "Collection",
    "DocumentMetadata",
    "InputFormat",
    "OutputFormat",
    "ParsedDocument",
    "ParserStatus",
    "SearchResult",
    "SynthesisRequest",
    "SynthesisResult",
]
