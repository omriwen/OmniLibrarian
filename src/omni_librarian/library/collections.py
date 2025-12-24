"""
Collection management for omni-librarian.

Provides high-level operations for managing document collections.
"""

from loguru import logger

from omni_librarian.core.models import Collection
from omni_librarian.library.storage import ChromaVectorStore, VectorStore


class CollectionManager:
    """
    Manages document collections in the vector store.

    Examples
    --------
    >>> manager = CollectionManager()
    >>> manager.create_collection("physics", description="Physics textbooks")
    >>> manager.list_collections()
    [Collection(name="physics", ...)]
    """

    def __init__(self, vector_store: VectorStore | None = None) -> None:
        """
        Initialize the collection manager.

        Parameters
        ----------
        vector_store : VectorStore | None
            Vector store to manage. Creates default ChromaDB store if None.
        """
        self.vector_store = vector_store or ChromaVectorStore()
        logger.debug("CollectionManager initialized")

    def create_collection(self, name: str, description: str = "") -> Collection:
        """
        Create a new collection.

        Parameters
        ----------
        name : str
            Name of the collection.
        description : str
            Optional description.

        Returns
        -------
        Collection
            The created collection metadata.
        """
        logger.info(f"Creating collection: {name}")
        # Collections are created lazily in ChromaDB when chunks are added
        return Collection(
            name=name,
            description=description,
            document_count=0,
            chunk_count=0,
        )

    def list_collections(self) -> list[Collection]:
        """
        List all collections.

        Returns
        -------
        list[Collection]
            List of collection metadata.
        """
        names = self.vector_store.list_collections()
        collections = []

        for name in names:
            stats = self.vector_store.get_collection_stats(name)
            collections.append(
                Collection(
                    name=name,
                    chunk_count=stats.get("count", 0),
                )
            )

        return collections

    def delete_collection(self, name: str) -> None:
        """
        Delete a collection.

        Parameters
        ----------
        name : str
            Name of the collection to delete.
        """
        logger.warning(f"Deleting collection: {name}")
        self.vector_store.delete_collection(name)

    def get_collection_stats(self, name: str) -> dict:
        """
        Get statistics for a collection.

        Parameters
        ----------
        name : str
            Name of the collection.

        Returns
        -------
        dict
            Collection statistics.
        """
        return self.vector_store.get_collection_stats(name)
