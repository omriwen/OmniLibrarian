# Troubleshooting

Common issues and solutions for Omni-Librarian.

## Installation Issues

### "librarian: command not found"

**Cause:** The CLI is not in your PATH.

**Solutions:**

1. **Using uv**: Ensure you're running within the virtual environment:
   ```bash
   uv run librarian --help
   ```

2. **Using pip**: The package may have installed to a user directory. Add it to PATH:
   ```bash
   # Find installation location
   python -m site --user-base

   # Add to PATH (add to .bashrc/.zshrc)
   export PATH="$HOME/.local/bin:$PATH"
   ```

3. **Verify installation**:
   ```bash
   python -c "import omni_librarian; print('OK')"
   ```

---

### Model Download Failures

**Symptoms:**
- "Connection timed out" errors
- Incomplete model downloads
- "No such file or directory" for model files

**Solutions:**

1. **Check internet connection** and try again.

2. **Manual model download** (sentence-transformers):
   ```python
   from sentence_transformers import SentenceTransformer
   model = SentenceTransformer("all-MiniLM-L6-v2")
   ```

3. **Set HuggingFace cache directory** if disk space is limited:
   ```bash
   export HF_HOME="/path/with/space/.cache/huggingface"
   ```

4. **Behind corporate proxy**:
   ```bash
   export HTTP_PROXY="http://proxy:port"
   export HTTPS_PROXY="http://proxy:port"
   ```

---

### "No module named 'docling'" or Similar

**Cause:** Dependencies not fully installed.

**Solutions:**

```bash
# With uv
uv sync

# With pip
pip install omni-librarian --force-reinstall
```

---

## Ingestion Issues

### PDF Parsing Produces Garbage Text

**Symptoms:**
- Output contains "§Ωß∂" or similar garbage
- LaTeX equations appear as `a/b` instead of `$\frac{a}{b}$`
- Quality score below 0.5

**Causes & Solutions:**

1. **Scanned PDF without OCR**: The PDF may be image-based.
   - Solution: Use a proper OCR tool first, or try Marker fallback
   - The quality validator should automatically trigger Marker fallback

2. **Corrupted PDF**: Try opening the PDF in a standard viewer.

3. **Force Marker parser**:
   ```python
   # In Python
   from omni_librarian.ingestion.engine import IngestionEngine
   engine = IngestionEngine(force_parser="marker")
   ```

---

### "No chunks generated" Warning

**Causes:**
- Document is too short
- Parsing failed completely
- Document format not recognized

**Solutions:**

1. **Check supported formats**: Ensure file extension matches content.

2. **Check logs** for parsing errors:
   ```bash
   export LIBRARIAN_LOG_LEVEL="DEBUG"
   librarian ingest problematic.pdf
   ```

3. **Try manual parsing test**:
   ```python
   from omni_librarian.ingestion.parsers.docling_parser import DoclingParser
   parser = DoclingParser()
   result = parser.parse("problematic.pdf")
   print(result.content[:500])
   ```

---

### Ingestion is Very Slow

**Normal expectations:**
- First run: 2-5 minutes (model download)
- Subsequent runs: 10-60 seconds per PDF (depending on size)
- Docling is thorough but slower than basic parsers

**If unusually slow:**

1. **Check CPU usage**: Docling uses significant CPU for model inference.

2. **Reduce batch size**:
   ```bash
   export LIBRARIAN_EMBEDDINGS__BATCH_SIZE="16"
   ```

3. **Skip already-ingested files**: The engine should detect duplicates automatically.

---

## Search Issues

### "No results found" When Results Should Exist

**Causes & Solutions:**

1. **Wrong collection**:
   ```bash
   # List collections to find correct name
   librarian collections

   # Search correct collection
   librarian search "query" --collection physics
   ```

2. **Query too specific**: Broaden your query:
   ```bash
   # Too specific
   librarian search "equation 3.14 on page 127"

   # Better
   librarian search "momentum conservation derivation"
   ```

3. **Embeddings mismatch**: If you changed the embedding model after ingesting, re-ingest:
   ```bash
   # Delete collection and re-ingest
   rm -rf ~/.omni-librarian/chromadb/
   librarian ingest ~/Books/
   ```

---

### Search Returns Irrelevant Results

**Solutions:**

1. **Be more specific in queries**:
   ```bash
   # Vague
   librarian search "energy"

   # Specific
   librarian search "kinetic energy conservation elastic collision"
   ```

