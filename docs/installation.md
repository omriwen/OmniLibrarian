# Installation Guide

This guide covers all installation methods and post-install configuration for Omni-Librarian.

## Prerequisites

- **Python 3.11+** (3.12 recommended)
- **8GB+ RAM** (for embedding models)
- **5GB+ disk space** (for models and vector database)

### Recommended: uv Package Manager

We recommend using [uv](https://docs.astral.sh/uv/) for faster, more reliable Python package management:

```bash
# Install uv (macOS/Linux)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install uv (Windows PowerShell)
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

## Installation Methods

### Method 1: Install with uv (Recommended)

```bash
# Add to existing project
uv add omni-librarian

# Or create new environment and install
uv init my-project
cd my-project
uv add omni-librarian
```

### Method 2: Install with pip

```bash
# Install from PyPI
pip install omni-librarian

# Or install with optional dependencies
pip install omni-librarian[dev]
```

### Method 3: Install from Source (Development)

```bash
# Clone the repository
git clone https://github.com/yourusername/omni-librarian.git
cd omni-librarian

# Install with uv in development mode
uv sync --dev

# Or with pip in editable mode
pip install -e ".[dev]"
```

## Verify Installation

After installation, verify that the CLI is available:

```bash
# Check version and available commands
librarian --help
```

Expected output:
```
 Usage: librarian [OPTIONS] COMMAND [ARGS]...

 Second Brain for AI Coding Assistants - Bridge passive knowledge to active context

╭─ Commands ───────────────────────────────────────────────────────────────────╮
│ collections  List all collections in the knowledge base.                    │
│ ingest       Ingest documents into the knowledge base.                       │
│ install      Install omni-librarian MCP server into Claude Desktop/Code.    │
│ search       Search the knowledge base.                                      │
│ serve        Start the MCP server directly (for testing/debugging).         │
│ status       Show installation status and configuration info.               │
│ synthesize   Generate a comprehensive context guide for a topic.            │
│ uninstall    Remove omni-librarian MCP server from Claude Desktop/Code.     │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## Configure Claude Integration

The `librarian install` command automatically configures Claude Desktop and/or Claude Code to use Omni-Librarian.

### Auto-Configuration (Recommended)

```bash
# Install to both Claude Desktop and Claude Code
librarian install

# Install to Claude Desktop only
librarian install desktop

# Install to Claude Code only
librarian install code

# Preview changes without applying
librarian install --dry-run
```

The command will:
1. Detect your operating system
2. Locate the Claude configuration file
3. Safely inject the MCP server entry (preserving existing servers)
4. Display next steps

Example output:
```
Detected OS: Windows

MCP Server Entry:
╭─ omni-librarian ──────────────────────────────────────────────────╮
│ command: C:\Users\You\.venv\Scripts\python.exe                    │
│ args: ['C:\...\omni_librarian\mcp\server.py']                     │
╰───────────────────────────────────────────────────────────────────╯

Processing Claude Desktop...
  Config path: C:\Users\You\AppData\Roaming\Claude\claude_desktop_config.json
  Will add new 'omni-librarian' entry
  ✓ Successfully updated config

Processing Claude Code...
  Config path: C:\Users\You\.claude\settings.json
  Will add new 'omni-librarian' entry
  ✓ Successfully updated config

Installation complete!

Next steps:
  1. Restart Claude Desktop/Code to load the new MCP server
  2. Ingest documents: librarian ingest <path>
  3. The tools 'consult_library' and 'generate_topic_guide' are now available
```

### Manual Configuration

If auto-configuration doesn't work, you can manually add the MCP server entry.

#### Claude Desktop

Edit `claude_desktop_config.json`:

| OS | Path |
|----|------|
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Linux | `~/.config/Claude/claude_desktop_config.json` |

Add the following (adjust paths for your system):

```json
{
  "mcpServers": {
    "omni-librarian": {
      "command": "/path/to/python",
      "args": ["/path/to/omni_librarian/mcp/server.py"],
      "env": {}
    }
  }
}
```

#### Claude Code

Edit `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "omni-librarian": {
      "command": "/path/to/python",
      "args": ["/path/to/omni_librarian/mcp/server.py"],
      "env": {}
    }
  }
}
```

### Finding Paths

Use `librarian status` to find the correct paths:

```bash
librarian status
```

Output:
```
┏━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Setting                ┃ Value                                                  ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Operating System       │ Windows                                                │
│ Python Executable      │ C:\Users\You\.venv\Scripts\python.exe                  │
│ MCP Server Path        │ C:\...\omni_librarian\mcp\server.py                    │
└────────────────────────┴────────────────────────────────────────────────────────┘
```

## First-Time Model Downloads

On first use, Omni-Librarian downloads required models:

| Model | Purpose | Size |
|-------|---------|------|
| `all-MiniLM-L6-v2` | Document embeddings | ~80 MB |
| `ms-marco-MiniLM-L-6-v2` | Result reranking | ~80 MB |
| Docling models | PDF parsing | ~500 MB |

These are downloaded automatically on first ingestion. To pre-download:

```bash
# Trigger model download by ingesting a small test file
echo "test" > /tmp/test.txt
librarian ingest /tmp/test.txt
```

## Configuration File

Omni-Librarian stores configuration at `~/.omni-librarian/config.toml`:

```toml
[general]
default_collection = "global"
log_level = "INFO"

[embeddings]
# Local sentence-transformers model for embeddings
model = "all-MiniLM-L6-v2"
batch_size = 32

[reranker]
# Cross-encoder model for reranking search results
model = "cross-encoder/ms-marco-MiniLM-L-6-v2"
top_n = 20

[chunking]
# Smart chunking preserves math and code blocks
max_tokens = 512
overlap_tokens = 50
min_chunk_tokens = 100

[synthesis]
# Context synthesis settings
default_format = "markdown"
default_top_k = 10

[mcp]
# MCP server settings
transport = "stdio"
port = 8765
```

## Data Directories

| Directory | Purpose |
|-----------|---------|
| `~/.omni-librarian/` | Main data directory |
| `~/.omni-librarian/chromadb/` | Vector database storage |
| `~/.omni-librarian/config.toml` | Configuration file |
| `~/.omni-librarian/cache/` | Parser cache (optional) |

## Environment Variables

Configuration can be overridden with environment variables:

```bash
# Override default collection
export LIBRARIAN_DEFAULT_COLLECTION="physics"

# Override log level
export LIBRARIAN_LOG_LEVEL="DEBUG"

# Override embedding model
export LIBRARIAN_EMBEDDINGS__MODEL="all-mpnet-base-v2"
```

## Uninstallation

### Remove MCP Integration

```bash
# Remove from both Claude Desktop and Code
librarian uninstall

# Remove from specific target
librarian uninstall desktop
librarian uninstall code
```

### Full Uninstallation

```bash
# Remove package
uv remove omni-librarian
# or
pip uninstall omni-librarian

# Optionally remove data (WARNING: deletes all ingested documents)
rm -rf ~/.omni-librarian/
```

## Next Steps

- [User Guide](user-guide.md) - Learn the complete workflow
- [Concepts](concepts.md) - Understand the architecture
- [Troubleshooting](troubleshooting.md) - Common issues and solutions
