"""
Command-line interface for omni-librarian.

This module provides the main CLI application with commands for:
- Installing the MCP server into Claude Desktop/Code
- Ingesting documents into the knowledge base
- Searching and synthesizing content
"""

import json
import platform
import sys
from pathlib import Path
from typing import Annotated

import typer
from loguru import logger
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from omni_librarian.utils.paths import (
    ensure_directories,
    get_claude_code_config_path,
    get_claude_desktop_config_path,
)

# Initialize CLI app
app = typer.Typer(
    name="librarian",
    help="Second Brain for AI Coding Assistants - Bridge passive knowledge to active context",
    no_args_is_help=True,
    rich_markup_mode="rich",
)

console = Console()


def _get_mcp_server_path() -> str:
    """
    Get the absolute path to the MCP server module.

    Uses the current Python executable and the absolute path to this file
    to construct a portable command that works from anywhere.

    Returns
    -------
    str
        Absolute path to the mcp.server module.
    """
    # Get the path to the omni_librarian package
    current_file = Path(__file__).resolve()
    package_root = current_file.parent.parent  # cli -> omni_librarian
    server_path = package_root / "mcp" / "server.py"
    return str(server_path)


def _get_python_executable() -> str:
    """
    Get the absolute path to the Python executable.

    Returns
    -------
    str
        Absolute path to the Python interpreter.
    """
    return sys.executable


def _get_mcp_entry() -> dict:
    """
    Generate the MCP server configuration entry.

    Returns
    -------
    dict
        MCP server configuration for Claude.
    """
    python_exe = _get_python_executable()
    server_path = _get_mcp_server_path()

    return {
        "command": python_exe,
        "args": [server_path],
        "env": {},
    }


def _detect_os() -> str:
    """
    Detect the current operating system.

    Returns
    -------
    str
        One of "Windows", "macOS", or "Linux".
    """
    system = platform.system()
    if system == "Darwin":
        return "macOS"
    return system


def _read_json_config(path: Path) -> dict:
    """
    Safely read a JSON configuration file.

    Parameters
    ----------
    path : Path
        Path to the JSON file.

    Returns
    -------
    dict
        Parsed JSON content, or empty dict if file doesn't exist.
    """
    if not path.exists():
        return {}

    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in {path}: {e}")
        raise typer.Exit(1) from e


