"""
MCP (Model Context Protocol) server for omni-librarian.

This module exposes the librarian's knowledge base to AI coding assistants
via the MCP protocol, enabling context-aware coding assistance.

Tools
-----
consult_library
    Quick semantic search for coding context - returns short, focused snippets.

generate_topic_guide
    Deep synthesis of a topic - generates comprehensive context documents.
"""

from pathlib import Path

from fastmcp import FastMCP
from loguru import logger

from omni_librarian.bridge.synthesizer import ContextSynthesizer, SynthesisConfig
from omni_librarian.core.config import get_config
from omni_librarian.library.storage import ChromaVectorStore

# Initialize MCP server
mcp = FastMCP(
    name="omni-librarian",
    version="0.1.0",
    description="Second Brain for AI Coding Assistants - Semantic search across your knowledge base",
)


def _get_vector_store() -> ChromaVectorStore:
    """
    Get or create the vector store instance.

    Returns
    -------
    ChromaVectorStore
        The initialized vector store.
    """
    return ChromaVectorStore()


def _truncate_text(text: str, max_chars: int = 500) -> str:
    """
    Truncate text to maximum characters, preserving word boundaries.

    Parameters
    ----------
    text : str
        Text to truncate.
    max_chars : int
        Maximum characters (default: 500).

    Returns
    -------
    str
        Truncated text with ellipsis if needed.
    """
    if len(text) <= max_chars:
        return text
    # Find last space before limit
    truncated = text[:max_chars].rsplit(" ", 1)[0]
    return f"{truncated}..."


@mcp.tool()
def consult_library(
    query: str,
    collection: str = "global",
    top_k: int = 3,
) -> str:
    """
    Quick semantic search for coding context.

    Use this for fast lookups during coding - returns short, focused snippets
    from your knowledge base that are most relevant to your query.

    Parameters
    ----------
    query : str
        Natural language query describing what you're looking for.
        Examples: "how to implement backpropagation", "Fourier transform formula"
    collection : str
        Collection to search in (default: "global").
    top_k : int
        Number of results to return (default: 3, max: 5).

    Returns
    -------
    str
        Formatted search results with source attribution.

    Examples
    --------
    >>> consult_library("gradient descent optimization")
    ## Results for: gradient descent optimization

    ### 1. Deep Learning > Chapter 8: Optimization
    Gradient descent updates parameters in the negative gradient direction...
    *Source: Deep Learning (Goodfellow), Pages 271-273*

    ### 2. Machine Learning > Optimization Methods
    The learning rate η controls step size in gradient descent...
    *Source: Pattern Recognition and ML, Page 142*
    """
    logger.info(f"consult_library called with query: {query[:50]}...")

    # Clamp top_k
    top_k = min(max(top_k, 1), 5)

    try:
        store = _get_vector_store()
        results = store.search(query=query, collection=collection, top_k=top_k)

        if not results:
            return f"No results found for: {query}\n\nTry different keywords or check that documents have been ingested with `librarian ingest <path>`."

        # Format results as concise snippets
        sections = [f"## Results for: {query}\n"]

        for i, result in enumerate(results, 1):
            chunk = result.chunk

            # Build heading
            if chunk.headings:
                heading = " > ".join(chunk.headings)
                sections.append(f"### {i}. {heading}")
            else:
                sections.append(f"### {i}. Result")

            # Add truncated content
            snippet = _truncate_text(chunk.text, max_chars=500)
            sections.append(f"\n{snippet}\n")

            # Add source attribution
            source_parts = []
            if chunk.metadata.title:
                source_parts.append(chunk.metadata.title)
            else:
                source_parts.append(Path(chunk.metadata.source_path).stem)

            if chunk.page_range:
                start, end = chunk.page_range
                if start == end:
                    source_parts.append(f"Page {start}")
                else:
                    source_parts.append(f"Pages {start}-{end}")

            sections.append(f"*Source: {', '.join(source_parts)}*\n")

        return "\n".join(sections)

    except Exception as e:
        logger.error(f"consult_library error: {e}")
        return f"Error searching library: {e}"


@mcp.tool()
def generate_topic_guide(
    topic: str,
    collection: str = "global",
    top_k: int = 15,
) -> str:
    """
    Generate comprehensive context for a topic.

    This is the "heavy" synthesis tool - it retrieves, deduplicates, and
    organizes relevant content into a structured Markdown document with:
    - Key Theoretical Concepts
    - Mathematical Formulations
    - References

    Use this when you need deep context about a topic, not just quick lookups.

    Parameters
    ----------
    topic : str
        The topic to generate context for.
        Examples: "quantum entanglement", "transformer attention mechanism"
    collection : str
        Collection to search in (default: "global").
    top_k : int
        Number of chunks to retrieve for synthesis (default: 15, max: 30).

    Returns
    -------
    str
        Structured Markdown document with synthesized context.

    Examples
    --------
    >>> guide = generate_topic_guide("backpropagation algorithm")
    # Generated Context for: backpropagation algorithm

    ## Key Theoretical Concepts

    ### Neural Networks > Training > Backpropagation
    Backpropagation computes gradients of the loss function with respect
    to each weight by applying the chain rule...

    ## Mathematical Formulations

    ### Chain Rule Application
    The gradient of the loss with respect to weight w_ij is:
    $$\\frac{\\partial L}{\\partial w_{ij}} = \\delta_j \\cdot a_i$$
    ...

    ## References

    - **Deep Learning (Goodfellow)**, Pages 197-215
    - **Neural Networks and Deep Learning**, Pages 45-67
    """
    logger.info(f"generate_topic_guide called for topic: {topic}")

    # Clamp top_k
    top_k = min(max(top_k, 5), 30)

    try:
        config = SynthesisConfig(
            top_k=top_k,
            merge_adjacent=True,
            include_math_section=True,
            include_references=True,
        )

        synthesizer = ContextSynthesizer(
            vector_store=_get_vector_store(),
            config=config,
        )

        guide = synthesizer.synthesize_topic_guide(
            topic_query=topic,
            collection=collection,
        )

        logger.info(f"Generated topic guide for: {topic}")
        return guide

    except Exception as e:
        logger.error(f"generate_topic_guide error: {e}")
        return f"Error generating topic guide: {e}"


def create_server() -> FastMCP:
    """
    Create and configure the MCP server.

    Returns
    -------
    FastMCP
        Configured MCP server instance ready to run.
    """
    logger.info("Creating omni-librarian MCP server")
    return mcp


def main() -> None:
    """
    Run the MCP server.

    This is the entry point when running the server directly.
    The server uses stdio transport by default for Claude integration.
    """
    logger.info("Starting omni-librarian MCP server")

    config = get_config()

    if config.mcp.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        mcp.run(transport="sse", port=config.mcp.port)


if __name__ == "__main__":
    main()
