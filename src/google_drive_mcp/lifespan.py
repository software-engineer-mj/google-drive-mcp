"""Server lifespan management for the Google Drive MCP server.

Handles graceful startup/shutdown and Drive service cleanup.
"""

import logging
from contextlib import asynccontextmanager

from mcp.server.fastmcp import FastMCP

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(server: FastMCP):
    """Manage the Google Drive MCP server lifecycle."""
    from google_drive_mcp.client import drive

    logger.info("Google Drive MCP server started")
    yield
    drive._reset_service()
    logger.info("Google Drive MCP server shut down")
