"""
Vector storage abstractions for omni-librarian.

Provides storage and retrieval of embedded chunks using ChromaDB.
"""

from abc import ABC, abstractmethod
from pathlib import Path

from loguru import logger

from omni_librarian.core.models import Chunk, SearchResult
from omni_librarian.library.embeddings import EmbeddingModel, SentenceTransformerEmbedding
from omni_librarian.utils.paths import get_data_path


class VectorStore(ABC):
    """
    Abstract base class for vector stores.

    All vector storage implementations should inherit from this class.
    """

    @abstractmethod
    def add_chunks(self, chunks: list[Chunk], collection: str = "global") -> None:
        """
        Add chunks to the vector store.

        Parameters
        ----------
        chunks : list[Chunk]
            List of chunks to store.
        collection : str
            Name of the collection to add to.
        """
        ...

    @abstractmethod
    def search(
        self,
        query: str,
        collection: str = "global",
        top_k: int = 10,
    ) -> list[SearchResult]:
        """
        Search for similar chunks.

        Parameters
        ----------
        query : str
            Search query text.
        collection : str
            Name of the collection to search.
        top_k : int
            Number of results to return.

        Returns
        -------
        list[SearchResult]
            List of search results with relevance scores.
        """
        ...

    @abstractmethod
    def delete_collection(self, collection: str) -> None:
        """Delete an entire collection."""
        ...

    @abstractmethod
    def list_collections(self) -> list[str]:
        """List all collection names."""
        ...

    @abstractmethod
    def get_collection_stats(self, collection: str) -> dict:
        """Get statistics for a collection."""
        ...


