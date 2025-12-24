# Omni-Librarian

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)

**Second Brain for AI Coding Assistants**

Omni-Librarian bridges the gap between "Passive Knowledge" (PDFs, textbooks, and papers on your disk) and "Active Context" (the specific equations, algorithms, and rules needed for your current coding task).

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Your Knowledge Base                          │
├─────────────────────────────────┬───────────────────────────────────┤
│        THE LIBRARY              │           THE RAM                 │
│    (Long-term Storage)          │      (Working Memory)             │
├─────────────────────────────────┼───────────────────────────────────┤
│ • All your ingested books       │ • Topic-specific context          │
│ • Vector embeddings (ChromaDB)  │ • Synthesized per-project         │
│ • Semantic search enabled       │ • Saved as theory_context.md      │
└─────────────────────────────────┴───────────────────────────────────┘
```

## Features

- **Math & Code Safe Parsing**: Uses IBM Docling (Granite-Docling-258M) trained specifically on mathematical expressions and code
- **Local-First**: All embeddings and reranking done locally with sentence-transformers—no API keys required
- **Smart Chunking**: Context-aware chunking that never splits equations (`$$...$$`) or code blocks (`` ``` ``)
- **Context Synthesis**: Generate structured "theory guides" with concepts, equations, and references
- **MCP Integration**: Seamlessly works with Claude Desktop and Claude Code via Model Context Protocol

## Installation

```bash
# Install with uv (recommended)
uv add omni-librarian

# Or with pip
pip install omni-librarian
```

## Quick Start

```bash
# 1. Configure Claude integration (auto-detects OS and config paths)
librarian install

# 2. Ingest your technical documents
librarian ingest ~/Documents/Physics/ --collection physics
librarian ingest ~/Documents/ML/ --collection ml

# 3. Restart Claude Desktop/Code to load the MCP server

# 4. Ask Claude to generate context for your project:
# "Generate a theory guide for 'quantum harmonic oscillator wavefunctions'
#  and save it to docs/theory_context.md"
```

## How It Works

### Phase 1: Building Your Library (One-time)

```bash
librarian ingest ~/Books/Physics/ --collection physics
librarian ingest ~/Papers/ML/ --collection ml
```

Documents are parsed with LaTeX preservation, chunked intelligently, embedded locally, and stored in ChromaDB.

### Phase 2: Project Initialization (The "RAM" Step)

Ask Claude:
> "I'm simulating coupled laser dynamics. Generate a theory guide for 'coupled mode theory and phase locking' and save it to `docs/theory_context.md`."

Claude calls `generate_topic_guide()`, retrieves 15-20 relevant chunks, synthesizes them into a structured document, and saves your "working memory."

### Phase 3: Active Coding (Quick Reference)

Ask Claude:
> "I'm getting a dimension mismatch in the coupling term. Check the library for the exact matrix form."

Claude calls `consult_library()` for a quick fact-check from your knowledge base.

## Why Math-Safe Parsing Matters

Most document parsers fail on physics and math content:

| Problem | Example | Result |
|---------|---------|--------|
| OCR not trained on math | `∫` symbol | Outputs garbage |
| LaTeX lost in conversion | `$\frac{a}{b}$` | Becomes `a/b` |
| Chunking breaks derivations | Multi-step proof | Split mid-equation |

### Our Solution

1. **Specialized Models**: IBM Docling trained on 500K+ math formulas
2. **DocTags Format**: Equations are structurally marked, never confused with text
3. **Quality Validation**: Automatic fallback to Marker if quality < 0.7
4. **Smart Chunking**: Atomic blocks for equations, code, and derivation sequences

**Storage format** (Markdown with LaTeX):
```markdown
## The Schrödinger Equation

The time-independent form is:

$$\hat{H}\psi = E\psi$$

where $\hat{H} = -\frac{\hbar^2}{2m}\nabla^2 + V(\mathbf{r})$
```

## CLI Reference

```bash
# Ingestion
librarian ingest <path> [--collection NAME] [--recursive]

# Search
librarian search <query> [--collection NAME] [--top-k N]

# Context Synthesis
librarian synthesize <topic> [--output FILE] [--top-k N]

# Collections
librarian collections

# MCP Integration
librarian install [desktop|code|all] [--dry-run]
librarian uninstall [desktop|code|all]
librarian status
librarian serve  # Manual server start for debugging
```

## MCP Tools

When integrated with Claude, these tools are available:

### `consult_library(query, collection, top_k)`

Quick semantic search—returns 3-5 focused snippets with source attribution.

```python
consult_library("gradient descent optimization", collection="ml", top_k=3)
```

### `generate_topic_guide(topic, collection, top_k)`

Deep synthesis—generates structured Markdown with theory, equations, and references.

```python
generate_topic_guide("transformer attention mechanism", collection="ml", top_k=15)
```

## Configuration

Configuration is stored at `~/.omni-librarian/config.toml`:

```toml
[general]
default_collection = "global"
log_level = "INFO"

[embeddings]
model = "all-MiniLM-L6-v2"
batch_size = 32

[reranker]
model = "cross-encoder/ms-marco-MiniLM-L-6-v2"
top_n = 20

[chunking]
max_tokens = 512
overlap_tokens = 50

[synthesis]
default_format = "markdown"
default_top_k = 10

[mcp]
transport = "stdio"
port = 8765
```

## Documentation

| Document | Description |
|----------|-------------|
| [Concepts](docs/concepts.md) | Architecture and design philosophy |
| [Installation](docs/installation.md) | Complete setup guide |
| [User Guide](docs/user-guide.md) | Full workflow walkthrough |
| [API Reference](docs/api-reference.md) | CLI, MCP tools, and Python API |
| [Troubleshooting](docs/troubleshooting.md) | Common issues and solutions |

## Development

```bash
# Clone and install in dev mode
git clone https://github.com/omriwen/omni-librarian.git
cd omni-librarian
uv sync --dev

# Run tests
uv run pytest

# Format and lint
uv run ruff check --fix . && uv run ruff format .

# Type check
uv run mypy .
```

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌───────────────┐     ┌──────────────┐
│  Document   │────▶│   Parser     │────▶│  SmartChunker │────▶│  Embedder    │
│  (PDF/etc)  │     │  (Docling)   │     │               │     │  (ST)        │
└─────────────┘     └──────┬───────┘     └───────────────┘     └──────┬───────┘
                           │                                          │
                    Quality Check                                     ▼
                           │                                   ┌──────────────┐
                    If < 0.7 ──▶ Fallback (Marker)            │   ChromaDB   │
                                                               └──────┬───────┘
                                                                      │
┌──────────────────────────────────────────────────────────────────────┘
│
▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                              MCP SERVER                                       │
├──────────────────────────────────┬───────────────────────────────────────────┤
│      consult_library()           │         generate_topic_guide()             │
│   (Quick Search - 3-5 results)   │    (Deep Synthesis - 15-20 chunks)        │
└──────────────────────────────────┴───────────────────────────────────────────┘
```

## Requirements

- Python 3.11+
- 8GB+ RAM (for embedding models)
- 5GB+ disk space (for models and vector database)

## License

MIT License - see [LICENSE](LICENSE) for details.

---

**Built for developers who need their AI assistant to understand the theory behind the code.**
