# Omni-Librarian Documentation

Welcome to the Omni-Librarian documentation. This guide will help you set up, configure, and use the tool effectively.

## Quick Links

| Document | Description |
|----------|-------------|
| [Concepts](concepts.md) | Architecture, design philosophy, and how it works |
| [Installation](installation.md) | Setup guide for all platforms |
| [User Guide](user-guide.md) | Complete workflow walkthrough |
| [API Reference](api-reference.md) | CLI commands, MCP tools, and Python API |
| [Troubleshooting](troubleshooting.md) | Common issues and solutions |

## What is Omni-Librarian?

Omni-Librarian is a **Second Brain for AI Coding Assistants**. It bridges the gap between:

- **Passive Knowledge**: PDFs, textbooks, and papers sitting on your disk
- **Active Context**: The specific equations, algorithms, and rules needed for your current task

The tool ingests technical documents (preserving mathematical equations and code), stores them as searchable embeddings, and exposes them to Claude via the Model Context Protocol (MCP).

## The Three-Minute Overview

```bash
# 1. Install
uv add omni-librarian

# 2. Configure Claude integration
librarian install

# 3. Ingest your books
librarian ingest ~/Books/Physics/ --collection physics

# 4. Use with Claude
# "Generate a theory guide for quantum harmonic oscillator
#  and save it to docs/theory_context.md"
```

## Key Features

- **Math & Code Safe Parsing**: Uses IBM Docling to preserve LaTeX equations and code blocks
- **Local-First**: All embeddings done locally with sentence-transformers (no API keys)
- **Smart Chunking**: Never splits equations or code blocks mid-content
- **Context Synthesis**: Generates structured "theory guides" for project initialization
- **MCP Integration**: Seamlessly works with Claude Desktop and Claude Code

## Documentation Structure

### For New Users

1. Start with [Installation](installation.md) to get the tool running
2. Read [Concepts](concepts.md) to understand the Library/RAM model
3. Follow [User Guide](user-guide.md) for your first workflow

### For Reference

- [API Reference](api-reference.md) for complete CLI and tool documentation
- [Troubleshooting](troubleshooting.md) when things go wrong

## Getting Help

- **Issues**: [GitHub Issues](https://github.com/yourusername/omni-librarian/issues)
- **Debug Logs**: Set `LIBRARIAN_LOG_LEVEL="DEBUG"` for verbose output
