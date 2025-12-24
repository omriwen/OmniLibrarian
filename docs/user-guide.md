# User Guide

This guide walks through the complete Omni-Librarian workflow: from ingesting your first documents to using AI-assisted context during coding.

## The Three-Phase Workflow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  PHASE 1: TRAINING          PHASE 2: PROJECT INIT      PHASE 3: CODING     │
│  (One-time per book)        (Once per project)         (During work)       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  librarian ingest           generate_topic_guide()     consult_library()   │
│        │                           │                          │            │
│        ▼                           ▼                          ▼            │
│  ┌──────────┐              ┌──────────────┐           ┌────────────┐       │
│  │ ChromaDB │              │ theory_ctx.md │           │  Quick     │       │
│  │ Library  │              │ (RAM file)    │           │  Answer    │       │
│  └──────────┘              └──────────────┘           └────────────┘       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Phase 1: Building Your Library

### Ingesting Documents

Add documents to your knowledge base with the `ingest` command:

```bash
# Ingest a single file
librarian ingest textbook.pdf

# Ingest a directory (recursive by default)
librarian ingest ~/Documents/Physics/

# Ingest with a specific collection
librarian ingest ~/Papers/ML/ --collection ml

# Ingest only PDFs in a directory
librarian ingest ~/Books/ --pattern "*.pdf"
```

### Supported Formats

| Format | Extension | Parser |
|--------|-----------|--------|
| PDF | `.pdf` | Docling (primary), Marker (fallback) |
| EPUB | `.epub` | ebooklib |
| Markdown | `.md` | markdown-it-py |
| LaTeX | `.tex` | pylatexenc |
| HTML | `.html` | BeautifulSoup |
| Word | `.docx` | python-docx |
| Plain text | `.txt` | Direct |

### Organizing with Collections

Collections let you organize documents by domain:

```bash
# Create domain-specific libraries
librarian ingest ~/Books/Physics/ --collection physics
librarian ingest ~/Books/Math/ --collection math
librarian ingest ~/Papers/ML/ --collection ml

# Default collection is "global"
librarian ingest ~/Manuals/Python/  # goes to "global"
```

View your collections:

```bash
librarian collections
```

Output:
```
┏━━━━━━━━━━━━━━━┳━━━━━━━━━┓
┃ Name          ┃ Chunks  ┃
┡━━━━━━━━━━━━━━━╇━━━━━━━━━┩
│ global        │    1,234│
│ physics       │    5,678│
│ math          │    2,345│
│ ml            │    3,456│
└───────────────┴─────────┘
```

### What Happens During Ingestion

1. **Parsing**: Document is converted to Markdown with LaTeX preserved
2. **Chunking**: Content is split into semantic chunks (respecting equations/code)
3. **Embedding**: Each chunk is converted to a vector embedding
4. **Storage**: Chunks and embeddings are stored in ChromaDB

Example ingestion output:
```
Ingesting: ~/Books/Physics/goldstein_mechanics.pdf
Collection: physics

Processing goldstein_mechanics.pdf...
✓ Ingested goldstein_mechanics.pdf
  Chunks: 847
  Quality: 0.94
  Time: 45.2s
```

## Phase 2: Project Initialization (The "RAM" Step)

When starting a new project, use `generate_topic_guide` to create focused context.

### Using the CLI

```bash
# Generate context for a topic
librarian synthesize "coupled mode theory" --collection physics

# Save to a file
librarian synthesize "neural network backpropagation" -o docs/theory_context.md

# Specify number of chunks to retrieve
librarian synthesize "quantum entanglement" --top-k 20
```

### Using Claude (Recommended)

The real power comes from using Claude to generate and save context files:

**Example Prompt:**
> "I'm simulating the interaction of two coupled lasers. Use the librarian to generate a theory guide for 'coupled mode theory and phase locking', and save it to `docs/theory_context.md`."

**What Happens:**
1. Claude calls `generate_topic_guide("coupled mode theory and phase locking")`
2. Omni-Librarian searches your physics library
3. Returns a structured Markdown document with:
   - Key theoretical concepts
   - Mathematical formulations (with LaTeX)
   - References to source books
4. Claude writes it to `docs/theory_context.md`

**Result:** Your project now has focused "working memory" with exactly the equations you need.

### Context Guide Format

The generated guide follows this structure:

```markdown
# Generated Context for: coupled mode theory

## Key Theoretical Concepts

### Nonlinear Optics > Coupled Mode Theory
The coupled mode equations describe the interaction between two optical modes...

*Source: Nonlinear Optics (Boyd), Pages 127-134*

### Laser Physics > Mode Locking
Phase locking occurs when the relative phase between modes becomes fixed...

*Source: Laser Physics (Svelto), Pages 312-318*

## Mathematical Formulations

### Coupled Mode Equations
The evolution of mode amplitudes is given by:

$$\frac{dA_1}{dt} = -i\kappa A_2 e^{i\Delta\phi}$$
$$\frac{dA_2}{dt} = -i\kappa A_1 e^{-i\Delta\phi}$$

where $\kappa$ is the coupling coefficient and $\Delta\phi$ is the phase mismatch.

*Source: Nonlinear Optics (Boyd), Page 131*

## References

- **Nonlinear Optics (Boyd)**, Pages 127-134
- **Laser Physics (Svelto)**, Pages 312-318
- **Optical Coherence and Quantum Optics**, Pages 445-451
```

