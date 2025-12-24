"""Tests for custom exception classes."""

import pytest

from omni_librarian.core.exceptions import (
    CollectionError,
    ConfigurationError,
    IngestionError,
    OmniLibrarianError,
    ParsingError,
    SearchError,
    StorageError,
    SynthesisError,
)


class TestOmniLibrarianError:
    """Tests for base OmniLibrarianError exception."""

    def test_error_with_message_only(self) -> None:
        """Test creating error with just a message."""
        error = OmniLibrarianError("Something went wrong")

        assert str(error) == "Something went wrong"
        assert error.message == "Something went wrong"
        assert error.details == {}

    def test_error_with_message_and_details(self) -> None:
        """Test creating error with message and details."""
        details = {"code": 500, "source": "test"}
        error = OmniLibrarianError("Error occurred", details=details)

        assert str(error) == "Error occurred"
        assert error.message == "Error occurred"
        assert error.details == {"code": 500, "source": "test"}

    def test_error_details_default_to_empty_dict(self) -> None:
        """Test that details default to empty dict when not provided."""
        error = OmniLibrarianError("Test error")

        assert isinstance(error.details, dict)
        assert len(error.details) == 0

    def test_error_is_exception(self) -> None:
        """Test that OmniLibrarianError is an Exception."""
        error = OmniLibrarianError("Test")

        assert isinstance(error, Exception)

    def test_error_can_be_raised_and_caught(self) -> None:
        """Test that error can be raised and caught."""
        with pytest.raises(OmniLibrarianError) as exc_info:
            raise OmniLibrarianError("Test error", details={"key": "value"})

        assert exc_info.value.message == "Test error"
        assert exc_info.value.details == {"key": "value"}


class TestIngestionError:
    """Tests for IngestionError exception."""

    def test_ingestion_error_creation(self) -> None:
        """Test creating IngestionError."""
        error = IngestionError("Failed to ingest document")

        assert str(error) == "Failed to ingest document"
        assert error.message == "Failed to ingest document"

    def test_ingestion_error_with_details(self) -> None:
        """Test IngestionError with details."""
        error = IngestionError(
            "Ingestion failed",
            details={"file": "doc.pdf", "stage": "chunking"},
        )

        assert error.details["file"] == "doc.pdf"
        assert error.details["stage"] == "chunking"

    def test_ingestion_error_inheritance(self) -> None:
        """Test that IngestionError inherits from OmniLibrarianError."""
        error = IngestionError("Test")

        assert isinstance(error, OmniLibrarianError)
        assert isinstance(error, Exception)


class TestParsingError:
    """Tests for ParsingError exception."""

    def test_parsing_error_minimal(self) -> None:
        """Test creating ParsingError with minimal arguments."""
        error = ParsingError("Failed to parse document")

        assert str(error) == "Failed to parse document"
        assert error.message == "Failed to parse document"
        assert error.source_path is None
        assert error.parser_name is None
        assert error.details == {}

    def test_parsing_error_with_source_path(self) -> None:
        """Test ParsingError with source path."""
        error = ParsingError(
            "Parse failed",
            source_path="/docs/paper.pdf",
        )

        assert error.source_path == "/docs/paper.pdf"

    def test_parsing_error_with_parser_name(self) -> None:
        """Test ParsingError with parser name."""
        error = ParsingError(
            "Parse failed",
            parser_name="docling-2.0",
        )

        assert error.parser_name == "docling-2.0"

    def test_parsing_error_with_all_fields(self) -> None:
        """Test ParsingError with all fields."""
        error = ParsingError(
            "PDF parsing failed",
            source_path="/papers/quantum.pdf",
            parser_name="docling-2.0",
            details={"page": 42, "reason": "corrupted_data"},
        )

        assert error.message == "PDF parsing failed"
        assert error.source_path == "/papers/quantum.pdf"
        assert error.parser_name == "docling-2.0"
        assert error.details["page"] == 42
        assert error.details["reason"] == "corrupted_data"

    def test_parsing_error_inheritance(self) -> None:
        """Test that ParsingError inherits from OmniLibrarianError."""
        error = ParsingError("Test")

        assert isinstance(error, OmniLibrarianError)
        assert isinstance(error, Exception)


