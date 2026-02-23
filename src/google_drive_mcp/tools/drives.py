"""Shared drives management tools for Google Drive."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated

from pydantic import Field

from google_drive_mcp import mcp
from google_drive_mcp.client import drive


@mcp.tool()
async def list_shared_drives(
    page_size: Annotated[int, Field(description="Maximum number of shared drives to return (1-100).", ge=1, le=100)] = 20,
    page_token: Annotated[str | None, Field(description="Token for the next page of results.")] = None,
) -> str:
    """List all shared drives the user has access to."""
    return json.dumps(await asyncio.to_thread(drive.list_shared_drives, page_size=page_size, page_token=page_token), indent=2, ensure_ascii=False)


@mcp.tool()
async def get_shared_drive(
    drive_id: Annotated[str, Field(description="The ID of the shared drive to get information about.")],
) -> str:
    """Get metadata for a specific shared drive including name and creation time."""
    return json.dumps(await asyncio.to_thread(drive.get_shared_drive, drive_id=drive_id), indent=2, ensure_ascii=False)
