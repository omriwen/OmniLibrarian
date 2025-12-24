"""
Context synthesis for omni-librarian.

This module provides the core synthesis functionality that transforms
retrieved chunks into structured, coherent context documents.
"""

from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from omni_librarian.core.models import Chunk, SearchResult, SynthesisResult
from omni_librarian.library.storage import ChromaVectorStore, VectorStore


@dataclass
class SynthesisConfig:
    """
    Configuration for context synthesis.

    Attributes
    ----------
    top_k : int
        Number of chunks to retrieve from vector search (default: 15).
    merge_adjacent : bool
        Whether to merge adjacent chunks from the same source (default: True).
    include_math_section : bool
        Whether to include a dedicated mathematical formulations section (default: True).
    include_references : bool
        Whether to include a references section (default: True).
    """

    top_k: int = 15
    merge_adjacent: bool = True
    include_math_section: bool = True
    include_references: bool = True


class ContextSynthesizer:
    """
    Synthesizes coherent context documents from vector search results.

    The synthesizer performs:
    1. Broad vector search for relevant chunks
    2. Deduplication of adjacent chunks
    3. Categorization (theoretical concepts vs mathematical formulations)
    4. Formatting as structured Markdown

    Examples
    --------
    >>> synthesizer = ContextSynthesizer()
    >>> guide = synthesizer.synthesize_topic_guide("quantum entanglement")
    >>> print(guide)
    # Generated Context for: quantum entanglement
    ## Key Theoretical Concepts
    ...
    """

    def __init__(
        self,
        vector_store: VectorStore | None = None,
        config: SynthesisConfig | None = None,
    ) -> None:
        """
        Initialize the context synthesizer.

        Parameters
        ----------
        vector_store : VectorStore | None
            Vector store for searching. Creates default if None.
        config : SynthesisConfig | None
            Synthesis configuration. Uses defaults if None.
        """
        self.vector_store = vector_store or ChromaVectorStore()
        self.config = config or SynthesisConfig()
        logger.debug("ContextSynthesizer initialized")

    def synthesize_topic_guide(
        self,
        topic_query: str,
        collection: str = "global",
    ) -> str:
        """
        Generate a structured context guide for a topic.

        This is the main entry point for context synthesis. It:
        1. Performs a broad search on the vector DB (top 15 results)
        2. Deduplicates adjacent chunks from the same book
        3. Formats output as a structured Markdown document

        Parameters
        ----------
        topic_query : str
            The topic to generate context for.
        collection : str
            Collection to search in (default: "global").

        Returns
        -------
        str
            Formatted Markdown document with synthesized context.

        Examples
        --------
        >>> guide = synthesizer.synthesize_topic_guide("Schrödinger equation")
        >>> with open("project_context.md", "w") as f:
        ...     f.write(guide)
        """
        logger.info(f"Synthesizing topic guide for: {topic_query}")

        # Step 1: Broad vector search
        search_results = self.vector_store.search(
            query=topic_query,
            collection=collection,
            top_k=self.config.top_k,
        )

        if not search_results:
            logger.warning(f"No results found for topic: {topic_query}")
            return self._format_empty_guide(topic_query)

        logger.debug(f"Retrieved {len(search_results)} chunks from vector search")

        # Step 2: Deduplicate adjacent chunks
        deduplicated = self._deduplicate_adjacent_chunks(search_results)
        logger.debug(f"After deduplication: {len(deduplicated)} chunks")

        # Step 3: Categorize chunks
        theoretical_chunks, math_chunks = self._categorize_chunks(deduplicated)

        # Step 4: Format as Markdown
        formatted = self._format_topic_guide(
            topic=topic_query,
            theoretical_chunks=theoretical_chunks,
            math_chunks=math_chunks,
            all_chunks=deduplicated,
        )

        logger.info(f"Generated context guide with {len(deduplicated)} chunks")
        return formatted

    def synthesize(
        self,
        topic: str,
        collection: str = "global",
        output_path: Path | None = None,
    ) -> SynthesisResult:
        """
        Full synthesis with result metadata.

        Parameters
        ----------
        topic : str
            Topic to synthesize context for.
        collection : str
            Collection to search.
        output_path : Path | None
            Optional path to write the result.

        Returns
        -------
        SynthesisResult
            Complete synthesis result with metadata.
        """
        content = self.synthesize_topic_guide(topic, collection)

        # Get search results again for metadata
        search_results = self.vector_store.search(
            query=topic,
            collection=collection,
            top_k=self.config.top_k,
        )

        # Extract unique sources
        sources = list({r.chunk.metadata.source_path for r in search_results})

        # Write to file if path provided
        if output_path:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(content, encoding="utf-8")
            logger.info(f"Wrote context guide to: {output_path}")

        return SynthesisResult(
            topic=topic,
            chunks=search_results,
            content=content,
            output_path=output_path,
            sources=sources,
        )

    def _deduplicate_adjacent_chunks(
        self,
        results: list[SearchResult],
    ) -> list[SearchResult]:
        """
        Merge chunks that are adjacent in the original book.

        Two chunks are considered adjacent if they:
        - Come from the same source file
        - Have consecutive or overlapping page ranges

        Parameters
        ----------
        results : list[SearchResult]
            Search results to deduplicate.

        Returns
        -------
        list[SearchResult]
            Deduplicated results with merged chunks.
        """
        if not results:
            return []

        # Sort by source path and page range for adjacency detection
        sorted_results = sorted(
            results,
            key=lambda r: (
                r.chunk.metadata.source_path,
                r.chunk.page_range[0] if r.chunk.page_range else 0,
            ),
        )

        merged: list[SearchResult] = []
        current = sorted_results[0]

        for next_result in sorted_results[1:]:
            if self._are_adjacent(current.chunk, next_result.chunk):
                # Merge chunks
                current = self._merge_results(current, next_result)
            else:
                merged.append(current)
                current = next_result

        merged.append(current)

        # Re-sort by relevance (original distance)
        merged.sort(key=lambda r: r.distance)

        return merged

    def _are_adjacent(self, chunk1: Chunk, chunk2: Chunk) -> bool:
        """Check if two chunks are adjacent in the source document."""
        # Must be from same source
        if chunk1.metadata.source_path != chunk2.metadata.source_path:
            return False

        # Check page ranges
        range1 = chunk1.page_range
        range2 = chunk2.page_range

        if range1 is None or range2 is None:
            # If no page info, check if headings match (same section)
            return chunk1.headings == chunk2.headings

        # Adjacent if page ranges are consecutive or overlapping
        # range1 = (start1, end1), range2 = (start2, end2)
        # Adjacent if end1 >= start2 - 1 (allowing for 1-page gap)
        return range1[1] >= range2[0] - 1 or range2[1] >= range1[0] - 1

    def _merge_results(
        self,
        result1: SearchResult,
        result2: SearchResult,
    ) -> SearchResult:
        """Merge two adjacent search results into one."""
        chunk1 = result1.chunk
        chunk2 = result2.chunk

        # Combine text with separator
        merged_text = f"{chunk1.text}\n\n{chunk2.text}"

        # Combine page ranges
        merged_page_range = None
        if chunk1.page_range and chunk2.page_range:
            merged_page_range = (
                min(chunk1.page_range[0], chunk2.page_range[0]),
                max(chunk1.page_range[1], chunk2.page_range[1]),
            )
        elif chunk1.page_range:
            merged_page_range = chunk1.page_range
        elif chunk2.page_range:
            merged_page_range = chunk2.page_range

        # Use better distance (lower is better)
        best_distance = min(result1.distance, result2.distance)

        # Merge headings (union, preserving order)
        merged_headings = chunk1.headings.copy()
        for h in chunk2.headings:
            if h not in merged_headings:
                merged_headings.append(h)

        merged_chunk = Chunk(
            id=f"{chunk1.id}_merged_{chunk2.id}",
            text=merged_text,
            token_count=chunk1.token_count + chunk2.token_count,
            metadata=chunk1.metadata,  # Use first chunk's metadata
            headings=merged_headings,
            page_range=merged_page_range,
            contains_math=chunk1.contains_math or chunk2.contains_math,
            contains_code=chunk1.contains_code or chunk2.contains_code,
        )

        return SearchResult(
            chunk=merged_chunk,
            distance=best_distance,
            rerank_score=max(
                result1.rerank_score or 0,
                result2.rerank_score or 0,
            )
            if result1.rerank_score or result2.rerank_score
            else None,
        )

    def _categorize_chunks(
        self,
        results: list[SearchResult],
    ) -> tuple[list[SearchResult], list[SearchResult]]:
        """
        Categorize chunks into theoretical concepts and mathematical formulations.

        Parameters
        ----------
        results : list[SearchResult]
            All search results.

        Returns
        -------
        tuple[list[SearchResult], list[SearchResult]]
            (theoretical_chunks, math_chunks)
        """
        theoretical: list[SearchResult] = []
        math: list[SearchResult] = []

        for result in results:
            if result.chunk.contains_math:
                math.append(result)
            else:
                theoretical.append(result)

        # If all chunks are one type, split them roughly in half
        if not theoretical and math:
            mid = len(math) // 2
            theoretical = math[:mid]
            math = math[mid:]
        elif not math and theoretical:
            # Keep all as theoretical if no math
            pass

        return theoretical, math

    def _format_topic_guide(
        self,
        topic: str,
        theoretical_chunks: list[SearchResult],
        math_chunks: list[SearchResult],
        all_chunks: list[SearchResult],
    ) -> str:
        """
        Format chunks into a structured Markdown document.

        Parameters
        ----------
        topic : str
            The topic being synthesized.
        theoretical_chunks : list[SearchResult]
            Chunks with theoretical concepts.
        math_chunks : list[SearchResult]
            Chunks with mathematical formulations.
        all_chunks : list[SearchResult]
            All chunks for reference extraction.

        Returns
        -------
        str
            Formatted Markdown document.
        """
        sections = []

        # Header
        sections.append(f"# Generated Context for: {topic}")
        sections.append("")

        # Key Theoretical Concepts section
        sections.append("## Key Theoretical Concepts")
        sections.append("")

        if theoretical_chunks:
            for result in theoretical_chunks:
                chunk = result.chunk
                # Add section context if available
                if chunk.headings:
                    heading_path = " > ".join(chunk.headings)
                    sections.append(f"### {heading_path}")
                    sections.append("")

                sections.append(chunk.text)
                sections.append("")

                # Add source attribution
                source_info = self._format_source_attribution(chunk)
                if source_info:
                    sections.append(f"*{source_info}*")
                    sections.append("")
        else:
            sections.append("*No theoretical content found.*")
            sections.append("")

        # Mathematical Formulations section
        if self.config.include_math_section:
            sections.append("## Mathematical Formulations")
            sections.append("")

            if math_chunks:
                for result in math_chunks:
                    chunk = result.chunk
                    # Add section context if available
                    if chunk.headings:
                        heading_path = " > ".join(chunk.headings)
                        sections.append(f"### {heading_path}")
                        sections.append("")

                    sections.append(chunk.text)
                    sections.append("")

                    # Add source attribution
                    source_info = self._format_source_attribution(chunk)
                    if source_info:
                        sections.append(f"*{source_info}*")
                        sections.append("")
            else:
                sections.append("*No mathematical formulations found.*")
                sections.append("")

        # References section
        if self.config.include_references:
            sections.append("## References")
            sections.append("")

            references = self._extract_references(all_chunks)
            for ref in references:
                sections.append(f"- {ref}")
            sections.append("")

        return "\n".join(sections)

    def _format_source_attribution(self, chunk: Chunk) -> str:
        """Format source attribution for a chunk."""
        parts = []

        if chunk.metadata.title:
            parts.append(f"Source: {chunk.metadata.title}")
        else:
            # Use filename as fallback
            source_path = Path(chunk.metadata.source_path)
            parts.append(f"Source: {source_path.stem}")

        if chunk.page_range:
            start, end = chunk.page_range
            if start == end:
                parts.append(f"Page {start}")
            else:
                parts.append(f"Pages {start}-{end}")

        return ", ".join(parts)

    def _extract_references(self, chunks: list[SearchResult]) -> list[str]:
        """Extract unique references from chunks."""
        references: dict[str, str] = {}  # source_path -> formatted reference

        for result in chunks:
            chunk = result.chunk
            source_path = chunk.metadata.source_path

            if source_path not in references:
                parts = []
                parts.append(f"**{chunk.metadata.title or Path(source_path).stem}**")

                # Add page info if available
                if chunk.page_range:
                    start, end = chunk.page_range
                    if start == end:
                        parts.append(f"Page {start}")
                    else:
                        parts.append(f"Pages {start}-{end}")
                else:
                    # Collect all page references
                    pass

                references[source_path] = ", ".join(parts)

        return list(references.values())

    def _format_empty_guide(self, topic: str) -> str:
        """Format an empty guide when no results are found."""
        return f"""# Generated Context for: {topic}

## Key Theoretical Concepts

*No relevant content found in the knowledge base.*

## Mathematical Formulations

*No mathematical formulations found.*

## References

*No sources available.*

---
*Tip: Try ingesting relevant documents using `librarian ingest <path>`*
"""


def synthesize_topic_guide(
    topic_query: str,
    collection: str = "global",
    vector_store: VectorStore | None = None,
) -> str:
    """
    Convenience function for synthesizing a topic guide.

    This is the primary entry point for context synthesis.

    Parameters
    ----------
    topic_query : str
        The topic to generate context for.
    collection : str
        Collection to search (default: "global").
    vector_store : VectorStore | None
        Optional vector store. Uses default if None.

    Returns
    -------
    str
        Formatted Markdown context guide.

    Examples
    --------
    >>> guide = synthesize_topic_guide("quantum field theory")
    >>> print(guide)
    # Generated Context for: quantum field theory
    ...
    """
    synthesizer = ContextSynthesizer(vector_store=vector_store)
    return synthesizer.synthesize_topic_guide(topic_query, collection)
