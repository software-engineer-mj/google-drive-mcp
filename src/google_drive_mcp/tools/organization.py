"""File organization tools for Google Drive."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated

from pydantic import Field

from google_drive_mcp import mcp
from google_drive_mcp.client import drive


@mcp.tool()
async def move_file(
    file_id: Annotated[str, Field(description="The ID of the file to move.")],
    new_parent_id: Annotated[str, Field(description="The ID of the destination folder.")],
) -> str:
    """Move a file to a different folder in Google Drive."""
    return json.dumps(await asyncio.to_thread(drive.move_file, file_id=file_id, new_parent_id=new_parent_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def copy_file(
    file_id: Annotated[str, Field(description="The ID of the file to copy.")],
    new_name: Annotated[str | None, Field(description="Name for the copy. If not provided, uses 'Copy of <original>'.")] = None,
    parent_id: Annotated[str | None, Field(description="ID of the folder for the copy. If not provided, same folder as original.")] = None,
) -> str:
    """Create a copy of a file in Google Drive."""
    return json.dumps(await asyncio.to_thread(drive.copy_file, file_id=file_id, new_name=new_name, parent_id=parent_id), indent=2, ensure_ascii=False)
