"""MCP (Model Context Protocol) server for Claude Desktop/Code integration."""

from omni_librarian.mcp.server import create_server, mcp  # type: ignore[import-not-found]

__all__ = [
    "create_server",
    "mcp",
]