class TestStorageError:
    """Tests for StorageError exception."""

    def test_storage_error_creation(self) -> None:
        """Test creating StorageError."""
        error = StorageError("Failed to store chunk")

        assert str(error) == "Failed to store chunk"
        assert error.message == "Failed to store chunk"

    def test_storage_error_with_details(self) -> None:
        """Test StorageError with details."""
        error = StorageError(
            "ChromaDB connection failed",
            details={"db_path": "/data/chromadb", "error_code": "CONNECTION_REFUSED"},
        )

        assert error.details["db_path"] == "/data/chromadb"
        assert error.details["error_code"] == "CONNECTION_REFUSED"

    def test_storage_error_inheritance(self) -> None:
        """Test that StorageError inherits from OmniLibrarianError."""
        error = StorageError("Test")

        assert isinstance(error, OmniLibrarianError)
        assert isinstance(error, Exception)


class TestSearchError:
    """Tests for SearchError exception."""

    def test_search_error_creation(self) -> None:
        """Test creating SearchError."""
        error = SearchError("Search query failed")

        assert str(error) == "Search query failed"
        assert error.message == "Search query failed"

    def test_search_error_with_details(self) -> None:
        """Test SearchError with details."""
        error = SearchError(
            "No results found",
            details={"query": "quantum entanglement", "collection": "physics"},
        )

        assert error.details["query"] == "quantum entanglement"
        assert error.details["collection"] == "physics"

    def test_search_error_inheritance(self) -> None:
        """Test that SearchError inherits from OmniLibrarianError."""
        error = SearchError("Test")

        assert isinstance(error, OmniLibrarianError)
        assert isinstance(error, Exception)


class TestSynthesisError:
    """Tests for SynthesisError exception."""

    def test_synthesis_error_creation(self) -> None:
        """Test creating SynthesisError."""
        error = SynthesisError("Failed to synthesize context")

        assert str(error) == "Failed to synthesize context"
        assert error.message == "Failed to synthesize context"

    def test_synthesis_error_with_details(self) -> None:
        """Test SynthesisError with details."""
        error = SynthesisError(
            "Insufficient chunks",
            details={"topic": "machine learning", "chunks_found": 2, "minimum_required": 5},
        )

        assert error.details["topic"] == "machine learning"
        assert error.details["chunks_found"] == 2
        assert error.details["minimum_required"] == 5

    def test_synthesis_error_inheritance(self) -> None:
        """Test that SynthesisError inherits from OmniLibrarianError."""
        error = SynthesisError("Test")

        assert isinstance(error, OmniLibrarianError)
        assert isinstance(error, Exception)


class TestConfigurationError:
    """Tests for ConfigurationError exception."""

    def test_configuration_error_creation(self) -> None:
        """Test creating ConfigurationError."""
        error = ConfigurationError("Invalid configuration")

        assert str(error) == "Invalid configuration"
        assert error.message == "Invalid configuration"

    def test_configuration_error_with_details(self) -> None:
        """Test ConfigurationError with details."""
        error = ConfigurationError(
            "Invalid model name",
            details={"model": "invalid-model", "valid_models": ["all-MiniLM-L6-v2"]},
        )

        assert error.details["model"] == "invalid-model"
        assert error.details["valid_models"] == ["all-MiniLM-L6-v2"]

    def test_configuration_error_inheritance(self) -> None:
        """Test that ConfigurationError inherits from OmniLibrarianError."""
        error = ConfigurationError("Test")

        assert isinstance(error, OmniLibrarianError)
        assert isinstance(error, Exception)


