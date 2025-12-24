# API Reference

Complete reference for Omni-Librarian's CLI commands, MCP tools, and Python API.

## CLI Commands

### librarian ingest

Ingest documents into the knowledge base.

```bash
librarian ingest <PATH> [OPTIONS]
```

**Arguments:**

| Argument | Type | Required | Description |
|----------|------|----------|-------------|
| `PATH` | path | Yes | Path to file or directory to ingest |

**Options:**

| Option | Short | Type | Default | Description |
|--------|-------|------|---------|-------------|
| `--collection` | `-c` | string | "global" | Collection to add documents to |
| `--recursive` | `-r` | flag | True | Recursively process directories |
| `--pattern` | | string | "*" | Glob pattern for file filtering |

**Examples:**

```bash
# Ingest a single file
librarian ingest textbook.pdf

# Ingest directory to specific collection
librarian ingest ~/Books/Physics/ --collection physics

# Ingest only PDFs, non-recursively
librarian ingest ~/Papers/ --pattern "*.pdf" --no-recursive
```

---

### librarian search

Search the knowledge base.

```bash
librarian search <QUERY> [OPTIONS]
```

**Arguments:**

| Argument | Type | Required | Description |
|----------|------|----------|-------------|
| `QUERY` | string | Yes | Search query |

**Options:**

| Option | Short | Type | Default | Description |
|--------|-------|------|---------|-------------|
| `--collection` | `-c` | string | "global" | Collection to search |
| `--top-k` | `-k` | int | 5 | Number of results to return |

**Examples:**

```bash
# Basic search
librarian search "gradient descent"

# Search specific collection with more results
librarian search "quantum mechanics" --collection physics -k 10
```

---

### librarian synthesize

Generate a comprehensive context guide for a topic.

```bash
librarian synthesize <TOPIC> [OPTIONS]
```

**Arguments:**

| Argument | Type | Required | Description |
|----------|------|----------|-------------|
| `TOPIC` | string | Yes | Topic to synthesize context for |

**Options:**

| Option | Short | Type | Default | Description |
|--------|-------|------|---------|-------------|
| `--collection` | `-c` | string | "global" | Collection to search |
| `--output` | `-o` | path | None | Output file path |
| `--top-k` | `-k` | int | 15 | Number of chunks to retrieve |

**Examples:**

```bash
# Generate and display context
librarian synthesize "transformer attention"

# Save to file
librarian synthesize "neural networks" -o docs/context.md

# From specific collection with more chunks
librarian synthesize "Schrödinger equation" -c physics -k 20
```

---

### librarian install

Install MCP server into Claude Desktop/Code configuration.

```bash
librarian install [TARGET] [OPTIONS]
```

**Arguments:**

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `TARGET` | string | "all" | Target: "desktop", "code", or "all" |

**Options:**

| Option | Short | Type | Default | Description |
|--------|-------|------|---------|-------------|
| `--name` | `-n` | string | "omni-librarian" | Name for MCP server entry |
| `--dry-run` | `-d` | flag | False | Preview without making changes |

**Examples:**

```bash
# Install to both Claude Desktop and Code
librarian install

# Install to Claude Desktop only
librarian install desktop

# Preview changes
librarian install --dry-run
```

---

### librarian uninstall

Remove MCP server from Claude configuration.

```bash
librarian uninstall [TARGET] [OPTIONS]
```

**Arguments:**

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `TARGET` | string | "all" | Target: "desktop", "code", or "all" |

**Options:**

| Option | Short | Type | Default | Description |
|--------|-------|------|---------|-------------|
| `--name` | `-n` | string | "omni-librarian" | Name of MCP server entry to remove |
| `--dry-run` | `-d` | flag | False | Preview without making changes |

---

### librarian status

Show installation status and configuration info.

```bash
librarian status
```

Displays:
- Operating system detection
- Python executable path
- MCP server path
- Installation status for Claude Desktop/Code
- Other installed MCP servers

---

### librarian collections

List all collections in the knowledge base.

```bash
librarian collections
```

Displays table with collection names and chunk counts.

---

### librarian serve

Start the MCP server directly (for testing/debugging).

```bash
librarian serve
```

Runs the MCP server in the current terminal. Normally, Claude launches the server automatically.

---

## MCP Tools

These tools are exposed via the Model Context Protocol when integrated with Claude.

### consult_library

Quick semantic search for coding context.

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | string | required | Natural language search query |
| `collection` | string | "global" | Collection to search in |
| `top_k` | int | 3 | Number of results (1-5) |

**Returns:** Formatted Markdown string with:
- Section headers from matched documents
- Truncated content snippets (max 500 chars)
- Source attribution (title, page numbers)

**Example Response:**

```markdown
## Results for: gradient descent optimization

### 1. Deep Learning > Chapter 8: Optimization
Gradient descent updates parameters in the direction of steepest descent...

*Source: Deep Learning (Goodfellow), Pages 271-273*

### 2. Machine Learning > Optimization Methods
The learning rate η controls step size in gradient descent...

*Source: Pattern Recognition and ML, Page 142*
```

---

### generate_topic_guide

Generate comprehensive context document for a topic.

**Parameters:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `topic` | string | required | Topic to generate context for |
| `collection` | string | "global" | Collection to search in |
| `top_k` | int | 15 | Number of chunks to retrieve (5-30) |

