# Architecture & Core Concepts

This document explains the design philosophy behind Omni-Librarian and the key abstractions that make it work.

## The Problem: Passive vs Active Knowledge

AI coding assistants have access to vast training data but lack **domain-specific knowledge** from the technical books, papers, and manuals you own. There's a fundamental gap between:

- **Passive Knowledge**: PDFs sitting on your disk (textbooks, papers, documentation)
- **Active Context**: The specific equations, algorithms, and rules needed for your current task

Traditional approaches like simple keyword search or copy-pasting from PDFs don't work because:

1. They require you to know exactly what to look for
2. They don't preserve mathematical notation or code structure
3. They lack semantic understanding of your query

## The Solution: Library + RAM Architecture

Omni-Librarian bridges this gap using a two-component model inspired by how human experts work:

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Your Knowledge Base                          │
├─────────────────────────────────┬───────────────────────────────────┤
│        THE LIBRARY              │           THE RAM                 │
│    (Long-term Storage)          │      (Working Memory)             │
├─────────────────────────────────┼───────────────────────────────────┤
│ • All your ingested books       │ • Topic-specific context          │
│ • Vector embeddings (ChromaDB)  │ • Synthesized from Library        │
│ • Persists across sessions      │ • Generated per-project           │
│ • Semantic search enabled       │ • Saved as theory_context.md      │
└─────────────────────────────────┴───────────────────────────────────┘
                │                           ▲
                │     consult_library()     │
                ├───────────────────────────┤
                │                           │
                │  generate_topic_guide()   │
                └───────────────────────────┘
```

### The Library (Long-term Storage)

The Library is your permanent knowledge repository:

- **Ingestion Engine**: Parses PDFs, EPUBs, and other documents using math-safe parsers
- **Vector Database**: Stores document chunks as semantic embeddings in ChromaDB
- **Location**: `~/.omni-librarian/chromadb/` (persists across all projects)

When you run `librarian ingest ~/My_Physics_Books/`, the documents are:
1. Parsed with LaTeX/code preservation
2. Split into semantic chunks (respecting equation boundaries)
3. Embedded using sentence-transformers
4. Stored in ChromaDB with full metadata

### The RAM (Working Memory)

The RAM is your project-specific context:

- **Context Synthesizer**: Aggregates multiple chunks into coherent documents
- **Topic Guides**: Structured Markdown with theory, equations, and references
- **Location**: Your project directory (e.g., `docs/theory_context.md`)

When you ask Claude to generate a topic guide, it:
1. Searches the Library for relevant chunks (top 15-20)
2. Deduplicates and merges adjacent content
3. Categorizes into theoretical concepts vs mathematical formulations
4. Formats as a structured Markdown document
5. Claude saves this to your project as "working memory"

## Why Math-Safe Parsing Matters

This is the core innovation. Most document parsers fail on physics and math content because:

| Problem | Example | Result |
|---------|---------|--------|
| OCR not trained on math | `∫` symbol | Outputs garbage or `?` |
| LaTeX lost in conversion | `$\frac{a}{b}$` | Becomes `a/b` or nothing |
| Chunking breaks derivations | Multi-step proof | Split mid-equation |

### Our Multi-Layer Solution

#### Layer 1: Specialized Model Training

We use **IBM Docling** (Granite-Docling-258M) as the primary parser because it was specifically trained on:

| Dataset | Purpose | Size |
|---------|---------|------|
| SynthFormulaNet | Math expressions → LaTeX | 500K+ formulas |
| SynthCodeNet | Code recognition | 50+ programming languages |

This training teaches the model to recognize mathematical notation and output valid LaTeX.

#### Layer 2: DocTags Intermediate Format

Docling produces a structured **DocTags** format that explicitly marks equations:

```xml
<document>
  <heading level="1">Classical Mechanics</heading>
  <text>The Lagrangian is defined as...</text>
  <equation id="eq1">$$L = T - V = \frac{1}{2}m\dot{x}^2 - V(x)$$</equation>
  <text>where T is kinetic energy and V is potential energy.</text>