## Phase 3: Coding with Context

During active coding, use `consult_library` for quick fact-checking.

### Quick Lookups with Claude

**Example Prompt:**
> "I'm getting a dimension mismatch in my coupling term. Check the library for the exact matrix form of the coupling coefficient."

**What Happens:**
1. Claude calls `consult_library("coupling coefficient matrix form")`
2. Omni-Librarian returns 3-5 relevant snippets
3. Claude uses this to help debug your code

### Direct CLI Search

For quick searches without Claude:

```bash
# Search across all collections
librarian search "gradient descent"

# Search specific collection
librarian search "Hamiltonian mechanics" --collection physics

# Get more results
librarian search "neural network" --top-k 10
```

Output:
```
Results for: gradient descent

1. Machine Learning > Optimization
   Distance: 0.2341
   Gradient descent updates parameters in the direction of
   steepest descent: θ = θ - η∇L(θ) where η is the learning rate...

2. Deep Learning > Chapter 8
   Distance: 0.2567
   The learning rate η controls the step size in gradient descent.
   Too large causes divergence, too small causes slow convergence...
```

## Real-World Workflow Examples

### Example 1: Physics Simulation

**Setup:**
```bash
# Ingest your physics textbooks (once)
librarian ingest ~/Books/Physics/ --collection physics
```

**Project Start:**
> "I'm building a quantum harmonic oscillator simulation. Generate a theory guide for 'quantum harmonic oscillator wavefunctions and operators' and save it to `docs/qho_theory.md`."

**During Coding:**
> "I need the ladder operator commutation relations. Check the library."

### Example 2: Machine Learning Project

**Setup:**
```bash
# Ingest ML resources
librarian ingest ~/Papers/ML/ --collection ml
librarian ingest ~/Books/DeepLearning/ --collection ml
```

**Project Start:**
> "I'm implementing a transformer from scratch. Generate a theory guide for 'transformer attention mechanism and positional encoding' and save it to `docs/transformer_theory.md`."

**During Coding:**
> "What's the exact formula for scaled dot-product attention? Check the library."

### Example 3: Mixed Domain Project

**Setup:**
```bash
# Multiple collections for different domains
librarian ingest ~/Books/SignalProcessing/ --collection dsp
librarian ingest ~/Books/Statistics/ --collection stats
```

**Project Start:**
> "I'm building an audio classifier. Generate guides for both 'Fourier transform and spectrograms' (from dsp collection) and 'neural network classification' (from ml collection)."

## Tips for Effective Use

### 1. Ingest Quality Sources

- Prefer textbooks over lecture notes (more complete coverage)
- Include both introductory and advanced texts
- Add papers for cutting-edge techniques

### 2. Use Specific Topic Queries

| Less Effective | More Effective |
|----------------|----------------|
| "physics" | "Lagrangian mechanics for constrained systems" |
| "machine learning" | "convolutional neural network backpropagation" |
| "equations" | "Maxwell's equations in differential form" |

### 3. Keep Context Files in Project

Save generated guides in your project:
```
my_project/
├── docs/
│   ├── theory_context.md      # Main theory reference
│   ├── math_formulas.md       # Key equations
│   └── implementation_notes.md
├── src/
└── tests/
```

### 4. Update Context as Needed

As your project evolves, generate new context:
> "Now I'm implementing the loss function. Generate additional context for 'cross-entropy loss and gradients'."

### 5. Combine with Claude's Knowledge

Omni-Librarian complements Claude's training:
- Use Library for: Specific equations, exact formulas, domain-specific details
- Use Claude's knowledge for: General concepts, coding patterns, debugging

## MCP Tool Reference

### consult_library

Quick semantic search for coding context.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `query` | string | required | Natural language search query |
| `collection` | string | "global" | Collection to search |
| `top_k` | int | 3 | Number of results (max: 5) |

**Returns:** Formatted Markdown with search results and source attribution.

### generate_topic_guide

Generate comprehensive context document.

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `topic` | string | required | Topic to synthesize context for |
| `collection` | string | "global" | Collection to search |
| `top_k` | int | 15 | Number of chunks to retrieve (max: 30) |

**Returns:** Structured Markdown document with:
- Key Theoretical Concepts
- Mathematical Formulations
- References

## Next Steps

- [API Reference](api-reference.md) - Complete CLI and tool documentation
- [Concepts](concepts.md) - Understand the architecture
- [Troubleshooting](troubleshooting.md) - Common issues and solutions
