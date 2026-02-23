"""Metadata tools for Google Drive."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated

from pydantic import Field

from google_drive_mcp import mcp
from google_drive_mcp.client import drive


@mcp.tool()
async def get_file_info(
    file_id: Annotated[str, Field(description="The ID of the file to get information about.")],
) -> str:
    """Get detailed metadata for a file including size, dates, owners, and sharing status."""
    return json.dumps(await asyncio.to_thread(drive.get_file_info, file_id=file_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def update_metadata(
    file_id: Annotated[str, Field(description="The ID of the file to update.")],
    name: Annotated[str | None, Field(description="New name for the file.")] = None,
    description: Annotated[str | None, Field(description="New description for the file.")] = None,
) -> str:
    """Update a file's metadata (name and/or description)."""
    return json.dumps(await asyncio.to_thread(drive.update_metadata, file_id=file_id, name=name, description=description), indent=2, ensure_ascii=False)
