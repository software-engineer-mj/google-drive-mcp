"""Utilities tools for Google Drive."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated

from pydantic import Field

from google_drive_mcp import mcp
from google_drive_mcp.client import drive


@mcp.tool()
async def list_recent(
    page_size: Annotated[int, Field(description="Maximum number of recent files to return (1-100).", ge=1, le=100)] = 20,
    page_token: Annotated[str | None, Field(description="Token for the next page of results.")] = None,
) -> str:
    """List recently accessed files, sorted by last viewed time."""
    return json.dumps(await asyncio.to_thread(drive.list_recent, page_size=page_size, page_token=page_token), indent=2, ensure_ascii=False)