</document>
```

Equations are never confused with regular text because they're structurally separated.

#### Layer 3: Quality Validation

After parsing, we validate content quality:

```python
# Quality checks for math content
quality_checks = {
    "garbled_ratio": < 0.10,        # Less than 10% garbage characters
    "latex_present": True,          # Contains $, $$, or \begin{equation}
    "balanced_braces": True,        # All { } are matched
    "no_ocr_garbage": True,         # No impossible sequences like "§Ωß∂"
}
```

If quality drops below 0.7, we automatically fall back to Marker with LLM enhancement.

#### Layer 4: Smart Chunking

The `SmartChunker` treats equations and code as **atomic blocks**:

```python
# NEVER split these:
ATOMIC_BLOCKS = [
    r'$$...$$',           # Display equations
    r'$...$',             # Inline equations
    r'```...```',         # Code blocks
    r'\begin{...}...\end{...}',  # LaTeX environments
]

# Preserve derivation context:
if last_block_type == "equation" and next_block_type == "equation":
    keep_together = True  # Consecutive equations = derivation

if next_text.contains(["therefore", "thus", "hence", "from equation"]):
    keep_together = True  # Explanatory text belongs with equation
```

#### Layer 5: Fallback Chain

If Docling fails, we have intelligent fallbacks:

| Priority | Parser | Trigger |
|----------|--------|---------|
| 0 (Primary) | Docling | Always tried first |
| 10 (Fallback) | Marker + LLM | If Docling quality < 0.7 |

## Storage Format

All content is stored as Markdown with LaTeX:

```markdown
## The Schrödinger Equation

The time-independent Schrödinger equation is:

$$\hat{H}\psi = E\psi$$

where $\hat{H}$ is the Hamiltonian operator:

$$\hat{H} = -\frac{\hbar^2}{2m}\nabla^2 + V(\mathbf{r})$$
```

This format is:
- Human-readable in any text editor
- AI-consumable (all LLMs understand LaTeX)
- Version-controllable with Git
- Searchable (equations are text, not images)

## The MCP Integration

Omni-Librarian exposes two tools via [Model Context Protocol (MCP)](https://modelcontextprotocol.io/):

### `consult_library(query, collection, top_k)`

**Purpose**: Quick fact-checking during coding

- Returns short, focused snippets (3-5 results)
- Optimized for speed
- Use when: "What's the formula for X?" or "Check the exact syntax for Y"

### `generate_topic_guide(topic, collection, top_k)`

**Purpose**: Deep context synthesis for project initialization

- Returns structured Markdown document (15-20 chunks synthesized)
- Includes theory, equations, and references
- Use when: Starting a new simulation/project that needs domain context

## Data Flow Diagram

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
                    ┌─────────────────────────────────────────────────┘
                    │
                    ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                              MCP SERVER                                       │
├──────────────────────────────────┬───────────────────────────────────────────┤
│      consult_library()           │         generate_topic_guide()             │
│   (Quick Search - 3-5 results)   │    (Deep Synthesis - 15-20 chunks)        │
└──────────────────────────────────┴───────────────────────────────────────────┘
                    │                               │
                    ▼                               ▼
            ┌─────────────┐                 ┌─────────────────┐
            │   Claude    │                 │  theory_context │
            │  Response   │                 │      .md        │
            └─────────────┘                 └─────────────────┘
```

## Collections

Documents can be organized into named **collections**:

```bash
# Physics textbooks
librarian ingest ~/Books/Physics/ --collection physics

# Machine learning papers
librarian ingest ~/Papers/ML/ --collection ml

# General reference (default)
librarian ingest ~/Docs/
```

Collections allow targeted searches:
- `consult_library("gradient descent", collection="ml")`
- `generate_topic_guide("quantum mechanics", collection="physics")`

## Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| Local embeddings (sentence-transformers) | No API keys needed, works offline |
| ChromaDB storage | Simple, file-based, no server required |
| Markdown output | Universal format, works in any editor |
| STDIO transport for MCP | Compatible with Claude Desktop/Code |
| Docling as primary parser | Best math/code preservation |

## Next Steps

- [Installation Guide](installation.md) - Get Omni-Librarian running
- [User Guide](user-guide.md) - Complete workflow walkthrough
- [API Reference](api-reference.md) - CLI and MCP tool details