**Returns:** Structured Markdown document with:
- Key Theoretical Concepts section
- Mathematical Formulations section (with LaTeX)
- References section

**Example Response:**

```markdown
# Generated Context for: backpropagation algorithm

## Key Theoretical Concepts

### Neural Networks > Training > Backpropagation
Backpropagation computes gradients of the loss function with respect
to each weight by applying the chain rule...

*Source: Deep Learning (Goodfellow), Pages 197-205*

## Mathematical Formulations

### Chain Rule Application
The gradient of the loss with respect to weight $w_{ij}$ is:
$$\frac{\partial L}{\partial w_{ij}} = \delta_j \cdot a_i$$

where $\delta_j$ is the error signal and $a_i$ is the activation.

*Source: Deep Learning (Goodfellow), Page 201*

## References

- **Deep Learning (Goodfellow)**, Pages 197-215
- **Neural Networks and Deep Learning**, Pages 45-67
```

---

## Python API

For programmatic usage, Omni-Librarian provides Python classes.

### IngestionEngine

Main class for ingesting documents.

```python
from omni_librarian.ingestion.engine import IngestionEngine

engine = IngestionEngine()

# Ingest single file
result = engine.ingest_file(
    path=Path("textbook.pdf"),
    collection="physics"
)

# Ingest batch of files
results = engine.ingest_batch(
    paths=[Path("a.pdf"), Path("b.pdf")],
    collection="global"
)
```

**IngestionResult attributes:**
- `status`: IngestionStatus (success, partial, failed)
- `chunks`: list[Chunk] - Generated chunks
- `warnings`: list[str] - Any warnings during processing
- `metadata`: dict - Document metadata

---

### ChromaVectorStore

Vector database interface.

```python
from omni_librarian.library.storage import ChromaVectorStore

store = ChromaVectorStore()

# Search for chunks
results = store.search(
    query="quantum mechanics",
    collection="physics",
    top_k=10
)

# List collections
collections = store.list_collections()

# Get collection stats
stats = store.get_collection_stats("physics")
```

**SearchResult attributes:**
- `chunk`: Chunk - The matched chunk
- `distance`: float - Semantic distance (lower is better)
- `rerank_score`: float | None - Cross-encoder rerank score

---

### ContextSynthesizer

Context generation for topics.

```python
from omni_librarian.bridge.synthesizer import (
    ContextSynthesizer,
    SynthesisConfig
)

config = SynthesisConfig(
    top_k=15,
    merge_adjacent=True,
    include_math_section=True,
    include_references=True,
)

synthesizer = ContextSynthesizer(config=config)

# Generate topic guide
guide = synthesizer.synthesize_topic_guide(
    topic_query="quantum entanglement",
    collection="physics"
)

# Full synthesis with metadata
result = synthesizer.synthesize(
    topic="neural networks",
    collection="ml",
    output_path=Path("context.md")
)
```

**SynthesisConfig options:**
- `top_k`: Number of chunks to retrieve (default: 15)
- `merge_adjacent`: Merge adjacent chunks from same source (default: True)
- `include_math_section`: Include Mathematical Formulations section (default: True)
- `include_references`: Include References section (default: True)

---

### Configuration

Access and modify configuration.

```python
from omni_librarian.core.config import get_config, LibrarianConfig

# Get current config (cached)
config = get_config()

# Access settings
print(config.embeddings.model)
print(config.chunking.max_tokens)

# Create custom config
custom = LibrarianConfig(
    default_collection="physics",
    embeddings=EmbeddingConfig(model="all-mpnet-base-v2"),
    chunking=ChunkingConfig(max_tokens=1024),
)
```

---

## Configuration Reference

Configuration file location: `~/.omni-librarian/config.toml`

### [general]

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `default_collection` | string | "global" | Default collection for operations |
| `log_level` | string | "INFO" | Logging level (DEBUG, INFO, WARNING, ERROR) |

### [embeddings]

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `model` | string | "all-MiniLM-L6-v2" | Sentence-transformers model |
| `batch_size` | int | 32 | Batch size for embedding |

### [reranker]

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `model` | string | "cross-encoder/ms-marco-MiniLM-L-6-v2" | Cross-encoder model |
| `top_n` | int | 20 | Number of candidates to rerank |

### [chunking]

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `max_tokens` | int | 512 | Maximum tokens per chunk |
| `overlap_tokens` | int | 50 | Token overlap between chunks |
| `min_chunk_tokens` | int | 100 | Minimum tokens for a chunk |

### [synthesis]

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `default_format` | string | "markdown" | Output format |
| `default_top_k` | int | 10 | Default chunks to retrieve |

### [mcp]

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `transport` | string | "stdio" | Transport protocol (stdio, http) |
| `port` | int | 8765 | Port for HTTP transport |

---

## Environment Variables

All configuration options can be overridden with environment variables using the `LIBRARIAN_` prefix:

```bash
# General settings
export LIBRARIAN_DEFAULT_COLLECTION="physics"
export LIBRARIAN_LOG_LEVEL="DEBUG"

# Nested settings use double underscore
export LIBRARIAN_EMBEDDINGS__MODEL="all-mpnet-base-v2"
export LIBRARIAN_EMBEDDINGS__BATCH_SIZE="64"
export LIBRARIAN_CHUNKING__MAX_TOKENS="1024"
```
