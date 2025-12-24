"""Library layer: Vector storage and embedding management."""

from omni_librarian.library.collections import CollectionManager
from omni_librarian.library.embeddings import (
    EmbeddingModel,
    SentenceTransformerEmbedding,
)
from omni_librarian.library.storage import (
    ChromaVectorStore,
    VectorStore,
)

__all__ = [
    "EmbeddingModel",
    "SentenceTransformerEmbedding",
    "VectorStore",
    "ChromaVectorStore",
    "CollectionManager",
]
