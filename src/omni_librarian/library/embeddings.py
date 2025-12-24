"""
Embedding model abstractions for omni-librarian.

Provides local embedding generation using sentence-transformers.
"""

from abc import ABC, abstractmethod

from loguru import logger


class EmbeddingModel(ABC):
    """
    Abstract base class for embedding models.

    All embedding implementations should inherit from this class.
    """

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Return the embedding dimension."""
        ...

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for a list of texts.

        Parameters
        ----------
        texts : list[str]
            List of text strings to embed.

        Returns
        -------
        list[list[float]]
            List of embedding vectors.
        """
        ...

    def embed_text(self, text: str) -> list[float]:
        """
        Generate embedding for a single text.

        Parameters
        ----------
        text : str
            Text string to embed.

        Returns
        -------
        list[float]
            Embedding vector.
        """
        return self.embed_texts([text])[0]

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        """
        Generate embedding for a search query.

        Some models use different embeddings for queries vs documents.

        Parameters
        ----------
        query : str
            Query string to embed.

        Returns
        -------
        list[float]
            Query embedding vector.
        """
        ...


class SentenceTransformerEmbedding(EmbeddingModel):
    """
    Embedding model using sentence-transformers.

    This is a local-only embedding model that runs entirely on your machine.
    No API calls or external services required.

    Examples
    --------
    >>> model = SentenceTransformerEmbedding("all-MiniLM-L6-v2")
    >>> embeddings = model.embed_texts(["Hello world", "Goodbye world"])
    >>> len(embeddings[0])
    384
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        """
        Initialize the sentence-transformer model.

        Parameters
        ----------
        model_name : str
            Name of the sentence-transformers model to use.
            Default is "all-MiniLM-L6-v2" (fast and good quality).
        """
        self.model_name = model_name
        self._model = None
        self._dimension: int | None = None
        logger.debug(f"SentenceTransformerEmbedding initialized with model: {model_name}")

    @property
    def model(self):
        """Lazy-load the model on first access."""
        if self._model is None:
            logger.info(f"Loading sentence-transformer model: {self.model_name}")
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
            self._dimension = self._model.get_sentence_embedding_dimension()
            logger.info(f"Model loaded. Embedding dimension: {self._dimension}")
        return self._model

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        if self._dimension is None:
            _ = self.model  # Force model load
        return self._dimension  # type: ignore[return-value]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for a list of texts.

        Parameters
        ----------
        texts : list[str]
            List of text strings to embed.

        Returns
        -------
        list[list[float]]
            List of embedding vectors.
        """
        if not texts:
            return []

        logger.debug(f"Embedding {len(texts)} texts")
        embeddings = self.model.encode(
            texts,
            convert_to_numpy=True,
            show_progress_bar=len(texts) > 10,
        )
        return embeddings.tolist()

    def embed_query(self, query: str) -> list[float]:
        """
        Generate embedding for a search query.

        Parameters
        ----------
        query : str
            Query string to embed.

        Returns
        -------
        list[float]
            Query embedding vector.
        """
        # For symmetric models like MiniLM, query embedding is the same
        return self.embed_text(query)