def _write_json_config(path: Path, config: dict) -> None:
    """
    Safely write a JSON configuration file.

    Creates parent directories if needed. Writes with pretty formatting.

    Parameters
    ----------
    path : Path
        Path to the JSON file.
    config : dict
        Configuration to write.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
        f.write("\n")  # Trailing newline


def _inject_mcp_server(config: dict, server_name: str = "omni-librarian") -> dict:
    """
    Inject the MCP server entry into a Claude config without removing other servers.

    Parameters
    ----------
    config : dict
        Existing Claude configuration.
    server_name : str
        Name for the MCP server entry.

    Returns
    -------
    dict
        Updated configuration with MCP server added/updated.
    """
    # Ensure mcpServers key exists
    if "mcpServers" not in config:
        config["mcpServers"] = {}

    # Get our MCP entry
    mcp_entry = _get_mcp_entry()

    # Add/update our server entry (preserves all other servers)
    config["mcpServers"][server_name] = mcp_entry

    return config


@app.command()
def install(
    target: Annotated[
        str,
        typer.Argument(
            help="Target application: 'desktop' for Claude Desktop, 'code' for Claude Code, or 'all' for both"
        ),
    ] = "all",
    server_name: Annotated[
        str,
        typer.Option("--name", "-n", help="Name for the MCP server entry"),
    ] = "omni-librarian",
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", "-d", help="Show what would be done without making changes"),
    ] = False,
) -> None:
    """
    Install omni-librarian MCP server into Claude Desktop/Code.

    This command safely injects the MCP server configuration without
    deleting any existing MCP servers or other settings.

    Examples
    --------
    $ librarian install              # Install to both Desktop and Code
    $ librarian install desktop      # Install to Claude Desktop only
    $ librarian install code         # Install to Claude Code only
    $ librarian install --dry-run    # Preview changes without applying
    """
    detected_os = _detect_os()
    console.print(f"\n[bold blue]Detected OS:[/] {detected_os}")

    # Determine which configs to update
    targets = []
    if target in ("all", "desktop"):
        targets.append(("Claude Desktop", get_claude_desktop_config_path()))
    if target in ("all", "code"):
        targets.append(("Claude Code", get_claude_code_config_path()))

    if not targets:
        console.print(f"[red]Unknown target: {target}[/]")
        console.print("Valid targets: 'desktop', 'code', 'all'")
        raise typer.Exit(1)

    # Show MCP entry that will be added
    mcp_entry = _get_mcp_entry()
    console.print("\n[bold blue]MCP Server Entry:[/]")
    console.print(
        Panel(
            f"[cyan]command:[/] {mcp_entry['command']}\n[cyan]args:[/] {mcp_entry['args']}",
            title=f"[bold]{server_name}[/]",
            border_style="blue",
        )
    )

    # Process each target
    for app_name, config_path in targets:
        console.print(f"\n[bold]Processing {app_name}...[/]")
        console.print(f"  Config path: {config_path}")

        # Check if config exists
        if not config_path.exists():
            console.print("  [yellow]Config file does not exist, will create[/]")

        # Read existing config
        existing_config = _read_json_config(config_path)

        # Check for existing entry
        existing_servers = existing_config.get("mcpServers", {})
        if server_name in existing_servers:
            console.print(f"  [yellow]Existing '{server_name}' entry will be updated[/]")
        else:
            console.print(f"  [green]Will add new '{server_name}' entry[/]")

        # Show other servers that will be preserved
        other_servers = [s for s in existing_servers if s != server_name]
        if other_servers:
            console.print(f"  [dim]Preserving existing servers: {', '.join(other_servers)}[/]")

        # Inject our server
        updated_config = _inject_mcp_server(existing_config.copy(), server_name)

        if dry_run:
            console.print(f"  [cyan][DRY RUN] Would write to: {config_path}[/]")
        else:
            _write_json_config(config_path, updated_config)
            console.print(f"  [green]✓ Successfully updated {config_path}[/]")

    # Final instructions
    console.print("\n[bold green]Installation complete![/]")
    if not dry_run:
        console.print("\n[bold]Next steps:[/]")
        console.print("  1. Restart Claude Desktop/Code to load the new MCP server")
        console.print("  2. Ingest documents: [cyan]librarian ingest <path>[/]")
        console.print(
            "  3. The tools 'consult_library' and 'generate_topic_guide' are now available"
        )


@app.command()
def uninstall(
    target: Annotated[
        str,
        typer.Argument(help="Target application: 'desktop', 'code', or 'all'"),
    ] = "all",
    server_name: Annotated[
        str,
        typer.Option("--name", "-n", help="Name of the MCP server entry to remove"),
    ] = "omni-librarian",
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", "-d", help="Show what would be done without making changes"),
    ] = False,
) -> None:
    """
    Remove omni-librarian MCP server from Claude Desktop/Code.

    Examples
    --------
    $ librarian uninstall            # Remove from both Desktop and Code
    $ librarian uninstall desktop    # Remove from Claude Desktop only
    """
    # Determine which configs to update
    targets = []
    if target in ("all", "desktop"):
        targets.append(("Claude Desktop", get_claude_desktop_config_path()))
    if target in ("all", "code"):
        targets.append(("Claude Code", get_claude_code_config_path()))

    for app_name, config_path in targets:
        console.print(f"\n[bold]Processing {app_name}...[/]")

        if not config_path.exists():
            console.print("  [dim]Config file does not exist, skipping[/]")
            continue

        # Read existing config
        existing_config = _read_json_config(config_path)
        existing_servers = existing_config.get("mcpServers", {})

        if server_name not in existing_servers:
            console.print(f"  [dim]'{server_name}' entry not found, skipping[/]")
            continue

        # Remove our entry
        del existing_config["mcpServers"][server_name]
        console.print(f"  [yellow]Removing '{server_name}' entry[/]")

        # Show preserved servers
        remaining = list(existing_config.get("mcpServers", {}).keys())
        if remaining:
            console.print(f"  [dim]Preserving: {', '.join(remaining)}[/]")

        if dry_run:
            console.print(f"  [cyan][DRY RUN] Would write to: {config_path}[/]")
        else:
            _write_json_config(config_path, existing_config)
            console.print(f"  [green]✓ Successfully updated {config_path}[/]")

    console.print("\n[bold green]Uninstall complete![/]")
    if not dry_run:
        console.print("Restart Claude Desktop/Code to apply changes.")


@app.command()
def status() -> None:
    """
    Show installation status and configuration info.

    Displays:
    - OS detection
    - Claude Desktop/Code config paths and installation status
    - MCP server entry details
    """
    detected_os = _detect_os()

    # Create status table
    table = Table(title="omni-librarian Status", show_header=True)
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Operating System", detected_os)
    table.add_row("Python Executable", _get_python_executable())
    table.add_row("MCP Server Path", _get_mcp_server_path())

    console.print(table)

    # Check each config
    configs = [
        ("Claude Desktop", get_claude_desktop_config_path()),
        ("Claude Code", get_claude_code_config_path()),
    ]

    console.print("\n[bold]Installation Status:[/]")

    for app_name, config_path in configs:
        console.print(f"\n  [bold]{app_name}[/]")
        console.print(f"    Config: {config_path}")

        if not config_path.exists():
            console.print("    Status: [yellow]Not configured[/]")
            continue

        config = _read_json_config(config_path)
        servers = config.get("mcpServers", {})

        if "omni-librarian" in servers:
            entry = servers["omni-librarian"]
            console.print("    Status: [green]Installed ✓[/]")
            console.print(f"    Command: {entry.get('command', 'N/A')}")
        else:
            console.print("    Status: [yellow]Not installed[/]")

        # List other MCP servers
        other_servers = [s for s in servers if s != "omni-librarian"]
        if other_servers:
            console.print(f"    Other servers: {', '.join(other_servers)}")


@app.command()
def serve() -> None:
    """
    Start the MCP server directly (for testing/debugging).

    This runs the MCP server in the current terminal. Normally, Claude
    Desktop/Code launches the server automatically.
    """
    from omni_librarian.mcp.server import main as run_server

    console.print("[bold blue]Starting omni-librarian MCP server...[/]")
    console.print("Press Ctrl+C to stop.\n")

    run_server()


@app.command()
def ingest(
    path: Annotated[
        Path,
        typer.Argument(
            help="Path to file or directory to ingest",
            exists=True,
        ),
    ],
    collection: Annotated[
        str,
        typer.Option("--collection", "-c", help="Collection to add documents to"),
    ] = "global",
    recursive: Annotated[
        bool,
        typer.Option("--recursive", "-r", help="Recursively process directories"),
    ] = True,
) -> None:
    """
    Ingest documents into the knowledge base.

    Supports PDF, EPUB, Markdown, LaTeX, and more. Uses smart chunking
    to preserve math equations and code blocks.

    Examples
    --------
    $ librarian ingest textbook.pdf
    $ librarian ingest ~/papers/ --collection physics
    $ librarian ingest docs/ --recursive
    """
    from omni_librarian.ingestion.engine import IngestionEngine

    console.print(f"\n[bold blue]Ingesting:[/] {path}")
    console.print(f"[bold blue]Collection:[/] {collection}")

    engine = IngestionEngine()

    if path.is_file():
        # Single file
        with console.status(f"Processing {path.name}..."):
            result = engine.ingest_file(path, collection=collection)

        if result.status.value == "success":
            console.print(f"[green]✓ Ingested {path.name}[/]")
            console.print(f"  Chunks: {len(result.chunks)}")
        else:
            console.print(f"[red]✗ Failed to ingest {path.name}[/]")
            for warning in result.warnings:
                console.print(f"  [yellow]{warning}[/]")

    else:
        # Directory
        files = list(path.rglob("*") if recursive else path.glob("*"))
        files = [
            f
            for f in files
            if f.is_file()
            and f.suffix.lower() in (".pdf", ".epub", ".md", ".tex", ".txt", ".html", ".docx")
        ]

        console.print(f"Found {len(files)} files to process")

        with console.status("Ingesting documents..."):
            results = engine.ingest_batch(files, collection=collection)

        success_count = sum(1 for r in results if r.status.value == "success")
        console.print(f"\n[green]✓ Successfully ingested {success_count}/{len(results)} files[/]")


@app.command()
def search(
    query: Annotated[
        str,
        typer.Argument(help="Search query"),
    ],
    collection: Annotated[
        str,
        typer.Option("--collection", "-c", help="Collection to search"),
    ] = "global",
    top_k: Annotated[
        int,
        typer.Option("--top-k", "-k", help="Number of results"),
    ] = 5,
) -> None:
    """
    Search the knowledge base.

    Examples
    --------
    $ librarian search "gradient descent"
    $ librarian search "quantum mechanics" --collection physics -k 10
    """
    from omni_librarian.library.storage import ChromaVectorStore

    store = ChromaVectorStore()
    results = store.search(query=query, collection=collection, top_k=top_k)

    if not results:
        console.print("[yellow]No results found[/]")
        return

    console.print(f"\n[bold]Results for:[/] {query}\n")

    for i, result in enumerate(results, 1):
        chunk = result.chunk
        distance = result.distance

        # Header
        heading = " > ".join(chunk.headings) if chunk.headings else "Untitled"
        console.print(f"[bold cyan]{i}. {heading}[/]")
        console.print(f"   [dim]Distance: {distance:.4f}[/]")

        # Snippet
        snippet = chunk.text[:300] + "..." if len(chunk.text) > 300 else chunk.text
        console.print(f"   {snippet}\n")


@app.command()
def synthesize(
    topic: Annotated[
        str,
        typer.Argument(help="Topic to synthesize context for"),
    ],
    collection: Annotated[
        str,
        typer.Option("--collection", "-c", help="Collection to search"),
    ] = "global",
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output file path"),
    ] = None,
    top_k: Annotated[
        int,
        typer.Option("--top-k", "-k", help="Number of chunks to retrieve"),
    ] = 15,
) -> None:
    """
    Generate a comprehensive context guide for a topic.

    Examples
    --------
    $ librarian synthesize "quantum entanglement"
    $ librarian synthesize "neural networks" -o context.md
    $ librarian synthesize "thermodynamics" --collection physics
    """
    from omni_librarian.bridge.synthesizer import ContextSynthesizer, SynthesisConfig

    console.print(f"\n[bold blue]Synthesizing context for:[/] {topic}")

    config = SynthesisConfig(top_k=top_k)
    synthesizer = ContextSynthesizer(config=config)

    with console.status("Generating context guide..."):
        guide = synthesizer.synthesize_topic_guide(topic, collection=collection)

    if output:
        output.write_text(guide, encoding="utf-8")
        console.print(f"\n[green]✓ Written to {output}[/]")
    else:
        console.print("\n" + guide)


@app.command()
def collections() -> None:
    """
    List all collections in the knowledge base.
    """
    from omni_librarian.library.storage import ChromaVectorStore

    store = ChromaVectorStore()
    collection_names = store.list_collections()

    if not collection_names:
        console.print("[yellow]No collections found[/]")
        console.print("Ingest documents with: [cyan]librarian ingest <path>[/]")
        return

    table = Table(title="Collections", show_header=True)
    table.add_column("Name", style="cyan")
    table.add_column("Chunks", style="green", justify="right")

    for name in collection_names:
        stats = store.get_collection_stats(name)
        table.add_row(name, str(stats.get("count", 0)))

    console.print(table)


@app.callback()
def main_callback() -> None:
    """
    omni-librarian: Second Brain for AI Coding Assistants.

    A knowledge management system that bridges passive document libraries
    with active coding context. Ingest technical documents (PDFs, papers,
    textbooks) and access them via semantic search through Claude.
    """
    # Ensure data directories exist
    ensure_directories()


if __name__ == "__main__":
    app()