class TestCollectionError:
    """Tests for CollectionError exception."""

    def test_collection_error_minimal(self) -> None:
        """Test creating CollectionError with minimal arguments."""
        error = CollectionError("Collection operation failed")

        assert str(error) == "Collection operation failed"
        assert error.message == "Collection operation failed"
        assert error.collection_name is None
        assert error.details == {}

    def test_collection_error_with_collection_name(self) -> None:
        """Test CollectionError with collection name."""
        error = CollectionError(
            "Collection not found",
            collection_name="physics",
        )

        assert error.message == "Collection not found"
        assert error.collection_name == "physics"

    def test_collection_error_with_all_fields(self) -> None:
        """Test CollectionError with all fields."""
        error = CollectionError(
            "Failed to create collection",
            collection_name="quantum-computing",
            details={"reason": "duplicate_name", "existing_count": 5},
        )

        assert error.message == "Failed to create collection"
        assert error.collection_name == "quantum-computing"
        assert error.details["reason"] == "duplicate_name"
        assert error.details["existing_count"] == 5

    def test_collection_error_inheritance(self) -> None:
        """Test that CollectionError inherits from OmniLibrarianError."""
        error = CollectionError("Test")

        assert isinstance(error, OmniLibrarianError)
        assert isinstance(error, Exception)


class TestExceptionHierarchy:
    """Tests for exception hierarchy and inheritance."""

    def test_all_exceptions_inherit_from_base(self) -> None:
        """Test that all custom exceptions inherit from OmniLibrarianError."""
        exceptions = [
            IngestionError("test"),
            ParsingError("test"),
            StorageError("test"),
            SearchError("test"),
            SynthesisError("test"),
            ConfigurationError("test"),
            CollectionError("test"),
        ]

        for exc in exceptions:
            assert isinstance(exc, OmniLibrarianError)
            assert isinstance(exc, Exception)

    def test_base_exception_catchable(self) -> None:
        """Test that catching OmniLibrarianError catches all custom exceptions."""
        exceptions = [
            IngestionError("test"),
            ParsingError("test"),
            StorageError("test"),
            SearchError("test"),
            SynthesisError("test"),
            ConfigurationError("test"),
            CollectionError("test"),
        ]

        for exc in exceptions:
            with pytest.raises(OmniLibrarianError):
                raise exc

    def test_specific_exception_catchable(self) -> None:
        """Test that specific exceptions can be caught individually."""
        with pytest.raises(ParsingError):
            raise ParsingError("test")

        with pytest.raises(IngestionError):
            raise IngestionError("test")

        with pytest.raises(CollectionError):
            raise CollectionError("test")

    def test_exception_not_caught_by_wrong_type(self) -> None:
        """Test that exceptions are not caught by unrelated exception types."""
        with pytest.raises(ParsingError):
            try:
                raise ParsingError("test")
            except IngestionError:
                pytest.fail("Should not catch ParsingError as IngestionError")


class TestExceptionDetails:
    """Tests for exception details preservation."""

    def test_details_preserved_through_raise(self) -> None:
        """Test that details are preserved when exception is raised and caught."""
        original_details = {"key1": "value1", "key2": 42, "key3": ["a", "b", "c"]}

        with pytest.raises(OmniLibrarianError) as exc_info:
            raise OmniLibrarianError("Test", details=original_details)

        assert exc_info.value.details == original_details
        assert exc_info.value.details["key1"] == "value1"
        assert exc_info.value.details["key2"] == 42
        assert exc_info.value.details["key3"] == ["a", "b", "c"]

    def test_parsing_error_attributes_preserved(self) -> None:
        """Test that ParsingError attributes are preserved."""
        with pytest.raises(ParsingError) as exc_info:
            raise ParsingError(
                "Parse failed",
                source_path="/test/file.pdf",
                parser_name="test-parser",
                details={"page": 5},
            )

        error = exc_info.value
        assert error.message == "Parse failed"
        assert error.source_path == "/test/file.pdf"
        assert error.parser_name == "test-parser"
        assert error.details["page"] == 5

    def test_collection_error_attributes_preserved(self) -> None:
        """Test that CollectionError attributes are preserved."""
        with pytest.raises(CollectionError) as exc_info:
            raise CollectionError(
                "Collection error",
                collection_name="test-collection",
                details={"operation": "delete"},
            )

        error = exc_info.value
        assert error.message == "Collection error"
        assert error.collection_name == "test-collection"
        assert error.details["operation"] == "delete"

    def test_details_mutation_after_creation(self) -> None:
        """Test that details can be mutated after exception creation."""
        error = OmniLibrarianError("Test", details={"original": "value"})

        # Add new detail
        error.details["new_key"] = "new_value"

        assert error.details["original"] == "value"
        assert error.details["new_key"] == "new_value"
        assert len(error.details) == 2
