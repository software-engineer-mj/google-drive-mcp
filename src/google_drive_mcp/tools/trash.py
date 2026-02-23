"""Trash management tools for Google Drive."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated

from pydantic import Field

from google_drive_mcp import mcp
from google_drive_mcp.client import drive


@mcp.tool()
async def trash_file(
    file_id: Annotated[str, Field(description="The ID of the file to move to trash.")],
) -> str:
    """Move a file to trash. The file can be restored later with restore_file."""
    return json.dumps(await asyncio.to_thread(drive.trash_file, file_id=file_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def restore_file(
    file_id: Annotated[str, Field(description="The ID of the trashed file to restore.")],
) -> str:
    """Restore a file from trash back to its original location."""
    return json.dumps(await asyncio.to_thread(drive.restore_file, file_id=file_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def list_trash(
    page_size: Annotated[int, Field(description="Maximum number of trashed files to return (1-100).", ge=1, le=100)] = 20,
    page_token: Annotated[str | None, Field(description="Token for the next page of results.")] = None,
) -> str:
    """List files currently in the trash."""
    return json.dumps(await asyncio.to_thread(drive.list_trash, page_size=page_size, page_token=page_token), indent=2, ensure_ascii=False)