2. **Use appropriate collection**:
   ```bash
   librarian search "gradient" --collection ml  # Not physics
   ```

3. **Increase result count** to find better matches deeper in results:
   ```bash
   librarian search "topic" --top-k 10
   ```

---

## MCP Integration Issues

### Claude Doesn't See omni-librarian Tools

**Symptoms:**
- "No tools available" message
- `consult_library` not recognized

**Solutions:**

1. **Verify installation**:
   ```bash
   librarian status
   ```

   Check that status shows "Installed ✓" for your Claude client.

2. **Restart Claude Desktop/Code** after installation.

3. **Check config file manually**:

   **Windows** (`%APPDATA%\Claude\claude_desktop_config.json`):
   ```json
   {
     "mcpServers": {
       "omni-librarian": {
         "command": "C:\\path\\to\\python.exe",
         "args": ["C:\\path\\to\\mcp\\server.py"]
       }
     }
   }
   ```

4. **Test server directly**:
   ```bash
   librarian serve
   ```

   If this fails, check the error message for clues.

---

### "Server failed to start" in Claude

**Causes & Solutions:**

1. **Python path incorrect**: Use `librarian status` to verify paths, then reinstall:
   ```bash
   librarian uninstall
   librarian install
   ```

2. **Missing dependencies**: Ensure all packages are installed:
   ```bash
   uv sync  # or pip install omni-librarian
   ```

3. **Port conflict** (if using HTTP transport):
   ```toml
   # In ~/.omni-librarian/config.toml
   [mcp]
   port = 8766  # Try different port
   ```

---

### MCP Server Crashes During Use

**Check server logs:**

```bash
# Run server manually to see errors
librarian serve
```

**Common causes:**

1. **ChromaDB corruption**:
   ```bash
   # Backup and recreate
   mv ~/.omni-librarian/chromadb ~/.omni-librarian/chromadb.bak
   librarian ingest ~/Books/  # Re-ingest
   ```

2. **Memory exhaustion**: With large libraries, the server may run out of RAM.
   - Solution: Reduce `top_k` values in config
   - Solution: Close other applications

---

## Configuration Issues

### Config Changes Not Taking Effect

**Cause:** Config is cached.

**Solution:**

```python
# In Python
from omni_librarian.core.config import reset_config_cache
reset_config_cache()
```

Or restart any running librarian processes.

---

### "Invalid config file" Error

**Cause:** TOML syntax error.

**Solution:**

1. Validate TOML syntax online or with a linter.

2. Reset to defaults:
   ```bash
   rm ~/.omni-librarian/config.toml
   librarian status  # Recreates default config
   ```

---

## Performance Issues

### High Memory Usage

**Normal usage:** 2-4 GB during ingestion, 500MB-1GB for search.

**If excessive:**

1. **Reduce batch sizes**:
   ```toml
   [embeddings]
   batch_size = 16
   ```

2. **Process smaller batches** of files at a time.

3. **Use lighter embedding model**:
   ```toml
   [embeddings]
   model = "paraphrase-MiniLM-L3-v2"  # Smaller model
   ```

---

### Slow Searches

**Expected:** 100-500ms for typical searches.

**If slower:**

1. **Check collection size**:
   ```bash
   librarian collections
   ```

   Very large collections (>100K chunks) may be slow.

2. **Reduce reranker candidates**:
   ```toml
   [reranker]
   top_n = 10  # Lower from default 20
   ```

3. **Disable reranking** for faster (less accurate) results:
   ```python
   # In Python API
   store.search(query, use_reranker=False)
   ```

---

## Getting Help

### Debug Logging

Enable verbose logging to diagnose issues:

```bash
export LIBRARIAN_LOG_LEVEL="DEBUG"
librarian ingest problematic.pdf
```

### Reporting Issues

When reporting issues, include:

1. **System info**:
   ```bash
   librarian status
   python --version
   uv --version  # or pip --version
   ```

2. **Error messages**: Full traceback from debug logs.

3. **Reproduction steps**: What commands led to the issue.

4. **Sample file** (if possible): A minimal file that reproduces the problem.

### Resources

- [GitHub Issues](https://github.com/yourusername/omni-librarian/issues)
- [Concepts Guide](concepts.md) - Understand the architecture
- [API Reference](api-reference.md) - Complete command documentation