class ChromaVectorStore(VectorStore):
    """
    Vector store implementation using ChromaDB.

    ChromaDB provides persistent local storage for embeddings with
    efficient similarity search.

    Examples
    --------
    >>> store = ChromaVectorStore()
    >>> store.add_chunks(chunks, collection="physics")
    >>> results = store.search("quantum entanglement", top_k=5)
    """

    def __init__(
        self,
        persist_directory: Path | None = None,
        embedding_model: EmbeddingModel | None = None,
    ) -> None:
        """
        Initialize ChromaDB vector store.

        Parameters
        ----------
        persist_directory : Path | None
            Directory for persistent storage. Uses default data path if None.
        embedding_model : EmbeddingModel | None
            Embedding model to use. Creates default if None.
        """
        self.persist_directory = persist_directory or get_data_path() / "chroma"
        self.persist_directory.mkdir(parents=True, exist_ok=True)

        self.embedding_model = embedding_model or SentenceTransformerEmbedding()

        logger.info(f"Initializing ChromaDB at: {self.persist_directory}")

        import chromadb
        from chromadb.config import Settings

        self._client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=Settings(anonymized_telemetry=False),
        )

        logger.debug("ChromaDB client initialized")

    def _get_or_create_collection(self, name: str):
        """Get or create a ChromaDB collection."""
        return self._client.get_or_create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: list[Chunk], collection: str = "global") -> None:
        """
        Add chunks to the vector store.

        Parameters
        ----------
        chunks : list[Chunk]
            List of chunks to store.
        collection : str
            Name of the collection to add to.
        """
        if not chunks:
            logger.warning("No chunks to add")
            return

        logger.info(f"Adding {len(chunks)} chunks to collection '{collection}'")

        # Generate embeddings if not present
        texts_to_embed = []
        indices_to_embed = []

        for i, chunk in enumerate(chunks):
            if chunk.embedding is None:
                texts_to_embed.append(chunk.text)
                indices_to_embed.append(i)

        if texts_to_embed:
            logger.debug(f"Generating embeddings for {len(texts_to_embed)} chunks")
            embeddings = self.embedding_model.embed_texts(texts_to_embed)
            for idx, embedding in zip(indices_to_embed, embeddings, strict=True):
                chunks[idx].embedding = embedding

        # Prepare data for ChromaDB
        ids = [chunk.id for chunk in chunks]
        embeddings_list = [chunk.embedding for chunk in chunks]
        documents = [chunk.text for chunk in chunks]
        metadatas = [
            {
                "source_path": chunk.metadata.source_path,
                "title": chunk.metadata.title or "",
                "page_range_start": chunk.page_range[0] if chunk.page_range else -1,
                "page_range_end": chunk.page_range[1] if chunk.page_range else -1,
                "headings": " > ".join(chunk.headings),
                "contains_math": chunk.contains_math,
                "contains_code": chunk.contains_code,
                "token_count": chunk.token_count,
            }
            for chunk in chunks
        ]

        # Add to collection
        chroma_collection = self._get_or_create_collection(collection)
        chroma_collection.add(
            ids=ids,
            embeddings=embeddings_list,
            documents=documents,
            metadatas=metadatas,
        )

        logger.info(f"Successfully added {len(chunks)} chunks")

    def search(
        self,
        query: str,
        collection: str = "global",
        top_k: int = 10,
    ) -> list[SearchResult]:
        """
        Search for similar chunks.

        Parameters
        ----------
        query : str
            Search query text.
        collection : str
            Name of the collection to search.
        top_k : int
            Number of results to return.

        Returns
        -------
        list[SearchResult]
            List of search results with relevance scores.
        """
        logger.debug(f"Searching collection '{collection}' for: {query[:50]}...")

        # Get query embedding
        query_embedding = self.embedding_model.embed_query(query)

        # Search in ChromaDB
        try:
            chroma_collection = self._get_or_create_collection(collection)
            results = chroma_collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                include=["documents", "metadatas", "distances", "embeddings"],
            )
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

        # Convert to SearchResult objects
        search_results: list[SearchResult] = []

        if not results["ids"] or not results["ids"][0]:
            logger.debug("No results found")
            return []

        for i, chunk_id in enumerate(results["ids"][0]):
            metadata = results["metadatas"][0][i] if results["metadatas"] else {}
            document = results["documents"][0][i] if results["documents"] else ""
            distance = results["distances"][0][i] if results["distances"] else 0.0
            embedding = results["embeddings"][0][i] if results.get("embeddings") else None

            # Reconstruct Chunk from stored data
            from omni_librarian.core.models import DocumentMetadata, InputFormat

            # Parse page range
            page_range = None
            if metadata.get("page_range_start", -1) >= 0:
                page_range = (
                    metadata["page_range_start"],
                    metadata["page_range_end"],
                )

            chunk = Chunk(
                id=chunk_id,
                text=document,
                token_count=metadata.get("token_count", len(document) // 4),
                metadata=DocumentMetadata(
                    source_path=metadata.get("source_path", "unknown"),
                    source_type=InputFormat.PDF,  # Default, could be stored
                    file_hash="",
                    file_size_bytes=0,
                    title=metadata.get("title") or None,
                ),
                headings=metadata.get("headings", "").split(" > ")
                if metadata.get("headings")
                else [],
                page_range=page_range,
                contains_math=metadata.get("contains_math", False),
                contains_code=metadata.get("contains_code", False),
                embedding=embedding,
            )

            search_results.append(
                SearchResult(
                    chunk=chunk,
                    distance=distance,
                )
            )

        logger.debug(f"Found {len(search_results)} results")
        return search_results

    def delete_collection(self, collection: str) -> None:
        """Delete an entire collection."""
        logger.warning(f"Deleting collection: {collection}")
        try:
            self._client.delete_collection(collection)
            logger.info(f"Collection '{collection}' deleted")
        except ValueError:
            logger.debug(f"Collection '{collection}' does not exist")

    def list_collections(self) -> list[str]:
        """List all collection names."""
        collections = self._client.list_collections()
        return [c.name for c in collections]

    def get_collection_stats(self, collection: str) -> dict:
        """Get statistics for a collection."""
        try:
            chroma_collection = self._client.get_collection(collection)
            count = chroma_collection.count()
            return {
                "name": collection,
                "count": count,
            }
        except ValueError:
            return {"name": collection, "count": 0, "exists": False}
