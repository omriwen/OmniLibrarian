"""Custom exceptions for omni-librarian."""


class OmniLibrarianError(Exception):
    """Base exception for all omni-librarian errors."""

    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class IngestionError(OmniLibrarianError):
    """Error during document ingestion pipeline."""

    pass


class ParsingError(OmniLibrarianError):
    """Error during document parsing."""

    def __init__(
        self,
        message: str,
        source_path: str | None = None,
        parser_name: str | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message, details)
        self.source_path = source_path
        self.parser_name = parser_name


class StorageError(OmniLibrarianError):
    """Error with vector store operations."""

    pass


class SearchError(OmniLibrarianError):
    """Error during search operations."""

    pass


class SynthesisError(OmniLibrarianError):
    """Error during context synthesis."""

    pass


class ConfigurationError(OmniLibrarianError):
    """Error in configuration."""

    pass


class CollectionError(OmniLibrarianError):
    """Error with collection operations."""

    def __init__(
        self,
        message: str,
        collection_name: str | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message, details)
        self.collection_name = collection_name
