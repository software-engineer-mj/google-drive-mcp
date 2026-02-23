"""Google Drive MCP Server - Model Context Protocol server for Google Drive.

Provides tools across 8 categories for interacting with Google Drive.
Uses the FastMCP pattern from the official MCP Python SDK.
"""

from mcp.server.fastmcp import FastMCP

from google_drive_mcp.lifespan import lifespan

mcp = FastMCP(
    name="google-drive",
    instructions=(
        "MCP server for Google Drive. Provides tools to list, search, read, "
        "upload, and manage files, folders, sharing, and permissions in Google Drive."
    ),
    lifespan=lifespan,
)
